from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ElementCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        self.text.append(data)


class FrontendContractTests(unittest.TestCase):
    def test_deck_customization_and_screen_timeouts_behavior(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for Deck interaction tests")
        result = subprocess.run(
            [node, str(ROOT / "tests" / "test_deck_interactions.js")],
            capture_output=True, text=True, timeout=10, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_custom_icons_reorder_and_profile_controls_are_available(self) -> None:
        for element_id in (
            "deck-icon-editor", "deck-icon-file", "deck-icon-preview", "deck-icon-reset",
            "deck-icon-save", "deck-button-delete", "deck-export", "deck-import",
            "deck-move-before", "deck-move-after",
        ):
            self.assertIn(f'id="{element_id}"', self.html)
        for event in ("pointerdown", "pointermove", "pointerup", "pointercancel", "lostpointercapture"):
            self.assertIn(f'deckGrid.addEventListener("{event}"', self.js)
        self.assertIn("touch-action: none", self.css.split(".deck-grid.is-editing .deck-key {", 1)[1].split("}", 1)[0])
        self.assertIn('canvas.toDataURL("image/png")', self.js)
        self.assertNotIn("localStorage.setItem", self.js.split("async function resizeDeckIcon(", 1)[1].split("document.addEventListener", 1)[0])

    def test_screen_apis_have_topology_timeout_and_visible_errors(self) -> None:
        self.assertIn("const SCREEN_API_TIMEOUT_MS = 15000", self.js)
        for start in (
            "async function refreshVirtualDisplayStatus()",
            "async function refreshScreenMonitors(",
            'virtualDisplayToggle.addEventListener("click"',
        ):
            body = self.js.split(start, 1)[1].split("\n}", 1)[0]
            self.assertIn("}, SCREEN_API_TIMEOUT_MS)", body)
            self.assertNotIn("navigator.onLine", body)
        self.assertIn("Windows ekran yanıtı zaman aşımına uğradı", self.js)

    def test_android_profile_export_uses_system_document_picker(self) -> None:
        bridge = (ROOT / "mobile/src/capacitor-bridge.js").read_text(encoding="utf-8")
        plugin = (ROOT / "mobile/android/app/src/main/java/com/pcdeck/kontrol/PcDeckNativePlugin.java").read_text(encoding="utf-8")
        self.assertIn("PcDeckBridge.saveDeckProfile", self.js)
        self.assertIn("saveDeckProfile: (options) => PcDeckNative.saveDeckProfile(options)", bridge)
        self.assertIn("Intent.ACTION_CREATE_DOCUMENT", plugin)
        self.assertIn("@ActivityCallback", plugin)
        self.assertIn('openOutputStream(uri, "wt")', plugin)

    @classmethod
    def setUpClass(cls) -> None:
        cls.html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "style.css").read_text(encoding="utf-8")
        cls.service_worker = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
        cls.deck_config = json.loads((ROOT / "backend" / "deck_config.json").read_text(encoding="utf-8"))
        cls.parser = ElementCollector()
        cls.parser.feed(cls.html)

    def test_default_deck_has_all_requested_buttons(self) -> None:
        button_ids = [button["id"] for button in self.deck_config["buttons"]]

        self.assertGreaterEqual(len(button_ids), 10)
        self.assertEqual(button_ids[:10], [
            "discord", "steam", "epic", "spotify", "youtube", "opera",
            "volume-down", "volume-up", "mute", "play-pause",
        ])

    def test_deck_brand_logos_are_local_valid_svg_assets(self) -> None:
        icon_names = (
            "discord", "steam", "epicgames", "operagx", "spotify", "youtube",
            "twitch", "obsstudio", "whatsapp", "vscode",
        )
        for icon_name in icon_names:
            with self.subTest(icon=icon_name):
                asset_path = ROOT / "frontend" / "assets" / "icons" / f"{icon_name}.svg"
                svg = asset_path.read_text(encoding="utf-8")
                self.assertIn("<svg", svg)
                self.assertRegex(svg, r'viewBox="[^"]+"')
                self.assertIn(f"/assets/icons/{icon_name}.svg", self.js)
                self.assertIn(f"/assets/icons/{icon_name}.svg", self.service_worker)

    def test_timer_ui_has_both_modes_and_warning(self) -> None:
        modes = {
            attrs.get("data-mode")
            for _tag, attrs in self.parser.elements
            if attrs.get("data-mode")
        }
        text = " ".join(self.parser.text).casefold()

        self.assertEqual(modes, {"normal", "forced"})
        self.assertIn("kaydedilmemiş", text)
        self.assertIn("başka bekleyen kapatma", text)
        self.assertIn("basılı tut", text)

    def test_floating_capsule_is_global_and_has_timer_controls(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        controls = {
            attrs.get("data-timer-action")
            for _tag, attrs in self.parser.elements
            if attrs.get("data-timer-action")
        }

        self.assertIn("timer-pill", ids)
        self.assertGreater(self.html.index('id="timer-pill"'), self.html.index("</main>"))
        self.assertIn("extend", controls)
        self.assertIn("cancel", controls)
        self.assertIn("timerStateVersion", self.js)

    def test_frontend_uses_snapshot_version_and_request_protocol(self) -> None:
        for message_type in ("deck_action", "timer_start", "timer_extend", "timer_cancel", "shutdown_now"):
            with self.subTest(message_type=message_type):
                self.assertIn(f'"{message_type}"', self.js)
        self.assertIn("request_id", self.js)
        self.assertIn("state_version", self.js)
        self.assertIn("incomingVersion < state.timerStateVersion", self.js)

    def test_action_delegation_and_assets_are_versioned(self) -> None:
        self.assertIn('document.addEventListener("click"', self.js)
        self.assertIn('type: "deck_action"', self.js)
        self.assertIn("button_id", self.js)
        self.assertIn('href="/style.css?v=39"', self.html)
        self.assertIn('src="/app.js?v=39"', self.html)
        self.assertIn("pc-kontrol-shell-v39", self.service_worker)
        self.assertIn('navigator.serviceWorker.register("/sw.js?v=39")', self.js)
        self.assertNotIn("<</div>p class=", self.html)

    def test_email_settings_mobile_and_v27_contract(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        for element_id in (
            "email-settings-open", "email-settings-dialog", "email-settings-form",
            "email-provider", "email-smtp-host", "email-smtp-port", "email-smtp-enabled",
            "email-smtp-username", "email-smtp-password", "email-recipient",
            "email-settings-test",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(element_id, ids)
        self.assertIn("Gmail", self.html)
        self.assertIn("Outlook / Hotmail", self.html)
        self.assertIn("Yandex", self.html)
        self.assertIn("Özel SMTP", self.html)
        self.assertIn("smtp.gmail.com", self.js)
        self.assertIn("smtp-mail.outlook.com", self.js)
        self.assertIn("smtp.yandex.com", self.js)
        self.assertIn("smtp_port: 465", self.js)
        self.assertIn('"/api/settings/email"', self.js)
        self.assertIn('"/api/settings/email/test"', self.js)
        self.assertIn("authHeaders(true)", self.js)

        self.assertIn("e-posta ayarları kaydedildi", self.js.casefold())
        self.assertIn('href="/style.css?v=39"', self.html)
        self.assertIn('src="/app.js?v=39"', self.html)
        self.assertIn('navigator.serviceWorker.register("/sw.js?v=39")', self.js)
        self.assertIn("pc-kontrol-shell-v39", self.service_worker)

    def test_email_pairing_and_bounded_profile_recovery_contract(self) -> None:
        self.assertIn('id="email-code-send"', self.html)
        self.assertIn('id="email-code-send" class="email-code-button" type="button">Kodu E-postama Gönder</button>', self.html)
        self.assertIn('</form>\n        <button id="email-code-send"', self.html)
        email_button = next(attrs for tag, attrs in self.parser.elements if attrs.get("id") == "email-code-send")
        self.assertNotIn("hidden", email_button)
        self.assertNotEqual(email_button.get("tabindex"), "-1")
        self.assertIn("emailCodeSendButton.hidden = false", self.js)
        self.assertNotIn("emailCodeSendButton.hidden = true", self.js)
        self.assertIn("6 haneli kod e-postanıza gönderildi.", self.js)
        self.assertIn('id="pairing-cancel-button"', self.html)
        self.assertIn('id="connection-cancel-button"', self.html)
        self.assertIn('id="alternate-profile-button"', self.html)
        self.assertIn('"/api/auth/email-status"', self.js)
        self.assertIn('"/api/auth/send-code-email"', self.js)
        self.assertIn('response.status === 429', self.js)
        send_email = self.js.split("async function sendPairingCodeEmail() {", 1)[1].split("\n}", 1)[0]
        self.assertIn('apiUrl("/api/auth/send-code-email", baseUrl)', send_email)
        self.assertIn('method: "POST"', send_email)
        self.assertNotIn("state.emailConfigured", send_email)
        self.assertIn("PC'de e-posta ayarı etkin değil.", send_email)
        self.assertIn("Sunucuya ulaşılamadı, Tailscale'i kontrol edin.", send_email)
        email_target = self.js.split("function emailTargetBaseUrl() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("remotePcAddress.value.trim()", email_target)
        self.assertIn("pcAddress.value.trim()", email_target)
        self.assertNotIn("readConnectionProfile", email_target)
        self.assertIn("function sendPairingCodeEmail()", self.js)
        self.assertIn("const FETCH_TIMEOUT_MS = 3500", self.js)
        self.assertIn("const WEBSOCKET_CONNECT_TIMEOUT_MS = 4000", self.js)
        self.assertIn("const controller = new AbortController()", self.js)
        self.assertIn("function abortPendingFetches()", self.js)
        self.assertIn("controller.abort()", self.js)
        self.assertIn('window.addEventListener("online", resumeSavedProfileOnNetworkChange)', self.js)
        self.assertIn("resumeSavedProfileOnNetworkChange();", self.js)
        self.assertIn("state.connectionMode = readLastConnectionMode()", self.js)
        self.assertIn("const savedProfile = readConnectionProfile(mode)", self.js)
        self.assertIn("function cancelProfileNetworkWork()", self.js)
        self.assertIn("window.clearTimeout(state.reconnectTimer)", self.js)
        self.assertIn('socket.close(4001, "Control connection timed out")', self.js)
        self.assertIn('socket.close(4001, "Screen connection timed out")', self.js)
        self.assertIn('fetchWithTimeout(apiUrl("/api/pair", baseUrl)', self.js)
        self.assertIn('fetchWithTimeout(apiUrl("/api/unpair", baseUrl)', self.js)
        self.assertIn("Uzaktan Bağlan (Tailscale) ile Dene", self.js)

    def test_dynamic_deck_has_logo_only_keys_and_edit_power_dialogs(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        text = " ".join(self.parser.text).casefold()

        self.assertIn("deck-grid", ids)
        self.assertIn("power-sheet", ids)
        self.assertIn("app-editor", ids)
        self.assertIn("power-open", ids)
        self.assertIn("deck-edit-toggle", ids)
        self.assertIn("twitch", text)
        self.assertIn("obs", text)
        self.assertIn("vscode", self.js)
        for logo in ("discord", "steam", "epic", "spotify", "youtube", "opera", "whatsapp"):
            with self.subTest(logo=logo):
                self.assertIn(f"{logo}:", self.js)
        self.assertIn('register("/sw.js?v=39")', self.js)

    def test_touchpad_controls_route_fixed_input_protocol(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        actions = {
            attrs.get("data-window-action")
            for _tag, attrs in self.parser.elements
            if attrs.get("data-window-action")
        }

        for element_id in (
            "touch-surface", "sensitivity-control", "drag-lock", "keyboard-toggle",
            "keyboard-input", "touch-left-click", "touch-right-click", "window-toolbar",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(element_id, ids)
        self.assertEqual(actions, {
            "alt_tab", "minimize", "maximize", "close", "snap_left", "snap_right",
            "move_monitor_next",
        })
        for message_type in (
            "mouse_move", "mouse_button", "mouse_scroll", "key_text", "key_special", "window_action",
        ):
            with self.subTest(message_type=message_type):
                self.assertIn(f'type: "{message_type}"', self.js)
        self.assertRegex(self.css, r"\.touch-surface\s*\{[^}]*touch-action:\s*none")
        scroll_sender = self.js.split("function sendTouchScroll(dx, dy) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("state.gesture.moved = true", scroll_sender)
        pointer_move = self.js.split("function touchpadPointerMove(event) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("gesture.travelDistance += Math.hypot(scrollX, scrollY)", pointer_move)
        self.assertIn("gesture.travelDistance > 6", pointer_move)
        disconnect_reset = self.js.split("function resetInputUiAfterDisconnect() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("state.keyboardComposing = false", disconnect_reset)
        self.assertIn('register("/sw.js?v=39")', self.js)

    def test_live_screen_uses_authenticated_separate_binary_channel(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        for element_id in (
            "screen-monitor-select", "screen-monitor-refresh", "virtual-display-toggle",
            "virtual-display-label", "screen-profile-select",
            "screen-control-toggle", "screen-zoom-reset", "screen-fps", "screen-viewport",
            "screen-image", "screen-placeholder", "screen-status", "screen-fullscreen-toggle",
            "screen-fullscreen-exit", "screen-fullscreen-control-toggle", "screen-fullscreen-zoom-reset",
            "screen-canvas", "screen-cursor-toggle", "screen-side-mode", "screen-latency",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(element_id, ids)
        self.assertIn('const SCREEN_PROTOCOL = "pc-screen.v1"', self.js)
        self.assertIn("/ws/screen", self.js)
        self.assertIn("auth.${token}", self.js)
        self.assertIn("/api/monitors", self.js)
        self.assertIn("function startScreenStream()", self.js)
        self.assertIn("function stopScreenStream()", self.js)
        self.assertIn('type: "screen_click"', self.js)
        self.assertIn("function screenPointToRatio(clientX, clientY)", self.js)
        self.assertIn("function screenPointerDown(event)", self.js)
        self.assertIn("function screenPointerMove(event)", self.js)
        coordinate_mapping = self.js.split("function screenPointToRatio(clientX, clientY) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("activeElement.getBoundingClientRect()", coordinate_mapping)
        self.assertIn("state.screenZoom", coordinate_mapping)
        self.assertIn('state.screenFitMode === "contain"', coordinate_mapping)
        self.assertIn("(activeBounds.width - imageWidth) / 2", coordinate_mapping)
        self.assertIn("localX / imageWidth * naturalWidth", coordinate_mapping)
        self.assertIn("naturalWidth - 1", coordinate_mapping)
        self.assertIn("setScreenControlEnabled(false)", self.js)
        self.assertIn('document.addEventListener("visibilitychange"', self.js)
        self.assertIn('if (selectedTab.dataset.tab !== "live") {', self.js)
        self.assertIn("stopScreenStream();", self.js)
        self.assertRegex(self.css, r"\.screen-viewport\s*\{[^}]*touch-action:\s*none")
        self.assertIn(".screen-canvas, .screen-image", self.css)
        self.assertIn("object-fit: fill", self.css)
        self.assertIn('.screen-viewport[data-fit="contain"] .screen-image', self.css)
        self.assertIn('id="virtual-display-toggle"', self.html)
        self.assertIn('id="virtual-display-label"', self.html)
        self.assertIn('fetchWithTimeout(apiUrl("/api/virtual-display", baseUrl)', self.js)
        self.assertIn('JSON.stringify({ enabled })', self.js)
        self.assertIn("function renderVirtualDisplayStatus(status)", self.js)
        self.assertIn(".screen-virtual-display-button", self.css)
        self.assertIn('register("/sw.js?v=39")', self.js)
        self.assertIn("pc-kontrol-shell-v39", self.service_worker)
        self.assertIn('"/style.css?v=39"', self.service_worker)
        self.assertIn('"/app.js?v=39"', self.service_worker)

    def test_virtual_display_open_routes_to_added_monitor_and_close_waits_for_primary(self) -> None:
        self.assertIn('"3. Ekranı Kapat" : "3. Ekranı Aç"', self.js)
        self.assertIn("result.new_monitor_id", self.js)
        self.assertIn("preferredMonitorId: enabled ? result.new_monitor_id", self.js)
        self.assertIn("async function waitForScreenReady(timeoutMs = 5000)", self.js)
        self.assertIn("await waitForScreenReady()", self.js)
        toggle = self.js.split('virtualDisplayToggle.addEventListener("click", async () => {', 1)[1]
        toggle = toggle.split('\nscreenMonitorSelect.addEventListener("change"', 1)[0]
        self.assertLess(toggle.index("await switchScreenMonitor(primaryMonitorId, shouldResumeScreen)"),
                        toggle.index('fetchWithTimeout(apiUrl("/api/virtual-display", baseUrl)'))
        self.assertIn("VIRTUAL_MONITOR_ENUMERATION_TIMEOUT = 3.0", (ROOT / "backend" / "main.py").read_text(encoding="utf-8"))
        self.assertIn("VIRTUAL_MONITOR_POLL_INTERVAL = 0.25", (ROOT / "backend" / "main.py").read_text(encoding="utf-8"))

    def test_device_name_is_sent_during_pairing_and_websocket_connects(self) -> None:
        self.assertIn('const DEVICE_NAME_KEY = "pc-kontrol-device-name"', self.js)
        self.assertIn("function getDeviceName()", self.js)
        self.assertIn('JSON.stringify({ code, device_name: getDeviceName() })', self.js)
        self.assertIn('address.searchParams.set("device_name", getDeviceName())', self.js)

    def test_live_screen_stream_ack_canvas_profiles_and_preferences(self) -> None:
        for profile in ("smooth", "balanced", "text", "saver", "ultra_1080p30", "local", "remote"):
            with self.subTest(profile=profile):
                self.assertIn(f'<option value="{profile}"', self.html)
        self.assertIn('option.textContent = `Monitör ${monitor.id} (${displayRole})', self.js)
        self.assertIn('const SCREEN_MONITOR_KEY = "pc-kontrol-screen-monitor"', self.js)
        self.assertIn('const SCREEN_PROFILE_KEY = "pc-kontrol-screen-profile"', self.js)
        self.assertIn('const SCREEN_CURSOR_KEY = "pc-kontrol-screen-cursor"', self.js)
        self.assertIn('value="ultra_1080p30">1080p / 30 FPS (Yüksek)', self.html)
        self.assertIn("screenProfileSelect.value = hasSavedProfile", self.js)
        profile_restore = self.js.split("function restoreScreenProfileForMode() {", 1)[1].split("\n}", 1)[0]
        self.assertIn('state.connectionMode === "remote" ? "remote" : "local"', profile_restore)
        self.assertIn("writeScreenPreference(SCREEN_PROFILE_KEY, screenProfileSelect.value)", self.js)
        self.assertIn("show_cursor: state.screenCursorEnabled", self.js)
        self.assertIn("createImageBitmap(frame)", self.js)
        self.assertIn("function renderScreenImageFallback", self.js)
        self.assertIn('message.type === "screen_frame"', self.js)
        self.assertIn('type: "ack", frame_id: frameId', self.js)
        self.assertIn('type === "screen_metrics"', self.js)
        self.assertIn('screenSideModeToggle.addEventListener("click"', self.js)
        self.assertIn("setScreenControlEnabled(false);", self.js)

    def test_monitor_loss_notifies_refreshes_and_restarts_on_fallback(self) -> None:
        self.assertIn('message.code === "monitor_unavailable"', self.js)
        recovery = self.js.split(
            "async function recoverFromUnavailableMonitor(socket, generation) {", 1
        )[1].split("function updateRenderedFps()", 1)[0]
        refresh = self.js.split("async function refreshScreenMonitors(", 1)[1].split(
            "function stopScreenStream()", 1
        )[0]
        self.assertIn("screenConnectionIsCurrent(socket, generation)", recovery)
        self.assertIn(
            'showToast("Seçilen monitör artık etkin değil; etkin ekrana geçiliyor.", "info")', recovery
        )
        self.assertIn("await refreshScreenMonitors()", recovery)
        self.assertIn("void startScreenStream()", recovery)
        self.assertIn("monitors.find((monitor) => monitor.is_primary) || monitors[0]", refresh)

    def test_canvas_click_coordinates_use_live_canvas_dimensions(self) -> None:
        render = self.js.split("async function renderScreenFrame(frame, socket, generation) {", 1)[1].split("\n}", 1)[0]
        dimensions = self.js.split("function getScreenDimensions() {", 1)[1].split("\n}", 1)[0]
        coordinate_mapping = self.js.split("function screenPointToRatio(clientX, clientY) {", 1)[1].split("\n}", 1)[0]

        self.assertIn("const frameWidth = bitmap.width", render)
        self.assertLess(render.index("const frameWidth = bitmap.width"), render.index("bitmap.close()"))
        self.assertIn("state.screenFrameWidth = frameWidth", render)
        self.assertIn('state.screenRenderer === "canvas"', dimensions)
        self.assertIn("screenCanvas.width", dimensions)
        self.assertIn("screenCanvas.height", dimensions)
        self.assertIn("screenViewport.getBoundingClientRect()", coordinate_mapping)
        self.assertIn("activeElement.getBoundingClientRect()", coordinate_mapping)
        self.assertIn("activeBounds.left + (activeBounds.width - imageWidth) / 2", coordinate_mapping)
        self.assertIn("activeBounds.top + (activeBounds.height - imageHeight) / 2", coordinate_mapping)
        self.assertIn("state.screenZoom", coordinate_mapping)

    def test_canvas_screen_geometry_and_control_lock_behavior_numerically(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for the browser-geometry regression test")
        result = subprocess.run(
            [node, str(ROOT / "tests" / "test_screen_geometry.js")],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Canvas coordinates", result.stdout)

    def test_screen_control_unlock_sends_click_over_control_socket(self) -> None:
        send_click = self.js.split("function sendScreenClick(clientX, clientY, button) {", 1)[1].split("\n}", 1)[0]
        toggle = self.js.split("function toggleScreenControl() {", 1)[1].split("\n}", 1)[0]
        side_mode = self.js.split('screenSideModeToggle.addEventListener("click", () => {', 1)[1].split("\n});", 1)[0]

        self.assertIn('screenViewport.addEventListener("pointerdown", screenPointerDown)', self.js)
        self.assertIn('screenViewport.addEventListener("pointerup", (event) => screenPointerUp(event))', self.js)
        self.assertIn("!state.screenControlEnabled || !state.screenReady", send_click)
        self.assertIn('type: "screen_click"', send_click)
        self.assertIn("sendControlCommand({", send_click)
        self.assertIn("state.socket", self.js.split("function sendControlCommand(command, successMessage) {", 1)[1].split("\n}", 1)[0])
        self.assertIn("setScreenControlEnabled(!state.screenControlEnabled)", toggle)
        self.assertIn('screenControlToggle.addEventListener("click", toggleScreenControl)', self.js)
        self.assertIn("setScreenControlEnabled(false)", side_mode)
        screen_start = self.js.split("async function startScreenStream() {", 1)[1].split("\n}", 1)[0]
        screen_stop = self.js.split("function stopScreenStream() {", 1)[1].split("\n}", 1)[0]
        control_send = self.js.split("function sendControlCommand(command, successMessage) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("state.screenSocket", screen_start)
        self.assertIn("state.screenSocket", screen_stop)
        self.assertNotIn("state.socket", screen_start)
        self.assertNotIn("state.socket", screen_stop)
        self.assertIn("const socket = state.socket", control_send)

    def test_live_screen_fullscreen_reflows_and_keeps_timer_capsule_available(self) -> None:
        self.assertIn("function enterLandscapeFullscreen(", self.js)
        self.assertIn("function exitLandscapeFullscreen(", self.js)
        self.assertIn("await target.requestFullscreen()", self.js)
        self.assertIn('orientation.lock("landscape")', self.js)
        self.assertIn('document.addEventListener("fullscreenchange"', self.js)
        self.assertIn('window.addEventListener("orientationchange"', self.js)
        self.assertIn("window.screen?.orientation?.unlock?.()", self.js)
        self.assertIn("screenPanel.append(timerPill)", self.js)
        self.assertIn("restoreTimerPillAfterFullscreen()", self.js)
        self.assertIn("new ResizeObserver(refreshScreenGeometry)", self.js)
        self.assertIn("#panel-live.is-fullscreen .screen-viewport", self.css)
        self.assertIn("#panel-live.is-fullscreen .screen-fullscreen-controls", self.css)
        self.assertIn("#panel-live.is-fullscreen > #timer-pill", self.css)
        self.assertIn('window.addEventListener("pcdeckinsetschange", refreshScreenGeometry)', self.js)

    def test_live_fullscreen_shortcut_controls_are_overlay_and_focus_safe(self) -> None:
        elements = {attrs.get("id"): attrs for _tag, attrs in self.parser.elements if attrs.get("id")}

        for element_id in (
            "screen-fullscreen-controls-toggle", "screen-fullscreen-exit",
            "screen-fullscreen-control-toggle", "screen-fullscreen-zoom-reset",
            "screen-fullscreen-fit-toggle", "screen-fullscreen-keyboard-toggle",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(element_id, elements)
                self.assertEqual(elements[element_id].get("tabindex"), "-1")
        self.assertIn("screen-fullscreen-control-panel", elements)

        panel_state = self.js.split("function setScreenFullscreenControlsOpen(open) {", 1)[1].split("\\n}", 1)[0]
        pointer_guard = self.js.split('screenFullscreenControls.addEventListener("pointerdown", (event) => {', 1)[1].split("\\n});", 1)[0]
        controls_css = self.css.split("#panel-live:fullscreen .screen-fullscreen-controls,", 1)[1].split("}", 1)[0]
        panel_css = self.css.split(".screen-fullscreen-control-panel {", 1)[1].split("}", 1)[0]

        self.assertIn('aria-hidden="true" inert', self.html)
        self.assertIn("screenFullscreenControlPanel.inert = !isOpen", panel_state)
        self.assertIn('setScreenFullscreenControlsOpen(!state.screenFullscreenControlsOpen)', self.js)
        self.assertIn("event.preventDefault()", pointer_guard)
        self.assertIn("position: absolute", controls_css)
        self.assertIn("right: var(--safe-right)", controls_css)
        self.assertIn("transition: transform .2s ease, opacity .2s ease", panel_css)
        self.assertIn("pointer-events: none", panel_css)
        self.assertIn("#panel-live.has-screen-controls-open .screen-fullscreen-control-panel", self.css)

    def test_live_screen_fit_mode_defaults_to_fill_and_persists(self) -> None:
        elements = {attrs.get("id"): attrs for _tag, attrs in self.parser.elements if attrs.get("id")}
        fit_button = elements["screen-fullscreen-fit-toggle"]
        self.assertEqual(fit_button.get("tabindex"), "-1")
        self.assertIn('data-fit="fill"', self.html)
        self.assertIn('const SCREEN_FIT_KEY = "pc-kontrol-screen-fit"', self.js)
        self.assertIn('screenFitMode: "fill"', self.js)
        fit_mode = self.js.split("function setScreenFitMode(mode, persist = false) {", 1)[1].split("\\n}", 1)[0]
        self.assertIn("screenViewport.dataset.fit = state.screenFitMode", fit_mode)
        self.assertIn("writeScreenPreference(SCREEN_FIT_KEY, state.screenFitMode)", fit_mode)
        self.assertIn('screenFullscreenFitToggle.addEventListener("click", toggleScreenFitMode)', self.js)
        self.assertIn("object-fit: fill", self.css)
        self.assertIn('.screen-viewport[data-fit="contain"] .screen-canvas', self.css)

    def test_landscape_hardware_deck_has_fullscreen_grid_and_exit_control(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        self.assertIn("deck-fullscreen-toggle", ids)
        self.assertIn("deck-fullscreen-controls", ids)
        self.assertIn("deck-fullscreen-exit", ids)
        self.assertIn('enterLandscapeFullscreen(deckPanel, "deck")', self.js)
        self.assertIn('exitLandscapeFullscreen()', self.js)
        self.assertIn("#panel-deck.is-fullscreen .deck-grid", self.css)
        self.assertRegex(self.css, r"grid-template-columns:\s*repeat\(5,")
        self.assertIn("grid-template-rows: repeat(var(--deck-rows), minmax(0, 1fr))", self.css)
        self.assertIn("padding: clamp(12px, 3vh, 24px)", self.css)
        self.assertIn('preserveAspectRatio="xMidYMid meet"', self.js)
        self.assertNotIn(".deck-fullscreen-exit { position: fixed", self.css)
        self.assertIn(".app-shell.is-deck-fullscreen > .bottom-nav", self.css)

    def test_hardware_deck_uses_dynamic_rows_and_contained_artwork(self) -> None:
        self.assertIn(
            'deckGrid.style.setProperty("--deck-rows", String(Math.max(1, Math.ceil(state.deckButtons.length / 5))))',
            self.js,
        )
        key_rule = self.css.split("#panel-deck:fullscreen .deck-key,", 1)[1].split("}", 1)[0]
        for declaration in (
            "display: flex", "align-items: center", "justify-content: center",
            "min-width: 0", "min-height: 0", "overflow: hidden",
            "padding: clamp(12px, 3vh, 24px)",
        ):
            with self.subTest(declaration=declaration):
                self.assertIn(declaration, key_rule)
        self.assertRegex(
            self.css,
            r"\.deck-key-logo svg, \.deck-key-logo img \{[^}]*width: 100%; height: 100%;[^}]*min-width: 0; min-height: 0;[^}]*object-fit: contain; display: block;",
        )
        icon_root = ROOT / "frontend" / "assets" / "icons"
        for filename in (
            "discord.svg", "steam.svg", "epicgames.svg", "spotify.svg", "youtube.svg",
            "operagx.svg", "twitch.svg", "obsstudio.svg", "whatsapp.svg", "vscode.svg",
        ):
            root_tag = (icon_root / filename).read_text(encoding="utf-8").split(">", 1)[0]
            with self.subTest(filename=filename):
                self.assertIn("viewBox=", root_tag)
                self.assertIn('preserveAspectRatio="xMidYMid meet"', root_tag)
                if filename == "vscode.svg":
                    self.assertNotIn('width="100"', root_tag)
                    self.assertNotIn('height="100"', root_tag)

    def test_landscape_fullscreen_native_bridge_and_manifest_contract(self) -> None:
        mobile_root = ROOT / "mobile"
        plugin_root = mobile_root / "android" / "app" / "src" / "main" / "java" / "com" / "pcdeck" / "kontrol"
        plugin = (plugin_root / "PcDeckNativePlugin.java").read_text(encoding="utf-8")
        activity = (plugin_root / "MainActivity.java").read_text(encoding="utf-8")
        bridge = (mobile_root / "src" / "capacitor-bridge.js").read_text(encoding="utf-8")
        manifest = (mobile_root / "android" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")

        self.assertIn("SCREEN_ORIENTATION_SENSOR_LANDSCAPE", plugin)
        self.assertIn("SCREEN_ORIENTATION_PORTRAIT", plugin)
        self.assertIn("SCREEN_ORIENTATION_UNSPECIFIED", plugin)
        self.assertIn("WindowInsetsControllerCompat", plugin)
        self.assertIn("BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE", plugin)
        self.assertIn("setOrientation: (options) => PcDeckNative.setOrientation(options)", bridge)
        self.assertIn("setImmersiveMode: (options) => PcDeckNative.setImmersiveMode(options)", bridge)
        self.assertIn("pcdeckbackbutton", activity)
        self.assertRegex(manifest, r'android:configChanges="[^"]*orientation[^"]*screenSize[^"]*smallestScreenSize[^"]*screenLayout')

    def test_android_cutout_insets_drive_universal_frontend_safe_areas(self) -> None:
        activity_path = (
            ROOT / "mobile" / "android" / "app" / "src" / "main" / "java"
            / "com" / "pcdeck" / "kontrol" / "MainActivity.java"
        )
        activity = activity_path.read_text(encoding="utf-8")

        self.assertIn('name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"', self.html)
        self.assertIn("ViewCompat.setOnApplyWindowInsetsListener(webView", activity)
        self.assertIn("WindowInsetsCompat.Type.displayCutout()", activity)
        self.assertIn("windowInsets.isVisible(statusBars)", activity)
        self.assertIn("insets.top / density", activity)
        self.assertIn("window.dispatchEvent(new Event('pcdeckinsetschange'))", activity)
        for side in ("top", "right", "bottom", "left"):
            with self.subTest(side=side):
                self.assertIn(f"--native-inset-{side}: 0px", self.css)
                self.assertIn(
                    f"--safe-{side}: max(env(safe-area-inset-{side}, 0px), var(--native-inset-{side}, 0px))",
                    self.css,
                )
        deck_grid = self.css.split("#panel-deck:fullscreen .deck-grid,", 1)[1].split("}", 1)[0]
        deck_controls = self.css.split("#panel-deck:fullscreen .deck-fullscreen-controls,", 1)[1].split("}", 1)[0]
        self.assertIn("padding: var(--safe-top) var(--safe-right) 0 var(--safe-left)", deck_grid)
        self.assertIn("padding: 0 var(--safe-right) var(--safe-bottom) var(--safe-left)", deck_controls)
        self.assertIn("#panel-live.is-fullscreen .live-keyboard", self.css)
        self.assertIn('window.addEventListener("pcdeckinsetschange", refreshScreenGeometry)', self.js)
        self.assertIn("screenViewport.getBoundingClientRect()", self.js)
        self.assertIn("activeElement.getBoundingClientRect()", self.js)

    def test_live_screen_keyboard_is_available_in_normal_and_fullscreen_modes(self) -> None:
        ids = {
            attrs.get("id")
            for _tag, attrs in self.parser.elements
            if attrs.get("id")
        }
        for element_id in (
            "screen-keyboard-toggle", "screen-fullscreen-keyboard-toggle", "live-keyboard",
            "live-keyboard-input", "live-keyboard-send", "live-keyboard-close", "live-keyboard-quickkeys",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn(element_id, ids)
        for key in ("backspace", "enter", "escape", "tab", "space", "ctrl+c", "ctrl+v", "up", "down", "left", "right"):
            with self.subTest(key=key):
                self.assertIn(f'data-live-key="{key}"', self.html)
        self.assertIn("function setLiveKeyboardOpen(", self.js)
        self.assertIn("function sendLiveKeyboardText(", self.js)
        self.assertIn('sendInputEvent({ type: "key_text", text })', self.js)
        self.assertIn('sendInputEvent({ type: "key_special", key })', self.js)
        self.assertIn('window.visualViewport?.addEventListener?.("resize", refreshScreenGeometry)', self.js)
        self.assertIn("#panel-live.is-fullscreen .live-keyboard", self.css)

    def test_live_keyboard_quickkeys_preserve_focus_and_repeat_held_keys(self) -> None:
        quickkeys = [
            attrs for tag, attrs in self.parser.elements
            if tag == "button" and attrs.get("data-live-key")
        ]
        self.assertEqual(len(quickkeys), 11)
        for attrs in quickkeys:
            with self.subTest(key=attrs["data-live-key"]):
                self.assertEqual(attrs.get("tabindex"), "-1")

        self.assertNotIn("liveKeyboardInput.focus(", self.js)
        self.assertIn("const LIVE_KEY_REPEAT_DELAY_MS = 400", self.js)
        self.assertIn("const LIVE_KEY_REPEAT_INTERVAL_MS = 75", self.js)
        self.assertIn('liveKeyboardQuickkeys.addEventListener("pointerdown"', self.js)
        self.assertIn('liveKeyboardQuickkeys.addEventListener("mousedown"', self.js)
        self.assertIn('button.addEventListener("pointerleave"', self.js)
        self.assertIn('window.addEventListener("pointerup"', self.js)
        self.assertIn('window.addEventListener("pointercancel"', self.js)
        self.assertIn('window.addEventListener("blur"', self.js)

    def test_touchpad_sensitivity_persists_and_uses_wider_range(self) -> None:
        self.assertIn('const SENSITIVITY_KEY = "pc-kontrol-touchpad-sensitivity"', self.js)
        self.assertIn("const DEFAULT_SENSITIVITY = 2.0", self.js)
        self.assertIn("localStorage.setItem(SENSITIVITY_KEY", self.js)
        self.assertIn('min="0.5" max="4.0" step="0.1" value="2.0"', self.html)

    def test_touchpad_sizing_and_notifications_avoid_fixed_controls(self) -> None:
        self.assertIn("flex: 1 1 auto", self.css)
        self.assertIn("min-height: max(220px, 60%)", self.css)
        self.assertIn("--timer-pill-clearance: 104px", self.css)
        self.assertIn("navTop - rect.height - 8", self.js)
        self.assertIn("surface.bottom - rect.height - 8", self.js)
        self.assertRegex(self.css, r"\.toast\s*\{[^}]*position:\s*relative")
        self.assertLess(self.html.index('id="toast"'), self.html.index('id="main-content"'))

    def test_mobile_content_has_navigation_clearance_and_card_spacing(self) -> None:
        self.assertRegex(
            self.css,
            r"\.main-content\s*\{[^}]*padding:\s*16px 16px calc\(96px \+ var\(--safe-bottom\)\)",
        )
        self.assertRegex(self.css, r"\.deck-grid\s*\{[^}]*grid-template-columns:\s*repeat\(3,")
        self.assertRegex(self.css, r"@media\s*\(orientation:\s*landscape\)[^{]*\{[^}]*repeat\(5,")
        self.assertRegex(self.css, r"\.deck-key\s*\{[^}]*aspect-ratio:\s*1")
        self.assertRegex(self.css, r"\.deck-key\s*\{[^}]*border-radius:\s*16px")

    def test_local_and_tailscale_connection_profiles_are_separate(self) -> None:
        self.assertIn('id="connection-mode-switch"', self.html)
        self.assertIn('id="connection-open-button"', self.html)
        self.assertIn('role="group" aria-label="Bağlantı yöntemi"', self.html)
        self.assertIn('connectionOpenButton.addEventListener("click", () => openConnectionPicker())', self.js)
        connection_picker = self.js.split("function openConnectionPicker() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("showConnectionPicker(", connection_picker)
        self.assertNotIn("removeDeviceToken", connection_picker)
        self.assertIn('data-connection-mode="local"', self.html)
        self.assertIn('data-connection-mode="remote"', self.html)
        self.assertIn('data-connection-mode="usb"', self.html)
        self.assertIn("USB Kablo (Ağsız)", self.html)
        self.assertIn('id="usb-picker-status"', self.html)
        self.assertIn('id="remote-pc-form"', self.html)
        self.assertIn('placeholder="100.64.0.1 veya pc.tailnet.ts.net"', self.html)
        self.assertIn('const LOCAL_PC_URL_KEY = "pc-kontrol-local-pc-url"', self.js)
        self.assertIn('const REMOTE_PC_URL_KEY = "pc-kontrol-remote-pc-url"', self.js)
        self.assertIn('const USB_PC_URL = "http://127.0.0.1:8000"', self.js)
        self.assertIn('async function connectToPc(address, name = "", mode = state.connectionMode, automatic = false)', self.js)
        connect_attempt = self.js.split("async function connectToPc(", 1)[1].split("function selectConnectionMode(", 1)[0]
        self.assertIn('state.connectionMode === "usb" ? USB_PC_URL', connect_attempt)
        self.assertNotIn("navigator.onLine", connect_attempt)
        self.assertIn('return "USB bağlantısı kurulamadı.', self.js)
        self.assertIn('state.connectionMode === "usb" ? "local" : screenProfileSelect.value', self.js)
        self.assertIn('const base = new URL(state.pcBaseUrl || window.location.origin)', self.js)
        self.assertIn('PC ve telefonda Tailscale\'in açık olduğundan emin olun.', self.js)
        self.assertIn('state.connectionMode === "remote" ? "remote" : "local"', self.js)
        self.assertIn('id="screen-quality-toggle"', self.html)
        self.assertIn('screenQualityToggle.addEventListener("click"', self.js)
        self.assertIn('state.connectionMode === "remote"', self.js)
        self.assertIn(".connection-mode-switch", self.css)

    def test_native_android_connection_uses_discovery_and_per_pc_tokens(self) -> None:
        self.assertIn('window.Capacitor?.isNativePlatform?.()', self.js)
        self.assertIn("function apiUrl(path, baseUrl = state.pcBaseUrl)", self.js)
        self.assertIn("new URL(path, baseUrl || window.location.origin)", self.js)
        self.assertIn("function webSocketUrl(path)", self.js)
        self.assertIn("function tokenStorageKey(baseUrl = state.pcBaseUrl)", self.js)
        self.assertIn('message.type === "screen_error"', self.js)
        self.assertIn('fetchWithTimeout(apiUrl("/api/session", baseUrl)', self.js)
        self.assertIn('const address = webSocketUrl("/ws/control")', self.js)
        self.assertIn('new WebSocket(address, [CONTROL_PROTOCOL', self.js)
        self.assertIn('new WebSocket(webSocketUrl("/ws/screen")', self.js)
        self.assertIn("PcDeckBridge.discover({ timeoutMs: 3000 })", self.js)
        self.assertIn('id="pc-picker"', self.html)
        self.assertIn('id="pc-discover"', self.html)
        self.assertIn('id="pc-manual-form"', self.html)
        self.assertIn(".pc-card", self.css)

        mobile_root = ROOT / "mobile"
        config = json.loads((mobile_root / "capacitor.config.json").read_text(encoding="utf-8"))
        self.assertEqual(config["appId"], "com.pcdeck.kontrol")
        self.assertEqual(config["appName"], "PC Kontrol Merkezi")
        self.assertTrue((mobile_root / "scripts" / "sync-web.mjs").is_file())
        manifest = mobile_root / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
        manifest_text = manifest.read_text(encoding="utf-8")
        self.assertIn('android:usesCleartextTraffic="true"', manifest_text)
        self.assertIn('android:name="android.permission.INTERNET"', manifest_text)
        self.assertIn('android:name="android.permission.ACCESS_WIFI_STATE"', manifest_text)
        self.assertIn('android:name="android.permission.CHANGE_WIFI_MULTICAST_STATE"', manifest_text)
        self.assertIn('android:windowSoftInputMode="adjustResize"', manifest_text)
        java_root = mobile_root / "android" / "app" / "src" / "main" / "java" / "com" / "pcdeck" / "kontrol"
        plugin = java_root / "PcDeckNativePlugin.java"
        self.assertIn("DatagramSocket", plugin.read_text(encoding="utf-8"))
        self.assertIn("registerPlugin(PcDeckNativePlugin.class)", (java_root / "MainActivity.java").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / ".github" / "workflows" / "build-apk.yml").is_file())
        self.assertTrue((mobile_root / "package-lock.json").is_file())

    def test_bottom_navigation_has_four_equal_tabs_at_393px(self) -> None:
        tabs = [
            attrs.get("data-tab")
            for tag, attrs in self.parser.elements
            if tag == "button" and attrs.get("role") == "tab"
        ]
        self.assertEqual(tabs, ["deck", "media", "touchpad", "live"])
        self.assertNotIn('id="tab-side"', self.html)
        self.assertNotIn('id="panel-side"', self.html)
        self.assertNotIn("Sonraki fazda", self.html)
        self.assertIn('id="screen-side-mode"', self.html)

        nav_rule = self.css.split(".bottom-nav {", 1)[1].split("}", 1)[0]
        self.assertIn("grid-template-columns: repeat(4, 1fr)", nav_rule)
        self.assertIn("gap: 2px", nav_rule)
        self.assertIn("padding: 7px 9px", nav_rule)
        self.assertIn("* { box-sizing: border-box; }", self.css)
        available_width = 393 - 2 * 9 - 3 * 2
        self.assertAlmostEqual(available_width / 4, 92.25, places=2)
        self.assertIn("screenSideModeToggle.addEventListener", self.js)

    def test_deck_footer_is_inside_a_scroll_container_with_bottom_clearance(self) -> None:
        main_rule = self.css.split(".main-content {", 1)[1].split("}", 1)[0]
        deck_rule = self.css.split(".deck-panel {", 1)[1].split("}", 1)[0]
        self.assertIn("overflow-y: auto", main_rule)
        self.assertIn("overflow-x: hidden", main_rule)
        self.assertIn("flex: 0 0 auto", deck_rule)
        self.assertIn("var(--safe-bottom)", main_rule)
        # Live/fullscreen surfaces must still own their constrained viewport.
        self.assertIn(".app-shell.is-screen-fullscreen > .main-content", self.css)
        self.assertIn(".app-shell.is-deck-fullscreen > .main-content", self.css)


if __name__ == "__main__":
    unittest.main()
