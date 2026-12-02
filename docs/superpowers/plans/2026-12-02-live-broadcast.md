# Live Broadcast Implementation Plan

**Goal:** Add branded multi-sport video playback, score overlays and an admin studio.
**Architecture:** Existing Python HTTP backend owns SQLite metadata and public score reads;
a separate media host owns video ingest and delivery. Browser playback uses HLS.
**Tech Stack:** Python stdlib, SQLite, HTML/JS, hls.js, MediaMTX.
**Spec:** docs/superpowers/specs/2026-12-02-live-broadcast.md

## Global Constraints
- Preserve existing scoring, authentication and provider engines.
- Never infer video availability from a score feed.
- Public URLs must be HTTPS, no embedded credentials or fragments.
- Administrator operations require the existing X-Admin-Token.
- No paid provisioning without account configuration.

## Review Focus
- Malformed URLs and payloads must return 400 without server exceptions.
- Disabled broadcasts must not disclose playback URLs.
- Linked match deletion or missing score tables must not invent zero scores.
- Switching streams must destroy the old player and cancel pending score updates.
- Public playback metadata must not include publishing passwords or server keys.

### Task 1: Broadcast registry and API
Files: app/broadcast.py, app/main.py, tests/test_broadcast.py.
Interface: route(handler, method, path, db_fn); read(c,id), save(c,payload).
- [x] Write registry and HTTP authorization/validation tests; run failing tests.
- [x] Implement persistent registry, score adapter, read/write routes.
- [x] Run focused tests and full server regression.

### Task 2: Watch, studio and overlay
Files: app/broadcast.html, app/broadcast.js, app/broadcast.css, app/hub.html.
Interface: /watch, /broadcast-studio, /broadcast-overlay, /api/broadcasts.
- [x] Add real HLS playback with error/retry, score polling, sport filtering.
- [x] Add authenticated studio, explicit manual scoring, transparent overlay.
- [x] Check scripts, routes and responsive browser behaviour.

### Task 3: Media deployment and delivery
Files: streaming/*, docs/LIVE_BROADCAST.md.
- [x] Prepare authenticated media-server configuration and deployment instructions.
- [x] Verify configuration and run tests, review changes, push code and verify deployment if available.

## Progress
Fresh checkout on feature branch; existing production source is untouched.
User's instruction to ready the proposed system supplies implementation authorization.

Review: independent review found SQLite integer overflow and absent linked boundary events. Both reproduced and fixed with regression tests. Disabled-stream admin editing retains its URL; public responses redact it.
