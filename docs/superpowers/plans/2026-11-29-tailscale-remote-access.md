# Tailscale Remote Access Implementation Plan

> **For agentic workers:** Use the `superpowers:executing-plans` workflow. Steps use checkbox syntax for tracking.

**Goal:** Support authenticated PC Kontrol Merkezi connections over Tailscale, with separate saved local/remote endpoints and a low-bandwidth live-screen profile.

**Architecture:** Keep the existing all-interface HTTP server and LAN discovery unchanged. Detect the Tailscale IPv4 address separately for the tray UI; make connection mode a client-side profile that selects an independently stored endpoint and screen-quality default. Reuse existing pairing tokens and authenticated control/screen WebSocket protocols.

**Tech Stack:** Python 3.11, FastAPI/Uvicorn, pystray, vanilla HTML/CSS/JavaScript, Capacitor Android, unittest, Ruff, Node syntax checks.

**Spec:** User request in this session: Tailscale mesh VPN support for `pc-deck`.

## Global Constraints

- Preserve LAN IP priority and the WSL/Hyper-V `172.16.0.0/12` preference behavior.
- Keep the HTTP server bound to `0.0.0.0:8000` and retain pairing/token authorization.
- Remote screen profile: 1280×720 maximum, 15 FPS, JPEG quality 55.
- Cache version becomes `v19`; sync Capacitor Android, but do not run Gradle or commit/push.

## Review Focus

- No active Tailscale adapter must show a clear disconnected state without affecting LAN access.
- Only IPv4 addresses inside `100.64.0.0/10` qualify as CGNAT candidates; malformed or unrelated addresses must be ignored.
- MagicDNS names and raw Tailscale IPs must normalize to HTTP(S) with port 8000 by default, and WebSocket schemes must follow the selected URL.
- Saving a remote endpoint must not overwrite the local endpoint or its per-host token.
- Switching screen quality must restart the authenticated stream with the selected profile and preserve the remote default after reconnect.

---

### Task 1: Backend Tailscale discovery and tray actions

**Files:** `backend/discovery.py`, `backend/tray_app.py`, `tests/test_discovery.py`, `tests/test_tray_app.py`

- [ ] Add tests for 100.64/10 candidate selection, adapter-name fallback, and absent Tailscale.
- [ ] Add `get_tailscale_ip()` without changing `get_local_ipv4()`; expose a dynamic tray status item and copy action.
- [ ] Verify the existing Uvicorn config still binds to `0.0.0.0:8000` and run the focused tests.

### Task 2: Separate local and remote connection profiles

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, `tests/test_frontend_contract.py`

- [ ] Add local/remote connection controls and a remote IP/MagicDNS form.
- [ ] Store endpoints independently by mode; preserve old local endpoint and token compatibility.
- [ ] Reuse pairing/token validation, derive HTTP and WebSocket URLs from the selected endpoint, and provide a Tailscale-specific unreachable message.
- [ ] Verify UI contracts, profile storage behavior, and JavaScript syntax.

### Task 3: Live-screen quality modes

**Files:** `backend/screen_stream.py`, `frontend/index.html`, `frontend/app.js`, `frontend/style.css`, `tests/test_screen_api.py`, `tests/test_frontend_contract.py`

- [ ] Add `local` (1920×1080, 30 FPS, JPEG quality 75) and `remote` profiles.
- [ ] Add a one-touch local/remote quality control; default it from the active connection mode and keep existing fine-grained profiles available.
- [ ] Verify profile values and that `/ws/screen` continues to require its existing authenticated protocol.

### Task 4: Cache, Android sync, and final verification

**Files:** `frontend/index.html`, `frontend/app.js`, `frontend/sw.js`

- [ ] Bump frontend asset and Service Worker cache references from `v18` to `v19`.
- [ ] Run `npm run sync:android` in `mobile/`.
- [ ] Run the requested unittest, Ruff, Node syntax, and `git diff --check` validations; do not run Gradle or publish changes.
