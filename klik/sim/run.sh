#!/usr/bin/env bash
# Симулятор баланса на настоящей логике игры. Пример: ./run.sh 30   (30 игровых суток)
set -euo pipefail
cd "$(dirname "$0")"
S=../app/src/main/java/kz/klik/game
mkdir -p out
javac -encoding UTF-8 -Xlint:-options -d out $S/Economy.java $S/Content.java $S/Fmt.java $S/L.java $S/En.java $S/History.java Sim.java
java -Dstdout.encoding=UTF-8 -cp out kz.klik.game.Sim "$@"
