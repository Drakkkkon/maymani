"""Classic Studio restricted MCP bridge 0.5.10; no shell or arbitrary paths."""
import hashlib, json, os, re, stat, sys, uuid, difflib, time
from pathlib import Path
from contextlib import contextmanager

VERSION = "0.5.10"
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
    plain(p)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(p, flags), "rb") as f:
        s = os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > limit:
            raise Denied("Недопустимый файл или размер")
        a = f.read(limit+1)
        if len(a) > limit: raise Denied("Файл слишком большой")
        return a

def put(p, data):
    with p.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def source_bytes(s):
    if not isinstance(s,str) or not s.strip() or "\0" in s:
        raise ValueError("Нужен непустой UTF-8 код")
    b=s.encode("utf8")
    if len(b)>LIMIT: raise ValueError("Код больше 512 КиБ")
    return b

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
    answer=fn(None,message,"Classic Studio MCP",0x00010000|0x00000100|0x24,0,20000)
    if answer == 32000: raise TimeoutError("Подтверждение истекло; повторите запрос вручную")
    if answer != 6: raise Denied("Владелец не подтвердил действие")

SESSION_SECONDS=3600
SESSION_PROJECT="photopost"
SESSION_OPS=frozenset(("source","edit_source","backups","rollback","test"))

def lease_path(root):
    chain(root)
    return root.parent/".mcp-trusted-session.json"

def active_lease(root, clock=time.time, mono=time.monotonic):
    try:
        obj=json.loads(read(lease_path(root),4096))
        if set(obj)!={"id","project","ops","start","until","mono","mono_until"}:return None
        if not BACKUP.fullmatch(obj["id"]) or obj["project"]!=SESSION_PROJECT or set(obj["ops"])!=SESSION_OPS:return None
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
        os.replace(temp,p)
    finally:
        if temp.exists():temp.unlink()

def start_session(bridge):
    bridge.project(SESSION_PROJECT)
    if active_lease(bridge.root):raise Conflict("Сеанс уже активен. Сначала остановите его локально.")
    bridge.approve("Разрешить доверенную разработку Фотопочты на 60 минут?\nЧтение, изменение app.c, резервирование, откат и статические проверки без повторных диалогов. Сборка, установка и другие проекты запрещены. Остановить можно локально.")
    bridge.project(SESSION_PROJECT)
    now,mono=int(time.time()),int(time.monotonic())
    obj={"id":uuid.uuid4().hex,"project":SESSION_PROJECT,"ops":sorted(SESSION_OPS),
         "start":now,"until":now+SESSION_SECONDS,"mono":mono,"mono_until":mono+SESSION_SECONDS}
    lease_write(bridge.root,obj)
    return obj

def stop_session(bridge):
    p=lease_path(bridge.root)
    if p.exists() or p.is_symlink():
        plain(p);p.unlink()

def build_root(bridge):
    p=bridge.project(SESSION_PROJECT)/".mcp-safe-build"
    try:p.mkdir()
    except FileExistsError:pass
    return plain(p,True)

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
        os.replace(temp,p)
    finally:
        if temp.exists():temp.unlink()

def directory(p):
    try:p.mkdir()
    except FileExistsError:pass
    return plain(p,True)

def worker_info(bridge, fresh=True):
    try:
        lease=active_lease(bridge.root)
        if not lease:return None
        p=bridge.project(SESSION_PROJECT)/".mcp-safe-build"
        plain(p,True)
        w=json.loads(read(p/"worker.json",4096))
        now=time.time()
        if w.get("lease")!=lease["id"] or not BACKUP.fullmatch(w.get("worker","")):return None
        if not (type(w.get("until")) in (float,int) and now<w["until"] and type(w.get("beat")) in (float,int) and now>=w["beat"]):return None
        if fresh and now-w["beat"]>=15:return None
        return w
    except (OSError,ValueError,Denied,TypeError):return None

def worker_active(bridge):return worker_info(bridge) is not None

