# Canlı Ekran ve Tepsi İyileştirmeleri Uygulama Planı

> **For agentic workers:** Implement the tasks in order. Use checkbox syntax to track progress. No commits are requested.

**Goal:** Add one-tap virtual-display routing, connected-device tray status, and safe pairing-code renewal.

**Architecture:** Extend the authenticated virtual-display endpoint to return a polled monitor snapshot. Track active WebSockets by pairing token, while carrying a sanitized client name from the frontend. Regenerate only the pending pairing code under the existing auth lock and rebuild the tray menu on state changes.

**Tech Stack:** FastAPI, Python threading/asyncio, pystray, vanilla JavaScript, Capacitor sync.

**Spec:** `docs/superpowers/specs/2026-11-29-live-screen-tray-improvements-design.md`

## Global Constraints

- Keep the existing 3-second maximum monitor wait and 250 ms polling interval.
- Never disable the virtual screen until a stream using it has switched to the primary monitor and received `screen_ready`.
- Same valid pairing token across `/ws/control` and `/ws/screen` counts as one device.
- Regenerating a pairing code must not revoke or replace valid device tokens.
- Frontend resource/cache version becomes `v21`.
- Run `npm run sync:android`; do not run Gradle, commit, or push.

## Review Focus

- First post-enable monitor snapshot may be stale: test a later snapshot yields the new monitor ID without waiting in real time.
- Monitor enumeration can fail or time out: preserve the API's safe error behavior and do not select an unrelated monitor.
- The virtual display may be selected while screen streaming is stopped: close it without waiting for a stream that is not active.
- A device may have both socket channels or lose one of them: preserve one count until the final channel disconnects.
- Device labels are user-controlled: remove control characters and cap their displayed length; verify via registry tests.

---

### Task 1: Pairing Code Regeneration

**Files:**
- Modify: `backend/auth.py`
- Modify: `backend/tray_app.py`
- Create: `tests/test_auth.py`
- Modify: `tests/test_tray_app.py`

**Interfaces:**
- Add `PairingAuth.regenerate_pairing_code() -> str` and module-level `regenerate_pairing_code() -> str`.
- The generated six-digit string must differ from the previous pending code and must not modify stored device records.

- [x] Add auth tests proving the new code differs, pairs successfully, and an existing token remains valid.
- [x] Add a tray action directly below the displayed pairing code; renew, update the menu, and copy/notify the new code.
- [x] Run `python -m unittest tests.test_auth tests.test_tray_app`.

### Task 2: Active Device Registry and Tray Status

**Files:**
- Create: `backend/device_registry.py`
- Modify: `backend/main.py`
- Modify: `backend/tray_app.py`
- Modify: `frontend/app.js`
- Create: `tests/test_device_registry.py`
- Modify: `tests/test_screen_api.py`
- Modify: `tests/test_tray_app.py`

**Interfaces:**
- `ActiveDeviceRegistry.set_identity(token: str, name: str | None, address: str) -> None`
- `ActiveDeviceRegistry.connect(token: str, connection: object, name: str | None, address: str) -> None`
- `ActiveDeviceRegistry.disconnect(connection: object) -> None`
- `ActiveDeviceRegistry.snapshot() -> list[ConnectedDevice]`
- `ActiveDeviceRegistry.set_change_callback(callback: Callable[[], None] | None) -> None`
- `/api/pair` accepts optional `device_name`; both WebSockets accept the same name in their query string.

- [x] Add tests that two channel connections under one token produce one device and that the final disconnect removes it.
- [x] Register/deregister device sockets in both WebSocket handlers; retain the name received during pairing as fallback.
- [x] Build dynamic `Bağlı Cihazlar (N)` tray items and refresh menu/title on registry changes.
- [x] Add a stable short frontend device label to pairing and both WebSocket URLs.
- [x] Run registry, screen API, and tray tests.

### Task 3: Open and Route the Virtual Display

**Files:**
- Modify: `backend/main.py`
- Modify: `frontend/app.js`
- Modify: `frontend/index.html`
- Modify: `frontend/style.css`
- Modify: `tests/test_screen_api.py`
- Modify: `tests/test_frontend_contract.py`

**Interfaces:**
- Authenticated `POST /api/virtual-display` returns current status plus `monitors: list[MonitorInfo]` and `new_monitor_id: int | None`.
- Add frontend helpers to apply a supplied monitor list, select a requested monitor ID, and wait for `screen_ready` before disabling.

- [x] Test enable response polling and returned monitor ID with a fake screen-capture sequence.
- [x] Poll Windows monitor enumeration for up to 3 seconds at 250 ms intervals after an enable operation.
- [x] Make the toolbar action read `3. Ekranı Aç` or `3. Ekranı Kapat`; after enable, select the added monitor and start its stream.
- [x] Before disable, if the selected target is the virtual monitor, switch to primary and wait for `screen_ready`; abort disable if primary is missing or the stream fails to become ready.
- [x] Run screen API and frontend contract tests.

### Task 4: Cache Version, Android Sync, and Full Validation

**Files:**
- Modify: `frontend/index.html`
- Modify: `frontend/app.js`
- Modify: `frontend/sw.js`
- Tests: `tests/`

- [x] Update stylesheet, script, service worker registration, and cache identifiers to `v21`.
- [x] Run `npm run sync:android` from `mobile/`; do not run Gradle.
- [x] Run `python -m unittest discover -s tests`, `ruff check backend tests`, `node --check frontend/app.js`, and `git diff --check`.
