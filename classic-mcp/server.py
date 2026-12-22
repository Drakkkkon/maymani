"""Local Classic Studio server: MCP over Streamable HTTP, build queue and the owner's control panel. Listens on 127.0.0.1 only.
The AI side (/mcp, bearer token per client) and the owner side (panel, another port and another key) never share a credential."""
import argparse,collections,hashlib,hmac,json,os,re,secrets,sys,threading,time,uuid,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
HERE=Path(__file__).absolute().parent
sys.path.insert(0,str(HERE))
import classic_mcp as M
from classic_mcp import Bridge,Denied,Conflict,FINAL,ID,VERSION,active_lease,atomic_json,chain,digest,file_lock,gate_status,job_list,job_read,job_update,plain,put,read
import builder,preflight
from lpac_native import Container,NativeError,recover

BODY=2<<20
class Clients:
    """Only SHA-256 of tokens is stored; a token is shown once."""
    def __init__(self,root):self.path=root.parent/".mcp-clients.json";self.lock=threading.Lock();self.seen={}
    def load(self):
        if not self.path.exists():return {}
        v=json.loads(read(self.path,65536))
        if not isinstance(v,dict):raise Denied("Список клиентов повреждён")
        return v
    def add(self,name):
        name="".join(c for c in str(name) if c.isprintable()).strip()[:40]
        if not name:raise ValueError("Укажите название клиента")
        with self.lock:
            v=self.load()
            if len(v)>=16:raise Denied("Не больше 16 клиентов")
            cid=uuid.uuid4().hex[:12];token="csm_"+secrets.token_urlsafe(32);v[cid]={"name":name,"hash":digest(token.encode()),"created":time.time()};atomic_json(self.path,v)
        return {"id":cid,"name":name,"token":token}
    def revoke(self,cid):
        with self.lock:
            v=self.load()
            if cid not in v:raise Denied("Клиент не найден")
            del v[cid];atomic_json(self.path,v)
    def auth(self,header):
        if not header or not header.startswith("Bearer "):return None
        h=digest(header[7:].strip().encode("utf8","replace"));found=None
        for cid,c in self.load().items():
            if hmac.compare_digest(h,c["hash"]):found=(cid,c["name"])
        return found
    def touch(self,cid,info=None):
        with self.lock:
            s=self.seen.setdefault(cid,{"requests":0});s["requests"]+=1;s["last"]=time.time()
            if info:s["app"]=str(info)[:60]
    def view(self):
        now=time.time();return [{"id":k,"name":c["name"],"created":c["created"],**self.seen.get(k,{}),"connected":now-self.seen.get(k,{}).get("last",0)<300} for k,c in self.load().items()]

