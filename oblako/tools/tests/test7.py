import subprocess, time
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','srv.py']); time.sleep(1); errs=[]; res=[]
def ok(c,m): res.append(bool(c)); print(('ок: ' if c else 'НЕТ: ')+m)
try:
  with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':390,'height':780},device_scale_factor=2)
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8765/index.html?test=1'); pg.evaluate("localStorage.setItem('tg_demo','1')"); pg.reload(); pg.wait_for_selector('.fold',timeout=8000)
    ok(pg.evaluate("document.querySelectorAll('.pins').length")==0,'без закреплённых ряд не показывается')
    pg.evaluate("document.querySelector('[data-act=\"nav\"][data-t=\"chats\"]').click()"); pg.wait_for_selector('.cw')
    n=pg.evaluate("document.querySelectorAll('.pst').length"); ok(n==8,'у каждого чата есть звёздочка (%d)'%n)
    for i in range(3): pg.evaluate("i=>document.querySelectorAll('.pst')[i].click()",i+1)
    ok(pg.evaluate("document.querySelectorAll('.pinb').length")==3,'3 закреплённых — 3 значка сверху')
    ok(pg.evaluate("document.querySelectorAll('.pinb').length===document.querySelectorAll('.pinb .cav').length"),'значки — только аватарки')
    pg.screenshot(path='shots/n_pins_chats.png')
    for i in range(4,8): pg.evaluate("i=>document.querySelectorAll('.pst')[i].click()",i)
    ok(pg.evaluate("document.querySelectorAll('.pinb').length")==7,'закреплено 7 — ровно в ряд')
    pg.evaluate("document.querySelectorAll('.pst')[0].click()"); ok(pg.evaluate("document.querySelectorAll('.pinb').length")==7 and 'не больше 7' in pg.evaluate("document.querySelector('#toast').innerText"),'8-й закрепить нельзя, показано объяснение')
    w=pg.evaluate("(()=>{var r=document.querySelector('.pins').getBoundingClientRect();var l=[...document.querySelectorAll('.pinb')].pop().getBoundingClientRect();return [r.width,l.right]})()"); ok(w[1]<=w[0],'все 7 помещаются в экран')
    ids=pg.evaluate("window.__T.LS.get('tg_pins')"); 
    first=pg.evaluate("document.querySelector('.pinb').getAttribute('aria-label')")
    pg.evaluate("document.querySelector('.pinb').click()"); pg.wait_for_selector('.tbar h1',timeout=3000); pg.wait_for_timeout(400)
    ok(first in pg.inner_text('.tbar h1'),'нажатие на значок открывает файлы этого чата: '+first)
    ok(pg.evaluate("!!document.querySelector('.pst2.on')"),'в чате звёздочка нажата, можно открепить')
    pg.evaluate("document.querySelector('.pst2').click()"); pg.wait_for_timeout(300); ok(pg.evaluate("window.__T.LS.get('tg_pins')").count('"')==12,'открепление из чата работает')
    pg.reload(); pg.wait_for_selector('.fold',timeout=8000); pg.wait_for_timeout(500)
    ok(pg.evaluate("document.querySelectorAll('.pinb').length")==6,'закрепления сохраняются после перезапуска, ряд на главной')
    pg.screenshot(path='shots/n_pins_home.png')
    for th in ['b','c']:
        pg.evaluate("t=>{localStorage.setItem('tg_theme',t)}",th); pg.reload(); pg.wait_for_selector('#app *',timeout=8000); pg.wait_for_timeout(700)
        ok(pg.evaluate("document.querySelectorAll('.pinb').length")==6,'ряд есть и в теме '+th); pg.screenshot(path='shots/n_pins_%s.png'%th)
    b.close()
finally: srv.terminate()
print('ERRS',errs); print('ИТОГО',sum(res),'/',len(res))
