"""Pairing and device-token persistence for PC Kontrol Merkezi."""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .paths import data_file_path


class PairingRateLimited(Exception):
    """Raised when a client has exceeded the pairing-code attempt limit."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Pairing attempts are temporarily limited")


class PairingAuth:
    """Maintain an active pairing code and persistent device tokens."""

    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_SECONDS = 300

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path = data_path or data_file_path("paired_devices.json")
        self._lock = threading.RLock()
        self._pairing_code: str | None = f"{secrets.randbelow(1_000_000):06d}"
        self._failed_attempts: dict[str, tuple[int, float]] = {}
        self._devices = self._load_devices()

    @property
    def pairing_code(self) -> str | None:
        with self._lock:
            return self._pairing_code

    def _load_devices(self) -> list[dict[str, str]]:
        if not self.data_path.exists():
            return []

        try:
            contents: Any = json.loads(self.data_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Could not read {self.data_path}: {exc}") from exc

        if not isinstance(contents, dict):
            raise TypeError(f"Invalid paired-device data in {self.data_path}")
        devices = contents.get("devices")
        if not isinstance(devices, list):
            raise TypeError(f"Invalid paired-device data in {self.data_path}")

        valid_devices: list[dict[str, str]] = []
        for device in devices:
            if not (
                isinstance(device, dict)
                and isinstance(device.get("token_hash"), str)
                and len(device["token_hash"]) == 64
                and all(char in "0123456789abcdef" for char in device["token_hash"])
                and isinstance(device.get("created_at"), str)
            ):
                raise ValueError(f"Invalid device entry in {self.data_path}")
            valid_devices.append(
                {
                    "token_hash": device["token_hash"],
                    "created_at": device["created_at"],
                }
            )
        return valid_devices

    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _save_devices(self, devices: list[dict[str, str]]) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.data_path.with_suffix(self.data_path.suffix + ".tmp")
        temporary_path.write_text(
            json.dumps({"devices": devices}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(self.data_path)

    @staticmethod
    def _is_valid_pairing_code(code: object) -> bool:
        return (
            isinstance(code, str)
            and len(code) == 6
            and code.isascii()
            and code.isdecimal()
        )

    @staticmethod
    def _generate_pairing_code(previous: object) -> str:
        while True:
            code = f"{secrets.randbelow(1_000_000):06d}"
            if code != previous:
                return code

    def pair(self, code: str, client_key: str) -> str | None:
        """Pair one device and immediately rotate the active code."""
        now = time.monotonic()
        with self._lock:
            attempts, locked_until = self._failed_attempts.get(client_key, (0, 0.0))
            if locked_until > now:
                raise PairingRateLimited(max(1, int(locked_until - now + 0.999)))
            if locked_until:
                self._failed_attempts.pop(client_key, None)
                attempts = 0

            active_code = self._pairing_code
            valid_code_format = self._is_valid_pairing_code(code)
            if (
                not isinstance(active_code, str)
                or not self._is_valid_pairing_code(active_code)
                or not valid_code_format
                or not secrets.compare_digest(code, active_code)
            ):
                attempts += 1
                if attempts >= self.MAX_FAILED_ATTEMPTS:
                    self._failed_attempts[client_key] = (
                        0,
                        now + self.LOCKOUT_SECONDS,
                    )
                    raise PairingRateLimited(self.LOCKOUT_SECONDS)
                self._failed_attempts[client_key] = (attempts, 0.0)
                return None

            token = secrets.token_urlsafe(32)
            devices = [*self._devices, {
                "token_hash": self._token_hash(token),
                "created_at": datetime.now(UTC).isoformat(),
            }]
            self._save_devices(devices)
            self._devices = devices
            self._pairing_code = self._generate_pairing_code(active_code)
            self._failed_attempts.pop(client_key, None)
            return token

    def ensure_pairing_code(self) -> str:
        """Return a valid active code, creating one if the current state is invalid."""
        with self._lock:
            if not self._is_valid_pairing_code(self._pairing_code):
                self._pairing_code = self._generate_pairing_code(self._pairing_code)
            assert self._pairing_code is not None
            return self._pairing_code

    def regenerate_pairing_code(self) -> str:
        """Replace the active pairing code without changing existing tokens."""
        with self._lock:
            self._pairing_code = self._generate_pairing_code(self._pairing_code)
            return self._pairing_code

    def is_valid(self, token: str | None) -> bool:
        if not isinstance(token, str) or not token:
            return False

        token_hash = self._token_hash(token)
        with self._lock:
            return any(
                secrets.compare_digest(device["token_hash"], token_hash)
                for device in self._devices
            )

    def revoke(self, token: str | None) -> bool:
        if not isinstance(token, str) or not token:
            return False

        token_hash = self._token_hash(token)
        with self._lock:
            remaining = [
                device
                for device in self._devices
                if not secrets.compare_digest(device["token_hash"], token_hash)
            ]
            if len(remaining) == len(self._devices):
                return False

            previous_devices = self._devices
            self._devices = remaining
            try:
                self._save_devices(remaining)
            except OSError:
                self._devices = previous_devices
                raise
            return True


auth_manager = PairingAuth()


def regenerate_pairing_code() -> str:
    """Generate a new six-digit pairing code for the current server session."""
    return auth_manager.regenerate_pairing_code()
