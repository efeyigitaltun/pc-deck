from __future__ import annotations

import base64
import ctypes
import io
import unittest
from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from backend.desktop_services import DesktopError
from backend.windows_desktop import WindowsDesktop, media_timeline, normalize_artwork


class MediaArtworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_thumbnail_failure_preserves_metadata_and_new_track_clears_cover(self):
        import sys
        properties = SimpleNamespace(title="First", artist="Artist", album_title="Album", thumbnail=object())
        session = Mock(source_app_user_model_id="player")
        session.try_get_media_properties_async = AsyncMock(return_value=properties)
        session.get_playback_info.return_value = SimpleNamespace(playback_status=4)
        session.get_timeline_properties.return_value = None
        manager = Mock()
        manager.get_current_session.return_value = session
        module = SimpleNamespace(GlobalSystemMediaTransportControlsSessionManager=SimpleNamespace(request_async=AsyncMock(return_value=manager)))
        provider = WindowsDesktop()
        with patch.dict(sys.modules, {"winrt.windows.media.control": module}), patch.object(provider, "require_windows"), patch("backend.windows_desktop.read_media_artwork", new_callable=AsyncMock) as read:
            read.return_value = "data:image/jpeg;base64,test"
            self.assertTrue((await provider.media_state())["artwork"])
            await provider.media_state()
            self.assertEqual(read.await_count, 1, "same track should reuse the in-memory thumbnail")
            properties.title = "Second"
            read.side_effect = TimeoutError
            state = await provider.media_state()
            self.assertEqual(state["title"], "Second")
            self.assertTrue(state["playing"])
            self.assertEqual(state["artwork"], "")
            manager.get_current_session.return_value = None
            self.assertEqual((await provider.media_state())["artwork"], "")


class WindowsDesktopTests(unittest.TestCase):
    def test_artwork_is_bounded_jpeg_and_invalid_images_are_empty(self):
        from PIL import Image
        raw = io.BytesIO()
        Image.new("RGBA", (1000, 800), (40, 80, 120, 180)).save(raw, "PNG")
        uri = normalize_artwork(raw.getvalue())
        self.assertTrue(uri.startswith("data:image/jpeg;base64,"))
        image = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
        self.assertEqual(image.size, (512, 410))
        self.assertEqual(normalize_artwork(b"invalid"), "")
        self.assertEqual(normalize_artwork(b"x" * (5 * 1024 * 1024 + 1)), "")

    def test_media_timeline_uses_relative_and_bounded_seconds(self):
        timeline = SimpleNamespace(start_time=timedelta(seconds=10), end_time=timedelta(seconds=190), position=timedelta(seconds=70))
        self.assertEqual(media_timeline(timeline), {"position_seconds": 60, "duration_seconds": 180})
        timeline.position = timedelta(seconds=300)
        self.assertEqual(media_timeline(timeline)["position_seconds"], 180)
        timeline.position = timedelta(seconds=-20)
        self.assertEqual(media_timeline(timeline)["position_seconds"], 0)
        timeline.end_time = timedelta(seconds=2)
        self.assertEqual(media_timeline(timeline), {"position_seconds": 0, "duration_seconds": 0})
        self.assertEqual(media_timeline(None), {"position_seconds": 0, "duration_seconds": 0})
    def test_audio_slider_does_not_change_mute_unless_requested(self):
        endpoint = Mock()
        endpoint.GetMasterVolumeLevelScalar.return_value = 0.6
        endpoint.GetMute.return_value = 1

        @contextmanager
        def audio_endpoint():
            yield endpoint

        provider = WindowsDesktop()
        with patch.object(provider, "audio_endpoint", audio_endpoint):
            result = provider.set_audio(60, None)
        endpoint.SetMasterVolumeLevelScalar.assert_called_once_with(0.6, None)
        endpoint.SetMute.assert_not_called()
        self.assertTrue(result["muted"])

    def test_clipboard_memory_ownership_and_cleanup(self):
        for succeeds in (True, False):
            with self.subTest(succeeds=succeeds):
                buffer = ctypes.create_string_buffer(1024)
                kernel = Mock()
                kernel.GlobalAlloc.return_value = 42
                kernel.GlobalLock.return_value = ctypes.addressof(buffer)
                user = Mock()
                user.CreateWindowExW.return_value = 123
                user.OpenClipboard.return_value = True
                user.EmptyClipboard.return_value = True
                user.SetClipboardData.return_value = 42 if succeeds else 0
                provider = WindowsDesktop()
                with patch.object(provider, "_clipboard_api", return_value=(user, kernel)):
                    if succeeds:
                        provider.write_clipboard("text 🎵")
                        kernel.GlobalFree.assert_not_called()
                    else:
                        with self.assertRaises(DesktopError):
                            provider.write_clipboard("text")
                        kernel.GlobalFree.assert_called_once_with(42)
                user.CloseClipboard.assert_called_once()
                user.DestroyWindow.assert_called_once_with(123)

    def test_oversized_clipboard_is_rejected_before_memory_read(self):
        kernel, user = Mock(), Mock()
        user.OpenClipboard.return_value = True
        user.IsClipboardFormatAvailable.return_value = True
        user.GetClipboardData.return_value = 42
        kernel.GlobalSize.return_value = 10_000_000
        provider = WindowsDesktop()
        with patch.object(provider, "_clipboard_api", return_value=(user, kernel)), self.assertRaises(DesktopError):
            provider.read_clipboard()
        kernel.GlobalLock.assert_not_called()
        user.CloseClipboard.assert_called_once()
