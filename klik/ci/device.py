#!/usr/bin/env python3
"""Проверка «Клика» на эмуляторе Android: замеры 0.4.2 и 2.0, обновление с сохранением прогресса, вылеты, снимки экрана.
Запуск: device.py phone|tablet старая.apk новая.apk папка_результата . Нужен эмулятор с adb root."""
import json, os, re, subprocess, sys, time, zlib
KIND, OLD, NEW, OUT = sys.argv[1:5]
PKG = 'kz.klik.game'; ACT = PKG + '/.MainActivity'; DATA = '/data/data/' + PKG
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs(OUT, exist_ok=True)
R = {'kind': KIND, 'checks': {}}; W, H, D = (720, 1440, 320) if KIND == 'phone' else (2560, 1600, 320)

def adb(*a, bin=False, t=120):
    p = subprocess.run(['adb', *a], capture_output=True, timeout=t)
    return p.stdout if bin else (p.stdout + p.stderr).decode('utf8', 'replace').strip()
def sh(c, t=120): return adb('shell', c, t=t)
def check(name, ok, info=''): R['checks'][name] = {'ok': bool(ok), 'info': str(info)[:400]}; print(('OK   ' if ok else 'FAIL ') + name, str(info)[:400], flush=True)
def shot(n): open(f'{OUT}/{n}.png', 'wb').write(adb('exec-out', 'screencap', '-p', bin=True))
def pid(): return sh('pidof ' + PKG).split(' ')[0]
def start(): return sh(f'am start -W -n {ACT}')
def stop(): sh('am force-stop ' + PKG)
def home(): sh('input keyevent 3'); time.sleep(2)
def put(local, remote):
    uid = sh(f'stat -c %u {DATA}'); adb('push', local, '/data/local/tmp/f')
    sh(f'mkdir -p {os.path.dirname(remote)}; cp /data/local/tmp/f {remote}; chown -R {uid}:{uid} {os.path.dirname(remote)}; chmod 660 {remote}; restorecon -R {DATA}')
def pull(name):
    b = adb('exec-out', 'cat', f'{DATA}/files/{name}', bin=True).decode('utf8', 'replace')
    if not b.startswith('KLIK2 '): return None
    head, body = b.split('\n', 1)
    return json.loads(json.loads(body)['game']) if int(head[6:], 16) == zlib.crc32(body.encode()) else None
def ticks():
    p = pid(); s = sh(f'cat /proc/{p}/stat').rsplit(')', 1)[1].split(); return int(s[11]) + int(s[12])
def pss():
    m = re.search(r'TOTAL(?: PSS:)?\s+(\d+)', sh('dumpsys meminfo ' + PKG)); return int(m.group(1)) if m else 0
def frames(): m = re.search(r'Total frames rendered: (\d+)', sh('dumpsys gfxinfo ' + PKG)); return int(m.group(1)) if m else 0
def cpu(sec):
    f0 = frames(); a = ticks(); t0 = time.time(); time.sleep(sec); b = ticks(); dt = time.time() - t0
    return round((b - a) / dt, 2), round((frames() - f0) / dt, 1)       # % одного ядра (100 тиков в секунду), кадров в секунду
