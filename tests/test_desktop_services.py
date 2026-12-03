from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from backend.desktop_services import (
    DesktopError,
    DesktopService,
    SmartProfileStore,
    validate_audio,
    validate_clipboard,
)


class DesktopValidationTests(unittest.TestCase):
    def test_audio_requires_bounded_strict_types(self):
        self.assertEqual(validate_audio(42, False), (42, False))
        for volume, muted in ((True, None), (-1, None), (101, None), (1.5, None), (None, 1), (None, None)):
            with self.subTest(volume=volume, muted=muted), self.assertRaises(DesktopError):
                validate_audio(volume, muted)

    def test_clipboard_text_limits_and_no_nul(self):
        self.assertEqual(validate_clipboard("Türkçe 🎵\nhttps://example.com"), "Türkçe 🎵\nhttps://example.com")
        for value in (None, 42, "x" * 32769, "bad\0text"):
            with self.assertRaises(DesktopError):
                validate_clipboard(value)

    def test_smart_profiles_validate_and_persist_without_activity_history(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "smart.json"
            store = SmartProfileStore(path)
            self.assertEqual(store.load(), {"enabled": False, "rules": []})
            saved = store.replace(True, [{"executable": "Code.EXE", "page_id": "coding"}], {"coding"})
            self.assertEqual(saved["rules"][0]["executable"], "code.exe")
            self.assertEqual(SmartProfileStore(path).load(), saved)
            for rules in ([{"executable": "code.exe", "page_id": "missing"}], [{"executable": "C:\\code.exe", "page_id": "coding"}], [{"executable": "a.exe", "page_id": "coding"}] * 2):
                with self.assertRaises(DesktopError):
                    store.replace(True, rules, {"coding"})
                self.assertEqual(store.load(), saved)


class FakeDesktopProvider:
    def audio_state(self):
        return {"available": True, "volume": 42, "muted": False}

    async def media_state(self):
        return {"available": True, "title": "Song", "artist": "Artist", "playing": True}

    def foreground_executable(self):
        return "code.exe"

    def set_audio(self, volume, muted):
        return {"available": True, "volume": volume if volume is not None else 42, "muted": muted if muted is not None else False}

    def read_clipboard(self):
        return "private clipboard"

    def write_clipboard(self, text):
        self.written = text


class DesktopServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_snapshot_is_cached_and_never_reads_clipboard(self):
        provider = FakeDesktopProvider()
        provider.read_clipboard = lambda: self.fail("Snapshot must not read clipboard")
        provider.audio_state = Mock(wraps=provider.audio_state)
        service = DesktopService(provider)
        snapshot = await service.snapshot()
        self.assertEqual(snapshot["audio"]["volume"], 42)
        self.assertEqual(snapshot["foreground"], "code.exe")
        self.assertNotIn("clipboard", snapshot)
        snapshot["audio"]["volume"] = 99
        self.assertEqual((await service.snapshot())["audio"]["volume"], 42)
        self.assertEqual(provider.audio_state.call_count, 1)

    async def test_provider_failure_does_not_break_other_widgets(self):
        provider = FakeDesktopProvider()
        provider.audio_state = lambda: (_ for _ in ()).throw(OSError("no device"))
        service = DesktopService(provider)
        state = await service.snapshot()
        self.assertFalse(state["audio"]["available"])
        self.assertEqual(state["media"]["title"], "Song")

    async def test_clipboard_read_write_only_on_request(self):
        provider = FakeDesktopProvider()
        service = DesktopService(provider)
        self.assertEqual(await service.read_clipboard(), "private clipboard")
        await service.write_clipboard("new text")
        self.assertEqual(provider.written, "new text")
        with self.assertRaises(DesktopError):
            await service.write_clipboard("x" * 32769)
