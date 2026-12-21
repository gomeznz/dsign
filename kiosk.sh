#!/bin/bash
# Started by cage at boot: wait for the signage server, then open the player
# full-screen. If the browser ever exits, the Pi logs in again and restarts it.
until curl -sf http://localhost/api/player >/dev/null; do sleep 1; done
BIN="$(command -v chromium || command -v chromium-browser)"
exec "$BIN" --kiosk --incognito --no-first-run --noerrdialogs \
  --disable-infobars --disable-features=Translate \
  --autoplay-policy=no-user-gesture-required \
  --ozone-platform=wayland --check-for-update-interval=31536000 \
  --disk-cache-size=52428800 \
  http://localhost/
