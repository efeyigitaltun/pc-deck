from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend.system_control import SystemControlError, SystemController


class FakeUser32:
    def __init__(self) -> None:
        self.keyboard_events: list[tuple[int, int]] = []
        self.send_input_result = 2
        self.lock_calls = 0
        self.messages: list[tuple[int, int, int, int]] = []

    def SendInput(self, count: int, inputs, _size: int) -> int:
        self.keyboard_events.extend(
            (inputs[index].ki.wVk, inputs[index].ki.dwFlags)
            for index in range(count)
        )
        return self.send_input_result

    def LockWorkStation(self) -> int:
        self.lock_calls += 1
        return 1

    def SendMessageW(self, hwnd: int, message: int, wparam: int, lparam: int) -> int:
        self.messages.append((hwnd, message, wparam, lparam))
        return 0


class SystemControllerTests(unittest.TestCase):
    def test_sleep_uses_fixed_native_api_and_surfaces_failure(self):
        api = Mock()
        api.SetSuspendState.return_value = 1
        with patch('backend.system_control.ctypes.WinDLL', return_value=api, create=True):
            self.controller.execute('system.sleep')
            api.SetSuspendState.assert_called_once_with(False, False, False)
            api.SetSuspendState.return_value = 0
            with self.assertRaises(SystemControlError):
                self.controller.execute('system.sleep')
    def setUp(self) -> None:
        self.popen = Mock()
        self.shutdown_run = Mock()
        self.user32 = FakeUser32()
        self.app_temp = TemporaryDirectory()
        self.local_app_data = Path(self.app_temp.name) / "AppData" / "Local"
        self.opera_dir = self.local_app_data / "Programs" / "Opera GX"
        self.opera_dir.mkdir(parents=True)
        self.opera_path = self.opera_dir / "launcher.exe"
        self.opera_path.touch()
        self.windows_root = Path(self.app_temp.name) / "Windows"
        (self.windows_root / "System32").mkdir(parents=True)
        for executable in (
            self.windows_root / "System32" / "calc.exe",
            self.windows_root / "System32" / "notepad.exe",
            self.windows_root / "explorer.exe",
        ):
            executable.touch()
        self.controller = SystemController(
            platform_name="win32",
            popen=self.popen,
            run=self.shutdown_run,
            user32=self.user32,
            local_app_data=self.local_app_data,
            system_root=self.windows_root,
        )

    def tearDown(self) -> None:
        self.app_temp.cleanup()

    def test_unknown_action_is_rejected_without_side_effect(self) -> None:
        with self.assertRaises(SystemControlError):
            self.controller.execute("shell:whoami")

        self.popen.assert_not_called()
        self.shutdown_run.assert_not_called()
        self.assertEqual(self.user32.keyboard_events, [])

    def test_whitelist_contains_only_declared_actions(self) -> None:
        self.assertEqual(
            SystemController.ALLOWED_ACTIONS,
            frozenset({
                "app.opera", "app.calculator", "app.notepad", "app.explorer",
                "app.discord", "app.steam", "app.epic", "app.spotify", "app.obs", "app.vscode",
                "web.youtube", "web.twitch", "web.capcut", "web.whatsapp",
                "media.volume_up", "media.volume_down", "media.mute",
                "media.play_pause", "media.next", "media.previous",
                "system.lock", "system.monitor_off", "system.sleep",
            }),
        )

    def test_app_launch_uses_fixed_executable_without_shell(self) -> None:
        self.controller.execute("app.calculator")

        self.popen.assert_called_once_with(
            [str(self.windows_root / "System32" / "calc.exe")],
            shell=False,
        )
        self.shutdown_run.assert_not_called()

    def test_opera_gx_uses_a_known_install_path_without_shell(self) -> None:
        self.controller.execute("app.opera")

        self.popen.assert_called_once_with(
            [str(self.opera_path)],
            shell=False,
        )

    def test_opera_gx_accepts_the_alternate_local_executable(self) -> None:
        opera_exe = self.opera_dir / "opera.exe"
        opera_exe.touch()
        controller = SystemController(
            platform_name="win32",
            popen=self.popen,
            opera_paths=[self.opera_dir / "missing-launcher.exe", opera_exe],
            local_app_data=self.local_app_data,
        )

        controller.execute("app.opera")

        self.popen.assert_called_once_with([str(opera_exe)], shell=False)

    def test_deck_builtin_starts_steam_with_fixed_protocol(self) -> None:
        opened: list[str] = []
        controller = SystemController(
            platform_name="win32",
            startfile=opened.append,
        )

        controller.execute_deck_action({
            "id": "steam",
            "action": {"type": "builtin", "action": "app.steam"},
        })

        self.assertEqual(opened, ["steam://open/main"])

    def test_custom_executable_uses_shell_free_process_launch(self) -> None:
        executable = self.windows_root / "System32" / "notepad.exe"

        self.controller.execute_deck_action({
            "id": "custom-editor",
            "action": {"type": "executable", "path": str(executable)},
        })

        self.popen.assert_called_once_with([str(executable)], shell=False)

    def test_custom_action_rejects_command_interpreters(self) -> None:
        with self.assertRaisesRegex(SystemControlError, "yorumlayıcısı"):
            self.controller.execute_deck_action({
                "id": "custom-shell",
                "action": {"type": "executable", "path": str(self.windows_root / "System32" / "cmd.exe")},
            })

        self.popen.assert_not_called()

    def test_custom_action_rejects_untrusted_url_scheme(self) -> None:
        opened: list[str] = []
        controller = SystemController(platform_name="win32", startfile=opened.append)

        with self.assertRaises(SystemControlError):
            controller.execute_deck_action({
                "id": "unsafe",
                "action": {"type": "url", "url": "javascript:alert(1)"},
            })

        self.assertEqual(opened, [])

    def test_media_action_sends_a_fixed_virtual_key(self) -> None:
        self.controller.execute("media.volume_up")

        self.assertEqual(self.user32.keyboard_events, [(0xAF, 0), (0xAF, 2)])

    def test_media_action_reports_send_input_failure(self) -> None:
        self.user32.send_input_result = 0

        with self.assertRaisesRegex(SystemControlError, "medya girdisi"):
            self.controller.execute("media.volume_up")

    def test_lock_and_monitor_off_use_fixed_windows_messages(self) -> None:
        self.controller.execute("system.lock")
        self.controller.execute("system.monitor_off")

        self.assertEqual(self.user32.lock_calls, 1)
        self.assertEqual(self.user32.messages, [(0xFFFF, 0x0112, 0xF170, 2)])

    def test_forced_shutdown_uses_force_flag_and_validated_seconds(self) -> None:
        self.controller.schedule_forced_shutdown(90)

        self.shutdown_run.assert_called_once_with(
            ["shutdown.exe", "/s", "/f", "/t", "90"],
            check=True,
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        with self.assertRaises(ValueError):
            self.controller.schedule_forced_shutdown(86401)
        with self.assertRaises(ValueError):
            self.controller.schedule_forced_shutdown(True)

    def test_normal_shutdown_does_not_force_close_apps(self) -> None:
        self.controller.request_normal_shutdown()

        self.shutdown_run.assert_called_once_with(
            ["shutdown.exe", "/s", "/t", "0"],
            check=True,
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_abort_uses_fixed_shutdown_command(self) -> None:
        self.controller.abort_shutdown()

        self.shutdown_run.assert_called_once_with(
            ["shutdown.exe", "/a"],
            check=True,
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_non_windows_actions_fail_clearly(self) -> None:
        controller = SystemController(platform_name="linux", popen=self.popen, run=self.shutdown_run)

        with self.assertRaisesRegex(SystemControlError, "Windows"):
            controller.execute("app.notepad")

        self.popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
