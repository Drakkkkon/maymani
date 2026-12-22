"""Classic Studio restricted MCP bridge 0.5.11; no shell, no arbitrary paths, no arbitrary commands."""
import hashlib, json, os, platform, re, stat, sys, threading, uuid, difflib, time
from pathlib import Path
from contextlib import contextmanager

VERSION = "0.5.11"
PACKAGE="mcp-"+VERSION
# Files that decide about security. The build gate is bound to their exact bytes.
PACKAGE_FILES=("builder.py","cc_flags.txt","classic_mcp.py","cs_probe.exe","ipa_analyze.py","lpac_native.py","native_probe.exe","panel.html","preflight.py","server.py","testapp.c","verify_ipa.py")
ZIG_SHA="2e44af5bbf7a72ef8cbdae370284687c95d65a19affa469d2ad0364d905b8e84" # zig.exe 0.13.0, official ziglang wheel for win_amd64
INCLUDE_SHA="ad67b97808d8b5c6f7f29d2be1bbe8a09dbd426a476e89215d6bd8f0caa69c23" # its lib/include
FLAGS=("lpac","appcontainer","no_capabilities","private_read_denied","private_write_denied","all_packages_read_denied","input_write_denied","sdk_write_denied","output_write_ok","child_lpac","loopback_denied","armv7_compile_ok","armv7_link_ok","job_empty","ordinary_control_ok","native_startup_ok")
GATE_HOURS=24
LIMIT = 512 * 1024
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")
BACKUP = re.compile(r"[a-f0-9]{32}\Z")

class Denied(Exception): pass
class Conflict(Exception): pass

def digest(data): return hashlib.sha256(data).hexdigest()

def plain(p, directory=False):
    s = p.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 1024:
        raise Denied("Ссылки и точки перенаправления запрещены")
    if directory:
        if not stat.S_ISDIR(s.st_mode): raise Denied("Ожидалась папка")
    elif not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise Denied("Ожидался обычный файл без жёстких ссылок")
    return p

def chain(p):
    for d in reversed([p, *p.parents]): plain(d, True)
    return p

def read(p, limit=LIMIT):
    for i in range(10):
        try:return read_once(p,limit)
        except PermissionError:
            if i==9 or os.name!="nt":raise
            time.sleep(.03)
def read_once(p,limit):
    plain(p)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(p, flags), "rb") as f:
        s = os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > limit:
            raise Denied("Недопустимый файл или размер")
        a = f.read(limit+1)
        if len(a) > limit: raise Denied("Файл слишком большой")
        return a

def swap(a,b):
    # Windows refuses to replace a file for the instant in which another process reads it.
    for i in range(40):
        try:return os.replace(a,b)
        except PermissionError:
            if i==39 or os.name!="nt":raise
            time.sleep(.05)

def put(p, data):
    with p.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def source_bytes(s):
    if not isinstance(s,str) or not s.strip() or "\0" in s:
        raise ValueError("Нужен непустой UTF-8 код")
    b=s.encode("utf8")
    if len(b)>LIMIT: raise ValueError("Код больше 512 КиБ")
    return b

DIALOG=threading.Lock()
def consent(message):
    # Timeout is mandatory: fail closed if the native timed dialog is unavailable.
    if os.name != "nt": raise Denied("Локальное подтверждение Windows недоступно")
    import ctypes
    from ctypes import wintypes
    try: fn=ctypes.windll.user32.MessageBoxTimeoutW
    except AttributeError: raise Denied("Диалог с тайм-аутом недоступен")
    fn.argtypes=[wintypes.HWND,wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.UINT,wintypes.WORD,wintypes.DWORD]
    fn.restype=ctypes.c_int
    # default No, foreground, timeout 20 seconds; no timeout auto-approval.
    with DIALOG:answer=fn(None,message,"Classic Studio MCP",0x00010000|0x00040000|0x00000100|0x24,0,20000)
    if answer == 32000: raise TimeoutError("Подтверждение истекло; повторите запрос вручную")
    if answer != 6: raise Denied("Владелец не подтвердил действие")

