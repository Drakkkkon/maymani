#!/usr/bin/env python3
"""Собирает updates/allegro_personal.json из публичной папки Google Диска «Аллегро APK».
Файлы называются Allegro_personal_v<номер>.apk (номер сборки растёт). Папка: updates/allegro_personal_folder.txt."""
import json, re, sys, urllib.request, datetime
root = sys.argv[1] if len(sys.argv) > 1 else "."
folder = open(f"{root}/updates/allegro_personal_folder.txt").read().strip()
req = urllib.request.Request(f"https://drive.google.com/embeddedfolderview?id={folder}#list", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
items = re.findall(r'<a href="https://drive.google.com/file/d/([\w-]+)/view[^"]*"[^>]*>.*?flip-entry-title">([^<]+)<', html, re.S)
builds = []
for fid, name in items:
    m = re.search(r"_v(\d+)(?:[_-]([\d.]+))?.*\.apk$", name, re.I)
    if not m:
        continue
    builds.append({"build": int(m.group(1)), "version": m.group(2) or "", "file": name, "id": fid,
                   "url": f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"})
builds.sort(key=lambda b: -b["build"])
out = {"folder": f"https://drive.google.com/drive/folders/{folder}", "builds": builds, "latest": builds[0] if builds else None}
path = f"{root}/updates/allegro_personal.json"
try:
    old = json.load(open(path))
except Exception:
    old = None
if old is None or {k: v for k, v in old.items() if k != "updated"} != out:
    out["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    json.dump(out, open(path, "w"), ensure_ascii=False, indent=1)
    print("обновлено:", [b["file"] for b in builds])
else:
    print("без изменений")
