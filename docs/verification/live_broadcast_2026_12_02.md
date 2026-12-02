# Live broadcast verification · 2 December 2026

- New registry/API tests: 10 passed. Administrator-only writes and reads, public reads,
  disabled URL redaction, administrator retention of disabled settings, invalid/oversized IDs,
  malformed URLs, explicit manual score provenance, actual innings and boundary events.
- MediaMTX v1.22.0 with the supplied origin configuration (test-only loopback ports):
  FFmpeg-generated H.264/AAC 320x180 test video sent through authenticated RTMP and encrypted SRT.
  Each output produced an HLS manifest and ffprobe decoded H.264 + AAC.
  Unauthenticated RTMP publishing was rejected. No production camera was involved.
- Browser QA: watch empty state, 45 sports, studio controls and desktop layout rendered.
- JavaScript syntax and Python compile checks passed.
- Existing regression had one time-sensitive failure before changes: the November 29 provider
  plan test assumed the historical expiry was still in the future. The test now freezes its
  historical clock; production plan/collector code is unchanged.
- Production media host, actual camera uplink, browser video playback, social-platform simulcast,
  4K/60 FPS and glass-to-glass latency remain unverified. No external feed was invented.
- Final full server suite: `SH_COLLECTORS=0 python -m unittest discover -s tests -q`
  completed with 191 tests, OK, in 23.755 seconds. Existing file ResourceWarnings remain.

## Production follow-up
Deployment 2b3981df rendered the watch page, but production logs showed SQLITE_FULL
on creating the broadcast registry. The existing 1 GB persistent disk is full; other
fixture collector writes are also failing. No records or backups were deleted and no
paid capacity change was made. Public broadcast reads now avoid schema writes and
writes return a clear HTTP 503 storage error instead of closing the connection.
Two real SQLite regression tests reproduce read-only access and SQLITE_FULL.
Full suite after the fix: 193 tests, OK (26.410 seconds).
