from __future__ import annotations

import asyncio
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from starlette.websockets import WebSocketDisconnect

from backend import main
from backend.auth import PairingAuth
from backend.deck_config import DeckConfigStore
from backend.input_control import InputController
from backend.system_control import SystemControlError
from backend.timer_manager import TimerManager


class FakeHeaders(dict):
    def get(self, key: str, default=None):
        return super().get(key.lower(), default)


class FakeWebSocket:
    def __init__(self, protocols: str = "", messages: list[str] | None = None) -> None:
        self.headers = FakeHeaders({"sec-websocket-protocol": protocols})
        self.messages = list(messages or [])
        self.sent: list[dict[str, object]] = []
        self.accepted = False
        self.close_code: int | None = None
        self.subprotocol: str | None = None

    async def accept(self, subprotocol: str | None = None) -> None:
        self.accepted = True
        self.subprotocol = subprotocol

    async def send_json(self, message: dict[str, object]) -> None:
        self.sent.append(message)

    async def receive_text(self) -> str:
        if self.messages:
            return self.messages.pop(0)
        raise WebSocketDisconnect(code=1000)

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        self.close_code = code


class FakeInputController:
    def __init__(self) -> None:
        self.events: list[tuple[object, ...]] = []
        self.screen_clicks: list[tuple[object, ...]] = []
        self.release_count = 0

    def mouse_move(self, dx, dy) -> None:
        self.events.append(("mouse_move", dx, dy))

    def mouse_button(self, button, action) -> None:
        self.events.append(("mouse_button", button, action))

    def mouse_scroll(self, dx, dy) -> None:
        self.events.append(("mouse_scroll", dx, dy))

    def key_text(self, text) -> None:
        self.events.append(("key_text", text))

    def key_special(self, key) -> None:
        self.events.append(("key_special", key))

    def window_action(self, action) -> None:
        self.events.append(("window_action", action))

    def screen_click(self, monitor, x_ratio, y_ratio, button) -> None:
        self.screen_clicks.append((monitor["id"], x_ratio, y_ratio, button))

    def release_all(self) -> None:
        self.release_count += 1


class FakeController:
    def __init__(self) -> None:
        self.actions: list[str] = []
        self.deck_actions: list[str] = []

    def execute(self, action: str) -> None:
        self.actions.append(action)

    def execute_deck_action(self, button: dict[str, object]) -> None:
        self.deck_actions.append(str(button["id"]))

    def request_normal_shutdown(self) -> None:
        return None

    def schedule_forced_shutdown(self, seconds: int) -> None:
        return None

    def abort_shutdown(self) -> None:
        return None


