"""Thread-safe active-device tracking across the control and screen channels."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConnectedDevice:
    name: str
    address: str


@dataclass
class _DeviceConnections:
    name: str
    address: str
    connections: set[int] = field(default_factory=set)


def sanitize_device_name(value: str | None) -> str | None:
    """Return a printable, bounded device label suitable for tray display."""
    if not isinstance(value, str):
        return None
    clean = " ".join("".join(character if character.isprintable() else " " for character in value).split())
    return clean[:48] or None


def _sanitize_address(value: str | None) -> str:
    if not isinstance(value, str):
        return "Bilinmiyor"
    clean = "".join(character for character in value if character.isprintable()).strip()
    return clean[:64] or "Bilinmiyor"


class ActiveDeviceRegistry:
    """Count authenticated devices once even when multiple channels are open."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._identities: dict[str, ConnectedDevice] = {}
        self._devices: dict[str, _DeviceConnections] = {}
        self._connections: dict[int, str] = {}
        self._change_callback: Callable[[], None] | None = None

    def set_change_callback(self, callback: Callable[[], None] | None) -> None:
        with self._lock:
            self._change_callback = callback

    def set_identity(self, token: str, name: str | None, address: str) -> None:
        if not token:
            return
        identity = ConnectedDevice(
            sanitize_device_name(name) or "Web tarayıcısı",
            _sanitize_address(address),
        )
        with self._lock:
            self._identities[token] = identity
            current = self._devices.get(token)
            if current is not None:
                current.name = identity.name
                current.address = identity.address
                callback = self._change_callback
            else:
                callback = None
        self._notify(callback)

    def connect(
        self,
        token: str,
        connection: object,
        name: str | None,
        address: str,
    ) -> None:
        if not token:
            return
        connection_id = id(connection)
        with self._lock:
            identity = self._identities.get(token)
            display_name = sanitize_device_name(name) or (
                identity.name if identity is not None else "Web tarayıcısı"
            )
            remote_address = _sanitize_address(address) if address else (
                identity.address if identity is not None else "Bilinmiyor"
            )
            record = self._devices.get(token)
            if record is None:
                record = _DeviceConnections(display_name, remote_address)
                self._devices[token] = record
            record.name = display_name
            record.address = remote_address
            record.connections.add(connection_id)
            self._connections[connection_id] = token
            callback = self._change_callback
        self._notify(callback)

    def disconnect(self, connection: object) -> None:
        connection_id = id(connection)
        with self._lock:
            token = self._connections.pop(connection_id, None)
            if token is None:
                return
            record = self._devices.get(token)
            if record is not None:
                record.connections.discard(connection_id)
                if not record.connections:
                    self._devices.pop(token, None)
            callback = self._change_callback
        self._notify(callback)

    def snapshot(self) -> list[ConnectedDevice]:
        with self._lock:
            return sorted(
                (ConnectedDevice(record.name, record.address) for record in self._devices.values()),
                key=lambda device: (device.name.casefold(), device.address),
            )

    @staticmethod
    def _notify(callback: Callable[[], None] | None) -> None:
        if callback is None:
            return
        try:
            callback()
        except Exception:
            logger.exception("Connected-device tray refresh callback failed")