def request_read(root):
    f=root/"request-053.json"
    if not f.exists() and not f.is_symlink():f=root/"request.json"
    if not f.exists() and not f.is_symlink():return None
    r=json.loads(read(f,4096))
    if not isinstance(r,dict) or not HASH.fullmatch(r.get("sha256","")) or not BACKUP.fullmatch(r.get("lease","")):
        raise Denied("Некорректная очередь")
    if set(r)=={"sha256","lease"}:return r # 0.5.2: read-only legacy record
    if set(r)!={"sha256","lease","worker","attempt"} or not all(BACKUP.fullmatch(r.get(k,"")) for k in ("worker","attempt")):
        raise Denied("Некорректная очередь")
    return r

def attempt_path(root,r):
    job=plain(root/r["sha256"],True)
    return plain(plain(job/"attempts",True)/r["attempt"],True)

def result_read(root,r):
    job=plain(root/r["sha256"],True)
    folder=attempt_path(root,r) if "attempt" in r else job
    f=folder/"result.json"
    if not f.exists() and not f.is_symlink():return None
    v=json.loads(read(f,8192))
    if v.get("sha256")!=r["sha256"] or v.get("state") not in ("success","failed"):
        raise Denied("Некорректный результат")
    result={"state":v["state"],"sha256":r["sha256"]}
    if "attempt" in r:result["attempt"]=r["attempt"]
    if v["state"]=="success":
        h=v.get("ipa_sha256","")
        if not HASH.fullmatch(h):raise Denied("Некорректный хеш IPA")
        if digest(read(folder/"PhotoPost.ipa",8*1024*1024))!=h:raise Denied("Хеш IPA отличается")
        result["ipa_sha256"]=h
    else:
        errors=[]
        for e in v.get("errors",[])[:30]:
            k=e.get("kind")
            if k=="compiler_error" and all(type(e.get(x)) is int and 0<e[x]<1000000 for x in ("line","column")):
                errors.append({"kind":k,"line":e["line"],"column":e["column"]})
            elif k in ("sandbox_timeout_or_error","sandbox_cli_unavailable","sandbox_start_failed","sandbox_start_timeout","sandbox_stop_unconfirmed","sandbox_timeout","guest_build_failed","queue_input_invalid","worker_io_error","session_ended","build_limit_reached","interrupted_attempt"):
                errors.append({"kind":k})
        result["errors"]=errors or [{"kind":"guest_build_failed"}]
    return result

def safe_build_request(bridge,key,retry="no"):
    if key!=SESSION_PROJECT:raise Denied("Safe Build только для Фотопочты")
    if retry not in ("yes","no"):raise ValueError("retry: yes или no")
    lease=active_lease(bridge.root)
    if not lease:raise Denied("Сеанс истёк")
    root=build_root(bridge)
    with file_lock(root/"request-053.lock"):
        _,data=bridge.snapshot(key);sha=digest(data)
        prev=request_read(root)
        w=worker_info(bridge,False)
        if prev:
            old=result_read(root,prev)
            if old and prev["sha256"]==sha and retry=="no":return old
            if not old and w and prev.get("worker")==w["worker"] and prev["lease"]==lease["id"]:
                return {"state":"queued_or_running","sha256":prev["sha256"],"attempt":prev["attempt"],"current":prev["sha256"]==sha,"heartbeat_fresh":worker_active(bridge)}
        w=worker_info(bridge)
        if not w:raise Denied("Safe Build не активен. Запустите локальный worker и подтвердите его.")
        job=directory(root/sha)
        snapshot=job/"app.c"
        if not snapshot.exists() and not snapshot.is_symlink():put(snapshot,data)
        if read(snapshot)!=data:raise Denied("SHA очереди отличается")
        attempts=directory(job/"attempts")
        aid=uuid.uuid4().hex
        folder=attempts/aid;folder.mkdir()
        r={"sha256":sha,"lease":lease["id"],"worker":w["worker"],"attempt":aid}
        atomic_json(folder/"request.json",r)
        # Old input/output, snapshots and IPA are never removed or reused.
        atomic_json(root/"request-053.json",r)
        return {"state":"queued","sha256":sha,"attempt":aid,"recovered":bool(prev and not old)}

