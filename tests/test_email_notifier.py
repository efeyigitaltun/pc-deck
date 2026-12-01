from __future__ import annotations

import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

from backend.email_notifier import (
    SMTP_PROVIDER_PRESETS,
    EmailNotConfigured,
    EmailNotifier,
    EmailRateLimited,
    EmailSettingsError,
    EmailSettingsStore,
)


class EmailNotifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = EmailSettingsStore(Path(self.temp_dir.name) / "email_settings.json")
        self.settings = {
            "smtp_enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_username": "pc@example.com",
            "smtp_app_password": "never-return-this-secret",
            "recipient_email": "owner@example.com",
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_send_uses_only_saved_recipient_and_contains_pairing_details(self) -> None:
        self.store.save(self.settings)
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)
        notifier = EmailNotifier(self.store)
        sent_at = datetime(2026, 12, 1, 12, 34, 56, tzinfo=UTC)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp) as smtp_factory:
            result = notifier.send_pairing_code("123456", "100.64.0.8", sent_at=sent_at)

        self.assertEqual(result, 60)
        smtp_factory.assert_called_once_with("smtp.example.com", 587, timeout=10)
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("pc@example.com", "never-return-this-secret")
        smtp.send_message.assert_called_once()
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "owner@example.com")
        self.assertIn("123456", message.get_body().get_content())
        self.assertIn("100.64.0.8", message.get_body().get_content())
        self.assertIn("01.12.2026 12:34:56 UTC", message.get_body().get_content())

    def test_rate_limit_rejects_second_message_with_remaining_seconds(self) -> None:
        self.store.save(self.settings)
        now = [100.0]
        notifier = EmailNotifier(self.store, clock=lambda: now[0])
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp):
            notifier.send_pairing_code("123456", None)
            now[0] = 159.2
            with self.assertRaises(EmailRateLimited) as error:
                notifier.send_pairing_code("123456", None)
            self.assertEqual(error.exception.retry_after, 1)
            now[0] = 160.0
            notifier.send_pairing_code("123456", None)

        self.assertEqual(smtp.send_message.call_count, 2)

    def test_smtp_provider_presets_match_supported_services(self) -> None:
        self.assertEqual(SMTP_PROVIDER_PRESETS["gmail"], {
            "smtp_host": "smtp.gmail.com",
            "smtp_port": 587,
        })
        self.assertEqual(SMTP_PROVIDER_PRESETS["outlook"], {
            "smtp_host": "smtp-mail.outlook.com",
            "smtp_port": 587,
        })
        self.assertEqual(SMTP_PROVIDER_PRESETS["yandex"], {
            "smtp_host": "smtp.yandex.com",
            "smtp_port": 465,
        })

    def test_blank_recipient_defaults_to_sender_and_validates_sender(self) -> None:
        saved = self.store.save({**self.settings, "recipient_email": ""})
        self.assertEqual(saved["recipient_email"], "pc@example.com")
        with self.assertRaises(EmailSettingsError):
            self.store.save({**self.settings, "smtp_username": "not-an-email"})

    def test_yandex_ssl_port_uses_implicit_tls(self) -> None:
        self.store.save({**self.settings, "smtp_host": "smtp.yandex.com", "smtp_port": 465})
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP_SSL", return_value=smtp) as smtp_factory:
            EmailNotifier(self.store).send_pairing_code("123456", None)

        self.assertEqual(smtp_factory.call_args.args[:2], ("smtp.yandex.com", 465))
        smtp.starttls.assert_not_called()
        smtp.login.assert_called_once_with("pc@example.com", "never-return-this-secret")
        smtp.send_message.assert_called_once()

    def test_test_email_uses_saved_recipient_without_pairing_code(self) -> None:
        self.store.save(self.settings)
        smtp = Mock()
        smtp.__enter__ = Mock(return_value=smtp)
        smtp.__exit__ = Mock(return_value=False)

        with patch("backend.email_notifier.smtplib.SMTP", return_value=smtp):
            recipient = EmailNotifier(self.store).send_test_email()

        self.assertEqual(recipient, "o***@example.com")
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "owner@example.com")
        self.assertIn("test", message["Subject"].casefold())
        self.assertNotIn("123456", message.get_body().get_content())

    def test_missing_or_disabled_settings_fail_without_opening_smtp(self) -> None:
        notifier = EmailNotifier(self.store)
        with patch("backend.email_notifier.smtplib.SMTP") as smtp_factory:
            with self.assertRaises(EmailNotConfigured):
                notifier.send_pairing_code("123456", None)
            smtp_factory.assert_not_called()

        self.store.save({**self.settings, "smtp_enabled": False})
        with self.assertRaises(EmailNotConfigured):
            notifier.send_pairing_code("123456", None)

    def test_status_masks_recipient_and_never_returns_password(self) -> None:
        self.store.save(self.settings)
        status = EmailNotifier(self.store).status()

        self.assertTrue(status["configured"])
        self.assertEqual(status["recipient_masked"], "o***@example.com")
        self.assertNotIn("smtp_app_password", status)
        self.assertNotIn("never-return-this-secret", json.dumps(status))

    def test_settings_reject_invalid_json_without_disclosing_content(self) -> None:
        self.store.data_path.write_text('{"smtp_app_password":"never-return-this-secret"', encoding="utf-8")

        with self.assertRaises(EmailSettingsError) as error:
            self.store.load()

        self.assertNotIn("never-return-this-secret", str(error.exception))


if __name__ == "__main__":
    unittest.main()
