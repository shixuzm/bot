import asyncio
import socket
import unittest

import httpcore2

from bot.integrations.network_security import SSRFGuardedNetworkBackend


class FakeBackend(httpcore2.AsyncNetworkBackend):
    def __init__(self):
        self.calls = []

    async def connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        self.calls.append((host, port))
        return object()

    async def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise AssertionError("Unix socket path must never be reached")

    async def sleep(self, seconds):
        return None


def addrinfo(address, port):
    ip = address.split("%", 1)[0]
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)


class SSRFGuardedNetworkBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_public_dns_answer_is_pinned_to_literal_ip(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            self.assertEqual(host, "provider.example")
            return [addrinfo("1.1.1.1", port)]

        backend = SSRFGuardedNetworkBackend(
            backend=delegate,
            resolver=resolver,
        )

        stream = await backend.connect_tcp("provider.example", 443, timeout=1)

        self.assertIsNotNone(stream)
        self.assertEqual(delegate.calls, [("1.1.1.1", 443)])

    async def test_private_address_is_blocked_without_explicit_opt_in(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("10.20.30.40", port)]

        backend = SSRFGuardedNetworkBackend(
            backend=delegate,
            resolver=resolver,
        )

        with self.assertRaises(httpcore2.ConnectError):
            await backend.connect_tcp("provider.example", 443, timeout=1)

        self.assertEqual(delegate.calls, [])

    async def test_loopback_is_allowed_only_with_private_network_opt_in(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("127.0.0.1", port)]

        backend = SSRFGuardedNetworkBackend(
            allow_private_network=True,
            cleartext_http=True,
            backend=delegate,
            resolver=resolver,
        )

        await backend.connect_tcp("localhost", 8000, timeout=1)

        self.assertEqual(delegate.calls, [("127.0.0.1", 8000)])

    async def test_mixed_public_and_private_dns_answers_fail_closed(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("1.1.1.1", port), addrinfo("192.168.1.20", port)]

        backend = SSRFGuardedNetworkBackend(
            backend=delegate,
            resolver=resolver,
        )

        with self.assertRaises(httpcore2.ConnectError):
            await backend.connect_tcp("mixed.example", 443, timeout=1)

        self.assertEqual(delegate.calls, [])

    async def test_link_local_cloud_metadata_is_blocked_even_with_opt_in(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("169.254.169.254", port)]

        backend = SSRFGuardedNetworkBackend(
            allow_private_network=True,
            cleartext_http=True,
            backend=delegate,
            resolver=resolver,
        )

        with self.assertRaises(httpcore2.ConnectError):
            await backend.connect_tcp("metadata.example", 80, timeout=1)

        self.assertEqual(delegate.calls, [])

    async def test_cleartext_http_cannot_target_public_global_address(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("1.1.1.1", port)]

        backend = SSRFGuardedNetworkBackend(
            allow_private_network=True,
            cleartext_http=True,
            backend=delegate,
            resolver=resolver,
        )

        with self.assertRaises(httpcore2.ConnectError):
            await backend.connect_tcp("public.example", 80, timeout=1)

        self.assertEqual(delegate.calls, [])

    async def test_every_new_connection_rechecks_dns_to_prevent_rebinding(self):
        delegate = FakeBackend()
        answers = iter(("1.1.1.1", "127.0.0.1"))

        async def resolver(host, port):
            return [addrinfo(next(answers), port)]

        backend = SSRFGuardedNetworkBackend(
            backend=delegate,
            resolver=resolver,
        )

        await backend.connect_tcp("rebind.example", 443, timeout=1)
        with self.assertRaises(httpcore2.ConnectError):
            await backend.connect_tcp("rebind.example", 443, timeout=1)

        self.assertEqual(delegate.calls, [("1.1.1.1", 443)])

    async def test_ipv4_mapped_private_address_requires_private_opt_in(self):
        blocked_delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("::ffff:192.168.1.20", port)]

        blocked = SSRFGuardedNetworkBackend(
            backend=blocked_delegate,
            resolver=resolver,
        )
        with self.assertRaises(httpcore2.ConnectError):
            await blocked.connect_tcp("mapped.example", 443, timeout=1)
        self.assertEqual(blocked_delegate.calls, [])

        allowed_delegate = FakeBackend()
        allowed = SSRFGuardedNetworkBackend(
            allow_private_network=True,
            backend=allowed_delegate,
            resolver=resolver,
        )
        await allowed.connect_tcp("mapped.example", 443, timeout=1)
        self.assertEqual(allowed_delegate.calls, [("192.168.1.20", 443)])

    async def test_ipv6_unique_local_requires_private_opt_in(self):
        blocked_delegate = FakeBackend()

        async def resolver(host, port):
            return [addrinfo("fd12:3456:789a::1", port)]

        blocked = SSRFGuardedNetworkBackend(
            backend=blocked_delegate,
            resolver=resolver,
        )
        with self.assertRaises(httpcore2.ConnectError):
            await blocked.connect_tcp("private-v6.example", 443, timeout=1)
        self.assertEqual(blocked_delegate.calls, [])

        allowed_delegate = FakeBackend()
        allowed = SSRFGuardedNetworkBackend(
            allow_private_network=True,
            backend=allowed_delegate,
            resolver=resolver,
        )
        await allowed.connect_tcp("private-v6.example", 443, timeout=1)
        self.assertEqual(allowed_delegate.calls, [("fd12:3456:789a::1", 443)])

    async def test_special_use_ranges_remain_blocked_even_with_private_opt_in(self):
        blocked_addresses = (
            "0.0.0.0",
            "::",
            "169.254.1.1",
            "fe80::1",
            "224.0.0.1",
            "ff02::1",
            "100.64.0.1",
            "192.0.2.1",
            "198.18.0.1",
            # NAT64 well-known prefix can encode an IPv4 destination.
            "64:ff9b::7f00:1",
            "64:ff9b::808:808",
            # 6to4 and Teredo transition ranges are not accepted as public.
            "2002:7f00:1::",
            "2001::1",
        )
        for address in blocked_addresses:
            with self.subTest(address=address):
                delegate = FakeBackend()

                async def resolver(host, port, address=address):
                    return [addrinfo(address, port)]

                backend = SSRFGuardedNetworkBackend(
                    allow_private_network=True,
                    cleartext_http=True,
                    backend=delegate,
                    resolver=resolver,
                )
                with self.assertRaises(httpcore2.ConnectError):
                    await backend.connect_tcp("special.example", 80, timeout=1)
                self.assertEqual(delegate.calls, [])

    async def test_dns_timeout_is_mapped_to_connect_timeout(self):
        delegate = FakeBackend()

        async def resolver(host, port):
            await asyncio.sleep(0.1)
            return [addrinfo("1.1.1.1", port)]

        backend = SSRFGuardedNetworkBackend(
            backend=delegate,
            resolver=resolver,
        )

        with self.assertRaises(httpcore2.ConnectTimeout):
            await backend.connect_tcp("slow.example", 443, timeout=0.001)

        self.assertEqual(delegate.calls, [])


if __name__ == "__main__":
    unittest.main()
