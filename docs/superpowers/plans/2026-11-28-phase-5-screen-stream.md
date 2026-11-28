# Phase 5: Low-Latency Screen Stream Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep the phone's live PC image current with bounded backpressure, idle-frame suppression, and side-display controls.

**Architecture:** Keep authenticated `/ws/screen` separate from `/ws/control`. A capture producer writes to a single replaceable latest-frame slot while a sender allows only one outstanding frame and waits for its matching draw ACK; image digests suppress idle frames. The browser renders with Canvas/`createImageBitmap` or falls back to `<img>` and stores monitor/profile/cursor preferences.

**Tech Stack:** FastAPI WebSockets, asyncio, `asyncio.to_thread`, `mss`, Pillow, Windows `ctypes`, browser Canvas/WebSocket, unittest.

**Spec:** `docs/superpowers/specs/2026-11-28-phase-5-screen-stream-design.md`

## Global Constraints

- Keep screen bytes on authenticated `/ws/screen`; never add frame traffic to `/ws/control`.
- A maximum of one frame may wait in the server latest-frame slot; allow only one unacknowledged frame.
- Capture and Pillow encoding run in `asyncio.to_thread`; unchanged frames are skipped except for a one-second keep-alive.
- Cursor overlay defaults on, is controlled by `show_cursor`, and respects monitor desktop offsets.
- Support `smooth` 720p/30, `balanced` 720p/15, `text` 1080p/15, and `saver` 540p/10 profiles.
- Browser rendering ACKs only after drawing; `createImageBitmap` is preferred and `<img>` remains the fallback.
- Persist monitor, profile, and cursor settings; use the v9 cache version in HTML and Service Worker.

## Review Focus

- A stale pending frame is replaced while the client delays ACK: test latest-slot replacement and one outstanding send.
- A static screen or a moving cursor is captured: test digest skip, keep-alive, and cursor-inclusive change detection.
- A cursor lies on a secondary monitor with negative `left`/`top`: test desktop-to-resized-frame mapping and outside bounds.
- ACK is malformed, mismatched, delayed, or the socket disconnects: test rejection/timeout and producer cleanup.
- `createImageBitmap` or localStorage is unavailable/fails: test image fallback and safe defaults/preferences restoration.

---

### Task 1: Capture profiles, fast JPEG, and cursor overlay

**Files:** Modify `backend/screen_stream.py`; extend `tests/test_screen_stream.py`.

**Interfaces:** Preserve `ScreenCapture.list_monitors()` and `get_monitor(monitor_id)`. Extend `capture_jpeg(monitor_id, profile, show_cursor=True) -> bytes`. Add a pure cursor mapper from desktop coordinates, `MonitorInfo`, and encoded output dimensions to a frame point or `None`.

- [x] Add tests for the four exact profile limits/FPS, fast JPEG options (`subsampling=2`, `optimize=False`), cursor offset/scaling, primary and negative-origin displays, hidden/out-of-monitor cursor.
- [x] Run `python -m unittest tests.test_screen_stream -v`; confirm new profile/cursor expectations fail first.
- [x] Implement profiles, injectable cursor-position provider using Windows `GetCursorInfo`, high-contrast Pillow overlay, and fast encoding while keeping non-Windows imports safe.
- [x] Run `python -m unittest tests.test_screen_stream -v`; capture/profile/cursor tests pass.

### Task 2: ACK-gated sender and latest-frame producer

**Files:** Modify `backend/screen_stream.py` and `backend/main.py`; extend `tests/test_screen_api.py`.

**Interfaces:** Add `LatestFrameSlot.publish(frame)`, `take()`, and `close(error=None)` with one replaceable pending frame. Extend `parse_screen_start(message) -> tuple[int, str, bool]`. `/ws/screen` emits `screen_frame` metadata plus JPEG, accepts only a matching `ack` object, and emits `screen_metrics` with `latency_ms` measured from capture to ACK.

- [x] Add unit tests for slot overwrite, digest-based idle skip/one-second keep-alive, ACK ordering/matching, malformed ACK, ACK timeout, and capture-task cancellation.
- [x] Run `python -m unittest tests.test_screen_stream tests.test_screen_api -v`; confirm new stream behavior tests fail first.
- [x] Implement producer/sender tasks with `asyncio.to_thread`, at most one pending frame, token checks, keep-alive, ACK timeout, and `finally` cancellation/cleanup.
- [x] Run the focused screen tests; all backpressure, idle-skip, cursor-setting, and lifecycle cases pass.

### Task 3: Canvas renderer and mobile side-display controls

**Files:** Modify `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, `frontend/sw.js`; extend `tests/test_frontend_contract.py`.

**Interfaces:** Add canvas, image fallback, profile/cursor controls, side-mode action, and FPS/latency fields. Persist preferences under dedicated `localStorage` keys. Send `{type:"start", monitor_id, profile, show_cursor}`, consume `screen_frame`, ACK `{type:"ack", frame_id}` after draw, and display `screen_metrics`.

- [x] Add contract tests for v9 URLs/cache, four profiles, non-primary labels, stored preferences, canvas/fallback, ACK-after-render, side-mode watch lock/fullscreen, and existing pan/click dimensions.
- [x] Run `python -m unittest tests.test_frontend_contract -v`; confirm the new contract assertions fail first.
- [x] Implement safe preference load/save, monitor labels, compact toolbar controls, Canvas bitmap lifecycle/fallback, frame ACK/metrics, and one-tap watch-only side mode.
- [x] Run `python -m unittest tests.test_frontend_contract -v` and `node --check frontend/app.js && node --check frontend/sw.js`; all checks pass.

### Task 4: Full validation

**Files:** All changed files.

- [x] Run `python -m unittest discover -s tests -v`.
- [x] Run `python -m compileall -q backend tests` and `ruff check backend tests`.
- [x] Run JS syntax checks and inspect editor diagnostics for edited Python, HTML, CSS, and JavaScript.
- [x] Confirm the index and Service Worker use v9 and no screen frames are routed through `/ws/control`.
