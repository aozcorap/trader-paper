#!/bin/bash
# Paper-Depot launcher (copied into the app by install_app.sh; __REPO__ and __PYTHON__ are filled in there).
REPO="__REPO__"
PY="__PYTHON__"
URL="http://127.0.0.1:8765/"
if ! curl -s -m 2 "${URL}api/bot" > /dev/null; then
  cd "$REPO" || exit 1
  # setsid-like: own session, so the server survives when this launcher exits.
  /usr/bin/perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV' "$PY" server.py > server.log 2>&1 < /dev/null &
  for i in $(seq 1 30); do
    sleep 0.5
    curl -s -m 2 "${URL}api/bot" > /dev/null && break
  done
fi
if [ -d "/Applications/Google Chrome.app" ]; then
  # Own window without tabs or address bar (Chrome app mode).
  open -na "Google Chrome" --args --app="$URL" --window-size=1600,1000
else
  open "$URL"
fi
