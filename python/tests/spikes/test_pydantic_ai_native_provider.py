"""Comparison baseline for the PydanticAI native OpenAI-compatible path.

This is a test-only baseline for candidate A, not the Bot ModelClient bridge and
not a production model execution path. Tests use local HTTP mocks only.
"""

import asyncio
import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx2 as httpx
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.domain.models import ModelMeta, ProviderProfile, ProviderProtocol
from bot.storage.config_repo import ConfigRepository
from providers.credentials import ProviderCredentials
from providers.routing import ModelRoute, ModelRouter
from bot.integrations.pydantic_ai_runtime import ProviderRuntime
from bot.application.agent_runtime import ActiveAgentOperationsError, AgentRuntime
from bot.application import BotApplication
from providers.errors import ActiveProviderLeasesError, ProviderRuntimeClosedError


class _TrackingAsyncByteStream(httpx.AsyncByteStream):
    """Wrap one response body and record when the consumer closes it."""

    def __init__(self, wrapped: httpx.AsyncByteStream, on_close) -> None:
        self._wrapped = wrapped
        self._on_close = on_close

    async def __aiter__(self):
        async for chunk in self._wrapped:
            yield chunk

    async def aclose(self) -> None:
        try:
            await self._wrapped.aclose()
        finally:
            self._on_close()


class _TrackingAsyncTransport(httpx.AsyncBaseTransport):
    """Observe closure of the response stream for the cancel-demo request."""

    def __init__(self, close_observed: asyncio.Event) -> None:
        self._inner = httpx.AsyncHTTPTransport()
        self._close_observed = close_observed

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = await request.aread()
        response = await self._inner.handle_async_request(request)
        if b"cancel-demo" in body:
            response.stream = _TrackingAsyncByteStream(response.stream, self._close_observed.set)
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


