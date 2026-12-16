"""PydanticAI native Provider runtime and shared HTTP client lease management."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

import httpcore2
import httpx2
from openai import AsyncOpenAI
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

from providers.credentials import ProviderCredentials
from providers.errors import (
    ActiveProviderLeasesError,
    InvalidConfigurationError,
    MissingCredentialError,
    ProviderClientCloseError,
    ProviderRuntimeClosedError,
    ProviderRuntimeLoopError,
    StaleResolvedModelError,
    UnsupportedProtocolError,
)
from providers.routing import ResolvedModel
from bot.domain.models import ProviderProfile, ProviderProtocol
from bot.integrations.network_security import SSRFGuardedNetworkBackend


class CredentialReader(Protocol):
    """Read-only credential boundary used by the runtime."""

    def get_credentials(self, profile_id: str) -> ProviderCredentials: ...
    def get_credentials_snapshot(
        self, profile_id: str
    ) -> tuple[ProviderCredentials, str | None]: ...
    def get_profile_and_api_key_snapshot(
        self, profile_id: str
    ) -> tuple[ProviderProfile | None, str | None]: ...


@dataclass(slots=True)
class _ClientEntry:
    client: AsyncOpenAI
    http_client: httpx2.AsyncClient
    provider: OpenAICompatibleProvider | None
    lease_count: int = 0


class ModelLease:
    """One reference to a Runtime-owned client and its PydanticAI Model."""

    def __init__(
        self,
        runtime: ProviderRuntime,
        pool_key: tuple[str, str, str, str, str, bool],
        entry: _ClientEntry,
        resolved: ResolvedModel,
        model: OpenAIChatModel,
    ) -> None:
        self._runtime = runtime
        self._pool_key = pool_key
        self._entry = entry
        self._released = False
        self.resolved = resolved
        self.model = model

    @property
    def released(self) -> bool:
        return self._released

    async def aclose(self) -> None:
        if self._released:
            return
        self._released = True
        # Shield the reference decrement and final Client close from caller
        # cancellation. The cleanup task continues even if this caller exits.
        cleanup = asyncio.create_task(
            self._runtime._release(self._pool_key, self._entry)
        )
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            # The shielded cleanup outlives this caller. Retrieve a later cleanup
            # exception so a cancelled caller cannot leave an unobserved task error.
            def observe_cleanup_result(task: asyncio.Task[None]) -> None:
                if not task.cancelled():
                    task.exception()

            cleanup.add_done_callback(observe_cleanup_result)
            raise

    async def __aenter__(self) -> ModelLease:
        if self._released:
            raise ProviderRuntimeClosedError("模型租约已释放")
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()


class ProviderRuntime:
    """Owns PydanticAI Providers and their shared AsyncOpenAI clients.

    A Runtime is bound to the first event loop that acquires a lease. Reuse from
    another event loop is rejected rather than sharing an unsafe async Client.
    API Keys are read through an async callback for every request; custom headers
    are snapshotted when the first lease for a target is acquired. Re-resolve the
    Profile to apply changed Base URL, model, or custom-header configuration.
    """

    def __init__(
        self,
        credential_reader: CredentialReader,
        *,
        timeout: float = 30.0,
        max_retries: int = 0,
    ) -> None:
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("Provider Runtime timeout 必须是正数")
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
            raise ValueError("Provider Runtime max_retries 必须是非负整数")

        self._credential_reader = credential_reader
        self._timeout = float(timeout)
        self._max_retries = max_retries
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock: asyncio.Lock | None = None
        self._entries: dict[tuple[str, str, str, str, str, bool], _ClientEntry] = {}
        self._closed = False
        self._closing = False

    @property
    def active_client_count(self) -> int:
        return len(self._entries)

    @property
    def active_lease_count(self) -> int:
        return sum(entry.lease_count for entry in self._entries.values())

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
            self._lock = asyncio.Lock()
        elif self._loop is not loop:
            raise ProviderRuntimeLoopError(
                "Provider Runtime 不能跨事件循环共享；请为当前事件循环创建独立 Runtime"
            )
        assert self._lock is not None
        return self._lock

    @staticmethod
    def _pool_key(resolved: ResolvedModel) -> tuple[str, str, str, str, str, bool]:
        return (
            resolved.profile_id,
            resolved.profile_name,
            resolved.protocol.value,
            resolved.base_url,
            resolved.profile_version,
            resolved.allow_private_network,
        )

    async def acquire(self, resolved: ResolvedModel) -> ModelLease:
        if not isinstance(resolved, ResolvedModel):
            raise InvalidConfigurationError("Provider Runtime 需要有效的 ResolvedModel")
        if resolved.protocol != ProviderProtocol.OPENAI_CHAT:
            raise UnsupportedProtocolError(
                "当前 Provider Runtime 仅支持 OpenAI Chat-compatible 协议"
            )

        lock = self._get_lock()
        async with lock:
            if self._closed or self._closing:
                raise ProviderRuntimeClosedError("Provider Runtime 已关闭或正在关闭")
            pool_key = self._pool_key(resolved)
            entry = self._entries.get(pool_key)
            if entry is not None and entry.lease_count == 0:
                # A previous close may have failed. Never reuse a zero-lease
                # Client until its cleanup succeeds; keep it tracked for retry.
                await self._close_entry(pool_key, entry)
                entry = None

            if entry is None:
                credentials, profile_version = await asyncio.to_thread(
                    self._credential_reader.get_credentials_snapshot,
                    resolved.profile_id,
                )
                if profile_version != resolved.profile_version:
                    raise StaleResolvedModelError(
                        "Provider Profile 在模型解析后发生变化；请重新解析 Route"
                    )
                if not credentials.api_key:
                    raise MissingCredentialError("Provider API Key 缺失或已撤销")

                target_api_key = credentials.api_key
                credential_refresh_lock = asyncio.Lock()

                async def resolve_api_key() -> str:
                    nonlocal target_api_key
                    async with credential_refresh_lock:
                        current_profile, current_api_key = await asyncio.to_thread(
                            self._credential_reader.get_profile_and_api_key_snapshot,
                            resolved.profile_id,
                        )
                        if current_profile is None or not current_profile.enabled:
                            raise MissingCredentialError(
                                "Provider Profile 已删除或禁用"
                            )
                        if current_profile.protocol != resolved.protocol:
                            raise StaleResolvedModelError(
                                "Provider Profile 协议已变化；旧会话不得继续使用"
                            )
                        if not current_api_key:
                            raise MissingCredentialError(
                                "Provider API Key 缺失或已撤销"
                            )

                        # Refresh only while the stored Profile still targets
                        # this session's resolved endpoint. Once it points
                        # elsewhere, retain the last key verified for this
                        # endpoint instead of forwarding the new target's key.
                        if current_profile.base_url == resolved.base_url:
                            target_api_key = current_api_key
                        return target_api_key

                # HTTPX2's public AsyncHTTPTransport does not currently expose
                # httpcore2's network_backend parameter. Inject the guarded
                # backend into its pinned 2.18.1 connection pool; the dependency
                # is pinned because this is an intentional transport integration.
                transport = httpx2.AsyncHTTPTransport(
                    trust_env=False,
                    retries=0,
                )
                if not isinstance(transport._pool, httpcore2.AsyncConnectionPool):
                    raise RuntimeError(
                        "HTTPX2 transport pool changed; refusing unguarded Provider networking"
                    )
                transport._pool._network_backend = SSRFGuardedNetworkBackend(
                    allow_private_network=resolved.allow_private_network,
                    cleartext_http=urlsplit(resolved.base_url).scheme == "http",
                )
                # Do not inherit HTTP(S)_PROXY/ALL_PROXY/NO_PROXY or redirect
                # behaviour from the process environment.
                http_client = httpx2.AsyncClient(
                    transport=transport,
                    follow_redirects=False,
                    trust_env=False,
                    timeout=self._timeout,
                )
                client = AsyncOpenAI(
                    base_url=resolved.base_url,
                    api_key=resolve_api_key,
                    default_headers=dict(credentials.headers),
                    timeout=self._timeout,
                    max_retries=self._max_retries,
                    http_client=http_client,
                )
                entry = _ClientEntry(
                    client=client,
                    http_client=http_client,
                    provider=None,
                )
                self._entries[pool_key] = entry
                try:
                    entry.provider = OpenAICompatibleProvider(
                        resolved.profile_name,
                        openai_client=client,
                    )
                except Exception:
                    # Keep a failed-to-close Client tracked so Runtime shutdown
                    # can retry instead of silently leaking the resource.
                    await self._close_entry(pool_key, entry)
                    raise

            try:
                if entry.provider is None:
                    raise ProviderRuntimeClosedError(
                        "Provider Runtime Client 尚未完成初始化"
                    )
                model = OpenAIChatModel(resolved.model_id, provider=entry.provider)
            except Exception:
                if entry.lease_count == 0:
                    await self._close_entry(pool_key, entry)
                raise

            entry.lease_count += 1
            return ModelLease(self, pool_key, entry, resolved, model)

    async def _close_entry(
        self,
        pool_key: tuple[str, str, str, str, str, bool],
        entry: _ClientEntry,
    ) -> None:
        if entry.lease_count != 0:
            raise ActiveProviderLeasesError(
                "Provider Runtime 不能关闭仍有活动租约的共享 Client"
            )
        try:
            await entry.client.close()
        except Exception as exc:
            # Do not remove the entry on failure. Runtime retains ownership and
            # can retry cleanup during acquire() or aclose().
            raise ProviderClientCloseError(
                "Provider Runtime 关闭共享 Client 失败；资源已保留，可重试清理"
            ) from exc
        if self._entries.get(pool_key) is entry:
            self._entries.pop(pool_key, None)

    async def _release(
        self,
        pool_key: tuple[str, str, str, str, str],
        expected_entry: _ClientEntry,
    ) -> None:
        lock = self._get_lock()
        async with lock:
            entry = self._entries.get(pool_key)
            if entry is not expected_entry:
                return
            if entry.lease_count <= 0:
                raise RuntimeError("Provider Runtime 租约计数状态损坏")

            entry.lease_count -= 1
            if entry.lease_count == 0:
                await self._close_entry(pool_key, entry)

    async def aclose(self) -> None:
        lock = self._get_lock()
        async with lock:
            if self._closed:
                return
            active = self.active_lease_count
            if active:
                raise ActiveProviderLeasesError(
                    f"Provider Runtime 仍有 {active} 个活动模型租约；释放后再关闭"
                )

            # Once shutdown starts, reject new leases. Failed closes remain in
            # the pool and can be retried by calling aclose() again.
            self._closing = True
            errors: list[ProviderClientCloseError] = []
            for pool_key, entry in list(self._entries.items()):
                try:
                    await self._close_entry(pool_key, entry)
                except ProviderClientCloseError as exc:
                    errors.append(exc)

            if errors:
                raise ProviderClientCloseError(
                    f"Provider Runtime 仍有 {len(errors)} 个共享 Client 未能关闭；可重试 aclose()"
                ) from errors[0]

            self._closed = True
            self._closing = False

    async def __aenter__(self) -> ProviderRuntime:
        if self._closed or self._closing:
            raise ProviderRuntimeClosedError("Provider Runtime 已关闭或正在关闭")
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()
