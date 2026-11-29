from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.websockets import WebSocketDisconnect

from backend import main
from backend.auth import PairingAuth
from backend.device_registry import ActiveDeviceRegistry
from backend.screen_stream import MonitorUnavailableError, ScreenStreamError
from backend.virtual_display import DisplayOperationResult


class FakeScreenCapture:
    def __init__(self, *, on_capture=None) -> None:
        self.capture_calls: list[tuple[int, str, bool]] = []
        self.on_capture = on_capture
        self.frame_number = 0
        self.monitor_available = True
        self.monitor = {
            "id": 1,
            "width": 1920,
            "height": 1080,
            "left": -1920,
            "top": 0,
            "is_primary": False,
        }
        self.monitor_snapshots: list[list[dict[str, object]]] = []

    def list_monitors(self):
        if self.monitor_snapshots:
            return self.monitor_snapshots.pop(0)
        return [self.monitor]

    def get_monitor(self, monitor_id):
        if monitor_id != 1:
            raise ScreenStreamError("Seçilen monitör kimliği geçersiz.")
        if not self.monitor_available:
            raise MonitorUnavailableError("Seçilen monitör artık etkin değil.")
        return self.monitor

    def capture_jpeg(self, monitor_id, profile, show_cursor=True):
        self.capture_calls.append((monitor_id, profile, show_cursor))
        if self.on_capture:
            self.on_capture()
        if not self.monitor_available:
            raise MonitorUnavailableError("Seçilen monitör artık etkin değil.")
        self.frame_number += 1
        return f"jpeg-frame-{self.frame_number}".encode()


class FakeScreenWebSocket:
    def __init__(
        self,
        protocols: str = "",
        start: object | None = None,
        incoming: list[dict[str, object]] | None = None,
        *,
        block_receive: bool = False,
        receive_delay_seconds: float = 0,
    ) -> None:
        self.headers = {"sec-websocket-protocol": protocols}
        self.start = start
        self.incoming = list(incoming or [])
        self.block_receive = block_receive
        self.receive_delay_seconds = receive_delay_seconds
        self.receive_count = 0
        self.accepted = False
        self.subprotocol: str | None = None
        self.close_code: int | None = None
        self.close_reason: str | None = None
        self.sent_json: list[dict[str, object]] = []
        self.sent_bytes: list[bytes] = []

    async def accept(self, subprotocol: str | None = None) -> None:
        self.accepted = True
        self.subprotocol = subprotocol

    async def receive_text(self) -> str:
        if self.start is None:
            raise WebSocketDisconnect(code=1000)
        message, self.start = self.start, None
        return message if isinstance(message, str) else json.dumps(message)

    async def send_json(self, message: dict[str, object]) -> None:
        self.sent_json.append(message)

    async def send_bytes(self, message: bytes) -> None:
        self.sent_bytes.append(message)

    async def receive(self) -> dict[str, object]:
        self.receive_count += 1
        if self.block_receive:
            await asyncio.Event().wait()
        if self.receive_delay_seconds and self.receive_count == 1:
            await asyncio.sleep(self.receive_delay_seconds)
        if self.incoming:
            return self.incoming.pop(0)
        return {"type": "websocket.disconnect", "code": 1000}

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        self.close_code = code
        self.close_reason = reason


class ScreenApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.old_auth = main.auth_manager
        self.old_capture = main.screen_capture
        self.old_active = dict(main.active_screen_websockets)
        main.active_screen_websockets.clear()
        self.auth = PairingAuth(Path(self.temp_dir.name) / "paired_devices.json")
        code = self.auth.pairing_code
        assert code is not None
        self.token = self.auth.pair(code, "screen-test")
        assert self.token is not None
        main.auth_manager = self.auth
        self.capture = FakeScreenCapture()
        main.screen_capture = self.capture

    async def asyncTearDown(self) -> None:
        main.auth_manager = self.old_auth
        main.screen_capture = self.old_capture
        main.active_screen_websockets.clear()
        main.active_screen_websockets.update(self.old_active)
        self.temp_dir.cleanup()

    async def test_monitors_requires_bearer_token_and_returns_geometry(self) -> None:
        with self.assertRaises(HTTPException) as error:
            await main.list_monitors("Bearer invalid")
        self.assertEqual(error.exception.status_code, 401)
        self.assertEqual(await main.list_monitors(f"Bearer {self.token}"), [self.capture.monitor])

    async def test_virtual_display_status_and_toggle_endpoints_require_auth(self) -> None:
        status = {
            "supported": True,
            "auto_manage_virtual_display": False,
            "virtual_display_target_id": "virtual",
            "target": {"target_id": "virtual", "is_active": False},
            "active": False,
            "manual_override": False,
            "connected_clients": 0,
        }
        with patch.object(main.virtual_display_manager, "status", return_value=status):
            self.assertEqual(await main.get_virtual_display_status(f"Bearer {self.token}"), status)
        with self.assertRaises(HTTPException) as error:
            await main.get_virtual_display_status("Bearer invalid")
        self.assertEqual(error.exception.status_code, 401)

        with (
            patch.object(
                main.virtual_display_manager,
                "set_selected_enabled",
                return_value=DisplayOperationResult(True, "opened", False),
            ),
            patch.object(main.virtual_display_manager, "status", return_value=status),
        ):
            response = await main.set_virtual_display_state(
                main.VirtualDisplayToggleRequest(enabled=True),
                f"Bearer {self.token}",
            )
        self.assertEqual(response["operation_message"], "opened")
        self.assertEqual(response["monitors"], [self.capture.monitor])
        self.assertIsNone(response["new_monitor_id"])
        with self.assertRaises(HTTPException) as error:
            await main.set_virtual_display_state(
                main.VirtualDisplayToggleRequest(enabled=True), "Bearer invalid",
            )
        self.assertEqual(error.exception.status_code, 401)

    async def test_enable_waits_for_new_monitor_and_returns_its_id(self) -> None:
        primary = {**self.capture.monitor, "id": 1, "left": 0, "is_primary": True}
        secondary = {**self.capture.monitor, "id": 2, "left": 1920, "is_primary": False}
        virtual = {**self.capture.monitor, "id": 3, "left": 3840, "is_primary": False}
        self.capture.monitor_snapshots = [
            [primary, secondary],
            [primary, secondary],
            [primary, secondary, virtual],
        ]
        status = {
            "supported": True,
            "auto_manage_virtual_display": False,
            "virtual_display_target_id": "virtual",
            "target": {"target_id": "virtual", "is_active": True, "is_virtual": True},
            "active": True,
            "manual_override": False,
            "connected_clients": 0,
        }
        sleep = AsyncMock()
        with (
            patch.object(
                main.virtual_display_manager,
                "set_selected_enabled",
                return_value=DisplayOperationResult(True, "opened", True),
            ),
            patch.object(main.virtual_display_manager, "status", return_value=status),
            patch.object(main.asyncio, "sleep", sleep),
        ):
            response = await main.set_virtual_display_state(
                main.VirtualDisplayToggleRequest(enabled=True),
                f"Bearer {self.token}",
            )

        self.assertEqual(response["monitors"], [primary, secondary, virtual])
        self.assertEqual(response["new_monitor_id"], 3)
        sleep.assert_awaited_once_with(0.25)

    async def test_control_and_screen_sockets_are_registered_as_one_device(self) -> None:
        registry = ActiveDeviceRegistry()
        control = SimpleNamespace(
            query_params={"device_name": "Redmi Note 9"},
            client=SimpleNamespace(host="192.168.1.42"),
        )
        screen = SimpleNamespace(
            query_params={"device_name": "Redmi Note 9"},
            client=SimpleNamespace(host="192.168.1.42"),
        )
        with patch.object(main, "active_device_registry", registry):
            main.register_device_connection(control, self.token)
            main.register_device_connection(screen, self.token)
            self.assertEqual(len(registry.snapshot()), 1)
            self.assertEqual(registry.snapshot()[0].name, "Redmi Note 9")
            registry.disconnect(control)
            self.assertEqual(len(registry.snapshot()), 1)
            registry.disconnect(screen)
            self.assertEqual(registry.snapshot(), [])

    async def test_monitor_endpoint_prepares_auto_target_before_listing(self) -> None:
        result = DisplayOperationResult(True, "opened", True)
        with patch.object(main.virtual_display_manager, "prepare_for_screen", return_value=result) as prepare:
            monitors = await main.list_monitors(f"Bearer {self.token}")
        prepare.assert_called_once_with()
        self.assertEqual(monitors, [self.capture.monitor])

    async def test_screen_start_defaults_cursor_on_and_accepts_explicit_off(self) -> None:
        self.assertEqual(
            main.parse_screen_start({"type": "start", "monitor_id": 1, "profile": "balanced"}),
            (1, "balanced", True),
        )
        self.assertEqual(
            main.parse_screen_start({
                "type": "start", "monitor_id": 1, "profile": "balanced", "show_cursor": False,
            }),
            (1, "balanced", False),
        )

    async def test_1080p30_profile_is_accepted_and_announced(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "ultra_1080p30"},
        )

        await main.screen_socket(socket)

        ready = next(message for message in socket.sent_json if message["type"] == "screen_ready")
        self.assertEqual(ready["profile"], "ultra_1080p30")
        self.assertEqual(ready["fps"], 30)
        self.assertEqual(ready["jpeg_quality"], 70)
        self.assertEqual(self.capture.capture_calls[0], (1, "ultra_1080p30", True))

    async def test_remote_profile_announces_low_bandwidth_quality(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "remote"},
        )

        await main.screen_socket(socket)

        ready_messages = [message for message in socket.sent_json if message["type"] == "screen_ready"]
        self.assertEqual(len(ready_messages), 1)
        if not ready_messages:
            return
        ready = ready_messages[0]
        self.assertEqual(ready["profile"], "remote")
        self.assertEqual(ready["fps"], 15)
        self.assertEqual(ready["jpeg_quality"], 55)
        self.assertEqual(self.capture.capture_calls[0], (1, "remote", True))

    async def test_screen_socket_tracks_virtual_display_lifecycle(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "balanced"},
        )
        with (
            patch.object(main.virtual_display_manager, "connect_client", return_value=None) as connected,
            patch.object(main.virtual_display_manager, "disconnect_client") as disconnected,
        ):
            await main.screen_socket(socket)
        connected.assert_called_once_with(socket)
        disconnected.assert_called_once_with(socket)

    async def test_screen_socket_requires_protocol_and_valid_token_before_accept(self) -> None:
        missing_protocol = FakeScreenWebSocket(f"auth.{self.token}")
        await main.screen_socket(missing_protocol)
        self.assertFalse(missing_protocol.accepted)
        self.assertEqual(missing_protocol.close_code, 1008)

        bad_token = FakeScreenWebSocket("pc-screen.v1, auth.invalid")
        await main.screen_socket(bad_token)
        self.assertFalse(bad_token.accepted)
        self.assertEqual(bad_token.close_code, 1008)
        self.assertEqual(self.capture.capture_calls, [])

    async def test_valid_start_requires_matching_ack_and_reports_latency(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "smooth", "show_cursor": False},
            incoming=[
                {"type": "websocket.receive", "text": json.dumps({"type": "ack", "frame_id": 1})},
                {"type": "websocket.disconnect", "code": 1000},
            ],
        )

        await main.screen_socket(socket)

        self.assertTrue(socket.accepted)
        self.assertEqual(socket.subprotocol, "pc-screen.v1")
        self.assertEqual(socket.sent_json[0]["type"], "screen_ready")
        self.assertEqual(socket.sent_json[0]["monitor"], self.capture.monitor)
        self.assertEqual(socket.sent_json[0]["fps"], 30)
        self.assertEqual(socket.sent_bytes[0], b"jpeg-frame-1")
        self.assertEqual(socket.sent_bytes[1], b"jpeg-frame-2")
        frame_ids = [message["frame_id"] for message in socket.sent_json if message["type"] == "screen_frame"]
        self.assertEqual(frame_ids, [1, 2])
        metrics = [message for message in socket.sent_json if message["type"] == "screen_metrics"]
        self.assertEqual(metrics[0]["frame_id"], 1)
        latency_ms = cast(float, metrics[0]["latency_ms"])
        self.assertGreaterEqual(latency_ms, 0)
        self.assertEqual(self.capture.capture_calls[0], (1, "smooth", False))
        self.assertNotIn(socket, main.active_screen_websockets)

    async def test_slow_ack_sends_latest_pending_frame_instead_of_backlog(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "smooth"},
            incoming=[
                {"type": "websocket.receive", "text": json.dumps({"type": "ack", "frame_id": 1})},
                {"type": "websocket.disconnect", "code": 1000},
            ],
            receive_delay_seconds=0.12,
        )

        await main.screen_socket(socket)

        frame_ids = [message["frame_id"] for message in socket.sent_json if message["type"] == "screen_frame"]
        self.assertEqual(len(frame_ids), 2)
        self.assertEqual(frame_ids[0], 1)
        self.assertGreater(cast(int, frame_ids[1]), 2)
        self.assertGreaterEqual(len(self.capture.capture_calls), 4)
        self.assertEqual(len(socket.sent_bytes), 2)

    async def test_invalid_start_messages_close_without_capturing(self) -> None:
        invalid_starts = [
            {"type": "start", "monitor_id": True, "profile": "balanced"},
            {"type": "start", "monitor_id": 1, "profile": "ultra"},
            {"type": "start", "monitor_id": 1, "profile": "balanced", "extra": True},
            {"type": "start", "monitor_id": 1, "profile": "balanced", "show_cursor": "yes"},
        ]
        for start in invalid_starts:
            with self.subTest(start=start):
                socket = FakeScreenWebSocket(
                    f"pc-screen.v1, auth.{self.token}", start
                )
                await main.screen_socket(socket)
                self.assertEqual(socket.close_code, 1008)
                self.assertEqual(socket.sent_bytes, [])
        self.assertEqual(self.capture.capture_calls, [])

    async def test_monitor_removed_before_capture_reports_error_and_closes_cleanly(self) -> None:
        self.capture.monitor_available = False
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "balanced"},
        )

        await main.screen_socket(socket)

        self.assertIn({
            "type": "screen_error",
            "code": "monitor_unavailable",
            "message": "Seçilen monitör artık etkin değil.",
        }, socket.sent_json)
        self.assertEqual(socket.close_code, 1000)
        self.assertEqual(socket.close_reason, "Selected monitor unavailable")
        self.assertFalse(any(message["type"] == "screen_ready" for message in socket.sent_json))

    async def test_monitor_removed_during_capture_reports_error_and_closes_cleanly(self) -> None:
        self.capture.on_capture = lambda: setattr(self.capture, "monitor_available", False)
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "balanced"},
        )

        await main.screen_socket(socket)

        self.assertIn({
            "type": "screen_error",
            "code": "monitor_unavailable",
            "message": "Seçilen monitör artık etkin değil.",
        }, socket.sent_json)
        self.assertEqual(socket.close_code, 1000)
        self.assertEqual(socket.close_reason, "Selected monitor unavailable")
        self.assertEqual(socket.sent_bytes, [])
        self.assertNotIn(socket, main.active_screen_websockets)

    async def test_revoked_token_during_capture_does_not_send_frame(self) -> None:
        self.capture.on_capture = lambda: self.auth.revoke(self.token)
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "balanced"},
        )

        await main.screen_socket(socket)

        self.assertEqual(socket.sent_bytes, [])
        self.assertEqual(socket.close_code, 1008)
        self.assertNotIn(socket, main.active_screen_websockets)

    async def test_mismatched_ack_closes_stream_without_metrics(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "balanced"},
            incoming=[{
                "type": "websocket.receive",
                "text": json.dumps({"type": "ack", "frame_id": 99}),
            }],
        )

        await main.screen_socket(socket)

        self.assertEqual(socket.close_code, 1008)
        self.assertFalse(any(message["type"] == "screen_metrics" for message in socket.sent_json))
        self.assertNotIn(socket, main.active_screen_websockets)

    async def test_ack_timeout_cancels_capture_producer(self) -> None:
        socket = FakeScreenWebSocket(
            f"pc-screen.v1, auth.{self.token}",
            {"type": "start", "monitor_id": 1, "profile": "smooth"},
            block_receive=True,
        )
        with patch.object(main, "SCREEN_ACK_TIMEOUT", 0.01):
            await main.screen_socket(socket)

        self.assertEqual(socket.close_code, 1008)
        self.assertIn("acknowledgment timed out", socket.close_reason or "")
        self.assertNotIn(socket, main.active_screen_websockets)

    async def test_bad_bearer_monitor_request_does_not_capture(self) -> None:
        with self.assertRaises(HTTPException) as error:
            await main.list_monitors(None)
        self.assertEqual(error.exception.status_code, 401)
        self.assertEqual(self.capture.capture_calls, [])


if __name__ == "__main__":
    unittest.main()