SESSION_SECONDS=3600
DEFAULT_PROJECT="photopost"
SESSION_OPS=frozenset(("source","edit_source","backups","rollback","test","analyze_ipa","build"))

def lease_path(root):
    chain(root)
    return root.parent/".mcp-trusted-session.json"

def active_lease(root, clock=time.time, mono=time.monotonic):
    try:
        obj=json.loads(read(lease_path(root),4096))
        if set(obj)!={"id","project","ops","start","until","mono","mono_until"}:return None
        if not BACKUP.fullmatch(obj["id"]) or not ID.fullmatch(obj["project"]) or not set(obj["ops"])<=SESSION_OPS or not obj["ops"]:return None
        start,end,ms,me=(obj[k] for k in ("start","until","mono","mono_until"))
        if not all(type(x) in (int,float) for x in (start,end,ms,me)):return None
        if not (0<end-start<=SESSION_SECONDS and 0<me-ms<=SESSION_SECONDS):return None
        now,mnow=clock(),mono()
        if not (start<=now<end and ms<=mnow<me):return None
        return obj
    except (OSError,ValueError,TypeError,KeyError,Denied):return None

def lease_write(root,obj):
    p=lease_path(root)
    temp=p.with_name(".mcp-lease-"+uuid.uuid4().hex+".tmp")
    try:
        put(temp,json.dumps(obj,sort_keys=True).encode("ascii"))
        if p.exists() or p.is_symlink():plain(p)
        swap(temp,p)
    finally:
        if temp.exists():temp.unlink()

def start_session(bridge,key=DEFAULT_PROJECT,build=True):
    bridge.project(key)
    if active_lease(bridge.root):raise Conflict("Сеанс уже активен. Сначала остановите его локально.")
    ops=sorted(SESSION_OPS if build else SESSION_OPS-{"build"})
    bridge.approve("Разрешить ИИ самостоятельно работать с проектом «"+key+"» 60 минут?\nМожно: читать и менять только app.c, делать копии и откат, проверять код и IPA"+(", собирать IPA в песочнице (только если пройдена проверка безопасности)" if build else "")+".\nНельзя: другие проекты, личные файлы, интернет, установка на iPad, изменение настроек.\nОстановить можно в любой момент.")
    bridge.project(key)
    now,mono=int(time.time()),int(time.monotonic())
    obj={"id":uuid.uuid4().hex,"project":key,"ops":ops,"start":now,"until":now+SESSION_SECONDS,"mono":mono,"mono_until":mono+SESSION_SECONDS}
    lease_write(bridge.root,obj)
    return obj

def stop_session(bridge):
    p=lease_path(bridge.root)
    if p.exists() or p.is_symlink():
        plain(p);p.unlink()

def build_root(bridge,key=DEFAULT_PROJECT):
    return directory(bridge.project(key)/".mcp-safe-build")

@contextmanager
def file_lock(p):
    # OS locks are released even if process dies. Never unlink the lock file.
    try:put(p,b"0")
    except FileExistsError:pass
    plain(p)
    with p.open("r+b") as f:
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise Conflict("Операция занята")
        try:yield
        finally:
            if os.name=="nt":
                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f.fileno(),fcntl.LOCK_UN)

def atomic_json(p,obj):
    temp=p.with_name(".queue-"+uuid.uuid4().hex+".tmp")
    try:
        put(temp,json.dumps(obj,sort_keys=True).encode("ascii"))
        if p.exists() or p.is_symlink():plain(p)
        swap(temp,p)
    finally:
        if temp.exists():temp.unlink()

def directory(p):
    try:p.mkdir()
    except FileExistsError:pass
    return plain(p,True)

def package_dir():
    here=Path(__file__).absolute().parent
    return here if (here/"preflight.py").exists() else here/PACKAGE

def package_digest(folder):
    h=hashlib.sha256()
    for n in PACKAGE_FILES:h.update((n+"\0"+digest(read(folder/n,4<<20))+"\n").encode())
    return h.hexdigest()

def toolchain_digest():return digest((ZIG_SHA+INCLUDE_SHA).encode())
def config_digest(root,compiler=None):
    """The gate is bound to program files, compiler, the access list and the Windows build."""
    return digest(json.dumps([VERSION,package_digest(package_dir()),toolchain_digest() if compiler is None else compiler,digest(read(root.parent/"mcp-allowed.json",8192)),platform.version()]).encode())

