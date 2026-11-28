"""Validated Windows mouse, keyboard, and foreground-window input."""

from __future__ import annotations

import ctypes
import logging
import math
import os
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_LWIN = 0x5B

WM_CLOSE = 0x0010
SW_MINIMIZE = 6
SW_MAXIMIZE = 3
SW_RESTORE = 9

MAX_MOUSE_DELTA = 32767
MAX_WHEEL_DELTA = 12000
MAX_TEXT_LENGTH = 4096

_SPECIAL_KEYS = {
    "enter": VK_RETURN,
    "backspace": VK_BACK,
    "tab": VK_TAB,
    "escape": VK_ESCAPE,
    "up": VK_UP,
    "down": VK_DOWN,
    "left": VK_LEFT,
    "right": VK_RIGHT,
    "space": VK_SPACE,
}
_SPECIAL_CHORDS = {"ctrl+c": ord("C"), "ctrl+v": ord("V")}
_MOUSE_BUTTONS = {"left", "right", "middle"}
_WINDOW_ACTIONS = {
    "alt_tab", "minimize", "maximize", "close", "snap_left", "snap_right",
    "move_monitor_next",
}
_MODIFIER_KEYS = (VK_MENU, VK_SHIFT, VK_CONTROL, VK_LWIN)


class InputControlError(ValueError):
    """An input event is invalid or the Windows API could not apply it."""


@dataclass(frozen=True)
class KeyStroke:
    """One virtual-key or KEYEVENTF_UNICODE keyboard input."""

    virtual_key: int = 0
    scan_code: int = 0
    flags: int = 0


class _InputBackend(Protocol):
    def send_mouse_move(self, dx: int, dy: int) -> None: ...

    def send_mouse_button(self, button: str, down: bool) -> None: ...

    def send_scroll(self, dx: int, dy: int) -> None: ...

    def send_key_events(self, events: list[KeyStroke]) -> None: ...

    def send_mouse_click_absolute(self, x: int, y: int, button: str) -> None: ...

    def window_action(self, action: str) -> None: ...


def _key_pair(virtual_key: int) -> list[KeyStroke]:
    return [
        KeyStroke(virtual_key=virtual_key),
        KeyStroke(virtual_key=virtual_key, flags=KEYEVENTF_KEYUP),
    ]


def _unicode_text_events(text: str) -> list[KeyStroke]:
    """Build UTF-16 keyboard events; line breaks become real Enter presses."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    events: list[KeyStroke] = []
    for character in normalized:
        if character == "\n":
            events.extend(_key_pair(VK_RETURN))
            continue
        if character == "\t":
            events.extend(_key_pair(VK_TAB))
            continue
        try:
            encoded = character.encode("utf-16-le", errors="strict")
        except UnicodeEncodeError as exc:
            raise InputControlError("Metin geçersiz Unicode karakteri içeriyor.") from exc
        for offset in range(0, len(encoded), 2):
            code_unit = int.from_bytes(encoded[offset:offset + 2], "little")
            events.append(KeyStroke(scan_code=code_unit, flags=KEYEVENTF_UNICODE))
            events.append(KeyStroke(scan_code=code_unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
    return events


def _integer(value: object, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise InputControlError(f"{name} değeri {minimum} ile {maximum} arasında tam sayı olmalı.")
    return value


def screen_ratio_to_pixel(
    monitor: Mapping[str, object], x_ratio: object, y_ratio: object
) -> tuple[int, int]:
    """Convert normalized monitor coordinates into virtual-desktop pixels."""
    try:
        left = _integer(monitor["left"], "Monitör left", -2_147_483_648, 2_147_483_647)
        top = _integer(monitor["top"], "Monitör top", -2_147_483_648, 2_147_483_647)
        width = _integer(monitor["width"], "Monitör width", 1, 2_147_483_647)
        height = _integer(monitor["height"], "Monitör height", 1, 2_147_483_647)
    except (KeyError, TypeError) as exc:
        raise InputControlError("Monitör geometrisi geçersiz.") from exc

    ratios: list[float] = []
    for value, name in ((x_ratio, "x_ratio"), (y_ratio, "y_ratio")):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputControlError(f"{name} değeri 0 ile 1 arasında sayı olmalı.")
        ratio = float(value)
        if not math.isfinite(ratio) or not 0 <= ratio <= 1:
            raise InputControlError(f"{name} değeri 0 ile 1 arasında sonlu sayı olmalı.")
        ratios.append(ratio)

    x = left + round(ratios[0] * (width - 1))
    y = top + round(ratios[1] * (height - 1))
    return x, y


def _absolute_desktop_coordinates(
    x: int, y: int, left: int, top: int, width: int, height: int
) -> tuple[int, int]:
    """Normalize a pixel coordinate to SendInput's virtual-desktop range."""
    for value, name in ((x, "x"), (y, "y"), (left, "left"), (top, "top")):
        _integer(value, name, -2_147_483_648, 2_147_483_647)
    _integer(width, "width", 1, 2_147_483_647)
    _integer(height, "height", 1, 2_147_483_647)
    if not left <= x < left + width or not top <= y < top + height:
        raise InputControlError("Tıklama koordinatı sanal masaüstünün dışında.")
    normalized_x = 0 if width == 1 else round((x - left) * 65535 / (width - 1))
    normalized_y = 0 if height == 1 else round((y - top) * 65535 / (height - 1))
    return normalized_x, normalized_y


