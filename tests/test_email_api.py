from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException

from backend import main
from backend.auth import PairingAuth
from backend.email_notifier import EmailNotifier, EmailSettingsStore


class EmailApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_auth = main.auth_manager
        self.old_notifier = main.email_notifier
        self.auth = PairingAuth(Path(self.temp_dir.name) / "paired_devices.json")
        self.store = EmailSettingsStore(Path(self.temp_dir.name) / "email_settings.json")
        self.notifier = EmailNotifier(self.store)
        pairing_code = self.auth.pairing_code
        assert pairing_code is not None
        self.token = self.auth.pair(pairing_code, "trusted-test-device")
        assert self.token is not None
        main.auth_manager = self.auth
        main.email_notifier = self.notifier

    async def asyncTearDown(self) -> None:
        main.auth_manager = self.old_auth
        main.email_notifier = self.old_notifier
        self.temp_dir.cleanup()

    def configure_email(self) -> None:
        self.store.save({
            "smtp_enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_username": "pc@example.com",
            "smtp_app_password": "api-response-secret",
            "recipient_email": "owner@example.com",
        })

    async def test_email_status_is_public_and_never_returns_smtp_password(self) -> None:
        self.configure_email()

        status = await main.get_email_status()

        self.assertTrue(status["configured"])
        self.assertEqual(status["recipient_masked"], "o***@example.com")
        self.assertIn("remaining_seconds", status)
        self.assertNotIn("api-response-secret", json.dumps(status))
        self.assertNotIn("smtp_app_password", status)

    async def test_send_code_email_does_not_require_pairing_authentication(self) -> None:
        self.configure_email()
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)
        pairing_code = self.auth.pairing_code

        with (
            patch("backend.email_notifier.smtplib.SMTP", return_value=smtp),
            patch.object(main, "get_tailscale_ip", return_value="100.64.0.8"),
        ):
            result = await main.send_pairing_code_email()

        self.assertEqual(result, {"sent": True, "cooldown_seconds": 60})
        self.assertEqual(self.auth.pairing_code, pairing_code)
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "owner@example.com")
        self.assertIn(pairing_code, message.get_body().get_content())
        self.assertIn("100.64.0.8", message.get_body().get_content())

    async def test_pairing_rotates_code_and_email_sends_the_new_code(self) -> None:
        self.configure_email()
        old_code = self.auth.pairing_code
        assert old_code is not None
        request = SimpleNamespace(client=SimpleNamespace(host="192.168.1.42"))
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with (
            patch("backend.email_notifier.smtplib.SMTP", return_value=smtp),
            patch.object(main, "get_tailscale_ip", return_value="100.64.0.8"),
            patch.object(main.active_device_registry, "set_identity") as set_identity,
            patch.object(main, "refresh_pairing_code_menu") as refresh_menu,
        ):
            paired = await main.pair_device(
                main.PairRequest(code=old_code, device_name="new-phone"),
                request,
            )
            new_code = self.auth.pairing_code
            self.assertIsNotNone(new_code)
            assert new_code is not None
            self.assertNotEqual(new_code, old_code)

            sent = await main.send_pairing_code_email()
            email_message = smtp.send_message.call_args.args[0]
            email_body = email_message.get_body().get_content()

            with self.assertRaises(HTTPException) as stale_code_error:
                await main.pair_device(
                    main.PairRequest(code=old_code, device_name="old-phone"),
                    request,
                )
            next_pair = await main.pair_device(
                main.PairRequest(code=new_code, device_name="next-phone"),
                request,
            )

        self.assertIn("device_token", paired)
        self.assertEqual(sent, {"sent": True, "cooldown_seconds": 60})
        self.assertIn(new_code, email_body)
        self.assertNotIn(old_code, email_body)
        self.assertEqual(stale_code_error.exception.status_code, 401)
        self.assertEqual(
            stale_code_error.exception.detail,
            "Kod geçersiz veya daha önce kullanılmış. "
            "Yeni kodu PC'den görebilir veya e-posta ile isteyebilirsiniz.",
        )
        self.assertIn("device_token", next_pair)
        self.assertEqual(set_identity.call_count, 2)
        self.assertEqual(refresh_menu.call_count, 3)

    async def test_send_code_email_repairs_missing_code_before_sending(self) -> None:
        self.configure_email()
        old_code = self.auth.pairing_code
        self.auth._pairing_code = None
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp):
            result = await main.send_pairing_code_email()

        new_code = self.auth.pairing_code
        self.assertIsNotNone(new_code)
        assert new_code is not None
        self.assertNotEqual(new_code, old_code)
        self.assertEqual(result, {"sent": True, "cooldown_seconds": 60})
        message = smtp.send_message.call_args.args[0]
        self.assertIn(new_code, message.get_body().get_content())

    async def test_rate_limit_returns_http_429_with_retry_after(self) -> None:
        self.configure_email()
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp):
            await main.send_pairing_code_email()
            with self.assertRaises(HTTPException) as error:
                await main.send_pairing_code_email()

        self.assertEqual(error.exception.status_code, 429)
        self.assertGreaterEqual(int(error.exception.headers["Retry-After"]), 1)
        self.assertEqual(smtp.send_message.call_count, 1)

    async def test_email_settings_routes_reject_unpaired_devices(self) -> None:
        invalid_body_request = Mock()
        invalid_body_request.json = AsyncMock(side_effect=ValueError("invalid JSON"))

        for request in (
            lambda: main.get_email_settings(None),
            lambda: main.save_email_settings(invalid_body_request, None),
            lambda: main.send_email_settings_test(None),
        ):
            with self.subTest(request=request):
                with self.assertRaises(HTTPException) as error:
                    await request()
                self.assertEqual(error.exception.status_code, 401)

        invalid_body_request.json.assert_not_awaited()

    async def test_authorized_device_can_read_and_update_settings_without_password_leak(self) -> None:
        self.configure_email()
        headers = f"Bearer {self.token}"

        settings = await main.get_email_settings(headers)

        self.assertEqual(settings["smtp_username"], "pc@example.com")
        self.assertEqual(settings["recipient_email"], "owner@example.com")
        self.assertTrue(settings["has_password"])
        self.assertNotIn("smtp_app_password", settings)
        self.assertNotIn("api-response-secret", json.dumps(settings))

        request = Mock()
        request.json = AsyncMock(return_value={
            "smtp_enabled": True,
            "smtp_host": "smtp-mail.outlook.com",
            "smtp_port": 587,
            "smtp_username": "new-sender@example.com",
            "smtp_app_password": "",
            "recipient_email": "",
        })
        updated = await main.save_email_settings(request, headers)

        self.assertEqual(updated["smtp_host"], "smtp-mail.outlook.com")
        self.assertEqual(updated["recipient_email"], "new-sender@example.com")
        self.assertTrue(updated["has_password"])
        self.assertEqual(self.store.load()["smtp_app_password"], "api-response-secret")
        self.assertNotIn("api-response-secret", json.dumps(updated))

    async def test_authorized_device_can_send_test_email_to_saved_recipient(self) -> None:
        self.configure_email()
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp):
            result = await main.send_email_settings_test(f"Bearer {self.token}")

        self.assertEqual(result, {"sent": True, "recipient_masked": "o***@example.com"})
        self.assertEqual(smtp.send_message.call_args.args[0]["To"], "owner@example.com")

    async def test_unconfigured_email_returns_safe_http_error(self) -> None:
        with self.assertRaises(HTTPException) as error:
            await main.send_pairing_code_email()

        self.assertEqual(error.exception.status_code, 503)
        self.assertNotIn("api-response-secret", str(error.exception.detail))


if __name__ == "__main__":
    unittest.main()
