"""Manage ADB reverse tunnels for direct USB connections."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)


def _application_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def find_adb_executable() -> Path | None:
    """Find adb.exe beside the app, on PATH, or in standard Windows locations."""
    app_directory = _application_directory()
    candidates = [
        app_directory / "platform-tools" / "adb.exe",
        app_directory / "tools" / "adb.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    path_executable = shutil.which("adb.exe") or shutil.which("adb")
    if path_executable:
        return Path(path_executable)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidate = Path(local_app_data) / "Android" / "Sdk" / "platform-tools" / "adb.exe"
        if candidate.is_file():
            return candidate

    candidate = Path(r"C:\platform-tools\adb.exe")
    return candidate if candidate.is_file() else None


def parse_adb_devices(output: str) -> dict[str, str]:
    """Return serial-to-state entries from the output of ``adb devices``."""
    devices: dict[str, str] = {}
    for line in output.splitlines():
        columns = line.strip().split()
        if len(columns) >= 2 and columns[0] != "List":
            devices[columns[0]] = columns[1]
    return devices


class UsbBridgeManager:
    """Poll authorized USB devices and maintain one ADB reverse tunnel per device."""

    def __init__(
        self,
        port: int = 8000,
        interval_seconds: float = 3.0,
        adb_path_resolver: Callable[[], Path | None] = find_adb_executable,
    ) -> None:
        self.port = port
        self.interval_seconds = interval_seconds
        self._adb_path_resolver = adb_path_resolver
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._force_refresh = False
        self._status = "Cihaz bekleniyor"
        self._active_tunnels: set[str] = set()
        self._adb_path: Path | None = None
        self._change_callback: Callable[[], None] | None = None

    @property
    def status(self) -> str:
        with self._lock:
            return self._status

    @property
    def tray_status(self) -> str:
        status = self.status
        if status == "Telefonda USB Hata Ayıklama iznini onaylayın":
            return "USB: Onay bekleniyor"
        return f"USB: {status}"

    @property
    def active_tunnels(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._active_tunnels)

    def set_change_callback(self, callback: Callable[[], None] | None) -> None:
        with self._lock:
            self._change_callback = callback

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._wake_event.clear()
            self._force_refresh = False
            self._thread = threading.Thread(
                target=self._run,
                name="pc-deck-usb-bridge",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            thread = self._thread
            if thread is not None:
                self._stop_event.set()
                self._wake_event.set()
        if thread is None:
            self._cleanup_tunnels()
            return
        thread.join()
        with self._lock:
            if self._thread is thread:
                self._thread = None

    def refresh(self) -> None:
        with self._lock:
            self._force_refresh = True
            self._wake_event.set()

    def poll_once(self, force_refresh: bool = False) -> None:
        """Perform one scan; exposed to keep polling behavior directly testable."""
        try:
            adb_path = self._adb_path_resolver()
        except OSError:
            logger.warning("ADB konumu belirlenemedi", exc_info=True)
            self._set_status("ADB bulunamadı")
            return

        if adb_path is None:
            self._set_status("ADB bulunamadı")
            return

        adb_path = Path(adb_path)
        with self._lock:
            self._adb_path = adb_path

        try:
            result = self._run_adb(adb_path, "devices", timeout=3.0)
        except (OSError, subprocess.SubprocessError):
            logger.warning("ADB cihazları listelenemedi", exc_info=True)
            self._set_status("ADB hatası")
            return
        if result.returncode != 0:
            logger.warning("ADB cihazları listelenirken hata: %s", result.stderr.strip())
            self._set_status("ADB hatası")
            return

        devices = parse_adb_devices(result.stdout)
        connected = {serial for serial, device_state in devices.items() if device_state == "device"}
        unauthorized = any(device_state == "unauthorized" for device_state in devices.values())
        with self._lock:
            self._active_tunnels.intersection_update(connected)
            already_tunneled = set(self._active_tunnels)

        tunnel_failed = False
        for serial in sorted(connected):
            if serial in already_tunneled and not force_refresh:
                continue
            try:
                reverse_result = self._run_adb(
                    adb_path,
                    "-s",
                    serial,
                    "reverse",
                    f"tcp:{self.port}",
                    f"tcp:{self.port}",
                    timeout=3.0,
                )
            except (OSError, subprocess.SubprocessError):
                logger.warning("USB tüneli kurulamadı (%s)", serial, exc_info=True)
                tunnel_failed = True
                continue
            if reverse_result.returncode == 0:
                with self._lock:
                    self._active_tunnels.add(serial)
            else:
                logger.warning(
                    "USB tüneli kurulamadı (%s): %s",
                    serial,
                    reverse_result.stderr.strip(),
                )
                tunnel_failed = True

        with self._lock:
            active_count = len(self._active_tunnels)
        if unauthorized:
            self._set_status("Telefonda USB Hata Ayıklama iznini onaylayın")
        elif active_count:
            self._set_status(f"Hazır ({active_count} cihaz)")
        elif tunnel_failed or connected:
            self._set_status("Tünel kurulamadı")
        else:
            self._set_status("Cihaz bekleniyor")

    def _run(self) -> None:
        try:
            while not self._stop_event.is_set():
                with self._lock:
                    force_refresh = self._force_refresh
                    self._force_refresh = False
                try:
                    self.poll_once(force_refresh=force_refresh)
                except Exception:
                    logger.exception("USB tünel taraması başarısız oldu")
                    self._set_status("ADB hatası")
                self._wake_event.wait(self.interval_seconds)
                self._wake_event.clear()
        finally:
            self._cleanup_tunnels()

    @staticmethod
    def _run_adb(adb_path: Path, *arguments: str, timeout: float) -> subprocess.CompletedProcess[str]:
        options: dict[str, object] = {
            "capture_output": True,
            "text": True,
            "timeout": timeout,
        }
        if os.name == "nt":
            options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return subprocess.run([str(adb_path), *arguments], check=False, **options)

    def _cleanup_tunnels(self) -> None:
        with self._lock:
            adb_path = self._adb_path
            active_tunnels = tuple(self._active_tunnels)
            self._active_tunnels.clear()
        if adb_path is None:
            return

        for serial in active_tunnels:
            try:
                result = self._run_adb(
                    adb_path,
                    "-s",
                    serial,
                    "reverse",
                    "--remove",
                    f"tcp:{self.port}",
                    timeout=3.0,
                )
            except (OSError, subprocess.SubprocessError):
                logger.warning("USB tüneli temizlenemedi (%s)", serial, exc_info=True)
                continue
            if result.returncode != 0:
                logger.warning("USB tüneli temizlenemedi (%s): %s", serial, result.stderr.strip())

    def _set_status(self, status: str) -> None:
        callback: Callable[[], None] | None = None
        with self._lock:
            if status == self._status:
                return
            self._status = status
            callback = self._change_callback
        if callback is not None:
            try:
                callback()
            except Exception:
                logger.exception("USB durumu değişikliği tepsiye uygulanamadı")
