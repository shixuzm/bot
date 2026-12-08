"""Immutable registry for resolving protocol adapters."""

from collections.abc import Iterable
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from bot.domain.models import ProviderProtocol

from providers.base import ProviderAdapter
from providers.errors import (
    DuplicateAdapterRegistrationError,
    InvalidConfigurationError,
    UnsupportedProtocolError,
)


@dataclass(frozen=True, slots=True, init=False)
class AdapterRegistry:
    """Resolve protocol adapters from an immutable startup-time mapping.

    The registry performs no I/O, credential access, client construction,
    vendor SDK loading, network requests, or route selection.
    """

    _adapters: Mapping[ProviderProtocol, ProviderAdapter]

    def __init__(self, adapters: Iterable[ProviderAdapter] = ()) -> None:
        by_protocol: dict[ProviderProtocol, ProviderAdapter] = {}

        for adapter in adapters:
            protocol = getattr(adapter, "protocol", None)
            create_client = getattr(adapter, "create_client", None)

            if not isinstance(protocol, ProviderProtocol) or not callable(create_client):
                raise InvalidConfigurationError(
                    "Provider Adapter 必须声明有效 protocol 并实现 create_client"
                )

            if protocol in by_protocol:
                raise DuplicateAdapterRegistrationError(
                    f"Provider 协议重复注册: {protocol.value}"
                )

            by_protocol[protocol] = adapter

        object.__setattr__(self, "_adapters", MappingProxyType(by_protocol))

    def get_adapter(self, protocol: ProviderProtocol | str) -> ProviderAdapter:
        """Return the adapter for a protocol or raise an explicit error.

        String values are accepted for compatibility with callers that keep
        protocol identifiers as serialized strings.
        """
        try:
            normalized = (
                protocol
                if isinstance(protocol, ProviderProtocol)
                else ProviderProtocol(protocol)
            )
        except (TypeError, ValueError) as exc:
            raise UnsupportedProtocolError(
                "未注册或不支持的 Provider 协议"
            ) from exc

        adapter = self._adapters.get(normalized)
        if adapter is None:
            raise UnsupportedProtocolError(
                f"未注册的 Provider 协议: {normalized.value}"
            )

        if adapter.protocol != normalized:
            raise InvalidConfigurationError(
                "Provider Adapter 注册后的 protocol 不得变更"
            )

        return adapter

    @property
    def supported_protocols(self) -> tuple[ProviderProtocol, ...]:
        """Return a deterministic, immutable list of registered protocols."""
        return tuple(sorted(self._adapters, key=lambda item: item.value))
