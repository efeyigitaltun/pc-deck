"""Screen capture and JPEG encoding for the authenticated screen channel."""

from __future__ import annotations

import asyncio
import ctypes
import hashlib
import os
from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from io import BytesIO
from typing import Any, TypedDict

try:
    simplejpeg = import_module("simplejpeg")
    numpy = import_module("numpy")
except (ImportError, OSError):
    simplejpeg = None
    numpy = None


class MonitorInfo(TypedDict):
    id: int
    width: int
    height: int
    left: int
    top: int
    is_primary: bool


@dataclass(frozen=True)
class ScreenProfile:
    max_width: int
    max_height: int
    fps: int
    jpeg_quality: int


PROFILES: dict[str, ScreenProfile] = {
    "smooth": ScreenProfile(max_width=1280, max_height=720, fps=30, jpeg_quality=60),
    "balanced": ScreenProfile(max_width=1280, max_height=720, fps=15, jpeg_quality=60),
    "text": ScreenProfile(max_width=1920, max_height=1080, fps=15, jpeg_quality=75),
    "ultra_1080p30": ScreenProfile(max_width=3840, max_height=1080, fps=30, jpeg_quality=70),
    "local": ScreenProfile(max_width=1920, max_height=1080, fps=30, jpeg_quality=75),
    "remote": ScreenProfile(max_width=1280, max_height=720, fps=15, jpeg_quality=55),
    "saver": ScreenProfile(max_width=960, max_height=540, fps=10, jpeg_quality=45),
}


class ScreenStreamError(ValueError):
    """An invalid monitor/profile or an unavailable screen-capture API."""


class MonitorUnavailableError(ScreenStreamError):
    """The selected monitor is no longer part of the active desktop."""


@dataclass(frozen=True)
class ScreenFrame:
    frame_id: int
    jpeg: bytes
    captured_at: float


class LatestFrameSlot:
    """A one-item async slot that always keeps the newest pending screen frame."""

    def __init__(self) -> None:
        self._ready = asyncio.Event()
        self._frame: ScreenFrame | None = None
        self._closed = False
        self._error: BaseException | None = None
        self.replaced_frames = 0

    def publish(self, frame: ScreenFrame) -> bool:
        if self._closed:
            return False
        if self._frame is not None:
            self.replaced_frames += 1
        self._frame = frame
        self._ready.set()
        return True

    def close(self, error: BaseException | None = None) -> None:
        self._frame = None
        self._error = error
        self._closed = True
        self._ready.set()

    async def take(self) -> ScreenFrame | None:
        await self._ready.wait()
        if self._closed:
            if self._error is not None:
                raise self._error
            return None
        frame = self._frame
        self._frame = None
        self._ready.clear()
        return frame


class FrameChangeTracker:
    """Suppress identical encoded frames, with a bounded keep-alive interval."""

    def __init__(self, keepalive_seconds: float = 1.0) -> None:
        if keepalive_seconds <= 0:
            raise ValueError("Keep-alive interval must be positive.")
        self.keepalive_seconds = keepalive_seconds
        self._last_digest: bytes | None = None
        self._last_publish_at: float | None = None

    def should_publish(self, jpeg: bytes, now: float) -> bool:
        digest = hashlib.blake2b(jpeg, digest_size=8).digest()
        changed = digest != self._last_digest
        keepalive_due = (
            self._last_publish_at is None
            or now - self._last_publish_at >= self.keepalive_seconds
        )
        if not changed and not keepalive_due:
            return False
        self._last_digest = digest
        self._last_publish_at = now
        return True


