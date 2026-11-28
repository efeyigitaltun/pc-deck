# Phase 4: Live Screen Prototype Design

## Intent

Add an authenticated, on-demand live view of a paired Windows PC to the existing mobile control center. Screen frames must remain separate from `/ws/control`; the stream must stop when the user leaves the Live Screen tab or backgrounds the page. The default live-view state is watch-only.

## Goals

- Expose authenticated monitor metadata through `GET /api/monitors`.
- Capture a selected monitor with `mss`, resize proportionally to a maximum of 1280×720, and encode JPEG frames with Pillow.
- Stream JPEG bytes through an authenticated `/ws/screen` WebSocket at selectable quality/FPS profiles.
- Add a guarded `screen_click` control event that maps normalized image coordinates through monitor offsets to Windows virtual-desktop coordinates.
- Add a mobile-first live-view toolbar, pinch zoom, pan, tap/long-press click, and automatic stream lifecycle management.

## Non-goals

- Audio capture, recording, remote keyboard, clipboard, or persistent/background streaming.
- Sending frames over `/ws/control` or allowing unauthenticated/query-string-token screen access.
- Streaming above 720p. The prototype is optimized for a trusted local network, not WAN bandwidth guarantees.

## Approaches

1. **Chosen: separate binary WebSocket (`/ws/screen`).** Authenticate with the existing `auth.<device_token>` subprotocol pattern plus `pc-screen.v1`; send a short JSON start configuration followed by JSON metadata and binary JPEG frames. This matches the existing token model, avoids URL-token leakage, separates high-volume screen traffic from control messages, and lets the browser close one socket to stop capture.
2. **MJPEG HTTP endpoint.** Convenient to render as an image, but `<img>` does not support a custom bearer header. A token in the URL can leak through logs, while a `fetch` multipart parser adds complexity.
3. **Repeated JPEG polling.** Easy to authenticate per request, but causes avoidable request overhead and less stable frame timing.

## Protocol and behavior

- `GET /api/monitors` requires `Authorization: Bearer <device_token>` and returns an array of `{id, width, height, left, top, is_primary}`. IDs match the physical monitor indices exposed by `mss` (the virtual desktop is not selectable).
- `/ws/screen` requires `pc-screen.v1` and a valid `auth.<device_token>` subprotocol before accepting. After acceptance, the client sends one start message: `{"type":"start","monitor_id":1,"profile":"medium"}`. The server responds with a `screen_ready` JSON message, then only binary JPEG frames. Invalid configuration closes the connection without starting capture. Closing the socket ends capture; authorization is rechecked while streaming.
- Profiles are fixed server-side allowlist values: `low` = max 540p / 10 FPS / JPEG 45; `medium` (default) = max 720p / 15 FPS / JPEG 60; `high` = max 720p / 20 FPS / JPEG 75. Every profile also limits width to 1280 and preserves aspect ratio.
- `/ws/control` remains the only input/control channel. `screen_click` accepts an allowed monitor ID, finite `x_ratio`/`y_ratio` in `[0,1]`, and `left` or `right`. The native input backend applies monitor origin offsets, normalizes against Windows virtual-screen bounds, and sends one absolute `SendInput` click.
- The Live Screen tab starts the stream only while selected and the document is visible. Leaving the tab or entering the background closes the screen socket. Re-entering starts a new session and resets the touch lock to watch-only.
- Pinch zoom is clamped to 1×–4×; panning is enabled above 1×. Click mapping inverts the image's contain-fit, zoom, and pan transforms so letterboxed regions cannot generate clicks. A short tap sends left-click; a long press sends right-click only after the user explicitly enables control.

## UI direction

Use a compact, two-row toolbar at phone widths, large black letterboxed viewing area, and responsive landscape sizing. Keep the touch lock state conspicuous; show a live FPS value without competing with monitor/profile selection. Preserve the existing dark theme, fixed bottom navigation, and global timer capsule.

## Security and failure handling

- Only paired, unrevoked device tokens can list monitors or start a stream.
- Never put device tokens in URLs. Keep the screen socket distinct from the control socket.
- Accept only known monitor IDs, profile names, message fields, ratios, and click buttons; reject booleans/non-finite numbers as ratios.
- The UI starts locked on every Live Screen entry. Screen clicks are sent only while the explicit control toggle is enabled.
- Capture/encoding errors close or report a stream error; a disconnect/background transition releases the capture loop promptly.

## Tests

Unit tests cover monitor metadata, profile resizing/encoding, negative monitor offsets and edge coordinates, invalid screen-click payloads, authenticated/unauthenticated monitor and screen endpoints, binary frame startup/termination, and frontend watch-lock/tab/background lifecycle contracts.
