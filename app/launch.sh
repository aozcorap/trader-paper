#!/bin/bash
# Paper-Depot launcher (copied into the app by install_app.sh; __REPO__ and __PYTHON__ are filled in there).
# Every start replaces an old server. The server stops itself about 2 minutes after the dashboard window is closed.
REPO="__REPO__"
PY="__PYTHON__"
URL="http://127.0.0.1:8765/"
for pid in $(/usr/sbin/lsof -nP -t -iTCP:8765 -sTCP:LISTEN 2>/dev/null); do kill "$pid" 2>/dev/null; done
sleep 1
cd "$REPO" || exit 1
PD_WATCHDOG=1 "$PY" server.py > server.log 2>&1 < /dev/null &
for i in $(seq 1 30); do
  sleep 0.5
  curl -s -m 2 "${URL}api/bot" > /dev/null && break
done
if [ -d "/Applications/Google Chrome.app" ]; then
  # Own window without tabs or address bar (Chrome app mode).
  open -na "Google Chrome" --args --app="$URL" --window-size=1600,1000
else
  open "$URL"
fi
