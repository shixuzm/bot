"""Connection-time SSRF protections for user-configured Provider endpoints."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Iterable
from typing import Awaitable, Callable

import httpcore2


Resolver = Callable[[str, int], Awaitable[list[tuple]]]

_PRIVATE_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("::1/128"),
)


class SSRFGuardedNetworkBackend(httpcore2.AsyncNetworkBackend):
    """Resolve DNS at connect time, validate every answer, and pin the TCP peer.

    Public/global IPs are accepted by default. Loopback, RFC1918 and IPv6 ULA
    are accepted only when the Profile explicitly enables private-network
    access. Link-local, multicast, unspecified, reserved and other special
    ranges remain blocked. Cleartext HTTP may only target an opted-in private
    address; it is never allowed to a public/global IP.
    """

    def __init__(
        self,
        *,
        allow_private_network: bool = False,
        cleartext_http: bool = False,
        backend: httpcore2.AsyncNetworkBackend | None = None,
        resolver: Resolver | None = None,
    ) -> None:
        self._backend = backend or httpcore2.AutoBackend()
        self._resolver = resolver or self._system_resolver
        self._allow_private_network = allow_private_network
        self._cleartext_http = cleartext_http

    @staticmethod
    async def _system_resolver(host: str, port: int) -> list[tuple]:
        loop = asyncio.get_running_loop()
        return await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)

    def _normalize_and_check(self, raw_address: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
        if "%" in raw_address:
            raise httpcore2.ConnectError("Provider target address is blocked by network policy")
        try:
            address = ipaddress.ip_address(raw_address)
        except ValueError as exc:
            raise httpcore2.ConnectError(
                "Provider target address is blocked by network policy"
            ) from exc

        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped

        # Some transition prefixes (notably the well-known NAT64 prefix)
        # can be reported as both global and reserved by ipaddress. Treat
        # reserved as authoritative so embedded private IPv4 destinations
        # cannot bypass the destination policy through IPv6 translation.
        if address.is_global and not address.is_reserved:
            if self._cleartext_http:
                raise httpcore2.ConnectError(
                    "Cleartext HTTP to public Provider addresses is blocked"
                )
            return address

        private_allowed = (
            self._allow_private_network
            and any(
                address.version == network.version and address in network
                for network in _PRIVATE_NETWORKS
            )
        )
        if private_allowed:
            return address

        raise httpcore2.ConnectError(
            "Provider target address is blocked by network policy"
        )

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[httpcore2.SOCKET_OPTION] | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        loop = asyncio.get_running_loop()
        budget = timeout if timeout is not None else 5.0
        deadline = loop.time() + budget

        try:
            records = await asyncio.wait_for(
                self._resolver(host, port),
                timeout=budget,
            )
        except TimeoutError as exc:
            raise httpcore2.ConnectTimeout(
                "Provider DNS resolution exceeded the connection timeout"
            ) from exc
        except OSError as exc:
            raise httpcore2.ConnectError(
                "Provider hostname could not be resolved"
            ) from exc

        addresses: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        seen: set[str] = set()
        for record in records:
            try:
                raw_address = record[4][0]
                address = self._normalize_and_check(raw_address)
            except (IndexError, TypeError) as exc:
                raise httpcore2.ConnectError(
                    "Provider DNS response was invalid"
                ) from exc
            key = str(address)
            if key not in seen:
                seen.add(key)
                addresses.append(address)

        if not addresses:
            raise httpcore2.ConnectError("Provider hostname returned no usable addresses")

        # Fail closed if *any* DNS answer is disallowed. Otherwise DNS
        # round-robin could select a private address after a public pre-check.
        last_error: Exception | None = None
        options = tuple(socket_options) if socket_options is not None else None
        for address in addresses:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise httpcore2.ConnectTimeout(
                    "Provider connection exceeded the connection timeout"
                )
            try:
                return await self._backend.connect_tcp(
                    host=str(address),
                    port=port,
                    timeout=remaining,
                    local_address=local_address,
                    socket_options=options,
                )
            except (httpcore2.ConnectError, httpcore2.ConnectTimeout) as exc:
                last_error = exc

        if last_error is not None:
            raise last_error
        raise httpcore2.ConnectError("Provider connection could not be established")

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Iterable[httpcore2.SOCKET_OPTION] | None = None,
    ) -> httpcore2.AsyncNetworkStream:
        raise httpcore2.ConnectError("Unix-socket Provider targets are not permitted")

    async def sleep(self, seconds: float) -> None:
        await self._backend.sleep(seconds)