class InputController:
    """Validates input and tracks injected held states for disconnect cleanup."""

    def __init__(self, backend: _InputBackend | None = None) -> None:
        self._backend: _InputBackend = backend or Win32InputBackend()
        self._pressed_buttons: set[str] = set()
        self._pressed_modifiers: set[int] = set()
        self._lock = threading.RLock()

    def mouse_move(self, dx: object, dy: object) -> None:
        relative_x = _integer(dx, "dx", -MAX_MOUSE_DELTA, MAX_MOUSE_DELTA)
        relative_y = _integer(dy, "dy", -MAX_MOUSE_DELTA, MAX_MOUSE_DELTA)
        if relative_x or relative_y:
            self._backend.send_mouse_move(relative_x, relative_y)

    def mouse_button(self, button: object, action: object) -> None:
        if not isinstance(button, str) or button not in _MOUSE_BUTTONS:
            raise InputControlError("Fare tuşu left, right veya middle olmalı.")
        if not isinstance(action, str) or action not in {"down", "up", "click"}:
            raise InputControlError("Fare tuşu eylemi down, up veya click olmalı.")
        if action == "click":
            self.mouse_button(button, "down")
            try:
                self.mouse_button(button, "up")
            finally:
                if button in self._pressed_buttons:
                    self.mouse_button(button, "up")
            return

        with self._lock:
            if action == "down":
                self._pressed_buttons.add(button)
                try:
                    self._backend.send_mouse_button(button, True)
                except Exception:
                    try:
                        self._backend.send_mouse_button(button, False)
                    finally:
                        self._pressed_buttons.discard(button)
                    raise
            else:
                self._backend.send_mouse_button(button, False)
                self._pressed_buttons.discard(button)

    def mouse_scroll(self, dx: object, dy: object) -> None:
        # dx/dy are Windows wheel deltas; one notch is 120 units.
        horizontal = _integer(dx, "dx", -MAX_WHEEL_DELTA, MAX_WHEEL_DELTA)
        vertical = _integer(dy, "dy", -MAX_WHEEL_DELTA, MAX_WHEEL_DELTA)
        if horizontal or vertical:
            self._backend.send_scroll(horizontal, vertical)

    def screen_click(
        self,
        monitor: Mapping[str, object],
        x_ratio: object,
        y_ratio: object,
        button: object,
    ) -> None:
        if not isinstance(button, str) or button not in {"left", "right"}:
            raise InputControlError("Ekran tıklaması left veya right olmalı.")
        x, y = screen_ratio_to_pixel(monitor, x_ratio, y_ratio)
        with self._lock:
            self._backend.send_mouse_click_absolute(x, y, button)

    def key_text(self, text: object) -> None:
        if not isinstance(text, str) or len(text) > MAX_TEXT_LENGTH:
            raise InputControlError(f"Metin en fazla {MAX_TEXT_LENGTH} karakter olabilir.")
        if any(
            (ord(character) < 32 and character not in "\n\r\t")
            or 0x7F <= ord(character) <= 0x9F
            for character in text
        ):
            raise InputControlError("Metin desteklenmeyen kontrol karakteri içeriyor.")
        events = _unicode_text_events(text)
        if events:
            self._backend.send_key_events(events)

    def key_special(self, key: object) -> None:
        if not isinstance(key, str):
            raise InputControlError("Özel tuş izin listesinde değil.")
        chord_key = _SPECIAL_CHORDS.get(key)
        if chord_key is not None:
            self._backend.send_key_events([
                KeyStroke(virtual_key=VK_CONTROL),
                KeyStroke(virtual_key=chord_key),
                KeyStroke(virtual_key=chord_key, flags=KEYEVENTF_KEYUP),
                KeyStroke(virtual_key=VK_CONTROL, flags=KEYEVENTF_KEYUP),
            ])
            return
        if key not in _SPECIAL_KEYS:
            raise InputControlError("Özel tuş izin listesinde değil.")
        self._backend.send_key_events(_key_pair(_SPECIAL_KEYS[key]))

    def window_action(self, action: object) -> None:
        if not isinstance(action, str) or action not in _WINDOW_ACTIONS:
            raise InputControlError("Pencere eylemi izin listesinde değil.")
        if action in {"minimize", "maximize", "close"}:
            self._backend.window_action(action)
            return

        if action == "alt_tab":
            modifiers, key = (VK_MENU,), VK_TAB
        elif action == "snap_left":
            modifiers, key = (VK_LWIN,), VK_LEFT
        elif action == "snap_right":
            modifiers, key = (VK_LWIN,), VK_RIGHT
        else:
            modifiers, key = (VK_LWIN, VK_SHIFT), VK_RIGHT

        try:
            for modifier in modifiers:
                self._pressed_modifiers.add(modifier)
                self._backend.send_key_events([KeyStroke(virtual_key=modifier)])
            self._backend.send_key_events(_key_pair(key))
        finally:
            self._release_modifiers()

    def _release_modifiers(self) -> None:
        first_error: Exception | None = None
        for modifier in reversed(_MODIFIER_KEYS):
            if modifier not in self._pressed_modifiers:
                continue
            try:
                self._backend.send_key_events([
                    KeyStroke(virtual_key=modifier, flags=KEYEVENTF_KEYUP),
                ])
            except Exception as exc:  # noqa: BLE001 - continue releasing every held modifier
                first_error = first_error or exc
            else:
                self._pressed_modifiers.discard(modifier)
        if first_error:
            raise InputControlError("Basılı modifier tuşları serbest bırakılamadı.") from first_error

    def release_all(self) -> None:
        """Release every input this connection may have left held."""
        first_error: Exception | None = None
        with self._lock:
            for button in tuple(self._pressed_buttons):
                try:
                    self._backend.send_mouse_button(button, False)
                except Exception as exc:  # noqa: BLE001 - continue releasing every held button
                    first_error = first_error or exc
                else:
                    self._pressed_buttons.discard(button)
            try:
                self._release_modifiers()
            except Exception as exc:  # noqa: BLE001 - continue releasing all tracked input
                first_error = first_error or exc
        if first_error:
            raise InputControlError("Basılı fare veya modifier tuşları serbest bırakılamadı.") from first_error


