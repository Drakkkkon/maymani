#!/bin/bash
set -euo pipefail
xcodebuild -version
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path)
xcrun simctl list devices available -j > devices.json
udid=$(python3 -c 'import json; print(next(d["udid"] for k,ds in reversed(list(json.load(open("devices.json"))["devices"].items())) if "iOS" in k for d in ds if "iPad" in d["name"] and d["isAvailable"]))')
echo "iPad Simulator $udid"
mkdir -p Allegro.app captures
cp Info.plist *.jpg *.png Allegro.app/
xcrun --sdk iphonesimulator clang -isysroot "$sdk" -target "$(uname -m)-apple-ios15.0-simulator" -fobjc-arc -Wno-deprecated-declarations -framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics main.m -o Allegro.app/Allegro
codesign --force --sign - Allegro.app
xcrun simctl boot "$udid" || true
for i in {1..60}; do if xcrun simctl install "$udid" Allegro.app; then break; fi; sleep 3; done
for i in {1..20}; do if xcrun simctl launch "$udid" kz.allegro.preview --capture; then break; fi; sleep 3; done
docs="$(xcrun simctl get_app_container "$udid" kz.allegro.preview data)/Documents"
for i in {1..60}; do if test -f "$docs/ready"; then break; fi; sleep 1; done
ls -lh "$docs"
test -f "$docs/ready"
cp "$docs/"*.png captures/
