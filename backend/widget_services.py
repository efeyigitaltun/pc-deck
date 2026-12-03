"""Bounded, opt-in online widget services; no arbitrary URL proxy."""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from difflib import SequenceMatcher
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .windows_desktop import normalize_artwork


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_bytes(url, limit=1_000_000):
    request = Request(url, headers={"User-Agent": "PC-Kontrol-Merkezi/1.0", "Accept": "application/json,image/*"})
    with build_opener(NoRedirect()).open(request, timeout=3) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Dış servis yanıtı çok büyük.")
        return data


def clean_media_text(value):
    text = unicodedata.normalize("NFKC", str(value or "")[:256]).casefold()
    text = re.sub(r"\([^)]*(?:official|video|audio|lyrics|remaster)[^)]*\)|\[[^]]*(?:official|video|audio|lyrics|4k|hd)[^]]*\]", " ", text)
    text = re.sub(r"\s*[-–|]\s*(?:topic|youtube music|youtube)\s*$", "", text)
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def matching_track(title, artist, tracks):
    def artists(value):
        return [clean_media_text(part) for part in re.split(r",|&|\bfeat\.?\s|\bfeaturing\s|\s+and\s+", value, flags=re.IGNORECASE) if clean_media_text(part)]
    input_artists = artists(artist)
    title, artist = clean_media_text(title), clean_media_text(artist)
    if not title or not artist:
        return None
    best, score = None, 0
    for track in tracks[:10]:
        if not isinstance(track, dict):
            continue
        ts = SequenceMatcher(None, title, clean_media_text(track.get("trackName"))).ratio()
        candidate_artists = artists(str(track.get("artistName", "")))
        ars = max((SequenceMatcher(None, left, right).ratio() for left in input_artists for right in candidate_artists), default=0)
        if ts >= .72 and ars >= .65 and ts + ars > score:
            best, score = track, ts + ars
    return best


class MemoryCache:
    def __init__(self, maximum=128):
        self.values = OrderedDict()
        self.lock = threading.Lock()
        self.maximum = maximum

    def resolve(self, key, ttl, load):
        # Single-flight per service prevents repeated lookups from multiple devices.
        with self.lock:
            item = self.values.get(key)
            if item and time.monotonic() - item[0] < ttl:
                self.values.move_to_end(key)
                return item[1]
            value = load()
            self.values[key] = (time.monotonic(), value)
            self.values.move_to_end(key)
            while len(self.values) > self.maximum:
                self.values.popitem(last=False)
            return value


class WidgetServices:
    def __init__(self):
        self.covers = MemoryCache(64)
        self.cities = MemoryCache()
        self.forecasts = MemoryCache()
        self.location = MemoryCache(1)

    def auto_city(self):
        def load():
            result = self.get_json('https://ipwho.is/?fields=success,city,latitude,longitude')
            if not isinstance(result, dict) or result.get('success') is not True:
                raise ValueError('Yaklaşık şehir bulunamadı.')
            latitude, longitude = result.get('latitude'), result.get('longitude')
            if not isinstance(latitude, (float, int)) or not isinstance(longitude, (float, int)) or not math.isfinite(latitude) or not math.isfinite(longitude) or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                raise ValueError('Yaklaşık konum verisi geçersiz.')
            return {'name': str(result.get('city') or 'Yaklaşık konum')[:80], 'latitude': round(latitude, 2), 'longitude': round(longitude, 2), 'source': 'ip', 'approximate': True}
        return self.location.resolve('pc', 21600, load)

    @staticmethod
    def get_json(url):
        return json.loads(fetch_bytes(url))

    def artwork(self, title, artist):
        original_title, original_artist = title, artist
        title, artist = clean_media_text(title), clean_media_text(artist)
        def load():
            empty = {"artwork": "", "artwork_hash": "", "source_url": ""}
            if not title or not artist:
                return empty
            try:
                result = self.get_json("https://itunes.apple.com/search?" + urlencode({"term": f"{title} {artist}", "entity": "song", "limit": 10}))
                if not isinstance(result, dict) or not isinstance(result.get("results", []), list):
                    return empty
                track = matching_track(original_title, original_artist, result.get("results", []))
                if not track:
                    return empty
                url = str(track.get("artworkUrl100", ""))
                parsed = urlsplit(url)
                if parsed.scheme != "https" or not (parsed.hostname or "").endswith(".mzstatic.com") or parsed.port not in (None, 443) or parsed.username:
                    return empty
                url = re.sub(r"100x100[^/]*\.(?:jpg|png)$", "600x600bb.jpg", url)
                artwork = normalize_artwork(fetch_bytes(url, 5 * 1024 * 1024))
                source = str(track.get("trackViewUrl", ""))
                source_parts = urlsplit(source)
                if source_parts.scheme != "https" or source_parts.hostname not in ("music.apple.com", "itunes.apple.com"):
                    source = ""
                if not source:
                    return empty
                return {"artwork": artwork, "artwork_hash": hashlib.sha256(artwork.encode()).hexdigest()[:16] if artwork else "", "source_url": source}
            except (OSError, ValueError, TypeError, KeyError):
                return empty
        return self.covers.resolve((title, artist), 600, load)

    def search_cities(self, name):
        name = name.strip()
        if not 2 <= len(name) <= 80:
            raise ValueError("Şehir adı 2–80 karakter olmalı.")
        def load():
            result = self.get_json("https://geocoding-api.open-meteo.com/v1/search?" + urlencode({"name": name, "count": 5, "language": "tr", "format": "json"}))
            if not isinstance(result, dict) or not isinstance(result.get("results", []), list):
                raise TypeError("Şehir verisi eksik.")
            return {"results": [{key: item.get(key) for key in ("id", "name", "country", "admin1", "latitude", "longitude")} for item in result.get("results", [])[:5] if isinstance(item, dict)]}
        return self.cities.resolve(name.casefold(), 86400, load)

    def weather(self, latitude, longitude):
        if not math.isfinite(latitude) or not math.isfinite(longitude) or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError("Geçersiz koordinat.")
        key = round(latitude, 2), round(longitude, 2)
        def load():
            result = self.get_json("https://api.open-meteo.com/v1/forecast?" + urlencode({"latitude": key[0], "longitude": key[1], "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day", "timezone": "auto", "forecast_days": 1}))
            if not isinstance(result, dict) or not isinstance(result.get("current"), dict):
                raise TypeError("Hava durumu verisi eksik.")
            return {"current": result["current"], "updated_at": time.time(), "source": "Open-Meteo"}
        return self.forecasts.resolve(key, 1200, load)

    @staticmethod
    def system():
        try:
            import psutil
            memory = psutil.virtual_memory()
            return {"available": True, "cpu_percent": psutil.cpu_percent(interval=None), "ram_percent": memory.percent, "ram_used_gb": round(memory.used / 1024**3, 1), "ram_total_gb": round(memory.total / 1024**3, 1)}
        except (ImportError, OSError, RuntimeError):
            return {"available": False, "message": "Sistem istatistikleri kullanılamıyor."}