# Use fixed-width Windows types. ctypes.c_long is 64-bit on some non-Windows
# platforms, while Win32 LONG is always 32-bit.
_DWORD = ctypes.c_uint32
_WORD = ctypes.c_uint16
_LONG = ctypes.c_int32
_UINT = ctypes.c_uint32
_ULONG_PTR = ctypes.c_size_t
_HWND = ctypes.c_void_p
_WPARAM = ctypes.c_size_t
_LPARAM = ctypes.c_ssize_t


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", _LONG),
        ("dy", _LONG),
        ("mouseData", _DWORD),
        ("dwFlags", _DWORD),
        ("time", _DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", _WORD),
        ("wScan", _WORD),
        ("dwFlags", _DWORD),
        ("time", _DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", _DWORD), ("wParamL", _WORD), ("wParamH", _WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", _DWORD), ("data", _INPUTUNION)]


TH32CS_SNAPPROCESS = 0x00000002
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_MAX_PATH = 260


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", _DWORD),
        ("cntUsage", _DWORD),
        ("th32ProcessID", _DWORD),
        ("th32DefaultHeapID", _ULONG_PTR),
        ("th32ModuleID", _DWORD),
        ("cntThreads", _DWORD),
        ("th32ParentProcessID", _DWORD),
        ("pcPriClassBase", _LONG),
        ("dwFlags", _DWORD),
        ("szExeFile", ctypes.c_wchar * _MAX_PATH),
    ]


