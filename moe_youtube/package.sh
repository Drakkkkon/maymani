#!/usr/bin/env bash
# Сборка всех архивов Мое_ютуб. Нужны: ios/build уже собран (ios/build.sh), embeddable Python в /tmp/win/pyembed.zip
set -euo pipefail
cd "$(dirname "$0")"
VER="$(cat VERSION)"
OUT=/tmp/out; mkdir -p "$OUT"; T=$(mktemp -d)

bom() { printf '\xef\xbb\xbf' > "$2"; cat "$1" >> "$2"; }

# --- Windows: переносная папка со встроенным Python ---
W="$T/Moe_youtube_server"; mkdir -p "$W/python"
unzip -q /tmp/win/pyembed.zip -d "$W/python"
cp server/moe_youtube_server.py "$W/"
sed 's/$/\r/' pkg/windows/start.bat > "$W/start.bat"
bom pkg/windows/README_Windows.txt "$W/README_Windows.txt"
(cd "$T" && rm -f "$OUT/Moe_youtube_server_windows_v$VER.zip" && zip -qr -X "$OUT/Moe_youtube_server_windows_v$VER.zip" Moe_youtube_server)

# --- Android (Termux) ---
A="$T/Moe_youtube_server_android"; mkdir -p "$A"
cp server/moe_youtube_server.py pkg/android/install.sh pkg/android/start.sh "$A/"
bom pkg/android/README_Android.txt "$A/README_Android.txt"
(cd "$T" && rm -f "$OUT/Moe_youtube_server_android_v$VER.zip" && zip -qr -X "$OUT/Moe_youtube_server_android_v$VER.zip" Moe_youtube_server_android)

# --- iPad ---
for f in ios/Moe_youtube_ipad1_v*.ipa ios/Moe_youtube_ipad1_v*.deb; do [ -f "$f" ] && cp "$f" "$OUT/"; done  # приложение для iPad не менялось: остаётся 0.3.0

# --- исходники ---
S="$T/Moe_youtube"; mkdir -p "$S"
cp -R VERSION README.md server ui tests tools pkg .github package.sh "$S/"
mkdir -p "$S/ios" && cp -R ios/Sources ios/Resources ios/tools ios/build.sh "$S/ios/"
find "$S" -name "__pycache__" -prune -exec rm -rf {} \; 2>/dev/null || true
(cd "$T" && rm -f "$OUT/Moe_youtube_source_v$VER.zip" && zip -qr -X "$OUT/Moe_youtube_source_v$VER.zip" Moe_youtube)
rm -rf "$T"
ls -la "$OUT" | grep "v$VER"
