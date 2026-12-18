#!/usr/bin/env bash
# Сборка «Мое_ютуб» для iPad 1 (iOS 5.1.1, armv7) на Linux.
# Нужно: clang, iPhoneOS9.3.sdk (theos/sdks), ld64 (cctools-port, собранный с libtapi), ldid (по желанию).
set -euo pipefail
cd "$(dirname "$0")"
VERSION="$(cat ../VERSION)"
SDK="${SDK:?укажите SDK=/путь/к/iPhoneOS9.3.sdk}"
LD64="${LD64:?укажите LD64=/путь/к/arm-apple-darwin11-ld (или ld64)}"
OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/obj" "$OUT/gen" "$OUT/MoeYoutube.app"
printf '#define MY_APP_VERSION @"%s"\n' "$VERSION" > "$OUT/gen/MYVersion.h"

CFLAGS="-target armv7-apple-ios5.0 -mcpu=cortex-a8 -isysroot $SDK -miphoneos-version-min=5.0 \
 -fobjc-arc -fobjc-runtime=ios-5.0 -fno-objc-convert-messages-to-runtime-calls \
 -I$OUT/gen -ISources -Wall -Wno-deprecated-declarations -O2"
for f in Sources/*.m; do clang $CFLAGS -c "$f" -o "$OUT/obj/$(basename "$f" .m).o"; done

"$LD64" -arch armv7 -ios_version_min 5.0 -syslibroot "$SDK" -L"$SDK/usr/lib" \
  -framework UIKit -framework Foundation -framework CoreGraphics -framework MediaPlayer \
  -framework QuartzCore -framework AVFoundation -framework CoreFoundation -framework CFNetwork -lobjc -lSystem \
  -headerpad 0x400 -flat_namespace -undefined dynamic_lookup "$SDK/usr/lib/crt1.3.1.o" \
  "$OUT"/obj/*.o -o "$OUT/MoeYoutube.app/MoeYoutube"

cp Resources/Info.plist Resources/*.png "$OUT/MoeYoutube.app/"
sed -i "s#<string>0.1.0</string>#<string>$VERSION</string>#g" "$OUT/MoeYoutube.app/Info.plist"
if command -v ldid >/dev/null; then ldid -S "$OUT/MoeYoutube.app/MoeYoutube"; else python3 tools/fakesign.py "$OUT/MoeYoutube.app/MoeYoutube" com.moe.youtube; fi

# --- .ipa (для установки через iFile/Filza/AppSync) ---
rm -rf "$OUT/ipa"; mkdir -p "$OUT/ipa/Payload"; cp -R "$OUT/MoeYoutube.app" "$OUT/ipa/Payload/"
(cd "$OUT/ipa" && zip -qr -X "../../Moe_youtube_ipad1_v${VERSION}.ipa" Payload)
echo "Готово: ios/Moe_youtube_ipad1_v${VERSION}.ipa"

# --- пакет .deb для Cydia / dpkg ---
P="$OUT/deb"; mkdir -p "$P/DEBIAN" "$P/Applications"
cp -R "$OUT/MoeYoutube.app" "$P/Applications/"
cat > "$P/DEBIAN/control" <<CTL
Package: com.moe.youtube
Name: Мое_ютуб
Version: $VERSION
Architecture: iphoneos-arm
Description: YouTube-клиент для iPad 1, работает через свой сервер на ПК
Maintainer: Moe
Author: Moe
Section: Multimedia
Depends: firmware (>= 5.0)
CTL
cat > "$P/DEBIAN/postinst" <<'PST'
#!/bin/sh
chmod 755 /Applications/MoeYoutube.app/MoeYoutube
command -v ldid >/dev/null 2>&1 && ldid -S /Applications/MoeYoutube.app/MoeYoutube
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
cat > "$P/DEBIAN/postrm" <<'PST'
#!/bin/sh
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/postrm" "$P/Applications/MoeYoutube.app/MoeYoutube"
# gzip — потому что старый dpkg на iOS 5 не читает xz/zstd
dpkg-deb --root-owner-group -Zgzip -b "$P" "Moe_youtube_ipad1_v${VERSION}.deb"
echo "Готово: ios/Moe_youtube_ipad1_v${VERSION}.deb"
