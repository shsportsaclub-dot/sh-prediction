# Scoring Heroes live broadcast

User authorized implementation of the proposed branded multi-sport streaming module.
Build within the existing SH Prediction backend rather than replacing the application.
Public watch page: select a broadcast, play an administrator-provided HTTPS HLS feed,
show only received scores and retain independent video/score status. Match-linked cricket
scores come from the existing SH innings; other sports accept explicitly manual score text.
Admin studio: authenticated create/update/disable, provenance, rights confirmation,
score updates, overlay and watch links. No ingest secrets in public responses.
Transparent browser overlay: 3840x2160 layout, delayed score updates, received-event
FOUR/SIX/WICKET animations. Do not claim frame rate, latency or 4K delivery without tests.
MediaMTX deployment package: authenticated RTMP/SRT ingest, TLS HLS delivery, no
public administrative API. External media host/feed and social stream keys remain required.
No automatic purchases, no invented matches/scores/streams, no external fetch proxy.
