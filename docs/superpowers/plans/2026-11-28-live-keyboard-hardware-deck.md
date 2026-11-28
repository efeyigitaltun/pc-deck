# Live Keyboard and Hardware Deck Implementation Plan

> **For agentic workers:** Execute the tasks in order; keep existing user changes.

**Goal:** Fix fullscreen Deck sizing and add a usable Live Screen keyboard with safe Windows text/key injection.

**Architecture:** Reuse the existing `/ws/control` messages for text and special keys, preserving UTF-16 `SendInput`; make fullscreen Deck a flex column with an in-flow footer. Keep screen geometry responsive to visual viewport changes.

**Tech Stack:** HTML, CSS, browser JavaScript, FastAPI/Python, Android Capacitor.

**Spec:** `docs/superpowers/specs/2026-11-28-live-keyboard-hardware-deck-design.md`

## Global Constraints

- Set frontend cache/resource versions to `v16`.
- Preserve existing normal Deck behavior and authenticated WebSocket protocol.
- Preserve Unicode text injection; allow only fixed `Ctrl+C` and `Ctrl+V` chords.
- Do not run a local Gradle build; sync Android web assets.

## Review Focus

- Deck has 0–15 keys: no clipped final row or unused fullscreen footer gap.
- Brand and inline SVGs fit inside key padding without being clipped.
- Enter submits typed text and emits Enter; quick Enter remains available independently.
- Unicode text, including Turkish characters and surrogate pairs, remains intact.
- Android IME resize and fullscreen/orientation transitions recalculate touch geometry.

---

### Task 1: Allow safe clipboard chords

**Files:** `backend/input_control.py`; `tests/test_input_control.py`; `tests/test_ws_protocol.py`

- [ ] Add exact `Ctrl+C` and `Ctrl+V` keydown/keyup sequences to `InputController.key_special` while rejecting other chords.
- [ ] Run `python -m unittest tests.test_input_control tests.test_ws_protocol`.

### Task 2: Fix Hardware Deck layout and cache version

**Files:** `frontend/index.html`, `frontend/app.js`, `frontend/style.css`, `frontend/sw.js`, `frontend/assets/icons/*.svg`, `tests/test_frontend_contract.py`

- [ ] Put the fullscreen exit control in an identified in-flow footer; size the 5×3 grid to remaining `100dvh` height with safe-area padding and constrained key artwork.
- [ ] Add `preserveAspectRatio="xMidYMid meet"` to inline and brand SVGs; preserve pressed feedback.
- [ ] Update HTML, JS service-worker registration, and service-worker asset cache references to `v16`.
- [ ] Run `python -m unittest tests.test_frontend_contract` and `node --check frontend/app.js`.

### Task 3: Add Live Screen keyboard and IME geometry refresh

**Files:** `frontend/index.html`, `frontend/app.js`, `frontend/style.css`, `mobile/android/app/src/main/AndroidManifest.xml`, `tests/test_frontend_contract.py`

- [ ] Add normal/fullscreen keyboard toggles, a translucent text composer, send/close controls, and the specified quick-key data attributes.
- [ ] Send text through `key_text`, quick keys through `key_special`, and refresh screen geometry on visual viewport resize/scroll while retaining existing observers.
- [ ] Set Android activity soft-input mode to `adjustResize`.
- [ ] Run targeted frontend tests and `node --check frontend/app.js`.

### Task 4: Sync and validate

**Files:** `mobile/` generated web assets

- [ ] Run `npm run sync:android` from `mobile/`.
- [ ] Run `python -m unittest discover -s tests`, `ruff check backend tests`, `node --check frontend/app.js`, and `git diff --check`.