def gate_path(root):return root.parent/".mcp-gate-0511.json"
def gate_status(root,clock=time.time):
    """Fixed flags only. Missing, old, foreign or incomplete reports all mean: build is blocked."""
    blank={k:False for k in FLAGS}
    try:v=json.loads(read(gate_path(root),LIMIT))
    except (OSError,ValueError,Denied):return {"state":"not_run","reason":"Запустите 08-full-test.cmd",**blank}
    try:
        flags={k:v.get(k) is True for k in FLAGS};tests=v["tests"];state="passed";reason=""
        if v.get("version")!=VERSION or v.get("config")!=config_digest(root):state,reason="stale","Программа, компилятор, Windows или список проектов изменились: запустите 08-full-test.cmd"
        elif not 0<=clock()-v["time"]<GATE_HOURS*3600:state,reason="stale","Отчёт старше суток: запустите 08-full-test.cmd"
        elif v.get("stage")!="passed" or not all(flags.values()) or len(tests)<30 or any(t.get("status")!="PASS" for t in tests):state,reason="failed","Есть непройденные проверки, см. отчёт в mcp-reports"
        return {"state":state,"reason":reason,**flags}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,Denied):return {"state":"failed","reason":"Отчёт повреждён",**blank}

STATES={"queued":"Ожидает выполнения","running":"Выполняется","testing":"Тестируется","compiling":"Компилируется","completed":"Завершено","failed":"Завершено с ошибкой","cancelled":"Остановлено пользователем","expired":"Истекло разрешение","interrupted":"Прервано, можно запустить снова"}
FINAL=("completed","failed","cancelled","expired","interrupted")
MAX_BUILDS=40
JOB_SECONDS=600

def worker_path(root):return root.parent/".mcp-worker.json"
def worker_active(root,clock=time.time):
    try:
        w=json.loads(read(worker_path(root),4096));return bool(BACKUP.fullmatch(w["worker"])) and 0<=clock()-w["beat"]<15
    except (OSError,ValueError,KeyError,TypeError,Denied):return False

def jobs_dir(bridge,key):return directory(build_root(bridge,key)/"jobs")
def job_folder(bridge,key,job):
    if not isinstance(job,str) or not BACKUP.fullmatch(job):raise Denied("Некорректный номер задания")
    p=jobs_dir(bridge,key)/job
    if not p.exists():raise Denied("Задание не найдено")
    return plain(p,True)
def job_read(folder):
    r=json.loads(read(folder/"job.json",8192));s=json.loads(read(folder/"state.json",65536))
    if s.get("state") not in STATES or r.get("job")!=folder.name:raise Denied("Запись задания повреждена")
    return r,s
def job_update(folder,**kw):
    s=json.loads(read(folder/"state.json",65536)) if (folder/"state.json").exists() else {}
    s.update(kw);s["updated"]=time.time();atomic_json(folder/"state.json",s);return s
def job_list(bridge,key):
    out=[]
    for f in jobs_dir(bridge,key).iterdir():
        if BACKUP.fullmatch(f.name):
            try:out.append((plain(f,True),*job_read(f)))
            except (OSError,ValueError,Denied):continue
    return sorted(out,key=lambda x:x[1]["created"])
def job_view(folder,r,s):
    v={k:r[k] for k in ("job","project","initiator","operations","sha256","created","max_seconds")}
    v.update({k:s[k] for k in ("state","stage","progress","started","finished","errors","warnings","ipa_sha256","ipa_size","reason") if k in s});v["state_ru"]=STATES[s["state"]]
    if s["state"]=="completed":
        name=r["project"]+".ipa"
        if digest(read(folder/name,8<<20))!=s.get("ipa_sha256"):raise Denied("Хеш готового IPA отличается")
        v["artifact"]=".mcp-safe-build/jobs/"+r["job"]+"/"+name
    return v

