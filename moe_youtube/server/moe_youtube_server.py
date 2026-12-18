#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Мое_ютуб — сервер 0.3.0

Работает на вашем ПК (или телефоне с Android через Termux). Ищет видео, готовит их
через yt-dlp в виде обычного mp4 (H.264 Main до 720p, 30 кадров + AAC — то, что умеет
железо iPad 1) и отдаёт на iPad по простому HTTP.

Что умеет:
  • поиск, вставка ссылки на видео/плейлист/канал, страница канала;
  • подписки на каналы (проверка раз в ~15 минут через публичные RSS-ленты YouTube),
    импорт подписок из Google Takeout без входа в аккаунт;
  • список «Смотреть позже»;
  • потоковый старт длинных видео (HLS) и «обычный» режим целиком (для скачивания на iPad);
  • режим «только звук»;
  • автопоиск сервера в сети (UDP) — адрес на iPad вводить не нужно;
  • самонастройка: докачивает ffmpeg, свежий yt-dlp и JS-движок (Windows), обновляет yt-dlp.

Все данные (подписки, «позже», кэш) лежат в папке рядом с программой — её можно
скопировать на флешку и запускать на другом ПК.

Для личного использования. Не открывайте этот порт в интернет.
"""
import csv
import glob
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

VERSION = "0.4.0"
PORT = int(os.environ.get("MOE_YT_PORT", "8765"))
DISCOVERY_PORT = int(os.environ.get("MOE_YT_DISCOVERY_PORT", "8766"))
MAX_CACHE_GB = float(os.environ.get("MOE_YT_CACHE_GB", "5"))
MAX_DURATION_SEC = int(os.environ.get("MOE_YT_MAX_MIN", "240")) * 60
STREAM_MIN_MIN = float(os.environ.get("MOE_YT_STREAM_MIN", "8"))  # видео от N минут стартуют потоком; 0 — выключить
STREAM_START_SEC = 20  # сколько секунд видео готовим до запуска плеера
POLL_MIN = float(os.environ.get("MOE_YT_POLL_MIN", "15"))  # как часто проверять подписки
SHOW_SHORTS = os.environ.get("MOE_YT_SHORTS", "0") == "1"
AUTO_UPDATE = os.environ.get("MOE_YT_AUTOUPDATE", "1") != "0"  # обновлять yt-dlp при запуске
APP_UPDATE = os.environ.get("MOE_YT_APP_UPDATE", "1") != "0"  # обновлять саму программу
UPDATE_URL = os.environ.get("MOE_YT_UPDATE_URL", "https://raw.githubusercontent.com/Drakkkkon/maymani/main/updates/youtube.json")
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
ALLOWED_QUALITY = (0, 360, 480, 720)  # 0 = только звук
DEFAULT_QUALITY = 720
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))


def pick_work_dir():
    """Где хранить кэш и данные: у установленной программы (exe) — всегда в профиле пользователя,
    чтобы обновление и удаление программы не трогали данные; иначе рядом с программой."""
    portable = os.environ.get("MOE_YT_PORTABLE") == "1"
    if getattr(sys, "frozen", False) and not portable:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "Moe_youtube")
        os.makedirs(d, exist_ok=True)
        return d
    try:
        t = os.path.join(APP_DIR, ".write_test")
        with open(t, "w") as f:
            f.write("1")
        os.remove(t)
        return APP_DIR
    except OSError:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "Moe_youtube")
        os.makedirs(d, exist_ok=True)
        return d


BASE_DIR = pick_work_dir()
WORK_DIR = BASE_DIR
CACHE_DIR = os.path.join(WORK_DIR, "cache")
DATA_DIR = os.path.join(WORK_DIR, "data")
LIB_DIR = os.path.join(WORK_DIR, "lib")
BIN_DIR = os.path.join(WORK_DIR, "bin")
for _d in (CACHE_DIR, DATA_DIR):
    os.makedirs(_d, exist_ok=True)

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")


# --------------------------------------------------------------------------
# Сеть: простые загрузки (для самонастройки и RSS)
# --------------------------------------------------------------------------
def http_get(url, timeout=20, headers=None):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def download_file(url, dest, label, sha256=None):
    """Скачивает файл с полосой прогресса в консоли и проверкой sha256 (если известна)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    h = hashlib.sha256()
    t0 = time.time()
    last = 0
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            if time.time() - last > 0.5:
                last = time.time()
                if total:
                    sys.stdout.write("\r    %s: %d%% (%d из %d МБ)   " % (label, got * 100 // total, got >> 20, total >> 20))
                else:
                    sys.stdout.write("\r    %s: %d МБ   " % (label, got >> 20))
                sys.stdout.flush()
    sys.stdout.write("\r    %s: готово (%d МБ, %d с)            \n" % (label, got >> 20, time.time() - t0))
    if sha256 and h.hexdigest().lower() != sha256.lower():
        try:
            os.remove(dest)
        except OSError:
            pass
        raise RuntimeError("контрольная сумма файла %s не совпала" % label)


# --------------------------------------------------------------------------
# Поиск внешних программ (ffmpeg, ffprobe, deno/node для yt-dlp)
# --------------------------------------------------------------------------
def find_tool(name):
    exe = name + (".exe" if os.name == "nt" else "")
    for d in (BIN_DIR, WORK_DIR, APP_DIR, os.path.join(APP_DIR, "bin")):
        p = os.path.join(d, exe)
        if os.path.isfile(p):
            return p
    return shutil.which(name)


FFMPEG = find_tool("ffmpeg")
FFPROBE = find_tool("ffprobe")


def refresh_tools():
    global FFMPEG, FFPROBE
    FFMPEG = find_tool("ffmpeg")
    FFPROBE = find_tool("ffprobe")


def js_runtimes():
    """yt-dlp нужен JS-движок для YouTube. Берём то, что найдём."""
    rt = {}
    for name in ("deno", "node", "bun"):
        p = find_tool(name)
        if p:
            rt[name] = {"path": p}
    return rt


def ydl_base_opts():
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 5,
        "remote_components": ["ejs:github"],
    }
    rt = js_runtimes()
    if rt:
        opts["js_runtimes"] = rt
    if FFMPEG:
        opts["ffmpeg_location"] = os.path.dirname(FFMPEG)
    cookies = None
    for d in (WORK_DIR, APP_DIR):
        p = os.path.join(d, "cookies.txt")
        if os.path.isfile(p):
            cookies = p
            break
    if cookies:
        opts["cookiefile"] = cookies
    return opts


# --------------------------------------------------------------------------
# Самонастройка: yt-dlp (колёса с PyPI), ffmpeg и deno (только Windows)
# --------------------------------------------------------------------------
def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def wheel_version(path):
    return os.path.basename(path).split("-")[1]


def pypi_info(pkg):
    data = json.loads(http_get("https://pypi.org/pypi/%s/json" % pkg, 20).decode("utf-8"))
    ver = data["info"]["version"]
    for f in data.get("urls", []):
        if f.get("packagetype") == "bdist_wheel" and f["filename"].endswith("-py3-none-any.whl"):
            return ver, f["url"], f["digests"]["sha256"], f["filename"]
    raise RuntimeError("нет подходящего файла на PyPI для " + pkg)


def ensure_wheel(pkg, prefix, check_online=True):
    """Держит свежий pure-python wheel в папке lib и ставит его в начало sys.path."""
    os.makedirs(LIB_DIR, exist_ok=True)

    def have_list():
        return sorted(glob.glob(os.path.join(LIB_DIR, prefix + "-*.whl")), key=lambda p: vtuple(wheel_version(p)))

    have = have_list()
    if check_online:
        try:
            ver, url, sha, fn = pypi_info(pkg)
            if not have or vtuple(wheel_version(have[-1])) < vtuple(ver):
                print("  Скачиваю %s %s…" % (pkg, ver))
                dest = os.path.join(LIB_DIR, fn)
                download_file(url, dest + ".tmp", pkg, sha)
                os.replace(dest + ".tmp", dest)
                for old in have:
                    if os.path.abspath(old) != os.path.abspath(dest):
                        try:
                            os.remove(old)
                        except OSError:
                            pass
                have = have_list()
        except Exception as e:
            print("  (не удалось проверить обновление %s: %s)" % (pkg, str(e)[:120]))
    if have:
        if have[-1] not in sys.path:
            sys.path.insert(0, have[-1])
        return have[-1]
    return None


def ytdlp_version():
    try:
        import yt_dlp.version as v
        return v.__version__
    except Exception:
        return None


def ensure_ytdlp():
    have_system = ytdlp_version() is not None
    if AUTO_UPDATE or not have_system:
        ensure_wheel("yt-dlp", "yt_dlp", check_online=True)
        ensure_wheel("yt-dlp-ejs", "yt_dlp_ejs", check_online=True)
    # убираем из кэша импортов возможные неудачные попытки
    for m in [k for k in sys.modules if k == "yt_dlp" or k.startswith("yt_dlp.")]:
        del sys.modules[m]
    import importlib
    importlib.invalidate_caches()
    return ytdlp_version()


def _extract_from_zip(zpath, wanted, dest_dir):
    got = []
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            base = os.path.basename(info.filename)
            if base.lower() in wanted:
                target = os.path.join(dest_dir, base)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                got.append(base)
    return got


def install_ffmpeg_win():
    os.makedirs(BIN_DIR, exist_ok=True)
    sources = [
        ("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
         "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip.sha256"),
        ("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip", None),
    ]
    for url, sha_url in sources:
        z = os.path.join(BIN_DIR, "ffmpeg_download.zip")
        try:
            sha = None
            if sha_url:
                try:
                    sha = http_get(sha_url, 15).decode("ascii", "ignore").strip().split()[0]
                    if not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
                        sha = None
                except Exception:
                    sha = None
            print("  Скачиваю ffmpeg (один раз, около 100 МБ)…")
            download_file(url, z, "ffmpeg", sha)
            got = _extract_from_zip(z, ("ffmpeg.exe", "ffprobe.exe"), BIN_DIR)
            os.remove(z)
            if "ffmpeg.exe" in got:
                return True
        except Exception as e:
            print("  Не получилось (%s). Пробую другой источник…" % str(e)[:100])
            try:
                os.remove(z)
            except OSError:
                pass
    return False


def install_deno_win():
    os.makedirs(BIN_DIR, exist_ok=True)
    z = os.path.join(BIN_DIR, "deno_download.zip")
    try:
        print("  Скачиваю JS-движок deno (один раз, около 40 МБ)…")
        download_file("https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip",
                      z, "deno")
        got = _extract_from_zip(z, ("deno.exe",), BIN_DIR)
        os.remove(z)
        return "deno.exe" in got
    except Exception as e:
        print("  Не получилось скачать deno: %s" % str(e)[:100])
        try:
            os.remove(z)
        except OSError:
            pass
        return False


def ensure_tools():
    refresh_tools()
    if os.name == "nt":
        if not (FFMPEG and FFPROBE):
            install_ffmpeg_win()
            refresh_tools()
        if not js_runtimes():
            install_deno_win()
    refresh_tools()


# --------------------------------------------------------------------------
# Хранилище данных (подписки, «позже»)
# --------------------------------------------------------------------------
DATA_LOCK = threading.RLock()
CLOUD_KICK = threading.Event()  # «данные изменились — пора синхронизировать с облаком»
SUBS_FILE = os.path.join(DATA_DIR, "subs.json")
FEED_FILE = os.path.join(DATA_DIR, "feed.json")
LATER_FILE = os.path.join(DATA_DIR, "later.json")


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


SUBS = load_json(SUBS_FILE, {"channels": {}})
FEED = load_json(FEED_FILE, {"videos": {}, "polled": 0})
LATER = load_json(LATER_FILE, {"items": []})
if not isinstance(SUBS.get("channels"), dict):
    SUBS = {"channels": {}}
if not isinstance(FEED.get("videos"), dict):
    FEED = {"videos": {}, "polled": 0}
if not isinstance(LATER.get("items"), list):
    LATER = {"items": []}


def save_all():
    with DATA_LOCK:
        save_json(SUBS_FILE, SUBS)
        save_json(FEED_FILE, FEED)
        save_json(LATER_FILE, LATER)


# ---- «Смотреть позже» ----
def later_list():
    with DATA_LOCK:
        return list(LATER["items"])


def later_add(item):
    vid = item.get("id", "")
    if not VIDEO_ID_RE.match(vid):
        return False
    with DATA_LOCK:
        LATER["items"] = [i for i in LATER["items"] if i.get("id") != vid]
        item["added"] = time.time()
        LATER["items"].insert(0, item)
        del LATER["items"][300:]
        save_json(LATER_FILE, LATER)
    CLOUD_KICK.set()
    return True


def later_remove(vid):
    with DATA_LOCK:
        LATER["items"] = [i for i in LATER["items"] if i.get("id") != vid]
        LATER.setdefault("removed", {})[vid] = time.time()
        save_json(LATER_FILE, LATER)
    CLOUD_KICK.set()


# ---- подписки ----
def subs_list():
    with DATA_LOCK:
        out = [{"id": cid, "name": c.get("name") or cid} for cid, c in SUBS["channels"].items()]
    out.sort(key=lambda x: x["name"].lower())
    return out


def subs_new_count():
    with DATA_LOCK:
        return sum(1 for v in FEED["videos"].values()
                   if not v.get("seen") and v.get("channel_id") in SUBS["channels"]
                   and (SHOW_SHORTS or not v.get("short")))


def subs_add(cid, name=""):
    if not CHANNEL_ID_RE.match(cid):
        return False
    with DATA_LOCK:
        c = SUBS["channels"].setdefault(cid, {"name": name, "baseline": False, "added": time.time()})
        if name and not c.get("name"):
            c["name"] = name
        save_json(SUBS_FILE, SUBS)
    CLOUD_KICK.set()
    threading.Thread(target=poll_feeds, args=([cid],), daemon=True).start()
    return True


def subs_remove(cid):
    with DATA_LOCK:
        SUBS["channels"].pop(cid, None)
        SUBS.setdefault("removed", {})[cid] = time.time()
        for vid in [k for k, v in FEED["videos"].items() if v.get("channel_id") == cid]:
            FEED["videos"].pop(vid, None)
        save_all()
    CLOUD_KICK.set()


def parse_subs_text(text):
    """Достаёт каналы из файла Google Takeout (subscriptions.csv) или просто списка ссылок.
    Возвращает ([(id, имя)], [ссылки без id — разберём по странице])."""
    found, pending, seen = [], [], set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.search(r"(UC[A-Za-z0-9_-]{22})", line)
        if m:
            cid = m.group(1)
            if cid in seen:
                continue
            seen.add(cid)
            name = ""
            try:
                row = next(csv.reader([line]))
                if len(row) >= 3 and not row[-1].lower().startswith("http"):
                    name = row[-1].strip()
            except Exception:
                pass
            found.append((cid, name))
            continue
        m = re.search(r"((?:https?://)?(?:www\.)?youtube\.com/(?:@[\w.\-%]+|c/[\w.\-%]+|user/[\w.\-%]+))", line)
        if m:
            pending.append(m.group(1))
    return found, pending


def import_subs(text):
    found, pending = parse_subs_text(text)
    added = 0
    with DATA_LOCK:
        for cid, name in found:
            if cid not in SUBS["channels"]:
                SUBS["channels"][cid] = {"name": name, "baseline": False, "added": int(time.time())}
                added += 1
            elif name and not SUBS["channels"][cid].get("name"):
                SUBS["channels"][cid]["name"] = name
        save_json(SUBS_FILE, SUBS)
    resolved = 0
    for url in pending[:60]:
        cid = resolve_channel_page(url)
        if cid:
            with DATA_LOCK:
                if cid not in SUBS["channels"]:
                    SUBS["channels"][cid] = {"name": "", "baseline": False, "added": int(time.time())}
                    added += 1
                    resolved += 1
    with DATA_LOCK:
        save_json(SUBS_FILE, SUBS)
    CLOUD_KICK.set()
    threading.Thread(target=poll_feeds, daemon=True).start()
    return {"added": added, "total": len(SUBS["channels"]), "skipped": max(0, len(pending) - 60)}


def resolve_channel_page(url):
    """ID канала по ссылке вида /@имя, /c/имя, /user/имя — по странице канала."""
    if "://" not in url:
        url = "https://" + url
    try:
        html = http_get(url, 20, {"Cookie": "CONSENT=YES+cb; SOCS=CAI"}).decode("utf-8", "replace")
    except Exception:
        return None
    for rx in (r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"',
               r'"externalId":"(UC[\w-]{22})"', r'"channelId":"(UC[\w-]{22})"',
               r'channel_id=(UC[\w-]{22})'):
        m = re.search(rx, html)
        if m:
            return m.group(1)
    return None


# ---- проверка RSS-лент ----
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
POLL_LOCK = threading.Lock()
POLL_STATE = {"gen": 0, "running": False, "last": 0.0}
POLL_EVENT = threading.Event()
POLL_DONE = threading.Condition()


def fetch_channel_feed(cid):
    raw = http_get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid, 25)
    root = ET.fromstring(raw)
    name = ""
    an = root.find("a:author/a:name", NS)
    if an is not None and an.text:
        name = an.text.strip()
    entries = []
    for e in root.findall("a:entry", NS):
        vid_el = e.find("yt:videoId", NS)
        if vid_el is None or not VIDEO_ID_RE.match(vid_el.text or ""):
            continue
        title = (e.findtext("a:title", "", NS) or "").strip()
        pub = e.findtext("a:published", "", NS) or ""
        link = e.find("a:link", NS)
        href = link.get("href") if link is not None else ""
        try:
            ts = datetime.fromisoformat(pub).timestamp()
        except ValueError:
            ts = time.time()
        entries.append({"id": vid_el.text, "title": title, "pub": ts, "short": "/shorts/" in (href or "")})
    return name, entries


