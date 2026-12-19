#!/bin/bash
# Daily job-monitor run for macOS/Linux, scheduled locally (launchd on
# macOS -- see scheduling/install_macos.sh) instead of GitHub Actions.
# Running from a residential IP instead of shared CI infrastructure avoids
# the bot-detection (Cloudflare/Akamai/Imperva) that flagged the Actions
# runs. The Windows equivalent is run_daily.ps1.
#
# Steps: (optional) pull -> main.py -> jobradar_build.py -> (optional)
# commit + push data/ and reports/.
#
# Settings, all optional, read from the environment or .env:
#   GEMINI_API_KEY        enables the LLM matcher (keyword-only without it)
#   JOBMONITOR_PYTHON     interpreter to use (default: ./venv/bin/python,
#                         else python3 on PATH)
#   JOBMONITOR_GIT_SYNC=1 git pull before the run, then commit and push
#                         data/ and reports/ after it. Off by default.
set -euo pipefail

# Run from the repo root wherever this script is called from (launchd
# starts jobs in /).
cd "$(dirname "$0")"

# launchd gives jobs a bare PATH; add the usual install locations so git,
# python3 and Homebrew tools are found.
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"

# .env (gitignored, never committed) uses `export KEY=value` lines.
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

if [ -n "${JOBMONITOR_PYTHON:-}" ]; then
  PY="$JOBMONITOR_PYTHON"
elif [ -x venv/bin/python ]; then
  PY=venv/bin/python
else
  PY=python3
fi

echo "=== job monitor run $(date '+%Y-%m-%d %H:%M:%S %Z') using $("$PY" --version 2>&1) ==="

if [ "${JOBMONITOR_GIT_SYNC:-0}" = "1" ]; then
  # Start from the latest seen_jobs.json so a run on another machine (or a
  # manual edit pushed from elsewhere) isn't re-reported or overwritten.
  git pull --rebase --autostash
fi

"$PY" main.py
"$PY" jobradar_build.py

if [ "${JOBMONITOR_GIT_SYNC:-0}" = "1" ]; then
  git add data reports
  if git diff --cached --quiet; then
    echo "No changes to commit."
  else
    git commit -m "Daily job monitor run $(date -u +'%Y-%m-%d %H:%M UTC') (local)"
    for i in 1 2 3; do
      if git push; then
        break
      fi
      if [ "$i" = 3 ]; then
        echo "Push failed 3 times; the commit stays local and goes up with the next run." >&2
        exit 1
      fi
      echo "Push rejected (attempt $i/3), pulling and retrying..."
      git pull --rebase
    done
  fi
fi

echo "=== done $(date '+%H:%M:%S') ==="