def preflight_status(bridge):
    # Only fixed diagnostic flags, never arbitrary logs, paths, tokens or contents.
    try:
        p=plain(bridge.project(SESSION_PROJECT)/".mcp-safe-build",True)
        v=json.loads(read(p/"lpac-preflight-0510.json",2048))
        if v.get("version")!=VERSION:return {"state":"not_run"}
        flags=("lpac","no_capabilities","private_read_denied","private_write_denied","all_packages_read_denied","input_write_denied","sdk_write_denied","output_write_ok","child_lpac","loopback_denied","armv7_compile_ok","armv7_link_ok","job_empty","ordinary_control_ok")
        return {"state":"passed" if all(v.get(k) is True for k in flags) else "failed",**{k:v.get(k) is True for k in flags}}
    except (OSError,ValueError,Denied,TypeError):return {"state":"not_run"}

class Bridge:
    def __init__(self, root, approve=consent):
        self.root=Path(root).absolute()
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
        if lease and key==SESSION_PROJECT and operation in SESSION_OPS:
            self.project(key)
            return lease["id"]
        self.approve(message)
        return None
    def check_lease(self,key,operation,token):
        if token is None:return
        self.project(key)
        lease=active_lease(self.root)
        if not lease or lease["id"]!=token or key!=SESSION_PROJECT or operation not in SESSION_OPS:
            raise Denied("Доверенный сеанс остановлен или истёк")
    def audit(self,key,operation,token,phase,**info):
        if token is None:return
        p=self.project(key)
        h=p/".mcp-session-audit"
        try:h.mkdir()
        except FileExistsError:pass
        plain(h,True)
        record={"session":token,"project":key,"operation":operation,"phase":phase,"time":time.time(),**info}
        put(h/(uuid.uuid4().hex+".json"),json.dumps(record,sort_keys=True).encode("utf8"))
    def commit(self,key,old,new,operation="edit_source",lease_token=None):
        p,current=self.snapshot(key)
        if current != old: raise Conflict("Код изменился; запросите source заново")
        lock=p/".mcp-edit.lock"
        try: put(lock,b"locked")
        except FileExistsError: raise Conflict("Проект занят; проверьте локально")
        try:
            p,current=self.snapshot(key)
            if current!=old: raise Conflict("Код изменился")
            h=self.history(p,True)
            token=uuid.uuid4().hex
            put(h/(token+".c"),old)
            tmp=p/(".mcp-"+token+".tmp")
            try:
                put(tmp,new)
                if self.snapshot(key)[1]!=old: raise Conflict("Код изменился")
                plain(tmp); plain(p/"app.c")
                self.check_lease(key,operation,lease_token)
                os.replace(tmp,p/"app.c")
            finally:
                if tmp.exists(): tmp.unlink()
            return {"project":key,"sha256":digest(new),"backup":token,"changed":True}
        finally:
            lock.unlink()
    def call(self,n,a):
        if n=="projects":
            return [{"project":k} for k in sorted(self.allowed())]
        if n=="build":raise Denied("0.5.10: удалённая сборка закрыта до локальной проверки LPAC и отдельного решения владельца.")
        if n in {"install","screenshot","devices"}:
            raise Denied("Удалённое действие отключено: используйте локальный Studio. Изоляция компилятора и личных данных не подтверждена.")
        if n=="diagnostics":
            lease=active_lease(self.root)
            return {"trusted_session_active":bool(lease),"trusted_seconds_left":max(0,int(min(lease["until"]-time.time(),lease["mono_until"]-time.monotonic()))) if lease else 0,"version":VERSION,"allowed_projects":len(self.allowed()),"confirmation_timeout_sec":20,
                    "remote_build":False,"safe_build_worker":False,"lpac_preflight":preflight_status(self),"remote_install":False,"remote_screenshot":False,"arbitrary_paths":False}
        key=a["project"]
        if not ID.fullmatch(key) or key not in self.allowed(): raise Denied("Проект не разрешён")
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
            new=read(self.history(p)/(token+".c"))
            source_bytes(new.decode())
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
        try:self.audit(key,n,token,"committed",sha256=result["sha256"],backup=result["backup"])
        except (OSError,Denied):result["audit_warning"]="Изменение сохранено, запись результата в журнал не удалась"
        return result