class Worker(threading.Thread):
    """Runs one build at a time. The clock, the permission and the verdict are here, not at the AI."""
    def __init__(self,root,toolchain,windows,sandbox=None):
        super().__init__(daemon=True);self.root=root;self.toolchain=toolchain;self.windows=windows;self.id=uuid.uuid4().hex;self.halt=threading.Event();self.current=None;self.lease=active_lease(root);self.sandbox=sandbox or self.build_in_sandbox;self.error=""
    def beat(self):
        while not self.halt.is_set():
            try:atomic_json(M.worker_path(self.root),{"worker":self.id,"beat":time.time(),"job":self.current})
            except OSError:pass
            self.halt.wait(4)
    def bridge(self):return Bridge(self.root,lambda _:(_ for _ in ()).throw(Denied("Нет подтверждения")),"worker")
    def run(self):
        b=self.bridge()
        for key in b.allowed(): # A previous server died: say so instead of pretending to continue.
            try:
                for f,r,s in job_list(b,key):
                    if s["state"] not in FINAL and s["state"]!="queued":job_update(f,state="interrupted",reason="Сервер был остановлен во время сборки",finished=time.time())
            except (OSError,Denied):continue
        threading.Thread(target=self.beat,daemon=True).start()
        while not self.halt.is_set():
            try:
                self.watch_session()
                for key in b.allowed():
                    for f,r,s in job_list(b,key):
                        if s["state"]=="queued" and not self.halt.is_set():self.one(b,key,f,r)
                self.error=""
            except Exception as e:self.error=type(e).__name__
            self.halt.wait(.7)
        try:plain(M.worker_path(self.root)).unlink()
        except OSError:pass
    def watch_session(self):
        now=active_lease(self.root);old=self.lease
        if old and (not now or now["id"]!=old["id"]):
            b=self.bridge();folder=M.directory(M.build_root(b,old["project"])/"reports");f=folder/(time.strftime("%Y%m%d-%H%M%S",time.localtime(old["start"]))+"-"+old["id"][:8]+".md")
            if not f.exists():put(f,M.session_report(b,old["project"],old["id"]).encode("utf8"))
        self.lease=now
    def one(self,b,key,f,r):
        self.current=r["job"];start=time.monotonic();log=[]
        def alive():
            l=active_lease(self.root);return bool(l and l["id"]==r["lease"] and l["project"]==key and "build" in l["ops"])
        def stop():
            if self.halt.is_set():return "interrupted"
            if (f/"cancel").exists():return "cancelled"
            if not alive():return "expired" if M.lease_path(self.root).exists() else "cancelled" # the owner removes the file, time does not
            if time.monotonic()-start>min(r.get("max_seconds",600),M.JOB_SECONDS):return "failed"
        def say(state,stage,progress):
            job_update(f,state=state,stage=stage,progress=progress);log.append(time.strftime("%H:%M:%S ")+stage)
        try:
            why=stop()
            if why:job_update(f,state=why,finished=time.time());return
            job_update(f,state="running",stage="starting",progress=5,started=time.time());g=gate_status(self.root)
            if g["state"]!="passed":raise builder.BuildError("security_gate_"+g["state"])
            source=read(f/"app.c")
            if digest(source)!=r["sha256"]:raise builder.BuildError("snapshot_changed")
            res=self.sandbox(b,key,source,self.meta(b,key),stop,say,log)
            why=stop()
            if why:job_update(f,state=why,finished=time.time());return
            put(f/(key+".ipa"),res["ipa"])
            job_update(f,state="completed",stage="done",progress=100,ipa_sha256=res["sha256"],ipa_size=len(res["ipa"]),warnings=res["warnings"],finished=time.time());log.append("IPA SHA-256 "+res["sha256"])
        except builder.BuildError as e:
            why=stop() if e.kind!="compiler_timeout" else None
            if why and why!="failed":job_update(f,state=why,finished=time.time())
            else:job_update(f,state="failed",reason="Превышено время сборки" if why=="failed" else e.kind,errors=e.errors,finished=time.time())
            log.append("Ошибка: "+e.kind)
        except NativeError as e:job_update(f,state="failed",reason="sandbox_"+e.stage,errors=[{"kind":"sandbox","code":e.code}],finished=time.time());log.append("Песочница: %s, код %s"%(e.stage,e.code))
        except Exception as e:job_update(f,state="failed",reason="internal_"+type(e).__name__,finished=time.time());log.append("Внутренняя ошибка: "+type(e).__name__)
        finally:
            self.current=None
            try:put(f/"log.txt",("\n".join(log)+"\n").encode("utf8"))
            except OSError:pass
    def meta(self,b,key):
        v=json.loads(read(b.project(key)/"project.json",8192));name=v.get("name")
        name="".join(c for c in name if c.isprintable())[:40] if isinstance(name,str) and name.strip() else key
        return {"bundle_id":v["id"],"name":name,"short_name":"PhotoPost" if key=="photopost" else key,"landscape":v.get("type")!="canvas"}
    def build_in_sandbox(self,b,key,source,meta,stop,say,log):
        base=M.build_root(b,key)
        with file_lock(base/"sandbox-0511.lock"):
            recover(base,self.toolchain,self.windows);preflight.toolchain_check(self.toolchain)
            with Container(base,self.toolchain,self.windows) as c:
                c.cancel=lambda:bool(stop())
                # The isolation is proved again in the very container that will receive the compiler.
                say("testing","sandbox_check",15);rep=preflight.Report();preflight.security(c,rep)
                if stop():raise builder.BuildError("cancelled")
                bad=[t["name"] for t in rep.tests if t["status"]!="PASS"]
                if bad:
                    try:plain(M.gate_path(self.root)).unlink()
                    except OSError:pass
                    raise builder.BuildError("sandbox_check_failed",[{"kind":"security","message":n} for n in bad])
                log.append("Песочница проверена: %d проверок"%len(rep.tests))
                def logged(name,r,data):log.append("zig %s: код %s, %.1f с"%(name,r["exit_code"],r["seconds"]));log.extend(builder.clean(x) for x in data[:20000].decode("utf8","replace").splitlines()[:80])
                write,run,output=preflight.compiler(c,log=logged);steps={"compiling":45,"assembling":65,"linking":75,"packaging":85,"verifying":92}
                res=builder.build(source,meta,c.toolchain/"include",write,run,output,lambda s:say("testing" if s=="verifying" else "compiling",s,steps[s]))
            if c.warning:log.append("Внимание: остались следы запуска, они будут убраны при следующем")
            return res

