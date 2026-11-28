"""LAN discovery announcements and UDP query responses for PC Kontrol Merkezi."""

from __future__ import annotations

import ipaddress
import json
import logging
import socket
import threading
from collections.abc import Callable

SERVICE_NAME = "pc-deck"
SERVICE_PORT = 8000
DISCOVERY_PORT = 45890
ANNOUNCEMENT_INTERVAL_SECONDS = 10.0
APP_VERSION = "1.0.0"
MAX_DISCOVERY_MESSAGE_SIZE = 1024
logger = logging.getLogger(__name__)


def resolve_local_ipv4(remote_host: str | None = None) -> str:
    """Return the IPv4 address Windows would use to reach a LAN peer."""
    target = remote_host or "192.0.2.1"
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect((target, 9))
        address = probe.getsockname()[0]
        if not ipaddress.ip_address(address).is_loopback:
            return address
    except OSError:
        pass
    finally:
        probe.close()

    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        addresses = []
    for result in addresses:
        address = result[4][0]
        parsed = ipaddress.ip_address(address)
        if not parsed.is_loopback and not parsed.is_link_local and not parsed.is_unspecified:
            return address
    return "127.0.0.1"


def build_discovery_payload(
    *,
    message_type: str,
    ip: str,
    name: str | None = None,
    port: int = SERVICE_PORT,
    version: str = APP_VERSION,
) -> dict[str, str | int]:
    """Build the common JSON shape used for announcements and responses."""
    return {
        "service": SERVICE_NAME,
        "type": message_type,
        "name": name or socket.gethostname(),
        "ip": ip,
        "port": port,
        "version": version,
    }


def is_discovery_request(data: bytes) -> bool:
    """Accept only small, well-formed pc-deck discovery requests."""
    if not data or len(data) > MAX_DISCOVERY_MESSAGE_SIZE:
        return False
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return (
        isinstance(payload, dict)
        and payload.get("service") == SERVICE_NAME
        and payload.get("type") == "discover"
    )


class DiscoveryService:
    """Respond to UDP discovery requests and periodically announce this PC."""

    def __init__(
        self,
        *,
        bind_host: str = "0.0.0.0",
        discovery_port: int = DISCOVERY_PORT,
        service_port: int = SERVICE_PORT,
        broadcast_address: str = "255.255.255.255",
        announcement_interval: float = ANNOUNCEMENT_INTERVAL_SECONDS,
        hostname_provider: Callable[[], str] = socket.gethostname,
        ip_resolver: Callable[[str | None], str] = resolve_local_ipv4,
        version: str = APP_VERSION,
    ) -> None:
        self.bind_host = bind_host
        self.discovery_port = discovery_port
        self.service_port = service_port
        self.broadcast_address = broadcast_address
        self.announcement_interval = announcement_interval
        self.hostname_provider = hostname_provider
        self.ip_resolver = ip_resolver
        self.version = version
        self._stop_event = threading.Event()
        self._listener_thread: threading.Thread | None = None
        self._announcement_thread: threading.Thread | None = None
        self._listener_socket: socket.socket | None = None
        self._announcement_socket: socket.socket | None = None

    def start(self) -> None:
        """Start both UDP loops; repeated starts while active are harmless."""
        if self._listener_thread and self._listener_thread.is_alive():
            return

        self._stop_event.clear()
        listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        announcement_socket: socket.socket | None = None
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.settimeout(0.5)
            listener.bind((self.bind_host, self.discovery_port))
            self.discovery_port = listener.getsockname()[1]

            announcement_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            announcement_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            listener.close()
            if announcement_socket is not None:
                announcement_socket.close()
            raise

        self._listener_socket = listener
        self._announcement_socket = announcement_socket
        self._listener_thread = threading.Thread(
            target=self._listen, args=(listener,), name="pc-deck-discovery-listener", daemon=True
        )
        self._announcement_thread = threading.Thread(
            target=self._announce_periodically,
            args=(announcement_socket,),
            name="pc-deck-discovery-announcer",
            daemon=True,
        )
        self._listener_thread.start()
        self._announcement_thread.start()
        logger.info("LAN discovery listening on UDP port %s", self.discovery_port)

    def stop(self) -> None:
        """Stop the UDP loops and close their sockets without leaking threads."""
        self._stop_event.set()
        sockets = (self._listener_socket, self._announcement_socket)
        self._listener_socket = None
        self._announcement_socket = None
        for udp_socket in sockets:
            if udp_socket is not None:
                try:
                    udp_socket.close()
                except OSError:
                    logger.debug("Error closing a discovery socket", exc_info=True)

        current_thread = threading.current_thread()
        for thread in (self._listener_thread, self._announcement_thread):
            if thread is not None and thread is not current_thread:
                thread.join(timeout=2.0)
        self._listener_thread = None
        self._announcement_thread = None

    def _payload(self, message_type: str, remote_host: str | None = None) -> bytes:
        payload = build_discovery_payload(
            message_type=message_type,
            ip=self.ip_resolver(remote_host),
            name=self.hostname_provider(),
            port=self.service_port,
            version=self.version,
        )
        return json.dumps(payload, separators=(",", ":")).encode("utf-8")

    def _listen(self, listener: socket.socket) -> None:
        while not self._stop_event.is_set():
            try:
                data, address = listener.recvfrom(MAX_DISCOVERY_MESSAGE_SIZE + 1)
            except TimeoutError:
                continue
            except OSError:
                if not self._stop_event.is_set():
                    logger.warning("LAN discovery listener stopped unexpectedly", exc_info=True)
                return

            if not is_discovery_request(data):
                continue
            try:
                listener.sendto(self._payload("response", address[0]), address)
            except OSError:
                if not self._stop_event.is_set():
                    logger.debug("Could not reply to a LAN discovery request", exc_info=True)

    def _announce_periodically(self, udp_socket: socket.socket) -> None:
        while not self._stop_event.is_set():
            try:
                udp_socket.sendto(
                    self._payload("announce"),
                    (self.broadcast_address, self.discovery_port),
                )
            except OSError:
                if not self._stop_event.is_set():
                    logger.debug("Could not broadcast LAN discovery announcement", exc_info=True)
            self._stop_event.wait(self.announcement_interval)