def poll_feeds(only=None):
    with POLL_LOCK:
        POLL_STATE["running"] = True
        try:
            with DATA_LOCK:
                cids = list(only) if only else list(SUBS["channels"].keys())
            for i, cid in enumerate(cids):
                try:
                    name, entries = fetch_channel_feed(cid)
                except Exception as e:
                    sys.stderr.write("[подписки] канал %s: %s\n" % (cid, str(e)[:100]))
                    continue
                with DATA_LOCK:
                    ch = SUBS["channels"].get(cid)
                    if ch is None:
                        continue
                    if name and not ch.get("name"):
                        ch["name"] = name
                    first = not ch.get("baseline")
                    for en in entries:
                        v = FEED["videos"].get(en["id"])
                        if v is None:
                            FEED["videos"][en["id"]] = {
                                "id": en["id"], "title": en["title"], "channel": ch.get("name") or name,
                                "channel_id": cid, "pub": en["pub"], "short": en["short"], "seen": bool(first),
                            }
                        else:
                            v["title"] = en["title"] or v.get("title", "")
                            v["channel"] = ch.get("name") or name or v.get("channel", "")
                    ch["baseline"] = True
                if i % 5 == 4:
                    time.sleep(0.5)
            with DATA_LOCK:
                vids = FEED["videos"]
                if len(vids) > 700:
                    keep = sorted(vids.values(), key=lambda v: v.get("pub", 0), reverse=True)[:600]
                    FEED["videos"] = {v["id"]: v for v in keep}
                FEED["polled"] = time.time()
                save_all()
        finally:
            POLL_STATE["running"] = False
            POLL_STATE["last"] = time.time()
            with POLL_DONE:
                POLL_STATE["gen"] += 1
                POLL_DONE.notify_all()


