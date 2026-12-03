"""Bounded desktop tools and atomic smart-profile preferences."""
from __future__ import annotations

import asyncio
import copy
import json
import re
import threading
import time
from pathlib import Path
from typing import Any

from .paths import data_file_path

MAX_CLIPBOARD_CHARS = 32768


class DesktopError(ValueError):
    """A desktop tool request is invalid or unavailable."""


def validate_clipboard(text: Any) -> str:
    if not isinstance(text, str) or len(text) > MAX_CLIPBOARD_CHARS or "\0" in text:
        raise DesktopError("Pano en fazla 32768 karakterlik, NUL içermeyen metin olmalı.")
    try:
        text.encode("utf-8")
    except UnicodeError as exc:
        raise DesktopError("Pano geçerli Unicode metni içermeli.") from exc
    return text


def validate_audio(volume: Any, muted: Any) -> tuple[int | None, bool | None]:
    if volume is None and muted is None:
        raise DesktopError("Ses seviyesi veya sessiz durumu belirtin.")
    if volume is not None and (type(volume) is not int or not 0 <= volume <= 100):
        raise DesktopError("Ses seviyesi 0–100 arasında tam sayı olmalı.")
    if muted is not None and type(muted) is not bool:
        raise DesktopError("Sessiz durumu boolean olmalı.")
    return volume, muted


class SmartProfileStore:
    def __init__(self, path: Path | None = None):
        self.path = path or data_file_path("smart_profiles.json")
        self._lock = threading.RLock()

    @staticmethod
    def validate(enabled: Any, rules: Any, page_ids: set[str] | None = None) -> dict[str, Any]:
        if type(enabled) is not bool or not isinstance(rules, list) or len(rules) > 32:
            raise DesktopError("Akıllı geçiş durumu ve en fazla 32 kural belirtin.")
        normalized = []
        seen = set()
        for rule in rules:
            if not isinstance(rule, dict) or set(rule) != {"executable", "page_id"}:
                raise DesktopError("Eşleştirme executable ve page_id içermeli.")
            exe, page = rule["executable"], rule["page_id"]
            if not isinstance(exe, str) or not 5 <= len(exe) <= 128 or re.search(r'[\\/:*?"<>|\x00-\x1f]', exe) or not exe.casefold().endswith(".exe"):
                raise DesktopError("Yalnız uygulama dosya adı girin; örnek: Code.exe.")
            exe = exe.casefold()
            if exe != exe.strip() or exe in seen:
                raise DesktopError("Uygulama adları benzersiz olmalı.")
            if not isinstance(page, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", page) or (page_ids is not None and page not in page_ids):
                raise DesktopError("Eşleştirme mevcut bir Deck sayfasını seçmeli.")
            seen.add(exe)
            normalized.append({"executable": exe, "page_id": page})
        return {"enabled": enabled, "rules": normalized}

    def load(self) -> dict[str, Any]:
        with self._lock:
            if not self.path.exists():
                return {"enabled": False, "rules": []}
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict) or set(raw) != {"enabled", "rules"}:
                    raise ValueError("Invalid settings")
                return self.validate(raw["enabled"], raw["rules"])
            except (ValueError, OSError, KeyError) as exc:
                raise DesktopError("Akıllı sayfa ayarları okunamadı; yeniden kaydedebilirsiniz.") from exc

    def replace(self, enabled: Any, rules: Any, page_ids: set[str]) -> dict[str, Any]:
        config = self.validate(enabled, rules, page_ids)
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temp.replace(self.path)
        return config


class DesktopService:
    def __init__(self, provider):
        self.provider = provider
        self._cache = None
        self._cached_at = 0.0
        self._lock = asyncio.Lock()

    async def snapshot(self) -> dict[str, Any]:
        async with self._lock:
            if self._cache is not None and time.monotonic() - self._cached_at < 1:
                return copy.deepcopy(self._cache)
            audio, foreground, media = await asyncio.gather(
                asyncio.to_thread(self.provider.audio_state),
                asyncio.to_thread(self.provider.foreground_executable),
                asyncio.wait_for(self.provider.media_state(), timeout=1.2),
                return_exceptions=True,
            )
            result = {
                "audio": audio if isinstance(audio, dict) else {"available": False, "message": "Ses aygıtına erişilemiyor."},
                "foreground": foreground if isinstance(foreground, str) else "",
                "media": media if isinstance(media, dict) else {"available": False, "message": "Çalan parça bilgisi alınamıyor."},
            }
            self._cache = result
            self._cached_at = time.monotonic()
            return copy.deepcopy(result)

    async def set_audio(self, volume: Any = None, muted: Any = None):
        volume, muted = validate_audio(volume, muted)
        try:
            result = await asyncio.to_thread(self.provider.set_audio, volume, muted)
            self._cache = None
            return result
        except Exception as exc:
            raise DesktopError("Ses aygıtı güncellenemedi.") from exc

    async def read_clipboard(self) -> str:
        try:
            return validate_clipboard(await asyncio.to_thread(self.provider.read_clipboard))
        except DesktopError:
            raise
        except Exception as exc:
            raise DesktopError("PC panosu okunamadı; başka uygulama kullanıyorsa tekrar deneyin.") from exc

    async def write_clipboard(self, text: Any):
        text = validate_clipboard(text)
        try:
            await asyncio.to_thread(self.provider.write_clipboard, text)
        except Exception as exc:
            raise DesktopError("PC panosuna yazılamadı; tekrar deneyin.") from exc
