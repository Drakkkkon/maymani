#!/usr/bin/env python3
"""Пишет update.json: по нему приложение скачивает новую версию игры.
Перед запуском поднимите VERSION и CODE в game.js и ?v= в index.html. Запуск: python3 tools/release.py"""
import hashlib, json, os, re
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
game = open('game.js', encoding='utf-8').read()
version = re.search(r"VERSION = '([^']+)'", game).group(1)
code = int(re.search(r'CODE = (\d+)', game).group(1))
files = ['index.html', 'style.css', 'data.js', 'africa.js', 'story.js', 'mm-account.js', 'game.js', 'icon.png']
for d in ('fonts', 'img', 'audio'):
    files += sorted(d + '/' + f for f in os.listdir(d))
# minShell: поднимать только когда изменился Java-код приложения и нужен новый APK
data = {'version': version, 'code': code, 'minShell': 10100,
        'files': {f: hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in files}}
json.dump(data, open('update.json', 'w'), indent=0)
print(version, code, len(files), 'файлов')
