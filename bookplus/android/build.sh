#!/bin/sh
# Сборка APK без Gradle. Нужны: JDK, Android SDK (build-tools 35, platform android-35), ключ подписи.
# SDK_BT=…/build-tools/35.x SDK_JAR=…/android.jar KEYSTORE=debug.jks KEYPASS=android sh build.sh out.apk
set -e
OUT=$(realpath -m "$1")
cd "$(dirname "$0")"
VN=$(tr -d '\r\n ' < VERSION)
# версия 0.1.0-alpha -> код 1000 (0*10000 + 1*100 + 0)*10 ... берём число из первых трёх частей
VC=$(echo "$VN" | sed 's/-.*//' | awk -F. '{print $1*10000+$2*100+$3}')
T=$(mktemp -d)
mkdir -p "$T/src/kz/drakkkkon/bookplus"
cp src/kz/drakkkkon/bookplus/*.java "$T/src/kz/drakkkkon/bookplus/"
sed -i "s/@VN@/$VN/g" "$T/src/kz/drakkkkon/bookplus/BuildConfigStub.java"
sed "s/@VC@/$VC/; s/@VN@/$VN/" AndroidManifest.xml > "$T/AndroidManifest.xml"
"$SDK_BT/aapt2" compile --dir res -o "$T/res.zip"
"$SDK_BT/aapt2" link -o "$T/base.apk" -I "$SDK_JAR" --manifest "$T/AndroidManifest.xml" --java "$T/gen" "$T/res.zip"
mkdir "$T/classes" "$T/dex"
javac -encoding utf-8 --release 11 -classpath "$SDK_JAR" -d "$T/classes" "$T"/src/kz/drakkkkon/bookplus/*.java "$T/gen/kz/drakkkkon/bookplus/R.java"
"$SDK_BT/d8" --release --min-api 24 --lib "$SDK_JAR" --output "$T/dex" $(find "$T/classes" -name '*.class')
(cd "$T/dex" && zip -q "$T/base.apk" classes.dex)
# страницы программы кладём внутрь APK (папка assets)
mkdir "$T/pk" && cp -r assets "$T/pk/assets" && (cd "$T/pk" && zip -q -r "$T/base.apk" assets)
"$SDK_BT/zipalign" -f -p 4 "$T/base.apk" "$T/aligned.apk"
"$SDK_BT/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KEYPASS --out "$OUT" "$T/aligned.apk"
"$SDK_BT/apksigner" verify "$OUT"
rm -rf "$T" "$OUT.idsig"
echo "Готово: $OUT (версия $VN, код $VC)"
