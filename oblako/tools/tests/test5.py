import subprocess, time, json, urllib.request
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','srv.py']); time.sleep(1)
errs=[]
try:
  with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':390,'height':780},device_scale_factor=2)
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
    def fresh():
        pg.goto('http://127.0.0.1:8765/td/../tv.html'.replace('/td/..','/td/tv.html')); 
    # tv.html lives in testdata -> served as /td/tv.html ; assets at root
    def go(): pg.goto('http://127.0.0.1:8765/td/tv.html'); pg.wait_for_function('window.Viewers')
    def fetchbuf(n): return pg.evaluate("n=>fetch('/td/'+n).then(r=>r.arrayBuffer()).then(b=>Array.from(new Uint8Array(b)))",n)
    # PDF by URL with ranges
    go(); r=pg.evaluate("async()=>{var h=await Viewers.pdf(document.getElementById('vb'),'/td/doc.pdf');window.__h=h;return h.pages}"); print('pdf pages',r)
    pg.wait_for_selector('.pdfp canvas',timeout=15000); pg.wait_for_timeout(800)
    nc=pg.evaluate("document.querySelectorAll('.pdfp canvas').length"); print('canvases rendered',nc,'of',r)
    pg.screenshot(path='shots/v_pdf.png')
    pg.evaluate("document.getElementById('vb').scrollTop=60000"); pg.wait_for_timeout(1500)
    nc2=pg.evaluate("document.querySelectorAll('.pdfp canvas').length"); print('after scroll canvases',nc2)
    pg.evaluate("__h.zoom(1)"); pg.wait_for_timeout(1200); print('zoom width', pg.evaluate("document.querySelector('.pdfw').style.width"))
    log=urllib.request.urlopen('http://127.0.0.1:8765/log').read().decode().split('\n'); pr=[l for l in log if 'doc.pdf' in l]; print('pdf requests',len(pr),pr[:4])
    # DOCX
    go(); pg.evaluate("async n=>{}",0)
    buf=fetchbuf('doc.docx'); pg.evaluate("async a=>{await Viewers.docx(document.getElementById('vb'),new Uint8Array(a).buffer)}",buf)
    t=pg.inner_text('#vb'); print('docx text:',repr(t[:80])); print('docx script tag?', pg.evaluate("!!document.querySelector('#vb script')"), 'table cells',pg.evaluate("document.querySelectorAll('#vb td').length")); pg.screenshot(path='shots/v_docx.png')
    # XLSX
    go(); buf=fetchbuf('book.xlsx'); pg.evaluate("async a=>{await Viewers.xlsx(document.getElementById('vb'),new Uint8Array(a).buffer)}",buf)
    print('xlsx:',pg.inner_text('#vb').replace('\n',' | ')[:120]); pg.click('.stabs button:nth-child(2)'); print('sheet2:',pg.inner_text('.sbody').replace('\n',' | ')[:100]); pg.screenshot(path='shots/v_xlsx.png')
    # CSV
    go(); txt=open('testdata/data.csv',encoding='utf-8').read(); pg.evaluate("t=>Viewers.csv(document.getElementById('vb'),t)",txt); print('csv:',pg.inner_text('#vb').replace('\n',' | ')[:100])
    # ZIP
    go(); buf=fetchbuf('a.zip'); pg.evaluate("a=>Viewers.zip(document.getElementById('vb'),new Uint8Array(a).buffer)",buf); print('zip:',pg.inner_text('#vb').replace('\n',' | ')[:200]); pg.screenshot(path='shots/v_zip.png')
    b.close()
finally:
    srv.terminate()
print('ERRS',errs)
