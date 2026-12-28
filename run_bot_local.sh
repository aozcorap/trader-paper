#!/bin/bash
# Runs the paper bot on this Mac (started every 15 min by launchd, see install notes in README).
# Same steps as the GitHub workflow: sync, run bot_run.py, commit state, push. Paper money only.
set -u
cd "$(dirname "$0")" || exit 1
PY=/usr/bin/python3
LOCK="$HOME/.paper-depot-bot.lock"
LOG="$(pwd)/bot_local.log"

# Optional: ntfy topic for phone notifications, kept outside the repo.
[ -f "$HOME/.config/paper-depot/env" ] && . "$HOME/.config/paper-depot/env"

# Only one run at a time (mkdir is atomic on macOS).
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "$(date -u +%FT%TZ) previous run still active, skipped" >> "$LOG"
  exit 0
fi
trap 'rmdir "$LOCK"' EXIT

{
  echo "$(date -u +%FT%TZ) run start"
  git pull -q --rebase --autostash || { echo "pull failed"; exit 1; }
  "$PY" bot_run.py
  git add portfolio.csv trades.csv equity.csv bot_status.json
  if ! git diff --cached --quiet; then
    git -c user.name="paper-bot" -c user.email="paper-bot@users.noreply.github.com" \
      commit -q -m "paper-bot (Mac): state $(date -u +%Y-%m-%dT%H:%MZ)"
    git pull -q --rebase --autostash && git push -q || echo "push failed"
  fi
  echo "$(date -u +%FT%TZ) run end"
} >> "$LOG" 2>&1