def import_dropped_files():
    """Если рядом с сервером лежит subscriptions.csv (Google Takeout) — подхватываем."""
    for d in (WORK_DIR, APP_DIR, DATA_DIR):
        for name in ("subscriptions.csv", "подписки.csv", "Подписки.csv"):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
                        res = import_subs(f.read())
                    os.replace(p, p + ".imported")
                    print("[подписки] импортировано из %s: добавлено %d, всего %d" % (name, res["added"], res["total"]))
                except Exception as e:
                    print("[подписки] не удалось прочитать %s: %s" % (name, e))


def poll_loop():
    time.sleep(8)
    while True:
        try:
            import_dropped_files()
            poll_feeds()
        except Exception:
            traceback.print_exc()
        POLL_EVENT.wait(POLL_MIN * 60)
        POLL_EVENT.clear()


def refresh_now(wait=40):
    with POLL_DONE:
        gen = POLL_STATE["gen"]
    if not POLL_STATE["running"]:
        threading.Thread(target=poll_feeds, daemon=True).start()
    with POLL_DONE:
        POLL_DONE.wait_for(lambda: POLL_STATE["gen"] > gen, timeout=wait)


def api_feed(n=80):
    now = time.time()
    with DATA_LOCK:
        items = [v for v in FEED["videos"].values()
                 if v.get("channel_id") in SUBS["channels"] and (SHOW_SHORTS or not v.get("short"))]
        items.sort(key=lambda v: v.get("pub", 0), reverse=True)
        total_new = sum(1 for v in items if not v.get("seen"))
        out = [{"id": v["id"], "title": v.get("title", ""), "channel": v.get("channel", ""),
                "channel_id": v.get("channel_id", ""), "duration": 0, "age": max(0, int(now - v.get("pub", now))),
                "new": not v.get("seen")} for v in items[:n]]
    return {"results": out, "new": total_new, "polled": int(FEED.get("polled", 0))}


def feed_mark_seen():
    with DATA_LOCK:
        for v in FEED["videos"].values():
            v["seen"] = True
        save_json(FEED_FILE, FEED)


# --------------------------------------------------------------------------
# Поиск, ссылки, каналы
# --------------------------------------------------------------------------
def clean_entries(entries):
    out = []
    for e in entries or []:
        vid = e.get("id")
        if not vid or not VIDEO_ID_RE.match(vid):
            continue
        if e.get("live_status") in ("is_live", "is_upcoming"):
            continue
        cid = e.get("channel_id") or ""
        out.append({
            "id": vid,
            "title": e.get("title") or "",
            "channel": e.get("channel") or e.get("uploader") or "",
            "channel_id": cid if CHANNEL_ID_RE.match(cid) else "",
            "duration": int(e.get("duration") or 0),
            "views": int(e.get("view_count") or 0),
        })
    return out


def do_search(query, count=20):
    import yt_dlp

    opts = ydl_base_opts()
    opts.update({"extract_flat": "in_playlist", "skip_download": True})
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info("ytsearch%d:%s" % (count, query), download=False)
    return clean_entries((info or {}).get("entries"))


def do_playlist(list_id, count=60):
    import yt_dlp

    opts = ydl_base_opts()
    opts.update({"extract_flat": "in_playlist", "skip_download": True, "playlistend": count, "noplaylist": False})
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info("https://www.youtube.com/playlist?list=" + list_id, download=False)
    return clean_entries((info or {}).get("entries"))


def do_channel(cid, count=40):
    import yt_dlp

    opts = ydl_base_opts()
    opts.update({"extract_flat": "in_playlist", "skip_download": True, "playlistend": count, "noplaylist": False})
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info("https://www.youtube.com/channel/%s/videos" % cid, download=False)
    info = info or {}
    name = info.get("channel") or info.get("uploader") or re.sub(r"\s*-\s*Videos$", "", info.get("title") or "")
    results = clean_entries(info.get("entries"))
    for r in results:
        r["channel"] = r["channel"] or name
        r["channel_id"] = cid
    if name:
        with DATA_LOCK:
            ch = SUBS["channels"].get(cid)
            if ch is not None and not ch.get("name"):
                ch["name"] = name
                save_json(SUBS_FILE, SUBS)
    return name or "", results


def oembed(vid):
    url = ("https://www.youtube.com/oembed?format=json&url=" +
           urllib.parse.quote("https://www.youtube.com/watch?v=" + vid, safe=""))
    d = json.loads(http_get(url, 15).decode("utf-8"))
    author_url = d.get("author_url") or ""
    m = re.search(r"/channel/(UC[\w-]{22})", author_url)
    cid = m.group(1) if m else (resolve_channel_page(author_url) if author_url else None)
    return {"id": vid, "title": d.get("title") or vid, "channel": d.get("author_name") or "",
            "channel_id": cid or "", "duration": 0, "views": 0}


def parse_query(q):
    """Что ввели в строке поиска: ссылка на видео / плейлист / канал или обычный запрос."""
    q = q.strip()
    if re.match(r"^(https?://)?([\w-]+\.)*(youtube\.com|youtu\.be|youtube-nocookie\.com)(/|$)", q, re.I):
        u = urllib.parse.urlparse(q if "://" in q else "https://" + q)
        host, path = u.netloc.lower(), u.path
        qs = urllib.parse.parse_qs(u.query)
        vid = None
        if host.endswith("youtu.be"):
            vid = path.strip("/").split("/")[0]
        elif "v" in qs:
            vid = qs["v"][0]
        else:
            m = re.match(r"^/(shorts|embed|live|v)/([^/?#]+)", path)
            if m:
                vid = m.group(2)
        if vid and VIDEO_ID_RE.match(vid):
            return ("video", vid)
        if "list" in qs:
            return ("playlist", qs["list"][0])
        m = re.match(r"^/channel/(UC[\w-]{22})", path)
        if m:
            return ("channel", m.group(1))
        if re.match(r"^/(@|c/|user/)", path):
            return ("channel_url", "https://www.youtube.com" + path)
    return ("search", q)


def human_error(msg):
    m = (msg or "").lower()
    if "sign in to confirm" in m or "not a bot" in m:
        return ("YouTube просит подтвердить, что вы не робот. Положите рядом с сервером файл cookies.txt "
                "(лучше от запасного аккаунта Google, см. инструкцию) или попробуйте позже.")
    if "age" in m and ("restrict" in m or "confirm your age" in m):
        return "Видео с возрастным ограничением. Нужен cookies.txt."
    if "private" in m:
        return "Это приватное видео."
    if "unavailable" in m or "removed" in m or "not available" in m:
        return "Видео недоступно (удалено или закрыто в вашей стране)."
    if "live" in m:
        return "Прямые трансляции пока не поддерживаются."
    if "requested format is not available" in m:
        return "Для этого видео нет подходящего формата для iPad."
    if "no module named" in m and "yt_dlp" in m:
        return "На сервере не установлен yt-dlp. Перезапустите сервер — он скачает его сам."
    return "Не получилось подготовить видео: " + (msg or "неизвестная ошибка")[:160]


# --------------------------------------------------------------------------
# Скачивание и подготовка видео
# --------------------------------------------------------------------------
JOBS = {}
JOBS_LOCK = threading.Lock()
TRANSCODE_SEM = threading.BoundedSemaphore(1)


def cache_path(vid, q):
    if q == 0:
        return os.path.join(CACHE_DIR, "%s_0.m4a" % vid)
    return os.path.join(CACHE_DIR, "%s_%d.mp4" % (vid, q))


def probe(path):
    """Возвращает словарь с параметрами видео или None."""
    if not FFPROBE:
        return None
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
            capture_output=True, timeout=60, creationflags=CREATE_NO_WINDOW,
        )
        return json.loads(r.stdout.decode("utf-8", "replace"))
    except Exception:
        return None


def ipad1_compatible(info, max_h):
    """Проверка: потянет ли iPad 1 видео как есть (без перекодирования)."""
    if not info:
        return False
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v or v.get("codec_name") != "h264":
        return False
    if (v.get("profile") or "").lower() not in ("baseline", "constrained baseline", "main"):
        return False
    if int(v.get("level") or 99) > 31:
        return False
    if int(v.get("height") or 9999) > max_h or int(v.get("width") or 9999) > 1280:
        return False
    try:
        n, d = (v.get("avg_frame_rate") or "30/1").split("/")
        fps = float(n) / float(d or 1)
    except Exception:
        fps = 30.0
    if fps > 30.5:
        return False
    if a and a.get("codec_name") != "aac":
        return False
    return True


def set_job(key, **kw):
    with JOBS_LOCK:
        JOBS.setdefault(key, {}).update(kw)


def hls_dir(key):
    return os.path.join(CACHE_DIR, "hls_" + key)


def hls_progress(key):
    """(секунд готового видео в потоке, закончен ли поток)."""
    try:
        with open(os.path.join(hls_dir(key), "index.m3u8"), encoding="utf-8") as f:
            txt = f.read()
    except OSError:
        return 0.0, False
    secs = sum(float(x) for x in re.findall(r"#EXTINF:([0-9.]+)", txt))
    return secs, "#EXT-X-ENDLIST" in txt


