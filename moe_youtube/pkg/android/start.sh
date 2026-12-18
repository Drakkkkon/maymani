#!/data/data/com.termux/files/usr/bin/sh
# Запуск сервера Мое_ютуб в Termux
cd "$(dirname "$0")"
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
python moe_youtube_server.py