class Base(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1";timeout=60;server_version="ClassicStudio";sys_version=""
    def log_message(self,*a):pass
    def reply(self,code,obj=None,kind="application/json; charset=utf-8",**h):
        b=b"" if obj is None else obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode("utf8")
        self.send_response(code)
        if b:self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
        for k,v in h.items():self.send_header(k.replace("_","-"),v)
        if code>=400:self.send_header("Connection","close");self.close_connection=True
        self.end_headers()
        if b and self.command!="HEAD":self.wfile.write(b)
    def host_ok(self,extra=()):
        h=(self.headers.get("Host") or "").lower();p=":%d"%self.server.server_address[1];return h in ("127.0.0.1"+p,"localhost"+p) or h.split(":")[0] in extra
    def body(self):
        n=self.headers.get("Content-Length","")
        if self.headers.get("Transfer-Encoding") or not n.isdigit() or int(n)>BODY:return None
        return self.rfile.read(int(n))

class Mcp(Base):
    def err(self,http,code,msg,rid=None):self.reply(http,{"jsonrpc":"2.0","id":rid,"error":{"code":code,"message":msg}})
    def do_GET(self):self.reply(405 if self.path.split("?")[0]=="/mcp" else 404,None,Allow="POST")
    do_DELETE=do_PUT=do_HEAD=do_OPTIONS=do_GET
    def do_POST(self):
        app=self.server.app
        if self.path!="/mcp":return self.reply(404)
        if not self.host_ok(app.hosts):return self.err(403,-32600,"Host is not allowed")
        o=self.headers.get("Origin")
        if o is not None and o not in app.origins:return self.err(403,-32600,"Origin is not allowed")
        who=app.clients.auth(self.headers.get("Authorization"))
        if not who:time.sleep(.3);return self.reply(401,{"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Unauthorized"}},WWW_Authenticate="Bearer")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()!="application/json":return self.err(415,-32600,"application/json expected")
        raw=self.body()
        if raw is None:return self.err(413,-32600,"Body is too large or has no length")
        try:q=json.loads(raw)
        except ValueError:return self.err(400,-32700,"Parse error")
        if not isinstance(q,dict) or q.get("jsonrpc")!="2.0" or not isinstance(q.get("method"),str):return self.err(400,-32600,"One JSON-RPC request expected")
        rid=q.get("id");params=q.get("params") if isinstance(q.get("params"),dict) else {};meta=params.get("_meta") if isinstance(params.get("_meta"),dict) else {}
        hv=self.headers.get("MCP-Protocol-Version");bv=meta.get(M.META+"protocolVersion")
        if "id" in q and (bv is not None or hv==M.MODERN):
            name=self.headers.get("Mcp-Name");m=re.fullmatch(r"=\?base64\?(.*)\?=",name or "")
            if m:
                import base64
                try:name=base64.b64decode(m[1],validate=True).decode("utf8")
                except ValueError:return self.err(400,-32020,"Header mismatch: Mcp-Name",rid)
            if hv!=bv:return self.err(400,-32020,"Header mismatch: MCP-Protocol-Version",rid)
            if self.headers.get("Mcp-Method")!=q["method"]:return self.err(400,-32020,"Header mismatch: Mcp-Method",rid)
            if q["method"]=="tools/call" and name!=params.get("name"):return self.err(400,-32020,"Header mismatch: Mcp-Name",rid)
        elif hv is not None and hv not in M.LEGACY:return self.err(400,-32600,"Unsupported protocol version",rid)
        info=meta.get(M.META+"clientInfo") or params.get("clientInfo") or {};app.clients.touch(who[0],info.get("name") if isinstance(info,dict) else None)
        if "id" not in q:return self.reply(202)
        if not app.slots.acquire(timeout=10):return self.err(503,-32603,"Server is busy",rid)
        try:r=M.response(Bridge(app.root,app.approve,who[1]),q)
        finally:app.slots.release()
        code=(r.get("error") or {}).get("code");self.reply(400 if code==-32022 else 404 if code==-32601 and bv else 200,r)

