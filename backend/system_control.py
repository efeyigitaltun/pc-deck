"""Safe, fixed Windows desktop actions used by the control WebSocket."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from ctypes import wintypes
from pathlib import Path, PureWindowsPath
from typing import Any, ClassVar
from urllib.parse import urlsplit


class _KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _HardwareInput(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _InputUnion(ctypes.Union):
    _fields_ = [
        ("mi", _MouseInput),
        ("ki", _KeyboardInput),
        ("hi", _HardwareInput),
    ]


class _Input(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [("type", wintypes.DWORD), ("union", _InputUnion)]


class SystemControlError(RuntimeError):
    """An allowed system operation could not be completed."""


BLOCKED_CUSTOM_EXECUTABLES = frozenset({
    "cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "mshta.exe",
})


class SystemController:
    """Run only the named, server-defined Windows actions."""

    ALLOWED_ACTIONS = frozenset({
        "app.opera",
        "app.calculator",
        "app.notepad",
        "app.explorer",
        "app.discord",
        "app.steam",
        "app.epic",
        "app.spotify",
        "app.obs",
        "app.vscode",
        "web.youtube",
        "web.twitch",
        "web.capcut",
        "web.whatsapp",
        "media.volume_up",
        "media.volume_down",
        "media.mute",
        "media.play_pause",
        "media.next",
        "media.previous",
        "system.lock",
        "system.monitor_off",
        "system.sleep",
    })

    _MEDIA_KEYS: ClassVar[dict[str, int]] = {
        "media.volume_up": 0xAF,
        "media.volume_down": 0xAE,
        "media.mute": 0xAD,
        "media.play_pause": 0xB3,
        "media.next": 0xB0,
        "media.previous": 0xB1,
    }
    _KEYEVENTF_KEYUP = 0x0002
    _INPUT_KEYBOARD = 1
    _HWND_BROADCAST = 0xFFFF
    _WM_SYSCOMMAND = 0x0112
    _SC_MONITORPOWER = 0xF170

    def __init__(
        self,
        *,
        platform_name: str | None = None,
        popen: Callable[..., Any] | None = None,
        run: Callable[..., Any] | None = None,
        user32: Any | None = None,
        opera_paths: Sequence[str | Path] | None = None,
        system_root: str | Path | None = None,
        local_app_data: str | Path | None = None,
        startfile: Callable[[str], Any] | None = None,
    ) -> None:
        self._platform_name = platform_name or sys.platform
        self._popen = popen or subprocess.Popen
        self._run = run or subprocess.run
        self._user32 = user32
        self._system_root = Path(system_root or os.environ.get("SystemRoot", r"C:\\Windows"))
        self._local_app_data = Path(
            local_app_data
            if local_app_data is not None
            else os.environ.get("LOCALAPPDATA", r"C:\\Users\\Default\\AppData\\Local")
        )
        self._startfile = startfile or getattr(os, "startfile", None)
        self._opera_paths = (
            tuple(Path(path) for path in opera_paths)
            if opera_paths is not None
            else self._default_opera_paths()
        )

    def _default_opera_paths(self) -> tuple[Path, ...]:
        install_dirs = [self._local_app_data / "Programs" / "Opera GX"]
        install_dirs.extend(
            Path(root) / "Opera GX"
            for root in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"))
            if root
        )
        return tuple(
            install_dir / executable
            for install_dir in install_dirs
            for executable in ("launcher.exe", "opera.exe")
        )

    def _require_windows(self) -> None:
        if self._platform_name != "win32":
            raise SystemControlError("Bu masaüstü eylemi yalnızca Windows'ta kullanılabilir.")

    def _windows_api(self) -> Any:
        self._require_windows()
        if self._user32 is None:
            user32 = ctypes.windll.user32
            user32.SendInput.argtypes = (
                wintypes.UINT,
                ctypes.POINTER(_Input),
                ctypes.c_int,
            )
            user32.SendInput.restype = wintypes.UINT
            self._user32 = user32
        return self._user32

    def _launch_system_app(self, relative_path: Path) -> None:
        executable = self._system_root / relative_path
        if not executable.is_file():
            raise SystemControlError(f"Windows uygulaması bulunamadı: {executable.name}.")
        self._popen([str(executable)], shell=False)

    def _launch_opera(self) -> None:
        self._launch_known_app("Opera GX", self._opera_paths)

    def _start_uri(self, uri: str) -> None:
        self._require_windows()
        if self._startfile is None:
            raise SystemControlError("Windows URI başlatıcısı kullanılamıyor.")
        try:
            self._startfile(uri)
        except OSError as exc:
            raise SystemControlError(f"Windows hedefi açılamadı: {uri}") from exc

    def _open_web_url(self, url: str) -> None:
        self._validate_web_url(url)
        self._start_uri(url)

    @staticmethod
    def _validate_web_url(url: object) -> str:
        if not isinstance(url, str) or len(url) > 2048 or any(ord(char) < 32 for char in url):
            raise SystemControlError("Web adresi geçersiz.")
        try:
            parsed = urlsplit(url)
            _ = parsed.port
        except ValueError as exc:
            raise SystemControlError("Web adresi geçersiz.") from exc
        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or "\\\\" in url
        ):
            raise SystemControlError("Yalnız HTTP veya HTTPS adresi açılabilir.")
        return url

    def _launch_discord(self) -> None:
        update_exe = self._local_app_data / "Discord" / "Update.exe"
        if update_exe.is_file():
            try:
                self._popen([str(update_exe), "--processStart", "Discord.exe"], shell=False)
                return
            except (OSError, subprocess.SubprocessError):
                pass

        app_data = os.environ.get("APPDATA")
        if app_data:
            shortcuts = (
                Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Discord Inc" / "Discord.lnk",
                Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Discord" / "Discord.lnk",
            )
            shortcut = next((path for path in shortcuts if path.is_file()), None)
            if shortcut is not None:
                self._start_uri(str(shortcut))
                return
        raise SystemControlError("Discord kurulumu bulunamadı.")

    def _launch_known_app(self, app_name: str, candidates: Sequence[Path]) -> None:
        executable = next((path for path in candidates if path.is_file()), None)
        if executable is None:
            raise SystemControlError(f"{app_name} kurulumu bulunamadı.")
        self._popen([str(executable)], shell=False)

    def _launch_obs(self) -> None:
        roots = tuple(
            Path(root)
            for root in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"))
            if root
        )
        candidates = tuple(
            root / "obs-studio" / "bin" / architecture / executable
            for root in roots
            for architecture, executable in (("64bit", "obs64.exe"), ("32bit", "obs32.exe"))
        )
        self._launch_known_app("OBS Studio", candidates)

    def _launch_vscode(self) -> None:
        roots = tuple(
            Path(root)
            for root in (
                os.environ.get("LOCALAPPDATA"),
                os.environ.get("PROGRAMFILES"),
                os.environ.get("PROGRAMFILES(X86)"),
            )
            if root
        )
        self._launch_known_app(
            "Visual Studio Code",
            tuple(root / "Programs" / "Microsoft VS Code" / "Code.exe" for root in roots[:1])
            + tuple(root / "Microsoft VS Code" / "Code.exe" for root in roots[1:]),
        )

    def _launch_spotify(self) -> None:
        try:
            self._start_uri("spotify:")
        except SystemControlError:
            self._open_web_url("https://open.spotify.com/")

    def _launch_builtin_uri(self, uri: str) -> None:
        self._start_uri(uri)

    @staticmethod
    def _validate_local_executable(path: object) -> Path:
        if not isinstance(path, str) or len(path) > 1024 or any(ord(char) < 32 for char in path):
            raise SystemControlError("Uygulama yolu geçersiz.")
        windows_path = PureWindowsPath(path)
        if (
            not windows_path.is_absolute()
            or not windows_path.drive
            or windows_path.drive.startswith("\\\\")
            or windows_path.suffix.lower() != ".exe"
        ):
            raise SystemControlError("Yalnız mutlak yerel .exe dosyası açılabilir.")
        if windows_path.name.casefold() in BLOCKED_CUSTOM_EXECUTABLES:
            raise SystemControlError("Komut yorumlayıcısı veya script host özel tuş olarak açılamaz.")
        executable = Path(str(windows_path))
        if not executable.is_file():
            raise SystemControlError(f"Uygulama dosyası bulunamadı: {executable.name}.")
        return executable

    def execute_deck_action(self, button: dict[str, Any]) -> None:
        """Execute a persisted Deck button without accepting shell input."""
        if not isinstance(button, dict) or not isinstance(button.get("action"), dict):
            raise SystemControlError("Deck tuşu yapılandırması geçersiz.")
        action = button["action"]
        action_type = action.get("type")
        if action_type == "multi":
            # Validate the entire sequence before performing its first side effect.
            from .deck_config import DeckConfigError, DeckConfigStore

            try:
                steps = DeckConfigStore._validate_action(action)["steps"]
            except DeckConfigError as exc:
                raise SystemControlError(str(exc)) from exc
            for index, step in enumerate(steps, start=1):
                try:
                    if step["type"] == "delay":
                        time.sleep(step["ms"] / 1000)
                    else:
                        self.execute_deck_action({"action": step})
                except SystemControlError as exc:
                    raise SystemControlError(f"Çoklu aksiyon {index}/{len(steps)} adımında durdu: {exc} Önceki adımlar geri alınmadı.") from exc
            return
        if action_type == "builtin":
            action_id = action.get("action")
            if not isinstance(action_id, str) or action_id not in self.ALLOWED_ACTIONS:
                raise SystemControlError("Deck eylemi izin listesinde değil.")
            self.execute(action_id)
            return
        if action_type == "executable":
            self._require_windows()
            executable = self._validate_local_executable(action.get("path"))
            try:
                self._popen([str(executable)], shell=False)
            except (OSError, subprocess.SubprocessError) as exc:
                raise SystemControlError(f"{executable.name} başlatılamadı.") from exc
            return
        if action_type == "url":
            self._open_web_url(action.get("url"))
            return
        raise SystemControlError("Deck eylem türü desteklenmiyor.")

    def _press_media_key(self, action: str) -> None:
        user32 = self._windows_api()
        virtual_key = self._MEDIA_KEYS[action]
        inputs = (_Input * 2)()
        inputs[0].type = self._INPUT_KEYBOARD
        inputs[0].ki = _KeyboardInput(virtual_key, 0, 0, 0, 0)
        inputs[1].type = self._INPUT_KEYBOARD
        inputs[1].ki = _KeyboardInput(
            virtual_key,
            0,
            self._KEYEVENTF_KEYUP,
            0,
            0,
        )
        sent = user32.SendInput(len(inputs), inputs, ctypes.sizeof(_Input))
        if sent != len(inputs):
            raise SystemControlError(
                f"Windows medya girdisini kabul etmedi ({sent}/{len(inputs)} tuş olayı)."
            )

    def execute(self, action: str) -> None:
        """Execute an allowlisted action; never accepts executable or args."""
        handlers = {
            "app.opera": self._launch_opera,
            "app.calculator": lambda: self._launch_system_app(Path("System32") / "calc.exe"),
            "app.notepad": lambda: self._launch_system_app(Path("System32") / "notepad.exe"),
            "app.explorer": lambda: self._launch_system_app(Path("explorer.exe")),
            "app.discord": self._launch_discord,
            "app.steam": lambda: self._launch_builtin_uri("steam://open/main"),
            "app.epic": lambda: self._launch_builtin_uri("com.epicgames.launcher://apps/"),
            "app.spotify": self._launch_spotify,
            "app.obs": self._launch_obs,
            "app.vscode": self._launch_vscode,
            "web.youtube": lambda: self._open_web_url("https://www.youtube.com/"),
            "web.twitch": lambda: self._open_web_url("https://www.twitch.tv/"),
            "web.capcut": lambda: self._open_web_url("https://www.capcut.com/"),
            "web.whatsapp": lambda: self._open_web_url("https://web.whatsapp.com/"),
            **{
                media_action: lambda media_action=media_action: self._press_media_key(media_action)
                for media_action in self._MEDIA_KEYS
            },
            "system.lock": self._lock_workstation,
            "system.monitor_off": self._turn_monitor_off,
            "system.sleep": self._sleep_workstation,
        }
        if not isinstance(action, str) or action not in self.ALLOWED_ACTIONS:
            raise SystemControlError("İzin verilmeyen sistem eylemi.")

        self._require_windows()
        try:
            handlers[action]()
        except SystemControlError:
            raise
        except (OSError, subprocess.SubprocessError) as exc:
            raise SystemControlError(f"'{action}' eylemi çalıştırılamadı.") from exc

    def _lock_workstation(self) -> None:
        if not self._windows_api().LockWorkStation():
            raise SystemControlError("Windows ekranı kilitleyemedi.")

    def _sleep_workstation(self) -> None:
        api = ctypes.WinDLL("PowrProf", use_last_error=True)
        api.SetSuspendState.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
        api.SetSuspendState.restype = ctypes.c_ubyte
        if not api.SetSuspendState(False, False, False):
            raise SystemControlError("Windows uyku moduna geçemedi.")

    def _turn_monitor_off(self) -> None:
        self._windows_api().SendMessageW(
            self._HWND_BROADCAST,
            self._WM_SYSCOMMAND,
            self._SC_MONITORPOWER,
            2,
        )

    def _run_shutdown(self, arguments: list[str]) -> None:
        self._require_windows()
        try:
            self._run(
                ["shutdown.exe", *arguments],
                check=True,
                shell=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise SystemControlError("Windows kapatma komutu başarısız oldu.") from exc

    def request_normal_shutdown(self) -> None:
        """Request normal Windows shutdown, preserving normal app prompts."""
        self._run_shutdown(["/s", "/t", "0"])

    def schedule_forced_shutdown(self, seconds: int) -> None:
        """Schedule forced shutdown after a bounded number of seconds."""
        if isinstance(seconds, bool) or not isinstance(seconds, int) or not 0 <= seconds <= 86_400:
            raise ValueError("Kapatma süresi 0–86400 saniye arasında tam sayı olmalı.")
        self._run_shutdown(["/s", "/f", "/t", str(seconds)])

    def abort_shutdown(self) -> None:
        """Abort the pending Windows shutdown countdown."""
        self._run_shutdown(["/a"])