def field(): return {"type":"string"}
def schema(name,desc,required=(),extra=()):
    return {"name":name,"description":desc,"inputSchema":{"type":"object","properties":{k:field() for k in (*required,*extra)},"required":list(required),"additionalProperties":False}}
TOOLS=[
    schema("projects","Только локально разрешённые проекты"),
    schema("source","Код и SHA-256 с локальным подтверждением или доверенным сеансом",("project",)),
    schema("status","Статус ранее локально собранного проекта",("project",)),
    schema("edit_source","Изменить app.c с подтверждением или доверенным сеансом и копией",("project","sha256"),("code","find","replacement")),
    schema("backups","Идентификаторы резервных копий",("project",)),
    schema("rollback","Восстановление копии с новым резервированием",("project","sha256","backup")),
    schema("test","Статическая проверка исходника (без запуска компилятора)",("project",)),
    schema("diagnostics","Безопасная диагностика без путей и логов"),
    schema("build","Отключено до локального теста LPAC и отдельного разрешения владельца.",("project",),("retry",)),
    schema("install","Недоступно удалённо",("project",)),
    schema("devices","Недоступно удалённо"),
    schema("screenshot","Недоступно удалённо"),
]
def response(bridge,q):
    if not isinstance(q,dict) or "id" not in q:return None
    r={"jsonrpc":"2.0","id":q["id"]}
    try:
        m=q["method"]
        if m=="initialize":
            v=q.get("params",{}).get("protocolVersion")
            result={"protocolVersion":v if v in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"classic-studio","version":VERSION}}
        elif m=="tools/list":result={"tools":TOOLS}
        elif m=="ping":result={}
        elif m=="tools/call":
            n=q["params"]["name"];a=q["params"].get("arguments",{})
            try:
                t=next(x for x in TOOLS if x["name"]==n)["inputSchema"]
                if not isinstance(a,dict) or set(a)-set(t["properties"]) or set(t["required"])-set(a) or not all(isinstance(v,str) for v in a.values()): raise ValueError("Некорректные параметры")
                data=bridge.call(n,a);result={"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False)}]}
            except (Denied,Conflict,TimeoutError,ValueError) as e:
                # Never return raw JSON decoding context or underlying exceptions with paths.
                msg=str(e) if type(e) in (Denied,Conflict,TimeoutError,ValueError) else "Некорректные данные"
                result={"isError":True,"content":[{"type":"text","text":msg}]}
            except Exception:result={"isError":True,"content":[{"type":"text","text":"Операция не выполнена. Проверьте проект локально; пути и системные ошибки скрыты."}]}
        else:raise ValueError("Method not found")
        r["result"]=result
    except Exception:r["error"]={"code":-32602,"message":"Invalid request"}
    return r
def main():
    # No fallback to home directory; fail closed.
    loc=os.environ.get("LOCALAPPDATA")
    if not loc:raise SystemExit("LOCALAPPDATA unavailable")
    bridge=Bridge(Path(loc)/"ClassicStudio"/"v2"/"Projects")
    for line in sys.stdin.buffer:
        try:
            if len(line)>LIMIT*3:continue
            r=response(bridge,json.loads(line))
            if r is not None: print(json.dumps(r),flush=True)
        except Exception: print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid JSON"}}),flush=True)
if __name__=="__main__":main()
