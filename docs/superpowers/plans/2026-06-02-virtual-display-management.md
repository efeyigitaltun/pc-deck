# Virtual Display Lifecycle Implementation Plan

> Implementation plan for the requested virtual-display management behavior.

**Goal:** Automatically keep a selected virtual display enabled only while Live Screen clients need it, with safe manual controls and shutdown cleanup.

**Architecture:** Isolate Windows CCD/DisplayConfig ctypes calls and local settings in `backend/virtual_display.py`. A thread-safe lifecycle manager coordinates screen-client counts, a cancellable 10-second timer, tray actions, and shutdown; authenticated FastAPI endpoints expose status and manual toggling to the frontend.

**Tech Stack:** Python `ctypes`, FastAPI, `threading.Timer`, plain HTML/CSS/JavaScript, `unittest` mocks.

**Spec:** User request in this session.

## Global Constraints

- `auto_manage_virtual_display` defaults to `false`.
- Never disable an active primary/origin display or the last active display path.
- Non-Windows environments return safe no-op results.
- No administrator/UAC requirement and no local Gradle build.
- Frontend/service-worker cache version becomes `v20`.

## Review Focus

- CCD buffer changes and missing device-info data must fail safely without changing display state.
- Primary and last-active-display checks must run before `SetDisplayConfig`.
- Reconnecting within the 10-second window must cancel the pending disable.
- Shutdown must cancel timers and disable any display the manager took responsibility for.
- A failed or unsupported control request must not break existing screen streaming.

---

### Task 1: DisplayConfig wrapper and settings/lifecycle manager

**Files:** Create `backend/virtual_display.py`; create `tests/test_virtual_display.py`.

- [ ] Add Win32 structures, `QueryDisplayConfig(QDC_ALL_PATHS)`, device-info lookups, and safe display target enumeration.
- [ ] Add virtual-target pattern classification, JSON settings with safe defaults, and safe enable/disable operations.
- [ ] Add a thread-safe manager with 10-second grace timer, reconnect cancellation, manual control, and immediate shutdown.
- [ ] Mock-test virtual patterns, primary/last-display protection, settings, timer cancellation, and timer expiry.

### Task 2: Backend and tray integration

**Files:** Modify `backend/main.py`, `backend/tray_app.py`; extend `tests/test_screen_api.py` and `tests/test_tray_app.py`.

- [ ] Activate the configured target before returning a monitor list when auto-management is enabled.
- [ ] Track authenticated screen WebSocket connections and schedule/cancel grace cleanup.
- [ ] Add authenticated virtual-display status and manual toggle APIs.
- [ ] Add tray target/auto/manual controls and immediate tray/lifespan/atexit shutdown.
- [ ] Test API auth/status and the tray exit cleanup path.

### Task 3: Live Screen controls and cache

**Files:** Modify `frontend/index.html`, `frontend/app.js`, `frontend/style.css`, `frontend/sw.js`, and frontend contract tests.

- [ ] Add a compact, accessible state/toggle control beside monitor selection.
- [ ] Refresh status/monitors after enabling; do not restart a stream after a manual disable.
- [ ] Update static asset and service-worker cache versions to `v20`.

### Task 4: Sync and verification

- [ ] Run `npm run sync:android` from `mobile/` without Gradle.
- [ ] Run `python -m unittest discover -s tests`, `ruff check backend tests`, `node --check frontend/app.js`, and `git diff --check`.
