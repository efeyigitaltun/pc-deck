"""Local SMTP settings and rate-limited pairing-code email delivery."""

from __future__ import annotations

import json
import math
import re
import smtplib
import ssl
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from .paths import data_file_path

DEFAULT_EMAIL_SETTINGS: dict[str, Any] = {
    "smtp_enabled": False,
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_app_password": "",
    "recipient_email": "",
}
SMTP_PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "gmail": {"smtp_host": "smtp.gmail.com", "smtp_port": 587},
    "outlook": {"smtp_host": "smtp-mail.outlook.com", "smtp_port": 587},
    "yandex": {"smtp_host": "smtp.yandex.com", "smtp_port": 465},
}
_SETTINGS_FIELDS = frozenset(DEFAULT_EMAIL_SETTINGS)
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$")
_HOST_PATTERN = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$"
)


class EmailSettingsError(ValueError):
    """The local SMTP settings file is invalid or unavailable."""


class EmailNotConfigured(RuntimeError):
    """SMTP settings are incomplete or sending is disabled."""


class EmailRateLimited(RuntimeError):
    """The global email cooldown has not elapsed."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__("Pairing-code email is temporarily rate limited.")


class EmailDeliveryError(RuntimeError):
    """The SMTP server did not accept the pairing-code message."""


class EmailSettingsStore:
    """Persist SMTP credentials in the per-user application data directory."""

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path = data_path or data_file_path("email_settings.json")
        self._lock = threading.RLock()

    def load(self) -> dict[str, Any]:
        with self._lock:
            if not self.data_path.exists():
                return dict(DEFAULT_EMAIL_SETTINGS)
            try:
                raw: Any = json.loads(self.data_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                raise EmailSettingsError("E-posta ayar dosyası okunamadı.") from None
            return self._validate(raw)

    def save(self, settings: dict[str, Any]) -> dict[str, Any]:
        normalized = self._validate(settings)
        with self._lock:
            self._persist(normalized)
        return dict(normalized)

    def ensure_file(self) -> Path:
        with self._lock:
            settings = self.load()
            if not self.data_path.exists():
                self._persist(settings)
            return self.data_path

    @staticmethod
    def _validate(raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict) or set(raw) != _SETTINGS_FIELDS:
            raise EmailSettingsError("E-posta ayar dosyasının biçimi geçersiz.")
        if type(raw["smtp_enabled"]) is not bool:
            raise EmailSettingsError("E-posta ayar dosyasının biçimi geçersiz.")
        if type(raw["smtp_port"]) is not int or not 1 <= raw["smtp_port"] <= 65_535:
            raise EmailSettingsError("E-posta ayar dosyasının biçimi geçersiz.")

        settings: dict[str, Any] = {"smtp_enabled": raw["smtp_enabled"], "smtp_port": raw["smtp_port"]}
        for field in ("smtp_host", "smtp_username", "smtp_app_password", "recipient_email"):
            value = raw[field]
            if not isinstance(value, str) or len(value) > 512 or any(ord(char) < 32 for char in value):
                raise EmailSettingsError("E-posta ayar dosyasının biçimi geçersiz.")
            settings[field] = value.strip()

        if settings["smtp_host"] and not _HOST_PATTERN.fullmatch(settings["smtp_host"]):
            raise EmailSettingsError("SMTP sunucu adresi geçersiz.")
        if settings["smtp_username"] and (
            len(settings["smtp_username"]) > 254
            or not _EMAIL_PATTERN.fullmatch(settings["smtp_username"])
        ):
            raise EmailSettingsError("Gönderici e-posta adresi geçersiz.")
        if not settings["recipient_email"] and settings["smtp_username"]:
            settings["recipient_email"] = settings["smtp_username"]
        if settings["recipient_email"] and (
            len(settings["recipient_email"]) > 254
            or not _EMAIL_PATTERN.fullmatch(settings["recipient_email"])
        ):
            raise EmailSettingsError("E-posta alıcısı geçersiz.")
        if settings["smtp_enabled"] and not all(
            settings[field]
            for field in (
                "smtp_host",
                "smtp_username",
                "smtp_app_password",
                "recipient_email",
            )
        ):
            raise EmailSettingsError("E-posta gönderimi için SMTP alanlarını tamamlayın.")
        return settings

    def _persist(self, settings: dict[str, Any]) -> None:
        try:
            self.data_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = self.data_path.with_suffix(self.data_path.suffix + ".tmp")
            temporary_path.write_text(
                json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(self.data_path)
        except OSError:
            raise EmailSettingsError("E-posta ayarları kaydedilemedi.") from None


def is_email_configured(settings: dict[str, Any]) -> bool:
    return bool(
        settings.get("smtp_enabled") is True
        and settings.get("smtp_host")
        and settings.get("smtp_port")
        and settings.get("smtp_username")
        and settings.get("smtp_app_password")
        and settings.get("recipient_email")
    )


def mask_email_address(address: str) -> str:
    local, separator, domain = address.partition("@")
    if not separator or not local or not domain:
        return ""
    return f"{local[0]}***@{domain}"


class EmailNotifier:
    """Send the active pairing code to the configured recipient at most once per minute."""

    COOLDOWN_SECONDS = 60
    SMTP_TIMEOUT_SECONDS = 10

    def __init__(
        self,
        settings_store: EmailSettingsStore | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings_store = settings_store or EmailSettingsStore()
        self._clock = clock
        self._lock = threading.RLock()
        self._last_send_at: float | None = None

    def status(self) -> dict[str, Any]:
        try:
            settings = self.settings_store.load()
        except EmailSettingsError:
            settings = dict(DEFAULT_EMAIL_SETTINGS)
        return {
            "configured": is_email_configured(settings),
            "remaining_seconds": self._remaining_seconds(),
            "recipient_masked": (
                mask_email_address(settings["recipient_email"])
                if is_email_configured(settings)
                else None
            ),
        }

    def send_pairing_code(
        self,
        pairing_code: str,
        tailscale_ip: str | None,
        *,
        sent_at: datetime | None = None,
    ) -> int:
        try:
            settings = self.settings_store.load()
        except EmailSettingsError:
            raise EmailNotConfigured("E-posta gönderimi yapılandırılmamış.") from None
        if not is_email_configured(settings):
            raise EmailNotConfigured("E-posta gönderimi yapılandırılmamış.")
        if not isinstance(pairing_code, str) or not re.fullmatch(r"[0-9]{6}", pairing_code):
            raise EmailNotConfigured("Etkin bir eşleştirme kodu bulunamadı.")

        now = self._clock()
        with self._lock:
            remaining = self._remaining_seconds(now)
            if remaining:
                raise EmailRateLimited(remaining)
            self._last_send_at = now

        message = self._build_message(settings, pairing_code, tailscale_ip, sent_at or datetime.now(UTC))
        self._deliver_message(settings, message)
        return self.COOLDOWN_SECONDS

    def send_test_email(self) -> str:
        """Send a harmless test message to the saved recipient."""
        try:
            settings = self.settings_store.load()
        except EmailSettingsError:
            raise EmailNotConfigured("E-posta gönderimi yapılandırılmamış.") from None
        if not is_email_configured(settings):
            raise EmailNotConfigured("E-posta gönderimi yapılandırılmamış.")

        message = EmailMessage()
        message["Subject"] = "PC Kontrol Merkezi · Test E-postası"
        message["From"] = settings["smtp_username"]
        message["To"] = settings["recipient_email"]
        message.set_content(
            "Merhaba,\n\n"
            "PC Kontrol Merkezi e-posta ayarlarınız doğru çalışıyor.\n"
        )
        self._deliver_message(settings, message)
        return mask_email_address(settings["recipient_email"])

    def _deliver_message(self, settings: dict[str, Any], message: EmailMessage) -> None:
        try:
            if settings["smtp_port"] == 465:
                smtp_context = smtplib.SMTP_SSL(
                    settings["smtp_host"],
                    settings["smtp_port"],
                    timeout=self.SMTP_TIMEOUT_SECONDS,
                    context=ssl.create_default_context(),
                )
            else:
                smtp_context = smtplib.SMTP(
                    settings["smtp_host"],
                    settings["smtp_port"],
                    timeout=self.SMTP_TIMEOUT_SECONDS,
                )
            with smtp_context as smtp:
                if settings["smtp_port"] != 465:
                    smtp.ehlo()
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                smtp.login(settings["smtp_username"], settings["smtp_app_password"])
                smtp.send_message(message)
        except (OSError, UnicodeError, ValueError, smtplib.SMTPException):
            raise EmailDeliveryError("E-posta gönderilemedi. SMTP ayarlarını kontrol edin.") from None

    def _remaining_seconds(self, now: float | None = None) -> int:
        with self._lock:
            if self._last_send_at is None:
                return 0
            current = self._clock() if now is None else now
            return max(0, math.ceil(self.COOLDOWN_SECONDS - (current - self._last_send_at)))

    @staticmethod
    def _build_message(
        settings: dict[str, Any],
        pairing_code: str,
        tailscale_ip: str | None,
        sent_at: datetime,
    ) -> EmailMessage:
        timestamp = sent_at.astimezone(UTC).strftime("%d.%m.%Y %H:%M:%S UTC")
        ip_label = tailscale_ip or "Bağlı değil"
        message = EmailMessage()
        message["Subject"] = "PC Kontrol Merkezi · Eşleştirme Kodu"
        message["From"] = settings["smtp_username"]
        message["To"] = settings["recipient_email"]
        message.set_content(
            "Merhaba,\n\n"
            f"PC Kontrol Merkezi eşleştirme kodunuz: {pairing_code}\n"
            f"Tailscale IP: {ip_label}\n"
            f"Gönderim zamanı: {timestamp}\n\n"
            "Bu kodu yalnızca güvendiğiniz cihazla eşleştirme için kullanın.\n"
        )
        return message


email_settings_store = EmailSettingsStore()
email_notifier = EmailNotifier(email_settings_store)
