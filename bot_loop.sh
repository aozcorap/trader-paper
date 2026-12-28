#!/bin/bash
# Runs inside GitHub Actions (.github/workflows/bot.yml). While the trading window is open it
# runs bot_run.py every SLEEP_SECONDS (10 min), commits the state and pushes it. Paper money only.
# Before the job limit is reached it starts the next run itself (workflow_dispatch with GITHUB_TOKEN),
# so the window stays covered even if the cron trigger does not fire.
set -u
cd "$(dirname "$0")" || exit 1
SLEEP_SECONDS=${SLEEP_SECONDS:-600}
MAX_SECONDS=${MAX_SECONDS:-19200}   # 5 h 20 min, below the 6 h job limit
PY=${PY:-python3}
START=$(date +%s)

window_open() {
  "$PY" -c "import sys, market; sys.exit(0 if market.in_bot_window() else 1)"
}

commit_state() {
  git add portfolio.csv trades.csv equity.csv bot_status.json
  if ! git diff --cached --quiet; then
    git commit -q -m "paper-bot: state $(date -u +%Y-%m-%dT%H:%MZ)"
    git pull -q --rebase --autostash && git push -q || echo "push failed, will retry next round"
  fi
}

git config user.name "paper-bot"
git config user.email "paper-bot@users.noreply.github.com"

while window_open; do
  "$PY" bot_run.py
  commit_state
  if [ $(( $(date +%s) - START )) -ge "$MAX_SECONDS" ]; then
    if window_open && [ -n "${GH_TOKEN:-}" ]; then
      echo "window still open, starting the next run"
      gh workflow run bot.yml --ref "${GITHUB_REF_NAME:-main}" || echo "handover failed"
    fi
    break
  fi
  sleep "$SLEEP_SECONDS"
done
commit_state
echo "loop finished at $(date -u +%FT%TZ)"
