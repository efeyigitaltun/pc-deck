from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopFrontendTests(unittest.TestCase):
    def test_media_is_a_separate_dashboard_with_unique_controls(self):
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        media = html.split('id="panel-media"', 1)[1].split('id="panel-touchpad"', 1)[0]
        for name in ("media-clock", "media-date", "media-volume-ring", "desktop-media-title", "desktop-volume", "media-active-app", "media-progress", "clipboard-open", "smart-profile-open"):
            self.assertIn(f'id="{name}"', media)
            self.assertEqual(html.count(f'id="{name}"'), 1)
        self.assertIn('id="tab-media"', html)
        self.assertIn('id="deck-media-open"', html)
        js = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
        self.assertIn('!deckPanel.hidden || !document.querySelector("#panel-media").hidden', js)
    def test_desktop_module_behavior(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js required")
        result = subprocess.run([node, str(ROOT / "tests/test_desktop_tools.js")], capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_media_fullscreen_lifecycle(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js required")
        result = subprocess.run([node, str(ROOT / "tests/test_media_fullscreen.js")], capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_module_cached_and_android_clipboard_is_explicit(self):
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "frontend/sw.js").read_text(encoding="utf-8")
        bridge = (ROOT / "mobile/src/capacitor-bridge.js").read_text(encoding="utf-8")
        native = (ROOT / "mobile/android/app/src/main/java/com/pcdeck/kontrol/PcDeckNativePlugin.java").read_text(encoding="utf-8")
        self.assertIn('/desktop-tools.js?v=34', html)
        self.assertIn('/desktop-tools.js?v=34', sw)
        self.assertLess(html.index('/desktop-tools.js?v=34'), html.index('/app.js?v=34'))
        self.assertIn("PcDeckNative.readClipboard()", bridge)
        self.assertIn("PcDeckNative.writeClipboard(options)", bridge)
        self.assertIn("getPrimaryClip()", native)
        self.assertIn("ClipData.newPlainText", native)
        self.assertNotIn("addPrimaryClipChangedListener", native)

    def test_exe_spec_includes_dynamic_winrt_namespaces_and_dlls(self):
        spec = (ROOT / "pc_kontrol.spec").read_text(encoding="utf-8")
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        for namespace in ("winrt.windows.foundation", "winrt.windows.foundation.collections", "winrt.windows.media.control", "winrt.windows.storage.streams"):
            self.assertIn(f'"{namespace}"', spec)
        self.assertIn('collect_dynamic_libs("winrt")', spec)
        self.assertIn("winrt-Windows.Foundation>=3.2,<4", requirements)
