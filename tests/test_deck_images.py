from __future__ import annotations

import base64
import io
import struct
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from backend.deck_config import DeckConfigError, DeckConfigStore


def png_icon(size=(128, 128)):
    output = io.BytesIO()
    Image.new("RGBA", size, (20, 40, 60, 255)).save(output, format="PNG")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


class DeckImageTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "deck.json"
        self.store = DeckConfigStore(self.path)

    def test_icon_and_reordered_buttons_survive_reopening(self):
        buttons = self.store.load()["buttons"]
        buttons[0]["icon_image"] = png_icon()
        buttons.reverse()
        self.store.replace(buttons)
        self.assertEqual(DeckConfigStore(self.path).load()["buttons"], buttons)
        del buttons[-1]["icon_image"]
        self.store.replace(buttons)
        self.assertNotIn("icon_image", self.store.load()["buttons"][-1])

    def test_invalid_icons_do_not_replace_saved_config(self):
        original = self.store.load()
        for icon in (None, 42, "data:image/svg+xml,<svg/>", "data:image/png;base64,AAAA", png_icon((129, 1)), "data:image/png;base64," + "A" * 65540):
            with self.subTest(icon=str(icon)[:60]):
                with self.assertRaises(DeckConfigError):
                    self.store.replace([{**original["buttons"][0], "icon_image": icon}])
                self.assertEqual(self.store.load(), original)

    def test_png_with_valid_checksums_but_invalid_pixels_is_rejected(self):
        def chunk(kind, payload):
            return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

        raw = b"\x89PNG\r\n\x1a\n"
        raw += chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        raw += chunk(b"IDAT", zlib.compress(b""))
        raw += chunk(b"IEND", b"")
        icon = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
        buttons = self.store.load()["buttons"]
        with self.assertRaises(DeckConfigError):
            self.store.replace([{**buttons[0], "icon_image": icon}])
