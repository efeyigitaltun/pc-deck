from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.deck_config import DeckConfigError, DeckConfigStore


class DeckConfigStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "deck_config.json"
        self.store = DeckConfigStore(self.path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_missing_config_creates_ten_default_buttons(self) -> None:
        config = self.store.load()

        self.assertEqual(config["version"], 1)
        self.assertEqual(len(config["buttons"]), 10)
        self.assertEqual(
            [button["id"] for button in config["buttons"]],
            [
                "discord", "steam", "epic", "spotify", "youtube", "opera",
                "volume-down", "volume-up", "mute", "play-pause",
            ],
        )
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), config)

    def test_valid_custom_url_is_persisted_and_retrievable(self) -> None:
        custom_button = {
            "id": "my-dashboard",
            "name": "Dashboard",
            "icon": "generic",
            "color": "#123456",
            "action": {"type": "url", "url": "https://example.com/dashboard"},
        }

        config = self.store.replace([custom_button])

        self.assertEqual(config["buttons"], [custom_button])
        self.assertEqual(self.store.get_button("my-dashboard"), custom_button)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), config)

    def test_invalid_button_lists_leave_last_saved_config_unchanged(self) -> None:
        original = self.store.load()
        invalid_lists = [
            [original["buttons"][0], original["buttons"][0]],
            original["buttons"] + [original["buttons"][0] for _ in range(6)],
            [{**original["buttons"][0], "icon": "untrusted-svg"}],
            [{**original["buttons"][0], "color": "url(javascript:alert(1))"}],
            [{**original["buttons"][0], "action": {"type": "builtin", "action": "shell:whoami"}}],
            [{
                "id": "custom-exe",
                "name": "Tool",
                "icon": "generic",
                "color": "#123456",
                "action": {"type": "executable", "path": "\\\\server\\share\\tool.exe"},
            }],
            [{
                "id": "custom-url",
                "name": "Bad URL",
                "icon": "generic",
                "color": "#123456",
                "action": {"type": "url", "url": "file:///C:/Windows/win.ini"},
            }],
            [{
                "id": "custom-shell",
                "name": "Command Prompt",
                "icon": "generic",
                "color": "#123456",
                "action": {"type": "executable", "path": r"C:\Windows\System32\cmd.exe"},
            }],
        ]

        for buttons in invalid_lists:
            with self.subTest(buttons=buttons):
                with self.assertRaises(DeckConfigError):
                    self.store.replace(buttons)
                self.assertEqual(self.store.load(), original)

    def test_corrupt_json_fails_closed(self) -> None:
        self.path.write_text("{broken", encoding="utf-8")

        with self.assertRaises(DeckConfigError):
            self.store.load()

    def test_missing_button_returns_none(self) -> None:
        self.store.load()

        self.assertIsNone(self.store.get_button("not-configured"))


if __name__ == "__main__":
    unittest.main()