def windows_cursor_position() -> tuple[int, int] | None:
    """Read the visible cursor's desktop coordinates without failing off Windows."""
    if os.name != "nt":
        return None

    class Point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    class CursorInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.c_uint),
            ("flags", ctypes.c_uint),
            ("hCursor", ctypes.c_void_p),
            ("ptScreenPos", Point),
        ]

    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        get_cursor_info = user32.GetCursorInfo
        get_cursor_info.argtypes = [ctypes.POINTER(CursorInfo)]
        get_cursor_info.restype = ctypes.c_bool
        info = CursorInfo()
        info.cbSize = ctypes.sizeof(CursorInfo)
        if not get_cursor_info(ctypes.byref(info)) or not info.flags & 0x1:
            return None
        return int(info.ptScreenPos.x), int(info.ptScreenPos.y)
    except (AttributeError, OSError, TypeError, ValueError):
        return None


def cursor_to_frame_point(
    position: tuple[int, int] | None,
    monitor: MonitorInfo,
    output_size: tuple[int, int],
) -> tuple[int, int] | None:
    """Map desktop coordinates to resized-frame pixels, accounting for offsets."""
    if position is None or not isinstance(position, tuple) or len(position) != 2:
        return None
    if any(isinstance(value, bool) or not isinstance(value, int) for value in position):
        return None
    try:
        left, top = monitor["left"], monitor["top"]
        width, height = monitor["width"], monitor["height"]
        output_width, output_height = output_size
    except (KeyError, TypeError, ValueError):
        return None
    dimensions = (left, top, width, height, output_width, output_height)
    if any(isinstance(value, bool) or not isinstance(value, int) for value in dimensions):
        return None
    if width <= 0 or height <= 0 or output_width <= 0 or output_height <= 0:
        return None
    cursor_x, cursor_y = position
    if not (left <= cursor_x < left + width and top <= cursor_y < top + height):
        return None
    x = min(output_width - 1, (cursor_x - left) * output_width // width)
    y = min(output_height - 1, (cursor_y - top) * output_height // height)
    return x, y


class ScreenCapture:
    """Creates short-lived MSS captures so worker threads share no MSS handle."""

    def __init__(
        self,
        *,
        mss_factory: Callable[[], Any] | None = None,
        image_module: Any | None = None,
        image_draw_module: Any | None = None,
        cursor_position_provider: Callable[[], tuple[int, int] | None] | None = None,
        simplejpeg_module: Any | None = simplejpeg,
        numpy_module: Any | None = numpy,
    ) -> None:
        self._mss_factory = mss_factory
        self._image_module = image_module
        self._image_draw_module = image_draw_module
        self._cursor_position_provider = cursor_position_provider or windows_cursor_position
        self._simplejpeg_module = simplejpeg_module
        self._numpy_module = numpy_module

    def _open_capture(self):
        factory = self._mss_factory
        if factory is None:
            try:
                mss_module = import_module("mss")
            except ImportError as exc:
                raise ScreenStreamError("Ekran yakalama için mss paketi kurulu değil.") from exc
            factory = mss_module.mss
        try:
            return factory()
        except Exception as exc:
            raise ScreenStreamError("Windows ekran yakalama başlatılamadı.") from exc

    def _image_api(self):
        if self._image_module is not None:
            return self._image_module
        try:
            from PIL import Image
        except ImportError as exc:
            raise ScreenStreamError("JPEG sıkıştırma için Pillow paketi kurulu değil.") from exc
        return Image

    @staticmethod
    def _monitor_info(monitor_id: int, monitor: dict[str, Any]) -> MonitorInfo:
        try:
            left = int(monitor["left"])
            top = int(monitor["top"])
            width = int(monitor["width"])
            height = int(monitor["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ScreenStreamError("Windows monitör bilgisi geçersiz.") from exc
        if width <= 0 or height <= 0:
            raise ScreenStreamError("Monitör çözünürlüğü geçersiz.")
        contains_primary_origin = left <= 0 < left + width and top <= 0 < top + height
        return {
            "id": monitor_id,
            "width": width,
            "height": height,
            "left": left,
            "top": top,
            "is_primary": contains_primary_origin,
        }

    def list_monitors(self) -> list[MonitorInfo]:
        try:
            with self._open_capture() as capture:
                monitors = capture.monitors
                return [
                    self._monitor_info(monitor_id, monitor)
                    for monitor_id, monitor in enumerate(monitors[1:], start=1)
                ]
        except ScreenStreamError:
            raise
        except Exception as exc:
            raise ScreenStreamError("Aktif monitörler okunamadı.") from exc

    def get_monitor(self, monitor_id: object) -> MonitorInfo:
        if isinstance(monitor_id, bool) or not isinstance(monitor_id, int) or monitor_id < 1:
            raise ScreenStreamError("Monitör kimliği geçersiz.")
        for monitor in self.list_monitors():
            if monitor["id"] == monitor_id:
                return monitor
        raise MonitorUnavailableError("Seçilen monitör artık etkin değil.")

    def _image_draw_api(self):
        if self._image_draw_module is not None:
            return self._image_draw_module
        try:
            return import_module("PIL.ImageDraw")
        except ImportError as exc:
            raise ScreenStreamError("İmleç bindirmesi için Pillow ImageDraw kullanılamıyor.") from exc

    def capture_jpeg(self, monitor_id: int, profile: str, show_cursor: bool = True) -> bytes:
        selected_profile = PROFILES.get(profile) if isinstance(profile, str) else None
        if selected_profile is None:
            raise ScreenStreamError("Ekran kalite profili geçersiz.")
        if isinstance(monitor_id, bool) or not isinstance(monitor_id, int) or monitor_id < 1:
            raise ScreenStreamError("Monitör kimliği geçersiz.")
        if not isinstance(show_cursor, bool):
            raise ScreenStreamError("İmleç tercihi geçersiz.")

        try:
            with self._open_capture() as capture:
                monitors = capture.monitors
                if monitor_id >= len(monitors):
                    raise MonitorUnavailableError("Seçilen monitör artık etkin değil.")
                monitor = monitors[monitor_id]
                monitor_info = self._monitor_info(monitor_id, monitor)
                shot = capture.grab(monitor)
            width, height = shot.size
            if width <= 0 or height <= 0:
                raise ScreenStreamError("Ekran görüntüsü boş.")
            image_api = self._image_api()
            image = image_api.frombytes("RGB", (width, height), shot.rgb)
            image.thumbnail(
                (selected_profile.max_width, selected_profile.max_height),
                image_api.Resampling.LANCZOS,
            )
            if show_cursor:
                cursor = self._cursor_position_provider()
                point = cursor_to_frame_point(cursor, monitor_info, image.size)
                if point is not None:
                    x, y = point
                    points = [
                        (x, y), (x, y + 18), (x + 5, y + 13),
                        (x + 9, y + 21), (x + 12, y + 19),
                        (x + 8, y + 12), (x + 15, y + 12),
                    ]
                    draw = self._image_draw_api().Draw(image)
                    draw.polygon(points, fill="white", outline="black", width=2)
            if self._simplejpeg_module is not None and self._numpy_module is not None:
                return self._simplejpeg_module.encode_jpeg(
                    self._numpy_module.asarray(image),
                    quality=selected_profile.jpeg_quality,
                    colorspace="RGB",
                    colorsubsampling="420",
                    fastdct=True,
                )
            output = BytesIO()
            image.save(
                output,
                format="JPEG",
                quality=selected_profile.jpeg_quality,
                subsampling=2,
                optimize=False,
            )
            return output.getvalue()
        except ScreenStreamError:
            raise
        except Exception as exc:
            try:
                monitor_still_active = any(
                    monitor["id"] == monitor_id for monitor in self.list_monitors()
                )
            except ScreenStreamError:
                monitor_still_active = True
            if not monitor_still_active:
                raise MonitorUnavailableError("Seçilen monitör artık etkin değil.") from exc
            raise ScreenStreamError("Ekran görüntüsü yakalanamadı veya JPEG'e çevrilemedi.") from exc
