from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import auth as auth_module
from backend.auth import PairingAuth


class PairingCodeRegenerationTests(unittest.TestCase):
    def test_regeneration_changes_code_and_preserves_existing_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            auth = PairingAuth(Path(directory) / "paired_devices.json")
            old_code = auth.pairing_code
            assert old_code is not None
            token = auth.pair(old_code, "phone")
            assert token is not None

            new_code = auth.regenerate_pairing_code()

            self.assertRegex(new_code, re.compile(r"^\d{6}$"))
            self.assertNotEqual(new_code, old_code)
            self.assertTrue(auth.is_valid(token))
            second_token = auth.pair(new_code, "tablet")
            self.assertIsNotNone(second_token)
            self.assertTrue(auth.is_valid(token))

    def test_module_function_uses_current_auth_manager(self) -> None:
        manager = unittest.mock.Mock()
        manager.regenerate_pairing_code.return_value = "123456"
        with patch.object(auth_module, "auth_manager", manager):
            self.assertEqual(auth_module.regenerate_pairing_code(), "123456")
        manager.regenerate_pairing_code.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
