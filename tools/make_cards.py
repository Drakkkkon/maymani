#!/usr/bin/env python3
"""Цветные карточки версий для тех версий в js/data.js, у которых нет скриншотов.
Запуск из корня репозитория: python3 tools/make_cards.py [--sample]
Нужны: python3, playwright и Chrome (путь в CHROME). Карточка — иллюстрация по журналу версии, не снимок экрана.
Новые карточки добавляются в поле shots версии; уже существующие скриншоты не трогаются."""
import json, os, re, sys, html, zlib
from playwright.sync_api import sync_playwright

ROOT = os.getcwd()
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
CAP = 'Карточка версии (иллюстрация)'
PAL = {  # тёмный цвет, светлый цвет, акцент
 'money': ('#0B3D91', '#2671C5', '#8EC5FF'), 'ilife': ('#3D2C6B', '#8E7CC3', '#E2D9FF'),
 'polka': ('#4A2A12', '#B5651D', '#FFD29A'), 'topsecret': ('#14142B', '#3B3B7A', '#9FA0FF'),
 'oldbook': ('#3B2A1A', '#8B6B4A', '#F2DDB8'), 'cows': ('#1B5E20', '#43A047', '#E8F5E9'),
 'grabber': ('#7A2E00', '#E67E22', '#FFD9B0'), 'nakleyki': ('#6A0F3C', '#E91E63', '#FFC1DA'),
 'gorod': ('#0F2347', '#B8892B', '#FFE3A0'), 'limity': ('#00504F', '#00A6A6', '#A8F3F0'),
 'memy': ('#7A1F2B', '#F0605D', '#FFD1CF'), 'lenta': ('#7A3A00', '#F08A24', '#FFE0B8'),
 'novelly': ('#3A1A4F', '#7B4B94', '#E9D0F5'), 'anubis': ('#0E4A4A', '#C9A227', '#FFE9A0'),
 'podpiski': ('#1D4D2B', '#4A8F5C', '#CFF2D8'), 'ochistka': ('#004D47', '#1BB5A5', '#B2F5EC'),
 'oblako': ('#123A6B', '#4C9BE0', '#CFE8FF'), 'hub': ('#2E1A66', '#6750A4', '#D9CCFF'),
 'godot': ('#1B3A55', '#478CBF', '#CFE6FF'), 'terminalkvest': ('#06180F', '#19C37D', '#9BF5CF'),
 'allegro': ('#1A1405', '#B8922A', '#FFE49A')}
KIND = {'apk': 'Android', 'web': 'Сайт', 'exe': 'Windows', 'proj': 'Исходники'}

def slug(s):
    s = re.sub(r'[^0-9A-Za-z._-]+', '_', str(s)).strip('_')
    return s or 'x'

def cut(t, n=120):
    t = re.sub(r'\s+', ' ', str(t)).strip()
    if len(t) <= n: return t
    t = t[:n].rsplit(' ', 1)[0].rstrip(',;:—-.')
    return t + '…'

PAGE = '''<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}
body{width:1280px;height:720px;overflow:hidden;font-family:Inter,"Segoe UI",system-ui,sans-serif;color:#fff}
#c{position:relative;width:1280px;height:720px;overflow:hidden}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.14) 1.6px,transparent 1.8px);background-size:28px 28px}
.orb{position:absolute;border-radius:50%;filter:blur(2px)}
.left{position:absolute;left:56px;top:56px;width:540px;bottom:56px;display:flex;flex-direction:column;gap:20px}
.ic{width:112px;height:112px;border-radius:26px;background:rgba(255,255,255,.16);border:2px solid rgba(255,255,255,.35);display:flex;align-items:center;justify-content:center;box-shadow:0 12px 30px rgba(0,0,0,.28)}
.ic img{width:84px;height:84px;object-fit:contain;border-radius:16px}
h1{font-size:54px;line-height:1.08;font-weight:800;letter-spacing:-.5px;text-shadow:0 2px 12px rgba(0,0,0,.3)}
.ver{display:inline-flex;align-self:flex-start;align-items:baseline;gap:6px;padding:8px 24px 10px;border-radius:999px;font-size:44px;font-weight:800;box-shadow:0 8px 22px rgba(0,0,0,.25)}
.ver small{font-size:26px;font-weight:700}
.meta{display:flex;gap:12px;align-items:center;flex-wrap:wrap;font-size:22px;font-weight:600}
.chip{padding:5px 16px;border-radius:999px;background:rgba(0,0,0,.30);border:1.5px solid rgba(255,255,255,.38)}
.nm{font-size:25px;line-height:1.3;font-weight:500;opacity:.97;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.foot{margin-top:auto;font-size:16px;opacity:.78}
.win{position:absolute;left:640px;top:56px;width:584px;height:608px;border-radius:18px;background:rgba(10,12,20,.52);border:1.5px solid rgba(255,255,255,.28);box-shadow:0 24px 60px rgba(0,0,0,.4);overflow:hidden;display:flex;flex-direction:column}
.bar{height:48px;flex:none;display:flex;align-items:center;gap:12px;padding:0 16px;background:rgba(0,0,0,.28);font-size:17px;font-weight:600}
.bar img{width:22px;height:22px;border-radius:6px;object-fit:contain}
.bar .sp{flex:1}
.url{flex:1;height:30px;border-radius:15px;background:rgba(255,255,255,.14);display:flex;align-items:center;padding:0 14px;font-size:15px;font-weight:500}
.ctl{display:flex;gap:22px;font-size:16px;opacity:.9}
.body{flex:1;padding:22px 24px;display:flex;flex-direction:column;gap:12px;min-height:0}
.hd{font-size:23px;font-weight:800;margin-bottom:2px}
.row{display:flex;gap:14px;align-items:flex-start;padding:13px 16px;border-radius:12px;background:rgba(255,255,255,.10);font-size:21px;line-height:1.3}
.row i{flex:none;width:12px;height:12px;border-radius:50%;margin-top:8px}
.row span{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
</style><div id="c"></div>'''

