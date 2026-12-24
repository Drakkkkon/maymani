#!/usr/bin/env bash
# Сборка Клика для Windows: игра из ../klik + оболочка из src. Результат: out/klik.jar (внутри всё нужное, кроме Java).
# Нужны: JDK 17+, библиотека org.json (по умолчанию lib/json.jar; путь можно задать переменной JSON_JAR).
set -euo pipefail
cd "$(dirname "$0")"
JSON_JAR="$(realpath "${JSON_JAR:-lib/json.jar}")"
SHARED=../klik/app/src/main/java/kz/klik/game
rm -rf out && mkdir -p out/classes
javac -encoding UTF-8 --release 17 -Xlint:-options -d out/classes -cp "$JSON_JAR" \
  $(find src -name '*.java') \
  $(for f in Economy Store Theme Content World GameView Cloud CloudSync Keeper SaveFile History Report Goals Fmt L En; do echo $SHARED/$f.java; done)
mkdir -p out/classes/sfx
cp res/*.wav out/classes/sfx/
mkdir -p out/classes/fonts
cp res/fonts/*.ttf res/fonts/*.txt out/classes/fonts/
cp klik.png out/classes/klik.png
cp res/icons.json out/classes/icons.json
(cd out/classes && jar xf "$JSON_JAR" && rm -rf META-INF)
jar --create --file out/klik.jar --main-class kz.klik.game.WinMain -C out/classes .
echo "готово: out/klik.jar"
