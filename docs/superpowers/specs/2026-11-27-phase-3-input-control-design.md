# Phase 3 Input Control Design

## Intent and boundaries

Add a mobile-first Touchpad tab that lets an already paired phone operate the Windows pointer, type text, manage the active window, and drag items. All events remain on the authenticated `/ws/control` channel. No remote shell, process termination, or additional heavy dependency is introduced.

## Requirements and constraints

- Implement mouse move/buttons/scroll, Unicode text, the nine named special keys, and the requested window actions using fixed allowlists.
- Use Windows `SendInput` via `ctypes`; send multiline breaks as Enter events and encode Unicode text as UTF-16 code units. Recover unmatched key-downs after partial `SendInput` batches.
- Create an input controller per authenticated WebSocket and release held mouse buttons plus Alt/Shift/Ctrl on every socket exit.
- Reject input messages with unknown fields and close frames above 32,768 characters before JSON dispatch.
- Touchpad uses single-finger pointer movement/tap, two-finger right tap/scroll, double-tap drag and a drag-lock toggle. It includes sensitivity, trackpad-style click controls, mobile text entry, and compact window actions.
- Keep mobile spacing, thumb reach, focus visibility, and 44px+ tap targets; bump HTML assets and Service Worker to v5.

## Approaches considered

1. **ctypes + `SendInput` and direct Win32 window messages (chosen):** no package dependency, explicit Unicode and event mapping, easy to mock in tests; requires careful Windows structure definitions.
2. **Add a third-party input automation package:** shorter implementation and broad APIs, but increases install/maintenance surface and has less transparent behavior.
3. **Use browser automation-like synthetic shortcuts only:** simpler, but cannot reliably move/click/scroll or safely post a window close request.

The request specifies low-dependency Windows input and safe window close, so approach 1 fits best. The existing JSON WebSocket protocol is retained rather than adding a second transport. Window close posts `WM_CLOSE` to the foreground window; it does not send Alt+F4 or terminate a process, and windows belonging to the server or its host-process ancestry are protected.

## Calls left to implementation

- Bound numeric deltas and text length, reject control characters other than newline/tab, and fail clearly off Windows.
- Keep high-frequency pointer/scroll events unacknowledged for latency; correlate discrete controls and return errors for failed unacknowledged input events.
- The existing authenticated socket is the only trust boundary; its per-connection cleanup is mandatory, even if the browser disappears during drag.
