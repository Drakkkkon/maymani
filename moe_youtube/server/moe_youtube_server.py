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

_NO_CONSOLE = sys.stdout is None or sys.stderr is None  # exe без окна консоли
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = sys.stdout
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

VERSION = "0.6.0"
PORT = int(os.environ.get("MOE_YT_PORT", "8765"))
PREP = {"done": True, "msg": ""}  # подготовка компонентов (в окне программы показывается, пока идёт)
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
LOG_PATH = ""


def setup_log():
    """Если окна консоли нет — всё, что программа «говорит», пишем в server.log."""
    global LOG_PATH
    if LOG_PATH:
        return
    try:
        LOG_PATH = os.path.join(WORK_DIR, "server.log")
        if os.path.isfile(LOG_PATH) and os.path.getsize(LOG_PATH) > 2 * 1024 * 1024:
            os.replace(LOG_PATH, LOG_PATH + ".old")
        sys.stdout = sys.stderr = open(LOG_PATH, "a", encoding="utf-8", errors="replace", buffering=1)
        print("---- запуск %s, версия %s ----" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION))
    except Exception:
        LOG_PATH = ""


if _NO_CONSOLE and os.name == "nt":
    # программа без окна консоли: ffmpeg, deno и прочие не должны мигать чёрными окнами
    _popen_init = subprocess.Popen.__init__

    def _popen_quiet(self, *a, **kw):
        kw["creationflags"] = kw.get("creationflags", 0) | 0x08000000  # CREATE_NO_WINDOW
        _popen_init(self, *a, **kw)
    subprocess.Popen.__init__ = _popen_quiet
if _NO_CONSOLE:
    setup_log()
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
                    PREP["msg"] = "Скачиваю %s: %d%% (%d из %d МБ)" % (label, got * 100 // total, got >> 20, total >> 20)
                    sys.stdout.write("\r    %s: %d%% (%d из %d МБ)   " % (label, got * 100 // total, got >> 20, total >> 20))
                else:
                    PREP["msg"] = "Скачиваю %s: %d МБ" % (label, got >> 20)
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
    kw["t"] = time.time()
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
        if not apply or not app_update_enabled():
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
    subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000 | 0x00000200, close_fds=True)
    try:
        tray_stop()
    except Exception:
        pass
    time.sleep(0.5)
    os._exit(0)


# --------------------------------------------------------------------------
# Окно программы (Windows): состояние для страницы /app, настройки, значок в трее
# --------------------------------------------------------------------------
IPAD = {"ip": "", "t": 0.0}
GUI = {"tray_ok": False, "tray_hwnd": 0, "proc": None, "exit": threading.Event()}
_STATE_CACHE = {"t": 0.0, "v": None}
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Moe_youtube"
STARTUP_LNK = "Мое_ютуб сервер.lnk"
WINDOW_TITLE = "Мое_ютуб сервер"


def app_update_enabled():
    return APP_UPDATE and get_settings().get("auto_update", True) is not False


def _startup_lnk():
    return os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Start Menu", "Programs", "Startup", STARTUP_LNK)


def autostart_get():
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        pass
    return os.path.isfile(_startup_lnk())


def autostart_set(on):
    """Возвращает текст ошибки или пустую строку."""
    if os.name != "nt":
        return "Автозапуск есть только в Windows"
    if on and not _frozen():
        return "Автозапуск работает у установленной программы (exe)"
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:  # создаёт ключ, если его нет
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, '"%s" --minimized' % sys.executable)
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        if not on:
            try:
                os.remove(_startup_lnk())  # ярлык, который мог создать установщик
            except OSError:
                pass
        return ""
    except Exception as e:
        return "Не удалось изменить автозапуск: %s" % e


def app_settings():
    st = get_settings()
    th = st.get("theme") if st.get("theme") in ("system", "light", "dark") else "system"
    return {"theme": th, "startup": autostart_get(), "tray": st.get("tray", True) is not False,
            "auto_update": st.get("auto_update", True) is not False}


def set_app_settings(ch):
    err = ""
    with DATA_LOCK:
        st = get_settings()
        if ch.get("theme") in ("system", "light", "dark"):
            st["theme"] = ch["theme"]
        if "tray" in ch:
            st["tray"] = ch["tray"] == "1"
        if "auto_update" in ch:
            st["auto_update"] = ch["auto_update"] == "1"
        save_json(SETTINGS_FILE, st)
    if "startup" in ch:
        err = autostart_set(ch["startup"] == "1")
    out = {"ok": not err, "settings": app_settings()}
    if err:
        out["error"] = err
    return out


JOB_WORDS = {"queued": "В очереди", "downloading": "Скачиваю", "streaming": "Готовлю поток для iPad",
             "processing": "Обрабатываю для iPad", "transcoding": "Перекодирую для iPad",
             "ready": "Готово", "streamed": "Поток готов"}


def app_jobs():
    now = time.time()
    seen = {}
    with JOBS_LOCK:
        for key, j in JOBS.items():
            base = key.split(":")[0]
            if "_" not in base or now - j.get("t", 0) > 1800:
                continue
            vid, q = base.rsplit("_", 1)
            if base not in seen or j.get("t", 0) > seen[base][1].get("t", 0):
                seen[base] = ((vid, q), dict(j))
    out = []
    for (vid, q), j in sorted(seen.values(), key=lambda x: -x[1].get("t", 0))[:8]:
        st = j.get("state", "")
        kind = "Только звук" if q == "0" else ("%sp" % q)
        label = JOB_WORDS.get(st, st)
        pct = int(j.get("percent") or 0)
        if st == "downloading":
            label += " · %d%%" % pct
        if st == "error":
            label = "Ошибка: %s" % (j.get("error") or "не получилось")
        out.append({"id": vid if VIDEO_ID_RE.match(vid) else "", "title": j.get("title") or ("Видео " + vid),
                    "label": "%s · %s" % (label, kind), "percent": 100 if st in ("ready", "streamed") else pct,
                    "error": st == "error"})
    return out


def app_state():
    now = time.time()
    c = _STATE_CACHE
    if not c["v"] or now - c["t"] > 15 or c.get("prep") != PREP["done"]:  # тяжёлое — не чаще раза в 15 секунд и сразу после подготовки
        try:
            c["v"] = {"ytdlp": ytdlp_version() or "", "ffmpeg": bool(FFMPEG), "js": sorted(js_runtimes().keys()),
                      "cache": cache_info()}
        except Exception:
            c["v"] = c["v"] or {"ytdlp": "", "ffmpeg": False, "js": [], "cache": {"bytes": 0, "files": 0, "limit_gb": MAX_CACHE_GB}}
        c["t"], c["prep"] = now, PREP["done"]
    newby = {}
    with DATA_LOCK:
        for v in FEED["videos"].values():
            cid = v.get("channel_id")
            if not v.get("seen") and cid in SUBS["channels"] and (SHOW_SHORTS or not v.get("short")):
                newby[cid] = newby.get(cid, 0) + 1
    subs = [dict(x, new=newby.get(x["id"], 0)) for x in subs_list()]
    ci = cloud_info()
    ci["sync_ago"] = int(now - ci["last_sync"]) if ci["last_sync"] else None
    up = dict(UPDATE)
    up["checked_ago"] = int(now - up["checked"]) if up.get("checked") else None
    last = POLL_STATE.get("last") or 0
    return {"version": VERSION, "port": PORT, "ips": local_ips(), "name": socket.gethostname(),
            "ytdlp": c["v"]["ytdlp"], "ffmpeg": c["v"]["ffmpeg"], "js": c["v"]["js"], "cache": c["v"]["cache"],
            "prep": dict(PREP), "subs": subs, "subs_new": sum(newby.values()), "later": len(LATER["items"]),
            "poll_min": POLL_MIN, "poll_ago": int(now - last) if last else None,
            "jobs": app_jobs(), "cloud": ci, "update": up, "settings": app_settings(),
            "ipad": {"ip": IPAD["ip"], "ago": int(now - IPAD["t"]) if IPAD["t"] else None},
            "frozen": _frozen(), "windows": os.name == "nt", "tray_ok": GUI["tray_ok"], "app_update": APP_UPDATE,
            "workdir": WORK_DIR, "log": LOG_PATH, "lib": lib_state()}


def _msgbox(text):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, WINDOW_TITLE, 0x10)
            return
        except Exception:
            pass
    print(text)


def ping_local():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % PORT, timeout=2) as r:
            return json.loads(r.read().decode("utf-8")).get("app") == "moe_youtube"
    except Exception:
        return False


def find_browser():
    edge, chrome = [], []
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        b = os.environ.get(env)
        if b:
            edge.append(os.path.join(b, "Microsoft", "Edge", "Application", "msedge.exe"))
            chrome.append(os.path.join(b, "Google", "Chrome", "Application", "chrome.exe"))
    for c in edge + chrome:
        if os.path.isfile(c):
            return c
    return ""


