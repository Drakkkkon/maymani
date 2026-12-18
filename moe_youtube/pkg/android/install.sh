#!/data/data/com.termux/files/usr/bin/sh
# Установка сервера Мое_ютуб в Termux (Android). Запускать один раз: sh install.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
echo "== Устанавливаю Python, ffmpeg и nodejs (нужен интернет) =="
pkg update -y
pkg install -y python ffmpeg nodejs-lts
mkdir -p "$HOME/moe_youtube"
cp "$HERE/moe_youtube_server.py" "$HOME/moe_youtube/"
cp "$HERE/start.sh" "$HOME/moe_youtube/"
chmod +x "$HOME/moe_youtube/start.sh"
echo ""
echo "Готово. Чтобы запустить сервер, выполните:"
echo "    sh ~/moe_youtube/start.sh"
