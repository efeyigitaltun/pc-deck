from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import auth as auth_module
from backend.auth import PairingAuth


class PairingCodeRegenerationTests(unittest.TestCase):
    def test_pairing_rotates_code_and_rejects_consumed_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            auth = PairingAuth(Path(directory) / "paired_devices.json")
            old_code = auth.pairing_code
            assert old_code is not None

            token = auth.pair(old_code, "phone")
            self.assertIsNotNone(token)
            new_code = auth.pairing_code

            self.assertIsNotNone(new_code)
            assert new_code is not None
            self.assertRegex(new_code, re.compile(r"^\d{6}$"))
            self.assertNotEqual(new_code, old_code)
            self.assertIsNone(auth.pair(old_code, "phone-again"))
            self.assertTrue(auth.is_valid(token))

            second_token = auth.pair(new_code, "tablet")
            self.assertIsNotNone(second_token)
            self.assertNotEqual(auth.pairing_code, new_code)
            self.assertTrue(auth.is_valid(token))
            self.assertTrue(auth.is_valid(second_token))

    def test_manual_regeneration_still_changes_code_and_preserves_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            auth = PairingAuth(Path(directory) / "paired_devices.json")
            old_code = auth.pairing_code
            assert old_code is not None
            token = auth.pair(old_code, "phone")
            assert token is not None
            active_code = auth.pairing_code

            new_code = auth.regenerate_pairing_code()

            self.assertRegex(new_code, re.compile(r"^\d{6}$"))
            self.assertNotEqual(new_code, active_code)
            self.assertEqual(auth.pairing_code, new_code)
            self.assertTrue(auth.is_valid(token))

    def test_ensure_pairing_code_repairs_missing_or_malformed_state(self) -> None:
        for invalid_code in (None, "12345", "12abcd"):
            with self.subTest(code=invalid_code), tempfile.TemporaryDirectory() as directory:
                auth = PairingAuth(Path(directory) / "paired_devices.json")
                auth._pairing_code = invalid_code

                code = auth.ensure_pairing_code()

                self.assertRegex(code, re.compile(r"^\d{6}$"))
                self.assertEqual(auth.pairing_code, code)
                self.assertNotEqual(code, invalid_code)

    def test_module_function_uses_current_auth_manager(self) -> None:
        manager = unittest.mock.Mock()
        manager.regenerate_pairing_code.return_value = "123456"
        with patch.object(auth_module, "auth_manager", manager):
            self.assertEqual(auth_module.regenerate_pairing_code(), "123456")
        manager.regenerate_pairing_code.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
