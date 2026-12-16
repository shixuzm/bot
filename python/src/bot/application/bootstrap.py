"""Application composition root for Bot model sessions."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from bot.integrations.pydantic_ai_runtime import ProviderRuntime
from bot.storage.config_repo import ConfigRepository
from bot.storage.sqlite_conversation_store import SQLiteConversationStore
from pydantic_ai.conversation_store import ConversationStore
from providers.errors import ProviderRuntimeClosedError, ProviderRuntimeLoopError
from providers.routing import ModelRoute, ModelRouter

from .agent_runtime import AgentRuntime, AgentSession


class BotApplication:
    """Owns the repository, ProviderRuntime and the sole Agent session entry.

    Shutdown is graceful: requesting shutdown blocks new sessions but never
    cancels existing sessions. Call aclose() again after they release leases.
    """

    def __init__(
        self,
        repository: ConfigRepository | None = None,
        *,
        provider_runtime: ProviderRuntime | None = None,
        provider_runtime_options: Mapping[str, Any] | None = None,
        conversation_store: ConversationStore | None = None,
        conversation_scope: str | None = "local-user",
    ) -> None:
        options = dict(provider_runtime_options or {})
        if provider_runtime is not None and options:
            raise ValueError(
                "注入 ProviderRuntime 时不能同时传入 provider_runtime_options"
            )

        self._repository = repository or ConfigRepository()
        self._provider_runtime = provider_runtime or ProviderRuntime(
            self._repository,
            **options,
        )
        self._conversation_store = (
            conversation_store
            if conversation_store is not None
            else SQLiteConversationStore(self._repository.config_dir / "conversations.sqlite3")
        )
        self._agent_runtime = AgentRuntime(
            ModelRouter(self._repository, route_reader=self._repository),
            self._provider_runtime,
            self._conversation_store,
            conversation_scope=conversation_scope,
        )
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closing = False
        self._closed = False

    def _assert_loop(self) -> None:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise ProviderRuntimeLoopError("BotApplication 不能跨事件循环共享")

    async def open_session(
        self,
        route: ModelRoute | str,
        *,
        conversation_id: str | None = None,
        agent_options: Mapping[str, Any] | None = None,
    ) -> AgentSession:
        """Open a session from a persisted Route; resolve its model exactly once."""
        self._assert_loop()
        if self._closing or self._closed:
            raise ProviderRuntimeClosedError(
                "BotApplication 已关闭或正在关闭；拒绝创建新会话"
            )
        return await self._agent_runtime.open_session(
            route,
            conversation_id=conversation_id,
            agent_options=agent_options,
        )

    async def aclose(self) -> None:
        """Begin or retry graceful shutdown without cancelling active sessions."""
        self._assert_loop()
        if self._closed:
            return
        self._closing = True
        await self._agent_runtime.aclose()
        self._closed = True
        self._closing = False

    async def __aenter__(self) -> BotApplication:
        self._assert_loop()
        if self._closing or self._closed:
            raise ProviderRuntimeClosedError(
                "BotApplication 已关闭或正在关闭"
            )
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.aclose()
