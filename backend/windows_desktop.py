"""Windows Core Audio, SMTC, foreground executable and explicit Unicode clipboard."""
from __future__ import annotations

import asyncio
import base64
import ctypes
import io
import math
import ntpath
import sys
import time
from contextlib import contextmanager
from ctypes import wintypes

from .desktop_services import MAX_CLIPBOARD_CHARS, DesktopError


def normalize_artwork(raw):
    """Reduce untrusted media thumbnails to a bounded, metadata-free JPEG."""
    from PIL import Image, UnidentifiedImageError

    if not raw or len(raw) > 5 * 1024 * 1024:
        return ""
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > 16_000_000:
                return ""
            image.thumbnail((512, 512))
            output = io.BytesIO()
            image.convert("RGB").save(output, "JPEG", quality=80)
            data = output.getvalue()
            if len(data) > 256 * 1024:
                return ""
            return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return ""


async def read_media_artwork(thumbnail):
    if thumbnail is None:
        return ""
    from winrt.windows.storage.streams import Buffer, InputStreamOptions

    with await thumbnail.open_read_async() as stream:
        size = stream.size
        if not 0 < size <= 5 * 1024 * 1024:
            return ""
        buffer = await stream.read_async(Buffer(size), size, InputStreamOptions.NONE)
        return await asyncio.to_thread(normalize_artwork, bytes(buffer))


def media_timeline(timeline):
    empty = {"position_seconds": 0, "duration_seconds": 0}
    try:
        duration = (timeline.end_time - timeline.start_time).total_seconds()
        position = (timeline.position - timeline.start_time).total_seconds()
        if not math.isfinite(duration) or not math.isfinite(position) or duration <= 0:
            return empty
        return {"position_seconds": max(0, min(duration, position)), "duration_seconds": duration}
    except (AttributeError, TypeError, ValueError, OverflowError):
        return empty


