"""LAN discovery announcements and UDP query responses for PC Kontrol Merkezi."""

from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import socket
import subprocess
import threading
from collections.abc import Callable

SERVICE_NAME = "pc-deck"
SERVICE_PORT = 8000
DISCOVERY_PORT = 45890
ANNOUNCEMENT_INTERVAL_SECONDS = 10.0
APP_VERSION = "1.0.0"
MAX_DISCOVERY_MESSAGE_SIZE = 1024
logger = logging.getLogger(__name__)


_VIRTUAL_IPV4_NETWORK = ipaddress.ip_network("172.16.0.0/12")
_TAILSCALE_IPV4_NETWORK = ipaddress.ip_network("100.64.0.0/10")
_IPV4_ADDRESS_PATTERN = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")


def _ipv4_priority(address: str) -> int:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return -1
    if (
        parsed.version != 4
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_unspecified
        or parsed.is_multicast
        or parsed.is_reserved
    ):
        return -1
    if parsed in _VIRTUAL_IPV4_NETWORK:
        return 1
    if parsed in ipaddress.ip_network("10.0.0.0/8") or parsed in ipaddress.ip_network("192.168.0.0/16"):
        return 3
    if parsed.is_private:
        return 2
    return 1


def _is_tailscale_ipv4(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    return parsed.version == 4 and parsed in _TAILSCALE_IPV4_NETWORK


def _tailscale_adapter_address(output: str) -> str | None:
    in_tailscale_adapter = False
    for line in output.splitlines():
        if line and not line[0].isspace() and line.rstrip().endswith(":"):
            in_tailscale_adapter = "tailscale" in line.casefold()
        if not in_tailscale_adapter:
            continue
        for address in _IPV4_ADDRESS_PATTERN.findall(line):
            if _is_tailscale_ipv4(address):
                return address
    return None


def get_tailscale_ip() -> str | None:
    """Return this PC's Tailscale IPv4 address without changing LAN selection."""
    try:
        records = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        records = []
    for result in records:
        address = result[4][0]
        if isinstance(address, str) and _is_tailscale_ipv4(address):
            return address

    if os.name != "nt":
        return None
    try:
        result = subprocess.run(
            ["ipconfig", "/all"],
            capture_output=True,
            check=False,
            encoding="mbcs",
            errors="replace",
            text=True,
            timeout=2.0,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return _tailscale_adapter_address(result.stdout)


def get_local_ipv4() -> str:
    """Prefer the address selected by the default route, not a virtual NIC."""
    route_address: str | None = None
    probe: socket.socket | None = None
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        route_address = probe.getsockname()[0]
        if _ipv4_priority(route_address) > 1:
            return route_address
    except OSError:
        pass
    finally:
        if probe is not None:
            probe.close()

    addresses: set[str] = set()
    if route_address:
        addresses.add(route_address)
    try:
        for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = result[4][0]
            if isinstance(address, str):
                addresses.add(address)
    except OSError:
        pass

    candidates = [address for address in addresses if _ipv4_priority(address) >= 1]
    if candidates:
        return max(candidates, key=_ipv4_priority)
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
        ip_resolver: Callable[[], str] = get_local_ipv4,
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

    def _payload(self, message_type: str) -> bytes:
        payload = build_discovery_payload(
            message_type=message_type,
            ip=self.ip_resolver(),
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
                listener.sendto(self._payload("response"), address)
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
