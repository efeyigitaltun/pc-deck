# Widget resize, device batteries and Pomodoro notifications

> Use executing-plans inline; one independent final review.

**Goal:** Approved design at ../specs/2026-12-04-resize-device-batteries-design.md plus the user's Android notification fix.
**Architecture:** Existing Vanilla JS/FastAPI, Pointer Events and local Windows providers. Official Capacitor 7 Local Notifications for Android; existing native bridge opens app notification settings. No live third-party device lookup.

## Constraints and review focus
- No invented percentages; unknown connection and unsupported hardware remain explicit.
- Touch resize must preserve scroll, keyboard access, cancel, viewport limits and saved sizes.
- Stale device requests cannot paint a different PC; authenticated no-store API.
- Android denial/settings return, restart, pause/reset and duplicate completion must be covered.
- Keep cover aspect ratio, crop to fill, increment shell cache; no local Gradle or release without request.

## Tasks
- [x] Replace named size selectors with direct handles. Add pure geometry normalization tests and pointer lifecycle tests, migrate old sizes; portrait/landscape visual verification.
- [x] Add BatteryService with bounded Windows read-only provider and XInput, 30s cache and safe normalization/deduplication. Test 0/100/unknown, errors, auth/no-store. Add separate widget and local SVG silhouettes, polling/reset tests.
- [x] Add native notification permission/settings bridge and scheduled Pomodoro completion. Test native request, denial, cancellation, restart and browser fallback. Android source sync.
- [x] Full unittest, Ruff, JS checks, visual layout, independent final review. Document real-hardware/device limits and leave changes uncommitted until requested.


Validation 2026-12-04: 278 unittest tests passed; Ruff, JavaScript syntax checks and git diff --check clean. Pointer geometry/cancel/persistence/keyboard and native bridge SDK25/35 behavior tested. Independent review identified three P2 findings, all fixed: legacy Android channels, reset after completion cancellation, and small saved fractions; reset/fraction regressions verified RED→GREEN. Portrait 320/393 and landscape Stand 852×393 checked in local fake-data preview; live mouse/headphone/gamepad/keyboard icon rows and cover fill verified, no browser console errors. Real read-only Windows provider completed in 2.9s with 16 normalized devices and one battery percentage; unsupported device percentages remain unknown. Official Local Notifications 7.0.7 is synced into Android sources. No local Gradle/APK build, physical Android notification delivery test, commit or push performed. Temporary preview/probe processes stopped.
