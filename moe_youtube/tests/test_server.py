# -*- coding: utf-8 -*-
"""Локальные тесты сервера Мое_ютуб 0.6.0 (без YouTube): python3 test_server.py /путь/к/moe_youtube_server.py"""
import json, os, shutil, subprocess, sys, tempfile, threading, time, http.server, functools

src = os.path.abspath(sys.argv[1])
tmp = tempfile.mkdtemp(prefix="moetest_")
shutil.copy(src, tmp)
sys.path.insert(0, tmp)
import moe_youtube_server as s

fails = []
def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name + (" " + str(extra) if extra and not cond else ""))
    if not cond: fails.append(name)

# --- разбор запросов ---
pq = s.parse_query
check("url youtu.be", pq("https://youtu.be/dQw4w9WgXcQ?t=5") == ("video", "dQw4w9WgXcQ"))
check("url watch", pq("youtube.com/watch?v=dQw4w9WgXcQ&list=PLabc") == ("video", "dQw4w9WgXcQ"))
check("url shorts", pq("https://www.youtube.com/shorts/dQw4w9WgXcQ") == ("video", "dQw4w9WgXcQ"))
check("url playlist", pq("https://www.youtube.com/playlist?list=PLxyz123") == ("playlist", "PLxyz123"))
check("url channel", pq("https://www.youtube.com/channel/UCBR8-60-B28hp2BmDPdntcQ") == ("channel", "UCBR8-60-B28hp2BmDPdntcQ"))
check("url handle", pq("https://www.youtube.com/@MrBeast/videos")[0] == "channel_url")
check("plain text", pq("lofi hip hop") == ("search", "lofi hip hop"))
check("11-char word is search", pq("minecraft12")[0] == "search")
check("fake host", pq("https://notyoutube.com/watch?v=dQw4w9WgXcQ")[0] == "search")

# --- импорт Takeout ---
csv_text = ('Channel ID,Channel URL,Channel title\n'
            'UCSJ4gkVC6NrvII8umztf0Ow,http://www.youtube.com/channel/UCSJ4gkVC6NrvII8umztf0Ow,"Lofi Girl, official"\n'
            'UCSJ4gkVC6NrvII8umztf0Ow,http://www.youtube.com/channel/UCSJ4gkVC6NrvII8umztf0Ow,dup\n'
            'https://www.youtube.com/@SomeHandle\n'
            'мусор без ссылок\n')
found, pending = s.parse_subs_text(csv_text)
check("takeout: 1 канал, имя с запятой", found == [("UCSJ4gkVC6NrvII8umztf0Ow", "Lofi Girl, official")], found)
check("takeout: handle в очередь", pending == ["https://www.youtube.com/@SomeHandle"], pending)

# --- подписки и лента: «новое» определяется по baseline ---
CID = "UCSJ4gkVC6NrvII8umztf0Ow"
state = {"entries": [
    {"id": "aaaaaaaaaaa", "title": "old1", "pub": time.time() - 5000, "short": False},
    {"id": "bbbbbbbbbbb", "title": "old2", "pub": time.time() - 4000, "short": False}]}
s.fetch_channel_feed = lambda cid: ("Тест-канал", list(state["entries"]))
s.SUBS["channels"][CID] = {"name": "", "baseline": False, "added": 0}
s.poll_feeds([CID])
f = s.api_feed()
check("baseline: ничего нового", f["new"] == 0 and len(f["results"]) == 2, f)
check("имя канала подтянулось", s.SUBS["channels"][CID]["name"] == "Тест-канал")
state["entries"].insert(0, {"id": "ccccccccccc", "title": "fresh", "pub": time.time() - 10, "short": False})
state["entries"].insert(0, {"id": "ddddddddddd", "title": "short", "pub": time.time() - 5, "short": True})
s.poll_feeds([CID])
f = s.api_feed()
check("новое видео найдено, шортс скрыт", f["new"] == 1 and f["results"][0]["id"] == "ccccccccccc" and f["results"][0]["new"], f)
check("счётчик значка", s.subs_new_count() == 1)
s.feed_mark_seen()
check("после seen — 0", s.subs_new_count() == 0 and not s.api_feed()["results"][0]["new"])
s.subs_remove(CID)
check("отписка чистит ленту", s.api_feed()["results"] == [] and CID not in s.SUBS["channels"])

