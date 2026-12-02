from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class V29FeatureTests(unittest.TestCase):
    def test_new_and_edit_icon_pickers_share_behavior_and_jpeg_filter(self):
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        js = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
        for field in ("app-icon-file", "deck-icon-file"):
            self.assertIn(f'id="{field}" type="file" accept="image/png,image/webp,image/jpeg,image/*"', html)
        self.assertEqual(js.count("bindDeckIconPicker({"), 2)
        for field in ("app-icon-preview", "app-icon-reset", "deck-pages", "multi-action-editor", "multi-action-steps"):
            self.assertIn(f'id="{field}"', html)
        self.assertIn('"image/jpeg"', js)

    def test_native_image_picker_uses_open_document_without_broad_storage_permission(self):
        root = ROOT / "mobile/android/app/src/main"
        java = root / "java/com/pcdeck/kontrol"
        picker = (java / "DocumentWebChromeClient.java").read_text(encoding="utf-8")
        activity = (java / "MainActivity.java").read_text(encoding="utf-8")
        manifest = (root / "AndroidManifest.xml").read_text(encoding="utf-8")
        for contract in ("extends BridgeWebChromeClient", "Intent.ACTION_OPEN_DOCUMENT", "Intent.CATEGORY_OPENABLE", "Intent.EXTRA_MIME_TYPES", '"image/jpeg"', "Intent.createChooser", "cancelPending()", "super.onShowFileChooser"):
            self.assertIn(contract, picker)
        self.assertIn("new DocumentWebChromeClient(getBridge())", activity)
        self.assertNotIn("MANAGE_EXTERNAL_STORAGE", manifest)
        self.assertNotIn("READ_MEDIA_IMAGES", manifest)

    def test_activity_destroy_override_keeps_capacitor_public_visibility(self):
        activity = (ROOT / "mobile/android/app/src/main/java/com/pcdeck/kontrol/MainActivity.java").read_text(encoding="utf-8")
        self.assertIn("public void onDestroy()", activity)
        self.assertNotIn("protected void onDestroy()", activity)

    def test_v29_behavior_in_node(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js required for frontend behavior tests")
        result = subprocess.run([node, str(ROOT / "tests/test_v29_features.js")], capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