def _process_ancestry(starting_process_id: int, parent_by_process: dict[int, int]) -> set[int]:
    """Return a process and its ancestors, stopping safely on missing parents or cycles."""
    process_ids: set[int] = set()
    current = starting_process_id
    while current and current not in process_ids:
        process_ids.add(current)
        current = parent_by_process.get(current, 0)
    return process_ids


class Win32InputBackend:
    """Thin ctypes wrapper for SendInput and safe foreground-window messages."""

    def __init__(self, user32=None, *, protected_process_ids: set[int] | None = None) -> None:
        self._user32 = user32
        self._protected_process_ids_override = (
            frozenset(protected_process_ids) if protected_process_ids is not None else None
        )
        self._host_process_ids_cache: frozenset[int] | None = None

    def _api(self):
        if self._user32 is None:
            if os.name != "nt":
                raise InputControlError("Giriş denetimi yalnızca Windows sunucusunda kullanılabilir.")
            try:
                self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            except (AttributeError, OSError) as exc:
                raise InputControlError("Windows user32 API yüklenemedi.") from exc
            self._configure_api()
        return self._user32

    def _configure_api(self) -> None:
        if self._user32 is None:
            return
        signatures = {
            "SendInput": ([_UINT, ctypes.POINTER(_INPUT), ctypes.c_int], _UINT),
            "GetForegroundWindow": ([], _HWND),
            "IsWindow": ([_HWND], ctypes.c_int),
            "GetShellWindow": ([], _HWND),
            "GetConsoleWindow": ([], _HWND),
            "GetSystemMetrics": ([ctypes.c_int], ctypes.c_int),
            "GetWindowThreadProcessId": ([_HWND, ctypes.POINTER(_DWORD)], _DWORD),
            "PostMessageW": ([_HWND, _UINT, _WPARAM, _LPARAM], ctypes.c_int),
            "ShowWindow": ([_HWND, ctypes.c_int], ctypes.c_int),
            "IsZoomed": ([_HWND], ctypes.c_int),
        }
        for name, (argtypes, restype) in signatures.items():
            function = getattr(self._user32, name, None)
            if function is not None:
                function.argtypes = argtypes
                function.restype = restype

    def _send_inputs(self, inputs: list[_INPUT]) -> None:
        if not inputs:
            return
        user32 = self._api()
        array_type = _INPUT * len(inputs)
        payload = array_type(*inputs)
        inserted = user32.SendInput(len(inputs), payload, ctypes.sizeof(_INPUT))
        if inserted != len(inputs):
            inserted_count = max(0, min(int(inserted), len(inputs)))
            try:
                inserted_inputs = inputs[:inserted_count]
                self._release_unmatched_keydowns(user32, inserted_inputs)
                self._release_unmatched_mouse_buttons(user32, inserted_inputs)
            except Exception:
                logger.exception("Failed to release a partially inserted input event")
            error_code = ctypes.get_last_error() if os.name == "nt" else 0
            raise InputControlError(
                "SendInput olayı Windows'a iletemedi; hedef uygulama yönetici yetkisiyle çalışıyor olabilir. "
                f"Windows hata kodu: {error_code}."
            )

    def _release_unmatched_keydowns(self, user32, inserted_inputs: list[_INPUT]) -> None:
        pressed: dict[tuple[int, int, bool], None] = {}
        for input_event in inserted_inputs:
            if input_event.type != INPUT_KEYBOARD:
                continue
            key = input_event.data.ki
            is_unicode = bool(key.dwFlags & KEYEVENTF_UNICODE)
            identity = (key.wVk, key.wScan, is_unicode)
            if key.dwFlags & KEYEVENTF_KEYUP:
                pressed.pop(identity, None)
            else:
                pressed[identity] = None
        if not pressed:
            return
        releases = [
            self._keyboard_input(KeyStroke(
                virtual_key=virtual_key,
                scan_code=scan_code,
                flags=(KEYEVENTF_UNICODE if is_unicode else 0) | KEYEVENTF_KEYUP,
            ))
            for virtual_key, scan_code, is_unicode in pressed
        ]
        array_type = _INPUT * len(releases)
        payload = array_type(*releases)
        user32.SendInput(len(releases), payload, ctypes.sizeof(_INPUT))

    def _release_unmatched_mouse_buttons(self, user32, inserted_inputs: list[_INPUT]) -> None:
        button_flags = {
            MOUSEEVENTF_LEFTDOWN: MOUSEEVENTF_LEFTUP,
            MOUSEEVENTF_RIGHTDOWN: MOUSEEVENTF_RIGHTUP,
            MOUSEEVENTF_MIDDLEDOWN: MOUSEEVENTF_MIDDLEUP,
        }
        release_flags = {
            MOUSEEVENTF_LEFTUP, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_MIDDLEUP,
        }
        pressed: dict[int, None] = {}
        for input_event in inserted_inputs:
            if input_event.type != INPUT_MOUSE:
                continue
            flags = input_event.data.mi.dwFlags
            for down_flag, up_flag in button_flags.items():
                if flags & down_flag:
                    pressed[up_flag] = None
            for up_flag in release_flags:
                if flags & up_flag:
                    pressed.pop(up_flag, None)
        if not pressed:
            return
        releases = [self._mouse_input(0, 0, 0, flag) for flag in pressed]
        array_type = _INPUT * len(releases)
        payload = array_type(*releases)
        user32.SendInput(len(releases), payload, ctypes.sizeof(_INPUT))

    @staticmethod
    def _mouse_input(dx: int, dy: int, data: int, flags: int) -> _INPUT:
        event = _INPUT()
        event.type = INPUT_MOUSE
        event.data.mi = _MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
        return event

    @staticmethod
    def _keyboard_input(stroke: KeyStroke) -> _INPUT:
        event = _INPUT()
        event.type = INPUT_KEYBOARD
        event.data.ki = _KEYBDINPUT(stroke.virtual_key, stroke.scan_code, stroke.flags, 0, 0)
        return event

    def send_mouse_move(self, dx: int, dy: int) -> None:
        self._send_inputs([self._mouse_input(dx, dy, 0, MOUSEEVENTF_MOVE)])

    def send_mouse_button(self, button: str, down: bool) -> None:
        flags = {
            ("left", True): MOUSEEVENTF_LEFTDOWN,
            ("left", False): MOUSEEVENTF_LEFTUP,
            ("right", True): MOUSEEVENTF_RIGHTDOWN,
            ("right", False): MOUSEEVENTF_RIGHTUP,
            ("middle", True): MOUSEEVENTF_MIDDLEDOWN,
            ("middle", False): MOUSEEVENTF_MIDDLEUP,
        }[(button, down)]
        self._send_inputs([self._mouse_input(0, 0, 0, flags)])

    def send_scroll(self, dx: int, dy: int) -> None:
        inputs: list[_INPUT] = []
        if dy:
            inputs.append(self._mouse_input(0, 0, dy, MOUSEEVENTF_WHEEL))
        if dx:
            inputs.append(self._mouse_input(0, 0, dx, MOUSEEVENTF_HWHEEL))
        self._send_inputs(inputs)

    def send_key_events(self, events: list[KeyStroke]) -> None:
        self._send_inputs([self._keyboard_input(event) for event in events])

    def send_mouse_click_absolute(self, x: int, y: int, button: str) -> None:
        user32 = self._api()
        metrics = getattr(user32, "GetSystemMetrics", None)
        if metrics is None:
            raise InputControlError("Windows sanal masaüstü ölçümleri alınamadı.")
        left = int(metrics(76))
        top = int(metrics(77))
        width = int(metrics(78))
        height = int(metrics(79))
        normalized_x, normalized_y = _absolute_desktop_coordinates(
            x, y, left, top, width, height
        )
        button_flags = {
            "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
            "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        }
        if button not in button_flags:
            raise InputControlError("Ekran tıklaması left veya right olmalı.")
        down_flag, up_flag = button_flags[button]
        self._send_inputs([
            self._mouse_input(
                normalized_x,
                normalized_y,
                0,
                MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            ),
            self._mouse_input(0, 0, 0, down_flag),
            self._mouse_input(0, 0, 0, up_flag),
        ])

    def _host_process_ids(self) -> frozenset[int]:
        if self._protected_process_ids_override is not None:
            return self._protected_process_ids_override
        if self._host_process_ids_cache is not None:
            return self._host_process_ids_cache

        process_ids = {os.getpid()}
        if os.name == "nt":
            snapshot = None
            kernel32 = None
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.CreateToolhelp32Snapshot.argtypes = [_DWORD, _DWORD]
                kernel32.CreateToolhelp32Snapshot.restype = _HWND
                kernel32.Process32FirstW.argtypes = [_HWND, ctypes.POINTER(_PROCESSENTRY32W)]
                kernel32.Process32FirstW.restype = ctypes.c_int
                kernel32.Process32NextW.argtypes = [_HWND, ctypes.POINTER(_PROCESSENTRY32W)]
                kernel32.Process32NextW.restype = ctypes.c_int
                kernel32.CloseHandle.argtypes = [_HWND]
                kernel32.CloseHandle.restype = ctypes.c_int
                snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
                if not snapshot or snapshot == _INVALID_HANDLE_VALUE:
                    return frozenset(process_ids)

                parent_by_process: dict[int, int] = {}
                entry = _PROCESSENTRY32W()
                entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
                has_entry = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
                while has_entry:
                    parent_by_process[entry.th32ProcessID] = entry.th32ParentProcessID
                    entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
                    has_entry = kernel32.Process32NextW(snapshot, ctypes.byref(entry))

                process_ids.update(_process_ancestry(os.getpid(), parent_by_process))
            except (AttributeError, OSError, TypeError, ValueError):
                pass
            finally:
                if kernel32 is not None and snapshot and snapshot != _INVALID_HANDLE_VALUE:
                    try:
                        kernel32.CloseHandle(snapshot)
                    except (AttributeError, OSError):
                        pass

        self._host_process_ids_cache = frozenset(process_ids)
        return self._host_process_ids_cache

    def _foreground_window(self, *, protect_current_process: bool = False):
        user32 = self._api()
        handle = user32.GetForegroundWindow()
        if not handle or not user32.IsWindow(handle):
            raise InputControlError("Etkin pencere bulunamadı.")
        if handle == user32.GetShellWindow():
            raise InputControlError("Windows masaüstü penceresi bu işlem için korunuyor.")
        process_id = _DWORD()
        if not user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id)):
            raise InputControlError("Etkin pencerenin sahibi belirlenemedi.")
        if protect_current_process:
            get_console_window = getattr(user32, "GetConsoleWindow", None)
            if get_console_window is not None and handle == get_console_window():
                raise InputControlError("PC Kontrol Merkezi'nin sunucu konsolu kapatılamaz.")
            if process_id.value in self._host_process_ids():
                raise InputControlError("PC Kontrol Merkezi'ni çalıştıran pencere kapatılamaz.")
        return handle

    def window_action(self, action: str) -> None:
        user32 = self._api()
        handle = self._foreground_window(protect_current_process=action == "close")
        if action == "close":
            if not user32.PostMessageW(handle, WM_CLOSE, 0, 0):
                raise InputControlError("Etkin pencereye güvenli kapatma isteği gönderilemedi.")
            return
        if action == "minimize":
            user32.ShowWindow(handle, SW_MINIMIZE)
            return
        if action == "maximize":
            command = SW_RESTORE if user32.IsZoomed(handle) else SW_MAXIMIZE
            user32.ShowWindow(handle, command)
            return
        raise InputControlError("Pencere eylemi Win32 API izin listesinde değil.")
