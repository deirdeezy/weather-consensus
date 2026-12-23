#!/bin/bash
# Keeps Cedar Sky on this Mac up to date: when main has a new version of the app, builds it here and installs it.
# Run by launchd (install.sh). Needs Xcode and the signing file of a developer's own checkout.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HOME_DIR="${CEDAR_HOME:-$HOME/Library/Application Support/CedarSkyUpdater}"
REPO="${CEDAR_REPO:-https://github.com/deirdeezy/weather-consensus.git}"
APP="${CEDAR_APP:-/Applications/Cedar Sky.app}"
SIGNING="$HOME_DIR/Signing.local.xcconfig"
say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }

mkdir -p "$HOME_DIR"; cd "$HOME_DIR"
if ! mkdir lock 2>/dev/null; then
  if [ -n "$(find lock -maxdepth 0 -mmin +60)" ]; then rmdir lock; mkdir lock; else exit 0; fi
fi
trap 'rmdir "$HOME_DIR/lock" 2>/dev/null || true' EXIT

[ -d src/.git ] || git clone -q --depth 1 --branch main "$REPO" src
git -C src fetch -q --depth 1 origin main || { say "no connection, trying again later"; exit 0; }
new=$(git -C src rev-parse FETCH_HEAD:ios)
[ -d "$APP" ] && [ "$new" = "$(cat installed 2>/dev/null || true)" ] && exit 0
[ "$new" = "$(cat failed 2>/dev/null || true)" ] && exit 0  # wait for a version that builds

# A build uses a lot of power: not on a low battery.
charge=$(pmset -g batt | grep -Eo '[0-9]+%' | head -1 | tr -d % || true)
if pmset -g batt | grep -q "Battery Power" && [ "${charge:-100}" -lt 40 ]; then exit 0; fi

git -C src reset -q --hard FETCH_HEAD
cp "$SIGNING" src/ios/Config/Signing.local.xcconfig
say "building $(git -C src rev-parse --short HEAD)"
if ! nice -n 10 xcodebuild -project src/ios/WeatherConsensus.xcodeproj -scheme WeatherConsensusMac -configuration Release \
    -destination "platform=macOS" -derivedDataPath build -skipMacroValidation ${CEDAR_BUILD_ARGS:-} build > build.log 2>&1; then
  echo "$new" > failed; say "build failed, the installed app is unchanged"; grep "error:" build.log | sort -u | head -5; exit 1
fi
built=$(ls -d build/Build/Products/Release/*.app | head -1)
codesign --verify --deep --strict "$built"

rm -rf "$HOME_DIR/new.app"; ditto "$built" "$HOME_DIR/new.app"
running=""; pgrep -qf "$APP/Contents/MacOS/" && running=1
[ -z "$running" ] || { pkill -f "$APP/Contents/MacOS/" || true; sleep 2; }  # a plain stop: no permission pop-up
rm -rf "$HOME_DIR/previous.app"
[ ! -d "$APP" ] || mv "$APP" "$HOME_DIR/previous.app"
if ! mv "$HOME_DIR/new.app" "$APP"; then
  [ ! -d "$HOME_DIR/previous.app" ] || mv "$HOME_DIR/previous.app" "$APP"
  say "could not install, the old app is back"; exit 1
fi
echo "$new" > installed
pkill -x MacWeatherWidget || true  # the widgets start again from the new app
[ -z "$running" ] || open "$APP"
say "installed $(git -C src rev-parse --short HEAD)"
