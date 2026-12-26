#!/bin/bash
# Paper-Depot launcher (copied into the app by install_app.sh; __REPO__ and __PYTHON__ are filled in there).
# Closing the dashboard window stops the server and the Chrome window process this script started.
REPO="__REPO__"
PY="__PYTHON__"
URL="http://127.0.0.1:8765/"
PROFILE="$HOME/Library/Application Support/Paper-Depot-Chrome"
for pid in $(/usr/sbin/lsof -nP -t -iTCP:8765 -sTCP:LISTEN 2>/dev/null); do kill "$pid" 2>/dev/null; done
sleep 1
cd "$REPO" || exit 1
PD_WATCHDOG=1 "$PY" server.py > server.log 2>&1 < /dev/null &
SERVER=$!
for i in $(seq 1 30); do
  sleep 0.5
  curl -s -m 2 "${URL}api/bot" > /dev/null && break
done
if [ -d "/Applications/Google Chrome.app" ]; then
  # Own window without tabs or address bar, in its own profile so we can find and stop it later.
  open -na "Google Chrome" --args --user-data-dir="$PROFILE" --app="$URL" --window-size=1600,1000
else
  open "$URL"
fi
wait "$SERVER"   # returns when the server stops (window closed or no heartbeat for 60 s)
pkill -f "Paper-Depot-Chrome" 2>/dev/null
exit 0
