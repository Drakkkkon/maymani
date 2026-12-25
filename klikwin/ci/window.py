#!/usr/bin/env python3
"""Проверка настоящего Klik.exe на Windows: обновление с 0.4.2, выключение посреди игры, порча файла, сохранение с телефона, снимки окна.
window.py новый.exe старый.exe папка"""
import ctypes, json, os, re, shutil, subprocess, sys, time, zlib
from PIL import ImageGrab
NEW, OLD, OUT = map(os.path.abspath, sys.argv[1:4]); os.makedirs(OUT, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__)); KLIK = os.path.join(HERE, '..', '..', 'klik')
APP = os.path.join(os.environ['RUNNER_TEMP'], 'appdata'); DIR = os.path.join(APP, 'Klik'); os.makedirs(DIR, exist_ok=True); os.environ['APPDATA'] = APP
R = {}
def check(name, ok, info=''): R[name] = {'ok': bool(ok), 'info': str(info)[:300]}; print(('OK   ' if ok else 'FAIL ') + name, str(info)[:300], flush=True)
def shot(n): ImageGrab.grab().save(f'{OUT}/{n}.png')
def start(exe, sec): p = subprocess.Popen([exe], env=os.environ); time.sleep(sec); return p
def close(p):
    # то же, что крестик окна; taskkill без /F спотыкается о процесс-запускатель, у которого окна нет
    u = ctypes.windll.user32; u.FindWindowW.restype = ctypes.c_void_p; w = u.FindWindowW(None, 'Клик')
    if w: u.PostMessageW(ctypes.c_void_p(w), 0x10, 0, 0)
    for _ in range(40):
        if 'Klik.exe' not in subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Klik.exe'], capture_output=True, text=True).stdout: return True
        time.sleep(0.5)
    kill(); return False
def kill(): subprocess.run(['taskkill', '/F', '/IM', 'Klik.exe'], capture_output=True); time.sleep(1.5)
def path(n): return os.path.join(DIR, n)
def save(n='klik.sav'):
    if not os.path.exists(path(n)): return None
    b = open(path(n), 'rb').read().decode('utf8', 'replace')
    if not b.startswith('KLIK2 '): return None
    head, body = b.split('\n', 1)
    return json.loads(json.loads(body)['game']) if int(head[6:], 16) == zlib.crc32(body.encode()) else None
def prefs(**kv): open(path('klik.properties'), 'a', encoding='utf8').write('\n' + '\n'.join(f'{k}={v}' for k, v in kv.items()) + '\n')
def clear():
    for f in os.listdir(DIR):
        if f != 'klik.lock': os.remove(path(f))

# ---------- прогресс 0.4.2, открытый самой 0.4.2
xml = open(f'{KLIK}/app/src/test/resources/klik042_month.xml', encoding='utf8').read()
kv = dict(re.findall(r'<(?:long|int|boolean) name="(\w+)" value="([^"]*)"', xml)); kv['time'] = str(int(time.time() * 1000)); kv['lastday'] = str(int(time.time()) // 86400)
open(path('klik.properties'), 'w', encoding='utf8').write('\n'.join(f'{k}={v}' for k, v in kv.items()))
p = start(OLD, 12); shot('win_old_042'); check('0.4.2 закрывается сама', close(p))
old = dict(re.findall(r'^(\w+)=(.*)$', open(path('klik.properties'), encoding='utf8').read(), re.M)); was = [int(old.get(f'l{i}', 0)) for i in range(50)]
p = start(NEW, 12); shot('win_upgrade'); check('2.0 закрывается сама', close(p)); g = save()
check('уровни из 0.4.2 перенесены', g and all(a >= b for a, b in zip(g['levels'], was)) and sum(was) > 10000, (sum(was), g and sum(g['levels'])))
check('копия 0.4.2 отложена', os.path.exists(path('klik-0.4.2.properties')) and f"l0={was[0]}" in open(path('klik.properties'), encoding='utf8').read())

# ---------- выключение и порча
p = start(NEW, 8); a = save(); time.sleep(14); kill(); b = save(); check('прогресс цел после выключения', a and b and b['play'] > a['play'], (a and a['play'], b and b['play']))
p = start(NEW, 6); close(p); t = open(path('klik.sav'), 'rb').read(); open(path('klik.sav'), 'wb').write(t[:900])
p = start(NEW, 8); shot('win_restored'); close(p); g = save(); check('повреждённый файл заменён копией', g and sum(g['levels']) >= sum(was) and os.path.exists(path('klik.sav.broken')), g and sum(g['levels']))
t = open(path('klik.sav'), encoding='utf8').read().split('\n', 1)[1]; o = json.loads(t); q = json.loads(o['game']); q['ver'] = 3; o['game'] = json.dumps(q); body = json.dumps(o)
for n in ('klik.sav', 'klik.bak', 'klik.day'): open(path(n), 'w', encoding='utf8', newline='').write(f'KLIK2 {zlib.crc32(body.encode()):x}\n{body}')
p = start(NEW, 6); close(p); check('сохранение более новой версии отложено, а не стёрто', os.path.exists(path('klik.sav.newer')))

# ---------- сохранение с телефона и снимки
def scene(name, sav, sec=9, **kv):
    clear(); shutil.copy(f'{KLIK}/ci/saves/{sav}.sav', path('klik.sav')); prefs(lang=1, sound='false', **kv); p = start(NEW, sec); shot(name); return p
p = scene('win_phone_save', 'late'); a = save()
import ctypes.wintypes
if hasattr(ctypes, 'windll'):
    ps = subprocess.run(['powershell', '-Command', "Get-Process Klik | Sort-Object WS -Descending | Select-Object -First 1 | ForEach-Object { \"$($_.CPU) $($_.WorkingSet64)\" }"], capture_output=True, text=True).stdout.split()
    time.sleep(30)
    p2 = subprocess.run(['powershell', '-Command', "Get-Process Klik | Sort-Object WS -Descending | Select-Object -First 1 | ForEach-Object { \"$($_.CPU) $($_.WorkingSet64)\" }"], capture_output=True, text=True).stdout.split()
    if len(ps) == 2 and len(p2) == 2: f = lambda s: float(s.replace(',', '.')); print('процессор, % одного ядра:', round((f(p2[0]) - f(ps[0])) / 30 * 100, 1), 'память, МБ:', int(p2[1]) >> 20)
close(p); g = save(); check('сохранение с телефона открыто на компьютере', g and g['prestige'] == 7, g and g['prestige'])
close(scene('win_night', 'day', theme=1)); close(scene('win_95', 'day', theme=3)); close(scene('win_small', 'day', full='false', win_w=400, win_h=760)); close(scene('win_wide', 'late', dwin_w=1600, dwin_h=900))
clear(); p = start(NEW, 6); shot('win_first'); close(p)
json.dump(R, open(f'{OUT}/result.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
sys.exit(0 if all(v['ok'] for v in R.values()) else 1)
