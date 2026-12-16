"""Application-owned PydanticAI sessions over fixed model routes and durable conversations."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from pydantic_ai import Agent, Conversation, capture_run_conversation
from pydantic_ai.conversation_store import ConversationStore
from pydantic_ai.exceptions import AgentRunError, RunCancelled

from bot.integrations.pydantic_ai_runtime import ModelLease, ProviderRuntime
from providers.errors import ProviderRuntimeClosedError, ProviderRuntimeLoopError
from providers.routing import ModelRoute, ModelRouter, ResolvedModel


class AgentSessionClosedError(RuntimeError):
    """An AgentSession was used after its model lease was released."""


class ActiveAgentOperationsError(RuntimeError):
    """A session cannot release its model lease while a run or stream is active."""


class ConversationPersistenceError(RuntimeError):
    """A completed or interrupted Agent turn could not be durably stored."""


_RESERVED_RUN_OPTIONS = {
    "model",
    "conversation",
    "message_history",
    "conversation_id",
    "deferred_tool_results",
}


class AgentSession:
    """One Agent conversation bound to an immutable model target and a stored Conversation."""

    def __init__(
        self,
        agent: Agent,
        model_lease: ModelLease,
        conversation: Conversation,
        conversation_store: ConversationStore,
        conversation_scope: str | None,
    ) -> None:
        self._agent = agent
        self._model_lease = model_lease
        self._resolved_model = model_lease.resolved
        self._conversation = conversation
        self._conversation_store = conversation_store
        self._conversation_scope = conversation_scope
        self._loop = asyncio.get_running_loop()
        self._lock = asyncio.Lock()
        self._turn_lock = asyncio.Lock()
        self._active_operations = 0
        self._closed = False
        self._persistence_failed = False

    @property
    def resolved_model(self) -> ResolvedModel:
        """Return the safe, immutable target snapshot; no credentials are exposed."""
        return self._resolved_model

    @property
    def conversation_id(self) -> str:
        """Stable identifier for reopening this conversation in another session."""
        return self._conversation.conversation_id

    @property
    def closed(self) -> bool:
        return self._closed

    def _assert_loop(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise ProviderRuntimeLoopError("AgentSession 不能跨事件循环使用")

    def _validate_run_options(self, kwargs: Mapping[str, Any]) -> None:
        forbidden = sorted(_RESERVED_RUN_OPTIONS.intersection(kwargs))
        if forbidden:
            raise ValueError(
                "AgentSession 管理模型路由和会话历史；不允许单次调用覆盖: "
                + ", ".join(forbidden)
            )

    async def _begin_operation(self) -> None:
        self._assert_loop()
        async with self._lock:
            if self._closed:
                raise AgentSessionClosedError("AgentSession 已关闭")
            if self._persistence_failed:
                raise ConversationPersistenceError(
                    "此前会话写入失败；请重新打开会话并从 SQLite 已提交状态恢复"
                )
            self._active_operations += 1

    async def _end_operation(self) -> None:
        self._assert_loop()
        async with self._lock:
            if self._active_operations <= 0:
                raise RuntimeError("AgentSession 活动操作计数状态损坏")
            self._active_operations -= 1

    async def _persist_result(self, result: Any) -> None:
        conversation = result.conversation
        try:
            await self._conversation_store.save(
                conversation,
                scope=self._conversation_scope,
            )
        except Exception as exc:
            self._persistence_failed = True
            raise ConversationPersistenceError(
                "Agent 回合已经结束，但会话持久化失败；为避免重复执行工具副作用，"
                "当前 AgentSession 已停止接受新回合。请重新加载持久化会话后处理。"
            ) from exc
        self._conversation = conversation

    async def _persist_partial_from_error(
        self,
        error: BaseException,
        captured_conversation: Conversation | None = None,
    ) -> None:
        conversation: Conversation | None = None
        if isinstance(error, asyncio.CancelledError):
            cancelled = RunCancelled.from_cancellation(error)
            if cancelled is not None:
                conversation = cancelled.conversation
        elif isinstance(error, AgentRunError):
            conversation = error.conversation

        if conversation is None:
            conversation = captured_conversation
        if conversation is None:
            return

        try:
            await asyncio.shield(
                self._conversation_store.save(
                    conversation,
                    scope=self._conversation_scope,
                )
            )
            self._conversation = conversation
        except Exception as persistence_error:
            self._persistence_failed = True
            error.add_note(
                "Bot could not persist the partial PydanticAI conversation "
                f"({type(persistence_error).__name__}); reopen from the last committed revision."
            )

    async def run(self, user_prompt: Any, **kwargs: Any) -> Any:
        """Run one conversational turn, automatically carrying and saving full Conversation state."""
        self._validate_run_options(kwargs)
        await self._begin_operation()
        try:
            async with self._turn_lock:
                with capture_run_conversation() as captured:
                    try:
                        result = await self._agent.run(
                            user_prompt,
                            conversation=self._conversation,
                            **kwargs,
                        )
                    except BaseException as error:
                        await self._persist_partial_from_error(
                            error,
                            captured.conversation,
                        )
                        raise
                await self._persist_result(result)
                return result
        finally:
            await asyncio.shield(self._end_operation())

    def run_stream(self, user_prompt: Any, **kwargs: Any) -> _ManagedStreamContext:
        """Stream a conversational turn; persist its settled Conversation on successful exit."""
        self._validate_run_options(kwargs)
        return _ManagedStreamContext(self, user_prompt, dict(kwargs))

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


class _ManagedStreamContext:
    """Keep the conversation turn lock and model lease alive for the full stream context."""

    def __init__(
        self,
        session: AgentSession,
        user_prompt: Any,
        run_options: Mapping[str, Any],
    ) -> None:
        self._session = session
        self._user_prompt = user_prompt
        self._run_options = dict(run_options)
        self._stream_context: Any = None
        self._entered = False
        self._streamed: Any = None
        self._capture_context: Any = None
        self._captured_conversation: Any = None

    async def __aenter__(self) -> Any:
        if self._entered:
            raise RuntimeError("同一个 Agent Stream Context 不能重复进入")
        await self._session._begin_operation()
        try:
            await self._session._turn_lock.acquire()
        except BaseException:
            await asyncio.shield(self._session._end_operation())
            raise
        self._capture_context = capture_run_conversation()
        self._captured_conversation = self._capture_context.__enter__()
        try:
            self._stream_context = self._session._agent.run_stream(
                self._user_prompt,
                conversation=self._session._conversation,
                **self._run_options,
            )
            self._streamed = await self._stream_context.__aenter__()
        except BaseException as error:
            await self._session._persist_partial_from_error(
                error,
                self._captured_conversation.conversation,
            )
            self._capture_context.__exit__(type(error), error, error.__traceback__)
            self._capture_context = None
            self._session._turn_lock.release()
            await asyncio.shield(self._session._end_operation())
            raise
        self._entered = True
        return self._streamed

    async def __aexit__(self, exc_type, exc, traceback) -> Any:
        if not self._entered:
            return None
        try:
            try:
                exit_result = await self._stream_context.__aexit__(exc_type, exc, traceback)
            except BaseException as error:
                await self._session._persist_partial_from_error(
                    error,
                    self._captured_conversation.conversation,
                )
                raise

            # PydanticAI may attach partial run state to the exception supplied
            # to __aexit__ without re-raising it from the stream context manager.
            # Inspect that original exception after PydanticAI has completed its
            # teardown, so cancellation still propagates while partial history
            # is committed before the session operation is released.
            if exc is not None:
                await self._session._persist_partial_from_error(
                    exc,
                    self._captured_conversation.conversation,
                )
                return exit_result

            # PydanticAI exposes a settled AgentRunResult only when the stream
            # has reached a complete result. Failed/interrupted exits are
            # captured from the exception path above and keep their original
            # cancellation/error semantics.
            try:
                result = self._streamed.result
            except Exception as stream_result_error:
                self._session._persistence_failed = True
                raise ConversationPersistenceError(
                    "流式回合未产生可持久化的完整 Conversation；为避免后续回合基于旧历史执行，"
                    "当前会话已停止接受新回合。请重新打开并检查最后一次已提交状态。"
                ) from stream_result_error
            else:
                await self._session._persist_result(result)
            return exit_result
        finally:
            self._entered = False
            if self._capture_context is not None:
                self._capture_context.__exit__(exc_type, exc, traceback)
                self._capture_context = None
                self._captured_conversation = None
            self._session._turn_lock.release()
            await asyncio.shield(self._session._end_operation())


class AgentRuntime:
    """The sole application entry for creating fixed-route PydanticAI sessions."""

    def __init__(
        self,
        model_router: ModelRouter,
        provider_runtime: ProviderRuntime,
        conversation_store: ConversationStore | None = None,
        *,
        conversation_scope: str | None = "local-user",
    ) -> None:
        self._model_router = model_router
        self._provider_runtime = provider_runtime
        if conversation_store is None:
            from pydantic_ai.conversation_store import InMemoryConversationStore

            conversation_store = InMemoryConversationStore()
        self._conversation_store = conversation_store
        self._conversation_scope = conversation_scope
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closing = False
        self._closed = False

    def _assert_loop(self) -> None:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise ProviderRuntimeLoopError("AgentRuntime 不能跨事件循环共享")

    async def open_session(
        self,
        route: ModelRoute | str,
        *,
        conversation_id: str | None = None,
        agent_options: Mapping[str, Any] | None = None,
    ) -> AgentSession:
        """Resolve the model once and load or create the requested conversation."""
        self._assert_loop()
        if self._closed or self._closing:
            raise ProviderRuntimeClosedError("AgentRuntime 已关闭或正在关闭")

        options = dict(agent_options or {})
        if "model" in options:
            raise ValueError("AgentRuntime 控制模型目标；agent_options 不允许传入 model")
        if conversation_id is not None and not conversation_id.strip():
            raise ValueError("conversation_id 不能为空")

        resolved = self._model_router.resolve(route)
        if conversation_id is None:
            conversation = Conversation()
        else:
            conversation = await self._conversation_store.load(
                conversation_id,
                scope=self._conversation_scope,
            )
            if conversation is None:
                conversation = Conversation(conversation_id=conversation_id)

        lease = await self._provider_runtime.acquire(resolved)
        try:
            agent = Agent(lease.model, **options)
        except BaseException:
            await lease.aclose()
            raise
        return AgentSession(
            agent,
            lease,
            conversation,
            self._conversation_store,
            self._conversation_scope,
        )

    async def aclose(self) -> None:
        self._assert_loop()
        if self._closed:
            return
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