class MockChatServer:
    """A small independent OpenAI Chat Completions HTTP server."""

    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.requests: list[dict] = []
        self.request_headers: list[dict[str, str]] = []
        self.lock = threading.Lock()
        self.two_requests_received = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args) -> None:
                return

            def do_POST(self) -> None:
                if self.path != "/v1/chat/completions":
                    self.send_error(404)
                    return

                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length))
                headers = {key.lower(): value for key, value in self.headers.items()}
                with owner.lock:
                    owner.requests.append(payload)
                    owner.request_headers.append(headers)
                    if len(owner.requests) >= 2:
                        owner.two_requests_received.set()

                # Response behaviour is selected by the current turn, not by
                # every prior user prompt carried in the same conversation.
                current_user_messages = [
                    message
                    for message in payload.get("messages", [])
                    if message.get("role") == "user"
                ]
                prompt = (
                    str(current_user_messages[-1].get("content") or "")
                    if current_user_messages
                    else ""
                )

                if payload.get("stream"):
                    owner._send_stream(self, prompt)
                elif "error-demo" in prompt:
                    owner._send_json(
                        self,
                        {"error": {"message": "mock upstream unavailable"}},
                        status=503,
                    )
                elif "timeout-demo" in prompt:
                    time.sleep(0.25)
                    owner._send_json(
                        self,
                        owner._completion(
                            message={"role": "assistant", "content": owner.response_text},
                            finish_reason="stop",
                        ),
                    )
                elif "tool-demo" in prompt and not any(
                    message.get("role") == "tool"
                    for message in payload.get("messages", [])
                ):
                    owner._send_json(
                        self,
                        owner._completion(
                            message={
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_add_numbers",
                                        "type": "function",
                                        "function": {
                                            "name": "add_numbers",
                                            "arguments": '{"a": 2, "b": 3}',
                                        },
                                    }
                                ],
                            },
                            finish_reason="tool_calls",
                        ),
                    )
                else:
                    if "concurrent-normal" in prompt:
                        time.sleep(0.25)
                    content = (
                        "tool-result-received"
                        if "tool-demo" in prompt
                        and any(
                            message.get("role") == "tool"
                            for message in payload.get("messages", [])
                        )
                        else owner.response_text
                    )
                    owner._send_json(
                        self,
                        owner._completion(
                            message={"role": "assistant", "content": content},
                            finish_reason="stop",
                        ),
                    )

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address
        return f"http://{host}:{port}/v1"

    @property
    def request_count(self) -> int:
        with self.lock:
            return len(self.requests)

    @staticmethod
    def _completion(message: dict, finish_reason: str) -> dict:
        return {
            "id": "chatcmpl-spike",
            "object": "chat.completion",
            "created": 1_700_000_000,
            "model": "mock-model",
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": 4,
                "completion_tokens": 2,
                "total_tokens": 6,
            },
        }

    @staticmethod
    def _send_json(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Connection", "close")
        handler.end_headers()
        handler.close_connection = True
        try:
            handler.wfile.write(body)
            handler.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_stream(self, handler: BaseHTTPRequestHandler, prompt: str) -> None:
        first_text = "partial" if "cancel-demo" in prompt else self.response_text[:4]
        second_text = "" if "cancel-demo" in prompt else self.response_text[4:]
        events = [
            {
                "id": "chatcmpl-stream",
                "object": "chat.completion.chunk",
                "created": 1_700_000_000,
                "model": "mock-model",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant", "content": first_text},
                        "finish_reason": None,
                    }
                ],
            }
        ]
        if second_text:
            events.append(
                {
                    "id": "chatcmpl-stream",
                    "object": "chat.completion.chunk",
                    "created": 1_700_000_000,
                    "model": "mock-model",
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": second_text},
                            "finish_reason": None,
                        }
                    ],
                }
            )
        events.extend(
            [
                {
                    "id": "chatcmpl-stream",
                    "object": "chat.completion.chunk",
                    "created": 1_700_000_000,
                    "model": "mock-model",
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                },
                {
                    "id": "chatcmpl-stream",
                    "object": "chat.completion.chunk",
                    "created": 1_700_000_000,
                    "model": "mock-model",
                    "choices": [],
                    "usage": {
                        "prompt_tokens": 4,
                        "completion_tokens": 2,
                        "total_tokens": 6,
                    },
                },
            ]
        )
        encoded = [
            f"data: {json.dumps(event)}\n\n".encode("utf-8")
            for event in events
        ]
        encoded.append(b"data: [DONE]\n\n")
        body_length = sum(len(item) for item in encoded)

        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream")
        handler.send_header("Cache-Control", "no-cache")
        handler.send_header("Content-Length", str(body_length))
        handler.send_header("Connection", "close")
        handler.end_headers()
        handler.close_connection = True

        try:
            handler.wfile.write(encoded[0])
            handler.wfile.flush()
            if "disconnect-demo" in prompt:
                # Deliberately close before the declared Content-Length and [DONE].
                handler.close_connection = True
                return
            if "cancel-demo" in prompt:
                # Let the test cancel the consumer, then probe the peer connection.
                time.sleep(0.2)
            for item in encoded[1:]:
                handler.wfile.write(item)
                handler.wfile.flush()
                time.sleep(0.01)
        except (BrokenPipeError, ConnectionResetError):
            # Peer closure is expected when a streaming consumer is cancelled.
            pass

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class PydanticAINativeProviderBaselineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.servers: list[MockChatServer] = []
        self.clients: list[AsyncOpenAI] = []

    async def asyncTearDown(self) -> None:
        for client in self.clients:
            await client.close()
        for server in self.servers:
            server.stop()

    def make_agent(
        self,
        server: MockChatServer,
        profile_name: str,
        api_key: str,
        timeout: float = 5,
        http_client: httpx.AsyncClient | None = None,
    ) -> Agent:
        client = AsyncOpenAI(
            base_url=server.base_url,
            api_key=api_key,
            default_headers={"X-Bot-Profile": profile_name},
            timeout=timeout,
            max_retries=0,
            http_client=http_client,
        )
        self.clients.append(client)
        provider = OpenAICompatibleProvider(
            profile_name,
            openai_client=client,
        )
        model = OpenAIChatModel("mock-model", provider=provider)
        return Agent(model)

    def make_agent_from_profile(
        self,
        profile: ProviderProfile,
        repository: ConfigRepository,
    ) -> tuple[Agent, ProviderCredentials]:
        """Build candidate A only from Bot-owned Profile and credential boundaries."""
        initial_credentials = repository.get_credentials(profile.id)

        async def resolve_api_key() -> str:
            # OpenAI SDK 3.65.0 supports an async API-key provider, called per request.
            # This keeps secret rotation live without changing the fixed model target.
            current_credentials = repository.get_credentials(profile.id)
            if not current_credentials.api_key:
                raise RuntimeError("Provider 凭据缺失")
            return current_credentials.api_key

        if not profile.default_model_id:
            raise ValueError("Profile 未配置 default_model_id")
        client = AsyncOpenAI(
            base_url=profile.base_url,
            api_key=resolve_api_key,
            default_headers=dict(initial_credentials.headers),
            timeout=5,
            max_retries=0,
        )
        self.clients.append(client)
        provider = OpenAICompatibleProvider(
            profile.name,
            openai_client=client,
        )
        model = OpenAIChatModel(profile.default_model_id, provider=provider)
        return Agent(model), initial_credentials

    def make_server(self, response_text: str) -> MockChatServer:
        server = MockChatServer(response_text)
        self.servers.append(server)
        return server

    async def test_two_independent_targets_and_external_client_ownership(self) -> None:
        server_a = self.make_server("response-from-a")
        server_b = self.make_server("response-from-b")
        agent_a = self.make_agent(server_a, "profile-a", "sk-test-profile-a")
        agent_b = self.make_agent(server_b, "profile-b", "sk-test-profile-b")

        async with agent_a:
            result_a = await agent_a.run("server-a")
        # Leaving the Agent context must not close the externally supplied AsyncOpenAI client.
        result_a_again = await agent_a.run("server-a-again")
        result_b = await agent_b.run("server-b")

        self.assertEqual(result_a.output, "response-from-a")
        self.assertEqual(result_a_again.output, "response-from-a")
        self.assertEqual(result_b.output, "response-from-b")
        self.assertEqual(server_a.request_count, 2)
        self.assertEqual(server_b.request_count, 1)
        self.assertEqual(
            server_a.request_headers[0]["authorization"],
            "Bearer sk-test-profile-a",
        )
        self.assertEqual(
            server_a.request_headers[0]["x-bot-profile"],
            "profile-a",
        )
        self.assertEqual(
            server_b.request_headers[0]["x-bot-profile"],
            "profile-b",
        )

    async def test_bot_profile_credentials_are_injected_and_route_is_fixed(self) -> None:
        server_a = self.make_server("response-from-profile-a")
        server_b = self.make_server("response-from-profile-b")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="profile-a",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server_a.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-profile-initial",
                    headers={"X-Bot-Profile": "profile-a"},
                ),
            )
            resolved_profile = repository.get_profile(profile.id)
            self.assertIsNotNone(resolved_profile)
            agent_a, resolved_credentials = self.make_agent_from_profile(
                resolved_profile,
                repository,
            )

            self.assertNotIn("sk-profile-initial", repr(resolved_credentials))
            self.assertNotIn(
                "sk-profile-initial",
                json.dumps(resolved_credentials.model_dump(mode="json")),
            )

            async with agent_a:
                first = await agent_a.run("profile-first-request")

            # Credential rotation is visible to the same client through the SDK's
            # per-request async API-key callback; the endpoint remains unchanged.
            repository.save_profile(
                resolved_profile,
                credentials=ProviderCredentials(
                    api_key="sk-profile-rotated",
                    headers={"X-Bot-Profile": "profile-a"},
                ),
            )
            second = await agent_a.run("profile-after-credential-rotation")

            # Updating the stored Profile must not mutate an already-resolved Model.
            resolved_profile.base_url = server_b.base_url
            repository.save_profile(resolved_profile)
            third = await agent_a.run("profile-after-route-change")

            # Only an explicit re-resolution constructs a Model for the new target.
            updated_profile = repository.get_profile(profile.id)
            agent_b, _ = self.make_agent_from_profile(updated_profile, repository)
            fourth = await agent_b.run("profile-after-explicit-reresolve")

            self.assertEqual(first.output, "response-from-profile-a")
            self.assertEqual(second.output, "response-from-profile-a")
            self.assertEqual(third.output, "response-from-profile-a")
            self.assertEqual(fourth.output, "response-from-profile-b")
            self.assertEqual(server_a.request_count, 3)
            self.assertEqual(server_b.request_count, 1)
            self.assertEqual(
                [item["authorization"] for item in server_a.request_headers],
                [
                    "Bearer sk-profile-initial",
                    "Bearer sk-profile-rotated",
                    "Bearer sk-profile-rotated",
                ],
            )
            self.assertEqual(
                server_b.request_headers[0]["authorization"],
                "Bearer sk-profile-rotated",
            )

            # Revocation fails closed before any request reaches the old target.
            repository.save_profile(
                updated_profile,
                credentials=ProviderCredentials(
                    api_key="",
                    headers={"X-Bot-Profile": "profile-a"},
                ),
            )
            with self.assertRaisesRegex(RuntimeError, "Provider 凭据缺失"):
                await agent_b.run("profile-after-credential-revocation")
            self.assertEqual(server_b.request_count, 1)

    async def test_provider_runtime_shares_leases_and_keeps_route_snapshot(self) -> None:
        server_a = self.make_server("runtime-profile-a")
        server_b = self.make_server("runtime-profile-b")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="runtime-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server_a.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-runtime-initial",
                    headers={"X-Bot-Profile": "initial-header"},
                ),
            )

            router = ModelRouter(repository)
            resolved_a = router.resolve(ModelRoute(profile_id=profile.id))
            runtime = ProviderRuntime(repository)

            async with runtime:
                async with await runtime.acquire(resolved_a) as lease_a1:
                    async with await runtime.acquire(resolved_a) as lease_a2:
                        self.assertEqual(runtime.active_client_count, 1)
                        self.assertEqual(runtime.active_lease_count, 2)

                        agent_a1 = Agent(lease_a1.model)
                        agent_a2 = Agent(lease_a2.model)
                        first = await agent_a1.run("runtime-first-request")

                        # API Key is refreshed per request; custom headers remain
                        # bound to the acquired target snapshot.
                        repository.save_profile(
                            profile,
                            credentials=ProviderCredentials(
                                api_key="sk-runtime-rotated",
                                headers={"X-Bot-Profile": "rotated-header"},
                            ),
                        )
                        second = await agent_a2.run("runtime-after-key-rotation")

                        profile.base_url = server_b.base_url
                        repository.save_profile(profile)
                        third = await agent_a1.run("runtime-after-profile-change")

                        resolved_b = router.resolve(ModelRoute(profile_id=profile.id))
                        async with await runtime.acquire(resolved_b) as lease_b:
                            self.assertEqual(runtime.active_client_count, 2)
                            agent_b = Agent(lease_b.model)
                            fourth = await agent_b.run("runtime-after-explicit-reresolve")

                            # Releasing lease A1 must not close the shared Client
                            # while lease A2 is still active.
                            await lease_a1.aclose()
                            self.assertEqual(runtime.active_client_count, 2)
                            fifth = await agent_a2.run("runtime-after-sibling-release")

                            repository.save_profile(
                                profile,
                                credentials=ProviderCredentials(
                                    api_key="",
                                    headers={"X-Bot-Profile": "revoked-header"},
                                ),
                            )
                            with self.assertRaises(Exception):
                                await agent_b.run("runtime-after-credential-revocation")
                            self.assertEqual(server_b.request_count, 1)

                        self.assertEqual(first.output, "runtime-profile-a")
                        self.assertEqual(second.output, "runtime-profile-a")
                        self.assertEqual(third.output, "runtime-profile-a")
                        self.assertEqual(fourth.output, "runtime-profile-b")
                        self.assertEqual(fifth.output, "runtime-profile-a")
                        self.assertEqual(server_a.request_count, 4)
                        self.assertEqual(server_b.request_count, 1)
                        self.assertEqual(
                            [item["authorization"] for item in server_a.request_headers],
                            [
                                "Bearer sk-runtime-initial",
                                "Bearer sk-runtime-rotated",
                                "Bearer sk-runtime-rotated",
                                "Bearer sk-runtime-rotated",
                            ],
                        )
                        self.assertEqual(
                            [item["x-bot-profile"] for item in server_a.request_headers],
                            ["initial-header"] * 4,
                        )
                        self.assertEqual(
                            server_b.request_headers[0]["authorization"],
                            "Bearer sk-runtime-rotated",
                        )
                        self.assertEqual(
                            server_b.request_headers[0]["x-bot-profile"],
                            "rotated-header",
                        )

    async def test_active_session_never_sends_new_target_key_to_old_provider(self) -> None:
        server_a = self.make_server("provider-a-response")
        server_b = self.make_server("provider-b-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="credential-target-binding",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server_a.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-provider-a",
                    headers={"X-Bot-Profile": "provider-a"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            agent_runtime = AgentRuntime(
                ModelRouter(repository, route_reader=repository),
                ProviderRuntime(repository),
            )

            async with agent_runtime:
                async with await agent_runtime.open_session(route.id) as old_session:
                    first = await old_session.run("first-provider-a-request")
                    self.assertEqual(first.output, "provider-a-response")

                    # Change both the endpoint and its credential atomically.
                    profile.base_url = server_b.base_url
                    repository.save_profile(
                        profile,
                        credentials=ProviderCredentials(
                            api_key="sk-provider-b",
                            headers={"X-Bot-Profile": "provider-b"},
                        ),
                    )

                    # The existing session remains pinned to A and must keep A's
                    # original key rather than receiving B's newly stored key.
                    second = await old_session.run("second-provider-a-request")
                    self.assertEqual(second.output, "provider-a-response")

                async with await agent_runtime.open_session(route.id) as new_session:
                    third = await new_session.run("first-provider-b-request")
                    self.assertEqual(third.output, "provider-b-response")

            self.assertEqual(server_a.request_count, 2)
            self.assertEqual(server_b.request_count, 1)
            self.assertEqual(
                [item["authorization"] for item in server_a.request_headers],
                ["Bearer sk-provider-a", "Bearer sk-provider-a"],
            )
            self.assertEqual(
                server_b.request_headers[0]["authorization"],
                "Bearer sk-provider-b",
            )
            self.assertEqual(
                [item["x-bot-profile"] for item in server_a.request_headers],
                ["provider-a", "provider-a"],
            )
            self.assertEqual(
                server_b.request_headers[0]["x-bot-profile"],
                "provider-b",
            )

    async def test_agent_runtime_pins_one_route_for_tools_runs_and_streams(self) -> None:
        server_a = self.make_server("runtime-profile-a")
        server_b = self.make_server("runtime-profile-b")

        class CountingProfileReader:
            def __init__(self, repository: ConfigRepository) -> None:
                self.repository = repository
                self.calls = 0

            def get_profile(self, profile_id: str):
                self.calls += 1
                return self.repository.get_profile(profile_id)

        def add_numbers(a: int, b: int) -> int:
            return a + b

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="agent-runtime-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server_a.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-agent-runtime",
                    headers={"X-Bot-Profile": "agent-runtime"},
                ),
            )

            route = repository.save_route(ModelRoute(profile_id=profile.id))
            reader = CountingProfileReader(repository)
            router = ModelRouter(reader, route_reader=repository)
            provider_runtime = ProviderRuntime(repository)
            agent_runtime = AgentRuntime(router, provider_runtime)

            async with agent_runtime:
                async with await agent_runtime.open_session(
                    route.id,
                    agent_options={"tools": [add_numbers]},
                ) as session:
                    self.assertEqual(reader.calls, 1)
                    self.assertEqual(session.resolved_model.base_url, server_a.base_url)

                    tool_result = await session.run("tool-demo")
                    self.assertEqual(tool_result.output, "tool-result-received")

                    normal_result = await session.run("agent-runtime-normal")
                    self.assertEqual(normal_result.output, "runtime-profile-a")

                    with self.assertRaises(ValueError):
                        await session.run("must-not-override", model="other:model")

                    async with session.run_stream("agent-runtime-stream") as streamed:
                        with self.assertRaises(ActiveAgentOperationsError):
                            await session.aclose()
                        chunks = [
                            chunk async for chunk in streamed.stream_text(delta=True)
                        ]
                    self.assertEqual("".join(chunks), "runtime-profile-a")

                    # A live session keeps its original target despite Profile edits.
                    profile.base_url = server_b.base_url
                    repository.save_profile(profile)
                    after_update = await session.run("agent-runtime-after-profile-update")
                    self.assertEqual(after_update.output, "runtime-profile-a")
                    self.assertEqual(reader.calls, 1)

                # A new session explicitly resolves the changed Profile once.
                async with await agent_runtime.open_session(route.id) as next_session:
                    self.assertEqual(reader.calls, 2)
                    self.assertEqual(
                        next_session.resolved_model.base_url,
                        server_b.base_url,
                    )
                    next_result = await next_session.run("agent-runtime-new-target")
                    self.assertEqual(next_result.output, "runtime-profile-b")

            self.assertEqual(server_a.request_count, 5)
            self.assertEqual(server_b.request_count, 1)

            with self.assertRaises(ProviderRuntimeClosedError):
                await agent_runtime.open_session(route)

    async def test_agent_runtime_shutdown_blocks_new_sessions_without_cancelling_existing(self) -> None:
        server = self.make_server("agent-runtime-shutdown-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="agent-runtime-shutdown-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(api_key="sk-agent-runtime-shutdown"),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            agent_runtime = AgentRuntime(
                ModelRouter(repository, route_reader=repository),
                ProviderRuntime(repository),
            )

            session = await agent_runtime.open_session(route.id)
            with self.assertRaises(ActiveProviderLeasesError):
                await agent_runtime.aclose()

            # Shutdown blocks new sessions but does not cancel an existing one.
            with self.assertRaises(ProviderRuntimeClosedError):
                await agent_runtime.open_session(route.id)

            result = await session.run("agent-runtime-shutdown-existing-session")
            self.assertEqual(result.output, "agent-runtime-shutdown-response")

            await session.aclose()
            await agent_runtime.aclose()
            with self.assertRaises(ProviderRuntimeClosedError):
                await agent_runtime.open_session(route.id)

    async def test_agent_runtime_cancelling_one_stream_keeps_sibling_session_alive(self) -> None:
        server = self.make_server("cancel-runtime-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="cancel-runtime-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-cancel-runtime",
                    headers={"X-Bot-Profile": "cancel-runtime"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            provider_runtime = ProviderRuntime(repository)
            conversation_store = InMemoryConversationStore()
            agent_runtime = AgentRuntime(
                ModelRouter(repository, route_reader=repository),
                provider_runtime,
                conversation_store,
            )

            async with agent_runtime:
                async with await agent_runtime.open_session(route.id) as session_a:
                    cancelled_conversation_id = session_a.conversation_id
                    async with await agent_runtime.open_session(route.id) as session_b:
                        self.assertEqual(provider_runtime.active_client_count, 1)
                        self.assertEqual(provider_runtime.active_lease_count, 2)

                        first_chunk_received = asyncio.Event()

                        async def consume_cancelled_stream() -> None:
                            async with session_a.run_stream("cancel-demo") as streamed:
                                async for _chunk in streamed.stream_text(delta=True):
                                    first_chunk_received.set()
                                    await asyncio.sleep(10)

                        task_a = asyncio.create_task(consume_cancelled_stream())
                        task_b = None
                        try:
                            await asyncio.wait_for(first_chunk_received.wait(), timeout=2)
                            task_b = asyncio.create_task(
                                session_b.run("concurrent-normal")
                            )
                            received_both = await asyncio.to_thread(
                                server.two_requests_received.wait,
                                2,
                            )
                            self.assertTrue(received_both)

                            task_a.cancel()
                            with self.assertRaises(asyncio.CancelledError):
                                await task_a

                            # A cancelled stream keeps its partial history while
                            # the independent sibling session remains usable.
                            partial_conversation = await conversation_store.load(
                                cancelled_conversation_id,
                                scope="local-user",
                            )
                            self.assertIsNotNone(partial_conversation)
                            self.assertTrue(
                                any(
                                    "cancel-demo" in str(getattr(part, "content", ""))
                                    for message in partial_conversation.messages
                                    for part in message.parts
                                )
                            )

                            sibling_result = await task_b
                            self.assertEqual(
                                sibling_result.output,
                                "cancel-runtime-response",
                            )

                            # Releasing A after its stream cancellation must not
                            # close the shared Client while session B still owns a lease.
                            await session_a.aclose()
                            self.assertEqual(provider_runtime.active_client_count, 1)
                            after_release = await session_b.run("after-sibling-release")
                            self.assertEqual(
                                after_release.output,
                                "cancel-runtime-response",
                            )
                            self.assertEqual(server.request_count, 3)
                        finally:
                            for task in (task_a, task_b):
                                if task is not None and not task.done():
                                    task.cancel()
                            await asyncio.gather(
                                *(task for task in (task_a, task_b) if task is not None),
                                return_exceptions=True,
                            )

    async def test_agent_runtime_persists_conversation_when_tool_raises_plain_exception(self) -> None:
        server = self.make_server("unused")

        def add_numbers(a: int, b: int) -> int:
            raise RuntimeError("synthetic tool execution failure")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="tool-error-conversation-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-tool-error-conversation",
                    headers={"X-Bot-Profile": "tool-error-conversation"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            conversation_store = InMemoryConversationStore()
            agent_runtime = AgentRuntime(
                ModelRouter(repository, route_reader=repository),
                ProviderRuntime(repository),
                conversation_store,
            )

            async with agent_runtime:
                async with await agent_runtime.open_session(
                    route.id,
                    agent_options={"tools": [add_numbers]},
                ) as session:
                    conversation_id = session.conversation_id
                    with self.assertRaisesRegex(RuntimeError, "synthetic tool execution failure"):
                        await session.run("tool-demo")

                    partial = await conversation_store.load(
                        conversation_id,
                        scope="local-user",
                    )
                    self.assertIsNotNone(partial)
                    self.assertTrue(
                        any(
                            "tool-demo" in str(getattr(part, "content", ""))
                            for message in partial.messages
                            for part in message.parts
                        )
                    )

    async def test_native_agent_executes_tool_calls_and_preserves_usage(self) -> None:
        server = self.make_server("unused")
        agent = self.make_agent(server, "profile-tools", "sk-test-tools")

        @agent.tool_plain
        def add_numbers(a: int, b: int) -> int:
            return a + b

        result = await agent.run("tool-demo: add 2 and 3")

        self.assertEqual(result.output, "tool-result-received")
        self.assertEqual(server.request_count, 2)
        self.assertIn("tools", server.requests[0])
        self.assertTrue(
            any(message.get("role") == "tool" for message in server.requests[1]["messages"])
        )
        self.assertGreater(result.usage().requests, 0)
        self.assertGreater(result.usage().input_tokens, 0)

    async def test_native_streaming_parses_text_terminal_and_usage(self) -> None:
        server = self.make_server("streamed-response")
        agent = self.make_agent(server, "profile-stream", "sk-test-stream")

        async with agent.run_stream("stream-demo") as streamed:
            deltas = [
                delta
                async for delta in streamed.stream_text(delta=True)
            ]
            output = await streamed.get_output()
            usage = streamed.usage()

        self.assertEqual(output, "streamed-response")
        self.assertEqual("".join(deltas), "streamed-response")
        self.assertGreater(usage.input_tokens, 0)
        self.assertGreater(usage.output_tokens, 0)

    async def test_cancelling_one_stream_does_not_cancel_sibling_request(self) -> None:
        server = self.make_server("concurrent-response")
        stream_closed = asyncio.Event()
        http_client = httpx.AsyncClient(
            transport=_TrackingAsyncTransport(stream_closed),
            timeout=5,
        )
        self.addAsyncCleanup(http_client.aclose)
        agent = self.make_agent(
            server,
            "profile-concurrent",
            "sk-test-concurrent",
            http_client=http_client,
        )
        first_delta = asyncio.Event()

        async def consume_slow_stream() -> None:
            async with agent.run_stream("cancel-demo") as streamed:
                async for delta in streamed.stream_text(delta=True):
                    if delta:
                        first_delta.set()
                        await asyncio.sleep(10)

        task_a = asyncio.create_task(consume_slow_stream())
        await asyncio.wait_for(first_delta.wait(), timeout=3)
        task_b = asyncio.create_task(agent.run("concurrent-normal"))
        received = await asyncio.to_thread(server.two_requests_received.wait, 3)
        self.assertTrue(received, "第二个并发请求没有到达 Mock 服务")

        task_a.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task_a

        # Observe the client-side response lifecycle directly. This is deterministic
        # and does not depend on TCP buffering or when the server next writes.
        await asyncio.wait_for(stream_closed.wait(), timeout=3)

        result_b = await asyncio.wait_for(task_b, timeout=3)
        self.assertEqual(result_b.output, "concurrent-response")
        self.assertFalse(task_b.cancelled())
        # The same shared client remains usable after the first request is cancelled.
        follow_up = await agent.run("after-cancel")
        self.assertEqual(follow_up.output, "concurrent-response")

    async def test_sdk_retry_is_disabled_for_bot_owned_retry_policy(self) -> None:
        server = self.make_server("unused")
        agent = self.make_agent(server, "profile-errors", "sk-test-errors")

        with self.assertRaises(Exception) as raised:
            await agent.run("error-demo")

        self.assertNotIn("sk-test-errors", str(raised.exception))
        self.assertEqual(server.request_count, 1)

    async def test_request_timeout_is_bounded_by_client_policy(self) -> None:
        server = self.make_server("unused")
        agent = self.make_agent(
            server,
            "profile-timeout",
            "sk-test-timeout",
            timeout=0.05,
        )

        with self.assertRaises(Exception):
            await agent.run("timeout-demo")

        self.assertEqual(server.request_count, 1)

    async def test_truncated_sse_is_not_reported_as_success(self) -> None:
        server = self.make_server("incomplete-stream")
        agent = self.make_agent(server, "profile-disconnect", "sk-test-disconnect")

        with self.assertRaises(Exception):
            async with agent.run_stream("disconnect-demo") as streamed:
                async for _ in streamed.stream_text(delta=True):
                    pass

        self.assertEqual(server.request_count, 1)


    async def test_bot_application_reopens_persisted_multiturn_conversation(self) -> None:
        server = self.make_server("conversation-persistence-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="persistent-conversation-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-persistent-conversation",
                    headers={"X-Bot-Profile": "persistent-conversation"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            conversation_id = "conversation-reopened-from-sqlite"

            async with BotApplication(repository=repository) as first_application:
                async with await first_application.open_session(
                    route.id,
                    conversation_id=conversation_id,
                ) as first_session:
                    first_result = await first_session.run(
                        "remember this exact phrase: blue-orchid-724"
                    )
                    self.assertEqual(
                        first_result.output,
                        "conversation-persistence-response",
                    )
                    self.assertEqual(first_session.conversation_id, conversation_id)

            # A new application/runtime/session must reload history from disk.
            async with BotApplication(repository=repository) as second_application:
                async with await second_application.open_session(
                    route.id,
                    conversation_id=conversation_id,
                ) as second_session:
                    second_result = await second_session.run(
                        "what was the exact phrase I asked you to remember?"
                    )
                    self.assertEqual(
                        second_result.output,
                        "conversation-persistence-response",
                    )

            self.assertEqual(server.request_count, 2)
            second_request_messages = server.requests[1]["messages"]
            self.assertTrue(
                any(
                    message.get("role") == "user"
                    and "blue-orchid-724" in str(message.get("content"))
                    for message in second_request_messages
                )
            )
            self.assertTrue(
                any(
                    message.get("role") == "assistant"
                    and message.get("content") == "conversation-persistence-response"
                    for message in second_request_messages
                )
            )

    async def test_stream_context_uses_latest_history_after_waiting_for_turn_lock(self) -> None:
        server = self.make_server("serialized-stream-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="serialized-stream-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-serialized-stream",
                    headers={"X-Bot-Profile": "serialized-stream"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))

            async with BotApplication(repository=repository) as application:
                async with await application.open_session(route.id) as session:
                    async with session.run_stream("first-stream-turn") as first_stream:
                        # Construct the next context before the first stream commits.
                        second_context = session.run_stream("second-stream-turn")
                        first_chunks = [
                            chunk async for chunk in first_stream.stream_text(delta=True)
                        ]
                    self.assertEqual("".join(first_chunks), "serialized-stream-response")

                    async with second_context as second_stream:
                        second_chunks = [
                            chunk async for chunk in second_stream.stream_text(delta=True)
                        ]
                    self.assertEqual("".join(second_chunks), "serialized-stream-response")

            self.assertEqual(server.request_count, 2)
            second_messages = server.requests[1]["messages"]
            self.assertTrue(
                any(
                    message.get("role") == "user"
                    and "first-stream-turn" in str(message.get("content"))
                    for message in second_messages
                )
            )
            self.assertTrue(
                any(
                    message.get("role") == "assistant"
                    and message.get("content") == "serialized-stream-response"
                    for message in second_messages
                )
            )

    async def test_bot_application_bootstrap_shutdown_is_graceful(self) -> None:
        server = self.make_server("application-bootstrap-response")

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = ConfigRepository(
                config_path=Path(temporary_directory) / "config",
                cache_path=Path(temporary_directory) / "cache",
            )
            profile = ProviderProfile(
                name="application-bootstrap-profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url=server.base_url,
                models=[ModelMeta(model_id="mock-model")],
                default_model_id="mock-model",
                allow_private_network=True,
            )
            repository.save_profile(
                profile,
                credentials=ProviderCredentials(
                    api_key="sk-application-bootstrap",
                    headers={"X-Bot-Profile": "application-bootstrap"},
                ),
            )
            route = repository.save_route(ModelRoute(profile_id=profile.id))
            application = BotApplication(repository=repository)

            session = await application.open_session(route.id)
            with self.assertRaises(ActiveProviderLeasesError):
                await application.aclose()

            # Shutdown must block new sessions without cancelling existing work.
            with self.assertRaises(ProviderRuntimeClosedError):
                await application.open_session(route.id)

            result = await session.run("existing-session-remains-usable")
            self.assertEqual(
                result.output,
                "application-bootstrap-response",
            )

            await session.aclose()
            await application.aclose()
            with self.assertRaises(ProviderRuntimeClosedError):
                await application.open_session(route.id)


if __name__ == "__main__":
    unittest.main()
