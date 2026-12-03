from __future__ import annotations

import ctypes
import unittest
from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backend.desktop_services import DesktopError
from backend.windows_desktop import WindowsDesktop, media_timeline


class WindowsDesktopTests(unittest.TestCase):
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
