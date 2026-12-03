"""Exercise the actual ASGI routing/CORS/auth stack through the ADB loopback URL."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from backend import main
from backend.auth import PairingAuth
from backend.virtual_display import DisplayOperationResult


async def loopback_request(method, path, token=None, origin="http://localhost", payload=None):
    parsed = urlsplit(path)
    headers = [(b"host", b"127.0.0.1:8000"), (b"origin", origin.encode())]
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    headers.append((b"content-type", b"application/json"))
    if method == "OPTIONS":
        headers.extend([
            (b"access-control-request-method", b"POST"),
            (b"access-control-request-headers", b"authorization,content-type"),
        ])
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "scheme": "http", "method": method, "path": parsed.path, "raw_path": parsed.path.encode(),
        "query_string": parsed.query.encode(), "root_path": "", "headers": headers,
        "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 43210),
    }
    messages = []

    async def receive():
        return {"type": "http.request", "body": json.dumps(payload).encode() if payload else b"", "more_body": False}

    async def send(message):
        messages.append(message)

    await main.app(scope, receive, send)
    start = next(message for message in messages if message["type"] == "http.response.start")
    body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return start["status"], dict(start["headers"]), body


class UsbScreenHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        auth = PairingAuth(Path(self.temp.name) / "auth.json")
        self.token = auth.pair(auth.pairing_code, "usb-test")
        patcher = patch.object(main, "auth_manager", auth)
        patcher.start()
        self.addCleanup(patcher.stop)

    async def test_usb_and_capacitor_origins_allow_authorized_screen_management(self):
        status = {"supported": True, "target": {"name": "VDD"}, "active": False}
        monitors = [{"id": 1, "is_primary": True}]
        with (
            patch.object(main.virtual_display_manager, "status", return_value=status),
            patch.object(main.virtual_display_manager, "prepare_for_screen", return_value=None),
            patch.object(main.virtual_display_manager, "set_selected_enabled", return_value=DisplayOperationResult(True, "ok", False)) as toggle,
            patch.object(main.screen_capture, "list_monitors", return_value=monitors),
        ):
            for origin in ("http://localhost", "http://127.0.0.1:8000", "capacitor://localhost"):
                for method, path, payload in (
                    ("OPTIONS", "/api/virtual-display", None),
                    ("GET", "/api/virtual-display", None),
                    ("GET", "/api/monitors", None),
                    ("POST", "/api/virtual-display", {"enabled": True}),
                    ("POST", "/api/virtual-display", {"enabled": False}),
                ):
                    with self.subTest(origin=origin, path=path, payload=payload):
                        code, headers, _ = await loopback_request(method, path, self.token, origin, payload)
                        self.assertEqual(code, 200)
                        self.assertEqual(headers[b"access-control-allow-origin"].decode(), origin)
            self.assertEqual(toggle.call_count, 6)

    async def test_loopback_does_not_bypass_screen_auth(self):
        for method, path, payload in (
            ("GET", "/api/virtual-display", None),
            ("GET", "/api/monitors", None),
            ("POST", "/api/virtual-display", {"enabled": True}),
        ):
            code, _, _ = await loopback_request(method, path, payload=payload)
            self.assertEqual(code, 401)
