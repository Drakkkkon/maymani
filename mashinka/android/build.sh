#!/bin/sh
# Сборка APK без Gradle. Нужны: JDK 17+, Android SDK (build-tools 35, platform android-35) и ключ подписи (на GitHub не хранится).
# SDK_BT=…/build-tools/35.0.0 SDK_JAR=…/android-35/android.jar KEYSTORE=…/mashinka.jks KEYPASS=… sh build.sh out.apk
set -e
OUT=$(realpath -m "$1"); cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
"$SDK_BT/aapt2" compile --dir res -o "$T/res.zip"
"$SDK_BT/aapt2" link -o "$T/base.apk" -I "$SDK_JAR" --manifest AndroidManifest.xml -A ../core --java "$T/gen" "$T/res.zip"
mkdir "$T/classes" "$T/dex"
javac -encoding utf-8 --release 11 -classpath "$SDK_JAR" -d "$T/classes" src/kz/drakkkkon/mashinka/*.java
"$SDK_BT/d8" --release --min-api 26 --lib "$SDK_JAR" --output "$T/dex" $(find "$T/classes" -name '*.class')
(cd "$T/dex" && zip -q "$T/base.apk" classes.dex)
"$SDK_BT/zipalign" -f -p 4 "$T/base.apk" "$T/aligned.apk"
"$SDK_BT/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KEYPASS --out "$OUT" "$T/aligned.apk"
"$SDK_BT/apksigner" verify --print-certs "$OUT"; rm -f "$OUT.idsig"; echo "Готово: $OUT"
