from __future__ import annotations

import asyncio
import unittest
from io import BytesIO
from types import SimpleNamespace
from typing import Self

from PIL import Image, ImageDraw

from backend.screen_stream import (
    PROFILES,
    FrameChangeTracker,
    LatestFrameSlot,
    MonitorInfo,
    MonitorUnavailableError,
    ScreenCapture,
    ScreenFrame,
    ScreenStreamError,
    cursor_to_frame_point,
    numpy,
    simplejpeg,
)


class FakeImage:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.thumbnail_size: tuple[int, int] | None = None
        self.saved: dict[str, object] = {}
        self.polygons: list[tuple[object, ...]] = []

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    def thumbnail(self, size: tuple[int, int], resample: object = None) -> None:
        self.thumbnail_size = size
        scale = min(size[0] / self.width, size[1] / self.height, 1)
        self.width = round(self.width * scale)
        self.height = round(self.height * scale)

    def save(self, destination, format: str, **options: object) -> None:
        self.saved = {"format": format, **options}
        destination.write(b"jpeg-frame")


class FakeImageModule:
    Resampling = SimpleNamespace(LANCZOS=1)

    def __init__(self) -> None:
        self.last_image: FakeImage | None = None
        self.last_frombytes: tuple[object, ...] | None = None

    def frombytes(self, mode: str, size: tuple[int, int], data: bytes) -> FakeImage:
        self.last_frombytes = (mode, size, data)
        self.last_image = FakeImage(*size)
        return self.last_image


class FakeImageDraw:
    @staticmethod
    def Draw(image: FakeImage):
        class Drawer:
            def polygon(self, points, *, fill, outline, width):
                image.polygons.append((points, fill, outline, width))

        return Drawer()


class FakeShot:
    def __init__(self, size: tuple[int, int] = (2560, 1440)) -> None:
        self.size = size
        self.rgb = b"rgb-pixels" if size == (2560, 1440) else bytes(size[0] * size[1] * 3)


class FakeMss:
    def __init__(self) -> None:
        self.monitors = [
            {"left": -1920, "top": 0, "width": 4480, "height": 1440},
            {"left": -1920, "top": 0, "width": 1920, "height": 1080},
            {"left": 0, "top": 0, "width": 2560, "height": 1440},
        ]
        self.grabbed: dict[str, int] | None = None
        self.remove_monitor_on_grab = False
        self.shot_size = (2560, 1440)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def grab(self, monitor: dict[str, int]) -> FakeShot:
        self.grabbed = monitor
        if self.remove_monitor_on_grab:
            self.monitors.pop()
            raise OSError("Selected monitor was detached during capture")
        return FakeShot(self.shot_size)


class LatestFrameTests(unittest.IsolatedAsyncioTestCase):
    async def test_latest_slot_replaces_stale_pending_frame(self) -> None:
        slot = LatestFrameSlot()
        self.assertTrue(slot.publish(ScreenFrame(1, b"old", 1.0)))
        self.assertTrue(slot.publish(ScreenFrame(2, b"latest", 2.0)))

        self.assertEqual(await asyncio.wait_for(slot.take(), timeout=0.1), ScreenFrame(2, b"latest", 2.0))
        self.assertEqual(slot.replaced_frames, 1)
        slot.close()
        self.assertIsNone(await asyncio.wait_for(slot.take(), timeout=0.1))

    async def test_latest_slot_close_wakes_waiters_with_capture_error(self) -> None:
        slot = LatestFrameSlot()
        slot.close(ScreenStreamError("capture failed"))
        with self.assertRaisesRegex(ScreenStreamError, "capture failed"):
            await asyncio.wait_for(slot.take(), timeout=0.1)

    def test_frame_change_tracker_skips_idle_frames_and_sends_keepalive(self) -> None:
        tracker = FrameChangeTracker(keepalive_seconds=1.0)
        self.assertTrue(tracker.should_publish(b"frame-a", 0.0))
        self.assertFalse(tracker.should_publish(b"frame-a", 0.5))
        self.assertTrue(tracker.should_publish(b"frame-a", 1.0))
        self.assertTrue(tracker.should_publish(b"frame-b", 1.1))
        self.assertFalse(tracker.should_publish(b"frame-b", 1.2))


class ScreenCaptureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.capture_instance = FakeMss()
        self.image_module = FakeImageModule()
        self.cursor_position: tuple[int, int] | None = None
        self.capture = ScreenCapture(
            mss_factory=lambda: self.capture_instance,
            image_module=self.image_module,
            image_draw_module=FakeImageDraw,
            cursor_position_provider=lambda: self.cursor_position,
            simplejpeg_module=None,
            numpy_module=None,
        )

    def test_monitor_list_excludes_virtual_desktop_and_marks_primary_by_origin(self) -> None:
        self.assertEqual(self.capture.list_monitors(), [
            {
                "id": 1,
                "width": 1920,
                "height": 1080,
                "left": -1920,
                "top": 0,
                "is_primary": False,
            },
            {
                "id": 2,
                "width": 2560,
                "height": 1440,
                "left": 0,
                "top": 0,
                "is_primary": True,
            },
        ])

    def test_get_monitor_rejects_unknown_and_boolean_ids(self) -> None:
        self.assertEqual(self.capture.get_monitor(2)["left"], 0)
        for monitor_id in (0, 3, True, "2"):
            with self.subTest(monitor_id=monitor_id), self.assertRaises(ScreenStreamError):
                self.capture.get_monitor(monitor_id)

    def test_get_monitor_reports_monitor_removed_after_selection(self) -> None:
        self.capture_instance.monitors.pop()

        with self.assertRaises(MonitorUnavailableError):
            self.capture.get_monitor(2)

    def test_capture_reports_monitor_removed_after_selection(self) -> None:
        self.capture_instance.monitors.pop()

        with self.assertRaises(MonitorUnavailableError):
            self.capture.capture_jpeg(2, "balanced")

    def test_detaching_monitor_during_grab_reports_monitor_unavailable(self) -> None:
        self.capture_instance.remove_monitor_on_grab = True

        with self.assertRaises(MonitorUnavailableError):
            self.capture.capture_jpeg(2, "balanced")

    def test_profiles_keep_frame_inside_bounds_and_encode_expected_quality(self) -> None:
        expected = {
            "smooth": ((1280, 720), 30, 60, (1280, 720)),
            "balanced": ((1280, 720), 15, 60, (1280, 720)),
            "text": ((1920, 1080), 15, 75, (1920, 1080)),
            "saver": ((960, 540), 10, 45, (960, 540)),
            "ultra_1080p30": ((3840, 1080), 30, 70, (1920, 1080)),
            "local": ((1920, 1080), 30, 75, (1920, 1080)),
            "remote": ((1280, 720), 15, 55, (1280, 720)),
        }
        self.assertEqual(set(PROFILES), set(expected))

        for name, (bounds, fps, quality, output_size) in expected.items():
            with self.subTest(profile=name):
                frame = self.capture.capture_jpeg(2, name, show_cursor=False)
                self.assertEqual(frame, b"jpeg-frame")
                self.assertEqual(self.image_module.last_frombytes, (
                    "RGB", (2560, 1440), b"rgb-pixels",
                ))
                image = self.image_module.last_image
                self.assertIsNotNone(image)
                if image is None:
                    self.fail("JPEG image was not created.")
                self.assertEqual(image.thumbnail_size, bounds)
                self.assertEqual(image.size, output_size)
                self.assertEqual(image.saved["format"], "JPEG")
                self.assertEqual(image.saved["quality"], quality)
                self.assertEqual(image.saved["subsampling"], 2)
                self.assertFalse(image.saved["optimize"])
                self.assertEqual(PROFILES[name].fps, fps)

    def test_1080p30_profile_preserves_195_to_9_aspect_ratio(self) -> None:
        self.capture_instance.shot_size = (2535, 1170)

        self.capture.capture_jpeg(2, "ultra_1080p30", show_cursor=False)

        image = self.image_module.last_image
        self.assertIsNotNone(image)
        if image is None:
            self.fail("JPEG image was not created.")
        self.assertEqual(image.thumbnail_size, (3840, 1080))
        self.assertEqual(image.size, (2340, 1080))
        self.assertEqual(image.saved["quality"], 70)
        self.assertEqual(image.saved["subsampling"], 2)
        self.assertFalse(image.saved["optimize"])

    def test_capture_rejects_invalid_profile_and_monitor_before_grab(self) -> None:
        with self.assertRaises(ScreenStreamError):
            self.capture.capture_jpeg(1, "ultra")
        with self.assertRaises(ScreenStreamError):
            self.capture.capture_jpeg(9, "balanced")
        self.assertIsNone(self.capture_instance.grabbed)

    def test_cursor_coordinates_map_monitor_offsets_and_output_scaling(self) -> None:
        monitor: MonitorInfo = {
            "id": 2,
            "left": -100,
            "top": -50,
            "width": 400,
            "height": 200,
            "is_primary": False,
        }
        self.assertEqual(cursor_to_frame_point((100, 0), monitor, (200, 100)), (100, 25))
        self.assertIsNone(cursor_to_frame_point((300, 0), monitor, (200, 100)))
        self.assertIsNone(cursor_to_frame_point(None, monitor, (200, 100)))

    def test_cursor_overlay_is_drawn_only_inside_selected_monitor(self) -> None:
        self.cursor_position = (-960, 540)
        self.capture.capture_jpeg(1, "balanced")
        image = self.image_module.last_image
        self.assertIsNotNone(image)
        if image is None:
            self.fail("JPEG image was not created.")
        self.assertEqual(len(image.polygons), 1)

        self.cursor_position = (5000, 5000)
        self.capture.capture_jpeg(1, "balanced")
        image = self.image_module.last_image
        self.assertIsNotNone(image)
        if image is None:
            self.fail("JPEG image was not created.")
        self.assertEqual(image.polygons, [])


class JpegEncoderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.capture_instance = FakeMss()
        self.capture_instance.shot_size = (4, 3)

    def make_capture(self, simplejpeg_module, numpy_module) -> ScreenCapture:
        return ScreenCapture(
            mss_factory=lambda: self.capture_instance,
            image_module=Image,
            image_draw_module=ImageDraw,
            cursor_position_provider=lambda: None,
            simplejpeg_module=simplejpeg_module,
            numpy_module=numpy_module,
        )

    def assert_valid_jpeg(self, jpeg: bytes) -> None:
        with Image.open(BytesIO(jpeg)) as decoded:
            self.assertEqual(decoded.format, "JPEG")
            decoded.verify()

    def test_pillow_fallback_produces_valid_jpeg(self) -> None:
        capture = self.make_capture(simplejpeg_module=None, numpy_module=None)

        jpeg = capture.capture_jpeg(2, "balanced", show_cursor=False)

        self.assert_valid_jpeg(jpeg)

    @unittest.skipIf(simplejpeg is None or numpy is None, "simplejpeg and numpy are optional")
    def test_installed_simplejpeg_produces_valid_jpeg(self) -> None:
        capture = self.make_capture(simplejpeg, numpy)

        jpeg = capture.capture_jpeg(2, "balanced", show_cursor=False)

        self.assert_valid_jpeg(jpeg)

    def test_simplejpeg_path_uses_fast_rgb_420_options_and_produces_valid_jpeg(self) -> None:
        class FakeNumpy:
            @staticmethod
            def asarray(image):
                return image.size

        class FakeSimpleJpeg:
            def __init__(self) -> None:
                self.calls: list[tuple[object, dict[str, object]]] = []

            def encode_jpeg(self, pixels, **options):
                self.calls.append((pixels, options))
                output = BytesIO()
                Image.new("RGB", (4, 3), (20, 40, 60)).save(
                    output, format="JPEG", quality=options["quality"]
                )
                return output.getvalue()

        encoder = FakeSimpleJpeg()
        capture = self.make_capture(encoder, FakeNumpy())

        jpeg = capture.capture_jpeg(2, "balanced", show_cursor=False)

        self.assert_valid_jpeg(jpeg)
        self.assertEqual(encoder.calls, [((4, 3), {
            "quality": 60,
            "colorspace": "RGB",
            "colorsubsampling": "420",
            "fastdct": True,
        })])


if __name__ == "__main__":
    unittest.main()