def submit_build(bridge,key,retry="no"):
    if retry not in ("yes","no"):raise ValueError("retry: yes или no")
    lease=active_lease(bridge.root)
    if not lease or lease["project"]!=key or "build" not in lease["ops"]:raise Denied("Сборка возможна только в активном сеансе с разрешением на сборку. Его включает владелец на компьютере.")
    g=gate_status(bridge.root)
    if g["state"]!="passed":raise Denied("Сборка заблокирована проверкой безопасности ("+g["state"]+"). "+g["reason"])
    if not worker_active(bridge.root):raise Denied("Сервер сборки не запущен. Владелец запускает 09-start-server.cmd.")
    root=jobs_dir(bridge,key)
    with file_lock(root.parent/"queue-0511.lock"):
        _,data=bridge.snapshot(key);sha=digest(data);jobs=job_list(bridge,key)
        for f,r,s in jobs:
            if s["state"] not in FINAL:return {**job_view(f,r,s),"note":"Уже есть активное задание" if r["sha256"]==sha else "Выполняется сборка другой версии кода; дождитесь или отмените"}
        if retry=="no":
            for f,r,s in reversed(jobs):
                if r["sha256"]==sha and s["state"] in ("completed","failed"):return {**job_view(f,r,s),"note":"Этот код уже собирался; для повтора retry=yes"}
        if sum(r["lease"]==lease["id"] for _,r,_ in jobs)>=MAX_BUILDS:raise Denied("Лимит сборок за сеанс: "+str(MAX_BUILDS))
        job=uuid.uuid4().hex;f=root/job;f.mkdir();put(f/"app.c",data)
        r={"job":job,"project":key,"initiator":bridge.client,"operations":["build"],"sha256":sha,"lease":lease["id"],"created":time.time(),"max_seconds":JOB_SECONDS}
        atomic_json(f/"job.json",r);s=job_update(f,state="queued",stage="queued",progress=0)
        return job_view(f,r,s)

def cancel_job(bridge,key,job):
    f=job_folder(bridge,key,job);r,s=job_read(f)
    if s["state"] in FINAL:return job_view(f,r,s)
    try:put(f/"cancel",b"1")
    except FileExistsError:pass
    if s["state"]=="queued" and not worker_active(bridge.root):s=job_update(f,state="cancelled",finished=time.time())
    return {**job_view(f,r,s),"cancel_requested":True}

def emergency_stop(bridge):
    """Revoke the session and cancel every unfinished job in every permitted project."""
    stop_session(bridge);n=0
    for key in bridge.allowed():
        try:
            for f,r,s in job_list(bridge,key):
                if s["state"] not in FINAL:cancel_job(bridge,key,r["job"]);n+=1
        except (OSError,Denied):continue
    return n

def audit_records(bridge,key,session):
    h=bridge.project(key)/".mcp-session-audit";out=[]
    if h.exists():
        plain(h,True)
        for f in h.iterdir():
            if f.suffix==".json":
                try:v=json.loads(read(f,8192))
                except (OSError,ValueError,Denied):continue
                if v.get("session")==session:out.append(v)
    return sorted(out,key=lambda v:v["time"])

def session_report(bridge,key,session):
    """One Russian summary of a session, built only from the local journal and job records."""
    rec=audit_records(bridge,key,session);jobs=[(r,s) for _,r,s in job_list(bridge,key) if r["lease"]==session];hm=lambda t:time.strftime("%H:%M:%S",time.localtime(t))
    a=["# Отчёт о сеансе ИИ — "+key,"","Сеанс: "+session,"Операций в журнале: "+str(len(rec)),"","## Изменения app.c",""]
    ed=[v for v in rec if v["phase"]=="committed"];a+=["- %s · %s · %s · SHA-256 %s · копия %s"%(hm(v["time"]),v.get("client","?"),v["operation"],v["sha256"][:16],v["backup"]) for v in ed] or ["- изменений не было"]
    a+=["","## Сборки",""]
    for r,s in jobs:
        a.append("- %s · %s · %s · код %s"%(hm(r["created"]),r["initiator"],STATES[s["state"]],r["sha256"][:16])+(" · IPA SHA-256 "+s["ipa_sha256"] if s.get("ipa_sha256") else ""))
        a+=["  - строка %s: %s"%(e.get("line","—"),e.get("message",e.get("kind"))) for e in s.get("errors",[])[:5]]
    if not jobs:a.append("- сборок не было")
    a+=["","## Операции",""]+["- %s · %s · %s · %s"%(hm(v["time"]),v.get("client","?"),v["operation"],v["phase"]) for v in rec]
    a+=["","На физическом iPad ничего не проверялось: это отчёт только о работе на компьютере.",""]
    return "\n".join(a)

