import asyncio
import sys
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.domain.models import ProviderProtocol
from providers.credentials import ProviderCredentials
from providers.errors import (
    ActiveProviderLeasesError,
    MissingCredentialError,
    ProviderClientCloseError,
    ProviderRuntimeClosedError,
    ProviderRuntimeLoopError,
    StaleResolvedModelError,
    UnsupportedProtocolError,
)
from providers.routing import ResolvedModel
from bot.integrations.pydantic_ai_runtime import ProviderRuntime


class FakeCredentialReader:
    def __init__(
        self,
        credentials: ProviderCredentials | None = None,
        profile_version: str = "2026-12-08T00:00:00+00:00",
        base_url: str = "https://provider.example/v1",
        protocol: ProviderProtocol = ProviderProtocol.OPENAI_CHAT,
        enabled: bool = True,
    ) -> None:
        self.credentials = credentials or ProviderCredentials(api_key="runtime-test-key")
        self.profile_version = profile_version
        self.base_url = base_url
        self.protocol = protocol
        self.enabled = enabled
        self.calls = 0

    def get_credentials(self, profile_id: str) -> ProviderCredentials:
        self.calls += 1
        return self.credentials

    def get_credentials_snapshot(
        self, profile_id: str
    ) -> tuple[ProviderCredentials, str | None]:
        self.calls += 1
        return self.credentials, self.profile_version

    def get_profile_and_api_key_snapshot(
        self, profile_id: str
    ) -> tuple[object, str | None]:
        self.calls += 1
        profile = SimpleNamespace(
            base_url=self.base_url,
            protocol=self.protocol,
            enabled=self.enabled,
        )
        return profile, self.credentials.api_key or None


def resolved_model(
    *,
    profile_id: str = "profile-1",
    base_url: str = "https://provider.example/v1",
    profile_version: str = "2026-12-08T00:00:00+00:00",
    protocol: ProviderProtocol = ProviderProtocol.OPENAI_CHAT,
    allow_private_network: bool = False,
) -> ResolvedModel:
    return ResolvedModel(
        route_id="route-1",
        profile_id=profile_id,
        profile_name="Primary Profile",
        protocol=protocol,
        base_url=base_url,
        model_id="model-a",
        profile_version=profile_version,
        allow_private_network=allow_private_network,
    )


class ProviderRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_target_shares_client_and_closes_after_last_lease(self) -> None:
        reader = FakeCredentialReader()
        runtime = ProviderRuntime(reader)
        target = resolved_model()

        lease_a = await runtime.acquire(target)
        lease_b = await runtime.acquire(target)

        self.assertEqual(runtime.active_client_count, 1)
        self.assertEqual(runtime.active_lease_count, 2)
        self.assertIsNot(lease_a.model, lease_b.model)

        await lease_a.aclose()
        await lease_a.aclose()
        self.assertTrue(lease_a.released)
        self.assertEqual(runtime.active_client_count, 1)
        self.assertEqual(runtime.active_lease_count, 1)

        # Releasing one Agent's lease must not close the Client used by another.
        self.assertIsNotNone(lease_b.model)
        await lease_b.aclose()
        self.assertEqual(runtime.active_client_count, 0)
        self.assertEqual(runtime.active_lease_count, 0)

        await runtime.aclose()
        await runtime.aclose()

    async def test_uppercase_http_scheme_is_treated_as_cleartext(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        target = resolved_model(
            base_url="HTTP://provider.example/v1",
            allow_private_network=True,
        )

        with patch(
            "bot.integrations.pydantic_ai_runtime.SSRFGuardedNetworkBackend"
        ) as guard_factory:
            lease = await runtime.acquire(target)

        guard_factory.assert_called_once()
        self.assertTrue(guard_factory.call_args.kwargs["cleartext_http"])
        await lease.aclose()
        await runtime.aclose()

    async def test_runtime_disables_http_redirects(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        lease = await runtime.acquire(resolved_model())
        entry = next(iter(runtime._entries.values()))

        self.assertFalse(entry.http_client.follow_redirects)

        await lease.aclose()
        await runtime.aclose()

    async def test_different_target_snapshots_use_separate_clients(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        first = await runtime.acquire(resolved_model())
        second = await runtime.acquire(
            resolved_model(base_url="https://other-provider.example/v1")
        )

        self.assertEqual(runtime.active_client_count, 2)
        self.assertEqual(runtime.active_lease_count, 2)

        await first.aclose()
        await second.aclose()
        await runtime.aclose()

    async def test_runtime_refuses_close_until_all_leases_are_released(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        lease = await runtime.acquire(resolved_model())

        with self.assertRaises(ActiveProviderLeasesError):
            await runtime.aclose()

        self.assertEqual(runtime.active_lease_count, 1)
        await lease.aclose()
        await runtime.aclose()

        with self.assertRaises(ProviderRuntimeClosedError):
            await runtime.acquire(resolved_model())

    async def test_stale_resolved_profile_is_rejected_before_client_creation(self) -> None:
        reader = FakeCredentialReader(profile_version="newer-profile-version")
        runtime = ProviderRuntime(reader)

        with self.assertRaises(StaleResolvedModelError):
            await runtime.acquire(
                resolved_model(profile_version="older-profile-version")
            )

        self.assertEqual(runtime.active_client_count, 0)
        self.assertEqual(runtime.active_lease_count, 0)
        await runtime.aclose()

    async def test_missing_credential_fails_before_client_creation(self) -> None:
        reader = FakeCredentialReader(ProviderCredentials(api_key=""))
        runtime = ProviderRuntime(reader)

        with self.assertRaises(MissingCredentialError):
            await runtime.acquire(resolved_model())

        self.assertEqual(runtime.active_client_count, 0)
        self.assertEqual(runtime.active_lease_count, 0)
        await runtime.aclose()

    async def test_unsupported_protocol_is_rejected(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())

        with self.assertRaises(UnsupportedProtocolError):
            await runtime.acquire(
                resolved_model(protocol=ProviderProtocol.ANTHROPIC_MESSAGES)
            )

        self.assertEqual(runtime.active_client_count, 0)
        await runtime.aclose()

    async def test_runtime_rejects_use_from_another_event_loop(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        lease = await runtime.acquire(resolved_model())

        def acquire_on_another_loop() -> None:
            asyncio.run(runtime.acquire(resolved_model()))

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(acquire_on_another_loop)
            with self.assertRaises(ProviderRuntimeLoopError):
                future.result()

        await lease.aclose()
        await runtime.aclose()


    async def test_failed_client_close_is_retained_and_shutdown_can_retry(self) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        lease = await runtime.acquire(resolved_model())
        entry = next(iter(runtime._entries.values()))
        original_close = entry.client.close
        close_calls = 0

        async def fail_twice_then_close() -> None:
            nonlocal close_calls
            close_calls += 1
            if close_calls <= 2:
                raise RuntimeError("synthetic close failure")
            await original_close()

        with patch.object(entry.client, "close", new=fail_twice_then_close):
            with self.assertRaises(ProviderClientCloseError):
                await lease.aclose()

            self.assertTrue(lease.released)
            self.assertEqual(runtime.active_lease_count, 0)
            self.assertEqual(runtime.active_client_count, 1)

            # A failed shutdown remains retryable and blocks new leases.
            with self.assertRaises(ProviderClientCloseError):
                await runtime.aclose()
            self.assertEqual(runtime.active_client_count, 1)
            with self.assertRaises(ProviderRuntimeClosedError):
                await runtime.acquire(resolved_model())

            await runtime.aclose()

        self.assertEqual(close_calls, 3)
        self.assertEqual(runtime.active_client_count, 0)
        self.assertEqual(runtime.active_lease_count, 0)
        with self.assertRaises(ProviderRuntimeClosedError):
            await runtime.acquire(resolved_model())


    async def test_cancelled_lease_close_observes_background_cleanup_failure(
        self,
    ) -> None:
        runtime = ProviderRuntime(FakeCredentialReader())
        lease = await runtime.acquire(resolved_model())
        entry = next(iter(runtime._entries.values()))
        original_close = entry.client.close
        close_started = asyncio.Event()
        allow_close_to_fail = asyncio.Event()
        close_finished = asyncio.Event()
        loop = asyncio.get_running_loop()
        previous_handler = loop.get_exception_handler()
        unhandled_contexts: list[dict] = []
        loop.set_exception_handler(
            lambda _loop, context: unhandled_contexts.append(context)
        )

        async def delayed_close_failure() -> None:
            close_started.set()
            try:
                await allow_close_to_fail.wait()
                raise RuntimeError("synthetic delayed close failure")
            finally:
                close_finished.set()

        try:
            with patch.object(entry.client, "close", new=delayed_close_failure):
                close_task = asyncio.create_task(lease.aclose())
                await asyncio.wait_for(close_started.wait(), timeout=2)

                close_task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await close_task

                # The shielded cleanup continues after its caller is cancelled.
                allow_close_to_fail.set()
                await asyncio.wait_for(close_finished.wait(), timeout=2)
                await asyncio.sleep(0)

                self.assertTrue(lease.released)
                self.assertEqual(runtime.active_lease_count, 0)
                self.assertEqual(runtime.active_client_count, 1)
                self.assertEqual(unhandled_contexts, [])
        finally:
            loop.set_exception_handler(previous_handler)

        # The failed entry remains owned by Runtime and can be cleaned up later.
        await runtime.aclose()
        self.assertEqual(runtime.active_client_count, 0)
        self.assertEqual(runtime.active_lease_count, 0)


if __name__ == "__main__":
    unittest.main()
