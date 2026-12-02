from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException

from backend import main
from backend.auth import PairingAuth
from backend.deck_config import DeckConfigStore
from tests.test_deck_images import png_icon


class DeckApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_pages_api_is_authorized_and_legacy_get_is_compatible(self) -> None:
        pages = main.deck_config_store.load_pages()["pages"]
        pages.append({"id": "coding", "name": "Kodlama", "buttons": []})
        with self.assertRaises(HTTPException):
            await main.save_deck_config(main.DeckSaveRequest(buttons=[], pages=pages), "Bearer invalid")
        saved = await main.save_deck_config(main.DeckSaveRequest(buttons=[], pages=pages), f"Bearer {self.token}")
        self.assertEqual(saved["version"], 2)
        self.assertEqual(await main.get_deck_config(f"Bearer {self.token}", pages=True), saved)
        self.assertEqual((await main.get_deck_config(f"Bearer {self.token}"))["buttons"], pages[0]["buttons"])

    async def test_authenticated_icon_profile_round_trip_and_validation(self) -> None:
        original = await main.get_deck_config(f"Bearer {self.token}")
        buttons = list(reversed(original["buttons"]))
        buttons[0]["icon_image"] = png_icon()
        saved = await main.save_deck_config(main.DeckSaveRequest(buttons=buttons), f"Bearer {self.token}")
        self.assertEqual(saved["buttons"], buttons)
        self.assertEqual(await main.get_deck_config(f"Bearer {self.token}"), saved)
        buttons[0] = {**buttons[0], "icon_image": "data:image/svg+xml,<svg/>"}
        with self.assertRaises(HTTPException) as error:
            await main.save_deck_config(main.DeckSaveRequest(buttons=buttons), f"Bearer {self.token}")
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(await main.get_deck_config(f"Bearer {self.token}"), saved)

    async def asyncSetUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.old_auth = main.auth_manager
        self.old_deck_store = main.deck_config_store
        self.auth = PairingAuth(Path(self.temp_dir.name) / "paired_devices.json")
        pairing_code = self.auth.pairing_code
        assert pairing_code is not None
        self.token = self.auth.pair(pairing_code, "deck-api-test")
        assert self.token is not None
        main.auth_manager = self.auth
        main.deck_config_store = DeckConfigStore(Path(self.temp_dir.name) / "deck_config.json")

    async def asyncTearDown(self) -> None:
        main.auth_manager = self.old_auth
        main.deck_config_store = self.old_deck_store
        self.temp_dir.cleanup()

    async def test_get_and_put_require_a_valid_device_token(self) -> None:
        for endpoint in (main.get_deck_config,):
            with self.subTest(endpoint=endpoint.__name__):
                with self.assertRaises(HTTPException) as context:
                    await endpoint("Bearer invalid")
                self.assertEqual(context.exception.status_code, 401)

        payload = main.DeckSaveRequest(buttons=[])
        with self.assertRaises(HTTPException) as context:
            await main.save_deck_config(payload, "Bearer invalid")
        self.assertEqual(context.exception.status_code, 401)

    async def test_authenticated_put_persists_config_for_get(self) -> None:
        button = {
            "id": "custom-link",
            "name": "Custom link",
            "icon": "generic",
            "color": "#345678",
            "action": {"type": "url", "url": "https://example.com"},
        }

        saved = await main.save_deck_config(
            main.DeckSaveRequest(buttons=[button]),
            f"Bearer {self.token}",
        )
        loaded = await main.get_deck_config(f"Bearer {self.token}")

        self.assertEqual(saved["buttons"], [button])
        self.assertEqual(loaded, saved)

    async def test_corrupt_config_can_be_repaired_by_authenticated_put(self) -> None:
        main.deck_config_store.data_path.write_text("{broken", encoding="utf-8")

        with self.assertRaises(HTTPException) as context:
            await main.get_deck_config(f"Bearer {self.token}")
        self.assertEqual(context.exception.status_code, 500)

        button = {
            "id": "repaired-link",
            "name": "Repaired link",
            "icon": "generic",
            "color": "#345678",
            "action": {"type": "url", "url": "https://example.com"},
        }
        saved = await main.save_deck_config(
            main.DeckSaveRequest(buttons=[button]),
            f"Bearer {self.token}",
        )
        self.assertEqual(saved["buttons"], [button])
        self.assertEqual(await main.get_deck_config(f"Bearer {self.token}"), saved)

    async def test_put_rejects_unsafe_config_without_replacing_previous(self) -> None:
        current = await main.get_deck_config(f"Bearer {self.token}")
        unsafe = {
            "id": "unsafe-link",
            "name": "Unsafe link",
            "icon": "generic",
            "color": "#123456",
            "action": {"type": "url", "url": "javascript:alert(1)"},
        }

        with self.assertRaises(HTTPException) as context:
            await main.save_deck_config(
                main.DeckSaveRequest(buttons=[unsafe]),
                f"Bearer {self.token}",
            )

        self.assertEqual(context.exception.status_code, 422)
        self.assertEqual(await main.get_deck_config(f"Bearer {self.token}"), current)


if __name__ == "__main__":
    unittest.main()
