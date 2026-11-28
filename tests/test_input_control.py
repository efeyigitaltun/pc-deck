from __future__ import annotations

import ctypes
import os
import unittest

from backend.input_control import (
    INPUT_MOUSE,
    KEYEVENTF_KEYUP,
    KEYEVENTF_UNICODE,
    MOUSEEVENTF_ABSOLUTE,
    MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP,
    MOUSEEVENTF_MOVE,
    MOUSEEVENTF_VIRTUALDESK,
    MOUSEEVENTF_WHEEL,
    VK_CONTROL,
    VK_RETURN,
    WM_CLOSE,
    InputControlError,
    InputController,
    KeyStroke,
    Win32InputBackend,
    _absolute_desktop_coordinates,
    _process_ancestry,
    screen_ratio_to_pixel,
)


class FakeBackend:
    def __init__(self) -> None:
        self.mouse_moves: list[tuple[int, int]] = []
        self.mouse_buttons: list[tuple[str, bool]] = []
        self.scrolls: list[tuple[int, int]] = []
        self.key_batches: list[list[KeyStroke]] = []
        self.window_actions: list[str] = []
        self.screen_clicks: list[tuple[int, int, str]] = []
        self.fail_on_key: int | None = None

    def send_mouse_move(self, dx: int, dy: int) -> None:
        self.mouse_moves.append((dx, dy))

    def send_mouse_button(self, button: str, down: bool) -> None:
        self.mouse_buttons.append((button, down))

    def send_scroll(self, dx: int, dy: int) -> None:
        self.scrolls.append((dx, dy))

    def send_key_events(self, events: list[KeyStroke]) -> None:
        self.key_batches.append(events)
        if self.fail_on_key is not None and any(event.virtual_key == self.fail_on_key for event in events):
            self.fail_on_key = None
            raise InputControlError("simulated SendInput failure")

    def window_action(self, action: str) -> None:
        self.window_actions.append(action)

    def send_mouse_click_absolute(self, x: int, y: int, button: str) -> None:
        self.screen_clicks.append((x, y, button))


class FakeFunction:
    def __init__(self, callback) -> None:
        self.callback = callback
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        return self.callback(*args)


class FakeUser32:
    def __init__(self) -> None:
        self.posted: list[tuple[int, int, int, int]] = []
        self.input_events: list[tuple[object, ...]] = []
        self.input_size = 0
        self.short_insert_count: int | None = None
        self.SendInput = FakeFunction(self.send_input)
        self.GetForegroundWindow = FakeFunction(lambda: 123)
        self.IsWindow = FakeFunction(lambda _handle: 1)
        self.GetShellWindow = FakeFunction(lambda: 999)
        self.GetWindowThreadProcessId = FakeFunction(self.get_window_process)
        self.PostMessageW = FakeFunction(self.post_message)
        self.ShowWindow = FakeFunction(lambda _handle, _command: 1)
        self.IsZoomed = FakeFunction(lambda _handle: 0)
        metrics = {76: -1920, 77: -100, 78: 3840, 79: 2160}
        self.GetSystemMetrics = FakeFunction(lambda index: metrics[index])

    @staticmethod
    def get_window_process(_handle, process_id) -> int:
        ctypes.cast(process_id, ctypes.POINTER(ctypes.c_uint32)).contents.value = os.getpid() + 1
        return 1

    @staticmethod
    def get_own_window_process(_handle, process_id) -> int:
        ctypes.cast(process_id, ctypes.POINTER(ctypes.c_uint32)).contents.value = os.getpid()
        return 1

    def send_input(self, count, payload, input_size) -> int:
        self.input_size = input_size
        inserted = min(
            count,
            self.short_insert_count if self.short_insert_count is not None else count,
        )
        for index in range(inserted):
            event = payload[index]
            if event.type == INPUT_MOUSE:
                item = event.data.mi
                self.input_events.append(("mouse", item.dx, item.dy, item.mouseData, item.dwFlags))
            else:
                item = event.data.ki
                self.input_events.append(("key", item.wVk, item.wScan, item.dwFlags))
        return inserted

    def post_message(self, handle: int, message: int, wparam: int, lparam: int) -> int:
        self.posted.append((handle, message, wparam, lparam))
        return 1


class ProcessAncestryTests(unittest.TestCase):
    def test_process_ancestry_follows_parent_chain_until_missing(self) -> None:
        self.assertEqual(
            _process_ancestry(42, {42: 21, 21: 7}),
            {42, 21, 7},
        )

    def test_process_ancestry_stops_on_cycles(self) -> None:
        self.assertEqual(
            _process_ancestry(42, {42: 21, 21: 7, 7: 21}),
            {42, 21, 7},
        )


class InputControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = FakeBackend()
        self.controller = InputController(self.backend)

    def test_mouse_move_button_and_scroll_events_are_mapped(self) -> None:
        self.controller.mouse_move(-12, 35)
        self.controller.mouse_button("left", "down")
        self.controller.mouse_button("left", "up")
        self.controller.mouse_button("right", "click")
        self.controller.mouse_scroll(-120, 240)

        self.assertEqual(self.backend.mouse_moves, [(-12, 35)])
        self.assertEqual(self.backend.mouse_buttons, [
            ("left", True), ("left", False), ("right", True), ("right", False),
        ])
        self.assertEqual(self.backend.scrolls, [(-120, 240)])

    def test_screen_click_uses_monitor_offset_and_normalized_ratios(self) -> None:
        monitor = {"id": 1, "left": -1920, "top": -100, "width": 1920, "height": 1080}

        self.assertEqual(screen_ratio_to_pixel(monitor, 0, 0), (-1920, -100))
        self.assertEqual(screen_ratio_to_pixel(monitor, 1, 1), (-1, 979))
        self.controller.screen_click(monitor, 0.5, 0.25, "right")

        self.assertEqual(self.backend.screen_clicks, [(-960, 170, "right")])

    def test_screen_click_rejects_invalid_monitor_ratios_and_buttons(self) -> None:
        monitor = {"id": 1, "left": 0, "top": 0, "width": 1920, "height": 1080}
        for ratio in (True, float("nan"), float("inf"), -0.1, 1.1, "0.5"):
            with self.subTest(ratio=ratio), self.assertRaises(InputControlError):
                self.controller.screen_click(monitor, ratio, 0.5, "left")
        for bad_monitor in (
            {"id": 1, "left": 0, "top": 0, "width": 0, "height": 1080},
            {"id": 1, "left": 0, "top": 0, "width": 1920},
        ):
            with self.subTest(monitor=bad_monitor), self.assertRaises(InputControlError):
                self.controller.screen_click(bad_monitor, 0.5, 0.5, "left")
        with self.assertRaises(InputControlError):
            self.controller.screen_click(monitor, 0.5, 0.5, "middle")

    def test_absolute_desktop_coordinates_cover_virtual_edges(self) -> None:
        bounds = (-1920, -100, 3840, 2160)
        self.assertEqual(_absolute_desktop_coordinates(-1920, -100, *bounds), (0, 0))
        self.assertEqual(_absolute_desktop_coordinates(1919, 2059, *bounds), (65535, 65535))
        with self.assertRaises(InputControlError):
            _absolute_desktop_coordinates(1920, 2059, *bounds)

    def test_invalid_mouse_payloads_are_rejected(self) -> None:
        for args in ((True, 1), (0, 40_000), (1.5, 0)):
            with self.subTest(args=args), self.assertRaises(InputControlError):
                self.controller.mouse_move(*args)
        with self.assertRaises(InputControlError):
            self.controller.mouse_button("middle;right", "down")
        with self.assertRaises(InputControlError):
            self.controller.mouse_button("left", "double")
        with self.assertRaises(InputControlError):
            self.controller.mouse_scroll(0, 20_000)

    def test_unicode_text_encodes_turkish_characters_and_multiline_enter(self) -> None:
        self.controller.key_text("çĞıİöŞü\r\nMerhaba")
        events = [event for batch in self.backend.key_batches for event in batch]
        unicode_units = [
            event.scan_code for event in events
            if event.flags & KEYEVENTF_UNICODE and not event.flags & KEYEVENTF_KEYUP
        ]
        self.assertEqual(unicode_units, [ord(char) for char in "çĞıİöŞüMerhaba"])
        enter_events = [event for event in events if event.virtual_key == VK_RETURN]
        self.assertEqual(len(enter_events), 2)
        self.assertEqual([bool(event.flags & KEYEVENTF_KEYUP) for event in enter_events], [False, True])

    def test_unicode_text_encodes_surrogate_pairs_and_rejects_controls(self) -> None:
        self.controller.key_text("🙂")
        events = [event for batch in self.backend.key_batches for event in batch]
        down_units = [
            event.scan_code for event in events
            if event.flags & KEYEVENTF_UNICODE and not event.flags & KEYEVENTF_KEYUP
        ]
        self.assertEqual(down_units, [0xD83D, 0xDE42])
        with self.assertRaises(InputControlError):
            self.controller.key_text("bad\x00text")
        with self.assertRaises(InputControlError):
            self.controller.key_text("x" * 4097)

    def test_special_keys_and_window_shortcuts_use_fixed_maps(self) -> None:
        for key in ("enter", "backspace", "tab", "escape", "up", "down", "left", "right", "space", "ctrl+c", "ctrl+v"):
            self.controller.key_special(key)
        self.controller.window_action("alt_tab")
        self.controller.window_action("snap_left")
        self.controller.window_action("snap_right")
        self.controller.window_action("move_monitor_next")
        self.controller.window_action("minimize")
        self.controller.window_action("maximize")
        self.controller.window_action("close")

        self.assertEqual(self.backend.window_actions, ["minimize", "maximize", "close"])
        self.assertGreaterEqual(len(self.backend.key_batches), 12)
        with self.assertRaises(InputControlError):
            self.controller.key_special("win+r")
        with self.assertRaises(InputControlError):
            self.controller.key_special("ctrl+alt+delete")
        with self.assertRaises(InputControlError):
            self.controller.window_action("run_command")

    def test_clipboard_shortcuts_send_control_chords_in_order(self) -> None:
        self.controller.key_special("ctrl+c")
        self.controller.key_special("ctrl+v")

        expected = [
            [
                KeyStroke(virtual_key=VK_CONTROL),
                KeyStroke(virtual_key=ord("C")),
                KeyStroke(virtual_key=ord("C"), flags=KEYEVENTF_KEYUP),
                KeyStroke(virtual_key=VK_CONTROL, flags=KEYEVENTF_KEYUP),
            ],
            [
                KeyStroke(virtual_key=VK_CONTROL),
                KeyStroke(virtual_key=ord("V")),
                KeyStroke(virtual_key=ord("V"), flags=KEYEVENTF_KEYUP),
                KeyStroke(virtual_key=VK_CONTROL, flags=KEYEVENTF_KEYUP),
            ],
        ]
        self.assertEqual(self.backend.key_batches, expected)

    def test_release_all_releases_drag_button_and_modifier_after_failure(self) -> None:
        self.controller.mouse_button("left", "down")
        self.backend.fail_on_key = 0x12  # VK_MENU: Alt
        with self.assertRaises(InputControlError):
            self.controller.window_action("alt_tab")

        self.controller.release_all()

        self.assertIn(("left", False), self.backend.mouse_buttons)
        alt_events = [
            event for batch in self.backend.key_batches for event in batch
            if event.virtual_key == 0x12
        ]
        self.assertEqual([bool(event.flags & KEYEVENTF_KEYUP) for event in alt_events], [False, True])

    def test_win32_backend_builds_relative_mouse_scroll_and_unicode_inputs(self) -> None:
        user32 = FakeUser32()
        controller = InputController(Win32InputBackend(user32=user32))

        controller.mouse_move(7, -9)
        controller.mouse_scroll(0, -120)
        controller.key_text("ç")

        self.assertEqual(user32.input_events[0], ("mouse", 7, -9, 0, MOUSEEVENTF_MOVE))
        self.assertEqual(user32.input_events[1], ("mouse", 0, 0, 0xFFFFFF88, MOUSEEVENTF_WHEEL))
        self.assertEqual(user32.input_events[2][0], "key")
        self.assertEqual(user32.input_events[2][2:], (ord("ç"), KEYEVENTF_UNICODE))
        key_up_flags = user32.input_events[3][3]
        if not isinstance(key_up_flags, int):
            self.fail("SendInput key flags should be an integer.")
        self.assertTrue(key_up_flags & KEYEVENTF_KEYUP)
        self.assertGreater(user32.input_size, 0)

    def test_win32_screen_click_sends_absolute_virtual_desktop_click(self) -> None:
        user32 = FakeUser32()
        controller = InputController(Win32InputBackend(user32=user32))
        monitor = {"id": 1, "left": -1920, "top": -100, "width": 1920, "height": 1080}

        controller.screen_click(monitor, 0, 0, "left")

        self.assertEqual(user32.input_events, [
            ("mouse", 0, 0, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK),
            ("mouse", 0, 0, 0, MOUSEEVENTF_LEFTDOWN),
            ("mouse", 0, 0, 0, MOUSEEVENTF_LEFTUP),
        ])

    def test_partial_absolute_click_releases_inserted_mouse_button(self) -> None:
        user32 = FakeUser32()
        user32.short_insert_count = 2
        controller = InputController(Win32InputBackend(user32=user32))
        monitor = {"id": 1, "left": -1920, "top": -100, "width": 1920, "height": 1080}

        with self.assertRaises(InputControlError):
            controller.screen_click(monitor, 0, 0, "left")

        self.assertEqual(
            [event[4] for event in user32.input_events if event[0] == "mouse"],
            [MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
             MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP],
        )

    def test_partial_sendinput_releases_an_unmatched_keydown(self) -> None:
        user32 = FakeUser32()
        user32.short_insert_count = 1
        backend = Win32InputBackend(user32=user32)

        with self.assertRaises(InputControlError):
            backend.send_key_events([
                KeyStroke(virtual_key=0x41),
                KeyStroke(virtual_key=0x41, flags=KEYEVENTF_KEYUP),
            ])

        self.assertEqual(user32.input_events, [
            ("key", 0x41, 0, 0),
            ("key", 0x41, 0, KEYEVENTF_KEYUP),
        ])

    def test_close_posts_wm_close_and_protects_server_window(self) -> None:
        user32 = FakeUser32()
        backend = Win32InputBackend(user32=user32)

        backend.window_action("close")
        self.assertEqual(user32.posted, [(123, WM_CLOSE, 0, 0)])

        user32.GetWindowThreadProcessId = FakeFunction(user32.get_own_window_process)
        with self.assertRaises(InputControlError):
            backend.window_action("close")
        self.assertEqual(user32.posted, [(123, WM_CLOSE, 0, 0)])

    def test_close_protects_a_known_server_host_process(self) -> None:
        user32 = FakeUser32()
        backend = Win32InputBackend(
            user32=user32,
            protected_process_ids={os.getpid() + 1},
        )

        with self.assertRaises(InputControlError):
            backend.window_action("close")
        self.assertEqual(user32.posted, [])


if __name__ == "__main__":
    unittest.main()
