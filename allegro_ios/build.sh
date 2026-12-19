#!/usr/bin/env bash
# Сборка «Аллегро» для iPad 1 (iOS 5.1.1, armv7) на Linux: clang + ld64 (cctools-port с libtapi) + fakesign.
set -euo pipefail
cd "$(dirname "$0")"
VERSION="$(tr -d '\r\n ' < VERSION)"
SDK="${SDK:?укажите SDK=/путь/к/iPhoneOS9.3.sdk}"
LD64="${LD64:?укажите LD64=/путь/к/arm-apple-darwin11-ld}"
OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/obj" "$OUT/gen" "$OUT/Allegro.app"
printf '#define MY_APP_VERSION @"%s"\n' "$VERSION" > "$OUT/gen/MYVersion.h"
CFLAGS="-target armv7-apple-ios5.0 -mcpu=cortex-a8 -isysroot $SDK -miphoneos-version-min=5.0 \
 -fobjc-arc -fobjc-runtime=ios-5.0 -fno-objc-convert-messages-to-runtime-calls \
 -include $OUT/gen/MYVersion.h -ISources -Wall -Wno-deprecated-declarations -O2"
for f in Sources/*.m; do clang $CFLAGS -c "$f" -o "$OUT/obj/$(basename "$f" .m).o"; done
"$LD64" -arch armv7 -ios_version_min 5.0 -syslibroot "$SDK" -L"$SDK/usr/lib" \
  -framework UIKit -framework Foundation -framework CoreGraphics -framework QuartzCore \
  -framework AVFoundation -framework CoreFoundation -lobjc -lSystem \
  -headerpad 0x400 -flat_namespace -undefined dynamic_lookup "$SDK/usr/lib/crt1.3.1.o" \
  "$OUT"/obj/*.o -o "$OUT/Allegro.app/Allegro"
cp Resources/Info.plist Resources/*.png "$OUT/Allegro.app/"
cp -R Resources/data "$OUT/Allegro.app/data"; cp -R Resources/gfx "$OUT/Allegro.app/gfx"
sed -i "s#<string>0.1.0</string>#<string>$VERSION</string>#g" "$OUT/Allegro.app/Info.plist"
if command -v ldid >/dev/null; then ldid -S "$OUT/Allegro.app/Allegro"; else python3 tools/fakesign.py "$OUT/Allegro.app/Allegro" com.moe.allegro; fi
rm -rf "$OUT/ipa"; mkdir -p "$OUT/ipa/Payload"; cp -R "$OUT/Allegro.app" "$OUT/ipa/Payload/"
(cd "$OUT/ipa" && zip -qr -X "../../Allegro_ipad1_v${VERSION}.ipa" Payload)
echo "Готово: Allegro_ipad1_v${VERSION}.ipa"
P="$OUT/deb"; mkdir -p "$P/DEBIAN" "$P/Applications"
cp -R "$OUT/Allegro.app" "$P/Applications/"
cat > "$P/DEBIAN/control" <<CTL
Package: com.moe.allegro
Name: Аллегро
Version: $VERSION
Architecture: iphoneos-arm
Description: Ритм-игра с классической музыкой для iPad 1
Maintainer: Moe
Author: Moe
Section: Games
Depends: firmware (>= 5.0)
CTL
cat > "$P/DEBIAN/postinst" <<'PST'
#!/bin/sh
chmod 755 /Applications/Allegro.app/Allegro
command -v ldid >/dev/null 2>&1 && ldid -S /Applications/Allegro.app/Allegro
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
cat > "$P/DEBIAN/postrm" <<'PST'
#!/bin/sh
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/postrm" "$P/Applications/Allegro.app/Allegro"
dpkg-deb --root-owner-group -Zgzip -b "$P" "Allegro_ipad1_v${VERSION}.deb"
echo "Готово: Allegro_ipad1_v${VERSION}.deb"