class WebSocketProtocolTests(unittest.IsolatedAsyncioTestCase):
    token: str

    async def asyncSetUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.old_auth = main.auth_manager
        self.old_timer_manager = main.timer_manager
        self.old_controller = main.system_controller
        self.old_deck_config_store = main.deck_config_store
        self.old_input_controller_factory = main.input_controller_factory
        self.old_connections = dict(main.active_websockets)
        main.active_websockets.clear()

        self.auth = PairingAuth(Path(self.temp_dir.name) / "paired_devices.json")
        pairing_code = self.auth.pairing_code
        assert pairing_code is not None
        token = self.auth.pair(pairing_code, "test-phone")
        assert token is not None
        self.token = token
        main.auth_manager = self.auth

        self.controller = FakeController()
        main.system_controller = self.controller
        main.deck_config_store = DeckConfigStore(Path(self.temp_dir.name) / "deck_config.json")
        self.input_controller = FakeInputController()
        main.input_controller_factory = lambda: self.input_controller
        self.sleep_gate = asyncio.Event()
        self.manager = TimerManager(
            self.controller,
            data_path=Path(self.temp_dir.name) / "timer_state.json",
            broadcast=main.broadcast_timer_state,
            clock=lambda: 1_700_000_000.0,
            sleep=self.blocked_sleep,
            run_sync=self.run_sync,
        )
        await self.manager.restore()
        main.timer_manager = self.manager

    async def asyncTearDown(self) -> None:
        await self.manager.close()
        main.auth_manager = self.old_auth
        main.timer_manager = self.old_timer_manager
        main.system_controller = self.old_controller
        main.deck_config_store = self.old_deck_config_store
        main.input_controller_factory = self.old_input_controller_factory
        main.active_websockets.clear()
        main.active_websockets.update(self.old_connections)
        self.temp_dir.cleanup()

    async def blocked_sleep(self, _seconds: float) -> None:
        await self.sleep_gate.wait()

    async def run_sync(self, function, *args):
        return function(*args)

    async def test_action_dispatch_logs_and_returns_matching_result(self) -> None:
        socket = FakeWebSocket()
        output = StringIO()

        with redirect_stdout(output):
            await main.dispatch_control_message(
                socket,
                {"type": "action", "action": "app.notepad", "request_id": "notepad-1"},
                controller=self.controller,
            )

        self.assertEqual(self.controller.actions, ["app.notepad"])
        self.assertEqual(socket.sent[-1], {
            "type": "command_result",
            "request_id": "notepad-1",
            "ok": True,
            "action": "app.notepad",
        })
        self.assertIn("type='action'", output.getvalue())
        self.assertIn("action='app.notepad'", output.getvalue())
        self.assertIn("OK", output.getvalue())

    async def test_action_failure_is_logged_and_returned_to_client(self) -> None:
        class FailingController(FakeController):
            def execute(self, action: str) -> None:
                raise SystemControlError("Windows uygulaması açılamadı.")

        socket = FakeWebSocket()
        output = StringIO()

        with redirect_stdout(output):
            await main.dispatch_control_message(
                socket,
                {"type": "action", "action": "app.notepad", "request_id": "notepad-fail"},
                controller=FailingController(),
            )

        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(socket.sent[-1]["request_id"], "notepad-fail")
        self.assertIn("ERROR", output.getvalue())
        self.assertIn("Windows uygulaması açılamadı.", output.getvalue())

    async def test_deck_action_dispatch_uses_configured_button_id(self) -> None:
        socket = FakeWebSocket()
        output = StringIO()

        with redirect_stdout(output):
            await main.dispatch_control_message(
                socket,
                {"type": "deck_action", "button_id": "opera", "request_id": "deck-1"},
                controller=self.controller,
            )

        self.assertIn("type='deck_action'", output.getvalue())
        self.assertIn("OK", output.getvalue())
        self.assertEqual(self.controller.deck_actions, ["opera"])
        self.assertEqual(socket.sent[-1]["request_id"], "deck-1")
        self.assertTrue(socket.sent[-1]["ok"])
        self.assertEqual(socket.sent[-1]["button_id"], "opera")

    async def test_unknown_deck_button_is_rejected(self) -> None:
        socket = FakeWebSocket()

        await main.dispatch_control_message(
            socket,
            {"type": "deck_action", "button_id": "unconfigured", "request_id": "deck-bad"},
            controller=self.controller,
        )

        self.assertEqual(self.controller.deck_actions, [])
        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(socket.sent[-1]["request_id"], "deck-bad")

    async def test_action_dispatch_rejects_unknown_id(self) -> None:
        socket = FakeWebSocket()

        await main.dispatch_control_message(
            socket,
            {"type": "action", "action": "shell:whoami", "request_id": "bad-action"},
        )

        self.assertEqual(self.controller.actions, [])
        self.assertEqual(socket.sent[-1]["type"], "command_result")
        self.assertFalse(socket.sent[-1]["ok"])

    async def test_timer_start_validates_mode_and_minutes(self) -> None:
        socket = FakeWebSocket()

        await main.dispatch_control_message(
            socket,
            {"type": "timer_start", "mode": {"mode": "forced"}, "minutes": True},
        )

        snapshot = await self.manager.snapshot()
        self.assertIsNone(snapshot["timer_id"])
        self.assertEqual(snapshot["state_version"], 0)
        self.assertFalse(socket.sent[-1]["ok"])

    async def test_input_event_types_route_to_the_input_controller(self) -> None:
        socket = FakeWebSocket()
        messages = [
            {"type": "mouse_move", "dx": 3, "dy": -4},
            {"type": "mouse_button", "button": "left", "action": "down", "request_id": "mouse-1"},
            {"type": "mouse_scroll", "dx": 120, "dy": -240},
            {"type": "key_text", "text": "İstanbul çığöşü", "request_id": "text-1"},
            {"type": "key_special", "key": "backspace", "request_id": "key-1"},
            {"type": "key_special", "key": "ctrl+c", "request_id": "key-2"},
            {"type": "window_action", "action": "snap_left", "request_id": "window-1"},
        ]

        for message in messages:
            await main.dispatch_control_message(
                socket, message, input_controller=self.input_controller
            )

        self.assertEqual(self.input_controller.events, [
            ("mouse_move", 3, -4),
            ("mouse_button", "left", "down"),
            ("mouse_scroll", 120, -240),
            ("key_text", "İstanbul çığöşü"),
            ("key_special", "backspace"),
            ("key_special", "ctrl+c"),
            ("window_action", "snap_left"),
        ])
        results = [item for item in socket.sent if item.get("type") == "command_result"]
        self.assertEqual([item["request_id"] for item in results], ["mouse-1", "text-1", "key-1", "key-2", "window-1"])
        self.assertTrue(all(item["ok"] for item in results))

    async def test_mouse_move_is_routed_and_sampled_in_terminal_log(self) -> None:
        socket = FakeWebSocket()
        output = StringIO()
        previous_log_at = main._last_mouse_move_log_at
        previous_suppressed = main._suppressed_mouse_move_logs
        main._last_mouse_move_log_at = None
        main._suppressed_mouse_move_logs = 0

        try:
            with redirect_stdout(output):
                await main.dispatch_control_message(
                    socket,
                    {"type": "mouse_move", "dx": 13, "dy": -7},
                    input_controller=self.input_controller,
                )
        finally:
            main._last_mouse_move_log_at = previous_log_at
            main._suppressed_mouse_move_logs = previous_suppressed

        self.assertEqual(self.input_controller.events, [("mouse_move", 13, -7)])
        self.assertIn("type='mouse_move'", output.getvalue())
        self.assertIn("dx=13", output.getvalue())
        self.assertIn("dy=-7", output.getvalue())

    async def test_screen_click_resolves_monitor_and_routes_validated_payload(self) -> None:
        class FakeCapture:
            def get_monitor(self, monitor_id):
                self.monitor_id = monitor_id
                return {
                    "id": monitor_id,
                    "left": -1920,
                    "top": -100,
                    "width": 1920,
                    "height": 1080,
                }

        capture = FakeCapture()
        socket = FakeWebSocket()
        output = StringIO()

        with redirect_stdout(output):
            await main.dispatch_control_message(
                socket,
                {
                    "type": "screen_click",
                    "monitor_id": 2,
                    "x_ratio": 0.25,
                    "y_ratio": 0.75,
                    "button": "right",
                    "request_id": "screen-click-1",
                },
                input_controller=self.input_controller,
                capture_service=capture,
            )

        self.assertIn("type='screen_click'", output.getvalue())
        self.assertIn("OK", output.getvalue())
        self.assertEqual(capture.monitor_id, 2)
        self.assertEqual(self.input_controller.screen_clicks, [(2, 0.25, 0.75, "right")])
        self.assertTrue(socket.sent[-1]["ok"])
        self.assertEqual(socket.sent[-1]["request_id"], "screen-click-1")

    async def test_screen_click_rejects_extra_fields_and_bad_monitor(self) -> None:
        class FakeCapture:
            def get_monitor(self, _monitor_id):
                raise AssertionError("invalid monitor must be rejected before capture lookup")

        socket = FakeWebSocket()
        await main.dispatch_control_message(
            socket,
            {
                "type": "screen_click",
                "monitor_id": True,
                "x_ratio": 0.5,
                "y_ratio": 0.5,
                "button": "left",
            },
            input_controller=self.input_controller,
            capture_service=FakeCapture(),
        )
        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(self.input_controller.screen_clicks, [])

        await main.dispatch_control_message(
            socket,
            {
                "type": "screen_click",
                "monitor_id": 1,
                "x_ratio": 0.5,
                "y_ratio": 0.5,
                "button": "left",
                "command": "not-allowed",
            },
            input_controller=self.input_controller,
            capture_service=FakeCapture(),
        )
        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(self.input_controller.screen_clicks, [])

    async def test_invalid_input_event_returns_error_without_win32_call(self) -> None:
        socket = FakeWebSocket()

        await main.dispatch_control_message(
            socket,
            {"type": "mouse_button", "button": "shell", "action": "down", "request_id": "bad-input"},
            input_controller=InputController(),
        )

        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(socket.sent[-1]["request_id"], "bad-input")
        self.assertIn("Fare tuşu", str(socket.sent[-1]["message"]))

    async def test_input_message_rejects_unexpected_fields(self) -> None:
        socket = FakeWebSocket()

        await main.dispatch_control_message(
            socket,
            {"type": "mouse_move", "dx": 5, "dy": 2, "extra": "unexpected"},
            input_controller=self.input_controller,
        )

        self.assertFalse(socket.sent[-1]["ok"])
        self.assertEqual(self.input_controller.events, [])

    async def test_oversized_control_frame_is_closed_before_json_dispatch(self) -> None:
        socket = FakeWebSocket(
            f"pc-control.v1, auth.{self.token}",
            ["x" * (main.MAX_CONTROL_MESSAGE_LENGTH + 1)],
        )

        await main.control_socket(socket)

        self.assertEqual(socket.close_code, 1009)
        self.assertEqual(self.input_controller.events, [])
        self.assertEqual(self.input_controller.release_count, 1)

    async def test_disconnect_releases_held_inputs(self) -> None:
        socket = FakeWebSocket(
            f"pc-control.v1, auth.{self.token}",
            [json.dumps({"type": "mouse_button", "button": "left", "action": "down"})],
        )

        await main.control_socket(socket)

        self.assertEqual(self.input_controller.events, [("mouse_button", "left", "down")])
        self.assertEqual(self.input_controller.release_count, 1)

    async def test_connect_sends_current_timer_snapshot(self) -> None:
        await self.manager.start("normal", 15)
        socket = FakeWebSocket(f"pc-control.v1, auth.{self.token}")

        await main.control_socket(socket)

        self.assertTrue(socket.accepted)
        self.assertEqual(socket.subprotocol, "pc-control.v1")
        self.assertEqual(socket.sent[0]["type"], "timer_state")
        self.assertEqual(socket.sent[0]["timer_id"], (await self.manager.snapshot())["timer_id"])

    async def test_snapshot_broadcasts_after_state_change(self) -> None:
        socket = FakeWebSocket(f"pc-control.v1, auth.{self.token}")
        main.active_websockets[socket] = self.token

        snapshot = await self.manager.start("normal", 15)

        self.assertIn(snapshot, socket.sent)
        main.active_websockets.pop(socket, None)

    async def test_invalid_token_is_rejected_before_accept(self) -> None:
        socket = FakeWebSocket("pc-control.v1, auth.invalid")

        await main.control_socket(socket)

        self.assertFalse(socket.accepted)
        self.assertEqual(socket.close_code, 1008)
        self.assertEqual(socket.sent, [])


if __name__ == "__main__":
    unittest.main()
