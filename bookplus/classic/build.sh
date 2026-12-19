#!/usr/bin/env bash
# Сборка Book Plus Classic для iPad 1 (iOS 5.1.1, armv7) на Linux: clang + ld64.lld + fakesign.
# Нужно: clang, ld64 (cctools-port с libtapi; LD64=путь к arm-apple-darwin11-ld), dpkg-deb, python3, SDK=путь к iPhoneOS9.3.sdk (github.com/theos/sdks).
set -euo pipefail
cd "$(dirname "$0")"
VERSION="$(tr -d '\r\n ' < VERSION)"
SDK="${SDK:?укажите SDK=/путь/к/iPhoneOS9.3.sdk}"
LD="${LD64:?укажите LD64=/путь/к/arm-apple-darwin11-ld}"
OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/obj" "$OUT/gen" "$OUT/BookPlus.app"
printf '#define MY_APP_VERSION @"%s"\n' "$VERSION" > "$OUT/gen/MYVersion.h"
CFLAGS="-target armv7-apple-ios5.0 -mcpu=cortex-a8 -isysroot $SDK -miphoneos-version-min=5.0 \
 -fobjc-arc -fobjc-runtime=ios-5.0 -fno-objc-convert-messages-to-runtime-calls \
 -I$OUT/gen -ISources -Wall -Wno-deprecated-declarations -Wno-enum-conversion -O2"
for f in Sources/*.m; do clang $CFLAGS -c "$f" -o "$OUT/obj/$(basename "$f" .m).o"; done
"$LD" -arch armv7 -ios_version_min 5.0 -syslibroot "$SDK" -L"$SDK/usr/lib" \
  -framework UIKit -framework Foundation -framework CoreGraphics -framework QuartzCore -framework CoreFoundation \
  -lobjc -lSystem -headerpad 0x400 -flat_namespace -undefined dynamic_lookup "$SDK/usr/lib/crt1.3.1.o" \
  "$OUT"/obj/*.o -o "$OUT/BookPlus.app/BookPlus"
cp Resources/*.png "$OUT/BookPlus.app/"
sed "s#@VERSION@#$VERSION#g" Resources/Info.plist > "$OUT/BookPlus.app/Info.plist"
python3 tools/fakesign.py "$OUT/BookPlus.app/BookPlus" kz.drakkkkon.bookplus.classic
rm -rf "$OUT/ipa"; mkdir -p "$OUT/ipa/Payload"; cp -R "$OUT/BookPlus.app" "$OUT/ipa/Payload/"
(cd "$OUT/ipa" && zip -qr -X "../../BookPlus_Classic_ipad1_v${VERSION}.ipa" Payload)
P="$OUT/deb"; mkdir -p "$P/DEBIAN" "$P/Applications"; cp -R "$OUT/BookPlus.app" "$P/Applications/"
cat > "$P/DEBIAN/control" <<CTL
Package: kz.drakkkkon.bookplus.classic
Name: Book+
Version: $VERSION
Architecture: iphoneos-arm
Description: Book Plus Classic: упаковка заказов на iPad 1, работает с программой Book Plus Windows
Maintainer: Drakkkkon
Author: Drakkkkon
Section: Utilities
Depends: firmware (>= 5.0)
CTL
cat > "$P/DEBIAN/postinst" <<'PST'
#!/bin/sh
chmod 755 /Applications/BookPlus.app/BookPlus
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
cat > "$P/DEBIAN/postrm" <<'PST'
#!/bin/sh
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/postrm" "$P/Applications/BookPlus.app/BookPlus"
dpkg-deb --root-owner-group -Zgzip -b "$P" "$OUT/BookPlus_Classic_ipad1_v${VERSION}.deb"
echo "Готово: $OUT/BookPlus_Classic_ipad1_v${VERSION}.ipa и .deb"
