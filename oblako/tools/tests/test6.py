import subprocess, time, json
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','srv.py']); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append((bool(c),m)); print(('ок: ' if c else 'НЕТ: ')+m)
MOCK="""
window.__calls=[]; window.__fed={}; window.__ended={}; window.__sec={}; window.__streams={};
window.Native={
 beginSave:()=>1, write:()=>{}, end:()=>'', where:()=>'Загрузки', open:()=>{}, bars:()=>{}, version:()=>'0.3.0',
 regStream:(t,s,m)=>{window.__streams[t]=[s,m]; window.__calls.push(['reg',t.length,s,m]);}, dropStream:(t)=>{window.__calls.push(['drop'])},
 feed:(id,b)=>{(window.__fed[id]=window.__fed[id]||[]).push(b); return 0;}, pending:()=>0, feedEnd:(id,ok)=>{window.__ended[id]=ok;},
 secGet:(k)=>window.__sec[k]||'', secSet:(k,v)=>{window.__sec[k]=v;window.__calls.push(['secSet',k])}, secDel:(k)=>{delete window.__sec[k]}, wipe:()=>{window.__calls.push(['wipe'])},
 secure:(on)=>{window.__calls.push(['secure',on])}, pinOn:()=>!!window.__pinon, pinToggle:()=>{window.__calls.push(['pinToggle'])}, pinChange:()=>{window.__calls.push(['pinChange'])},
 checkUpdate:()=>{}, installUpdate:()=>{}
};
"""
try:
  with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':390,'height':780},device_scale_factor=2); pg=ctx.new_page()
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.add_init_script(MOCK)
    # эмуляция Java-стороны: адрес /__s/<ключ> отдаёт то, что JS накормил через Native.feed
    import base64
    def handler(route,request):
        tok=request.url.split('/__s/')[1]; rg=request.headers.get('range'); size=int(pg.evaluate("t=>window.__streams[t][0]",tok)); start=0; end=size-1; part=False
        if rg:
            a,bb=rg[6:].split('-'); start=int(a or 0); end=min(end,int(bb)) if bb else end; part=True
        rid=pg.evaluate("()=>{window.__rid=(window.__rid||100)+1;return window.__rid}")
        pg.evaluate("a=>window.__sreq(a[0],a[1],a[2],a[3])",[tok,rid,start,end])
        for _ in range(100):
            if pg.evaluate("i=>i in window.__ended",rid): break
            time.sleep(0.05)
        data=b''.join(base64.b64decode(x) for x in pg.evaluate("i=>window.__fed[i]||[]",rid))
        h={'Content-Type':'image/svg+xml','Accept-Ranges':'bytes'}
        if part: h['Content-Range']='bytes %d-%d/%d'%(start,end,size)
        route.fulfill(status=206 if part else 200,headers=h,body=data)
    pg.route('**/__s/**',handler)
    pg.goto('http://127.0.0.1:8765/index.html?test=1'); pg.evaluate("localStorage.setItem('tg_demo','1')"); pg.reload(); pg.wait_for_selector('.fold, .brow, .bento',timeout=8000)
    # --- аватарки, архив, защита
    pg.evaluate("document.querySelector('[data-act=\"nav\"][data-t=\"chats\"]').click()"); pg.wait_for_selector('.row')
    txt=pg.inner_text('#app'); ok(pg.evaluate("document.querySelectorAll('.cav').length")>=6,'аватарки у чатов (заглушки с буквой)')
    ok('в архиве' in txt,'архивный чат помечен'); ok('защищён от сохранения' in txt,'чат с запретом сохранения помечен'); pg.screenshot(path='shots/n_chats.png')
    # --- обычный чат: фото через потоковую отдачу
    pg.evaluate("[...document.querySelectorAll('.row')].filter(r=>r.innerText.includes('Семья'))[0].click()"); pg.wait_for_selector('.tile, .brow, .row',timeout=5000); pg.wait_for_timeout(300)
    pg.evaluate("[...document.querySelectorAll('[data-act=\"ltype-set\"]')].filter(x=>x.dataset.t==='photo')[0].click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('[data-act=\"open\"]').click()"); pg.wait_for_selector('#vbody img',timeout=8000); pg.wait_for_timeout(1000)
    w=pg.evaluate("document.querySelector('#vbody img').naturalWidth"); ok(w>0,'фото показано через адрес потока (ширина %d)'%w)
    reg=pg.evaluate("window.__calls.filter(c=>c[0]==='reg')"); ok(len(reg)==1 and reg[0][1]==32,'ключ потока — 32 символа (128 бит)')
    # диапазон
    tok=pg.evaluate("Object.keys(window.__streams)[0]")
    got=pg.evaluate("async t=>{var r=await fetch('/__s/'+t,{headers:{Range:'bytes=5-20'}});var b=new Uint8Array(await r.arrayBuffer());return [r.status,r.headers.get('content-range'),Array.from(b)]}",tok)
    full=pg.evaluate("async t=>{var r=await fetch('/__s/'+t);return Array.from(new Uint8Array(await r.arrayBuffer())).slice(0,40)}",tok)
    ok(got[0]==206 and len(got[2])==16 and got[2]==full[5:21],'Range 5-20 отдаёт ровно 16 нужных байт (206)')
    # --- защищённый чат
    pg.evaluate("document.querySelector('[data-act=\"back\"]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('[data-act=\"back\"]').click()"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('[data-act=\"nav\"][data-t=\"chats\"]')&&document.querySelector('[data-act=\"nav\"][data-t=\"chats\"]').click()"); pg.wait_for_timeout(300)
    pg.evaluate("[...document.querySelectorAll('.row')].filter(r=>r.innerText.includes('Фото-архив'))[0].click()"); pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('[data-act=\"ltype-set\"]')].filter(x=>x.dataset.t==='photo')[0].click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('[data-act=\"open\"]').click()"); pg.wait_for_selector('.vwr',timeout=5000); pg.wait_for_timeout(500)
    ok(pg.evaluate("!!document.querySelector('.prot')") and not pg.evaluate("!!document.querySelector('[data-act=\"vsave\"]')") and not pg.evaluate("!!document.querySelector('[data-act=\"vopen\"]')"),'в защищённом чате кнопок «Скачать/Открыть» нет')
    ok(pg.evaluate("window.__calls.filter(c=>c[0]==='secure'&&c[1]===true).length")>=1,'при просмотре защищённого файла включена защита экрана (FLAG_SECURE)')
    pg.screenshot(path='shots/n_prot.png')
    pg.evaluate("document.querySelector('[data-act=\"back\"]').click()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("window.__calls.filter(c=>c[0]==='secure').slice(-1)[0][1]")==False,'после закрытия защита экрана снимается')
    # --- настройки безопасности
    pg.evaluate("S=window.__T.S; document.querySelector('[data-act=\"nav\"][data-t=\"settings\"]')?.click()")
    for _ in range(3):
        if pg.evaluate("!!document.querySelector('[data-act=\"pin\"]')"): break
        pg.evaluate("document.querySelector('[data-act=\"back\"]')?.click()"); pg.evaluate("document.querySelector('[data-act=\"nav\"][data-t=\"settings\"]')?.click()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("!!document.querySelector('[data-act=\"pin\"]')"),'в настройках есть «Код для входа (4 цифры)»')
    pg.evaluate("document.querySelector('[data-act=\"pin\"]').click()"); ok(pg.evaluate("window.__calls.some(c=>c[0]==='pinToggle')"),'нажатие вызывает системный экран кода')
    pg.evaluate("window.__pinon=true; window.__pin('on')"); pg.wait_for_timeout(300); ok('включён' in pg.inner_text('#app') and 'Сменить код' in pg.inner_text('#app'),'после включения показано «включён» и «Сменить код»')
    pg.screenshot(path='shots/n_settings.png')
    pg.evaluate("document.querySelector('[data-act=\"secure\"]').click()"); ok(pg.evaluate("window.__calls.filter(c=>c[0]==='secure').slice(-1)[0][1]")==True,'переключатель «Скрывать от скриншотов» включает защиту')
    # --- хранилище секретов
    r=pg.evaluate("""()=>{var L=window.__T.LS; localStorage.setItem('tg_session','OLD'); var a=L.get('tg_session',''); var moved=localStorage.getItem('tg_session'); L.set('tg_api_hash','HASH'); return [a,moved,window.__sec['tg_session'],window.__sec['tg_api_hash'],localStorage.getItem('tg_api_hash'),window.__sec['tg_session']&&1]}""")
    ok(r[0]=='OLD' and r[1] is None and r[2]=='OLD','старый ключ входа переносится из localStorage в защищённое хранилище и стирается')
    ok(r[3]=='HASH' and r[4] is None,'api_hash пишется только в защищённое хранилище')
    # --- Real.range с подставным клиентом
    out=pg.evaluate("""async()=>{
      var data=new Uint8Array(2700123); for(var i=0;i<data.length;i++) data[i]=(i*7+(i>>8))&255;
      var bad=[];
      window.GramJS={TelegramClient:function(){ this.connect=async()=>{}; this.checkAuthorization=async()=>true; this.getSender=async()=>({}); this.invokeWithSender=async(req)=>{ var off=Number(req.offset); if(off%4096||req.limit!==524288) throw new Error('bad align '+off); return {className:'upload.File',bytes:data.slice(off,off+req.limit)}; }; },
        Api:{upload:{GetFile:function(o){Object.assign(this,o)}}}, StringSession:function(){}, utils:{getFileInfo:()=>({dcId:2,location:{}})}, bigInt:function(n){return n}};
      var R=window.__T.Real(); await R.init(1,'x');
      var cases=[[0,-1],[0,99],[5,20],[524287,524289],[1048576,-1],[700000,1500000],[2700113,-1],[524288,1048575]];
      for(var c of cases){ var parts=[]; await R.range({media:{}},c[0],c[1],async function(u){parts.push(u.slice())}); var n=parts.reduce((a,p)=>a+p.length,0), all=new Uint8Array(n),o=0; parts.forEach(p=>{all.set(p,o);o+=p.length});
        var exp=data.subarray(c[0],c[1]>=0?c[1]+1:data.length); var same=exp.length===all.length; for(var i=0;same&&i<exp.length;i++) if(exp[i]!==all[i]) same=false; if(!same) bad.push(c.join('-')+' got '+n+' want '+exp.length); }
      // отмена посреди скачивания
      var cnt=0; await R.range({media:{}},0,-1,async function(){ cnt++; return false; });
      return {bad:bad,cancelChunks:cnt};
    }""")
    ok(not out['bad'] and out['cancelChunks']==1,'Real.range: все диапазоны байт в байт, отмена останавливает загрузку '+json.dumps(out))
    b.close()
finally:
    srv.terminate()
print('ERRS',errs)
print('ИТОГО', sum(1 for r in res if r[0]),'/',len(res))
