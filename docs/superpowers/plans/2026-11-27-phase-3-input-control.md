# Phase 3 Input Control Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add authenticated Windows touchpad, keyboard, drag and window controls with release-on-disconnect protection.

**Architecture:** `backend/input_control.py` owns validated input events and a small Win32 `SendInput`/window API adapter. The authenticated `/ws/control` dispatcher routes fixed input message types to a per-connection controller and releases held inputs in `finally`; the Touchpad UI sends these events over the existing socket.

**Tech Stack:** Python 3.11+, ctypes/Win32 API, FastAPI WebSockets, vanilla HTML/CSS/JS, unittest.

**Spec:** `docs/superpowers/specs/2026-11-27-phase-3-input-control-design.md`

## Global Constraints

- Accept input only on the existing authenticated `/ws/control` socket; do not accept shell commands.
- Whitelist mouse buttons, special keys, and window actions; validate numeric ranges and cap text length.
- Use `KEYEVENTF_UNICODE` for text, including Turkish characters and multiline input.
- On every authenticated socket exit, release held mouse buttons and Alt/Shift/Ctrl.
- Keep UI mobile-first, with `touch-action: none`, accessible 44px+ controls, and no new heavy dependency.
- Bump frontend CSS/JS and Service Worker cache identifiers to v5.

## Review Focus

- Malformed, extra-field, or over-32,768-character input frames must fail before Win32 dispatch (WebSocket tests).
- Turkish BMP characters, surrogate pairs, and newlines must produce valid Unicode/Enter events (input backend unit tests).
- A socket ending during a held drag must call `release_all` (WebSocket disconnect test).
- Cumulative two-finger movement must not become a right-click; two-finger tap maps to right-click (frontend contract and gesture review).
- Closing a window must post `WM_CLOSE`, not synthesize Alt+F4 or close the server/host console (window API unit tests).

---

### Task 1: Validated Windows input backend

**Files:** Create `backend/input_control.py`; create `tests/test_input_control.py`.

**Interfaces:** `InputController.mouse_move(dx, dy)`, `mouse_button(button, action)`, `mouse_scroll(dx, dy)`, `key_text(text)`, `key_special(key)`, `window_action(action)`, and `release_all()`; failures raise `InputControlError`. Inject a fake Win32 adapter in tests.

- [x] Write unit tests for mouse/key/special/window event mapping, Turkish/multiline Unicode handling, input validation, partial `SendInput` cleanup, server-window protection, `WM_CLOSE`, and release of held buttons/modifiers.
- [x] Implement the fixed action maps and ctypes Win32 adapter; batch Unicode key events and use `try/finally` for modifier chords.
- [x] Run `python -m unittest tests.test_input_control -v`.

### Task 2: Authenticated WebSocket routing and cleanup

**Files:** Modify `backend/main.py`; modify `tests/test_ws_protocol.py`.

**Interfaces:** Route `{type: mouse_move|mouse_button|mouse_scroll|key_text|key_special|window_action, ...}` through `dispatch_control_message`; create one `InputController` per accepted socket and call `release_all()` in the socket's `finally` path.

- [x] Add tests for each event payload, extra-field/oversized-message rejection, and disconnect cleanup after a held input.
- [x] Dispatch the typed payloads off the event loop, return correlated command failures, and always attempt cleanup without masking socket errors.
- [x] Run `python -m unittest tests.test_ws_protocol -v`.

### Task 3: Touchpad, keyboard, and window UI

**Files:** Modify `frontend/index.html`, `frontend/app.js`, `frontend/style.css`; extend `tests/test_frontend_contract.py`.

- [x] Replace the Touchpad placeholder with sensitivity, a large touch surface, drag-lock, left/right click, mobile text entry, and compact window controls.
- [x] Implement single-finger move/tap/double-tap drag, two-finger right-tap/scroll, cancellation cleanup, composition-aware keyboard input, and correlated WebSocket events.
- [x] Style the controls for narrow portrait screens and touch-sized targets; preserve the global timer capsule.
- [x] Add frontend contract assertions for controls, message types, `touch-action: none`, and v5 cache identifiers; run those tests.

### Task 4: Cache bump and full verification

**Files:** Modify `frontend/index.html`, `frontend/sw.js`.

- [x] Set CSS/JS query versions and Service Worker cache name/registration to v5; include all current shell assets.
- [x] Run `python -m unittest discover -s tests -v`, `python -m compileall -q backend tests`, `ruff check backend tests`, and `node --check frontend/app.js && node --check frontend/sw.js`.
