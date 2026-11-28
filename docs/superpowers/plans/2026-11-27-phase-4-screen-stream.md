# Phase 4: Live Screen Prototype Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a paired-device-only live monitor stream with safe, opt-in screen clicks and mobile viewing controls.

**Architecture:** `/api/monitors` uses the existing bearer-token dependency. `/ws/screen` uses a separate `pc-screen.v1` WebSocket authenticated by the existing `auth.<token>` subprotocol and carries JSON setup/metadata followed by binary JPEG frames. The existing `/ws/control` remains the only input channel; its new `screen_click` event maps image ratios through monitor and virtual-desktop offsets.

**Tech Stack:** FastAPI, `mss`, Pillow, Windows `SendInput`, browser WebSocket/Pointer Events, unittest.

**Spec:** `docs/superpowers/specs/2026-11-27-phase-4-screen-stream-design.md`

## Global Constraints

- Never send screen frames through `/ws/control`; use only authenticated `/ws/screen`.
- Default capture is maximum 1280×720, 15 FPS, JPEG quality 60; preserve aspect ratio.
- Only allow `low` (540p/10 FPS/45), `medium` (720p/15 FPS/60), and `high` (720p/20 FPS/75) profiles.
- Require a valid paired-device token for `/api/monitors` and `/ws/screen`; do not put tokens in URLs.
- Each Live Screen entry starts in watch-only mode; leaving the tab or hiding the document stops its stream.
- Keep `screen_click` on `/ws/control`, validate exact fields, monitor ID, finite ratios `[0,1]`, and `left|right` only.

## Review Focus

- Revoked token during capture: stop before sending the next frame; test stream authorization recheck.
- Secondary monitor at negative virtual coordinates: preserve offsets and exact edge mapping; test negative origin and ratios 0/1.
- Boolean, NaN, infinity, or out-of-range ratios: reject without `SendInput`; test invalid payload cases.
- Invalid monitor/profile/start-message fields: close without capture; test rejected stream setup.
- Tab exit/background and repeated entry: close old socket and reset to watch-only; test lifecycle contract.

---

### Task 1: Capture and monitor service

**Files:** Create `backend/screen_stream.py`; modify `requirements.txt`; create `tests/test_screen_stream.py`.

**Interfaces:** `ScreenCapture.list_monitors() -> list[MonitorInfo]`, `get_monitor(monitor_id: int) -> MonitorInfo`, and `capture_jpeg(monitor_id: int, profile: str) -> bytes`. Use an injectable MSS factory for tests and lazy dependency access so non-Windows/unit-test imports remain usable.

- [x] Write tests for monitor IDs/geometry/primary flag, all profile limits, proportional resize, JPEG encoding, and invalid monitor/profile values.
- [x] Run `python -m unittest tests.test_screen_stream -v`; all capture cases pass.
- [x] Implement the `mss`/Pillow capture service and add `mss` and `Pillow` to `requirements.txt`.
- [x] Run `python -m unittest tests.test_screen_stream -v`; all capture tests pass.

### Task 2: Absolute screen click support

**Files:** Modify `backend/input_control.py`; extend `tests/test_input_control.py` and `tests/test_ws_protocol.py`.

**Interfaces:** Add `InputController.screen_click(monitor: MonitorInfo, x_ratio: object, y_ratio: object, button: object) -> None`; extend the backend protocol with `send_mouse_click_absolute(x: int, y: int, button: str) -> None`.

- [x] Test mapping from monitor-relative ratios to negative-offset virtual desktop coordinates, including edges; test invalid monitor dimensions, ratios, and buttons.
- [x] Run focused input tests; absolute screen-click cases pass, including partial-input release.
- [x] Implement validated mapping and `MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK` click events through `SendInput`.
- [x] Route strict `screen_click` messages through the existing control dispatcher using server-resolved monitor metadata; test accepted and rejected payloads.
- [x] Run `python -m unittest tests.test_input_control tests.test_ws_protocol -v`; all cases pass.

### Task 3: Authenticated monitor and binary stream endpoints

**Files:** Modify `backend/main.py`; create `tests/test_screen_api.py`.

**Interfaces:** `GET /api/monitors` takes the existing `Authorization` header. `/ws/screen` authenticates with `pc-screen.v1` and `auth.<token>`, accepts a single strict JSON `start` config, emits `screen_ready` JSON then binary frames, and terminates on disconnect or token revocation.

- [x] Test valid/invalid bearer access to monitors, WebSocket token acceptance, strict start configuration, binary frame send, disconnect cleanup, and token revocation.
- [x] Run `python -m unittest tests.test_screen_api -v`; all endpoint and lifecycle cases pass.
- [x] Add the monitor endpoint and separate WebSocket stream loop; capture/encode via `asyncio.to_thread` and pace using the selected profile FPS.
- [x] Run `python -m unittest tests.test_screen_api -v`; all endpoint and lifecycle cases pass.

### Task 4: Mobile live-view controls

**Files:** Modify `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, `frontend/sw.js`, and `tests/test_frontend_contract.py`.

**Interfaces:** Add monitor/profile controls, watch-only/control toggle, zoom reset/FPS label, and a touch viewport. Implement `startScreenStream()`, `stopScreenStream()`, and inverse contain/zoom/pan coordinate mapping; use the existing control WebSocket for `screen_click`.

- [x] Add contract tests for v7 assets, monitor/profile controls, default lock, binary stream start/stop on tab/visibility changes, and coordinate mapping with letterbox/pan/zoom.
- [x] Run `python -m unittest tests.test_frontend_contract -v`; all frontend contract tests pass.
- [x] Implement mobile-first portrait/landscape UI, live FPS display, pinch/pan, tap/long-press, and explicit watch-lock behavior.
- [x] Run frontend contract tests and `node --check frontend/app.js && node --check frontend/sw.js`; all checks pass.

### Task 5: Full validation

**Files:** All files above.

- [x] Run `python -m unittest discover -s tests -v`.
- [x] Run `python -m compileall -q backend tests` and `ruff check backend tests`.
- [x] Run JavaScript syntax checks and inspect Zed diagnostics for edited HTML/CSS/JS/Python files.
- [x] Confirm `frontend/index.html`, `frontend/app.js`, and `frontend/sw.js` use cache version `v7` and no screen frame is sent on `/ws/control`.