JS = '''(d)=>{
 const c=document.getElementById('c');
 const [a,b,ac]=d.pal;
 c.style.background=`linear-gradient(135deg,${a} 0%,${a} 38%,${b} 130%)`;
 let o='';
 for(const [x,y,s,al] of d.orbs){o+=`<div class="orb" style="left:${x}px;top:${y}px;width:${s}px;height:${s}px;background:radial-gradient(circle at 35% 30%,${ac},transparent 70%);opacity:${al}"></div>`}
 const ctl=d.kind==='exe'?'<span class="ctl"><span>—</span><span>▢</span><span>✕</span></span>':'';
 const url=d.kind==='web'?`<span class="url">🔒 ${d.host}</span>`:`<span>${d.title}</span>`;
 const rows=d.items.map(t=>`<div class="row"><i style="background:${ac}"></i><span>${t}</span></div>`).join('');
 c.innerHTML=o+`<div class="dots"></div>
  <div class="left"><div class="ic"><img src="${d.icon}"></div><h1>${d.name}</h1>
  <div class="ver" style="background:${ac};color:${a}">${d.v}</div>
  <div class="meta"><span class="chip">${d.kindLabel}</span><span>${d.date}</span></div>
  ${d.vname?`<div class="nm">${d.vname}</div>`:''}
  <div class="foot">Иллюстрация к версии, не снимок экрана</div></div>
  <div class="win"><div class="bar"><img src="${d.icon}">${url}<span class="sp"></span>${ctl}</div>
  <div class="body"><div class="hd" style="color:${ac}">Что нового</div>${rows}</div></div>`;
}'''

def main():
    sample = '--sample' in sys.argv
    src = open('js/data.js', encoding='utf-8').read()
    i = src.index('window.HUB =') + len('window.HUB =')
    j = src.rindex('}')
    head, body, tail = src[:i], src[i:j + 1], src[j + 1:]
    d = json.loads(body)
    tmp = '/tmp/cardgen'; os.makedirs(tmp, exist_ok=True)
    open(tmp + '/c.html', 'w', encoding='utf-8').write(PAGE)
    jobs = []; used = set(os.listdir('shots'))
    for p in d['programs']:
        pid = p['id']; pal = PAL.get(pid, PAL['hub'])
        icon = os.path.abspath(p['icon'])
        for k, v in enumerate(p['versions']):
            if v.get('shots'): continue
            if sample and k > 0: continue
            name = 'card-%s-%s-%s.jpg' % (pid, v.get('kind', 'x'), slug(v.get('v', k)))
            n = 2
            while name in used:
                name = 'card-%s-%s-%s-%d.jpg' % (pid, v.get('kind', 'x'), slug(v.get('v', k)), n); n += 1
            used.add(name)
            h = zlib.crc32((pid + str(v.get("v")) + str(k)).encode())
            orbs = [[700 + (h % 400), -160 + (h // 7 % 120), 520, .55], [-180 + (h // 3 % 80), 430 + (h // 11 % 120), 460, .40], [380 + (h // 13 % 200), 520, 300, .25]]
            items = [html.escape(cut(t)) for t in (v.get('items') or [])[:4]] or [html.escape(cut(v.get('name') or 'Описание этой версии пока не записано'))]
            ver = v.get('v') or ''
            ver = ver if ver and ver != '—' else 'без номера'
            date = v.get('date') or ''
            if date:
                y, m, dd = date.split('-')
                mon = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'][int(m) - 1]
                date = '%d %s %s' % (int(dd), mon, y)
            vn = v.get('name') if (v.get('name') and v.get('v') and v.get('v') != '—') else ''
            jobs.append((v, name, {
                'pal': pal, 'orbs': orbs, 'icon': 'file://' + icon, 'name': html.escape(p['name']),
                'v': ('v' + ver) if ver[0].isdigit() else html.escape(ver), 'kind': v.get('kind', ''), 'kindLabel': KIND.get(v.get('kind', ''), 'Версия'),
                'date': date, 'vname': html.escape(cut(vn, 90)) if vn else '', 'items': items,
                'host': 'drakkkkon.github.io/' + html.escape(pid), 'title': html.escape(p['name'])}))
    print('карточек:', len(jobs))
    out = '/tmp/cardgen/sample' if sample else 'shots'
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=['--no-sandbox', '--allow-file-access-from-files'])
        pg = br.new_page(viewport={'width': 1280, 'height': 720})
        pg.goto('file://' + tmp + '/c.html')
        for v, name, data in jobs:
            pg.evaluate(JS, data)
            pg.wait_for_function("Array.from(document.images).every(i=>i.complete)")
            pg.screenshot(path=os.path.join(out, name), type='jpeg', quality=86)
            v.setdefault('shots', []).append({'src': 'shots/' + name, 'cap': CAP})
        br.close()
    if not sample:
        new = json.dumps(d, ensure_ascii=False, indent=1)
        open('js/data.js', 'w', encoding='utf-8').write(head + new + tail)
        print('data.js обновлён')

if __name__ == '__main__':
    main()