def cold(n=7):
    v = []
    for _ in range(n):
        stop(); time.sleep(1.5); m = re.search(r'TotalTime: (\d+)', start()); v.append(int(m.group(1)) if m else -1); time.sleep(2)
    return sorted(v)[len(v) // 2], v
def measure(tag, idle=60):
    c, all_ = cold(); time.sleep(8)
    r = {'cold_ms': c, 'cold_all': all_, 'pss_kb': pss()}; r['cpu_pct'], r['fps'] = cpu(idle)
    r['pss_after_kb'] = pss(); R[tag] = r; print(tag, r, flush=True)
def tapped(tag, n=60):                                                   # касания заголовка: ничего не нажимают, но раньше множили перерисовки
    sh(f'i=0; while [ $i -lt {n} ]; do input tap {W // 2} {int(H * 0.02)}; i=$((i+1)); done', t=600); time.sleep(5)
    R[tag + '_tapped'] = dict(zip(('cpu_pct', 'fps'), cpu(40))); print(tag + '_tapped', R[tag + '_tapped'], flush=True)
def crashes(): return [l for l in adb('logcat', '-d', '-s', 'AndroidRuntime:E', 'ActivityManager:E').split('\n') if 'Process: ' + PKG in l or 'ANR in ' + PKG in l]
def monkey(seed):
    # Без закрепления экрана касания открывают шторку и переключают Android на гостя, а клавиатура эмулятора Android 8 падает сама.
    for k in ('com.android.inputmethod.latin', 'com.google.android.inputmethod.latin'): sh('pm disable-user --user 0 ' + k)
    m = re.search(r'taskId=(\d+): ' + PKG, sh('am stack list'));
    if m: print(sh('am task lock ' + m.group(1)))
    out = sh(f'monkey -s {seed} -p {PKG} --pct-touch 82 --pct-motion 18 --pct-syskeys 0 --pct-appswitch 0 --throttle 40 --ignore-security-exceptions 6000', t=900)
    sh('am task lock stop'); return out

def tap(x, y):                                                           # логические координаты телефона: ширина 360
    s = W / 360; sh(f'input tap {int(x * s)} {int(y * s)}'); time.sleep(0.9)
def ui():
    sh('rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null'); return adb('exec-out', 'cat', '/data/local/tmp/ui.xml', bin=True).decode('utf8', 'replace')
def press(rx, xml=None, wait=1.2):                                       # нажать элемент по тексту или описанию, как это делает TalkBack
    m = re.search(r'<node[^>]*(?:text|content-desc)="(?:' + rx + r')"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml or ui())
    if not m: return False
    x = list(map(int, m.groups())); sh(f'input tap {(x[0] + x[2]) // 2} {(x[1] + x[3]) // 2}'); time.sleep(wait); return True
def craft(src, **kv):                                                    # сохранение с изменёнными полями
    b = open(f'{HERE}/saves/{src}.sav', encoding='utf8').read().split('\n', 1)[1]; o = json.loads(b); g = json.loads(o['game']); g.update(kv); o['game'] = json.dumps(g, ensure_ascii=False)
    b = json.dumps(o, ensure_ascii=False); f = '/tmp/craft.sav'; open(f, 'w', encoding='utf8').write(f'KLIK2 {zlib.crc32(b.encode()):x}\n{b}'); return f
def nav(i): L = H / (W / 360); tap(12 + (i % 7) * 48 + 24, L - 94 + 3 + (i // 7) * 40 + 20)

adb('wait-for-device'); adb('root'); time.sleep(4); adb('wait-for-device')
print(sh('wm size; wm density')); sh(f'wm density {D}; settings put global window_animation_scale 1; settings put system accelerometer_rotation 0; settings put system user_rotation 0')
sh('settings put global package_verifier_enable 0; settings put secure immersive_mode_confirmations confirmed; setprop persist.sys.timezone Asia/Almaty')
R['device'] = {k: sh('getprop ' + p) for k, p in {'android': 'ro.build.version.release', 'api': 'ro.build.version.sdk', 'abi': 'ro.product.cpu.abi'}.items()}
R['device'].update(size=f'{W}x{H}', dpi=D, ram_mb=int(re.search(r'\d+', sh('grep MemTotal /proc/meminfo')).group()) // 1024); print(R['device'])

if len(sys.argv) > 5 and sys.argv[5] == 'monkey':                         # только случайные касания: несколько наборов, со звуком, со следами зависаний
    print(adb('install', '-r', NEW)); start(); time.sleep(4); stop(); put(f'{HERE}/saves/late.sav', DATA + '/files/klik.sav')
    for seed in (1798158475090, 1, 2, 3, 4, 5):
        start(); time.sleep(3); adb('logcat', '-c'); sh('rm -rf /data/anr/*')
        mk = monkey(seed)
        c = crashes(); ok = 'Events injected: 6000' in mk and not c; check(f'случайные касания, набор {seed}', ok, c[:2])
        if not ok:
            open(f'{OUT}/monkey_{seed}.txt', 'w').write(mk); open(f'{OUT}/log_{seed}.txt', 'w').write(adb('logcat', '-d')); shot(f'monkey_{seed}')
            tr = sh('cat /data/anr/* '); open(f'{OUT}/anr_{seed}.txt', 'w').write(tr)
            i = tr.find('"main" prio'); print(tr[i:i + 3500], flush=True); stop(); sh('input keyevent 4')
    json.dump(R, open(f'{OUT}/result.json', 'w'), ensure_ascii=False, indent=1); sys.exit(0 if all(v['ok'] for v in R['checks'].values()) else 1)

# ---------- 0.4.2: замеры и прогресс, накопленный этой версией
print(adb('install', '-r', '-g', OLD)); start(); time.sleep(4); stop()
old = '/tmp/klik_old.xml'; src = open(f'{HERE}/../app/src/test/resources/klik042_month.xml', encoding='utf8').read()
def fresh():   # подарок дня уже забран, игра закрыта только что: окна не мешают замерам
    now = int(sh('date +%s')); x = re.sub(r'(name="lastday" value=")-?\d+', rf'\g<1>{(now + 5 * 3600) // 86400}', src); open(old, 'w', encoding='utf8').write(re.sub(r'(name="time" value=")\d+', rf'\g<1>{now * 1000}', x))
    put(old, DATA + '/shared_prefs/klik.xml')
fresh()
R['apk_old'] = os.path.getsize(OLD); R['apk_new'] = os.path.getsize(NEW)
start(); time.sleep(4); shot('old_042')
measure('old'); shot('old_measured'); tapped('old')
stop(); fresh()

# ---------- обновление поверх
adb('logcat', '-c')
out = adb('install', '-r', NEW); check('2.0 ставится поверх 0.4.2', 'Success' in out, out)
start(); time.sleep(4); shot('upgrade_first'); home(); g = pull('klik.sav')
xml = open(old, encoding='utf8').read(); was = [int(re.search(rf'name="l{i}" value="(\d+)"', xml).group(1)) for i in range(50)]
check('уровни из 0.4.2 перенесены', g and all(a >= b for a, b in zip(g['levels'], was)) and g['relics'] == 5 and g['gems'][0] == 7, g and sum(g['levels']))
check('старое сохранение не тронуто', 'name="l0"' in sh(f'cat {DATA}/shared_prefs/klik.xml'))
stop(); start(); time.sleep(3)
measure('new'); shot('new_measured'); tapped('new')
def pref(cmd): stop(); sh(f"cd {DATA}/shared_prefs; u=$(stat -c %u .); sed -i '{cmd}' klik.xml; chown $u:$u klik.xml; restorecon klik.xml")
pref('s#</map>#<boolean name="anim" value="false" /></map>#'); measure('new_eco'); pref('s#<boolean name="anim" value="false" />##')

# ---------- вылет, порча файла, часы
start(); time.sleep(3); before = pull('klik.sav'); time.sleep(12); sh(f'kill -9 {pid()}'); time.sleep(2); after = pull('klik.sav')
check('прогресс цел после вылета', after and after['bought'] >= before['bought'] and after['play'] > before['play'], f"{before['play']} -> {after and after['play']} c")
start(); time.sleep(3); home(); stop()
sh(f'head -c 900 {DATA}/files/klik.sav > /data/local/tmp/cut; cat /data/local/tmp/cut > {DATA}/files/klik.sav'); start(); time.sleep(4); shot('restored'); home(); g = pull('klik.sav')
check('повреждённый файл заменён копией', g and sum(g['levels']) >= sum(was), g and sum(g['levels']))
stop(); start(); time.sleep(3); home(); h0 = pull('klik.sav')['hist']; time.sleep(90); start(); time.sleep(4); home(); h1 = pull('klik.sav')['hist']
inc = h1['max']; got = (h1['earned'] - h0['earned']) / inc
check('полторы минуты отсутствия дают доход', 20 < got < 120, f'{got:.0f} секунд дохода')
sh('settings put global auto_time 0'); now = int(sh('date +%s')); sh(f'date @{now + 7 * 86400}'); start(); time.sleep(4); home(); h2 = pull('klik.sav')['hist']
got = (h2['earned'] - h1['earned']) / h2['max']; check('часы вперёд на неделю не дают дохода', got < 30, f'{got:.0f} секунд дохода')
sh(f'date @{now + 30}')

# ---------- снимки
def scene(save, lang, theme=0):
    stop(); sh(f'rm -f {DATA}/files/*'); put(save if save.startswith('/') else f'{HERE}/saves/{save}.sav', DATA + '/files/klik.sav')
    open('/tmp/p.xml', 'w').write(f"<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map><int name=\"lang\" value=\"{lang}\" /><int name=\"theme\" value=\"{theme}\" /><boolean name=\"sound\" value=\"false\" /></map>")
    put('/tmp/p.xml', DATA + '/shared_prefs/klik.xml'); start(); time.sleep(4)
for lang, l in ((1, 'ru'), (2, 'en')):
    if KIND == 'phone':
        scene('early', lang); shot(f'{l}_1_early')
        nav(6); time.sleep(3); shot(f'{l}_2_perks'); tap(180, H / (W / 360) - 94 - 6 - 13); time.sleep(1); shot(f'{l}_3_guest')
        scene('late', lang); nav(3); time.sleep(3.5); shot(f'{l}_4_late'); nav(12); shot(f'{l}_5_world'); nav(13); shot(f'{l}_6_stats'); nav(10); shot(f'{l}_7_prestige')
        tap(332, 21); shot(f'{l}_8_settings')
        scene('day', lang, 1); nav(2); time.sleep(3); shot(f'{l}_9_dark')
    else:
        scene('day', lang); time.sleep(3); shot(f'{l}_tab_landscape')
        sh('settings put system user_rotation 1'); time.sleep(5); shot(f'{l}_tab_portrait'); sh('settings put system user_rotation 0'); time.sleep(4)
if KIND == 'phone':
    stop(); sh(f'rm -rf {DATA}/files/* {DATA}/shared_prefs/*'); start(); time.sleep(4); shot('first_run')

# ---------- перенос прогресса кодом и файлом
if KIND == 'phone':
    scene('late', 1); tap(332, 21)
    for _ in range(6): sh('input swipe 360 1200 360 200 250')
    time.sleep(1); shot('ru_10_saving')
    tap(73, 369); tap(180, 369); time.sleep(1.5); shot('ru_11_import')
    m = press('ЗАГРУЗИТЬ|Загрузить', wait=2)
    home(); g = pull('klik.sav'); check('код скопирован и принят обратно', m and g and g['prestige'] == 7, m and g['prestige'])
    scene('late', 1); tap(332, 21)
    for _ in range(6): sh('input swipe 360 1200 360 200 250')
    tap(100, 321); time.sleep(4); f = sh('dumpsys window windows | grep mCurrentFocus'); shot('ru_12_file'); check('сохранение в файл открывает системное окно', 'documentsui' in f, f); sh('input keyevent 4'); time.sleep(1); sh('input keyevent 4')

    # ---------- файл: сохранить системным окном, изменить прогресс, открыть обратно
    scene('late', 1); tap(332, 21)
    for _ in range(6): sh('input swipe 360 1200 360 200 250')
    tap(100, 321); time.sleep(4); ok = press('SAVE|Save|СОХРАНИТЬ|Сохранить', wait=3); home(); f = sh('ls /sdcard/Download/*.klik'); check('файл сохранён', ok and '.klik' in f and 'No such' not in f, f)
    def open_file(pic):
        tap(332, 21)
        for _ in range(6): sh('input swipe 360 1200 360 200 250')
        tap(261, 321); time.sleep(4); x = ui()
        if not re.search(r'klik-\d{4}', x): press('Show roots|Показать корневые папки', x); press('Downloads|Загрузки|Скачанные файлы', wait=2); x = ui()
        ok = press(r'klik-\d{4}[^"]*', x, 3); shot(pic); ok = ok and press('ЗАГРУЗИТЬ|Загрузить', wait=2); home(); return ok, pull('klik.sav')
    scene('early', 1); ok, g = open_file('ru_13_open_file')
    check('файл открыт обратно', ok and g and g['prestige'] == 7, g and g['prestige']); check('прежний прогресс остался в копии', (pull('klik.alt') or {}).get('prestige') == 0)

    # ---------- смена подписи без передачи ключа: удаление, чистая установка, прогресс из файла
    adb('uninstall', PKG); a = adb('install', '-r', NEW); put('/tmp/p.xml', DATA + '/shared_prefs/klik.xml'); start(); time.sleep(4); hello = press('Играть|ИГРАТЬ'); clean = 'Success' in a and hello
    ok, g = open_file('ru_21_after_reinstall'); check('прогресс возвращён из файла после удаления игры', clean and ok and g and g['prestige'] == 7, (hello, ok, g and g['prestige']))

    # ---------- престиж касаниями
    scene(craft('late', levels=[500] * 50, trial=-1, prestige=2), 1); nav(10); time.sleep(1); shot('ru_14_prestige_ready')
    tap(180, H / (W / 360) - 94 - 34 - 26 - 6); time.sleep(1.5); ok = press('ПОЛУЧИТЬ|Получить', wait=3); shot('ru_15_prestige_done'); home(); g = pull('klik.sav')
    check('престиж получен касаниями', ok and g and g['prestige'] == 3 and sum(g['levels']) < 3000 and g['prep'], g and (g['prestige'], sum(g['levels'])))

    # ---------- перк через окно выбора и гость
    scene(craft('early', perkPick=[0] * 8, guest=-1), 1); nav(6); time.sleep(1); tap(180, 150); time.sleep(1); shot('ru_16_perk_ask'); x = ui(); ok = press('Выбрать: Цены[^"]*', x, 1.5); home(); g = pull('klik.sav')
    check('программа чтения с экрана видит кнопки', 'content-desc="Закрыть"' in x and 'Выберите один вариант' in x, re.findall('content-desc="([^"]+)"', x)); check('перк выбран через доступность', ok and g and g['perkPick'][0] == 2, g and g['perkPick'])
    scene('early', 1); x = ui(); shot('ru_17_access'); open(f'{OUT}/access.xml', 'w').write(x)
    check('главный экран описан для программ чтения', 'Настройки' in x and 'Деньги' in x and 'Купить уровней' in x and x.count('class="android.widget.Button"') >= 18, x.count('class="android.widget.Button"'))

    # ---------- крупный текст системы
    stop(); sh('settings put system font_scale 1.3'); scene('day', 1); shot('ru_18_large_text'); nav(6); time.sleep(1); shot('ru_19_large_perks'); sh('settings put system font_scale 1.0')

    # ---------- перезагрузка: доход за время отсутствия и часы
    scene('day', 1); time.sleep(5); home(); h1 = pull('klik.sav')['hist']; time.sleep(1); adb('reboot'); time.sleep(20); adb('wait-for-device', t=300)
    for _ in range(90):
        if sh('getprop sys.boot_completed') == '1': break
        time.sleep(2)
    adb('root'); time.sleep(4); adb('wait-for-device'); time.sleep(15); sh('input keyevent 82'); time.sleep(45)
    start(); time.sleep(5); shot('ru_20_after_reboot'); home(); h2 = pull('klik.sav')['hist']; got = (h2['earned'] - h1['earned']) / h2['max']
    check('доход после перезагрузки', got > 25, f'{got:.0f} секунд дохода')

# ---------- обновление с beta1
if os.path.exists('beta1.apk'):
    adb('uninstall', PKG); a = adb('install', '-r', 'beta1.apk'); start(); time.sleep(4); stop(); put(f'{HERE}/saves/day.sav', DATA + '/files/klik.sav'); start(); time.sleep(8); home(); a = pull('klik.sav'); stop()
    out = adb('install', '-r', NEW); start(); time.sleep(5); shot('from_beta1'); home(); b = pull('klik.sav')
    check('прогресс beta1 перенесён', 'Success' in out and a and b and all(y >= x for x, y in zip(a['levels'], b['levels'])) and a['prestige'] == b['prestige'] and a['gems'] == b['gems'] and 'furLeft' in b, a and b and (sum(a['levels']), sum(b['levels'])))

# ---------- долгий сеанс и случайные нажатия
scene('day', 1); time.sleep(20); m1 = pss()
mk = monkey(77)
check('6000 случайных касаний без падений', 'Events injected: 6000' in mk, mk[-300:]); start(); time.sleep(20); m2 = pss()
if KIND == 'phone': time.sleep(420)
m3 = pss(); R['memory_long'] = [m1, m2, m3]; check('память не растёт', m3 < m1 * 1.35 + 8000, R['memory_long'])
R['frames'] = re.findall(r'(Janky frames: .*|90th percentile: .*|99th percentile: .*)', sh('dumpsys gfxinfo ' + PKG))[:3]
c = crashes(); check('в журнале нет падений и зависаний', not c, c[:5])
json.dump(R, open(f'{OUT}/result.json', 'w'), ensure_ascii=False, indent=1)
sys.exit(0 if all(v['ok'] for v in R['checks'].values()) else 1)
