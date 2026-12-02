from __future__ import annotations

import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend.deck_config import DeckConfigError, DeckConfigStore
from backend.system_control import SystemControlError, SystemController


class DeckPagesTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = DeckConfigStore(Path(self.temp.name) / "deck.json")

    def test_legacy_config_becomes_general_page_without_rewriting(self):
        original = self.store.load()
        raw = self.store.data_path.read_bytes()
        pages = self.store.load_pages()
        self.assertEqual(pages["version"], 2)
        self.assertEqual(pages["pages"][0]["buttons"], original["buttons"])
        self.assertEqual(self.store.data_path.read_bytes(), raw)

    def test_pages_persist_and_legacy_write_preserves_other_pages(self):
        pages = self.store.load_pages()["pages"]
        custom = {**pages[0]["buttons"][0], "id": "coding-app"}
        pages.append({"id": "coding", "name": "Kodlama", "buttons": [custom]})
        self.store.replace_pages(pages)
        self.assertEqual(self.store.get_button("coding-app"), custom)
        self.store.replace([])
        self.assertEqual(self.store.load()["buttons"], [])
        self.assertEqual(self.store.load_pages()["pages"][1]["buttons"], [custom])

    def test_invalid_pages_do_not_replace_config(self):
        pages = self.store.load_pages()["pages"]
        for invalid in ([], pages * 9, pages + pages, [{**pages[0], "name": ""}], [pages[0], {"id": "two", "name": "Two", "buttons": pages[0]["buttons"]}]):
            with self.subTest(invalid=str(invalid)[:80]):
                with self.assertRaises(DeckConfigError):
                    self.store.replace_pages(invalid)
                self.assertEqual(self.store.load_pages()["pages"], pages)


class MultiActionTests(unittest.TestCase):
    def test_multi_action_validates_and_runs_in_order(self):
        action = {"type": "multi", "steps": [
            {"type": "builtin", "action": "media.mute"},
            {"type": "delay", "ms": 200},
            {"type": "url", "url": "https://example.com"},
        ]}
        self.assertEqual(DeckConfigStore._validate_action(action), action)
        controller = SystemController(platform_name="win32")
        events = []
        with (
            patch.object(controller, "execute", side_effect=lambda item: events.append(item)),
            patch.object(controller, "_open_web_url", side_effect=lambda item: events.append(item)),
            patch("backend.system_control.time.sleep", side_effect=lambda item: events.append(item)),
        ):
            controller.execute_deck_action({"action": action})
        self.assertEqual(events, ["media.mute", 0.2, "https://example.com"])

    def test_nested_or_unsafe_multi_action_has_no_side_effects(self):
        valid = {"type": "builtin", "action": "media.mute"}
        for bad in (
            {"type": "multi", "steps": [valid, {"type": "multi", "steps": [valid, valid]}]},
            {"type": "multi", "steps": [valid, {"type": "builtin", "action": "shell:whoami"}]},
            {"type": "multi", "steps": [valid] * 9},
            {"type": "multi", "steps": [valid, {"type": "delay", "ms": True}]},
            {"type": "multi", "steps": [{"type": "delay", "ms": 2000}] * 3},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(DeckConfigError):
                    DeckConfigStore._validate_action(copy.deepcopy(bad))
                controller = SystemController()
                controller.execute = Mock()
                with self.assertRaises(SystemControlError):
                    controller.execute_deck_action({"action": bad})
                controller.execute.assert_not_called()

    def test_multi_action_stops_at_first_failure(self):
        controller = SystemController()
        controller.execute = Mock(side_effect=[None, SystemControlError("test failure"), None])
        action = {"type": "multi", "steps": [{"type": "builtin", "action": "media.mute"}] * 3}
        with self.assertRaisesRegex(SystemControlError, "2/3"):
            controller.execute_deck_action({"action": action})
        self.assertEqual(controller.execute.call_count, 2)
