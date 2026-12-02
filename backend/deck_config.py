"""Validated, atomic persistence for the configurable Stream Deck buttons."""

from __future__ import annotations

import base64
import binascii
import io
import json
import re
import threading
from pathlib import Path, PureWindowsPath
from typing import Any
from urllib.parse import urlsplit

from PIL import Image

from .paths import data_file_path
from .system_control import BLOCKED_CUSTOM_EXECUTABLES, SystemController

MAX_BUTTONS = 15
MAX_PAGES = 8
MAX_ICON_BYTES = 48 * 1024
MAX_ICON_EDGE = 128
SUPPORTED_ICONS = frozenset({
    "discord", "steam", "epic", "spotify", "youtube", "opera",
    "volume-down", "volume-up", "mute", "play-pause", "twitch",
    "obs", "vscode", "capcut", "whatsapp", "generic",
})
_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
_COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")

DEFAULT_BUTTONS: list[dict[str, Any]] = [
    {"id": "discord", "name": "Discord", "icon": "discord", "color": "#5865F2", "action": {"type": "builtin", "action": "app.discord"}},
    {"id": "steam", "name": "Steam", "icon": "steam", "color": "#66C0F4", "action": {"type": "builtin", "action": "app.steam"}},
    {"id": "epic", "name": "Epic Games", "icon": "epic", "color": "#E5E7EB", "action": {"type": "builtin", "action": "app.epic"}},
    {"id": "spotify", "name": "Spotify", "icon": "spotify", "color": "#1DB954", "action": {"type": "builtin", "action": "app.spotify"}},
    {"id": "youtube", "name": "YouTube", "icon": "youtube", "color": "#FF0033", "action": {"type": "builtin", "action": "web.youtube"}},
    {"id": "opera", "name": "Opera GX", "icon": "opera", "color": "#FA1E4D", "action": {"type": "builtin", "action": "app.opera"}},
    {"id": "volume-down", "name": "Ses kıs", "icon": "volume-down", "color": "#5BC0EB", "action": {"type": "builtin", "action": "media.volume_down"}},
    {"id": "volume-up", "name": "Ses aç", "icon": "volume-up", "color": "#5BC0EB", "action": {"type": "builtin", "action": "media.volume_up"}},
    {"id": "mute", "name": "Sessize al", "icon": "mute", "color": "#F2B84B", "action": {"type": "builtin", "action": "media.mute"}},
    {"id": "play-pause", "name": "Oynat/Duraklat", "icon": "play-pause", "color": "#65D6AD", "action": {"type": "builtin", "action": "media.play_pause"}},
]


class DeckConfigError(ValueError):
    """The saved Deck configuration is invalid or unsafe."""