class Bridge:
    def __init__(self, root, approve=consent, client="stdio"):
        self.root=Path(root).absolute();self.client=client
        self.approve=approve
    def allowed(self):
        chain(self.root)
        obj=json.loads(read(self.root.parent/"mcp-allowed.json",8192))
        if not isinstance(obj,dict) or set(obj)!={"projects"}: raise Denied("Некорректный список доступа")
        items=obj["projects"]
        if not isinstance(items,dict) or len(items)>64: raise Denied("Некорректный список проектов")
        for key,val in items.items():
            if not ID.fullmatch(key) or not isinstance(val,str) or not re.fullmatch(r"[A-Za-z0-9.-]{1,128}",val):
                raise Denied("Некорректный идентификатор")
        return items
    def project(self, key):
        ids=self.allowed()
        if not isinstance(key,str) or not ID.fullmatch(key) or key not in ids: raise Denied("Проект не разрешён")
        p=plain(self.root/key,True)
        meta=json.loads(read(p/"project.json",8192))
        if not isinstance(meta,dict) or meta.get("id")!=ids[key]: raise Denied("Идентификатор проекта изменён")
        return p
    def snapshot(self,key):
        p=self.project(key)
        data=read(p/"app.c")
        source_bytes(data.decode("utf8"))
        return p,data
    def history(self,p,create=False):
        h=p/".mcp-history"
        if create:
            try:h.mkdir()
            except FileExistsError:pass
        return plain(h,True)
    def authorize(self,key,operation,message):
        # This is only the application-level consent. Connector approvals are untouched.
        lease=active_lease(self.root)
        if lease and key==lease["project"] and operation in lease["ops"]:
            self.project(key)
            return lease["id"]
        self.approve(message)
        return None
    def check_lease(self,key,operation,token):
        if token is None:return
        self.project(key)
        lease=active_lease(self.root)
        if not lease or lease["id"]!=token or key!=lease["project"] or operation not in lease["ops"]:
            raise Denied("Доверенный сеанс остановлен или истёк")
    def audit(self,key,operation,token,phase,**info):
        if token is None:return
        p=self.project(key)
        h=p/".mcp-session-audit"
        try:h.mkdir()
        except FileExistsError:pass
        plain(h,True)
        record={"session":token,"project":key,"operation":operation,"client":self.client,"phase":phase,"time":time.time(),**info}
        put(h/(uuid.uuid4().hex+".json"),json.dumps(record,sort_keys=True).encode("utf8"))
    def commit(self,key,old,new,operation="edit_source",lease_token=None):
        p,current=self.snapshot(key)
        if current != old: raise Conflict("Код изменился; запросите source заново")
        old_lock=p/".mcp-edit.lock"
        # 0.5.10 left this file behind if it was interrupted. A fresh one means that 0.5.10 is working right now.
        if old_lock.exists() and time.time()-plain(old_lock).stat().st_mtime<600:raise Conflict("Проект занят версией 0.5.10; повторите через 10 минут")
        with file_lock(p/".mcp-edit-0511.lock"):
            p,current=self.snapshot(key)
            if current!=old: raise Conflict("Код изменился")
            h=self.history(p,True);token=uuid.uuid4().hex
            put(h/(token+".c"),old);put(h/(token+".sha256"),digest(old).encode())
            if read(h/(token+".c"))!=old:raise Denied("Резервная копия не прошла проверку; код не изменён")
            tmp=p/(".mcp-"+token+".tmp")
            try:
                put(tmp,new)
                if self.snapshot(key)[1]!=old: raise Conflict("Код изменился")
                plain(tmp); plain(p/"app.c")
                self.check_lease(key,operation,lease_token)
                swap(tmp,p/"app.c")
            finally:
                if tmp.exists(): tmp.unlink()
            if self.snapshot(key)[1]!=new:raise Conflict("После записи прочитан другой код; исходник сохранён в копии "+token)
            return {"project":key,"sha256":digest(new),"backup":token,"changed":True}
    def analyze(self,key,name):
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}\.ipa",name):raise Denied("Некорректное имя IPA")
        f=plain(self.project(key)/"IPA-Inbox",True)/name;plain(f)
        folder=str(package_dir())
        if folder not in sys.path:sys.path.insert(0,folder)
        from ipa_analyze import analyze
        return analyze(f)
    def call(self,n,a):
        if n=="projects":
            return [{"project":k} for k in sorted(self.allowed())]
        if n in {"install","screenshot","devices"}:
            raise Denied("Удалённое действие отключено: используйте локальный Studio. Установку на iPad выполняет владелец.")
        lease=active_lease(self.root)
        if n=="diagnostics":
            g=gate_status(self.root);w=worker_active(self.root);ops=lease["ops"] if lease else []
            return {"trusted_session_active":bool(lease),"trusted_seconds_left":seconds_left(lease),"trusted_project":lease["project"] if lease else None,"trusted_operations":ops,"version":VERSION,"allowed_projects":len(self.allowed()),"confirmation_timeout_sec":20,
                    "remote_build":bool(g["state"]=="passed" and w and "build" in ops),"safe_build_worker":w,"lpac_preflight":g,"remote_install":False,"remote_screenshot":False,"arbitrary_paths":False}
        if n=="session":
            if not lease:return {"active":False,"note":"Сеанс включает владелец на компьютере"}
            jobs=job_list(self,lease["project"]);last=jobs[-1][2]["state"] if jobs else None
            return {"active":True,"project":lease["project"],"operations":lease["ops"],"seconds_left":seconds_left(lease),"last_job_state":last,"phase":"fixing" if last=="failed" else "working"}
        key=a["project"]
        if not ID.fullmatch(key) or key not in self.allowed(): raise Denied("Проект не разрешён")
        if n=="build":
            r=submit_build(self,key,a.get("retry","no"));self.audit(key,n,lease["id"],"submitted",job=r["job"]);return r
        if n in ("jobs","job_status","cancel_job","report"):
            # Journals of builds: visible only inside the owner's session for this very project.
            if not lease or lease["project"]!=key:self.approve(n+": показать задания сборки проекта "+key+"?")
            if n=="jobs":return {"jobs":[{k:v for k,v in job_view(*x).items() if k in ("job","state","state_ru","created","initiator","sha256","ipa_sha256")} for x in job_list(self,key)[-20:]]}
            if n=="cancel_job":return cancel_job(self,key,a["job"])
            if n=="report":return {"report":session_report(self,key,lease["id"])} if lease and lease["project"]==key else {"report":"Нет активного сеанса; готовые отчёты лежат в папке .mcp-safe-build/reports"}
            f=job_folder(self,key,a["job"]);v=job_view(f,*job_read(f))
            if (f/"log.txt").exists():v["log"]=read(f/"log.txt",1<<20).decode("utf8","replace")[-6000:]
            return v
        if n=="analyze_ipa":
            token=self.authorize(key,n,"Проверить файл из папки IPA-Inbox проекта "+key+"? Файл только читается.");self.audit(key,n,token,"authorized")
            return self.analyze(key,a["file"])
        if n in {"source","status","test","backups"}:
            token=self.authorize(key,n,f"{n}: проект {key}? Доступ только к app.c и метаданным разрешённого проекта.")
            self.check_lease(key,n,token)
            self.audit(key,n,token,"authorized")
            p,data=self.snapshot(key)
            self.check_lease(key,n,token)
            if n=="source": return {"project":key,"sha256":digest(data),"code":data.decode()}
            if n=="test":
                return {"project":key,"checks":{"utf8":True,"size":len(data),"sha256":digest(data),"regular_file":True},
                        "compiled":False,"note":"Проверка контейнера исходника, не синтаксиса C и не поведения приложения"}
            if n=="status":
                f=p/"last.json"
                if not f.exists(): return {"built":False,"sha256":digest(data)}
                m=json.loads(read(f,65536))
                stamp=digest(data+read(p/"project.json",8192))
                return {"built":True,"current":m.get("input")==stamp,"sha256":digest(data)}
            h=p/".mcp-history"
            if not h.exists(): return {"backups":[]}
            self.history(p)
            return {"backups":[f.stem for f in sorted(h.iterdir()) if f.suffix==".c" and BACKUP.fullmatch(f.stem) and plain(f)]}
        if n not in {"edit_source","rollback"}: raise ValueError("Неизвестная команда")
        p,old=self.snapshot(key)
        if not isinstance(a.get("sha256"),str) or not HASH.fullmatch(a["sha256"]) or digest(old)!=a["sha256"]:
            raise Conflict("SHA-256 не совпадает; запросите source")
        if n=="rollback":
            token=a["backup"]
            if not isinstance(token,str) or not BACKUP.fullmatch(token): raise Denied("Некорректный ID копии")
            h=self.history(p);f=h/(token+".c")
            if not f.exists():raise Denied("Такой копии нет")
            new=read(f);source_bytes(new.decode())
            # Copies made before 0.5.11 have no recorded hash; they are restored, but reported as unverified.
            mark=h/(token+".sha256");verified=mark.exists()
            if verified and read(mark,64).decode("ascii","replace")!=digest(new):raise Denied("Резервная копия повреждена: SHA-256 не совпадает")
        elif set(a)=={"project","sha256","code"}: new=source_bytes(a["code"])
        elif set(a)=={"project","sha256","find","replacement"}:
            txt=old.decode(); needle=a["find"]
            if not isinstance(needle,str) or not needle or txt.count(needle)!=1: raise Conflict("Фрагмент не уникальный")
            new=source_bytes(txt.replace(needle,a["replacement"],1))
        else: raise ValueError("Укажите code или find + replacement")
        if old==new:return {"changed":False,"sha256":digest(old)}
        diff="\n".join(list(difflib.unified_diff(old.decode().splitlines(),new.decode().splitlines(),n=1))[:12])[:650]
        token=self.authorize(key,n,f"{n}: {key}/app.c?\n{len(old)} → {len(new)} байт. Копия обязательна.\nSHA новой версии: {digest(new)}\n{diff}")
        self.check_lease(key,n,token)
        self.audit(key,n,token,"authorized",before=digest(old),after=digest(new))
        result=self.commit(key,old,new,n,token)
        if n=="rollback":result["backup_verified"]=verified
        try:self.audit(key,n,token,"committed",sha256=result["sha256"],backup=result["backup"])
        except (OSError,Denied):result["audit_warning"]="Изменение сохранено, запись результата в журнал не удалась"
        return result

