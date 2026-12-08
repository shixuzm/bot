"""Unit tests for the immutable Provider Adapter Registry."""

import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.domain.models import ProviderProtocol
from providers.errors import (
    DuplicateAdapterRegistrationError,
    InvalidConfigurationError,
    ProviderError,
    UnsupportedProtocolError,
)
from providers.registry import AdapterRegistry


class FakeAdapter:
    def __init__(self, protocol: ProviderProtocol) -> None:
        self.protocol = protocol

    def create_client(self, profile, credentials):
        raise AssertionError("Registry must not create model clients")


class AdapterRegistryTests(unittest.TestCase):
    def test_registers_and_resolves_adapter_by_its_own_protocol(self) -> None:
        adapter = FakeAdapter(ProviderProtocol.OPENAI_CHAT)
        registry = AdapterRegistry([adapter])

        self.assertIs(registry.get_adapter(ProviderProtocol.OPENAI_CHAT), adapter)
        self.assertIs(registry.get_adapter("openai_chat"), adapter)
        self.assertEqual(
            registry.supported_protocols,
            (ProviderProtocol.OPENAI_CHAT,),
        )

    def test_duplicate_protocol_registration_fails_deterministically(self) -> None:
        first = FakeAdapter(ProviderProtocol.OPENAI_CHAT)
        second = FakeAdapter(ProviderProtocol.OPENAI_CHAT)

        with self.assertRaises(DuplicateAdapterRegistrationError):
            AdapterRegistry([first, second])

    def test_duplicate_registration_error_is_a_provider_error(self) -> None:
        self.assertTrue(
            issubclass(DuplicateAdapterRegistrationError, ProviderError)
        )

    def test_unregistered_known_protocol_is_rejected(self) -> None:
        registry = AdapterRegistry([FakeAdapter(ProviderProtocol.OPENAI_CHAT)])

        with self.assertRaises(UnsupportedProtocolError):
            registry.get_adapter(ProviderProtocol.ANTHROPIC_MESSAGES)

    def test_unknown_protocol_string_is_rejected(self) -> None:
        registry = AdapterRegistry()

        with self.assertRaises(UnsupportedProtocolError):
            registry.get_adapter("future_protocol")

    def test_invalid_adapter_contract_is_rejected(self) -> None:
        class MissingClient:
            protocol = ProviderProtocol.OPENAI_CHAT

        class InvalidProtocol:
            protocol = "openai_chat"

            def create_client(self, profile, credentials):
                return None

        for adapter in (MissingClient(), InvalidProtocol()):
            with self.subTest(adapter=type(adapter).__name__):
                with self.assertRaises(InvalidConfigurationError):
                    AdapterRegistry([adapter])

    def test_registry_is_immutable_after_construction(self) -> None:
        source = [FakeAdapter(ProviderProtocol.OPENAI_CHAT)]
        registry = AdapterRegistry(source)
        source.clear()

        self.assertIsNotNone(registry.get_adapter(ProviderProtocol.OPENAI_CHAT))
        self.assertFalse(hasattr(registry, "register"))
        self.assertFalse(hasattr(registry, "unregister"))

        with self.assertRaises((AttributeError, TypeError)):
            registry._adapters = {}

        with self.assertRaises(TypeError):
            registry._adapters[ProviderProtocol.ANTHROPIC_MESSAGES] = FakeAdapter(
                ProviderProtocol.ANTHROPIC_MESSAGES
            )

    def test_supported_protocols_are_sorted_and_immutable(self) -> None:
        registry = AdapterRegistry(
            [
                FakeAdapter(ProviderProtocol.OPENAI_RESPONSES),
                FakeAdapter(ProviderProtocol.OPENAI_CHAT),
            ]
        )

        self.assertEqual(
            registry.supported_protocols,
            tuple(
                sorted(
                    (
                        ProviderProtocol.OPENAI_RESPONSES,
                        ProviderProtocol.OPENAI_CHAT,
                    ),
                    key=lambda item: item.value,
                )
            ),
        )
        self.assertIsInstance(registry.supported_protocols, tuple)

    def test_concurrent_reads_return_the_same_adapter(self) -> None:
        adapter = FakeAdapter(ProviderProtocol.OPENAI_CHAT)
        registry = AdapterRegistry([adapter])

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(
                executor.map(
                    registry.get_adapter,
                    [ProviderProtocol.OPENAI_CHAT] * 256,
                )
            )

        self.assertEqual(len(results), 256)
        self.assertTrue(all(result is adapter for result in results))


if __name__ == "__main__":
    unittest.main()