def _focus_window():
    """Если окно программы уже открыто — выводит его на передний план."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        h = u.FindWindowW(None, WINDOW_TITLE)
        if not h:
            return False
        u.ShowWindow(h, 9)  # SW_RESTORE
        u.SetForegroundWindow(h)
        return True
    except Exception:
        return False


def open_window(page=""):
    if os.environ.get("MOE_YT_NO_WINDOW") == "1":
        return
    url = "http://127.0.0.1:%d/app%s" % (PORT, ("#" + page) if page else "")
    if _focus_window():
        return
    exe = find_browser()
    if not exe:
        import webbrowser
        webbrowser.open(url)
        return
    prof = os.path.join(WORK_DIR, "ui_profile")
    args = [exe, "--app=" + url, "--user-data-dir=" + prof, "--window-size=1100,760", "--no-first-run",
            "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-features=Translate"]
    try:
        proc = subprocess.Popen(args, close_fds=True)
    except Exception as e:
        print("[окно] не удалось открыть: %s" % e)
        import webbrowser
        webbrowser.open(url)
        return
    GUI["proc"] = proc
    threading.Thread(target=_watch_window, args=(proc, time.time(), url), daemon=True).start()


def _watch_window(proc, t0, url):
    proc.wait()
    if time.time() - t0 < 4:  # окно не открылось — показываем в обычном браузере
        import webbrowser
        webbrowser.open(url)
        return
    if not (GUI["tray_ok"] and app_settings()["tray"]):
        GUI["exit"].set()  # значка в трее нет или он не нужен — закрыли окно, закрыли программу


def tray_start():
    """Значок у часов: левый щелчок — открыть окно, правый — меню. Возвращает True, если получилось."""
    if os.name != "nt" or os.environ.get("MOE_YT_NO_TRAY") == "1":
        return False
    res = {}
    ready = threading.Event()

    def run():
        try:
            import ctypes
            from ctypes import wintypes as w
            u, sh, k = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.kernel32
            LRESULT = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

            class WNDCLASS(ctypes.Structure):
                _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                            ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                            ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]

            class NID(ctypes.Structure):
                _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                            ("hIcon", w.HICON), ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
                            ("szInfo", w.WCHAR * 256), ("uTimeout", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                            ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
            u.DefWindowProcW.restype = LRESULT
            u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
            u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                          ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
            u.CreateWindowExW.restype = w.HWND
            u.CreatePopupMenu.restype = w.HMENU
            u.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
            u.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
            u.DestroyMenu.argtypes = [w.HMENU]
            u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
            u.SetForegroundWindow.argtypes = [w.HWND]
            u.DestroyWindow.argtypes = [w.HWND]
            u.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
            sh.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NID)]
            sh.ExtractIconW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT]
            sh.ExtractIconW.restype = w.HICON
            u.DestroyIcon.argtypes = [w.HICON]

            u.RegisterWindowMessageW.argtypes = [w.LPCWSTR]
            u.LoadIconW.argtypes = [w.HINSTANCE, ctypes.c_void_p]
            u.LoadIconW.restype = w.HICON
            k.GetModuleHandleW.argtypes = [w.LPCWSTR]
            k.GetModuleHandleW.restype = w.HMODULE
            WM_TRAY, WM_DESTROY, WM_CLOSE = 0x401, 0x2, 0x10
            taskbar_created = u.RegisterWindowMessageW("TaskbarCreated")
            icon = sh.ExtractIconW(None, sys.executable, 0) if _frozen() else None
            if not icon:
                icon = u.LoadIconW(None, 32512)  # стандартный значок приложения
            nid = NID()
            nid.cbSize = ctypes.sizeof(NID)
            nid.uFlags = 0x1 | 0x2 | 0x4  # NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAY
            nid.hIcon = icon
            nid.szTip = "Мое_ютуб сервер"

            def add():
                return sh.Shell_NotifyIconW(0, ctypes.byref(nid))  # NIM_ADD

            def menu(hwnd):
                m = u.CreatePopupMenu()
                u.AppendMenuW(m, 0, 1, "Открыть окно")
                u.AppendMenuW(m, 0, 2, "Копировать адрес для iPad")
                u.AppendMenuW(m, 0x800, 0, None)  # разделитель
                u.AppendMenuW(m, 0, 3, "Выход")
                pt = POINT()
                u.GetCursorPos(ctypes.byref(pt))
                u.SetForegroundWindow(hwnd)
                cmd = u.TrackPopupMenu(m, 0x100 | 0x80, pt.x, pt.y, 0, hwnd, None)  # TPM_RETURNCMD | TPM_NONOTIFY
                u.PostMessageW(hwnd, 0, 0, 0)
                u.DestroyMenu(m)
                return cmd

            def proc(hwnd, msg, wp, lp):
                try:
                    if msg == WM_TRAY:
                        ev = lp & 0xFFFF
                        if ev in (0x202, 0x203):  # левая кнопка отпущена / двойной щелчок
                            threading.Thread(target=open_window, daemon=True).start()
                        elif ev == 0x205:  # правая кнопка отпущена
                            cmd = menu(hwnd)
                            if cmd == 1:
                                threading.Thread(target=open_window, daemon=True).start()
                            elif cmd == 2:
                                ips = local_ips()
                                _clipboard_set("http://%s:%d" % ((ips or ["localhost"])[0], PORT))
                            elif cmd == 3:
                                GUI["exit"].set()
                        return 0
                    if msg == taskbar_created:  # Проводник перезапустился — вернуть значок
                        add()
                        return 0
                    if msg == WM_CLOSE:
                        u.DestroyWindow(hwnd)
                        return 0
                    if msg == WM_DESTROY:
                        sh.Shell_NotifyIconW(2, ctypes.byref(nid))  # NIM_DELETE
                        u.PostQuitMessage(0)
                        return 0
                except Exception:
                    traceback.print_exc()
                return u.DefWindowProcW(hwnd, msg, wp, lp)

            cb = WNDPROC(proc)
            wc = WNDCLASS()
            wc.lpfnWndProc = cb
            wc.hInstance = k.GetModuleHandleW(None)
            wc.lpszClassName = "MoeYoutubeTray"
            if not u.RegisterClassW(ctypes.byref(wc)):
                raise OSError("RegisterClassW: %d" % ctypes.get_last_error())
            hwnd = u.CreateWindowExW(0, "MoeYoutubeTray", "Moe_youtube_tray", 0, 0, 0, 0, 0, None, None, wc.hInstance, None)
            if not hwnd:
                raise OSError("CreateWindowExW не создал окно")
            nid.hWnd = hwnd
            nid.uID = 1
            if not add():
                raise OSError("Shell_NotifyIconW не добавил значок")
            GUI["tray_hwnd"] = hwnd
            res["ok"] = True
            ready.set()
            msg = w.MSG()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))
        except Exception as e:
            res["err"] = str(e)
            traceback.print_exc()
        finally:
            ready.set()

    threading.Thread(target=run, daemon=True).start()
    ready.wait(5)
    GUI["tray_ok"] = bool(res.get("ok"))
    print("[трей] %s" % ("значок добавлен" if GUI["tray_ok"] else "не получилось: %s" % res.get("err", "нет ответа")))
    return GUI["tray_ok"]


def tray_stop():
    h = GUI.get("tray_hwnd")
    if h and os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.PostMessageW(h, 0x10, 0, 0)  # WM_CLOSE
            time.sleep(0.15)
        except Exception:
            pass


def _clipboard_set(text):
    try:
        subprocess.run(["clip"], input=text.encode("utf-16le"), creationflags=0x08000000, timeout=5)
    except Exception:
        pass


def _prepare():
    try:
        PREP["msg"] = "Проверяю нужные компоненты…"
        ensure_tools()
        PREP["msg"] = "Проверяю загрузчик yt-dlp…"
        ensure_ytdlp()
    except Exception:
        traceback.print_exc()
    PREP["done"] = True
    PREP["msg"] = ""


def gui_wanted():
    if os.environ.get("MOE_YT_CONSOLE") == "1" or "--console" in sys.argv:
        return False
    return os.environ.get("MOE_YT_GUI") == "1" or (os.name == "nt" and _frozen())


def gui_main():
    minimized = "--minimized" in sys.argv
    if ping_local():  # программа уже запущена — просто показываем её окно
        if not minimized:
            open_window()
        return
    try:
        httpd = Server(("0.0.0.0", PORT), Handler)
    except OSError as e:
        time.sleep(2)
        if ping_local():  # второй экземпляр запустился одновременно с первым
            if not minimized:
                open_window()
            return
        if not minimized:
            _msgbox("Не удалось открыть порт %d: %s\nВозможно, его занимает другая программа." % (PORT, e))
        return
    setup_log()
    PREP["done"], PREP["msg"] = False, "Запускаюсь…"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for fn in (discovery_loop, poll_loop, cloud_loop, lib_loop):
        threading.Thread(target=fn, daemon=True).start()
    if APP_UPDATE:
        threading.Thread(target=update_loop, daemon=True).start()
    threading.Thread(target=_prepare, daemon=True).start()
    print("Сервер запущен на порту %d (окно программы: http://127.0.0.1:%d/app)." % (PORT, PORT))
    tray_start()
    if not minimized or not GUI["tray_ok"]:
        open_window()
    GUI["exit"].wait()
    tray_stop()
    os._exit(0)



def update_loop():
    time.sleep(12)
    while True:
        try:
            check_update(apply=True)
        except Exception:
            traceback.print_exc()
        time.sleep(6 * 3600)


# <<APP_PAGE
APP_PAGE = r"""<!DOCTYPE html>
<html lang="ru" translate="no"><head><meta charset="utf-8"><meta name="google" content="notranslate">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Мое_ютуб сервер</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect width='16' height='16' rx='4' fill='%230067c0'/%3E%3Cpath d='M6 4.5v7l5.5-3.5z' fill='%23fff'/%3E%3C/svg%3E">
<style>
:root{--mica:#f3f3f3;--layer:#fbfbfb;--card:#fff;--stroke:#e3e3e3;--text:#1a1a1a;--text2:#5c5c5c;--acc:#0067c0;--onacc:#fff;--sel:#e8e8e8;--hov:#ececec;--btn:#fdfdfd;--btns:#d6d6d6;--ok:#0f7b0f;--okbg:#dff6dd;--warn:#9d5d00;--warnbg:#fff4ce;--err:#c42b1c;--errbg:#fde7e9;--track:#d8d8d8;--info:#e8f1fa;color-scheme:light}
:root.dark{--mica:#202020;--layer:#272727;--card:#2f2f2f;--stroke:#3d3d3d;--text:#fff;--text2:#c9c9c9;--acc:#60cdff;--onacc:#00263b;--sel:#383838;--hov:#333;--btn:#3a3a3a;--btns:#4a4a4a;--ok:#6ccb5f;--okbg:#2b3a29;--warn:#fce100;--warnbg:#433519;--err:#ff99a4;--errbg:#442726;--track:#5a5a5a;--info:#273543;color-scheme:dark}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{font-family:'Segoe UI Variable Text','Segoe UI','Noto Sans',system-ui,sans-serif;font-size:14px;background:var(--mica);color:var(--text);overflow:hidden;-webkit-font-smoothing:antialiased}
button{font-family:inherit;cursor:pointer;color:var(--text)}
input[type=text]{font-family:inherit;font-size:14px;height:32px;padding:0 10px;border:1px solid var(--btns);border-bottom-color:var(--text2);border-radius:4px;background:var(--btn);color:var(--text);min-width:0}
input[type=text]:focus{outline:2px solid var(--acc);outline-offset:-1px}
button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
#app{display:flex;height:100vh}
nav{width:250px;flex:none;padding:12px 8px 8px;display:flex;flex-direction:column;gap:2px}
.brand{display:flex;align-items:center;gap:10px;padding:2px 12px 14px;font-size:13px}
.nav{position:relative;display:flex;align-items:center;gap:14px;height:40px;padding:0 12px;border:0;border-radius:4px;background:none;font-size:14px;text-align:left;width:100%}
.nav:hover{background:var(--hov)}.nav.sel{background:var(--sel)}
.nav .bar{position:absolute;left:0;top:10px;width:3px;height:20px;border-radius:2px;background:var(--acc)}
.nav .dot{margin-left:auto;min-width:18px;height:18px;border-radius:9px;background:var(--acc);color:var(--onacc);font-size:11px;font-weight:600;display:flex;align-items:center;justify-content:center;padding:0 5px}
main{flex:1;min-width:0;background:var(--layer);border-top:1px solid var(--stroke);border-left:1px solid var(--stroke);border-top-left-radius:8px;padding:0 40px 28px;overflow:auto;margin-top:8px}
h1{margin:22px 0 16px;font-size:28px;font-weight:600}
h2{margin:20px 0 10px;font-size:16px;font-weight:600}
.card{background:var(--card);border:1px solid var(--stroke);border-radius:8px}
.row{display:flex;align-items:center;gap:16px;padding:16px 20px;border-bottom:1px solid var(--stroke)}
.row:last-child,.list>div:last-child{border-bottom:0}
.row .grow{flex:1;min-width:0}
.t1{font-size:14px;font-weight:600}.t2{font-size:13px;color:var(--text2);margin-top:2px}
.b{height:32px;padding:0 16px;border:1px solid var(--btns);border-radius:4px;background:var(--btn);font-size:14px;white-space:nowrap}
.b:hover{filter:brightness(.96)}.b.p{border-color:transparent;background:var(--acc);color:var(--onacc)}
.b.sm{height:28px;padding:0 12px;font-size:13px}
.b[disabled]{opacity:.5;cursor:default}
.circle{width:48px;height:48px;border-radius:24px;display:flex;align-items:center;justify-content:center;flex:none}
.circle.ok{background:var(--okbg);color:var(--ok)}.circle.warn{background:var(--warnbg);color:var(--warn)}.circle.busy{background:var(--info);color:var(--acc)}
.spin{animation:sp 1.1s linear infinite}@keyframes sp{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.spin{animation:none}}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:12px}
.tile{padding:14px 16px}.tile .n{font-size:12px;color:var(--text2)}.tile .v{font-size:16px;font-weight:600;margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.tile .s{font-size:12px;margin-top:2px;color:var(--ok)}.tile .s.w{color:var(--warn)}
.addr{margin-top:18px;padding:12px 14px;border-radius:6px;background:var(--mica);display:flex;align-items:center;justify-content:space-between;gap:16px}
.job{display:flex;align-items:center;gap:14px;padding:12px 16px;border-bottom:1px solid var(--stroke)}
.thumb{width:80px;height:45px;border-radius:4px;background:var(--track);flex:none;overflow:hidden;display:flex;align-items:center;justify-content:center;color:var(--text2)}
.thumb img{width:100%;height:100%;object-fit:cover}
.bar{height:4px;border-radius:2px;background:var(--track);margin-top:8px}.bar>div{height:4px;border-radius:2px;background:var(--acc)}
.ell{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.info{display:flex;align-items:center;gap:12px;padding:12px 16px;border-radius:4px;background:var(--info);font-size:14px}
.info.err{background:var(--errbg)}.info.ok{background:var(--okbg)}.info.warn{background:var(--warnbg)}
.av{width:36px;height:36px;border-radius:18px;background:var(--acc);color:var(--onacc);display:flex;align-items:center;justify-content:center;font-weight:600;flex:none}
.sw{width:40px;height:20px;border-radius:10px;padding:0;border:1px solid var(--text);background:transparent;position:relative;flex:none}
.sw .k{position:absolute;top:3px;left:3px;width:12px;height:12px;border-radius:6px;background:var(--text);transition:transform .15s}
.sw.on{background:var(--acc);border-color:var(--acc)}.sw.on .k{background:var(--onacc);transform:translateX(20px)}
.sw[disabled]{opacity:.5;cursor:default}
@media (prefers-reduced-motion:reduce){.sw .k{transition:none}}
.seg{display:flex;padding:2px;border-radius:6px;background:var(--mica);border:1px solid var(--stroke)}
.seg button{height:28px;padding:0 14px;border:0;border-radius:4px;background:none;font-size:13px}
.seg button.sel{background:var(--card);box-shadow:0 1px 2px rgba(0,0,0,.2)}
.step{display:flex;align-items:center;gap:16px;padding:14px 20px;border-bottom:1px solid var(--stroke)}
.step .n{width:28px;height:28px;border-radius:14px;background:var(--acc);color:var(--onacc);display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:600;flex:none}
.dotl{display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:10px;vertical-align:middle}
.muted{color:var(--text2)}.small{font-size:12px}
.hint{margin-top:12px;font-size:13px;color:var(--text2)}
.empty{padding:28px 20px;text-align:center;color:var(--text2)}
.mono{font-family:Consolas,'Cascadia Mono',monospace;font-size:12px;word-break:break-all}
.drop{margin-top:12px;padding:22px 20px;border:2px dashed var(--btns);border-radius:8px;text-align:center;color:var(--text2);transition:background .12s,border-color .12s}
.drop.over{border-color:var(--acc);background:var(--info);color:var(--text)}
.drop .big{font-size:15px;font-weight:600;color:var(--text)}
.chip{display:inline-block;height:22px;line-height:22px;padding:0 8px;border-radius:11px;font-size:12px;background:var(--mica);color:var(--text2);white-space:nowrap}
.chip.ok{background:var(--okbg);color:var(--ok)}.chip.w{background:var(--warnbg);color:var(--warn)}
.kico{width:36px;height:36px;border-radius:6px;background:var(--info);color:var(--acc);display:flex;align-items:center;justify-content:center;flex:none;font-size:11px;font-weight:700}
select{font-family:inherit;font-size:13px;height:28px;border:1px solid var(--btns);border-radius:4px;background:var(--btn);color:var(--text);padding:0 6px;max-width:190px}
.upl{margin-top:10px;text-align:left}
.libhead{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:18px 0 8px}
@media (max-width:860px){nav{width:64px}.nav span,.brand span,.nav .dot{display:none}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}main{padding:0 20px 24px}}
</style></head><body>
<div id="app">
<nav aria-label="Разделы"><div class="brand"><svg width="18" height="18" viewBox="0 0 16 16" aria-hidden="true"><rect width="16" height="16" rx="4" fill="var(--acc)"/><path d="M6 4.5v7l5.5-3.5z" fill="var(--onacc)"/></svg><span>Мое_станция</span></div><div id="navl" style="display:flex;flex-direction:column;gap:2px"></div><div style="flex:1"></div><div id="ver" class="small muted" style="padding:10px 12px"></div></nav>
<main id="main" tabindex="-1"></main>
</div>
<script>
(function(){
var NAV=[['home','Главная','M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10'],['lib','Библиотека','M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 2h13v-4'],['subs','Подписки','M4 11a9 9 0 0 1 9 9M4 4a16 16 0 0 1 16 16M5 19h.01'],['cloud','Облако','M7 18a4 4 0 0 1-.5-7.97A6 6 0 0 1 18 9a4.5 4.5 0 0 1-.5 9H7z'],['ipad','Подключение iPad','M6 2h12a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zM12 18h.01'],['upd','Обновления','M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4'],['set','Настройки','M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M14 4v4M8 10v4M16 16v4']];
var S=null,page='home',ui={copied:false,stop:false,msg:'',busy:''},pageSet={},qs=location.search;
function $(i){return document.getElementById(i)}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ico(d,sz,sw){return '<svg width="'+(sz||18)+'" height="'+(sz||18)+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(sw||1.8)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"/></svg>'}
var CHECK='M5 12.5l4.5 4.5L19 7.5',WARN='M12 8v5M12 16.5h.01M10.3 3.9L2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z',SYNC='M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4';
function ago(sec){if(sec==null||sec<0)return '';if(sec<45)return 'только что';var m=Math.round(sec/60);if(m<60)return m+' мин назад';var h=Math.round(m/60);if(h<24)return h+' ч назад';return Math.round(h/24)+' дн. назад'}
function mb(b){if(b>=1073741824)return (b/1073741824).toFixed(1).replace('.',',')+' ГБ';return Math.max(0,Math.round(b/1048576))+' МБ'}
function api(path,cb,opt){var x=new XMLHttpRequest();x.open(opt&&opt.body!=null?'POST':'GET',path,true);if(opt&&opt.body!=null)x.setRequestHeader('Content-Type','text/plain; charset=utf-8');x.onreadystatechange=function(){if(x.readyState!=4)return;var d=null;try{d=JSON.parse(x.responseText)}catch(e){}cb&&cb(d,x.status)};x.send(opt&&opt.body!=null?opt.body:null)}
function theme(){var t=S&&S.settings.theme;var q=/[?&]theme=(dark|light)/.exec(qs);if(q)t=q[1];var dark=t==='dark'||((t==='system'||!t)&&window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches);document.documentElement.className=dark?'dark':''}
function sw(id,on,label,dis){return '<button class="sw'+(on?' on':'')+'" role="switch" aria-checked="'+(on?'true':'false')+'" aria-label="'+esc(label)+'" data-act="'+id+'"'+(dis?' disabled':'')+'><span class="k"></span></button>'}
function row(title,desc,right){return '<div class="row"><div class="grow"><div class="t1">'+title+'</div>'+(desc?'<div class="t2">'+desc+'</div>':'')+'</div>'+(right||'')+'</div>'}
function addr(){var ip=(S.ips&&S.ips[0])||'адрес компьютера';return ip+':'+S.port}
function allGood(){return S.prep.done&&S.ytdlp&&S.ffmpeg&&S.js.length>0}

function pHome(){
 var h='<h1>Главная</h1>',st,circ;
 if(!S.prep.done){circ='<div class="circle busy"><span class="spin">'+ico(SYNC,24,2)+'</span></div>';st=['Готовлю программу',esc(S.prep.msg||'Скачиваю нужные компоненты. При первом запуске это занимает несколько минут.')]}
 else if(allGood()){circ='<div class="circle ok">'+ico(CHECK,24,2.2)+'</div>';st=['Сервер работает','Всё готово: iPad может искать и смотреть видео']}
 else{var miss=[];if(!S.ytdlp)miss.push('загрузчик yt-dlp');if(!S.ffmpeg)miss.push('ffmpeg');if(!S.js.length)miss.push('JS-движок');circ='<div class="circle warn">'+ico(WARN,24,2)+'</div>';st=['Сервер работает, но не всё готово','Не хватает: '+miss.join(', ')+'. Проверьте интернет и перезапустите программу.']}
 h+='<div class="card" style="padding:20px"><div style="display:flex;align-items:center;gap:16px">'+circ+'<div style="flex:1;min-width:0"><div style="font-size:20px;font-weight:600">'+st[0]+'</div><div class="muted" style="margin-top:2px">'+st[1]+'</div></div>'
  +'<button class="b p" data-act="copy">'+(ui.copied?'Скопировано':'Копировать адрес')+'</button>'
  +(ui.stop?'<button class="b" data-act="stop2" style="border-color:var(--err);color:var(--err)">Точно остановить?</button><button class="b" data-act="stopno">Отмена</button>':'<button class="b" data-act="stop">Остановить</button>')+'</div>'
  +'<div class="addr"><div><div class="small muted">Адрес для iPad</div><div style="font-size:16px;font-weight:600;margin-top:2px">http://'+esc(addr())+'</div>'+(S.ips.length>1?'<div class="small muted" style="margin-top:2px">Другие адреса: '+S.ips.slice(1).map(function(i){return esc(i+':'+S.port)}).join(', ')+'</div>':'')+'</div>'
  +'<div class="muted" style="font-size:13px;max-width:300px;text-align:right">iPad найдёт компьютер сам: Настройки → «Найти ПК автоматически»</div></div></div>';
 var ytn=S.ytdlp?'<div class="s">Установлен</div>':'<div class="s w">Нет</div>';
 h+='<div class="tiles">'
  +'<div class="card tile"><div class="n">Загрузчик yt-dlp</div><div class="v">'+esc(S.ytdlp||'—')+'</div>'+ytn+'</div>'
  +'<div class="card tile"><div class="n">ffmpeg</div><div class="v">'+(S.ffmpeg?'Готов':'Нет')+'</div><div class="s'+(S.ffmpeg?'':' w')+'">'+(S.ffmpeg?'Найден':'Не найден')+'</div></div>'
  +'<div class="card tile"><div class="n">JS-движок</div><div class="v">'+esc(S.js.join(', ')||'—')+'</div><div class="s'+(S.js.length?'':' w')+'">'+(S.js.length?'Готов':'Не найден')+'</div></div>'
  +'<div class="card tile"><div class="n">Подписки</div><div class="v">'+S.subs.length+' '+plural(S.subs.length,['канал','канала','каналов'])+'</div><div class="s'+(S.subs_new?'':' w')+'" style="'+(S.subs_new?'':'color:var(--text2)')+'">'+(S.subs_new?'Новых видео: '+S.subs_new:'Нет новых видео')+'</div></div></div>';
 h+='<h2>Сейчас на сервере</h2><div class="card list">';
 if(!S.jobs.length)h+='<div class="empty">Пока ничего не готовится. Когда вы включите видео на iPad, оно появится здесь.</div>';
 S.jobs.forEach(function(j){h+='<div class="job"><div class="thumb">'+(j.id?'<img src="/api/thumb/'+esc(j.id)+'.jpg" alt="" onerror="this.remove()">':'')+'</div><div style="flex:1;min-width:0"><div class="ell">'+esc(j.title)+'</div><div class="small muted" style="margin-top:2px;'+(j.error?'color:var(--err)':'')+'">'+esc(j.label)+'</div>'+(j.error?'':'<div class="bar"><div style="width:'+j.percent+'%"></div></div>')+'</div></div>'});
 return h+'</div>';
}
function plural(n,f){var a=n%10,b=n%100;return a==1&&b!=11?f[0]:(a>=2&&a<=4&&(b<10||b>=20)?f[1]:f[2])}
function pSubs(){
 var h='<div style="display:flex;align-items:center;justify-content:space-between;gap:12px"><h1>Подписки</h1><div style="display:flex;gap:8px"><button class="b" data-act="refresh"'+(ui.busy==='refresh'?' disabled':'')+'>'+(ui.busy==='refresh'?'Проверяю…':'Проверить сейчас')+'</button><button class="b" data-act="import">Импорт из Google Takeout…</button></div></div><input type="file" id="file" accept=".csv,.txt,text/csv,text/plain" hidden>';
 if(ui.msg&&ui.msgPage==='subs')h+='<div class="info '+(ui.msgKind||'')+'" style="margin-bottom:12px">'+esc(ui.msg)+'</div>';
 h+='<div class="info">'+ico('M12 11v6M12 7.5h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',18,2)+'<span>Каналы проверяются раз в '+Math.round(S.poll_min)+' мин. '+(S.poll_ago!=null?'Последняя проверка — '+ago(S.poll_ago)+'. ':'')+(S.subs_new?'Новых видео: '+S.subs_new+'.':'Новых видео нет.')+' Подписаться на канал можно и с iPad — кнопкой на странице канала.</span></div>';
 h+='<div class="card list" style="margin-top:12px">';
 if(!S.subs.length)h+='<div class="empty">Подписок пока нет. Импортируйте список из Google Takeout (файл subscriptions.csv) или подпишитесь на канал с iPad.</div>';
 S.subs.forEach(function(c){h+='<div class="job" style="padding:10px 16px"><div class="av">'+esc((c.name||'?').charAt(0).toUpperCase())+'</div><div style="flex:1;min-width:0" class="ell">'+esc(c.name)+'</div><div class="small muted" style="font-size:13px">'+(c.new?'Новых: '+c.new:'Нет новых')+'</div><button class="b sm" data-act="unsub" data-id="'+esc(c.id)+'">Отписаться</button></div>'});
 return h+'</div>';
}
function pCloud(){
 var c=S.cloud,on=!!c.dir,h='<h1>Облако</h1>';
 var st=on?(c.error?'<span style="color:var(--err)">Ошибка</span>':'Вкл'):'Выкл';
 h+='<div class="card">'+row('Облачное сохранение','Подписки и «Смотреть позже» переносятся между компьютерами через вашу облачную папку',st+sw('cloudtog',on,'Облачное сохранение',c.env))+'</div>';
 if(c.env)h+='<div class="hint">Папка задана переменной MOE_YT_CLOUD_DIR, менять её здесь нельзя.</div>';
 if(c.error)h+='<div class="info err" style="margin-top:8px">'+esc(c.error)+'</div>';
 if(ui.msg&&ui.msgPage==='cloud')h+='<div class="info '+(ui.msgKind||'err')+'" style="margin-top:8px">'+esc(ui.msg)+'</div>';
 h+='<div class="card" style="margin-top:8px"><div class="row" style="border:0;flex-wrap:wrap"><div class="grow" style="min-width:260px"><div class="t1">Папка облака</div><div class="t2">'+(on?esc(c.dir)+' — подписок '+c.subs+', «Смотреть позже» '+c.later+(c.last_sync?', синхронизировано '+ago(c.sync_ago):''):'не выбрана')+'</div></div>'
  +(c.env?'':'<input type="text" id="cdir" placeholder="Например, D:\\Google Drive" value="'+esc(pageSet.cdir||'')+'" style="width:280px"><button class="b" data-act="cset">Применить</button>')+'</div></div>';
 h+='<h2>Найдено на этом компьютере</h2><div class="card list">';
 if(!c.candidates.length)h+='<div class="empty">Папки Google Диска, OneDrive и Dropbox не найдены. Впишите путь к любой синхронизируемой папке выше.</div>';
 c.candidates.forEach(function(p){var sel=on&&c.dir.toLowerCase()===p.toLowerCase();h+='<div class="job" style="padding:12px 20px"><div class="muted">'+ico('M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',20)+'</div><div style="flex:1;min-width:0"><div class="mono" style="font-size:13px;font-family:inherit">'+esc(p)+'</div></div>'+(sel?'<span style="font-size:13px;color:var(--ok)">Выбрано</span>':(c.env?'':'<button class="b sm" data-act="cpick" data-path="'+esc(p)+'">Выбрать</button>'))+'</div>'});
 h+='</div><div class="hint">В папке создаётся один файл Moe_youtube_backup.json. На втором компьютере укажите ту же облачную папку — подписки подтянутся сами.</div>';
 return h;
}
function pIpad(){
 var h='<h1>Подключение iPad</h1><div class="card" style="padding:20px"><div class="small muted">Адрес этого компьютера</div><div style="font-size:24px;font-weight:600;margin-top:4px">'+esc(addr())+'</div><div class="t2" style="margin-top:6px">iPad и компьютер должны быть в одной сети Wi-Fi или iPad — в раздаче этого компьютера.'+(S.ips.length>1?' Другие адреса: '+S.ips.slice(1).map(esc).join(', ')+'.':'')+'</div></div>';
 h+='<div class="card list" style="margin-top:12px"><div class="step"><div class="n">1</div><div>Запустите приложение «Мое_ютуб» на iPad</div></div><div class="step"><div class="n">2</div><div>Откройте вкладку «Настройки» и нажмите «Найти ПК автоматически»</div></div><div class="step"><div class="n">3</div><div>Нажмите «Проверить связь» — должно появиться «Сервер найден»</div></div></div>';
 var p=S.ipad;
 h+='<div style="margin-top:14px"><span class="dotl" style="background:'+(p.ip&&p.ago<600?'var(--ok)':'var(--track)')+'"></span>'+(p.ip?(p.ago<600?'iPad подключён':'iPad был на связи')+' ('+esc(p.ip)+'), последний запрос — '+ago(p.ago):'Пока ни один iPad не подключался в этот запуск программы')+'</div>';
 h+='<div class="hint">Если iPad не находит компьютер, проверьте, что Windows не блокирует программу: при первом запуске брандмауэр спрашивает разрешение — нажмите «Разрешить доступ» для частных сетей.</div>';
 return h;
}
function pUpd(){
 var u=S.update,h='<h1>Обновления</h1>',av=!!u.available;
 h+='<div class="card" style="padding:20px;display:flex;align-items:center;gap:16px"><div class="circle '+(av?'busy':'ok')+'">'+(av?'<span class="'+(ui.busy==='upd'?'spin':'')+'">'+ico(SYNC,24,2)+'</span>':ico(CHECK,24,2.2))+'</div><div style="flex:1;min-width:0"><div style="font-size:20px;font-weight:600">'+(av?'Доступна версия '+esc(u.available):'Установлена последняя версия')+'</div><div class="muted" style="margin-top:2px">Мое_ютуб сервер '+esc(S.version)+(u.checked?' · проверено '+ago(u.checked_ago):'')+(u.state?' · '+esc(u.state):'')+'</div>'+(av&&u.notes?'<div class="t2" style="margin-top:6px">'+esc(u.notes)+'</div>':'')+'</div>'
  +(av&&S.frozen?'<button class="b p" data-act="install"'+(ui.busy?' disabled':'')+'>Установить сейчас</button>':'')+'<button class="b'+(av&&S.frozen?'':' p')+'" data-act="check"'+(ui.busy?' disabled':'')+'>'+(ui.busy==='chk'?'Проверяю…':'Проверить сейчас')+'</button></div>';
 if(u.error)h+='<div class="info err" style="margin-top:8px">'+esc(u.error)+'</div>';
 h+='<div class="card" style="margin-top:8px">'+row('Устанавливать обновления автоматически','Раз в 6 часов программа проверяет новую версию и ставит её сама. Если в этот момент идёт загрузка видео, установка ждёт её окончания.',(S.settings.auto_update&&S.app_update?'Вкл':'Выкл')+sw('autoupd',S.settings.auto_update&&S.app_update,'Автообновление',!S.app_update))+'</div>';
 h+='<div class="card" style="margin-top:8px"><div class="row" style="border:0"><span class="grow">Загрузчик видео yt-dlp</span><span class="muted" style="font-size:13px">'+esc(S.ytdlp||'не установлен')+' · обновляется при каждом запуске</span></div></div>';
 return h;
}
function pSet(){
 var st=S.settings,th=st.theme||'system',h='<h1>Настройки</h1><div class="card"><div class="row"><div class="grow"><div class="t1">Тема оформления</div><div class="t2">Как в Windows, светлая или тёмная</div></div><div class="seg">'+[['system','Как в Windows'],['light','Светлая'],['dark','Тёмная']].map(function(o){return '<button class="'+(th===o[0]?'sel':'')+'" data-act="theme" data-v="'+o[0]+'">'+o[1]+'</button>'}).join('')+'</div></div>';
 if(S.windows){
  h+=row('Запускать при входе в Windows','Сервер стартует свёрнутым и будет готов, когда включите iPad',(st.startup?'Вкл':'Выкл')+sw('startup',!!st.startup,'Запускать при входе в Windows',!S.frozen));
  h+=row('Сворачивать в область уведомлений','Окно можно закрыть, сервер продолжит работать. Открыть окно снова — значком у часов.',(st.tray?'Вкл':'Выкл')+sw('tray',!!st.tray,'Сворачивать в область уведомлений',!S.tray_ok));
 }
 var pc=S.cache.limit_gb>0?Math.min(100,Math.round(S.cache.bytes/(S.cache.limit_gb*1073741824)*100)):0;
 h+='<div class="row" style="border:0"><div class="grow"><div class="t1">Кэш видео</div><div class="t2">Занято '+mb(S.cache.bytes)+' из '+String(S.cache.limit_gb).replace('.',',')+' ГБ. Старое удаляется само.</div><div class="bar" style="width:260px"><div style="width:'+pc+'%"></div></div></div><button class="b" data-act="clearcache">Очистить кэш</button></div></div>';
 if(ui.msg&&ui.msgPage==='set')h+='<div class="info '+(ui.msgKind||'')+'" style="margin-top:8px">'+esc(ui.msg)+'</div>';
 h+='<div class="hint">Данные хранятся здесь: <span class="mono">'+esc(S.workdir)+'</span> и не удаляются вместе с программой.'+(S.log?'<br>Журнал работы: <span class="mono">'+esc(S.log)+'</span>':'')+'</div>';
 return h;
}

var LIBI=[],libGen=-1,libTick=0,UP={q:[],done:0,total:0,bytes:0,sent:0,run:0,errs:[],cur:''};
var KN={comic:'Комикс',pdf:'PDF',rom:'Игра'};
function sz(b){if(b>=1073741824)return (b/1073741824).toFixed(1).replace('.',',')+' ГБ';if(b>=1048576)return (b/1048576).toFixed(1).replace('.',',')+' МБ';return Math.max(1,Math.round(b/1024))+' КБ'}
function libFetch(cb){api('/api/app/lib/items',function(d){if(d&&d.items){LIBI=d.items;libGen=S&&S.lib?S.lib.gen:libGen}cb&&cb()})}
function libRows(){
 var q=(ui.lq||'').toLowerCase(),f=ui.lf||'all',n=0,out='',tot=0;
 LIBI.forEach(function(it){
  if(f==='comic'&&it.kind!=='comic')return;if(f==='pdf'&&it.kind!=='pdf')return;if(f==='rom'&&it.kind!=='rom')return;
  if(q&&(it.name+' '+it.series+' '+it.console).toLowerCase().indexOf(q)<0)return;
  tot++;if(n>=300)return;n++;
  var chip,sub=[];
  if(it.series)sub.push(esc(it.series));if(it.console)sub.push(esc(it.console));sub.push(sz(it.size));if(it.files>1&&it.kind==='rom')sub.push(it.files+' файла');
  if(!it.supported)chip='<span class="chip w" title="'+esc(it.note)+'">Не поддерживается</span>';
  else if(!it.send)chip='<span class="chip">Не отправляется</span>';
  else if(it.on.length)chip='<span class="chip ok">На iPad: '+esc(it.on[0])+(it.on.length>1?' +'+(it.on.length-1):'')+'</span>';
  else chip='<span class="chip">Ждёт iPad</span>';
  out+='<div class="job" style="padding:10px 16px"><div class="kico">'+(it.kind==='rom'?'ROM':it.kind==='pdf'?'PDF':(it.ext||'cbz').toUpperCase().slice(0,4))+'</div><div style="flex:1;min-width:0"><div class="ell">'+esc(it.name)+'</div><div class="small muted ell">'+sub.join(' · ')+(it.note&&it.supported?' · '+esc(it.note):'')+'</div></div>'+chip+(it.supported?sw('lsend:'+it.id,it.send,'Отправлять на iPad: '+it.name):'<span style="width:40px"></span>')+'</div>';
 });
 if(!tot)out='<div class="empty">'+(LIBI.length?'Ничего не найдено':'Здесь появятся комиксы, PDF и игры, как только вы добавите папку или перетащите файлы в окно.')+'</div>';
 else if(tot>n)out+='<div class="empty" style="padding:12px">Показано '+n+' из '+tot+'. Уточните поиск, чтобы увидеть остальное.</div>';
 return out;
}
function pLib(){
 var L=S.lib,c=L.counts,h='<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap"><h1>Библиотека</h1><div style="display:flex;gap:8px"><button class="b p" data-act="lpickf">Добавить папку</button><button class="b" data-act="lpickx">Добавить файлы</button></div></div>';
 if(ui.msg&&ui.msgPage==='lib')h+='<div class="info '+(ui.msgKind||'')+'" style="margin-bottom:12px">'+esc(ui.msg)+'</div>';
 h+='<div class="drop" id="drop"><div class="big">Перетащите сюда папки и файлы</div><div style="margin-top:4px">Комиксы (CBZ, ZIP, папки с картинками), PDF и ROM-ы игр. Они копируются в папку «Библиотека» и сами уходят на iPad.</div>';
 if(UP.total&&UP.done<UP.total)h+='<div class="upl"><div class="small">Копирую '+(UP.done+1)+' из '+UP.total+': '+esc(UP.cur)+'</div><div class="bar"><div style="width:'+(UP.bytes?Math.min(100,Math.round((UP.sent)/UP.bytes*100)):0)+'%"></div></div></div>';
 else if(UP.total)h+='<div class="upl small" style="color:var(--ok)">Скопировано файлов: '+(UP.total-UP.errs.length)+(UP.errs.length?'. Не удалось: '+UP.errs.length+' ('+esc(UP.errs[0])+')':'')+'</div>';
 h+='</div>';
 var devs=L.devices;
 h+='<div class="tiles" style="margin-top:12px">'
  +'<div class="card tile"><div class="n">Комиксы</div><div class="v">'+c.comic+'</div></div>'
  +'<div class="card tile"><div class="n">PDF</div><div class="v">'+c.pdf+'</div></div>'
  +'<div class="card tile"><div class="n">Игры</div><div class="v">'+c.rom+'</div></div>'
  +'<div class="card tile"><div class="n">Всего</div><div class="v">'+sz(L.bytes)+'</div><div class="s" style="color:var(--text2)">'+(L.scanning?'Ищу файлы…':'Проверено '+(L.scan_ago==null?'—':ago(L.scan_ago)))+'</div></div></div>';
 if(devs.length){h+='<div class="hint" style="margin-top:12px">';devs.forEach(function(d){h+='<div><span class="dotl" style="background:'+(d.ago!=null&&d.ago<600?'var(--ok)':'var(--track)')+'"></span>'+esc(d.name)+' — получено '+d.have+(d.ago!=null?', на связи '+ago(d.ago):'')+'</div>'});h+='</div>'}
 else h+='<div class="hint">iPad забирает новое сам, когда в приложении («iPad Comics» или «Мое_ретро») открыт экран «Станция» и компьютер включён. Пока ни один iPad не подключался.</div>';
 h+='<div class="libhead"><div class="seg" id="lseg">'+[['all','Все'],['comic','Комиксы'],['pdf','PDF'],['rom','Игры']].map(function(x){return '<button data-act="lf" data-v="'+x[0]+'" class="'+((ui.lf||'all')===x[0]?'sel':'')+'">'+x[1]+'</button>'}).join('')+'</div><input type="text" id="lq" placeholder="Поиск" value="'+esc(ui.lq||'')+'" style="width:220px"><div style="flex:1"></div><button class="b sm" data-act="lscan">'+(L.scanning?'Проверяю…':'Проверить сейчас')+'</button></div>';
 h+='<div class="card list" id="liblist">'+libRows()+'</div>';
 h+='<h2>Папки на компьютере</h2><div class="card list">';
 L.roots.forEach(function(r){
  var kinds=[['auto','Что найдётся'],['books','Только книги'],['roms','Только игры']],ko=kinds.map(function(k){return '<option value="'+k[0]+'"'+(r.kind===k[0]?' selected':'')+'>'+k[1]+'</option>'}).join('');
  var co='<option value="">Консоль: по папкам</option>'+L.consoles.map(function(k){return '<option value="'+k.key+'"'+(r.console===k.key?' selected':'')+'>'+esc(k.name)+'</option>'}).join('');
  h+='<div class="job" style="padding:12px 16px;flex-wrap:wrap"><div class="muted">'+ico('M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',20)+'</div><div style="flex:1;min-width:200px"><div class="ell mono" title="'+esc(r.path)+'">'+esc(r.path)+'</div><div class="small muted">'+(r.inbox?'Сюда копируется всё, что вы перетащили в окно · ':'')+(r.exists?'найдено: '+r.count:'<span style="color:var(--err)">папка недоступна</span>')+'</div></div>'
   +(r.inbox?'<button class="b sm" data-act="lopen">Открыть папку</button>':'<select data-act="lkind" data-id="'+esc(r.id)+'" aria-label="Что искать">'+ko+'</select><select data-act="lcons" data-id="'+esc(r.id)+'" aria-label="Консоль">'+co+'</select><button class="b sm" data-act="lrm" data-id="'+esc(r.id)+'">Убрать</button>')+'</div>';
 });
 h+='</div><div class="hint">Файлы из добавленных папок не копируются и не меняются — станция отдаёт их iPad прямо оттуда. «Убрать» только перестаёт отдавать, ничего не удаляет.</div>';
 h+='<div class="card" style="margin-top:12px"><div class="row" style="border:0;flex-wrap:wrap"><div class="grow" style="min-width:260px"><div class="t1">Добавить по пути</div><div class="t2">Если окно выбора не открывается, впишите путь вручную</div></div><input type="text" id="lpath" placeholder="Например, D:\\Комиксы" value="'+esc(pageSet.lpath||'')+'" style="width:280px"><button class="b" data-act="ladd">Добавить</button></div></div>';
 return h;
}
function upStart(items){items.forEach(function(x){UP.q.push(x);UP.total++;UP.bytes+=x.file.size});upNext()}
function upNext(){
 if(UP.busy)return;
 var x=UP.q.shift();
 if(!x){UP.busy=false;UP.run=0;api('/api/app/lib/rescan',function(){load()});render(true);return}
 UP.busy=true;UP.cur=x.rel;render(true);
 var r=new XMLHttpRequest(),last=0;
 r.open('POST','/api/app/lib/upload?rel='+encodeURIComponent(x.rel),true);
 r.upload.onprogress=function(e){UP.sent+=e.loaded-last;last=e.loaded;if(page==='lib'&&!ui.dragging)render(true)};
 r.onload=function(){var d=null;try{d=JSON.parse(r.responseText)}catch(e){}if(!d||!d.ok)UP.errs.push((d&&d.error)||('ошибка '+r.status));upDone(x,last)};
 r.onerror=function(){UP.errs.push('нет связи с программой');upDone(x,last)};
 r.send(x.file);
}
function upDone(x,last){UP.sent+=x.file.size-last;UP.done++;UP.busy=false;upNext()}
function readAll(reader,cb){var all=[];(function more(){reader.readEntries(function(r){if(!r.length)return cb(all);all=all.concat(Array.prototype.slice.call(r));more()},function(){cb(all)})})()}
function walkEntry(en,base,out,done){
 if(en.isFile){en.file(function(f){out.push({file:f,rel:base+en.name});done()},function(){done()})}
 else if(en.isDirectory){readAll(en.createReader(),function(list){var i=0;(function nx(){if(i>=list.length)return done();var e=list[i++];walkEntry(e,base+en.name+'/',out,nx)})()})}
 else done();
}
function upReset(){if(UP.total&&UP.done>=UP.total)UP={q:[],done:0,total:0,bytes:0,sent:0,run:0,errs:[],cur:'',busy:false}}
function onDrop(e){
 e.preventDefault();var dt=e.dataTransfer;if(!dt)return;var out=[],ents=[],files=Array.prototype.slice.call(dt.files||[]);
 if(dt.items){for(var i=0;i<dt.items.length;i++){var it=dt.items[i];if(it.kind&&it.kind!=='file')continue;var en=it.webkitGetAsEntry?it.webkitGetAsEntry():null;if(en)ents.push(en)}}
 function finish(){if(!out.length&&files.length)files.forEach(function(f){out.push({file:f,rel:f.name})});if(out.length){upReset();upStart(out)}}
 if(!ents.length){finish();return}
 var k=0;(function nx(){if(k>=ents.length)return finish();walkEntry(ents[k++],'',out,nx)})();
}
document.addEventListener('dragover',function(e){e.preventDefault();var d=$('drop');if(d&&e.dataTransfer&&Array.prototype.indexOf.call(e.dataTransfer.types||[],'Files')>=0){d.className='drop over';ui.dragging=true}});
document.addEventListener('dragleave',function(e){if(e.target===document.documentElement||!e.relatedTarget){var d=$('drop');if(d)d.className='drop';ui.dragging=false}});
document.addEventListener('drop',function(e){e.preventDefault();ui.dragging=false;var d=$('drop');if(d)d.className='drop';if(page!=='lib')go('lib');onDrop(e)});
var PAGES={lib:pLib,home:pHome,subs:pSubs,cloud:pCloud,ipad:pIpad,upd:pUpd,set:pSet};
function render(force){
 if(!S)return;theme();
 var ae=document.activeElement;if(!force&&ae&&((ae.tagName==='INPUT'&&ae.type==='text')||ae.tagName==='SELECT')){return}
 var m=$('main'),top=m.scrollTop;
 $('navl').innerHTML=NAV.map(function(n){var dot=n[0]==='subs'&&S.subs_new?'<span class="dot">'+S.subs_new+'</span>':(n[0]==='upd'&&S.update.available?'<span class="dot">1</span>':'');return '<button class="nav'+(page===n[0]?' sel':'')+'" data-go="'+n[0]+'"'+(page===n[0]?' aria-current="page"':'')+'>'+(page===n[0]?'<span class="bar"></span>':'')+ico(n[2])+'<span>'+n[1]+'</span>'+dot+'</button>'}).join('');
 $('ver').textContent='Версия '+S.version;
 m.innerHTML=PAGES[page]();m.scrollTop=top;
 var f=$('file');if(f)f.onchange=function(){var fl=f.files[0];if(!fl)return;var r=new FileReader();r.onload=function(){ui.msg='Загружаю список…';ui.msgPage='subs';ui.msgKind='';render(true);api('/api/subs/import',function(d,s){if(d&&!d.error){ui.msg='Готово. Добавлено каналов: '+d.added+', всего подписок: '+d.total+(d.skipped?', пропущено ссылок: '+d.skipped:'')+'.';ui.msgKind='ok'}else{ui.msg='Не получилось: '+((d&&d.error)||s);ui.msgKind='err'}load()},{body:r.result})};r.readAsText(fl,'utf-8')};
}
function load(cb){api('/api/app/state',function(d){if(d&&d.version){S=d;if(page==='lib'&&(S.lib.gen!==libGen||(++libTick%3)===0)){libFetch(function(){render()})}else render()}cb&&cb()})}
function go(p){page=p;ui.msg='';location.hash=p;if(p==='lib')libFetch(function(){render(true)});render(true);var m=$('main');m.scrollTop=0}
function copy(t,done){function fb(){var a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();try{document.execCommand('copy')}catch(e){}a.remove();done()}if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,fb)}else fb()}
function flash(page,msg,kind){ui.msg=msg;ui.msgPage=page;ui.msgKind=kind||'';render(true);setTimeout(function(){if(ui.msg===msg){ui.msg='';render()}},6000)}
document.addEventListener('click',function(e){
 var g=e.target.closest('[data-go]');if(g){go(g.getAttribute('data-go'));return}
 var b=e.target.closest('[data-act]');if(!b||b.disabled)return;var a=b.getAttribute('data-act');
 if(a==='copy'){copy('http://'+addr(),function(){ui.copied=true;render(true);setTimeout(function(){ui.copied=false;render()},1500)})}
 else if(a==='stop'){ui.stop=true;render(true)}else if(a==='stopno'){ui.stop=false;render(true)}
 else if(a==='stop2'){api('/api/app/stop',function(){document.body.innerHTML='<div style="padding:60px 40px;font-size:20px">Сервер остановлен. Окно можно закрыть.</div>'})}
 else if(a==='import'){var f=$('file');if(f){f.value='';f.click()}}
 else if(a==='refresh'){ui.busy='refresh';render(true);api('/api/feed?refresh=1&n=5',function(){ui.busy='';load()})}
 else if(a==='unsub'){api('/api/subs/remove?id='+encodeURIComponent(b.getAttribute('data-id')),function(){load()})}
 else if(a==='cloudtog'){if(S.cloud.dir){api('/api/cloud/set?dir=',function(){load()})}else if(S.cloud.candidates.length){api('/api/cloud/set?dir='+encodeURIComponent(S.cloud.candidates[0]),function(d){if(d&&!d.ok)flash('cloud',d.error,'err');load()})}else{flash('cloud','Папок облака не нашли. Впишите путь к синхронизируемой папке ниже и нажмите «Применить».','warn');var i=$('cdir');i&&i.focus()}}
 else if(a==='cset'){var v=($('cdir').value||'').trim();if(!v){flash('cloud','Впишите путь к папке','warn');return}api('/api/cloud/set?dir='+encodeURIComponent(v),function(d){if(d&&d.ok){pageSet.cdir='';load(function(){render(true)})}else flash('cloud',(d&&d.error)||'Не получилось','err')})}
 else if(a==='cpick'){api('/api/cloud/set?dir='+encodeURIComponent(b.getAttribute('data-path')),function(d){if(d&&!d.ok)flash('cloud',d.error,'err');load()})}
 else if(a==='check'){ui.busy='chk';render(true);api('/api/update/check',function(){ui.busy='';load()})}
 else if(a==='install'){ui.busy='upd';render(true);api('/api/update/check?apply=1',function(){ui.busy='';load()})}
 else if(a==='autoupd'){api('/api/app/settings?auto_update='+(S.settings.auto_update?0:1),function(){load()})}
 else if(a==='theme'){api('/api/app/settings?theme='+b.getAttribute('data-v'),function(){load()})}
 else if(a==='startup'){api('/api/app/settings?startup='+(S.settings.startup?0:1),function(d){if(d&&d.error)flash('set',d.error,'err');load()})}
 else if(a==='tray'){api('/api/app/settings?tray='+(S.settings.tray?0:1),function(){load()})}
 else if(a==='lpickf'||a==='lpickx'){ui.msg='Выберите '+(a==='lpickf'?'папку':'файлы')+' в открывшемся окне…';ui.msgPage='lib';ui.msgKind='';render(true);api('/api/app/lib/pick?mode='+(a==='lpickx'?'files':'folder'),function(d){if(d&&d.error)flash('lib',d.error,'err');else if(d&&d.added&&d.added.length)flash('lib','Добавлено: '+d.added.length+'. Ищу файлы…','ok');else{ui.msg='';render(true)}load()})}
 else if(a==='ladd'){var v=($('lpath').value||'').trim();if(!v){flash('lib','Впишите путь к папке или файлу','warn');return}api('/api/app/lib/addpath?path='+encodeURIComponent(v),function(d){if(d&&d.ok){pageSet.lpath='';flash('lib','Папка добавлена. Ищу файлы…','ok')}else flash('lib',(d&&d.error)||'Не получилось добавить','err');load()})}
 else if(a==='lrm'){api('/api/app/lib/removeroot?id='+encodeURIComponent(b.getAttribute('data-id')),function(){load()})}
 else if(a==='lopen'){api('/api/app/lib/open',function(){})}
 else if(a==='lscan'){api('/api/app/lib/rescan',function(){load()})}
 else if(a==='lf'){ui.lf=b.getAttribute('data-v');render(true)}
 else if(a.indexOf('lsend:')===0){var id=a.slice(6),it=null;LIBI.forEach(function(x){if(x.id===id)it=x});var on=it?!it.send:true;if(it)it.send=on;api('/api/app/lib/send?id='+id+'&on='+(on?1:0),function(){libFetch(function(){render(true)})});render(true)}
 else if(a==='clearcache'){api('/api/cache/clear?confirm=1',function(d){flash('set','Освобождено: '+mb((d&&d.freed)||0),'ok');load()})}
});
document.addEventListener('input',function(e){if(e.target.id==='cdir')pageSet.cdir=e.target.value;if(e.target.id==='lpath')pageSet.lpath=e.target.value;if(e.target.id==='lq'){ui.lq=e.target.value;var l=$('liblist');if(l)l.innerHTML=libRows()}});
document.addEventListener('change',function(e){var t=e.target;if(t.tagName!=='SELECT')return;var a=t.getAttribute('data-act');if(a!=='lkind'&&a!=='lcons')return;var id=t.getAttribute('data-id'),row=t.parentNode,ss=row.getElementsByTagName('select');api('/api/app/lib/setroot?id='+encodeURIComponent(id)+'&kind='+encodeURIComponent(ss[0].value)+'&console='+encodeURIComponent(ss[1].value),function(){t.blur();load()})});
document.addEventListener('keydown',function(e){if(e.key==='Enter'&&e.target.id==='cdir'){var b=document.querySelector('[data-act=cset]');b&&b.click()}if(e.key==='Enter'&&e.target.id==='lpath'){var b2=document.querySelector('[data-act=ladd]');b2&&b2.click()}});
var h=(location.hash||'').replace('#','');if(PAGES[h])page=h;
window.addEventListener('hashchange',function(){var h=(location.hash||'').replace('#','');if(PAGES[h]&&h!==page){page=h;render(true)}});
if(window.matchMedia)try{matchMedia('(prefers-color-scheme: dark)').addListener(function(){theme()})}catch(e){}
load();setInterval(function(){if(!document.hidden)load()},2000);
})();
</script></body></html>
"""
# APP_PAGE>>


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


# <<LIBRARY
# --------------------------------------------------------------------------
# Библиотека: комиксы, PDF, папки с картинками и игры для iPad
# Станция хранит список папок/файлов, определяет, что в них лежит, и отдаёт iPad
# по HTTP (iPad Comics и Мое_ретро забирают новое сами).
# --------------------------------------------------------------------------
LIB_FILE = os.path.join(DATA_DIR, "library.json")
LIB_INBOX = os.path.join(WORK_DIR, "Библиотека")
LIB_ZIP_DIR = os.path.join(CACHE_DIR, "libzip")
LIB_LOCK = threading.RLock()
IMG_EXT = ("jpg", "jpeg", "png", "gif", "bmp", "tif", "tiff")     # то, что iOS 5 умеет показывать
IMG_BAD = ("webp", "avif", "heic", "jxl")                          # на iPad 1 не открываются
BOOK_NO = ("cbr", "cb7", "cbt", "epub", "mobi", "djvu", "azw3")    # пока не поддерживаются
CONSOLES = {  # ключ: (папка на iPad, название, расширения) — как в каталоге Мое_ретро
    'nes': ('NES', 'NES', ('nes', 'fds', 'unf', 'unif', 'zip')),
    'snes': ('SNES', 'Super Nintendo', ('sfc', 'smc', 'swc', 'fig', 'zip')),
    'gb': ('GameBoy', 'Game Boy / Color', ('gb', 'gbc', 'zip')),
    'gba': ('GBA', 'Game Boy Advance', ('gba', 'zip')),
    'md': ('MegaDrive', 'Mega Drive / Sega CD / 32X', ('md', 'gen', 'smd', 'bin', '32x', 'cue', 'iso', 'chd', 'zip')),
    'sms': ('MasterSystem', 'Master System / Game Gear', ('sms', 'gg', 'zip')),
    'psx': ('PlayStation', 'PlayStation', ('cue', 'pbp', 'chd', 'iso', 'img', 'm3u', 'zip')),
    'pce': ('PCEngine', 'PC Engine', ('pce', 'sgx', 'cue', 'chd', 'zip')),
    'pcfx': ('PCFX', 'PC-FX', ('cue', 'chd')),
    'lynx': ('Lynx', 'Atari Lynx', ('lnx', 'zip')),
    'ngp': ('NeoGeoPocket', 'Neo Geo Pocket', ('ngp', 'ngc', 'zip')),
    'ws': ('WonderSwan', 'WonderSwan', ('ws', 'wsc', 'zip')),
    'vb': ('VirtualBoy', 'Virtual Boy', ('vb', 'vboy', 'zip')),
    'a2600': ('Atari2600', 'Atari 2600', ('a26', 'bin', 'zip')),
    'a7800': ('Atari7800', 'Atari 7800', ('a78', 'zip')),
    'a5200': ('Atari5200', 'Atari 5200 / 800', ('a52', 'xex', 'atr', 'zip')),
    'jag': ('Jaguar', 'Atari Jaguar', ('j64', 'jag', 'zip')),
    'intv': ('Intellivision', 'Intellivision', ('int', 'bin', 'zip')),
    'chf': ('ChannelF', 'Channel F', ('bin', 'chf', 'zip')),
    'o2': ('Odyssey2', 'Odyssey 2', ('bin', 'zip')),
    'vec': ('Vectrex', 'Vectrex', ('vec', 'bin', 'zip')),
    'pm': ('PokemonMini', 'Pokémon Mini', ('min', 'zip')),
    'nds': ('NDS', 'Nintendo DS', ('nds', 'zip')),
    '3do': ('3DO', '3DO', ('iso', 'bin', 'cue', 'chd')),
    'arc': ('Arcade', 'Аркады (MAME, FBNeo)', ('zip',)),
}
_AMBIG_EXT = ("zip", "bin", "iso", "cue", "chd", "img", "m3u")
_ALIASES = {
    "nes": "nes", "famicom": "nes", "fc": "nes", "nintendo": "nes",
    "snes": "snes", "super nintendo": "snes", "supernintendo": "snes", "sfc": "snes", "super famicom": "snes", "super nes": "snes",
    "gb": "gb", "gbc": "gb", "gameboy": "gb", "game boy": "gb", "game boy color": "gb", "gameboy color": "gb",
    "gba": "gba", "game boy advance": "gba", "gameboy advance": "gba",
    "md": "md", "megadrive": "md", "mega drive": "md", "genesis": "md", "sega genesis": "md", "sega mega drive": "md",
    "sega cd": "md", "segacd": "md", "mega cd": "md", "32x": "md", "sega": "md",
    "sms": "sms", "master system": "sms", "sega master system": "sms", "gg": "sms", "game gear": "sms", "gamegear": "sms",
    "psx": "psx", "ps1": "psx", "psone": "psx", "playstation": "psx", "playstation 1": "psx", "sony playstation": "psx",
    "pce": "pce", "pc engine": "pce", "turbografx": "pce", "turbografx-16": "pce", "tg16": "pce",
    "pcfx": "pcfx", "pc-fx": "pcfx", "lynx": "lynx", "atari lynx": "lynx",
    "ngp": "ngp", "neo geo pocket": "ngp", "neogeo pocket": "ngp", "ws": "ws", "wonderswan": "ws", "virtual boy": "vb", "vb": "vb",
    "atari 2600": "a2600", "2600": "a2600", "atari2600": "a2600", "atari 7800": "a7800", "7800": "a7800",
    "atari 5200": "a5200", "5200": "a5200", "atari 800": "a5200", "jaguar": "jag", "atari jaguar": "jag",
    "intellivision": "intv", "channel f": "chf", "odyssey 2": "o2", "odyssey2": "o2", "vectrex": "vec",
    "pokemon mini": "pm", "pokémon mini": "pm", "nds": "nds", "nintendo ds": "nds", "ds": "nds",
    "3do": "3do", "arcade": "arc", "mame": "arc", "fbneo": "arc", "neogeo": "arc", "neo geo": "arc", "аркады": "arc",
}
for _k, _v in CONSOLES.items():
    _ALIASES[_v[0].lower()] = _k
    _ALIASES[_k] = _k
_UNIQ_EXT = {}
for _k, _v in CONSOLES.items():
    for _e in _v[2]:
        if _e not in _AMBIG_EXT:
            _UNIQ_EXT[_e] = _k

LIB = load_json(LIB_FILE, {})
if not isinstance(LIB.get("roots"), list):
    LIB["roots"] = []
if not isinstance(LIB.get("off"), list):
    LIB["off"] = []
if not isinstance(LIB.get("devices"), dict):
    LIB["devices"] = {}
LIB_ITEMS = {"list": [], "byid": {}, "t": 0.0, "scanning": False, "gen": 0}
_ZIPKIND = {}


def lib_save():
    with LIB_LOCK:
        save_json(LIB_FILE, LIB)


def _ext(name):
    i = name.rfind(".")
    return name[i + 1:].lower() if i >= 0 else ""


def _natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def _hint(path_parts, root_console):
    """Консоль по имени папки на пути к файлу (или по настройке папки)."""
    if root_console in CONSOLES:
        return root_console
    for part in reversed(path_parts):
        k = _ALIASES.get(part.strip().lower())
        if k:
            return k
    return ""


def _zip_is_comic(path, st):
    key = (path, st.st_size, int(st.st_mtime))
    if key in _ZIPKIND:
        return _ZIPKIND[key]
    ok = False
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            imgs = [n for n in names if _ext(n) in IMG_EXT + IMG_BAD]
            ok = len(imgs) >= 2 and len(imgs) * 10 >= len(names) * 6
    except Exception:
        ok = False
    if len(_ZIPKIND) > 5000:
        _ZIPKIND.clear()
    _ZIPKIND[key] = ok
    return ok


def _cue_files(path):
    """Файлы, на которые ссылается .cue (рядом с ним)."""
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r'\s*FILE\s+"([^"]+)"', line, re.I) or re.match(r"\s*FILE\s+(\S+)", line, re.I)
                if m:
                    nm = os.path.basename(m.group(1).replace("\\", "/"))
                    p = os.path.join(os.path.dirname(path), nm)
                    if os.path.isfile(p) and p not in out:
                        out.append(p)
    except OSError:
        pass
    return out


def _mk_item(kind, name, files, root, series="", console="", virtual="", note="", supported=True):
    """files — список полных путей; id зависит от первого файла (или папки)."""
    infos = []
    size, mt = 0, 0
    for p in files:
        try:
            st = os.stat(p)
        except OSError:
            continue
        infos.append({"path": p, "name": os.path.basename(p), "size": st.st_size})
        size += st.st_size
        mt = max(mt, int(st.st_mtime))
    if not infos:
        return None
    key = virtual or files[0]
    it = {"id": hashlib.sha1(key.encode("utf-8", "replace")).hexdigest()[:12], "kind": kind, "name": name,
          "series": series, "size": size, "rev": "%d-%d-%d" % (size, mt, len(infos)), "console": console,
          "folder": CONSOLES[console][0] if console in CONSOLES else "", "files": infos, "virtual": virtual,
          "supported": supported, "note": note, "root": root["id"]}
    if virtual:  # папка картинок превращается в .cbz на лету: размер приблизительный
        it["files"] = [{"path": "", "name": name + ".cbz", "size": size + 80 * len(infos)}]
        it["pages"] = [i["path"] for i in infos]
        it["size"] = it["files"][0]["size"]
    return it


def _scan_root(root, out):
    path = root["path"]
    rkind = root.get("kind", "auto")
    rcons = root.get("console", "")
    if os.path.isfile(path):
        walk = [(os.path.dirname(path), [], [os.path.basename(path)])]
        base = os.path.dirname(path)
    elif os.path.isdir(path):
        walk = os.walk(path)
        base = path
    else:
        return
    for dirpath, dirs, files in walk:
        dirs[:] = sorted((d for d in dirs if not d.startswith(".") and d.lower() not in ("__macosx", "$recycle.bin", "system volume information")), key=_natkey)
        files = sorted((f for f in files if not f.startswith(".") and not f.endswith(".part")), key=_natkey)
        rel = os.path.relpath(dirpath, base)
        parts = [] if rel == "." else rel.split(os.sep)
        series = parts[-1] if parts else ""
        hint_parts = ([os.path.basename(base)] if os.path.isdir(path) else []) + parts
        used = set()
        # 1) игры
        if rkind in ("auto", "roms"):
            cues = [f for f in files if _ext(f) == "cue"]
            for f in cues:
                fp = os.path.join(dirpath, f)
                cons = _hint(hint_parts, rcons)
                if cons and "cue" not in CONSOLES[cons][2]:
                    cons = ""
                cons = cons or "psx"
                refs = _cue_files(fp)
                for r in refs:
                    used.add(os.path.basename(r))
                used.add(f)
                it = _mk_item("rom", os.path.splitext(f)[0], [fp] + refs, root, series, cons)
                if it:
                    out.append(it)
            for f in files:
                if f in used:
                    continue
                e = _ext(f)
                fp = os.path.join(dirpath, f)
                hint = _hint(hint_parts, rcons)
                cons = ""
                if e in _UNIQ_EXT:
                    cons = hint if (hint and e in CONSOLES[hint][2]) else _UNIQ_EXT[e]
                elif e in _AMBIG_EXT and e != "cue":
                    if hint and e in CONSOLES[hint][2]:
                        cons = hint
                if not cons:
                    continue
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                if e == "md" and st.st_size < 65536:   # README.md и прочие заметки — не игра (образы Mega Drive больше)
                    continue
                if e == "zip" and rkind == "auto" and _zip_is_comic(fp, st):
                    continue
                used.add(f)
                it = _mk_item("rom", os.path.splitext(f)[0], [fp], root, series, cons)
                if it:
                    out.append(it)
        # 2) комиксы и PDF
        if rkind in ("auto", "books"):
            nb = 0
            for f in files:
                if f in used:
                    continue
                e = _ext(f)
                fp = os.path.join(dirpath, f)
                if e in ("cbz", "pdf"):
                    nb += 1
                    it = _mk_item("pdf" if e == "pdf" else "comic", os.path.splitext(f)[0], [fp], root, series)
                    if it:
                        out.append(it)
                elif e == "zip":
                    try:
                        isc = _zip_is_comic(fp, os.stat(fp))
                    except OSError:
                        isc = False
                    if isc or rkind == "books":
                        nb += 1
                        it = _mk_item("comic", os.path.splitext(f)[0], [fp], root, series)
                        if it:
                            out.append(it)
                elif e in BOOK_NO:
                    it = _mk_item("comic", os.path.splitext(f)[0], [fp], root, series, supported=False,
                                  note="Формат .%s пока не читается на iPad: пересохраните в CBZ или PDF" % e)
                    if it:
                        out.append(it)
            imgs = [f for f in files if _ext(f) in IMG_EXT + IMG_BAD]
            if (len(imgs) >= 10) or (not dirs and (len(imgs) >= 3 or (len(imgs) >= 2 and nb == 0))):
                good = [os.path.join(dirpath, f) for f in imgs if _ext(f) in IMG_EXT]
                name = os.path.basename(dirpath) if parts or os.path.isdir(path) else os.path.splitext(imgs[0])[0]
                if good:
                    it = _mk_item("comic", name, good, root, parts[-2] if len(parts) > 1 else "", virtual="dir:" + dirpath,
                                  note=("Страниц в формате WebP пропущено: %d" % (len(imgs) - len(good))) if len(good) < len(imgs) else "")
                    if it:
                        out.append(it)


def lib_roots_all():
    with LIB_LOCK:
        roots = [dict(r) for r in LIB["roots"]]
    roots.insert(0, {"id": "inbox", "path": LIB_INBOX, "kind": "auto", "console": "", "inbox": True})
    return roots


LIB_SCAN_LOCK = threading.Lock()
LIB_DIRTY = {"v": False}


def lib_scan():
    """Пересобирает список всего, что лежит в подключённых папках.
    Если сканирование уже идёт — ставит повторное в очередь (изменение не потеряется)."""
    if not LIB_SCAN_LOCK.acquire(blocking=False):
        LIB_DIRTY["v"] = True
        return
    try:
        while True:
            LIB_DIRTY["v"] = False
            LIB_ITEMS["scanning"] = True
            try:
                out = []
                for r in lib_roots_all():
                    try:
                        _scan_root(r, out)
                    except Exception:
                        traceback.print_exc()
                seen, uniq = set(), []
                for it in out:
                    if it["id"] in seen:
                        continue
                    seen.add(it["id"])
                    uniq.append(it)
                uniq.sort(key=lambda i: (i["kind"], _natkey(i["series"]), _natkey(i["name"])))
                LIB_ITEMS["list"] = uniq
                LIB_ITEMS["byid"] = {i["id"]: i for i in uniq}
                LIB_ITEMS["t"] = time.time()
                LIB_ITEMS["gen"] += 1
            finally:
                LIB_ITEMS["scanning"] = False
            if not LIB_DIRTY["v"]:
                break
    finally:
        LIB_SCAN_LOCK.release()


def lib_scan_async(force=False, max_age=120):
    if LIB_SCAN_LOCK.locked():
        if force:
            LIB_DIRTY["v"] = True
        return
    if not force and time.time() - LIB_ITEMS["t"] < max_age:
        return
    threading.Thread(target=lib_scan, daemon=True).start()


def lib_scan_wait(timeout=25):
    """Для iPad: если список устарел — обновляем и ждём, но недолго."""
    if time.time() - LIB_ITEMS["t"] >= 90 and not LIB_ITEMS["scanning"]:
        t = threading.Thread(target=lib_scan, daemon=True)
        t.start()
        t.join(timeout)
    else:
        t0 = time.time()
        while LIB_ITEMS["scanning"] and time.time() - t0 < timeout and not LIB_ITEMS["list"]:
            time.sleep(0.2)


def lib_loop():
    time.sleep(3)
    while True:
        try:
            lib_scan_async(force=True)
        except Exception:
            traceback.print_exc()
        time.sleep(300)


def lib_sendable(it):
    return it["supported"] and it["id"] not in LIB["off"]


def lib_index_for(app, dev_id, dev_name, ip, have):
    """Список для iPad. app: comics (комиксы и PDF) или retro (игры)."""
    lib_scan_wait()
    kinds = ("comic", "pdf") if app == "comics" else ("rom",)
    with LIB_LOCK:
        d = LIB["devices"].setdefault(dev_id, {"name": dev_name or "iPad", "have": {}, "apps": {}})
        d["name"] = dev_name or d.get("name") or "iPad"
        d["ip"], d["seen"] = ip, time.time()
        d["apps"][app] = time.time()
        if isinstance(have, dict):
            keep = {k: v for k, v in d["have"].items() if (LIB_ITEMS["byid"].get(k) or {}).get("kind") not in kinds}
            for k, v in have.items():
                keep[str(k)] = str(v)
            d["have"] = keep
        lib_save()
        mine = d["have"]
    items = []
    for it in LIB_ITEMS["list"]:
        if it["kind"] not in kinds or not lib_sendable(it):
            continue
        row = {"id": it["id"], "kind": it["kind"], "name": it["name"], "series": it["series"], "size": it["size"],
               "rev": it["rev"], "console": it["console"], "folder": it["folder"],
               "files": [{"i": i, "name": f["name"], "size": f["size"]} for i, f in enumerate(it["files"])],
               "have": mine.get(it["id"]) == it["rev"]}
        items.append(row)
    return {"station": socket.gethostname(), "version": VERSION, "items": items, "scanned": int(time.time() - LIB_ITEMS["t"])}


def lib_zip_for(it):
    """Папка с картинками → один .cbz (без сжатия, JPEG уже сжат); кэшируется."""
    os.makedirs(LIB_ZIP_DIR, exist_ok=True)
    out = os.path.join(LIB_ZIP_DIR, "%s_%s.cbz" % (it["id"], hashlib.sha1(it["rev"].encode()).hexdigest()[:8]))
    if os.path.isfile(out):
        return out
    for old in glob.glob(os.path.join(LIB_ZIP_DIR, it["id"] + "_*.cbz")):
        try:
            os.remove(old)
        except OSError:
            pass
    tmp = out + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for i, p in enumerate(it.get("pages") or []):
            z.write(p, "%04d_%s" % (i + 1, re.sub(r"[^\w.\-]+", "_", os.path.basename(p))))
    os.replace(tmp, out)
    return out


def lib_file_path(item_id, idx):
    it = LIB_ITEMS["byid"].get(item_id)
    if not it:
        lib_scan_wait()
        it = LIB_ITEMS["byid"].get(item_id)
    if not it or not lib_sendable(it) or idx < 0 or idx >= len(it["files"]):
        return None, None
    if it["virtual"]:
        return lib_zip_for(it), it["files"][0]["name"]
    return it["files"][idx]["path"], it["files"][idx]["name"]


def lib_ack(dev_id, item_id, rev):
    with LIB_LOCK:
        d = LIB["devices"].setdefault(dev_id, {"name": "iPad", "have": {}, "apps": {}})
        if rev:
            d["have"][item_id] = rev
        else:
            d["have"].pop(item_id, None)
        d["seen"] = time.time()
        lib_save()


def lib_items_ui(kind="", q=""):
    now = time.time()
    with LIB_LOCK:
        devs = list(LIB["devices"].values())
        off = set(LIB["off"])
    out = []
    ql = q.strip().lower()
    for it in LIB_ITEMS["list"]:
        if kind and it["kind"] != kind:
            continue
        if ql and ql not in it["name"].lower() and ql not in it["series"].lower():
            continue
        got = [d.get("name", "iPad") for d in devs if d.get("have", {}).get(it["id"]) == it["rev"]]
        out.append({"id": it["id"], "kind": it["kind"], "name": it["name"], "series": it["series"], "size": it["size"],
                    "console": CONSOLES[it["console"]][1] if it["console"] in CONSOLES else "",
                    "ext": (_ext(it["files"][0]["name"]) if it["files"] else ""), "files": len(it["files"]), "supported": it["supported"], "note": it["note"],
                    "send": it["id"] not in off, "on": got, "root": it["root"]})
        if len(out) >= 3000:
            break
    return out


def lib_state():
    with LIB_LOCK:
        roots = []
        for r in lib_roots_all():
            n = [i for i in LIB_ITEMS["list"] if i["root"] == r["id"]]
            roots.append({"id": r["id"], "path": r["path"], "kind": r.get("kind", "auto"), "console": r.get("console", ""),
                          "inbox": bool(r.get("inbox")), "exists": os.path.exists(r["path"]), "count": len(n),
                          "isfile": os.path.isfile(r["path"])})
        devs = []
        now = time.time()
        for did, d in LIB["devices"].items():
            devs.append({"id": did, "name": d.get("name", "iPad"), "ip": d.get("ip", ""),
                         "ago": int(now - d["seen"]) if d.get("seen") else None, "have": len(d.get("have", {})),
                         "apps": sorted(d.get("apps", {}).keys())})
        devs.sort(key=lambda x: x["ago"] if x["ago"] is not None else 1e12)
    sendable = [i for i in LIB_ITEMS["list"] if lib_sendable(i)]
    cnt = {"comic": 0, "pdf": 0, "rom": 0}
    for i in LIB_ITEMS["list"]:
        cnt[i["kind"]] = cnt.get(i["kind"], 0) + 1
    return {"roots": roots, "devices": devs, "counts": cnt, "bytes": sum(i["size"] for i in LIB_ITEMS["list"]),
            "scanning": LIB_ITEMS["scanning"], "gen": LIB_ITEMS["gen"], "scan_ago": int(time.time() - LIB_ITEMS["t"]) if LIB_ITEMS["t"] else None,
            "sendable": len(sendable), "inbox": LIB_INBOX,
            "consoles": [{"key": k, "name": v[1]} for k, v in CONSOLES.items()]}


def lib_add_root(path, kind="auto", console=""):
    path = os.path.normpath(path.strip().strip('"'))
    if not path or not os.path.exists(path):
        return False, "Такого пути нет: " + path
    if kind not in ("auto", "books", "roms"):
        kind = "auto"
    if console not in CONSOLES:
        console = ""
    with LIB_LOCK:
        for r in LIB["roots"]:
            if os.path.normcase(r["path"]) == os.path.normcase(path):
                return False, "Эта папка уже добавлена"
        LIB["roots"].append({"id": hashlib.sha1(path.encode("utf-8", "replace")).hexdigest()[:8], "path": path,
                             "kind": kind, "console": console, "added": int(time.time())})
        lib_save()
    lib_scan_async(force=True)
    return True, ""


def lib_set_root(rid, kind, console):
    with LIB_LOCK:
        for r in LIB["roots"]:
            if r["id"] == rid:
                if kind in ("auto", "books", "roms"):
                    r["kind"] = kind
                r["console"] = console if console in CONSOLES else ""
                lib_save()
                break
    lib_scan_async(force=True)


def lib_remove_root(rid):
    with LIB_LOCK:
        LIB["roots"] = [r for r in LIB["roots"] if r["id"] != rid]
        lib_save()
    lib_scan_async(force=True)


def lib_set_send(item_id, on):
    with LIB_LOCK:
        off = set(LIB["off"])
        if on:
            off.discard(item_id)
        else:
            off.add(item_id)
        LIB["off"] = sorted(off)
        lib_save()


def lib_pick(mode):
    """Окно Windows «Выбор папки» / «Выбор файлов» (через PowerShell). Возвращает список путей."""
    if os.name != "nt":
        return [], "Выбор в окне доступен только в Windows: впишите путь вручную или перетащите файлы в окно."
    if mode == "files":
        body = ("$d=New-Object System.Windows.Forms.OpenFileDialog; $d.Multiselect=$true; $d.Title='Выберите файлы для iPad';"
                "$d.Filter='Комиксы, PDF и игры|*.cbz;*.pdf;*.zip;*.cue;*.bin;*.iso;*.chd;*.nes;*.sfc;*.smc;*.gb;*.gbc;*.gba;*.md;*.gen;*.smd;*.sms;*.gg;*.pce;*.nds;*.a26;*.a78;*.lnx|Все файлы|*.*';"
                "if($d.ShowDialog($f) -eq 'OK'){ $d.FileNames | ForEach-Object { Write-Output $_ } }")
    else:
        body = ("$d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description='Выберите папку с комиксами, PDF или играми';"
                "$d.ShowNewFolderButton=$false; if($d.ShowDialog($f) -eq 'OK'){ Write-Output $d.SelectedPath }")
    script = ("Add-Type -AssemblyName System.Windows.Forms\nAdd-Type -AssemblyName System.Drawing\n[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
              "$f=New-Object System.Windows.Forms.Form; $f.TopMost=$true; $f.ShowInTaskbar=$false; $f.StartPosition='Manual';"
              "$f.Location=New-Object System.Drawing.Point(-3000,-3000); $f.Size=New-Object System.Drawing.Size(1,1); $f.Show()\n"
              + body + "\n$f.Close()\n")
    ps = os.path.join(WORK_DIR, "pick_%d.ps1" % os.getpid())
    try:
        with open(ps, "w", encoding="utf-8-sig") as fh:
            fh.write(script)
        r = subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", ps],
                           capture_output=True, timeout=600, creationflags=CREATE_NO_WINDOW)
        out = r.stdout.decode("utf-8-sig", "replace")
        return [l.strip().lstrip("\ufeff") for l in out.splitlines() if l.strip()], ""
    except Exception as e:
        return [], "Не удалось открыть окно выбора: %s" % e
    finally:
        try:
            os.remove(ps)
        except OSError:
            pass


def _safe_parts(rel):
    parts = []
    for p in re.split(r"[\\/]+", rel):
        p = re.sub(r'[<>:"|?*\x00-\x1f]', "_", p).strip(" .")
        if p and p not in (".", ".."):
            parts.append(p[:120])
    return parts


def inbox_dest(rel):
    """Куда в папке «Библиотека» лечь файлу, перетащенному в окно."""
    parts = _safe_parts(rel)
    if not parts:
        return None
    e = _ext(parts[-1])
    cons = ""
    for p in parts[:-1]:
        cons = _ALIASES.get(p.lower(), "") or cons
    if not cons and e in _UNIQ_EXT:
        cons = _UNIQ_EXT[e]
    if cons and (e in CONSOLES[cons][2] or e in ("cue", "bin", "iso", "chd", "zip", "img", "m3u")) and e not in ("jpg", "jpeg", "png", "gif", "bmp", "pdf", "cbz"):
        return os.path.join(LIB_INBOX, "Игры", CONSOLES[cons][0], parts[-1])
    return os.path.join(LIB_INBOX, "Комиксы", *parts)


def lib_upload_stream(rel, rfile, length):
    dest = inbox_dest(rel)
    if not dest:
        return False, "Пустое имя файла"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    left = length
    with open(tmp, "wb") as f:
        while left > 0:
            chunk = rfile.read(min(1024 * 1024, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    if left > 0:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False, "Передача прервалась"
    os.replace(tmp, dest)
    return True, dest
# LIBRARY>>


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

    def _local_ok(self):
        """Окно программы: только этот компьютер и только со страницы самой программы."""
        local = self.client_address[0] in ("127.0.0.1", "::1")
        host = (self.headers.get("Host") or "").lower()
        site = (self.headers.get("Sec-Fetch-Site") or "").lower()
        return local and site not in ("cross-site", "same-site") and bool(re.match(r"^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$", host))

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
            if u.path.startswith("/api/app/"):
                if not self._local_ok():
                    return self.send_json({"error": "доступно только с этого компьютера"}, 403)
                if u.path == "/api/app/lib/upload":
                    q = urllib.parse.parse_qs(u.query)
                    ok, info = lib_upload_stream((q.get("rel") or [""])[0], self.rfile, n)
                    if ok:
                        lib_scan_async(force=True, max_age=0)
                    return self.send_json({"ok": ok, "error": "" if ok else info})
                return self.send_json({"error": "not found"}, 404)
            if n > 8 * 1024 * 1024:
                return self.send_json({"error": "слишком большой файл"}, 413)
            body = self.rfile.read(n) if n > 0 else b""
            if u.path == "/api/lib/sync":
                try:
                    j = json.loads(body.decode("utf-8", "replace") or "{}")
                except ValueError:
                    j = {}
                app = "retro" if j.get("app") == "retro" else "comics"
                did = re.sub(r"[^A-Za-z0-9_.-]", "", str(j.get("d") or ""))[:64]
                if not did:
                    return self.send_json({"error": "нужен идентификатор устройства d"}, 400)
                return self.send_json(lib_index_for(app, did, str(j.get("n") or "")[:40], self.client_address[0], j.get("have")))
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

        local = self.client_address[0] in ("127.0.0.1", "::1")
        if not local and p.startswith("/api/"):
            IPAD["ip"], IPAD["t"] = self.client_address[0], time.time()
        if p == "/app" or p.startswith("/api/app/") or p == "/api/cloud/set":
            # управление — только с этого компьютера и только со страницы самой программы
            host = (self.headers.get("Host") or "").lower()
            site = (self.headers.get("Sec-Fetch-Site") or "").lower()
            if not local or site in ("cross-site", "same-site") or not re.match(r"^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$", host):
                return self.send_json({"error": "доступно только с этого компьютера"}, 403)
        if p == "/app":
            return self.send_bytes(200, APP_PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if p == "/api/app/state":
            return self.send_json(app_state())
        if p == "/api/app/settings":
            return self.send_json(set_app_settings({k: arg(k) for k in ("theme", "startup", "tray", "auto_update") if arg(k) != ""}))
        if p == "/api/app/stop":
            self.send_json({"ok": True})
            threading.Timer(0.4, lambda: (tray_stop(), os._exit(0))).start()
            return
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
            return self.send_json(check_update(apply=arg("apply") == "1" and local))

        if p.startswith("/api/app/lib/"):
            if not self._local_ok():
                return self.send_json({"error": "доступно только с этого компьютера"}, 403)
            if p == "/api/app/lib/items":
                return self.send_json({"items": lib_items_ui(arg("kind"), arg("q")), "scanning": LIB_ITEMS["scanning"]})
            if p == "/api/app/lib/pick":
                paths, err = lib_pick("files" if arg("mode") == "files" else "folder")
                res, errs = [], []
                for pth in paths:
                    ok, e = lib_add_root(pth, arg("kind", "auto"), arg("console"))
                    (res if ok else errs).append(pth if ok else e)
                return self.send_json({"added": res, "error": err or "; ".join(errs)})
            if p == "/api/app/lib/addpath":
                ok, e = lib_add_root(arg("path"), arg("kind", "auto"), arg("console"))
                return self.send_json({"ok": ok, "error": e})
            if p == "/api/app/lib/setroot":
                lib_set_root(arg("id"), arg("kind"), arg("console"))
                return self.send_json({"ok": True})
            if p == "/api/app/lib/removeroot":
                lib_remove_root(arg("id"))
                return self.send_json({"ok": True})
            if p == "/api/app/lib/send":
                lib_set_send(arg("id"), arg("on") == "1")
                return self.send_json({"ok": True})
            if p == "/api/app/lib/rescan":
                lib_scan_async(force=True, max_age=0)
                return self.send_json({"ok": True})
            if p == "/api/app/lib/open":
                try:
                    os.makedirs(LIB_INBOX, exist_ok=True)
                    if os.name == "nt":
                        os.startfile(LIB_INBOX)  # noqa
                except Exception:
                    pass
                return self.send_json({"ok": True})
            return self.send_json({"error": "not found"}, 404)
        m = re.match(r"^/api/lib/file/([0-9a-f]{12})/(\d+)(?:/.*)?$", p)
        if m:
            path, nm = lib_file_path(m.group(1), int(m.group(2)))
            if not path:
                return self.send_json({"error": "нет такого файла"}, 404)
            return self.serve_file(path, "application/octet-stream")
        if p == "/api/lib/ack":
            did = re.sub(r"[^A-Za-z0-9_.-]", "", arg("d"))[:64]
            if not did or not re.match(r"^[0-9a-f]{12}$", arg("id")):
                return self.send_json({"error": "bad request"}, 400)
            lib_ack(did, arg("id"), arg("rev"))
            return self.send_json({"ok": True})
        if p == "/api/ping":
            return self.send_json({"app": "moe_youtube", "version": VERSION,
                                   "ffmpeg": bool(FFMPEG), "ffprobe": bool(FFPROBE),
                                   "js": sorted(js_runtimes().keys()), "stream_min": STREAM_MIN_MIN,
                                   "ytdlp": ytdlp_version() or "", "subs": len(SUBS["channels"]),
                                   "later": len(LATER["items"]), "name": socket.gethostname(),
                                   "update": UPDATE["available"], "cloud": bool(cloud_dir()), "lib": True})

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
        except (EOFError, RuntimeError):
            pass
        return
    threading.Thread(target=discovery_loop, daemon=True).start()
    threading.Thread(target=poll_loop, daemon=True).start()
    threading.Thread(target=lib_loop, daemon=True).start()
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
    print("Окно программы в браузере: http://localhost:%d/app" % PORT)
    print("Облако и обновления: http://localhost:%d/settings%s" % (PORT, ("  (облако: %s)" % cloud_dir()) if cloud_dir() else ""))
    print("Данные и кэш лежат здесь: %s" % WORK_DIR)
    print("Окно не закрывайте — это и есть сервер.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    if gui_wanted():
        gui_main()
    else:
        main()
