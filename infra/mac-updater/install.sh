#!/bin/bash
# One-time setup of the Cedar Sky updater on a Mac that already has a signing file. Remove it again with:
#   launchctl bootout gui/$(id -u)/com.cedarsky.updater; rm ~/Library/LaunchAgents/com.cedarsky.updater.plist
set -euo pipefail
LABEL=com.cedarsky.updater
DIR="$HOME/Library/Application Support/CedarSkyUpdater"
SIGNING="$HOME/Developer/weather-consensus/ios/Config/Signing.local.xcconfig"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
[ -f "$SIGNING" ] || { echo "STOP: no signing file here. Is this the MacBook?"; exit 1; }
mkdir -p "$DIR" "$HOME/Library/LaunchAgents"
cp "$SIGNING" "$DIR/"
curl -fsSL https://raw.githubusercontent.com/deirdeezy/weather-consensus/main/infra/mac-updater/update.sh -o "$DIR/update.sh"
chmod 700 "$DIR/update.sh"
rm -f "$DIR/failed"
cat > "$PLIST" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$LABEL</string>
<key>ProgramArguments</key><array><string>/bin/bash</string><string>$DIR/update.sh</string></array>
<key>RunAtLoad</key><true/>
<key>StartInterval</key><integer>900</integer>
<key>StandardOutPath</key><string>$DIR/updater.log</string>
<key>StandardErrorPath</key><string>$DIR/updater.log</string>
</dict></plist>
XML
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Building Cedar Sky for the first time, a few minutes..."
for _ in $(seq 180); do
  sleep 5
  if [ -f "$DIR/installed" ] && [ ! -d "$DIR/lock" ]; then
    [ ! -d "/Applications/Weather Consensus.app" ] || mv "/Applications/Weather Consensus.app" "$HOME/.Trash/Weather Consensus $(date +%H%M%S).app"
    open "/Applications/Cedar Sky.app"; echo "DONE: Cedar Sky is installed and will update itself from now on"; exit 0
  fi
  [ ! -f "$DIR/failed" ] || { echo "BUILD FAILED, nothing changed:"; tail -6 "$DIR/updater.log"; exit 1; }
done
echo "Still building. It will finish by itself; see $DIR/updater.log"