def cache_entries():
    """[(путь, ключ, размер, время)] для готовых файлов и потоковых папок."""
    items = []
    try:
        names = os.listdir(CACHE_DIR)
    except OSError:
        return items
    for n in names:
        p = os.path.join(CACHE_DIR, n)
        try:
            if (n.endswith(".mp4") or n.endswith(".m4a")) and os.path.isfile(p):
                items.append((p, n[:-4], os.path.getsize(p), os.path.getmtime(p)))
            elif n.startswith("hls_") and os.path.isdir(p):
                size = sum(os.path.getsize(os.path.join(p, f)) for f in os.listdir(p))
                pl = os.path.join(p, "index.m3u8")
                mt = os.path.getmtime(pl) if os.path.exists(pl) else os.path.getmtime(p)
                items.append((p, n[4:], size, mt))
        except OSError:
            continue
    return items


def busy_keys():
    with JOBS_LOCK:
        return {k.split(":")[0] for k, j in JOBS.items()
                if j.get("state") in ("queued", "downloading", "processing", "transcoding", "streaming")}


def prune_cache(keep=None):
    """Удаляем самое старое, если кэш больше лимита."""
    try:
        busy = busy_keys()
        items = [(mt, size, p) for p, key, size, mt in cache_entries() if key not in busy and p != keep]
        total = sum(i[1] for i in items)
        limit = MAX_CACHE_GB * 1024 ** 3
        for _, size, p in sorted(items):
            if total <= limit:
                break
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    os.remove(p)
                total -= size
            except OSError:
                pass
    except OSError:
        pass


def cache_info():
    items = cache_entries()
    return {"bytes": sum(i[2] for i in items), "files": len(items), "limit_gb": MAX_CACHE_GB}


def cache_clear():
    busy = busy_keys()
    freed = 0
    for p, key, size, _ in cache_entries():
        if key in busy:
            continue
        try:
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.remove(p)
            freed += size
        except OSError:
            pass
    with JOBS_LOCK:
        for k in [k for k, j in JOBS.items() if j.get("state") in ("ready", "streamed", "error")]:
            JOBS.pop(k, None)
    return freed


def avc_ok(vcodec, height, fps, q):
    """Подходит ли H.264 для iPad 1: профиль Baseline/Main, уровень до 3.1, до 30 к/с."""
    m = re.match(r"^avc1\.([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", vcodec or "")
    if not m:
        return False
    prof, level = int(m.group(1), 16), int(m.group(3), 16)
    return prof in (0x42, 0x4D) and level <= 31 and (height or 9999) <= q and (fps or 30) <= 30.5


