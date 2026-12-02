# Scoring Heroes live broadcast

## Delivered application routes
- `/watch`: responsive HLS video player, broadcast selection and actual scores.
- `/watch?match=123`: opens the configured broadcast linked to SH cricket match 123.
- `/broadcast-studio`: existing `SH_PREDICTION_ADMIN_TOKEN` authenticates settings. The token remains in memory, never URL/localStorage.
- `/broadcast-overlay?broadcast=ID`: transparent browser source. Set OBS source to 3840×2160, 60 FPS if your production hardware supports it.
- `GET /api/broadcasts`, `GET /api/broadcasts/ID`: public metadata, enabled feed URLs and score data.
- `GET /admin/broadcasts`, `POST /admin/broadcasts`: authenticated administration.

A configured stream is not proof of a live stream. The player marks PLAYING only after its video `playing` event. An empty installation shows no broadcasts. No fabricated matches, video links or scores are seeded in production.

## Connect a feed
In Studio, enter the existing admin token, title, sport, home/away names and the HTTPS HLS URL from your own camera origin or licensed provider. Add its provenance/permission reference and confirm broadcasting permission. Link an existing cricket match ID for automatic SH innings updates, or enter explicitly manual scores for any of the 45 sports. A media provider must enable CORS for the watch-page origin. Signed playback URLs are accepted; expiry/renewal must be handled by that provider and refreshed in Studio. Public player URLs are visible to viewers and must not contain publishing passwords.

The admin API accepts the same JSON fields: `title`, `sport` (S001..S045), `home`, `away`, `playback_url`, `source`, `rights_confirmed: true`, `enabled: true`, optional numeric `match_id`, optional `score_delay_seconds` (0..120). For an unlinked match, `score` may contain string `home`, `away`, `period`, `event` (FOUR/SIX/WICKET/GOAL/POINT). Sending `id` updates that broadcast; otherwise a random ID is created. Updates replace the complete settings. Disable by saving `enabled: false`; public playback URL then becomes null.

## Own media origin
The `streaming/` package runs separately on a Linux host supporting Docker and public UDP. The existing Render web service remains the application/control plane; this change does not purchase a media host or change its resources.

1. Point a media DNS hostname to the origin's public IP. Open TCP 80/443 and UDP 8890, restricting publishers at the firewall when practical.
2. On that host, run `python streaming/setup.py --domain media.example.com --origin https://sh-prediction.onrender.com` (add `--origin` for each additional website). This exclusively creates `streaming/.env` with random publishing credentials, mode 0600. It refuses to overwrite credentials.
3. Run `docker compose -f streaming/compose.yaml --env-file streaming/.env up -d` from the repository root, or run `docker compose up -d` inside `streaming/`.
4. Read credentials privately on that host. For SRT use `srt://media.example.com:8890?streamid=publish:hapur:publisher:PASSWORD&passphrase=PASSPHRASE` in a compatible encoder. PASSWORD is PUBLISH_PASSWORD; PASSPHRASE is SRT_PASSPHRASE. Do not paste these into the public watch page. For local RTMP, publish to `rtmp://127.0.0.1:1935/hapur?user=publisher&pass=PASSWORD`. For remote RTMP use an SSH tunnel to the host's loopback port; unencrypted RTMP is not exposed publicly.
5. Encode H.264 video + AAC audio for broad HLS compatibility. MediaMTX routes/remuxes video; it does not create adaptive bitrate renditions or render overlays.
6. Set the Studio playback URL to `https://media.example.com/hapur/index.m3u8`.

Caddy issues HTTPS certificates. The MediaMTX administrative API, RTSP, WebRTC and recordings are disabled in this first deployment configuration. Audience delivery is public HLS; subscription billing, DRM and entitlement enforcement are not implemented. For large audiences put a suitably configured HLS CDN in front of the media origin. Capacity and cost must be measured for the expected concurrent viewers.

## Cameras, graphics, simultaneous destinations
- Mobile: Larix/compatible encoder sends SRT to production or the media host. DSLR: clean HDMI/SDI output through a compatible capture device to OBS/vMix.
- Multiple cameras: switch/mix in OBS/vMix; the player displays the programme output, not simultaneous raw camera connections.
- Add the overlay URL to OBS as a browser source. Overlay events are derived only from received score events; the browser view has an adjustable score delay. This is a fixed operator setting, not automatic video timecode synchronisation. HLS stalls can require adjusting the delay.
- OBS/vMix or a separately configured relay sends output to YouTube, Facebook and the media origin. Enter each platform's own stream URL/key in that encoder. This application does not create social-platform events or silently relay them.
- The overlay canvas scales to 4K; this is not a certification of 4K video, 60 FPS, low latency or end-to-end broadcast quality. Test the encoder, uplink, media server and playback together.

## Verification boundary
Automated checks cover registry persistence, invalid input, administrator boundaries, disabled streams, cricket score reads and manual score provenance. A real camera-to-origin-to-player test needs the deployed media host or an existing permitted HLS feed. No such production feed is configured by this change.
