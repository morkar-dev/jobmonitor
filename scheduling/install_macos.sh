#!/bin/bash
# Installs (or reinstalls) the daily launchd job that runs run_daily.sh.
#
#   ./scheduling/install_macos.sh            # daily at 09:00 local time
#   ./scheduling/install_macos.sh 7 30       # daily at 07:30
#   ./scheduling/install_macos.sh --uninstall
#
# Times are the Mac's local time (Israel time if the Mac is set to it), so
# there's no UTC/DST conversion to think about. If the Mac is asleep at
# that time, launchd runs the job when it wakes; if it's shut down, that
# day is skipped. Output goes to logs/run_daily.log in the repo.
set -euo pipefail

LABEL="com.jobmonitor.daily"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
REPO="$(cd "$(dirname "$0")/.." && pwd)"

if [ "${1:-}" = "--uninstall" ]; then
  launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"
  echo "Removed $LABEL."
  exit 0
fi

HOUR="${1:-9}"
MINUTE="${2:-0}"

mkdir -p "$HOME/Library/LaunchAgents" "$REPO/logs"
chmod +x "$REPO/run_daily.sh"

cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$REPO/run_daily.sh</string>
  </array>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>$HOUR</integer>
    <key>Minute</key><integer>$MINUTE</integer>
  </dict>
  <key>StandardOutPath</key><string>$REPO/logs/run_daily.log</string>
  <key>StandardErrorPath</key><string>$REPO/logs/run_daily.log</string>
</dict>
</plist>
PLIST

plutil -lint "$PLIST" >/dev/null
launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST"

printf 'Installed %s: daily at %02d:%02d, running %s/run_daily.sh\n' "$LABEL" "$HOUR" "$MINUTE" "$REPO"
echo "Run it now to test:  launchctl kickstart $DOMAIN/$LABEL"
echo "Then check:          tail -f \"$REPO/logs/run_daily.log\""
