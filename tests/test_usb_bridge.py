from __future__ import annotations

import subprocess
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.usb_bridge import UsbBridgeManager, parse_adb_devices


class UsbBridgeManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.adb_path = Path("adb.exe")

    def test_parse_adb_devices_states_and_empty_list(self) -> None:
        output = (
            "List of devices attached\n"
            "R58N12345AB\tdevice product:phone model:Pixel_8\n"
            "emulator-5554 device\n"
            "ZX1G22B7 unauthorized\n"
            "\n"
        )
        self.assertEqual(
            parse_adb_devices(output),
            {
                "R58N12345AB": "device",
                "emulator-5554": "device",
                "ZX1G22B7": "unauthorized",
            },
        )
        self.assertEqual(parse_adb_devices("List of devices attached\n\n"), {})

    def test_new_authorized_device_gets_reverse_tunnel(self) -> None:
        manager = UsbBridgeManager(adb_path_resolver=lambda: self.adb_path)
        def run_adb(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
            if command[1:] == ["devices"]:
                return subprocess.CompletedProcess(
                    command, 0, "List of devices attached\nphone-1\tdevice\n", ""
                )
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch("backend.usb_bridge.subprocess.run", side_effect=run_adb) as run:
            manager.poll_once()
            manager.poll_once()

        self.assertEqual(manager.status, "Hazır (1 cihaz)")
        self.assertEqual(manager.active_tunnels, frozenset({"phone-1"}))
        reverse_calls = [call.args[0] for call in run.call_args_list if "reverse" in call.args[0]]
        self.assertEqual(
            reverse_calls,
            [["adb.exe", "-s", "phone-1", "reverse", "tcp:8000", "tcp:8000"]],
        )

    def test_unauthorized_device_reports_confirmation_needed(self) -> None:
        manager = UsbBridgeManager(adb_path_resolver=lambda: self.adb_path)
        result = subprocess.CompletedProcess(
            ["adb.exe", "devices"], 0, "List of devices attached\nphone-1\tunauthorized\n", ""
        )
        with patch("backend.usb_bridge.subprocess.run", return_value=result):
            manager.poll_once()
        self.assertEqual(manager.status, "Telefonda USB Hata Ayıklama iznini onaylayın")
        self.assertEqual(manager.tray_status, "USB: Onay bekleniyor")

    def test_missing_adb_is_reported_without_running_subprocess(self) -> None:
        manager = UsbBridgeManager(adb_path_resolver=lambda: None)
        with patch("backend.usb_bridge.subprocess.run") as run:
            manager.poll_once()
        self.assertEqual(manager.status, "ADB bulunamadı")
        self.assertEqual(manager.tray_status, "USB: ADB bulunamadı")
        run.assert_not_called()

    def test_empty_device_list_reports_waiting(self) -> None:
        manager = UsbBridgeManager(adb_path_resolver=lambda: self.adb_path)
        result = subprocess.CompletedProcess(
            ["adb.exe", "devices"], 0, "List of devices attached\n", ""
        )
        with patch("backend.usb_bridge.subprocess.run", return_value=result):
            manager.poll_once()
        self.assertEqual(manager.status, "Cihaz bekleniyor")
        self.assertEqual(manager.tray_status, "USB: Cihaz bekleniyor")

    def test_stop_removes_active_reverse_tunnel(self) -> None:
        tunnel_ready = threading.Event()
        manager = UsbBridgeManager(
            adb_path_resolver=lambda: self.adb_path,
            interval_seconds=60,
        )

        def run_adb(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
            if command[1:] == ["devices"]:
                return subprocess.CompletedProcess(
                    command, 0, "List of devices attached\nphone-1\tdevice\n", ""
                )
            if "--remove" not in command:
                tunnel_ready.set()
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch("backend.usb_bridge.subprocess.run", side_effect=run_adb) as run:
            manager.start()
            self.assertTrue(tunnel_ready.wait(timeout=2))
            manager.stop()

        self.assertEqual(manager.active_tunnels, frozenset())
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(
            ["adb.exe", "-s", "phone-1", "reverse", "--remove", "tcp:8000"],
            commands,
        )


if __name__ == "__main__":
    unittest.main()