def seconds_left(lease):return max(0,int(min(lease["until"]-time.time(),lease["mono_until"]-time.monotonic()))) if lease else 0
def field(): return {"type":"string"}
def schema(name,desc,required=(),extra=()):
    return {"name":name,"description":desc,"inputSchema":{"type":"object","properties":{k:field() for k in (*required,*extra)},"required":list(required),"additionalProperties":False}}
TOOLS=[
    schema("projects","Только локально разрешённые проекты"),
    schema("source","Код app.c и его SHA-256. С подтверждением владельца или в сеансе",("project",)),
    schema("status","Статус ранее локально собранного проекта",("project",)),
    schema("edit_source","Изменить app.c: нужен sha256 из source; передайте либо code целиком, либо find (уникальный фрагмент) и replacement. Копия создаётся всегда",("project","sha256"),("code","find","replacement")),
    schema("backups","Идентификаторы резервных копий",("project",)),
    schema("rollback","Восстановить копию; текущая версия тоже сохраняется",("project","sha256","backup")),
    schema("test","Статическая проверка исходника (без запуска компилятора)",("project",)),
    schema("diagnostics","Состояние сеанса, проверки безопасности и сервера сборки, без путей"),
    schema("session","Активный сеанс: проект, разрешённые операции, остаток времени"),
    schema("build","Поставить app.c в очередь сборки IPA (ARMv7, iOS 5.1). Сразу возвращает номер задания; результат через job_status. retry=yes повторяет сборку того же кода",("project",),("retry",)),
    schema("jobs","Последние 20 заданий сборки проекта",("project",)),
    schema("job_status","Состояние задания, ошибки компилятора с номерами строк, журнал и хеш IPA",("project","job")),
    schema("cancel_job","Остановить задание",("project","job")),
    schema("report","Итоговый отчёт текущего сеанса",("project",)),
    schema("analyze_ipa","Анализ IPA, который владелец положил в папку IPA-Inbox проекта: архитектура, версия iOS, библиотеки, совместимость с iPad 1",("project","file")),
    schema("install","Недоступно удалённо: установку на iPad выполняет владелец",("project",)),
    schema("devices","Недоступно удалённо"),
    schema("screenshot","Недоступно удалённо"),
]
LEGACY=("2024-11-05","2025-03-26","2025-06-18","2025-11-25");MODERN="2026-07-28";META="io.modelcontextprotocol/"
INFO={"name":"classic-studio","version":VERSION}
GUIDE="Порядок: diagnostics, session, source, edit_source, build, job_status. При ошибке исправьте строки из errors и соберите снова; если стало хуже, rollback. Пути, команды и установка недоступны."
def response(bridge,q):
    if not isinstance(q,dict) or "id" not in q:return None
    r={"jsonrpc":"2.0","id":q["id"]}
    def fail(code,msg,**data):r["error"]={"code":code,"message":msg,**({"data":data} if data else {})};return r
    try:
        m=q["method"];params=q.get("params") or {};meta=params.get("_meta") or {};version=meta.get(META+"protocolVersion")
        if version is not None and version!=MODERN:return fail(-32022,"Unsupported protocol version",supported=[MODERN],requested=str(version)[:40])
        if m=="initialize":
            v=params.get("protocolVersion")
            result={"protocolVersion":v if v in LEGACY else LEGACY[-1],"capabilities":{"tools":{}},"serverInfo":INFO,"instructions":GUIDE}
        elif m=="server/discover":result={"supportedVersions":[MODERN],"capabilities":{"tools":{}},"instructions":GUIDE,"ttlMs":3600000,"cacheScope":"private"}
        elif m=="tools/list":result={"tools":TOOLS,**({"ttlMs":3600000,"cacheScope":"private"} if version else {})}
        elif m=="ping":result={}
        elif m=="tools/call":
            n=params["name"];a=params.get("arguments") or {}
            try:
                t=next((x for x in TOOLS if x["name"]==n),None)
                if t is None:raise ValueError("Неизвестная команда")
                t=t["inputSchema"]
                if not isinstance(a,dict) or set(a)-set(t["properties"]) or set(t["required"])-set(a) or not all(isinstance(v,str) for v in a.values()): raise ValueError("Некорректные параметры")
                data=bridge.call(n,a);result={"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False)}]}
            except (Denied,Conflict,TimeoutError,ValueError) as e:
                # Never return raw JSON decoding context or underlying exceptions with paths.
                msg=str(e) if type(e) in (Denied,Conflict,TimeoutError,ValueError) else "Некорректные данные"
                result={"isError":True,"content":[{"type":"text","text":msg}]}
            except Exception:result={"isError":True,"content":[{"type":"text","text":"Операция не выполнена. Проверьте проект локально; пути и системные ошибки скрыты."}]}
        else:return fail(-32601,"Method not found")
        if version or m=="server/discover":result={"resultType":"complete",**result,"_meta":{META+"serverInfo":INFO}}
        r["result"]=result
    except Exception:return fail(-32602,"Invalid request")
    return r
def main():
    # No fallback to home directory; fail closed.
    loc=os.environ.get("LOCALAPPDATA")
    if not loc:raise SystemExit("LOCALAPPDATA unavailable")
    bridge=Bridge(Path(loc)/"ClassicStudio"/"v2"/"Projects")
    for line in sys.stdin.buffer:
        try:
            if len(line)>LIMIT*3 or not line.strip():continue
            r=response(bridge,json.loads(line))
            if r is not None: print(json.dumps(r),flush=True)
        except Exception: print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid JSON"}}),flush=True)
if __name__=="__main__":main()
