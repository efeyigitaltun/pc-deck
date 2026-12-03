from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend import main
from backend.auth import PairingAuth
from backend.deck_config import DeckConfigStore
from backend.desktop_services import DesktopService, SmartProfileStore
from tests.test_desktop_services import FakeDesktopProvider
from tests.test_usb_screen_http import loopback_request


class DesktopApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_widget_endpoints_require_auth_and_never_cache_responses(self):
        endpoints = ('/api/widgets/system', '/api/widgets/cities?name=Van', '/api/widgets/weather?latitude=38&longitude=43', '/api/media/artwork?title=Song&artist=Artist', '/api/widgets/brightness', '/api/widgets/auto-city', '/api/widgets/batteries')
        for path in endpoints:
            code, _, _ = await loopback_request('GET', path)
            self.assertEqual(code, 401, path)
        with patch.object(main.battery_service, 'state', return_value={'available':True,'devices':[]}):
            code, headers, body = await loopback_request('GET', '/api/widgets/batteries', self.token)
            self.assertEqual(code, 200)
            self.assertEqual(headers[b'cache-control'], b'no-store')
            self.assertEqual(json.loads(body)['devices'], [])
        with patch.object(main.battery_service, 'state', return_value={'available':True,'devices':[]}) as refresh:
            code, _, _ = await loopback_request('GET', '/api/widgets/batteries?refresh=true', self.token)
            self.assertEqual(code, 200)
            refresh.assert_called_once_with(force=True)
        with patch.object(main.widget_services, 'weather', return_value={'current': {'temperature_2m': 10}}):
            code, headers, body = await loopback_request('GET', endpoints[2], self.token)
            self.assertEqual(code, 200)
            self.assertEqual(headers[b'cache-control'], b'no-store')
            self.assertEqual(json.loads(body)['current']['temperature_2m'], 10)
        with patch.object(main.widget_services, 'weather') as weather:
            code, _, _ = await loopback_request('GET', '/api/widgets/weather?latitude=999&longitude=0', self.token)
            self.assertEqual(code, 422)
            weather.assert_not_called()
        with patch.object(main.brightness_service, 'set', return_value={'id':'monitor','brightness':50}) as write:
            for value in (True, -1, 101, 1.5, '50'):
                code, _, _ = await loopback_request('POST','/api/widgets/brightness',self.token,payload={'monitor_id':'monitor','value':value})
                self.assertEqual(code,422)
            write.assert_not_called()
            code, _, _ = await loopback_request('POST','/api/widgets/brightness',self.token,payload={'monitor_id':'monitor','value':50})
            self.assertEqual(code,200)
            write.assert_called_once_with('monitor',50)

    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        auth = PairingAuth(root / "auth.json")
        self.token = auth.pair(auth.pairing_code, "desktop-test")
        self.provider = FakeDesktopProvider()
        for name, value in (
            ("auth_manager", auth), ("desktop_service", DesktopService(self.provider)),
            ("smart_profile_store", SmartProfileStore(root / "smart.json")),
            ("deck_config_store", DeckConfigStore(root / "deck.json")),
        ):
            patcher = patch.object(main, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    async def test_all_desktop_routes_require_auth_even_on_loopback(self):
        for method, path, payload in (
            ("GET", "/api/desktop/state", None), ("POST", "/api/desktop/audio", {"volume": 50}),
            ("GET", "/api/desktop/smart-profiles", None),
            ("PUT", "/api/desktop/smart-profiles", {"enabled": False, "rules": []}),
            ("GET", "/api/clipboard", None), ("POST", "/api/clipboard", {"text": "private"}),
        ):
            status, _, _ = await loopback_request(method, path, payload=payload)
            self.assertEqual(status, 401, path)

    async def test_clipboard_round_trip_and_no_cache(self):
        code, headers, body = await loopback_request("GET", "/api/clipboard", self.token)
        self.assertEqual(code, 200)
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertEqual(json.loads(body)["text"], "private clipboard")
        code, _, body = await loopback_request("POST", "/api/clipboard", self.token, payload={"text": "new 🎵"})
        self.assertEqual(code, 200)
        self.assertEqual(self.provider.written, "new 🎵")
        self.assertNotIn("new", body.decode())
        code, _, _ = await loopback_request("POST", "/api/clipboard", self.token, payload={"text": "x" * 32769})
        self.assertEqual(code, 422)

    async def test_snapshot_audio_and_smart_profiles(self):
        code, _, body = await loopback_request("GET", "/api/desktop/state", self.token)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["foreground"], "code.exe")
        code, _, body = await loopback_request("POST", "/api/desktop/audio", self.token, payload={"volume": 61, "muted": True})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["volume"], 61)
        code, _, _ = await loopback_request("POST", "/api/desktop/audio", self.token, payload={"volume": True})
        self.assertEqual(code, 422)
        payload = {"enabled": True, "rules": [{"executable": "Code.exe", "page_id": "general"}]}
        code, _, body = await loopback_request("PUT", "/api/desktop/smart-profiles", self.token, payload=payload)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["rules"][0]["executable"], "code.exe")
