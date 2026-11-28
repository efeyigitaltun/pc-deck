from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.deck_config import DeckConfigStore
from backend.paths import (
    APP_DATA_DIRECTORY,
    data_file_path,
    project_root,
    resource_path,
    user_data_directory,
)


class ApplicationPathTests(unittest.TestCase):
    def test_development_resources_and_data_keep_project_layout(self) -> None:
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(resource_path("frontend"), project_root() / "frontend")
            self.assertEqual(
                data_file_path("deck_config.json"),
                project_root() / "backend" / "deck_config.json",
            )

    def test_frozen_resources_resolve_from_meipass(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            bundle_root = Path(temporary_directory)
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", str(bundle_root), create=True),
            ):
                self.assertEqual(resource_path("frontend", "index.html"), bundle_root / "frontend" / "index.html")

    def test_frozen_data_resolves_under_appdata(self) -> None:
        with (
            TemporaryDirectory() as temporary_directory,
            patch.object(sys, "frozen", True, create=True),
            patch.dict(os.environ, {"APPDATA": temporary_directory}),
        ):
            expected = Path(temporary_directory) / APP_DATA_DIRECTORY
            self.assertEqual(user_data_directory(), expected)
            self.assertEqual(data_file_path("paired_devices.json"), expected / "paired_devices.json")

    def test_frozen_deck_uses_clean_default_template_in_appdata(self) -> None:
        with (
            TemporaryDirectory() as temporary_directory,
            patch.object(sys, "frozen", True, create=True),
            patch.dict(os.environ, {"APPDATA": temporary_directory}),
        ):
            store = DeckConfigStore()
            config = store.load()

            self.assertEqual(
                store.data_path,
                Path(temporary_directory) / APP_DATA_DIRECTORY / "deck_config.json",
            )
            self.assertTrue(store.data_path.is_file())
            self.assertTrue(all(button["action"]["type"] == "builtin" for button in config["buttons"]))
            self.assertNotIn(str(project_root()), store.data_path.read_text(encoding="utf-8"))

    def test_data_path_rejects_absolute_and_parent_paths(self) -> None:
        with self.assertRaises(ValueError):
            data_file_path(Path("C:/outside.json"))
        with self.assertRaises(ValueError):
            data_file_path("../outside.json")


if __name__ == "__main__":
    unittest.main()
