from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopFrontendTests(unittest.TestCase):
    def test_desktop_module_behavior(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js required")
        result = subprocess.run([node, str(ROOT / "tests/test_desktop_tools.js")], capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_module_cached_and_android_clipboard_is_explicit(self):
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "frontend/sw.js").read_text(encoding="utf-8")
        bridge = (ROOT / "mobile/src/capacitor-bridge.js").read_text(encoding="utf-8")
        native = (ROOT / "mobile/android/app/src/main/java/com/pcdeck/kontrol/PcDeckNativePlugin.java").read_text(encoding="utf-8")
        self.assertIn('/desktop-tools.js?v=31', html)
        self.assertIn('/desktop-tools.js?v=31', sw)
        self.assertLess(html.index('/desktop-tools.js?v=31'), html.index('/app.js?v=31'))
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
