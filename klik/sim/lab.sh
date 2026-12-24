#!/usr/bin/env bash
# Лаборатория баланса: ./lab.sh perks 90   (опыты: styles perks perk1 runs relics relic1 gems shop guests buy misc climb; второе число — игровые сутки)
# SRC — другая папка с исходниками игры, чтобы сравнить версии одним и тем же игроком.
set -euo pipefail
cd "$(dirname "$0")"
S="${SRC:-../app/src/main/java/kz/klik/game}"
O="out/lab$(echo "$S" | cksum | cut -d' ' -f1)"
mkdir -p "$O"
javac -encoding UTF-8 -Xlint:-options -d "$O" $S/Economy.java $S/Content.java $S/Fmt.java $S/L.java $S/En.java $S/History.java Sim.java Lab.java
java -Dstdout.encoding=UTF-8 -XX:+UseSerialGC -cp "$O" kz.klik.game.Lab "$@"
