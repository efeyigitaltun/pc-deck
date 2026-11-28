from __future__ import annotations

import json
import socket
import threading
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from fastapi.middleware.cors import CORSMiddleware

from backend import main
from backend.discovery import (
    APP_VERSION,
    SERVICE_NAME,
    DiscoveryService,
    build_discovery_payload,
    get_local_ipv4,
    is_discovery_request,
)


class DiscoveryServiceTests(unittest.TestCase):
    def test_payload_has_stable_service_fields(self) -> None:
        payload = build_discovery_payload(
            message_type="announce",
            name="DESKTOP-PC",
            ip="192.168.1.25",
            port=8000,
            version=APP_VERSION,
        )

        self.assertEqual(payload, {
            "service": SERVICE_NAME,
            "type": "announce",
            "name": "DESKTOP-PC",
            "ip": "192.168.1.25",
            "port": 8000,
            "version": APP_VERSION,
        })

    def test_local_ip_uses_default_route_udp_probe_first(self) -> None:
        class ProbeSocket:
            destination = None
            closed = False

            def connect(self, destination: tuple[str, int]) -> None:
                self.destination = destination

            def getsockname(self) -> tuple[str, int]:
                return "192.168.1.40", 0

            def close(self) -> None:
                self.closed = True

        probe = ProbeSocket()
        with patch("backend.discovery.socket.socket", return_value=probe):
            address = get_local_ipv4()

        self.assertEqual(address, "192.168.1.40")
        self.assertEqual(probe.destination, ("8.8.8.8", 80))
        self.assertTrue(probe.closed)

    def test_local_ip_fallback_prefers_physical_lan_over_virtual_ranges(self) -> None:
        class ProbeSocket:
            def connect(self, _destination: tuple[str, int]) -> None:
                return None

            def getsockname(self) -> tuple[str, int]:
                return "172.27.16.1", 0

            def close(self) -> None:
                return None

        records = [
            (socket.AF_INET, socket.SOCK_DGRAM, 0, "", (address, 0))
            for address in ("172.27.16.1", "127.0.0.1", "169.254.2.3", "192.168.1.40")
        ]
        with (
            patch("backend.discovery.socket.socket", return_value=ProbeSocket()),
            patch("backend.discovery.socket.getaddrinfo", return_value=records),
        ):
            self.assertEqual(get_local_ipv4(), "192.168.1.40")

    def test_local_ip_falls_back_when_udp_socket_cannot_be_created(self) -> None:
        records = [
            (socket.AF_INET, socket.SOCK_DGRAM, 0, "", ("192.168.1.40", 0)),
        ]
        with (
            patch("backend.discovery.socket.socket", side_effect=OSError("no UDP socket")),
            patch("backend.discovery.socket.getaddrinfo", return_value=records),
        ):
            self.assertEqual(get_local_ipv4(), "192.168.1.40")

    def test_request_parser_rejects_other_services_and_oversized_payloads(self) -> None:
        self.assertTrue(is_discovery_request(b'{"service":"pc-deck","type":"discover"}'))
        self.assertFalse(is_discovery_request(b'{"service":"other","type":"discover"}'))
        self.assertFalse(is_discovery_request(b'{"service":"pc-deck","type":"announce"}'))
        self.assertFalse(is_discovery_request(b"{"))
        self.assertFalse(is_discovery_request(b" " * 1025))

    def test_periodic_announcer_sends_announcement_payloads(self) -> None:
        class RecordingSocket:
            def __init__(self) -> None:
                self.destinations: list[tuple[str, int]] = []
                self.payloads: list[bytes] = []
                self.two_announcements_sent = threading.Event()

            def sendto(self, payload: bytes, destination: tuple[str, int]) -> None:
                self.payloads.append(payload)
                self.destinations.append(destination)
                if len(self.payloads) >= 2:
                    self.two_announcements_sent.set()

        service = DiscoveryService(
            announcement_interval=0.01,
            hostname_provider=lambda: "TEST-PC",
            ip_resolver=lambda: "192.168.1.25",
        )
        sender = RecordingSocket()
        thread = threading.Thread(target=service._announce_periodically, args=(sender,), daemon=True)
        thread.start()
        try:
            self.assertTrue(sender.two_announcements_sent.wait(1.0))
        finally:
            service._stop_event.set()
            thread.join(timeout=1.0)

        self.assertFalse(thread.is_alive())
        self.assertEqual(sender.destinations[:2], [
            ("255.255.255.255", 45890),
            ("255.255.255.255", 45890),
        ])
        for payload in sender.payloads[:2]:
            self.assertEqual(json.loads(payload)["type"], "announce")

    def test_udp_discovery_request_gets_a_json_response(self) -> None:
        service = DiscoveryService(
            bind_host="127.0.0.1",
            discovery_port=0,
            broadcast_address="127.0.0.1",
            announcement_interval=60,
            hostname_provider=lambda: "TEST-PC",
            ip_resolver=lambda: "192.168.1.25",
        )
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        client.settimeout(2.0)
        service.start()
        try:
            client.sendto(
                json.dumps({"service": "pc-deck", "type": "discover"}).encode("utf-8"),
                ("127.0.0.1", service.discovery_port),
            )
            data, _ = client.recvfrom(2048)
            response = json.loads(data.decode("utf-8"))

            self.assertEqual(response["service"], "pc-deck")
            self.assertEqual(response["type"], "response")
            self.assertEqual(response["name"], "TEST-PC")
            self.assertEqual(response["ip"], "192.168.1.25")
            self.assertEqual(response["port"], 8000)
            self.assertEqual(response["version"], APP_VERSION)
        finally:
            service.stop()
            client.close()
        self.assertIsNone(service._listener_socket)
        self.assertIsNone(service._announcement_socket)


class DiscoveryLifespanTests(unittest.IsolatedAsyncioTestCase):
    async def test_capacitor_localhost_origin_is_allowed_by_cors(self) -> None:
        cors_middleware = next(
            middleware for middleware in main.app.user_middleware if middleware.cls is CORSMiddleware
        )
        self.assertIn("http://localhost", cors_middleware.kwargs["allow_origins"])
        self.assertIn("Authorization", cors_middleware.kwargs["allow_headers"])

    async def test_fastapi_lifespan_starts_and_stops_discovery(self) -> None:
        class FakeTimerManager:
            restored = False
            closed = False

            async def restore(self) -> None:
                self.restored = True

            async def close(self) -> None:
                self.closed = True

        class FakeDiscoveryService:
            started = False
            stopped = False

            def start(self) -> None:
                self.started = True

            def stop(self) -> None:
                self.stopped = True

        timer_manager = FakeTimerManager()
        discovery_service = FakeDiscoveryService()
        with (
            patch.object(main, "timer_manager", timer_manager),
            patch.object(main, "discovery_service", discovery_service),
            patch.object(main, "get_local_ips", return_value=[]),
            redirect_stdout(StringIO()),
        ):
            async with main.lifespan(main.app):
                self.assertTrue(timer_manager.restored)
                self.assertTrue(discovery_service.started)
                self.assertFalse(discovery_service.stopped)

        self.assertTrue(discovery_service.stopped)
        self.assertTrue(timer_manager.closed)


if __name__ == "__main__":
    unittest.main()
