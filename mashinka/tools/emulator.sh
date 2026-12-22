#!/bin/sh
# Проверка APK в эмуляторе: печать касаниями, каретка, меню, перезапуск. Снимки — папка shots.
P=kz.drakkkkon.mashinka
adb install -r test.apk; adb logcat -c
adb shell settings put secure immersive_mode_confirmations confirmed
adb shell settings put global hide_error_dialogs 1; sleep 20
adb shell am start -W -n $P/.MainActivity; sleep 6
S=$(adb shell wm size | tr -dc '0-9x\n' | tail -1); W=${S%x*}; H=${S#*x}; D=$(adb shell wm density | tr -dc '0-9\n' | tail -1); echo "$W $H $D"
# высота клавиатуры в css-пикселях: ряд = 6,2% высоты (38..58), плюс 34
KEY() { python3 - "$1" "$2" "$W" "$H" "$D" <<'PY'
import sys
c,r,W,H,D=float(sys.argv[1]),int(sys.argv[2]),*map(int,sys.argv[3:]);k=D/160;h=max(38,min(58,round(H/k*.062)));top=H/k-(h*4+34)+16
print(int(c*W),int((top+h*(r+.5))*k))
PY
}
tap() { adb shell input tap $(KEY $1 $2); sleep 0.3; }
adb exec-out screencap -p > shots/1.png
for x in 0.04 0.12 0.21 0.29 0.38; do tap $x 0; done; tap 0.62 3; tap 0.12 1; tap 0.95 2
adb exec-out screencap -p > shots/2.png
tap 0.14 3; sleep 1; tap 0.21 0; tap 0.29 0; tap 0.95 2; sleep 1
adb exec-out screencap -p > shots/3.png
tap 0.05 3; sleep 1; adb exec-out screencap -p > shots/4.png; sleep 5; adb exec-out screencap -p > shots/4b.png
adb shell input keyevent BACK; sleep 2; tap 0.05 3; sleep 1; adb exec-out screencap -p > shots/4c.png; adb shell input keyevent BACK; sleep 2; adb exec-out screencap -p > shots/4d.png
adb shell input keyevent BACK; sleep 1;  adb shell input keyevent HOME; sleep 1
adb shell am force-stop $P; adb shell am start -W -n $P/.MainActivity; sleep 5
adb exec-out screencap -p > shots/5.png
adb logcat -d | grep -E "$P|AndroidRuntime|chromium.*(ERROR|Uncaught)" | tail -40 > shots/log.txt
adb root; sleep 2; adb shell cat /data/data/$P/files/texts.json > shots/texts.json; cat shots/texts.json
