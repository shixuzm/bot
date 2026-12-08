"""Application-owned PydanticAI Agent sessions over fixed Bot model routes."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from pydantic_ai import Agent

from bot.integrations.pydantic_ai_runtime import ModelLease, ProviderRuntime
from providers.errors import ProviderRuntimeClosedError, ProviderRuntimeLoopError
from providers.routing import ModelRoute, ModelRouter, ResolvedModel


class AgentSessionClosedError(RuntimeError):
    """An AgentSession was used after its model lease was released."""


class ActiveAgentOperationsError(RuntimeError):
    """A session cannot release its model lease while a run or stream is active."""


class _ManagedStreamContext:
    """Keep the parent AgentSession lease active for the full stream context."""

    def __init__(self, session: AgentSession, stream_context: Any) -> None:
        self._session = session
        self._stream_context = stream_context
        self._entered = False

    async def __aenter__(self) -> Any:
        if self._entered:
            raise RuntimeError("同一个 Agent Stream Context 不能重复进入")
        await self._session._begin_operation()
        try:
            result = await self._stream_context.__aenter__()
        except BaseException:
            await asyncio.shield(self._session._end_operation())
            raise
        self._entered = True
        return result

    async def __aexit__(self, exc_type, exc, traceback) -> Any:
        if not self._entered:
            return None
        try:
            return await self._stream_context.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False
            await asyncio.shield(self._session._end_operation())


class AgentSession:
    """One Agent conversation bound to one immutable ResolvedModel and lease."""

    def __init__(self, agent: Agent, model_lease: ModelLease) -> None:
        self._agent = agent
        self._model_lease = model_lease
        self._resolved_model = model_lease.resolved
        self._loop = asyncio.get_running_loop()
        self._lock = asyncio.Lock()
        self._active_operations = 0
        self._closed = False

    @property
    def resolved_model(self) -> ResolvedModel:
        """Return the safe, immutable target snapshot; no credentials are exposed."""
        return self._resolved_model

    @property
    def closed(self) -> bool:
        return self._closed

    def _assert_loop(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise ProviderRuntimeLoopError(
                "AgentSession 不能跨事件循环使用"
            )

    async def _begin_operation(self) -> None:
        self._assert_loop()
        async with self._lock:
            if self._closed:
                raise AgentSessionClosedError("AgentSession 已关闭")
            self._active_operations += 1

    async def _end_operation(self) -> None:
        self._assert_loop()
        async with self._lock:
            if self._active_operations <= 0:
                raise RuntimeError("AgentSession 活动操作计数状态损坏")
            self._active_operations -= 1

    async def run(self, user_prompt: Any, **kwargs: Any) -> Any:
        """Run one turn without permitting a per-call model override."""
        if "model" in kwargs:
            raise ValueError("AgentSession 的模型目标已固定，不允许单次调用覆盖")
        await self._begin_operation()
        try:
            return await self._agent.run(user_prompt, **kwargs)
        finally:
            await asyncio.shield(self._end_operation())

    def run_stream(self, user_prompt: Any, **kwargs: Any) -> _ManagedStreamContext:
        """Stream one turn; the session lease remains active until stream exit."""
        if "model" in kwargs:
            raise ValueError("AgentSession 的模型目标已固定，不允许单次调用覆盖")
        return _ManagedStreamContext(
            self,
            self._agent.run_stream(user_prompt, **kwargs),
        )

    async def aclose(self) -> None:
        self._assert_loop()
        async with self._lock:
            if self._closed:
                return
            if self._active_operations:
                raise ActiveAgentOperationsError(
                    f"AgentSession 仍有 {self._active_operations} 个活动操作；结束后再关闭"
                )
            self._closed = True
        await self._model_lease.aclose()

    async def __aenter__(self) -> AgentSession:
        self._assert_loop()
        if self._closed:
            raise AgentSessionClosedError("AgentSession 已关闭")
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()


class AgentRuntime:
    """The sole application entry for creating fixed-route PydanticAI sessions."""

    def __init__(
        self,
        model_router: ModelRouter,
        provider_runtime: ProviderRuntime,
    ) -> None:
        self._model_router = model_router
        self._provider_runtime = provider_runtime
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closing = False
        self._closed = False

    def _assert_loop(self) -> None:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise ProviderRuntimeLoopError(
                "AgentRuntime 不能跨事件循环共享"
            )

    async def open_session(
        self,
        route: ModelRoute | str,
        *,
        agent_options: Mapping[str, Any] | None = None,
    ) -> AgentSession:
        """Resolve once, acquire one lease, then pin the Agent to that Model."""
        self._assert_loop()
        if self._closed or self._closing:
            raise ProviderRuntimeClosedError("AgentRuntime 已关闭或正在关闭")

        options = dict(agent_options or {})
        if "model" in options:
            raise ValueError("AgentRuntime 控制模型目标；agent_options 不允许传入 model")

        resolved = self._model_router.resolve(route)
        lease = await self._provider_runtime.acquire(resolved)
        try:
            agent = Agent(lease.model, **options)
        except BaseException:
            await lease.aclose()
            raise
        return AgentSession(agent, lease)

    async def aclose(self) -> None:
        self._assert_loop()
        if self._closed:
            return
        # Once shutdown is requested, reject new sessions even if active leases
        # require the caller to retry aclose() after existing sessions finish.
        self._closing = True
        await self._provider_runtime.aclose()
        self._closed = True
        self._closing = False

    async def __aenter__(self) -> AgentRuntime:
        self._assert_loop()
        if self._closed or self._closing:
            raise ProviderRuntimeClosedError("AgentRuntime 已关闭或正在关闭")
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()
