#!/usr/bin/env python3
"""Готовит ядра для программы: скачивает с buildbot libretro, проверяет (armv7, iOS не новее 5.0),
ставит упрощённую подпись и пишет Cores/cores.json со списком реально положенных ядер.
Запуск: prepare_cores.py <каталог_вывода Cores> [кэш]"""
import hashlib, json, os, struct, sys, urllib.request, zipfile, io

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakesign import fakesign

BASE = "https://buildbot.libretro.com/nightly/apple/ios/latest/%s_libretro_ios.dylib.zip"
here = os.path.dirname(os.path.abspath(__file__))
catalog = json.load(open(os.path.join(here, "..", "cores", "catalog.json"), encoding="utf-8"))
out = sys.argv[1]
cache = sys.argv[2] if len(sys.argv) > 2 else os.path.join(out, "..", "corecache")
os.makedirs(out, exist_ok=True)
os.makedirs(cache, exist_ok=True)


def check(d):
    """(ok, причина)"""
    if len(d) < 4096:
        return False, "слишком маленький файл (заглушка)"
    magic = struct.unpack_from("<I", d, 0)[0]
    if magic != 0xFEEDFACE:
        return False, "не 32-битный Mach-O"
    cpu, sub, ft = struct.unpack_from("<iiI", d, 4)
    if cpu != 12 or sub != 9:
        return False, "не ARMv7"
    if ft != 6:
        return False, "не dylib"
    ncmds = struct.unpack_from("<I", d, 16)[0]
    off, minos = 28, None
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from("<II", d, off)
        if cmd in (0x24, 0x25):
            minos = struct.unpack_from("<I", d, off + 8)[0]
        off += sz
    if minos is None or minos > (5 << 16):
        return False, "нужна iOS новее 5.0 (%s)" % (None if minos is None else "%d.%d" % (minos >> 16, (minos >> 8) & 255))
    return True, ""


ready, skipped = [], []
for c in catalog["cores"]:
    cid = c["id"]
    dst = os.path.join(out, "%s_libretro_ios.dylib" % cid)
    zp = os.path.join(cache, cid + ".zip")
    try:
        if not os.path.exists(zp):
            req = urllib.request.Request(BASE % cid, headers={"User-Agent": "moe-retro-build"})
            with urllib.request.urlopen(req, timeout=180) as r:
                open(zp, "wb").write(r.read())
        z = zipfile.ZipFile(zp)
        d = z.read(z.namelist()[0])
    except Exception as e:
        skipped.append((cid, "не скачалось: %s" % e))
        continue
    ok, why = check(d)
    if not ok:
        skipped.append((cid, why))
        continue
    open(dst, "wb").write(d)
    try:
        fakesign(dst, "kz.drakkkkon.retro.core." + cid)
    except Exception as e:
        os.remove(dst)
        skipped.append((cid, "подпись не вышла: %s" % e))
        continue
    c2 = dict(c)
    c2["bytes"] = os.path.getsize(dst)
    c2["sha256"] = hashlib.sha256(open(dst, "rb").read()).hexdigest()
    ready.append(c2)

have = set(c["id"] for c in ready)
res = {"consoles": catalog["consoles"], "cores": ready}
json.dump(res, open(os.path.join(out, "cores.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
total = sum(c["bytes"] for c in ready)
print("ядер положено: %d, %.1f МБ" % (len(ready), total / 1e6))
for cid, why in skipped:
    print("пропущено %s: %s" % (cid, why))
if len(ready) < 20:
    print("слишком мало ядер — что-то не так", file=sys.stderr)
    sys.exit(1)
