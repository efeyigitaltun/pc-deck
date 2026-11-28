# Phase 5: Low-Latency Screen Stream and Side Display Design

## Intent

Make the authenticated live screen stream stay current on slow mobile links, reduce repeated idle frames, and prepare the monitor viewer for a phone-as-side-display workflow.

## Goals

- Keep no more than one unsent latest frame while waiting for the client to finish drawing the outstanding frame.
- Capture and encode outside the event loop; skip unchanged frames except for a one-second keep-alive.
- Offer a default-on, user-toggleable cursor overlay with correct offsets for negative monitor origins and downscaled frames.
- Add smooth 720p/30, balanced 720p/15, text 1080p/15, and saver 540p/10 profiles.
- Draw with Canvas/`createImageBitmap` where supported and retain an `<img>` fallback.
- Show rendered FPS and ACK round-trip latency; persist monitor, profile, and cursor preferences.
- Clearly identify non-primary monitors and provide one-tap locked landscape fullscreen mode.

## Non-goals

- Sending frames over `/ws/control`, adding a virtual display driver, audio streaming, recording, or WAN guarantees.
- Removing the existing fullscreen, watch-lock, zoom/pan, or authenticated monitor APIs.

## Approaches

1. **Chosen: one-slot latest-frame buffer.** A capture producer runs at the selected profile cadence in `asyncio.to_thread`; it replaces the single pending frame when the slot is occupied. A sender sends one frame at a time and waits for its matching draw ACK. This preserves the newest available frame while bounding queueing and memory.
2. **Capture only after each ACK.** Simpler and more power-efficient, but the capture cadence is limited by network and render round-trip time, making the 30 FPS profile unattainable on slower links.

## Protocol and behavior

- `/ws/screen` remains authenticated with `pc-screen.v1` and `auth.<device_token>`. The start object accepts `monitor_id`, a fixed `profile` ID, and optional `show_cursor` (default `true`).
- Each frame is announced as JSON `{"type":"screen_frame","frame_id":N}`, followed by one binary JPEG. The client sends `{"type":"ack","frame_id":N}` only after the frame is drawn. The server then returns `screen_metrics` with `latency_ms` measured from frame capture to ACK receipt. Invalid, duplicate, or mismatched ACKs close the stream; an ACK timeout also closes it. Closing/revoking authorization cancels the capture producer.
- A one-item latest-frame slot replaces stale pending data. A frame digest suppresses unchanged captures; an unchanged screen publishes a keep-alive no more than once per second.
- Profiles are `smooth` = 1280×720/30 FPS, `balanced` = 1280×720/15 FPS, `text` = 1920×1080/15 FPS, and `saver` = 960×540/10 FPS; capture preserves aspect ratio. JPEG encoding uses fast non-optimized settings and 4:2:0 subsampling.
- When enabled, Windows `GetCursorInfo` provides the cursor position. A small high-contrast cursor is composited into the resized frame only when its desktop coordinates fall inside the selected monitor. Cursor mapping accounts for `left`/`top` and output scaling.
- Canvas rendering closes each `ImageBitmap` after drawing and ACKs afterward. Browsers without `createImageBitmap` use the retained `<img>` renderer. FPS counts drawn frames; latency is the backend-measured capture-to-ACK interval.
- The UI labels the primary monitor `Ana Ekran` and others `Yan Ekran`, remembers monitor/profile/cursor choices, and offers a one-tap watch-only landscape fullscreen action for the currently selected monitor.

## UI direction

Keep the existing dark, mobile-first two-row toolbar, maintain 44px-class touch targets, group FPS/latency as compact metrics, and keep cursor/profile controls readable at phone width. The side-display action sits in the live toolbar; fullscreen remains edge-to-edge with the existing small floating controls.

## Security and failure handling

- Never put tokens in URLs or stream data through `/ws/control`.
- Validate start fields, profile IDs, frame ACK type/ID, monitor dimensions, cursor coordinates, and finite transforms. Default to cursor enabled but do not enable screen clicks; watch-only remains the default.
- Bound pending frame memory to one JPEG, enforce an ACK timeout, skip stale frames, and cancel the capture task on disconnect, authorization revocation, or capture error.
- If cursor APIs or Canvas APIs are unavailable, omit the cursor or use the image fallback without failing the stream.

## Tests

Unit tests cover profile bounds and JPEG options, cursor offset/scaling and out-of-monitor coordinates, latest-slot replacement, digest/keep-alive behavior, matching/malformed ACKs and stream cleanup, frontend Canvas/fallback ACK ordering, persisted preferences, monitor labels, and the v9 cache contract.