def pick_stream_formats(info, q):
    """(видео, аудио или None), если можно отдавать без перекодирования; иначе None.
    Если YouTube даёт один готовый файл «видео+звук» (формат 18), аудио = None."""
    rfs = info.get("requested_formats") or []
    v = next((f for f in rfs if f.get("vcodec") not in (None, "none")), None)
    a = next((f for f in rfs if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")), None)
    if v and a and v.get("url") and a.get("url"):
        if not avc_ok(v.get("vcodec"), v.get("height"), v.get("fps"), q):
            return None
        if not str(a.get("acodec") or "").startswith("mp4a.40.2"):
            return None
        return v, a
    if not rfs and info.get("url") and str(info.get("protocol") or "").startswith("http"):
        if (avc_ok(info.get("vcodec"), info.get("height"), info.get("fps"), q)
                and str(info.get("acodec") or "").startswith("mp4a.40.2")):
            return info, None
    return None


def ff_input_args(f):
    """Аргументы ffmpeg для чтения потока YouTube по сети с нужными заголовками."""
    hdrs = f.get("http_headers") or {}
    args = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    if hdrs.get("User-Agent"):
        args += ["-user_agent", hdrs["User-Agent"]]
    other = "".join("%s: %s\r\n" % (k, v) for k, v in hdrs.items() if k.lower() != "user-agent")
    if other:
        args += ["-headers", other]
    return args + ["-i", f["url"]]


def run_stream(key, jk, picked):
    """Потоковый старт: ffmpeg читает видео и звук с YouTube и сразу нарезает HLS.
    Возвращает True, если поток заработал (и дождались его конца), False — если нужно
    перейти на обычную загрузку целиком."""
    v, a = picked
    d = hls_dir(key)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if a is None:
        inputs, maps = ff_input_args(v), ["-map", "0:v:0", "-map", "0:a:0"]
    else:
        inputs, maps = ff_input_args(v) + ff_input_args(a), ["-map", "0:v:0", "-map", "1:a:0"]
    cmd = ([FFMPEG, "-y", "-loglevel", "error"] + inputs + maps +
           ["-c", "copy", "-f", "hls",
            "-hls_time", "4", "-hls_list_size", "0", "-hls_playlist_type", "event",
            "-hls_flags", "temp_file",
            "-hls_segment_filename", os.path.join(d, "seg%05d.ts"),
            os.path.join(d, "index.m3u8")])
    log = open(os.path.join(d, "ffmpeg.log"), "wb")
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=log, creationflags=CREATE_NO_WINDOW)
    set_job(jk, state="streaming", percent=0)
    t0 = time.time()
    started = False
    while True:
        rc = proc.poll()
        secs, ended = hls_progress(key)
        if not started:
            set_job(jk, percent=min(99, int(secs * 100 / STREAM_START_SEC)))
            if secs >= STREAM_START_SEC or ended:
                started = True
            elif rc is not None or time.time() - t0 > 120:
                if rc is None:
                    proc.kill()
                    proc.wait()
                log.close()
                sys.stderr.write("[поток] не завёлся, перехожу на обычную загрузку\n")
                shutil.rmtree(d, ignore_errors=True)
                return False
        if rc is not None:
            break
        time.sleep(1)
    log.close()
    set_job(jk, state="streamed", percent=100)
    prune_cache()
    return True


def download_parts(ydl, key, jk, info, prog):
    parts = info.get("requested_formats") or [info]
    expected = sum((f.get("filesize") or f.get("filesize_approx") or 0) for f in parts)
    prog.update(done=0, expected=expected)
    files = []
    for idx, f in enumerate(parts):
        path = os.path.join(CACHE_DIR, "%s.dl%d.%s" % (key, idx, f.get("ext") or "mp4"))
        new = dict(info)
        new.pop("requested_formats", None)
        new.update(f)
        res = ydl.dl(path, new)
        ok = res[0] if isinstance(res, tuple) else res
        if not ok or not os.path.isfile(path):
            raise RuntimeError("не удалось скачать часть видео")
        prog["done"] += os.path.getsize(path)
        files.append(path)
    return files


def full_download(ydl, key, jk, info, q, final, prog):
    """Обычный путь: скачиваем видео и звук отдельно, одним проходом ffmpeg собираем
    mp4 с moov в начале (для перемотки) и при необходимости перекодируем под iPad 1."""
    files = download_parts(ydl, key, jk, info, prog)
    set_job(jk, state="processing", percent=100)
    if not FFMPEG:
        raise RuntimeError("не найден ffmpeg рядом с сервером")
    out_tmp = final + ".part"
    cmd = [FFMPEG, "-y", "-loglevel", "error"]
    for fp in files:
        cmd += ["-i", fp]
    cmd += ["-c", "copy", "-movflags", "+faststart", "-f", "mp4", out_tmp]
    r = subprocess.run(cmd, capture_output=True, timeout=60 * 60, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace")[-160:])
    for fp in files:
        try:
            os.remove(fp)
        except OSError:
            pass
    if ipad1_compatible(probe(out_tmp), q):
        os.replace(out_tmp, final)
        return
    # Запасной вариант: перекодируем под iPad 1 (медленнее, грузит процессор).
    set_job(jk, state="transcoding")
    out2 = final + ".part2"
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", out_tmp,
           "-vf", "scale='min(1280,iw)':'min(%d,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2" % q,
           "-c:v", "libx264", "-profile:v", "main", "-level", "3.1",
           "-preset", "veryfast", "-crf", "23", "-r", "30",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", "-f", "mp4", out2]
    with TRANSCODE_SEM:
        r = subprocess.run(cmd, capture_output=True, timeout=6 * 60 * 60, creationflags=CREATE_NO_WINDOW)
    try:
        os.remove(out_tmp)
    except OSError:
        pass
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace")[-160:])
    os.replace(out2, final)


def audio_download(ydl, key, jk, info, final, prog):
    """Только звук: берём лучшую дорожку, складываем в .m4a (AAC) с moov в начале."""
    files = download_parts(ydl, key, jk, info, prog)
    set_job(jk, state="processing", percent=100)
    if not FFMPEG:
        raise RuntimeError("не найден ffmpeg рядом с сервером")
    src = files[0]
    out_tmp = final + ".part"
    a = None
    pr = probe(src)
    if pr:
        a = next((s for s in pr.get("streams", []) if s.get("codec_type") == "audio"), None)
    codec = ["-c:a", "copy"] if (a and a.get("codec_name") == "aac") else ["-c:a", "aac", "-b:a", "128k"]
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", src, "-vn"] + codec + ["-movflags", "+faststart", "-f", "mp4", out_tmp]
    r = subprocess.run(cmd, capture_output=True, timeout=60 * 60, creationflags=CREATE_NO_WINDOW)
    for fp in files:
        try:
            os.remove(fp)
        except OSError:
            pass
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace")[-160:])
    os.replace(out_tmp, final)


def format_selector(q):
    if q == 0:
        return "ba[ext=m4a]/ba/b"
    return (
        r"bv*[vcodec~='^avc1\.(4d|42)'][height<=%(q)d][fps<=30]+ba[ext=m4a]"
        r"/bv*[vcodec^=avc1][height<=%(q)d][fps<=30]+ba[ext=m4a]"
        r"/b[vcodec^=avc1][ext=mp4][height<=%(q)d]"
        r"/b[height<=%(q)d]/b"
    ) % {"q": q}


def run_job(vid, q, full):
    import yt_dlp

    key = "%s_%d" % (vid, q)
    jk = key + (":full" if (full or q == 0) else "")
    final = cache_path(vid, q)
    prog = {"done": 0, "expected": 0}
    try:
        set_job(jk, state="downloading", percent=0, error="")

        def hook(d):
            if d.get("status") == "downloading":
                got = prog["done"] + (d.get("downloaded_bytes") or 0)
                total = prog["expected"] or (d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
                if total:
                    set_job(jk, percent=min(99, int(got * 100 / total)))

        opts = ydl_base_opts()
        opts.update({"format": format_selector(q), "outtmpl": os.path.join(CACHE_DIR, key + ".%(ext)s"),
                     "progress_hooks": [hook], "concurrent_fragment_downloads": 4})
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info("https://www.youtube.com/watch?v=" + vid, download=False)
            if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
                raise RuntimeError("live")
            dur = int(info.get("duration") or 0)
            if dur and dur > MAX_DURATION_SEC:
                raise RuntimeError("Видео длиннее %d мин. — лимит сервера" % (MAX_DURATION_SEC // 60))
            set_job(jk, title=info.get("title") or "", duration=dur)
            if jk != key:
                set_job(key, title=info.get("title") or "", duration=dur)

            if q == 0:
                audio_download(ydl, key, jk, info, final, prog)
            else:
                if (not full) and STREAM_MIN_MIN > 0 and FFMPEG and dur >= STREAM_MIN_MIN * 60:
                    picked = pick_stream_formats(info, q)
                    if picked and run_stream(key, jk, picked):
                        return
                full_download(ydl, key, jk, info, q, final, prog)
        os.utime(final, None)
        prune_cache(final)
        set_job(jk, state="ready", percent=100)
    except Exception as e:  # noqa
        traceback.print_exc()
        set_job(jk, state="error", error=human_error(str(e)))
        for n in os.listdir(CACHE_DIR):
            if n.startswith(key + ".dl") or n.startswith(key + ".mp4.part") or n.startswith(key + ".m4a.part"):
                try:
                    os.remove(os.path.join(CACHE_DIR, n))
                except OSError:
                    pass


def ready_response(url, title, complete=True, duration=0):
    return {"state": "ready", "percent": 100, "title": title or "", "url": url,
            "complete": bool(complete), "duration": duration or 0}


def file_url(vid, q):
    return "/file/%s_%d.%s" % (vid, q, "m4a" if q == 0 else "mp4")


def get_status(vid, q, full=False):
    key = "%s_%d" % (vid, q)
    final = cache_path(vid, q)
    want_full = full or q == 0
    jk = key + (":full" if want_full else "")
    with JOBS_LOCK:
        meta = JOBS.get(key) or JOBS.get(key + ":full") or {}
        title, dur = meta.get("title", ""), meta.get("duration", 0)
    if os.path.isfile(final):
        os.utime(final, None)
        return ready_response(file_url(vid, q), title, True, dur)
    if not want_full:
        secs, ended = hls_progress(key)
        hls_url = "/hls/%s/index.m3u8" % key
        if ended:
            try:
                os.utime(os.path.join(hls_dir(key), "index.m3u8"), None)
            except OSError:
                pass
            return ready_response(hls_url, title, True, dur)
    with JOBS_LOCK:
        job = JOBS.get(jk)
        if job:
            st = job.get("state")
            if st == "error":
                res = dict(job)
                JOBS.pop(jk, None)  # следующий запрос начнёт заново
                return res
            if (not want_full) and st in ("streaming", "streamed") and hls_progress(key)[0] >= STREAM_START_SEC:
                return ready_response(hls_url, job.get("title"), False, job.get("duration", 0))
            if st in ("streamed", "ready"):      # результат пропал из кэша — начинаем заново
                JOBS.pop(jk, None)
            else:
                return dict(job)
        JOBS[jk] = {"state": "queued", "percent": 0, "error": ""}
    threading.Thread(target=run_job, args=(vid, q, want_full), daemon=True).start()
    return {"state": "queued", "percent": 0, "error": ""}


# --------------------------------------------------------------------------
# Миниатюры
# --------------------------------------------------------------------------
THUMB_CACHE = {}
THUMB_LOCK = threading.Lock()


def get_thumb(vid):
    with THUMB_LOCK:
        if vid in THUMB_CACHE:
            return THUMB_CACHE[vid]
    data = None
    for name in ("mqdefault.jpg", "default.jpg"):
        try:
            data = http_get("https://i.ytimg.com/vi/%s/%s" % (vid, name), 15)
            break
        except Exception:
            continue
    if data:
        with THUMB_LOCK:
            if len(THUMB_CACHE) > 600:
                THUMB_CACHE.clear()
            THUMB_CACHE[vid] = data
    return data


# --------------------------------------------------------------------------
# Простые веб-страницы
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Облачное сохранение: подписки и «смотреть позже» через папку облака
# (Google Диск, OneDrive, Dropbox, Яндекс Диск — любая синхронизируемая папка).
# Сервер кладёт туда файл Moe_youtube_backup.json и сливает его с локальными данными,
# поэтому на втором компьютере достаточно указать ту же облачную папку.
# --------------------------------------------------------------------------
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
CLOUD_NAME = "Moe_youtube_backup.json"
CLOUD = {"last_sync": 0, "error": "", "files": 0}


def get_settings():
    d = load_json(SETTINGS_FILE, {})
    return d if isinstance(d, dict) else {}


def cloud_dir():
    return (os.environ.get("MOE_YT_CLOUD_DIR") or get_settings().get("cloud_dir") or "").strip()


def cloud_candidates():
    """Папки популярных облаков, которые есть на этом компьютере."""
    home = os.path.expanduser("~")
    paths = [os.environ.get("OneDrive"), os.environ.get("OneDriveConsumer"),
             os.path.join(home, "OneDrive"), os.path.join(home, "Dropbox"),
             os.path.join(home, "Google Drive"), os.path.join(home, "Google Диск"),
             os.path.join(home, "Яндекс.Диск"), os.path.join(home, "YandexDisk"),
             os.path.join(home, "Yandex.Disk"), os.path.join(home, "Yandex.Disk.localized")]
    if os.name == "nt":
        for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
            for sub in ("My Drive", u"Мой диск"):
                paths.append("%s:\\%s" % (letter, sub))
    out = []
    for q in paths:
        if q and os.path.isdir(q) and q not in out:
            out.append(q)
    return out


def _alive(added, removed):
    return added > removed


def _merge_remote(remote):
    """Сливает данные из облака в локальные. Возвращает (изменилось_ли, новые_каналы).
    Удаления учитываются «надгробиями» (removed): запись жива, если добавлена позже удаления."""
    changed = False
    new_ids = []
    with DATA_LOCK:
        # --- подписки ---
        rsubs = remote.get("subs") if isinstance(remote.get("subs"), dict) else {}
        rrem = remote.get("subs_removed") if isinstance(remote.get("subs_removed"), dict) else {}
        lrem = SUBS.setdefault("removed", {})
        for cid in set(SUBS["channels"]) | set(rsubs) | set(rrem) | set(lrem):
            if not CHANNEL_ID_RE.match(str(cid)):
                continue
            lc = SUBS["channels"].get(cid)
            rc = rsubs.get(cid) if isinstance(rsubs.get(cid), dict) else None
            added = max(float((lc or {}).get("added") or 1) if lc else 0, float(rc.get("added") or 1) if rc else 0)
            rem = max(float(lrem.get(cid) or 0), float(rrem.get(cid) or 0))
            if rem and float(lrem.get(cid) or 0) != rem:
                lrem[cid] = rem
                changed = True
            if added and _alive(added, rem):
                if lc is None and rc is not None:
                    SUBS["channels"][cid] = {"name": rc.get("name") or "", "baseline": False, "added": added}
                    new_ids.append(cid)
                    changed = True
                elif lc is not None and rc is not None and rc.get("name") and not lc.get("name"):
                    lc["name"] = rc["name"]
                    changed = True
            elif lc is not None:
                SUBS["channels"].pop(cid, None)
                for vid in [k for k, v in FEED["videos"].items() if v.get("channel_id") == cid]:
                    FEED["videos"].pop(vid, None)
                changed = True
        # --- смотреть позже ---
        litems = {i.get("id"): i for i in LATER["items"] if i.get("id")}
        ritems = {i.get("id"): i for i in (remote.get("later") or []) if isinstance(i, dict) and i.get("id")}
        rrem2 = remote.get("later_removed") if isinstance(remote.get("later_removed"), dict) else {}
        lrem2 = LATER.setdefault("removed", {})
        merged = {}
        for vid in set(litems) | set(ritems) | set(rrem2) | set(lrem2):
            if not VIDEO_ID_RE.match(str(vid)):
                continue
            li, ri = litems.get(vid), ritems.get(vid)
            added = max(float((li or {}).get("added") or 1) if li else 0, float((ri or {}).get("added") or 1) if ri else 0)
            rem = max(float(lrem2.get(vid) or 0), float(rrem2.get(vid) or 0))
            if rem and float(lrem2.get(vid) or 0) != rem:
                lrem2[vid] = rem
                changed = True
            if added and _alive(added, rem):
                merged[vid] = li if (li and (not ri or float(li.get("added") or 0) >= float(ri.get("added") or 0))) else ri
        new_list = sorted(merged.values(), key=lambda i: -float(i.get("added") or 0))[:300]
        if [i.get("id") for i in new_list] != [i.get("id") for i in LATER["items"]]:
            LATER["items"] = new_list
            changed = True
        # старые надгробия (старше 120 дней) не нужны
        cut = time.time() - 120 * 86400
        for d in (SUBS["removed"], LATER["removed"]):
            for k in [k for k, ts in d.items() if float(ts or 0) < cut]:
                d.pop(k, None)
        if changed:
            save_all()
    return changed, new_ids


def _cloud_payload():
    with DATA_LOCK:
        return {"app": "moe_youtube",
                "subs": {cid: {"name": c.get("name") or "", "added": float(c.get("added") or 1)}
                         for cid, c in SUBS["channels"].items()},
                "subs_removed": dict(SUBS.get("removed") or {}),
                "later": [dict(i) for i in LATER["items"]],
                "later_removed": dict(LATER.get("removed") or {})}


def cloud_sync():
    """Один круг синхронизации. Возвращает True, если облако включено и всё прошло."""
    d = cloud_dir()
    if not d:
        CLOUD["error"] = ""
        return False
    try:
        if not os.path.isdir(d):
            raise OSError("папка облака не найдена: %s" % d)
        main_path = os.path.join(d, CLOUD_NAME)
        files = sorted(glob.glob(os.path.join(d, "Moe_youtube_backup*.json")))
        new_all = []
        for fp in files:  # заодно подхватываем «конфликтные копии» облачных клиентов
            remote = load_json(fp, None)
            if isinstance(remote, dict) and remote.get("app") == "moe_youtube":
                _, new_ids = _merge_remote(remote)
                new_all += new_ids
        payload = _cloud_payload()
        cur = load_json(main_path, None)
        if not (isinstance(cur, dict) and all(cur.get(k) == payload[k] for k in payload)):
            out = dict(payload)
            out["version"] = VERSION
            out["saved"] = time.time()
            out["host"] = socket.gethostname()
            tmp = main_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False)
            os.replace(tmp, main_path)
        CLOUD["last_sync"] = time.time()
        CLOUD["error"] = ""
        CLOUD["files"] = len(files)
        if new_all:
            threading.Thread(target=poll_feeds, args=(new_all,), daemon=True).start()
        return True
    except Exception as e:
        CLOUD["error"] = str(e)
        return False


def cloud_loop():
    time.sleep(3)
    while True:
        try:
            cloud_sync()
        except Exception:
            traceback.print_exc()
        CLOUD_KICK.wait(45)
        CLOUD_KICK.clear()


def cloud_set(path):
    path = (path or "").strip().strip('"')
    if path:
        if not os.path.isdir(path):
            return False, "Такой папки нет: %s" % path
        try:
            t = os.path.join(path, ".moe_write_test")
            with open(t, "w") as f:
                f.write("1")
            os.remove(t)
        except OSError:
            return False, "В эту папку нельзя записывать"
    with DATA_LOCK:
        st = get_settings()
        st["cloud_dir"] = path
        save_json(SETTINGS_FILE, st)
    CLOUD_KICK.set()
    if path:
        ok = cloud_sync()
        return ok, CLOUD["error"]
    CLOUD["error"] = ""
    return True, ""


def cloud_info():
    d = cloud_dir()
    return {"dir": d, "env": bool(os.environ.get("MOE_YT_CLOUD_DIR")), "file": os.path.join(d, CLOUD_NAME) if d else "",
            "last_sync": CLOUD["last_sync"], "error": CLOUD["error"], "candidates": cloud_candidates(),
            "subs": len(SUBS["channels"]), "later": len(LATER["items"])}


# --------------------------------------------------------------------------
# Обновление самой программы (по updates/youtube.json в репозитории МайМани)
# --------------------------------------------------------------------------
UPDATE = {"available": "", "notes": "", "state": "", "checked": 0, "error": ""}
UPDATE_LOCK = threading.Lock()


def vkey(v):
    return tuple(int(x) for x in (re.findall(r"\d+", str(v)) + ["0", "0", "0"])[:3])


def _frozen():
    return bool(getattr(sys, "frozen", False))


def check_update(apply=True):
    """Смотрит, есть ли новая версия. Если есть и apply=True — скачивает и ставит."""
    if not UPDATE_LOCK.acquire(False):
        return dict(UPDATE)
    try:
        UPDATE["error"] = ""
        try:
            info = json.loads(http_get(UPDATE_URL, timeout=15).decode("utf-8"))
        except Exception as e:
            UPDATE["error"] = "не удалось проверить: %s" % e
            return dict(UPDATE)
        UPDATE["checked"] = int(time.time())
        newv = str(info.get("version") or "")
        if not newv or vkey(newv) <= vkey(VERSION):
            UPDATE["available"] = ""
            UPDATE["state"] = "актуальная версия"
            return dict(UPDATE)
        UPDATE["available"] = newv
        UPDATE["notes"] = str(info.get("notes") or "")
        if _frozen():
            if os.name != "nt":
                UPDATE["state"] = "доступна %s (для этой системы — вручную)" % newv
                return dict(UPDATE)
            url, sha = info.get("exe_url"), info.get("exe_sha256")
        else:
            url, sha = info.get("py_url"), info.get("py_sha256")
        if not url or not sha:
            UPDATE["state"] = "доступна %s (скачайте на странице МайМани)" % newv
            return dict(UPDATE)
        if not apply or not APP_UPDATE:
            UPDATE["state"] = "доступна %s" % newv
            return dict(UPDATE)
        # ждём, пока ничего не готовится, чтобы не оборвать просмотр
        for _ in range(240):
            if not busy_keys():
                break
            UPDATE["state"] = "доступна %s, жду окончания загрузок" % newv
            time.sleep(30)
        udir = os.path.join(WORK_DIR, "update")
        os.makedirs(udir, exist_ok=True)
        UPDATE["state"] = "скачиваю %s" % newv
        print("Обновление: скачиваю версию %s…" % newv)
        if _frozen():
            dest = os.path.join(udir, "Moe_youtube_server_new.exe")
            download_file(url, dest, "обновление", sha)
            _apply_exe_update(dest)
        else:
            dest = os.path.join(udir, "moe_youtube_server_new.py")
            download_file(url, dest, "обновление", sha)
            _apply_py_update(dest)
        return dict(UPDATE)
    except Exception as e:
        UPDATE["error"] = str(e)
        UPDATE["state"] = "ошибка обновления"
        print("Обновление не удалось: %s" % e)
        return dict(UPDATE)
    finally:
        UPDATE_LOCK.release()


def _apply_py_update(new_path):
    with open(new_path, "rb") as f:
        src = f.read()
    compile(src, "moe_youtube_server.py", "exec")  # не ставим сломанный файл
    me = os.path.abspath(__file__)
    tmp = me + ".new"
    with open(tmp, "wb") as f:
        f.write(src)
    os.replace(tmp, me)
    UPDATE["state"] = "обновлено до %s" % UPDATE["available"]
    print("Программа обновлена до %s." % UPDATE["available"])
    if os.name != "nt":
        print("Перезапускаюсь…")
        os.execv(sys.executable, [sys.executable] + sys.argv)
    else:
        UPDATE["state"] = "обновлено до %s, перезапустите сервер" % UPDATE["available"]
        print("Закройте это окно и запустите сервер снова.")


def _apply_exe_update(new_exe):
    exe = sys.executable
    bat = os.path.join(os.path.dirname(new_exe), "apply_update.bat")
    lines = ["@echo off", "chcp 65001 >nul", "set /a n=0", "ping 127.0.0.1 -n 3 >nul", ":retry",
             'copy /y "%s" "%s" >nul 2>nul' % (new_exe, exe), "if not errorlevel 1 goto done",
             "set /a n+=1", "if %n% GEQ 40 goto done", "ping 127.0.0.1 -n 2 >nul", "goto retry", ":done",
             'start "" "%s"' % exe, 'del "%s" >nul 2>nul' % new_exe, '(goto) 2>nul & del "%~f0"']
    with open(bat, "w", encoding="utf-8") as f:
        f.write("\r\n".join(lines) + "\r\n")
    UPDATE["state"] = "перезапуск с версией %s" % UPDATE["available"]
    print("Скачано. Перезапускаюсь с новой версией…")
    subprocess.Popen(["cmd", "/c", bat], creationflags=0x00000008 | 0x00000200, close_fds=True)
    time.sleep(0.5)
    os._exit(0)


def update_loop():
    time.sleep(12)
    while True:
        try:
            check_update(apply=True)
        except Exception:
            traceback.print_exc()
        time.sleep(6 * 3600)


WEB_PAGE = u"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>Мое_ютуб</title>
<style>
body{margin:0;background:#111;color:#eee;font-family:Helvetica,Arial,sans-serif}
#top{background:#222;padding:10px;position:relative}
#q{width:70%;font-size:18px;padding:6px}
#go{font-size:18px;padding:6px 12px}
.item{padding:8px 10px;border-bottom:1px solid #333;overflow:hidden;cursor:pointer}
.item img{float:left;width:128px;height:72px;margin-right:10px;background:#333}
.t{font-size:16px;font-weight:bold}.c{font-size:13px;color:#aaa;margin-top:4px}
#player{display:none;padding:10px;text-align:center}
#player video{width:100%;max-width:1024px;background:#000}
#msg{padding:10px;color:#fc6}
#foot{padding:14px;font-size:13px;color:#888}#foot a{color:#8bf}
</style></head><body>
<div id="top"><input id="q" type="text" placeholder="Поиск на YouTube или ссылка">
<button id="go">Найти</button></div>
<div id="player"><video id="v" controls></video><div id="ptitle"></div></div>
<div id="msg"></div><div id="list"></div>
<div id="foot">Мое_ютуб сервер __VERSION__ · <a href="/import">Импорт подписок (Google Takeout)</a> · <a href="/settings">Облако и обновление</a></div>
<script>
function $(i){return document.getElementById(i)}
function get(url,cb){var x=new XMLHttpRequest();x.open("GET",url,true);
x.onreadystatechange=function(){if(x.readyState==4){var d=null;try{d=JSON.parse(x.responseText)}catch(e){}cb(d)}};x.send(null)}
function dur(s){var m=Math.floor(s/60),c=s%60;return m+":"+(c<10?"0":"")+c}
function search(){var q=$("q").value;if(!q)return;$("msg").innerHTML="Ищу...";
get("/api/search?q="+encodeURIComponent(q),function(d){
$("msg").innerHTML="";var h="";if(!d||!d.results){$("msg").innerHTML="Ошибка поиска";return}
for(var i=0;i<d.results.length;i++){var r=d.results[i];
h+='<div class="item" data-id="'+r.id+'"><img src="/api/thumb/'+r.id+'.jpg"><div class="t"></div><div class="c"></div></div>'}
$("list").innerHTML=h;var it=$("list").children;
for(i=0;i<it.length;i++){(function(el,r){el.children[1].appendChild(document.createTextNode(r.title));
el.children[2].appendChild(document.createTextNode(r.channel+" · "+dur(r.duration)));
el.onclick=function(){play(r.id,r.title)}})(it[i],d.results[i])}})}
function play(id,title){$("msg").innerHTML="Готовлю видео...";
(function poll(){get("/api/status?id="+id+"&q=720",function(d){
if(!d){$("msg").innerHTML="Нет связи с сервером";return}
if(d.state=="ready"){$("msg").innerHTML="";$("player").style.display="block";
$("ptitle").innerHTML="";$("ptitle").appendChild(document.createTextNode(title));
$("v").src=d.url;$("v").load();$("v").play();window.scrollTo(0,0)}
else if(d.state=="error"){$("msg").innerHTML="";$("msg").appendChild(document.createTextNode(d.error))}
else{$("msg").innerHTML="Готовлю видео: "+d.percent+"%";setTimeout(poll,1000)}})})()}
$("go").onclick=search;$("q").onkeydown=function(e){if((e||event).keyCode==13)search()};
</script></body></html>
""".replace("__VERSION__", VERSION)

SETTINGS_PAGE = u"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Мое_ютуб — настройки сервера</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:720px;margin:30px auto;padding:0 16px;color:#222}
h1{font-size:22px}h2{font-size:17px;margin-top:28px}button{font-size:15px;padding:6px 12px;margin:3px 3px 3px 0}
input{font-size:15px;padding:6px;width:100%;box-sizing:border-box}.s{color:#555;font-size:14px}.err{color:#b00}.ok{color:#080}
.c{display:block;margin:4px 0}</style></head><body>
<h1>Мое_ютуб — сервер __VERSION__</h1>
<h2>Облачное сохранение</h2>
<p class="s">Подписки и «Смотреть позже» сохраняются в файл в папке вашего облака (Google Диск, OneDrive, Dropbox,
Яндекс Диск). На другом компьютере откройте эту страницу и выберите ту же папку — списки появятся сами.</p>
<div id="cl">Загружаю…</div>
<p><input id="dir" placeholder="Или впишите путь к папке, например D:\\Google Drive"> <button id="setd">Включить</button>
<button id="off">Выключить</button></p>
<h2>Обновление программы</h2>
<div id="up">Загружаю…</div>
<p><button id="chk">Проверить сейчас</button></p>
<p class="s"><a href="/">Назад к поиску</a> · <a href="/import">Импорт подписок</a></p>
<script>
function $(i){return document.getElementById(i)}
function get(u,cb){var x=new XMLHttpRequest();x.open("GET",u,true);x.onreadystatechange=function(){if(x.readyState==4){var d=null;try{d=JSON.parse(x.responseText)}catch(e){}cb(d)}};x.send(null)}
function esc(t){var d=document.createElement("div");d.appendChild(document.createTextNode(t));return d.innerHTML}
function ago(ts){if(!ts)return"ещё не было";var s=Math.round(Date.now()/1000-ts);return s<90?"только что":Math.round(s/60)+" мин назад"}
function loadCloud(){get("/api/cloud",function(d){if(!d){$("cl").innerHTML="Нет связи";return}
var h="";if(d.dir){h+="<p>Папка: <b>"+esc(d.dir)+"</b><br>Подписок: "+d.subs+", «позже»: "+d.later+". Последняя синхронизация: "+ago(d.last_sync)+".</p>";
if(d.error)h+='<p class="err">'+esc(d.error)+"</p>";else h+='<p class="ok">Работает</p>'}
else h+="<p>Облако не подключено.</p>";
if(d.candidates&&d.candidates.length){h+="<p>Найдены папки облаков:</p>";for(var i=0;i<d.candidates.length;i++)h+='<button class="pick" data-p="'+esc(d.candidates[i])+'">'+esc(d.candidates[i])+"</button>"}
$("cl").innerHTML=h;var b=document.getElementsByTagName("button");for(i=0;i<b.length;i++)if(b[i].className=="pick")b[i].onclick=function(){setDir(this.getAttribute("data-p"))}})}
function setDir(p){get("/api/cloud/set?dir="+encodeURIComponent(p),function(d){if(d&&!d.ok)alert(d.error);loadCloud()})}
function loadUp(){get("/api/update",function(d){if(!d){$("up").innerHTML="Нет связи";return}
var h="Установлена версия <b>__VERSION__</b>. "+(d.state?esc(d.state)+".":"");if(d.available)h+=" Новая версия: <b>"+esc(d.available)+"</b>"+(d.notes?" — "+esc(d.notes):"");
if(d.error)h+='<p class="err">'+esc(d.error)+"</p>";$("up").innerHTML=h})}
$("setd").onclick=function(){setDir($("dir").value)};$("off").onclick=function(){setDir("")};
$("chk").onclick=function(){$("up").innerHTML="Проверяю…";get("/api/update/check",function(d){loadUp()})};
loadCloud();loadUp();
</script></body></html>
""".replace("__VERSION__", VERSION)

IMPORT_PAGE = u"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Мое_ютуб — импорт подписок</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:720px;margin:30px auto;padding:0 16px;color:#222}
h1{font-size:22px}li{margin:6px 0}#res{margin-top:16px;font-weight:bold}
textarea{width:100%;height:120px}</style></head><body>
<h1>Импорт подписок YouTube</h1>
<ol>
<li>Откройте <b>takeout.google.com</b>, нажмите «Отменить выбор», найдите «YouTube и YouTube Music»,
нажмите «Все данные YouTube», оставьте только «подписки» и создайте архив.</li>
<li>Распакуйте архив и найдите файл <b>subscriptions.csv</b> (в папке YouTube).</li>
<li>Выберите этот файл здесь (пароль от аккаунта не нужен):</li>
</ol>
<input type="file" id="f" accept=".csv,.txt">
<p>или вставьте список ссылок на каналы (по одной на строку):</p>
<textarea id="t"></textarea><br><button id="go">Импортировать</button>
<div id="res"></div>
<script>
function send(text){var x=new XMLHttpRequest();x.open("POST","/api/subs/import",true);
x.setRequestHeader("Content-Type","text/plain; charset=utf-8");
x.onreadystatechange=function(){if(x.readyState==4){var d=null;try{d=JSON.parse(x.responseText)}catch(e){}
document.getElementById("res").textContent=d&&!d.error?("Готово. Добавлено каналов: "+d.added+", всего подписок: "+d.total+
(d.skipped?(", пропущено ссылок: "+d.skipped):"")+". На iPad откройте вкладку «Подписки».") :"Ошибка: "+(d&&d.error||x.status)}};
document.getElementById("res").textContent="Загружаю…";x.send(text)}
document.getElementById("f").onchange=function(){var r=new FileReader();r.onload=function(){send(r.result)};r.readAsText(this.files[0],"utf-8")};
document.getElementById("go").onclick=function(){var v=document.getElementById("t").value;if(v)send(v)};
</script></body></html>
"""


# --------------------------------------------------------------------------
# HTTP-сервер
# --------------------------------------------------------------------------
def local_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except Exception:
        pass
    if os.name != "nt":
        try:
            out = subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, timeout=3).stdout.decode("utf-8", "ignore")
            for m in re.finditer(r"inet (\d+\.\d+\.\d+\.\d+)", out):
                ip = m.group(1)
                if ip not in ips and not ip.startswith("127."):
                    ips.append(ip)
        except Exception:
            pass
    return ips


def discovery_loop():
    """Отвечает на широковещательный запрос iPad: «где сервер?» — iPad сам находит адрес."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", DISCOVERY_PORT))
    except OSError as e:
        sys.stderr.write("[автопоиск] порт %d занят или недоступен: %s\n" % (DISCOVERY_PORT, e))
        return
    name = socket.gethostname().replace("|", " ")
    while True:
        try:
            data, addr = s.recvfrom(512)
        except OSError:
            time.sleep(1)
            continue
        if data.startswith(b"MOE_YT_DISCOVER"):
            try:
                s.sendto(("MOE_YT_HERE|%d|%s|%s" % (PORT, VERSION, name)).encode("utf-8", "replace"), addr)
            except OSError:
                pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MoeYoutube/" + VERSION

    def log_message(self, fmt, *args):
        line = fmt % args
        if "/api/subs " in line or "/api/thumb/" in line:
            return
        sys.stderr.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), line))

    # ---- вспомогательные ----
    def send_bytes(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, obj, code=200):
        self.send_bytes(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            traceback.print_exc()
            try:
                self.send_json({"error": "internal"}, 500)
            except Exception:
                pass

    def do_POST(self):
        try:
            u = urllib.parse.urlparse(self.path)
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n > 8 * 1024 * 1024:
                return self.send_json({"error": "слишком большой файл"}, 413)
            body = self.rfile.read(n) if n > 0 else b""
            if u.path == "/api/subs/import":
                text = body.decode("utf-8-sig", "replace")
                return self.send_json(import_subs(text))
            return self.send_json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            traceback.print_exc()
            try:
                self.send_json({"error": "internal"}, 500)
            except Exception:
                pass

    # ---- маршруты ----
    def route(self):
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        p = u.path

        def arg(name, default=""):
            return (qs.get(name) or [default])[0]

        if p in ("/", "/web"):
            return self.send_bytes(200, WEB_PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if p == "/import":
            return self.send_bytes(200, IMPORT_PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if p == "/settings":
            return self.send_bytes(200, SETTINGS_PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if p == "/api/cloud":
            return self.send_json(cloud_info())
        if p == "/api/cloud/set":
            ok, err = cloud_set(arg("dir"))
            return self.send_json({"ok": ok, "error": err if not ok else (err or "")})
        if p == "/api/update":
            return self.send_json(dict(UPDATE))
        if p == "/api/update/check":
            return self.send_json(check_update(apply=arg("apply") == "1"))

        if p == "/api/ping":
            return self.send_json({"app": "moe_youtube", "version": VERSION,
                                   "ffmpeg": bool(FFMPEG), "ffprobe": bool(FFPROBE),
                                   "js": sorted(js_runtimes().keys()), "stream_min": STREAM_MIN_MIN,
                                   "ytdlp": ytdlp_version() or "", "subs": len(SUBS["channels"]),
                                   "later": len(LATER["items"]), "name": socket.gethostname(),
                                   "update": UPDATE["available"], "cloud": bool(cloud_dir())})

        if p == "/api/search":
            q = arg("q").strip()
            if not q:
                return self.send_json({"results": []})
            try:
                n = max(1, min(40, int(arg("n", "20"))))
            except ValueError:
                n = 20
            try:
                kind, val = parse_query(q)
                if kind == "video":
                    try:
                        return self.send_json({"results": [oembed(val)]})
                    except Exception:
                        return self.send_json({"results": [{"id": val, "title": "Видео " + val, "channel": "",
                                                            "channel_id": "", "duration": 0, "views": 0}]})
                if kind == "playlist":
                    return self.send_json({"results": do_playlist(val)})
                if kind in ("channel", "channel_url"):
                    cid = val if kind == "channel" else resolve_channel_page(val)
                    if not cid:
                        return self.send_json({"results": [], "error": "Не удалось определить канал по ссылке."}, 502)
                    return self.send_json({"results": [], "channel": {"id": cid, "name": ""}})
                return self.send_json({"results": do_search(val, n)})
            except Exception as e:
                traceback.print_exc()
                return self.send_json({"results": [], "error": human_error(str(e))}, 502)

        if p == "/api/channel":
            cid = arg("id")
            if not CHANNEL_ID_RE.match(cid):
                return self.send_json({"error": "Неверный id канала"}, 400)
            try:
                n = max(5, min(60, int(arg("n", "40"))))
            except ValueError:
                n = 40
            try:
                name, results = do_channel(cid, n)
            except Exception as e:
                traceback.print_exc()
                return self.send_json({"results": [], "error": human_error(str(e))}, 502)
            with DATA_LOCK:
                sub = cid in SUBS["channels"]
                if not name:
                    name = (SUBS["channels"].get(cid) or {}).get("name", "")
            return self.send_json({"channel": {"id": cid, "name": name, "subscribed": sub}, "results": results})

        if p == "/api/subs":
            return self.send_json({"subs": subs_list(), "new": subs_new_count()})
        if p == "/api/subs/add":
            cid = arg("id")
            if not subs_add(cid, arg("name")):
                return self.send_json({"error": "Неверный id канала"}, 400)
            return self.send_json({"ok": True})
        if p == "/api/subs/remove":
            subs_remove(arg("id"))
            return self.send_json({"ok": True})

        if p == "/api/feed":
            if arg("refresh") == "1":
                refresh_now()
            try:
                n = max(5, min(300, int(arg("n", "80"))))
            except ValueError:
                n = 80
            return self.send_json(api_feed(n))
        if p == "/api/feed/seen":
            feed_mark_seen()
            return self.send_json({"ok": True, "new": subs_new_count()})

        if p == "/api/later":
            return self.send_json({"results": later_list()})
        if p == "/api/later/add":
            vid = arg("id")
            try:
                dur = int(arg("duration", "0"))
            except ValueError:
                dur = 0
            ok = later_add({"id": vid, "title": arg("title")[:200], "channel": arg("channel")[:100],
                            "channel_id": arg("channel_id") if CHANNEL_ID_RE.match(arg("channel_id")) else "",
                            "duration": dur})
            return self.send_json({"ok": ok}, 200 if ok else 400)
        if p == "/api/later/remove":
            later_remove(arg("id"))
            return self.send_json({"ok": True})

        if p == "/api/cache":
            return self.send_json(cache_info())
        if p == "/api/cache/clear":
            if arg("confirm") != "1":
                return self.send_json({"error": "нужно confirm=1"}, 400)
            return self.send_json({"freed": cache_clear()})

        if p == "/api/status":
            vid = arg("id")
            if not VIDEO_ID_RE.match(vid):
                return self.send_json({"state": "error", "error": "Неверный id видео"}, 400)
            try:
                q = int(arg("q", str(DEFAULT_QUALITY)))
            except ValueError:
                q = DEFAULT_QUALITY
            if q not in ALLOWED_QUALITY:
                q = DEFAULT_QUALITY
            return self.send_json(get_status(vid, q, arg("full") == "1"))

        m = re.match(r"^/api/thumb/([A-Za-z0-9_-]{11})\.jpg$", p)
        if m:
            data = get_thumb(m.group(1))
            if not data:
                return self.send_bytes(404, b"", "image/jpeg")
            return self.send_bytes(200, data, "image/jpeg", {"Cache-Control": "max-age=86400"})

        m = re.match(r"^/hls/([A-Za-z0-9_-]{11}_\d+)/([A-Za-z0-9_.-]+\.(m3u8|ts))$", p)
        if m:
            ctype = "application/vnd.apple.mpegurl" if m.group(3) == "m3u8" else "video/mp2t"
            return self.serve_file(os.path.join(hls_dir(m.group(1)), m.group(2)), ctype, nocache=(m.group(3) == "m3u8"))

        m = re.match(r"^/file/([A-Za-z0-9_-]{11})_(\d+)\.(mp4|m4a)$", p)
        if m:
            ctype = "audio/mp4" if m.group(3) == "m4a" else "video/mp4"
            return self.serve_file(os.path.join(CACHE_DIR, "%s_%s.%s" % (m.group(1), m.group(2), m.group(3))), ctype)

        self.send_json({"error": "not found"}, 404)

    def serve_file(self, path, ctype="video/mp4", nocache=False):
        if not os.path.isfile(path):
            return self.send_json({"error": "not ready"}, 404)
        size = os.path.getsize(path)
        start, end = 0, size - 1
        code = 200
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = min(int(m.group(2)), size - 1)
                else:  # последние N байт
                    start = max(0, size - int(m.group(2)))
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                code = 206
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        if nocache:
            self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(length))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(256 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 32


def main():
    print("=" * 60)
    print(" Мое_ютуб сервер %s" % VERSION)
    print("=" * 60)
    print("Готовлю всё необходимое (при первом запуске это займёт пару минут)…")
    ensure_tools()
    yv = None
    try:
        yv = ensure_ytdlp()
    except Exception as e:
        print("  yt-dlp: ошибка подготовки: %s" % e)
    print("")
    print("yt-dlp:  %s" % (yv or "НЕ УСТАНОВЛЕН (нужен интернет при первом запуске)"))
    print("ffmpeg:  %s" % (FFMPEG or "НЕ НАЙДЕН"))
    print("ffprobe: %s" % (FFPROBE or "НЕ НАЙДЕН"))
    rt = js_runtimes()
    print("JS-движок для yt-dlp: %s" % (", ".join(rt) if rt else "НЕ НАЙДЕН"))
    if not FFMPEG and os.name != "nt":
        print("  Установите ffmpeg: в Termux — pkg install ffmpeg, в Linux — через менеджер пакетов.")
    if not rt and os.name != "nt":
        print("  Установите nodejs: в Termux — pkg install nodejs, в Linux — через менеджер пакетов.")
    try:
        httpd = Server(("0.0.0.0", PORT), Handler)
    except OSError as e:
        print("Не удалось открыть порт %d: %s" % (PORT, e))
        print("Возможно, сервер уже запущен в другом окне.")
        try:
            input("Нажмите Enter, чтобы закрыть...")
        except EOFError:
            pass
        return
    threading.Thread(target=discovery_loop, daemon=True).start()
    threading.Thread(target=poll_loop, daemon=True).start()
    threading.Thread(target=cloud_loop, daemon=True).start()
    if APP_UPDATE:
        threading.Thread(target=update_loop, daemon=True).start()
    ok = bool(yv and FFMPEG and rt)
    print("")
    print(("ВСЁ РАБОТАЕТ. " if ok else "ВНИМАНИЕ: готово не всё (см. выше). ") + "Сервер запущен.")
    ips = local_ips()
    print("На iPad в приложении: Настройки → «Найти ПК автоматически» (или введите адрес):")
    for ip in ips or ["<адрес ПК>"]:
        print("    http://%s:%d" % (ip, PORT))
    print("iPad и этот компьютер должны быть в одной сети Wi-Fi (или iPad — в раздаче этого устройства).")
    print("Подписок: %d. Импорт подписок из Google Takeout: http://localhost:%d/import" % (len(SUBS["channels"]), PORT))
    print("Облако и обновления: http://localhost:%d/settings%s" % (PORT, ("  (облако: %s)" % cloud_dir()) if cloud_dir() else ""))
    print("Данные и кэш лежат здесь: %s" % WORK_DIR)
    print("Окно не закрывайте — это и есть сервер.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