class Panel(Base):
    def do_GET(self):
        if not self.host_ok():return self.reply(403)
        if self.path=="/":return self.reply(200,read(HERE/"panel.html"),"text/html; charset=utf-8",Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",Referrer_Policy="no-referrer")
        self.reply(404)
    def do_POST(self):
        app=self.server.app;o=self.headers.get("Origin");p=self.server.server_address[1]
        if not self.host_ok() or o not in (None,"http://127.0.0.1:%d"%p,"http://localhost:%d"%p):return self.reply(403)
        if not hmac.compare_digest((self.headers.get("X-Panel-Key") or "").encode(),app.panel_key.encode()):time.sleep(.3);return self.reply(401)
        raw=self.body()
        try:
            a=json.loads(raw or b"{}");f=app.actions.get(self.path)
            if not f:return self.reply(404)
            self.reply(200,{"ok":True,"data":f(a)})
        except (Denied,Conflict,ValueError,TimeoutError) as e:self.reply(200,{"ok":False,"error":str(e) if type(e) in (Denied,Conflict,ValueError,TimeoutError) else "Некорректные данные"})
        except Exception as e:self.reply(200,{"ok":False,"error":"Ошибка: "+type(e).__name__})

class Server(ThreadingHTTPServer):
    daemon_threads=True;allow_reuse_address=os.name!="nt"
    def handle_error(self,*a):pass

class App:
    def __init__(self,root,toolchain,windows,port=8765,approve=M.consent,sandbox=None):
        self.root=Path(root);self.approve=approve;self.clients=Clients(self.root);self.panel_key=secrets.token_urlsafe(32);self.slots=threading.Semaphore(12);self.started=time.time()
        cfg={}
        if (p:=self.root.parent/"mcp-http.json").exists():
            cfg=json.loads(read(p,8192))
            if set(cfg)-{"hosts","origins"} or not all(isinstance(x,str) for v in cfg.values() for x in v):raise Denied("Некорректный mcp-http.json")
        self.hosts=tuple(x.lower() for x in cfg.get("hosts",()));self.origins=tuple(cfg.get("origins",()))
        self.http=Server(("127.0.0.1",port),Mcp);self.panel=Server(("127.0.0.1",port+1 if port else 0),Panel)
        self.http.app=self.panel.app=self;self.worker=Worker(self.root,toolchain,windows,sandbox)
        self.actions={"/api/status":lambda a:self.status(),"/api/session/start":self.session_start,"/api/session/stop":lambda a:M.stop_session(self.bridge()),"/api/stop-all":lambda a:{"cancelled":M.emergency_stop(self.bridge())},"/api/client/add":lambda a:self.clients.add(a["name"]),"/api/client/revoke":lambda a:self.clients.revoke(a["id"]),"/api/job/cancel":lambda a:M.cancel_job(self.bridge(),a["project"],a["job"]),"/api/report":self.report}
    def bridge(self):return Bridge(self.root,self.approve,"владелец")
    def session_start(self,a):
        l=M.start_session(self.bridge(),a["project"],a.get("build") is True);return {"until":l["until"]}
    def report(self,a):
        b=self.bridge();l=active_lease(self.root)
        if l:return {"text":M.session_report(b,l["project"],l["id"])}
        f=M.build_root(b,a["project"])/"reports";files=sorted(f.glob("*.md")) if f.exists() else []
        return {"text":read(files[-1]).decode("utf8") if files else "Отчётов пока нет"}
    def url(self):return "http://127.0.0.1:%d/mcp"%self.http.server_address[1]
    def panel_url(self):return "http://127.0.0.1:%d/#%s"%(self.panel.server_address[1],self.panel_key)
    def status(self):
        b=self.bridge();l=active_lease(self.root);projects=[];jobs=[];ops=[]
        for k in sorted(b.allowed()):
            try:b.project(k);projects.append({"project":k,"folder":str(self.root/k),"ok":True})
            except (Denied,OSError,ValueError) as e:projects.append({"project":k,"ok":False,"error":str(e) if type(e) is Denied else "Проект не читается"});continue
            for f,r,s in job_list(b,k)[-15:]:
                jobs.append({**{x:r[x] for x in ("job","project","initiator","created")},"sha256":r["sha256"][:12],**{x:s[x] for x in ("state","stage","progress","reason","errors","ipa_sha256") if x in s},"state_ru":M.STATES[s["state"]],"folder":str(f)})
            if l and l["project"]==k:ops=M.audit_records(b,k,l["id"])[-40:]
        return {"version":VERSION,"uptime":int(time.time()-self.started),"url":self.url(),"studio":str(HERE.parent),"package":str(HERE),"worker":{"active":self.worker.is_alive(),"job":self.worker.current,"error":self.worker.error},"gate":gate_status(self.root),"clients":self.clients.view(),"projects":projects,"jobs":sorted(jobs,key=lambda j:-j["created"])[:25],
            "session":{"project":l["project"],"operations":l["ops"],"seconds_left":M.seconds_left(l)} if l else None,"operations":[{"time":v["time"],"client":v.get("client","?"),"operation":v["operation"],"phase":v["phase"]} for v in reversed(ops)]}
    def start(self):
        for s in (self.http,self.panel):threading.Thread(target=s.serve_forever,daemon=True).start()
        self.worker.start()
    def close(self):
        self.worker.halt.set();self.http.shutdown();self.panel.shutdown();self.http.server_close();self.panel.server_close();self.worker.join(20)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--port",type=int,default=8765);ap.add_argument("--no-browser",action="store_true");a=ap.parse_args()
    if os.name!="nt":sys.exit("Только Windows")
    loc=os.environ.get("LOCALAPPDATA");win=os.environ.get("SystemRoot")
    if not loc or not win:sys.exit("Нет путей Windows")
    root=chain(Path(loc)/"ClassicStudio"/"v2"/"Projects")
    try:
        with file_lock(root.parent/".mcp-server-0511.lock"):
            try:app=App(root,HERE/"toolchain",Path(win),a.port)
            except OSError:sys.exit("Порт %d занят другой программой. Запустите с --port."%a.port)
            app.start();print("Classic Studio MCP "+VERSION+" работает.\nАдрес MCP: "+app.url()+"\nПанель:    "+app.panel_url()+"\nНе закрывайте это окно. Остановка: Ctrl+C",flush=True)
            if not a.no_browser:webbrowser.open(app.panel_url())
            try:
                while True:time.sleep(1)
            except KeyboardInterrupt:print("Останавливаю…");app.close()
    except Conflict:sys.exit("Сервер уже запущен в другом окне.")
    except Denied as e:sys.exit(str(e))
if __name__=="__main__":main()
