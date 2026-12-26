#!/bin/bash
# Builds Paper-Depot-Dashboard.app next to this repo folder (run again after moving the repo).
set -e
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY="$(command -v python3)"
APP="$(dirname "$HERE")/Paper-Depot-Dashboard.app"  # next to the repo folder, inside ~/Claude/Paper Trading
TMP="$(mktemp -d)"

# 1. Bundle skeleton with the launcher script.
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$HERE/app/launch.sh" "$APP/Contents/Resources/launch.sh"
sed -e "s|__REPO__|$HERE|" -e "s|__PYTHON__|$PY|" "$APP/Contents/Resources/launch.sh" > "$TMP/launch.sh" && mv "$TMP/launch.sh" "$APP/Contents/Resources/launch.sh"
sed "s|__SCRIPT__|$APP/Contents/Resources/launch.sh|" "$HERE/app/launcher.c" > "$TMP/launcher.c"
clang -O2 -o "$APP/Contents/MacOS/launch" "$TMP/launcher.c"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Paper-Depot</string>
  <key>CFBundleIdentifier</key><string>local.paper-depot</string>
  <key>CFBundleExecutable</key><string>launch</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
  <key>LSUIElement</key><false/>
</dict></plist>
PLIST

# 2. Icon from app/icon.png.
ICS="$TMP/AppIcon.iconset"; mkdir -p "$ICS"
for s in 16 32 128 256 512; do
  sips -z $s $s "$HERE/app/icon.png" --out "$ICS/icon_${s}x${s}.png" > /dev/null
  s2=$((s*2)); sips -z $s2 $s2 "$HERE/app/icon.png" --out "$ICS/icon_${s}x${s}@2x.png" > /dev/null
done
iconutil -c icns "$ICS" -o "$APP/Contents/Resources/AppIcon.icns"
touch "$APP"
rm -rf "$TMP"
echo "Installed: $APP"
echo "Ziehe die App aus $(dirname "$HERE") mit der Maus in die Dock."