class WindowsDesktop:
    def __init__(self):
        self._artwork_key = None
        self._artwork_value = ""
        self._artwork_at = 0.0

    @staticmethod
    def require_windows():
        if sys.platform != "win32":
            raise DesktopError("Bu özellik Windows bilgisayarda kullanılabilir.")

    @contextmanager
    def audio_endpoint(self):
        self.require_windows()
        import comtypes
        from pycaw.pycaw import AudioUtilities

        comtypes.CoInitialize()
        try:
            device = AudioUtilities.GetSpeakers()
            if hasattr(device, "EndpointVolume"):
                endpoint = device.EndpointVolume
            else:
                from pycaw.pycaw import IAudioEndpointVolume

                endpoint = ctypes.cast(device.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None), ctypes.POINTER(IAudioEndpointVolume))
            yield endpoint
        finally:
            comtypes.CoUninitialize()

    def audio_state(self):
        with self.audio_endpoint() as endpoint:
            return {"available": True, "volume": round(endpoint.GetMasterVolumeLevelScalar() * 100), "muted": bool(endpoint.GetMute())}

    def set_audio(self, volume, muted):
        with self.audio_endpoint() as endpoint:
            if volume is not None:
                endpoint.SetMasterVolumeLevelScalar(volume / 100, None)
            if muted is not None:
                endpoint.SetMute(int(muted), None)
            return {"available": True, "volume": round(endpoint.GetMasterVolumeLevelScalar() * 100), "muted": bool(endpoint.GetMute())}

    async def media_state(self):
        self.require_windows()
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager,
        )

        manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
        session = manager.get_current_session()
        if session is None:
            self._artwork_key = None
            self._artwork_value = ""
            return {"available": True, "title": "", "artist": "", "playing": False, "artwork": ""}
        properties = await session.try_get_media_properties_async()
        playback = session.get_playback_info()
        try:
            timeline = media_timeline(session.get_timeline_properties())
        except (OSError, RuntimeError, AttributeError):
            timeline = media_timeline(None)
        key = (session.source_app_user_model_id, properties.title, properties.artist, properties.album_title) if properties else None
        if key != self._artwork_key or time.monotonic() - self._artwork_at > 15:
            self._artwork_value = ""
            try:
                self._artwork_value = await asyncio.wait_for(read_media_artwork(properties.thumbnail if properties else None), timeout=0.6)
            except (TimeoutError, OSError, RuntimeError, ValueError, AttributeError):
                pass  # Missing artwork must not hide playback metadata.
            self._artwork_key = key
            self._artwork_at = time.monotonic()
        return {
            "available": True,
            "title": str(properties.title or "")[:256] if properties else "",
            "artist": str(properties.artist or "")[:256] if properties else "",
            "playing": int(playback.playback_status) == 4,
            "artwork": self._artwork_value,
            **timeline,
        }

    def foreground_executable(self):
        self.require_windows()
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        window = user32.GetForegroundWindow()
        if not window:
            return ""
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        process = kernel32.OpenProcess(0x1000, False, pid.value)
        if not process:
            return ""
        try:
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            if not kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
                return ""
            return ntpath.basename(buffer.value).casefold()
        finally:
            kernel32.CloseHandle(process)

    def _clipboard_api(self):
        self.require_windows()
        user = ctypes.WinDLL("user32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        user.OpenClipboard.argtypes = [wintypes.HWND]
        user.OpenClipboard.restype = wintypes.BOOL
        user.GetClipboardData.argtypes = [wintypes.UINT]
        user.GetClipboardData.restype = wintypes.HANDLE
        user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user.SetClipboardData.restype = wintypes.HANDLE
        user.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
        user.CreateWindowExW.restype = wintypes.HWND
        user.DestroyWindow.argtypes = [wintypes.HWND]
        kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel.GlobalAlloc.restype = wintypes.HGLOBAL
        for name in ("GlobalLock", "GlobalSize", "GlobalUnlock", "GlobalFree"):
            getattr(kernel, name).argtypes = [wintypes.HGLOBAL]
        kernel.GlobalLock.restype = ctypes.c_void_p
        kernel.GlobalSize.restype = ctypes.c_size_t
        kernel.GlobalFree.restype = wintypes.HGLOBAL
        return user, kernel

    @staticmethod
    def _open_clipboard(user, owner=None):
        for _ in range(5):
            if user.OpenClipboard(owner):
                return
            time.sleep(0.03)
        raise DesktopError("Pano başka bir uygulama tarafından kullanılıyor.")

    def read_clipboard(self):
        user, kernel = self._clipboard_api()
        self._open_clipboard(user)
        try:
            if not user.IsClipboardFormatAvailable(13):
                return ""
            handle = user.GetClipboardData(13)
            if not handle:
                raise DesktopError("Pano metni alınamadı.")
            size = kernel.GlobalSize(handle)
            if size > (MAX_CLIPBOARD_CHARS * 2 + 1) * 2:
                raise DesktopError("Pano metni çok uzun.")
            pointer = kernel.GlobalLock(handle)
            if not pointer:
                raise DesktopError("Pano kilitlenemedi.")
            try:
                return ctypes.wstring_at(pointer, size // 2).split("\0", 1)[0]
            finally:
                kernel.GlobalUnlock(handle)
        finally:
            user.CloseClipboard()

    def write_clipboard(self, text):
        user, kernel = self._clipboard_api()
        raw = (text + "\0").encode("utf-16-le")
        handle = kernel.GlobalAlloc(0x0002, len(raw))
        if not handle:
            raise DesktopError("Pano belleği ayrılamadı.")
        owner = None
        transferred = False
        try:
            pointer = kernel.GlobalLock(handle)
            if not pointer:
                raise DesktopError("Pano belleği kilitlenemedi.")
            try:
                ctypes.memmove(pointer, raw, len(raw))
            finally:
                kernel.GlobalUnlock(handle)
            owner = user.CreateWindowExW(0, "STATIC", "PC Deck Clipboard", 0, 0, 0, 0, 0, wintypes.HWND(-3), None, None, None)
            if not owner:
                raise DesktopError("Pano sahibi oluşturulamadı.")
            self._open_clipboard(user, owner)
            try:
                if not user.EmptyClipboard() or not user.SetClipboardData(13, handle):
                    raise DesktopError("Pano güncellenemedi.")
                transferred = True  # Windows owns HGLOBAL from this point onward.
            finally:
                user.CloseClipboard()
        finally:
            if not transferred:
                kernel.GlobalFree(handle)
            if owner:
                user.DestroyWindow(owner)