class DeckConfigStore:
    """Load, validate and atomically replace the single Deck configuration."""

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path = data_path or data_file_path("deck_config.json")
        self._lock = threading.RLock()

    def _load(self) -> dict[str, Any]:
        with self._lock:
            if not self.data_path.exists():
                config = self._validate_config({"version": 1, "buttons": DEFAULT_BUTTONS})
                self._persist(config)
                return config

            try:
                raw: Any = json.loads(self.data_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise DeckConfigError(f"Deck ayar dosyası okunamadı: {self.data_path}") from exc
            return self._validate_config(raw)

    def load(self) -> dict[str, Any]:
        """Keep v1 clients compatible with the first page of a v2 Deck."""
        config = self._load()
        if config["version"] == 2:
            return {"version": 1, "buttons": config["pages"][0]["buttons"]}
        return config

    def load_pages(self) -> dict[str, Any]:
        config = self._load()
        if config["version"] == 1:
            return {"version": 2, "pages": [{"id": "general", "name": "Genel", "buttons": config["buttons"]}]}
        return config

    def get_button(self, button_id: str) -> dict[str, Any] | None:
        config = self.load_pages()
        for page in config["pages"]:
            for button in page["buttons"]:
                if button["id"] == button_id:
                    return button
        return None

    def replace(self, buttons: list[dict[str, Any]]) -> dict[str, Any]:
        config = self._validate_config({"version": 1, "buttons": buttons})
        with self._lock:
            # An old client can edit the first page without destroying newer pages.
            try:
                current = self._load() if self.data_path.exists() else None
            except DeckConfigError:
                current = None  # A valid PUT is also the recovery path for corrupt JSON.
            if current is not None and current["version"] == 2:
                current["pages"][0]["buttons"] = config["buttons"]
                self._persist(self._validate_config(current))
                return config
            self._persist(config)
        return config

    def replace_pages(self, pages: list[dict[str, Any]]) -> dict[str, Any]:
        config = self._validate_config({"version": 2, "pages": pages})
        with self._lock:
            self._persist(config)
        return config

    @classmethod
    def _validate_config(cls, raw: Any) -> dict[str, Any]:
        if isinstance(raw, dict) and raw.get("version") == 2:
            if set(raw) != {"version", "pages"} or not isinstance(raw["pages"], list) or not 1 <= len(raw["pages"]) <= MAX_PAGES:
                raise DeckConfigError(f"Deck 1–{MAX_PAGES} sayfa içermeli.")
            pages = []
            page_ids = set()
            button_ids = set()
            for page in raw["pages"]:
                if not isinstance(page, dict) or set(page) != {"id", "name", "buttons"}:
                    raise DeckConfigError("Sayfa id, name ve buttons alanlarını içermeli.")
                if not isinstance(page["id"], str) or not _ID_PATTERN.fullmatch(page["id"]) or page["id"] in page_ids:
                    raise DeckConfigError("Sayfa kimlikleri geçerli ve benzersiz olmalı.")
                name = page["name"]
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 24 or any(ord(char) < 32 for char in name):
                    raise DeckConfigError("Sayfa adı 1–24 karakter olmalı.")
                buttons = cls._validate_config({"version": 1, "buttons": page["buttons"]})["buttons"]
                ids = {button["id"] for button in buttons}
                if ids & button_ids:
                    raise DeckConfigError("Tuş kimlikleri bütün sayfalarda benzersiz olmalı.")
                button_ids.update(ids)
                page_ids.add(page["id"])
                pages.append({"id": page["id"], "name": name.strip(), "buttons": buttons})
            return {"version": 2, "pages": pages}
        if not isinstance(raw, dict) or set(raw) != {"version", "buttons"}:
            raise DeckConfigError("Deck ayarı version ve buttons alanlarını içermeli.")
        if isinstance(raw["version"], bool) or raw["version"] != 1:
            raise DeckConfigError("Deck ayar sürümü desteklenmiyor.")
        buttons = raw["buttons"]
        if not isinstance(buttons, list) or len(buttons) > MAX_BUTTONS:
            raise DeckConfigError(f"Deck en fazla {MAX_BUTTONS} tuş içerebilir.")

        normalized: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for button in buttons:
            normalized_button = cls._validate_button(button)
            if normalized_button["id"] in seen_ids:
                raise DeckConfigError("Deck tuş kimlikleri benzersiz olmalı.")
            seen_ids.add(normalized_button["id"])
            normalized.append(normalized_button)
        return {"version": 1, "buttons": normalized}

    @classmethod
    def _validate_button(cls, button: Any) -> dict[str, Any]:
        required = {"id", "name", "icon", "color", "action"}
        if not isinstance(button, dict) or set(button) not in (required, required | {"icon_image"}):
            raise DeckConfigError("Her Deck tuşu id, name, icon, color ve action içermeli.")

        button_id = button["id"]
        name = button["name"]
        icon = button["icon"]
        color = button["color"]
        if not isinstance(button_id, str) or not _ID_PATTERN.fullmatch(button_id):
            raise DeckConfigError("Tuş kimliği yalnız küçük harf, rakam ve tire içerebilir.")
        if (
            not isinstance(name, str)
            or not 1 <= len(name.strip()) <= 40
            or any(ord(char) < 32 for char in name)
        ):
            raise DeckConfigError("Tuş adı 1–40 karakter olmalı.")
        if not isinstance(icon, str) or icon not in SUPPORTED_ICONS:
            raise DeckConfigError("Tuş logosu desteklenmiyor.")
        if not isinstance(color, str) or not _COLOR_PATTERN.fullmatch(color):
            raise DeckConfigError("Tuş rengi #RRGGBB biçiminde olmalı.")
        action = cls._validate_action(button["action"])
        normalized = {
            "id": button_id,
            "name": name.strip(),
            "icon": icon,
            "color": color.upper(),
            "action": action,
        }
        if "icon_image" in button:
            normalized["icon_image"] = cls._validate_icon_image(button["icon_image"])
        return normalized

    @staticmethod
    def _validate_icon_image(value: Any) -> str:
        prefix = "data:image/png;base64,"
        if (
            not isinstance(value, str)
            or not value.startswith(prefix)
            or len(value) > len(prefix) + 4 * ((MAX_ICON_BYTES + 2) // 3)
        ):
            raise DeckConfigError("Özel ikon en fazla 48 KiB PNG olmalı.")
        try:
            raw = base64.b64decode(value[len(prefix):], validate=True)
            if len(raw) > MAX_ICON_BYTES:
                raise ValueError("Icon too large")
            with Image.open(io.BytesIO(raw)) as picture:
                if picture.format != "PNG" or not all(1 <= edge <= MAX_ICON_EDGE for edge in picture.size):
                    raise ValueError("Invalid image format or dimensions")
                if getattr(picture, "n_frames", 1) != 1:
                    raise ValueError("Animated icon")
                picture.verify()
            # PNG checksums alone do not guarantee that IDAT pixels can decode.
            with Image.open(io.BytesIO(raw)) as picture:
                picture.load()
        except (ValueError, OSError, SyntaxError, binascii.Error, Image.DecompressionBombError) as exc:
            raise DeckConfigError("Özel ikon geçerli, hareketsiz ve en fazla 128×128 PNG olmalı.") from exc
        return value

    @classmethod
    def _validate_action(cls, action: Any) -> dict[str, Any]:
        if not isinstance(action, dict) or not isinstance(action.get("type"), str):
            raise DeckConfigError("Tuş eylemi geçersiz.")
        action_type = action["type"]
        if action_type == "multi":
            steps = action.get("steps")
            if set(action) != {"type", "steps"} or not isinstance(steps, list) or not 2 <= len(steps) <= 8:
                raise DeckConfigError("Çoklu aksiyon 2–8 adım içermeli.")
            normalized = []
            total_delay = 0
            for step in steps:
                if not isinstance(step, dict) or step.get("type") == "multi":
                    raise DeckConfigError("İç içe çoklu aksiyon desteklenmiyor.")
                if step.get("type") == "delay":
                    delay = step.get("ms")
                    if set(step) != {"type", "ms"} or isinstance(delay, bool) or not isinstance(delay, int) or not 0 <= delay <= 2000:
                        raise DeckConfigError("Bekleme 0–2000 ms olmalı.")
                    total_delay += delay
                    normalized.append({"type": "delay", "ms": delay})
                else:
                    normalized.append(cls._validate_action(step))
            if total_delay > 5000 or all(step["type"] == "delay" for step in normalized):
                raise DeckConfigError("Toplam bekleme en fazla 5000 ms olmalı ve en az bir eylem bulunmalı.")
            return {"type": "multi", "steps": normalized}
        if action_type == "builtin":
            if set(action) != {"type", "action"}:
                raise DeckConfigError("Yerleşik eylem alanları geçersiz.")
            action_id = action["action"]
            if not isinstance(action_id, str) or action_id not in SystemController.ALLOWED_ACTIONS:
                raise DeckConfigError("Yerleşik eylem izin listesinde değil.")
            return {"type": "builtin", "action": action_id}

        if action_type == "executable":
            if set(action) != {"type", "path"}:
                raise DeckConfigError("Uygulama yolu alanı geçersiz.")
            path = action["path"]
            if not isinstance(path, str) or len(path) > 1024 or any(ord(char) < 32 for char in path):
                raise DeckConfigError("Uygulama yolu geçersiz.")
            windows_path = PureWindowsPath(path)
            if (
                not windows_path.is_absolute()
                or not windows_path.drive
                or windows_path.drive.startswith("\\\\")
                or windows_path.suffix.lower() != ".exe"
            ):
                raise DeckConfigError("Yalnız mutlak yerel .exe dosyası eklenebilir.")
            if windows_path.name.casefold() in BLOCKED_CUSTOM_EXECUTABLES:
                raise DeckConfigError("Komut yorumlayıcısı veya script host özel tuş olarak eklenemez.")
            return {"type": "executable", "path": str(windows_path)}

        if action_type == "url":
            if set(action) != {"type", "url"}:
                raise DeckConfigError("URL eylemi alanları geçersiz.")
            url = action["url"]
            if not isinstance(url, str) or len(url) > 2048 or any(ord(char) < 32 for char in url):
                raise DeckConfigError("URL geçersiz.")
            try:
                parsed = urlsplit(url)
                _ = parsed.port
            except ValueError as exc:
                raise DeckConfigError("URL adresi geçersiz.") from exc
            if (
                parsed.scheme.lower() not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or "\\" in url
            ):
                raise DeckConfigError("Yalnız HTTP veya HTTPS adresi eklenebilir.")
            return {"type": "url", "url": url}

        raise DeckConfigError("Tuş eylem türü desteklenmiyor.")

    def _persist(self, config: dict[str, Any]) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.data_path.with_suffix(self.data_path.suffix + ".tmp")
        temporary_path.write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(self.data_path)
