#!/usr/bin/env bash
# Сборка «iPad Comics» для iPad 1 (iOS 5.1.1, armv7) на Linux: clang + ld64 (cctools-port) + SDK iPhoneOS9.3 + псевдоподпись.
# Нужно: clang, python3, zip, dpkg-deb, SDK=/путь/к/iPhoneOS9.3.sdk, LD64=/путь/к/arm-apple-darwin11-ld.
set -euo pipefail
cd "$(dirname "$0")"
VERSION="$(tr -d '\r\n ' < VERSION)"
SDK="${SDK:?укажите SDK=/путь/к/iPhoneOS9.3.sdk}"
LD="${LD64:?укажите LD64=/путь/к/arm-apple-darwin11-ld}"
OUT=build; rm -rf "$OUT"; mkdir -p "$OUT/obj" "$OUT/gen" "$OUT/MoeComics.app"
printf '#define MC_APP_VERSION @"%s"\n' "$VERSION" > "$OUT/gen/MCVersion.h"

CFLAGS="-target armv7-apple-ios5.0 -mcpu=cortex-a8 -isysroot $SDK -miphoneos-version-min=5.0 \
 -fobjc-arc -fobjc-runtime=ios-5.0 -fno-objc-convert-messages-to-runtime-calls \
 -I$OUT/gen -ISources -Wall -Wno-deprecated-declarations -Wno-enum-conversion -O2"
for f in Sources/*.m; do clang $CFLAGS -c "$f" -o "$OUT/obj/$(basename "$f" .m).o"; done

"$LD" -arch armv7 -ios_version_min 5.0 -syslibroot "$SDK" -L"$SDK/usr/lib" \
  -framework UIKit -framework Foundation -framework CoreGraphics -framework QuartzCore -framework ImageIO \
  -framework CoreFoundation -lobjc -lz -lSystem -headerpad 0x400 -flat_namespace -undefined dynamic_lookup "$SDK/usr/lib/crt1.3.1.o" \
  "$OUT"/obj/*.o -o "$OUT/MoeComics.app/MoeComics"

cp Resources/*.png "$OUT/MoeComics.app/"
sed "s#@VERSION@#$VERSION#g" Resources/Info.plist > "$OUT/MoeComics.app/Info.plist"
python3 tools/fakesign.py "$OUT/MoeComics.app/MoeComics" kz.drakkkkon.comics
chmod 755 "$OUT/MoeComics.app/MoeComics"

# --- .ipa (для iFile/Filza/AppSync) ---
rm -rf "$OUT/ipa"; mkdir -p "$OUT/ipa/Payload"; cp -R "$OUT/MoeComics.app" "$OUT/ipa/Payload/"
(cd "$OUT/ipa" && zip -qr -X "../iPadComics_ipad1_v${VERSION}.ipa" Payload)
echo "Готово: $OUT/iPadComics_ipad1_v${VERSION}.ipa"

# --- .deb для Cydia / dpkg ---
P="$OUT/deb"; mkdir -p "$P/DEBIAN" "$P/Applications"
cp -R "$OUT/MoeComics.app" "$P/Applications/"
cat > "$P/DEBIAN/control" <<CTL
Package: kz.drakkkkon.comics
Name: iPad Comics
Version: $VERSION
Architecture: iphoneos-arm
Description: Читалка комиксов (CBZ, PDF, папки с картинками) для iPad 1 (iOS 5): список и обложки, разворот, манга, книги с компьютера по Wi-Fi
Maintainer: Drakkkkon
Author: Drakkkkon
Section: Books
Depends: firmware (>= 5.0)
CTL
cat > "$P/DEBIAN/postinst" <<'PST'
#!/bin/sh
chmod 755 /Applications/MoeComics.app/MoeComics
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
cat > "$P/DEBIAN/postrm" <<'PST'
#!/bin/sh
command -v uicache >/dev/null 2>&1 && su mobile -c uicache >/dev/null 2>&1
exit 0
PST
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/postrm"
# gzip — старый dpkg на iOS 5 не читает xz/zstd
dpkg-deb --root-owner-group -Zgzip -b "$P" "$OUT/iPadComics_ipad1_v${VERSION}.deb"
echo "Готово: $OUT/iPadComics_ipad1_v${VERSION}.deb"
