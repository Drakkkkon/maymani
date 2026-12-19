# -*- coding: utf-8 -*-
"""Тесты библиотеки станции: python3 test_library.py /путь/к/moe_youtube_server.py"""
import io, json, os, shutil, struct, sys, tempfile, threading, time, urllib.request, urllib.error, zipfile, zlib

src = os.path.abspath(sys.argv[1])
tmp = tempfile.mkdtemp(prefix="moelib_")
shutil.copy(src, tmp)
sys.path.insert(0, tmp)
os.environ["MOE_YT_PORTABLE"] = "1"
import moe_youtube_server as s

fails = []
def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name + (" " + str(extra) if extra and not cond else ""))
    if not cond: fails.append(name)

def png(w=4, h=4):
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * w for _ in range(h))
    def ch(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")

root = os.path.join(tmp, "stuff")
def w(rel, data=b"x" * 3000):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(data)
    return p

# комиксы
with zipfile.ZipFile(os.path.join(tmp, "a.cbz"), "w") as z:
    for i in range(1, 4): z.writestr("%02d.png" % i, png())
shutil.copy(os.path.join(tmp, "a.cbz"), w("Комиксы/Капитан/Капитан №1.cbz"))
w("Комиксы/Капитан/Манual.pdf", b"%PDF-1.4 x" + b"0" * 4000)
for i in (1, 2, 10, 3): w("Комиксы/Папка страниц/%d.png" % i, png())
w("Комиксы/Папка страниц/слой.webp", b"RIFFxxxxWEBP")
w("Комиксы/Старый/том.cbr", b"Rar!" + b"0" * 100)
w("Комиксы/cover.jpg", b"jpg"); w("Комиксы/folder.jpg", b"jpg")           # 2 картинки рядом с книгами — не книга
# фальшивый zip-комикс и zip-игра
with zipfile.ZipFile(w("Разное/комикс.zip"), "w") as z:
    for i in range(1, 4): z.writestr("p%d.jpg" % i, b"jpg")
with zipfile.ZipFile(w("Игры/SNES/Super Game (U).zip"), "w") as z: z.writestr("game.sfc", b"rom" * 100)
# игры
w("Игры/SNES/Mario.sfc", b"r" * 3000); w("Игры/Sega Genesis/Sonic.md", b"r" * 70000); w("Игры/Sega Genesis/README.md", b"# hi")
w("Игры/NES/Zelda.nes", b"n" * 3000)
w("Игры/PS1/Crash.cue", b'FILE "Crash.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
w("Игры/PS1/Crash.bin", b"b" * 5000); w("Игры/PS1/Other.bin", b"o" * 5000)

s.LIB["roots"] = []
ok, e = s.lib_add_root(root, "auto", "")
check("добавление папки", ok, e)
ok, e = s.lib_add_root(root, "auto", "")
check("дубль папки отклонён", not ok)
ok, e = s.lib_add_root(os.path.join(tmp, "нет такой"), "auto", "")
check("несуществующий путь отклонён", not ok)
def settle():
    time.sleep(0.2)
    while s.LIB_SCAN_LOCK.locked(): time.sleep(0.1)
    s.lib_scan()
settle()
L = s.LIB_ITEMS["list"]
by = {}
for it in L: by.setdefault(it["kind"], []).append(it["name"])
print(json.dumps(by, ensure_ascii=False))
check("cbz найден", "Капитан №1" in by.get("comic", []))
check("pdf найден", "Манual" in by.get("pdf", []))
check("папка картинок = книга", "Папка страниц" in by.get("comic", []))
folder = [i for i in L if i["name"] == "Папка страниц"][0]
check("в папке-книге нет webp, страницы по порядку", [os.path.basename(p) for p in folder["pages"]] == ["1.png", "2.png", "3.png", "10.png"], folder["pages"])
check("webp отмечен в примечании", "WebP" in folder["note"])
check("zip с картинками — комикс", "комикс" in by.get("comic", []))
check("cbr виден, но не поддержан", any(i["name"] == "том" and not i["supported"] for i in L))
check("cover.jpg + folder.jpg не стали книгой", not any(i["name"] == "Комиксы" for i in L))
check("zip в папке SNES — игра SNES", any(i["kind"] == "rom" and i["name"] == "Super Game (U)" and i["console"] == "snes" for i in L))
check("sfc → snes", any(i["name"] == "Mario" and i["console"] == "snes" and i["folder"] == "SNES" for i in L))
check("Sonic.md (папка Sega Genesis) → md", any(i["name"] == "Sonic" and i["console"] == "md" for i in L))
check("README.md не игра", not any(i["name"] == "README" for i in L))
check("nes → NES", any(i["name"] == "Zelda" and i["console"] == "nes" for i in L))
crash = [i for i in L if i["name"] == "Crash"]
check("cue + bin — одна игра PlayStation", len(crash) == 1 and crash[0]["console"] == "psx" and [f["name"] for f in crash[0]["files"]] == ["Crash.cue", "Crash.bin"], crash)
check("лишний bin без cue (папка PS1, без cue-ссылки) подхвачен как bin PSX? нет — у PSX нет bin", not any(i["name"] == "Other" and i["console"] == "psx" for i in L))

# HTTP
httpd = s.Server(("127.0.0.1", 0), s.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
B = "http://127.0.0.1:%d" % httpd.server_address[1]
def get(path, headers=None, data=None):
    req = urllib.request.Request(B + path, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)

st, body, _ = get("/api/lib/sync", {"Content-Type": "application/json"}, json.dumps({"d": "ipad1", "n": "Мой iPad", "app": "comics", "have": {}}).encode())
idx = json.loads(body)
names = [i["name"] for i in idx["items"]]
check("sync comics: комиксы и PDF, без игр и cbr", st == 200 and "Капитан №1" in names and "Манual" in names and "Mario" not in names and "том" not in names, names)
st, body, _ = get("/api/lib/sync", {"Content-Type": "application/json"}, json.dumps({"d": "ipad1", "app": "retro", "have": {}}).encode())
ridx = json.loads(body)
rn = [(i["name"], i["folder"]) for i in ridx["items"]]
check("sync retro: игры с папками консолей", ("Mario", "SNES") in rn and ("Crash", "PlayStation") in rn and ("Капитан №1", "") not in rn, rn)
cap = [i for i in idx["items"] if i["name"] == "Капитан №1"][0]
st, data, h = get("/api/lib/file/%s/0" % cap["id"])
check("скачивание cbz", st == 200 and zipfile.ZipFile(io.BytesIO(data)).namelist() == ["01.png", "02.png", "03.png"])
st, data, h = get("/api/lib/file/%s/0" % cap["id"], {"Range": "bytes=0-9"})
check("Range 206", st == 206 and len(data) == 10 and h.get("Content-Range", "").startswith("bytes 0-9/"))
fb = [i for i in idx["items"] if i["name"] == "Папка страниц"][0]
st, data, h = get("/api/lib/file/%s/0" % fb["id"])
zn = zipfile.ZipFile(io.BytesIO(data)).namelist() if st == 200 else []
check("папка картинок отдаётся как cbz по порядку", zn == ["0001_1.png", "0002_2.png", "0003_3.png", "0004_10.png"], zn)
cr = [i for i in ridx["items"] if i["name"] == "Crash"][0]
st, d1, _ = get("/api/lib/file/%s/1" % cr["id"])
check("файл №1 игры (bin)", st == 200 and len(d1) == 5000)
st, _, _ = get("/api/lib/file/%s/9" % cr["id"])
check("нет такого файла → 404", st == 404)
st, _, _ = get("/api/lib/file/000000000000/0")
check("неизвестный id → 404", st == 404)
st, _, _ = get("/api/lib/file/../../etc/passwd")
check("обход пути не работает", st == 404)

# ack и статус
st, _, _ = get("/api/lib/ack?d=ipad1&id=%s&rev=%s" % (cap["id"], cap["rev"]))
check("ack", st == 200)
st, body, _ = get("/api/lib/sync", {}, json.dumps({"d": "ipad1", "app": "comics", "have": {cap["id"]: cap["rev"]}}).encode())
idx2 = json.loads(body)
check("have=true после ack/sync", [i for i in idx2["items"] if i["name"] == "Капитан №1"][0]["have"] is True)
ui = s.lib_items_ui("comic")
check("в окне видно «на iPad»", any(i["name"] == "Капитан №1" and i["on"] == ["Мой iPad"] for i in ui), ui[:2])
st = s.lib_state()
check("состояние: устройство и счётчики", st["devices"][0]["name"] == "Мой iPad" and st["counts"]["rom"] >= 4 and st["counts"]["comic"] >= 3, st["counts"])

# отключение отправки
s.lib_set_send(cap["id"], False)
st, body, _ = get("/api/lib/sync", {}, json.dumps({"d": "ipad1", "app": "comics", "have": {}}).encode())
check("отключённое не отдаётся", "Капитан №1" not in [i["name"] for i in json.loads(body)["items"]])
st, _, _ = get("/api/lib/file/%s/0" % cap["id"])
check("и файл недоступен", st == 404)
s.lib_set_send(cap["id"], True)

# доступ к управлению
st, _, _ = get("/api/app/lib/items", {"Host": "evil.example.com"})
check("управление: чужой Host запрещён", st == 403)
st, body, _ = get("/api/app/lib/items", {"Host": "127.0.0.1:8765"})
check("управление: свой Host разрешён", st == 200 and json.loads(body)["items"])
st, _, _ = get("/api/app/lib/upload?rel=x.cbz", {"Host": "evil.example.com"}, b"zzz")
check("загрузка с чужим Host запрещена", st == 403)

# загрузка перетаскиванием
st, body, _ = get("/api/app/lib/upload?rel=" + urllib.parse.quote("Мой комикс/001.png") if False else "/api/app/lib/upload?rel=%D0%9C%D0%BE%D0%B9%20%D0%BA%D0%BE%D0%BC%D0%B8%D0%BA%D1%81/001.png", {"Host": "127.0.0.1:8765"}, png())
check("upload: книга в Комиксы", st == 200 and os.path.isfile(os.path.join(s.LIB_INBOX, "Комиксы", "Мой комикс", "001.png")), body)
st, body, _ = get("/api/app/lib/upload?rel=SNES/Metroid.sfc", {"Host": "127.0.0.1:8765"}, b"m" * 4000)
check("upload: ром в Игры/SNES", st == 200 and os.path.isfile(os.path.join(s.LIB_INBOX, "Игры", "SNES", "Metroid.sfc")), body)
st, body, _ = get("/api/app/lib/upload?rel=..%2F..%2Fevil.cbz", {"Host": "127.0.0.1:8765"}, b"x")
check("upload: .. не выходит из папки", st == 200 and os.path.isfile(os.path.join(s.LIB_INBOX, "Комиксы", "evil.cbz")) and not os.path.exists(os.path.join(tmp, "evil.cbz")), body)
settle()
check("перетащенное видно в списке", any(i["name"] == "Metroid" and i["console"] == "snes" for i in s.LIB_ITEMS["list"]))

# настройки папки
rid = s.LIB["roots"][0]["id"]
s.lib_set_root(rid, "roms", "gb"); settle()
check("папка как «игры», консоль GB: книг нет", not any(i["kind"] in ("comic", "pdf") and i["root"] == rid for i in s.LIB_ITEMS["list"]))
s.lib_remove_root(rid); settle()
check("удаление папки", not any(i["root"] == rid for i in s.LIB_ITEMS["list"]))
check("app_state отдаёт lib", "lib" in s.app_state() and "roots" in s.app_state()["lib"])
print("\nПровалено: %d" % len(fails)); 
sys.exit(1 if fails else 0)