# --- позже ---
check("later add", s.later_add({"id": "aaaaaaaaaaa", "title": "x"}) and len(s.later_list()) == 1)
check("later bad id", not s.later_add({"id": "bad"}))
s.later_remove("aaaaaaaaaaa"); check("later remove", s.later_list() == [])

# --- сохранение/загрузка ---
s.subs_add(CID, "Тест"); time.sleep(0.5)
data = json.load(open(s.SUBS_FILE, encoding="utf-8"))
check("subs.json записан", CID in data["channels"])

# --- выбор формата для потока ---
v = {"url": "http://x/v", "vcodec": "avc1.4d401f", "height": 720, "fps": 30}
a = {"url": "http://x/a", "vcodec": "none", "acodec": "mp4a.40.2"}
check("pick: пара", s.pick_stream_formats({"requested_formats": [v, a]}, 720) == (v, a))
check("pick: 1080 нельзя", s.pick_stream_formats({"requested_formats": [dict(v, height=1080), a]}, 720) is None)
check("pick: opus нельзя", s.pick_stream_formats({"requested_formats": [v, dict(a, acodec="opus")]}, 720) is None)
single = {"url": "http://x/s", "protocol": "https", "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "height": 360, "fps": 30}
check("pick: единый файл", s.pick_stream_formats(single, 360) == (single, None))
check("pick: vp9 нельзя", s.pick_stream_formats({"requested_formats": [dict(v, vcodec="vp09.00.40.08"), a]}, 720) is None)

# --- настоящий потоковый старт на локальном «YouTube» (один файл и пара) ---
if s.FFMPEG:
    d = tempfile.mkdtemp(prefix="moesrc_")
    both = os.path.join(d, "both.mp4")
    subprocess.run([s.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=120",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=120", "-c:v", "libx264", "-profile:v", "main", "-level", "3.0",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", both], check=True)
    vo, ao = os.path.join(d, "v.mp4"), os.path.join(d, "a.m4a")
    subprocess.run([s.FFMPEG, "-y", "-loglevel", "error", "-i", both, "-an", "-c:v", "copy", vo], check=True)
    subprocess.run([s.FFMPEG, "-y", "-loglevel", "error", "-i", both, "-vn", "-c:a", "copy", ao], check=True)
    H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
    H.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    for label, picked in (("единый файл", ({"url": base + "both.mp4"}, None)),
                          ("пара видео+звук", ({"url": base + "v.mp4"}, {"url": base + "a.m4a"}))):
        key = "testKEY%s_360" % ("S" if picked[1] is None else "P")
        s.STREAM_START_SEC = 20
        t0 = time.time()
        ok = s.run_stream(key, key, picked)
        secs, ended = s.hls_progress(key)
        info = s.probe(os.path.join(s.hls_dir(key), "seg00000.ts"))
        kinds = sorted(x.get("codec_name") for x in (info or {}).get("streams", []))
        check("поток (%s): запущен и закончен" % label, ok and ended and 110 < secs < 130, (ok, ended, secs))
        check("поток (%s): h264+aac в сегментах" % label, kinds == ["aac", "h264"], kinds)
    srv.shutdown()

# --- аудио и полный режим через get_status (без сети: подменяем run_job) ---
launched = []
s.run_job = lambda vid, q, full: launched.append((vid, q, full))
r = s.get_status("aaaaaaaaaaa", 0)
time.sleep(0.2)
check("audio: задача с full=True", launched == [("aaaaaaaaaaa", 0, True)] and r["state"] == "queued", launched)
r = s.get_status("aaaaaaaaaaa", 720, full=True); time.sleep(0.2)
check("full: задача с full=True", launched[-1] == ("aaaaaaaaaaa", 720, True), launched)
r = s.get_status("bbbbbbbbbbb", 720); time.sleep(0.2)
check("обычный режим: full=False", launched[-1] == ("bbbbbbbbbbb", 720, False), launched)
open(s.cache_path("eeeeeeeeeee", 0), "wb").write(b"x" * 10)
r = s.get_status("eeeeeeeeeee", 0)
check("audio ready из кэша", r["state"] == "ready" and r["url"] == "/file/eeeeeeeeeee_0.m4a" and r["complete"], r)
check("кэш: учёт и очистка", s.cache_info()["files"] >= 1 and s.cache_clear() >= 10 and s.cache_info()["files"] == 0)


# --- облачное сохранение: два «компьютера» через одну папку ---
cloud = tempfile.mkdtemp(prefix="moecloud_")
CA, CB = "UC"+"a"*20+"A1", "UC"+"b"*20+"B2"
s.poll_feeds = lambda only=None: None
def reset_local():
    s.SUBS.clear(); s.SUBS.update({"channels": {}}); s.LATER.clear(); s.LATER.update({"items": []}); s.FEED.update({"videos": {}, "polled": 0})
reset_local()
check("облако выключено — sync не делает ничего", s.cloud_sync() is False)
ok, err = s.cloud_set(cloud)
check("облако: включение", ok and s.cloud_dir() == cloud, err)
check("облако: плохая папка отвергается", s.cloud_set(os.path.join(cloud, "нет такой"))[0] is False)
s.SUBS["channels"][CA] = {"name": "A", "baseline": True, "added": 1000}
s.LATER["items"] = [{"id": "aaaaaaaaaaa", "title": "t1", "added": 1000}]
s.cloud_sync()
check("облако: файл создан", os.path.exists(os.path.join(cloud, s.CLOUD_NAME)))
reset_local()   # «второй компьютер»
s.cloud_sync()
check("облако: подписки и «позже» пришли", list(s.SUBS["channels"]) == [CA] and [i["id"] for i in s.LATER["items"]] == ["aaaaaaaaaaa"], (s.SUBS, s.LATER))
s.subs_add(CB, "B"); time.sleep(0.1); s.subs_remove(CA); s.later_remove("aaaaaaaaaaa")
s.cloud_sync()
reset_local()   # «первый компьютер» со старыми данными
s.SUBS["channels"][CA] = {"name": "A", "baseline": True, "added": 1000}
s.LATER["items"] = [{"id": "aaaaaaaaaaa", "title": "t1", "added": 1000}]
s.cloud_sync()
check("облако: удаление дошло, новая подписка пришла", sorted(s.SUBS["channels"]) == [CB] and s.LATER["items"] == [], (s.SUBS, s.LATER))
s.subs_add(CA, "A again"); s.cloud_sync()
reset_local(); s.cloud_sync()
check("облако: повторное добавление после удаления живёт", sorted(s.SUBS["channels"]) == sorted([CA, CB]), s.SUBS)
conf = os.path.join(cloud, "Moe_youtube_backup (conflicted copy).json")
json.dump({"app": "moe_youtube", "subs": {"UC"+"c"*20+"C3": {"name": "C", "added": 5000}}}, open(conf, "w"))
s.cloud_sync()
check("облако: конфликтная копия подхвачена", "UC"+"c"*20+"C3" in s.SUBS["channels"], list(s.SUBS["channels"]))
s.cloud_set("")
check("облако: выключение", s.cloud_dir() == "" and s.cloud_sync() is False)

# --- обновление программы ---
check("сравнение версий", s.vkey("0.10.0") > s.vkey("0.9.9") and s.vkey("0.4.0") == s.vkey("0.4") and s.vkey("1.0.0") > s.vkey("0.99.99"))
import hashlib
new_src = open(src, "rb").read().replace(b'VERSION = "0.4.0"', b'VERSION = "9.9.9"')
meta = {"version": "9.9.9", "notes": "тест", "py_url": "", "py_sha256": hashlib.sha256(new_src).hexdigest()}
class UH(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = new_src if self.path == "/new.py" else json.dumps(meta).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
usrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), UH)
threading.Thread(target=usrv.serve_forever, daemon=True).start()
ub = "http://127.0.0.1:%d" % usrv.server_address[1]
meta["py_url"] = ub + "/new.py"
s.UPDATE_URL = ub + "/youtube.json"
r = s.check_update(apply=False)
check("обновление: найдена новая версия", r["available"] == "9.9.9" and not r["error"], r)
meta["version"] = "0.4.0"
r = s.check_update(apply=False)
check("обновление: актуальная версия", r["available"] == "" and not r["error"], r)
meta["version"] = "9.9.9"
restarted = []
s.os.execv = lambda *a: restarted.append(a)
s.busy_keys = lambda: set()
r = s.check_update(apply=True)
installed = open(os.path.join(tmp, "moe_youtube_server.py"), "rb").read()
check("обновление: файл заменён и вызван перезапуск", installed == new_src and (len(restarted) == 1 or os.name == "nt"), (r, len(restarted)))
meta["py_sha256"] = "0" * 64
open(os.path.join(tmp, "moe_youtube_server.py"), "wb").write(open(src, "rb").read())
r = s.check_update(apply=True)
check("обновление: неверная контрольная сумма отвергается", "контрольная сумма" in r["error"] and open(os.path.join(tmp, "moe_youtube_server.py"), "rb").read() == open(src, "rb").read(), r)
usrv.shutdown()


# --- окно программы: состояние, настройки, защита ---
import urllib.request, urllib.error
s.IPAD["ip"], s.IPAD["t"] = "192.168.1.40", time.time() - 60
s.set_job("abcdefghijk_720", state="downloading", percent=40, title="Тестовое видео")
s.set_job("abcdefghijk_0:full", state="ready", percent=100, title="Звук")
st = s.app_state()
check("окно: состояние содержит всё нужное", all(k in st for k in ("version", "ips", "subs", "jobs", "cloud", "update", "settings", "cache", "ipad", "prep")), list(st))
check("окно: версия 0.5.0", st["version"] == "0.6.0")
jobs = {j["id"]: j for j in st["jobs"]}
check("окно: задачи с подписью и процентом", jobs.get("abcdefghijk") and "Скачиваю" in jobs["abcdefghijk"]["label"] or any("Только звук" in j["label"] for j in st["jobs"]), st["jobs"])
check("окно: iPad запомнен", st["ipad"]["ip"] == "192.168.1.40" and 50 < st["ipad"]["ago"] < 90, st["ipad"])
r = s.set_app_settings({"theme": "dark", "tray": "0", "auto_update": "0"})
check("настройки: тема/трей/автообновление сохраняются", r["settings"]["theme"] == "dark" and r["settings"]["tray"] is False and r["settings"]["auto_update"] is False, r)
check("настройки: автообновление выключено", s.app_update_enabled() is False)
s.set_app_settings({"theme": "bogus", "tray": "1", "auto_update": "1"})
check("настройки: мусорная тема отвергается", s.app_settings()["theme"] == "dark" and s.app_update_enabled() is True)
httpd = s.Server(("127.0.0.1", 0), s.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % httpd.server_address[1]
def hget(path, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, headers=headers or {}), timeout=5) as x:
            return x.status, x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
code, body = hget("/app")
check("окно: страница /app отдаётся", code == 200 and b"navl" in body and "Мое_ютуб сервер".encode() in body)
code, body = hget("/api/app/state")
check("окно: /api/app/state отвечает JSON", code == 200 and json.loads(body)["version"] == "0.6.0")
check("защита: чужой сайт не может управлять", hget("/api/app/stop", {"Sec-Fetch-Site": "cross-site"})[0] == 403)
check("защита: чужой Host (DNS rebinding) отвергнут", hget("/api/app/state", {"Host": "evil.example"})[0] == 403)
check("защита: смена облачной папки с чужого сайта отвергнута", hget("/api/cloud/set?dir=/tmp", {"Sec-Fetch-Site": "cross-site"})[0] == 403)
check("iPad-маршруты открыты как раньше", hget("/api/ping")[0] == 200)
httpd.shutdown()

shutil.rmtree(tmp, ignore_errors=True)
shutil.rmtree(cloud, ignore_errors=True)
print("\nИТОГО: %s" % ("все проверки пройдены" if not fails else "ПРОВАЛЕНО: " + ", ".join(fails)))
sys.exit(1 if fails else 0)
