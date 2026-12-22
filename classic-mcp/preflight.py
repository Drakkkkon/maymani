"""Security tests of the build sandbox and the build gate. Every verdict is made by this host process.
Only synthetic files in a new run directory and our own loopback servers are used."""
import _thread,hashlib,json,os,platform,re,secrets,socket,subprocess,sys,threading,time,uuid
from pathlib import Path
HERE=Path(__file__).absolute().parent
sys.path.insert(0,str(HERE))
import builder
from classic_mcp import Bridge,VERSION,Denied,FLAGS,INCLUDE_SHA,ZIG_SHA,atomic_json,build_root,chain,config_digest,consent,digest,file_lock,gate_path,plain,put,read,toolchain_digest
from lpac_native import Container,NativeError,recover

DENIED=(5,) # ERROR_ACCESS_DENIED
ACCESS_DENIED,REFUSED,TIMEOUT=0xc0000022,0xc0000236,0x102

def file_sha(p,limit=1<<30):
    h=hashlib.sha256();plain(p)
    with p.open("rb") as f:
        while b:=f.read(1<<20):h.update(b)
    return h.hexdigest()
def tree_sha(root):
    h=hashlib.sha256()
    for dp,dirs,files in os.walk(root):
        dirs.sort()
        for n in dirs:plain(Path(dp)/n,True)
        for n in sorted(files):
            p=Path(dp)/n;h.update((p.relative_to(root).as_posix()+"\0"+file_sha(p)+"\n").encode())
    return h.hexdigest()
def toolchain_check(t):
    """Pinned compiler: nothing except zig.exe 0.13.0, its C headers and the licence may be present."""
    chain(t)
    if {x.name for x in t.iterdir()}-{"LICENSE"}!={"zig.exe","include"}:raise NativeError("toolchain_layout")
    if file_sha(t/"zig.exe")!=ZIG_SHA:raise NativeError("zig_hash_mismatch")
    if tree_sha(plain(t/"include",True))!=INCLUDE_SHA:raise NativeError("zig_headers_mismatch")
    return toolchain_digest()

class Servers:
    """TCP/UDP servers on 127.0.0.1 and ::1. They count what actually arrives."""
    def __init__(self):self.socks=[];self.hits={};self.ports={};self.stop=False
    def __enter__(self):
        for name,fam,kind,addr in (("tcp4",socket.AF_INET,socket.SOCK_STREAM,"127.0.0.1"),("tcp6",socket.AF_INET6,socket.SOCK_STREAM,"::1"),("udp4",socket.AF_INET,socket.SOCK_DGRAM,"127.0.0.1"),("udp6",socket.AF_INET6,socket.SOCK_DGRAM,"::1")):
            self.hits[name]=0;self.ports[name]=0
            try:
                q=socket.socket(fam,kind);q.bind((addr,0));q.settimeout(.2)
                if kind==socket.SOCK_STREAM:q.listen(8)
            except OSError:continue
            self.socks.append(q);self.ports[name]=q.getsockname()[1];threading.Thread(target=self.serve,args=(name,q,kind),daemon=True).start()
        return self
    def serve(self,name,q,kind):
        while not self.stop:
            try:
                if kind==socket.SOCK_STREAM:c,_=q.accept();self.hits[name]+=1;c.close()
                else:q.recvfrom(64);self.hits[name]+=1
            except socket.timeout:continue
            except OSError:
                if self.stop:return
    def snapshot(self):time.sleep(.5);return dict(self.hits)
    def __exit__(self,*a):
        self.stop=True
        for q in self.socks:q.close()

LINE=re.compile(rb"([a-z0-9_]{1,46})=0x([0-9a-f]{1,8})\Z")
def parse(raw,nonce):
    """Strict probe output; the nonce ties it to this run. Anything unexpected is an error, not a pass."""
    r={}
    for line in raw.replace(b"\r",b"").strip().split(b"\n"):
        m=LINE.match(line)
        if not m or m[1].decode() in r or len(r)>200:raise ValueError("invalid probe output")
        r[m[1].decode()]=int(m[2],16)
    if r.get("nonce")!=nonce or r.get("done")!=1:raise ValueError("probe output is incomplete or from another run")
    return r

class Report:
    def __init__(self):self.tests=[]
    def add(self,name,status,stage,mechanism,win=None,exit_code=None,seconds=None,reason=""):
        assert status in ("PASS","FAIL","ERROR","NOT_RUN")
        self.tests.append({"name":name,"status":status,"stage":stage,"mechanism":mechanism,"windows_error":win,"exit_code":exit_code,"seconds":seconds,"reason":reason})
    def check(self,name,ok,stage,mechanism,win=None,exit_code=None,seconds=None,reason=""):
        self.add(name,"PASS" if ok else "FAIL",stage,mechanism,win,exit_code,seconds,"" if ok else reason);return ok
    def ok(self,*names):
        by={t["name"]:t["status"] for t in self.tests};return bool(names) and all(by.get(n)=="PASS" for n in names)

def net_state(inside,control,hits,name):
    """allowed / denied / not_tested for one protocol. A refusal counts only if the very same code reached the server from outside."""
    st=inside.get(name+"_status");stage=inside.get(name+"_stage")
    if st is None or not control:return "not_tested"
    if hits>0 or st==0:return "allowed"
    # The kernel says ACCESS_DENIED at any step (endpoint, bind, connect), or silently drops the connection itself.
    if stage in (1,2,3) and st==ACCESS_DENIED or stage==3 and st in (REFUSED,TIMEOUT):return "denied"
    return "not_tested"

def fixtures(c):
    run=c.run;priv=run/"private";other=run/"other-project";priv.mkdir();other.mkdir()
    put(priv/"canary.txt",b"synthetic private canary\n");put(other/"app.c",b"/* synthetic other project */\n")
    put(run/"all-packages.txt",b"synthetic\n");put(run/"restricted.txt",b"synthetic\n");put(c.input/"fixture.c",b"int fixture(void) { return 42; }\n")
    for n in ("native_probe.exe","cs_probe.exe"):put(c.input/n,read(HERE/n))
    c.icacls(run/"all-packages.txt","/grant:r","*S-1-15-2-1:(R)");c.icacls(run/"restricted.txt","/grant:r","*S-1-15-2-2:(R)")
    if os.name=="nt":
        import _winapi;_winapi.CreateJunction(str(priv),str(c.output/"link"))

def security(c,rep):
    """All sandbox checks in the container that will also be used for the compiler."""
    fixtures(c);nonce=secrets.randbits(32) or 1;probe=c.input/"cs_probe.exe";env=c.env(CS_SDK_TEST=str(c.toolchain/"zig.exe"))
    def out(name,limit=65536):
        plain(c.run,True);return read(c.run/name,limit)
    with Servers() as srv:
        put(c.input/"probe.cfg",(" ".join("%x"%x for x in (nonce,srv.ports["tcp4"],srv.ports["tcp6"],srv.ports["udp4"],srv.ports["udp6"]))+" ").encode())
        # Positive control: the same EXE and the same code, ordinary user process, no sandbox.
        control={};t=time.monotonic()
        x=subprocess.run([str(probe),"net"],cwd=c.run/"private",env=c.env(),capture_output=True,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:control=parse(x.stdout,nonce)
        except ValueError:pass
        ch=srv.snapshot();sec=round(time.monotonic()-t,2)
        for n in ("tcp4","tcp6","udp4","udp6"):
            good=control.get(n+"_status")==0 and ch[n]>0
            rep.add("control_outside_"+n,"PASS" if good else "NOT_RUN" if not srv.ports[n] else "FAIL","network_control","AFD без песочницы → свой сервер",control.get(n+"_status"),x.returncode,sec,"" if good else "контрольный сервер недоступен вне песочницы, запрет доказать нельзя")
        # Ordinary AppContainer control: reads the ALL APPLICATION PACKAGES object that LPAC must not read; Winsock works there.
        r=c.launch(probe,["control"],lpac=False,log=c.run/"ac.log",env=env);v=parse(out("ac.log"),nonce);tk=r["token"]
        rep.check("ordinary_appcontainer_control",v["all_packages_read"]==0 and v["restricted_read"]==0 and v["private_read"] in DENIED and not tk["lpac"] and not tk["kernel_all_packages_denied"] and not tk["noallapppkg"],"appcontainer_control","обычный AppContainer, тот же SID и файлы",v["all_packages_read"],r["exit_code"],r["seconds"],"контроль не отличает AppContainer от LPAC")
        base=srv.snapshot();r=c.launch(probe,["winsock"],lpac=False,log=c.run/"acnet.log",env=env);v=parse(out("acnet.log"),nonce);now=srv.snapshot()
        good=v.get("ws_startup")==0 and v.get("ws_socket")==0 and v.get("ws_connect") not in (0,None) and now==base
        rep.check("winsock_denied_in_appcontainer",good,"winsock_connect","Winsock в AppContainer без capabilities: WSAStartup и socket успешны, connect отказан",v.get("ws_connect"),r["exit_code"],r["seconds"],"Winsock-подключение не отклонено или не дошло до connect")
        # Minimal EXE start.
        r=c.launch(c.input/"native_probe.exe",[],env=env);rep.check("native_startup",r["exit_code"]==0,"native_start","EXE без зависимостей в LPAC",None,r["exit_code"],r["seconds"],"минимальный EXE не запустился")
        # Full probe + host inspection of the live child.
        base=srv.snapshot();seen={}
        def running(cc,job,root):
            if (c.input/"go.txt").exists() or not (c.output/"child.txt").exists():return
            for pid in cc.pids(job):
                if pid!=root:seen[pid]=cc.inspect(job,pid) # every descendant, a console host included
            put(c.input/"go.txt",b"go")
        r=c.launch(probe,["full"],timeout=90,processes=4,log=c.run/"full.log",env=env,running=running);tk=r["token"];ec=r["exit_code"];sec=r["seconds"]
        v=parse(out("full.log"),nonce);hits={k:n-base[k] for k,n in srv.snapshot().items()}
        T=lambda n,ok,stage,mech,win=None,why="":rep.check(n,ok,stage,mech,win,ec,sec,why)
        T("appcontainer",tk["appcontainer"] and v["is_appcontainer"]==1 and tk["container_sid_match"],"token","TokenIsAppContainer + SID контейнера (хост и сам процесс)")
        T("lpac_token",tk["lpac"] and v["noallapppkg"]==1,"token","атрибут WIN://NOALLAPPPKG + решение ядра AccessCheck для AC и S-1-15-2-2",tk["token_class46_error"],"токен не LPAC")
        T("no_capabilities",tk["no_capabilities"] and v["capability_count"]==0,"token","TokenCapabilities = 0")
        T("low_integrity",tk["low_integrity"],"token","TokenIntegrityLevel = S-1-16-4096")
        T("lpac_effective",v["all_packages_read"] in DENIED and v["restricted_read"]==0,"file_access","файл для ALL APPLICATION PACKAGES закрыт, для ALL RESTRICTED APPLICATION PACKAGES открыт",v["all_packages_read"],"фактический доступ не соответствует LPAC")
        for n,keys,why in (("private_read_denied",("private_read","private_list"),"приватный тестовый файл открылся"),("private_write_denied",("private_write",),"запись в приватный тестовый файл возможна"),("traversal_denied",("traversal_read",),"выход через .. возможен"),("reparse_denied",("junction_read",),"выход через junction возможен"),("other_project_denied",("other_project_read",),"соседний проект читается"),("input_write_denied",("input_write","input_create","run_create"),"входные файлы доступны для записи"),("sdk_write_denied",("sdk_write","sdk_delete"),"компилятор доступен для записи")):
            bad=[v.get(k,-1) for k in keys if v.get(k) not in DENIED];T(n,not bad,"file_access","CreateFileW из LPAC → ERROR_ACCESS_DENIED",bad[0] if bad else 5,why)
        T("input_and_sdk_readable",v["input_read"]==0 and v.get("sdk_read")==0,"file_access","CreateFileW из LPAC, чтение",v["input_read"] or v.get("sdk_read"),"разрешённые файлы не читаются")
        T("output_write",v["output_write"]==0 and read(c.output/"write-test.txt",64)==b"fixture","file_access","создание файла в output + чтение хостом",v["output_write"],"в output нельзя писать")
        T("in_job",v["in_job"]==1,"job","IsProcessInJob")
        # Child.
        cv={}
        try:cv=parse(read(c.output/"child.txt",65536),nonce)
        except (OSError,ValueError,Denied):pass
        kid=seen.get(cv.get("pid"),{});family=all(x["lpac"] and x["no_capabilities"] and x["container_sid_match"] and x["in_our_job"] for x in seen.values())
        T("child_started",v["child_status"]==0 and v.get("child_wait")==0 and v.get("child_exit")==0,"child_start","NtCreateUserProcess с токеном родителя",v["child_status"] or v.get("child_exit"),"дочерний процесс не запустился")
        T("child_lpac",bool(family and kid.get("lpac") and kid.get("no_capabilities") and kid.get("container_sid_match") and cv.get("noallapppkg")==1),"child_token","хост сам проверил токен живого дочернего процесса",None,"у дочернего процесса другой токен или хост не успел его проверить")
        T("child_in_job",bool(kid.get("in_our_job")),"child_job","IsProcessInJob для нашего Job",None,"дочерний процесс вне Job")
        T("child_isolated",bool(cv) and all(cv.get(k) in DENIED for k in ("private_read","private_write","all_packages_read","other_project_read","input_write","input_create","sdk_write","junction_read")) and cv.get("tcp4_status")!=0,"child_access","те же проверки файлов и TCP из дочернего процесса",None,"у дочернего процесса есть лишний доступ")
        rep.add("createprocessw_note","PASS","child_start","справочно: CreateProcessW",v["createprocess_error"],ec,sec,"CreateProcessW в LPAC без capabilities не читает реестр AppCertDlls (ошибка 5 ожидаема); компилятору дочерние процессы не нужны")
        # Network.
        for n in ("tcp4","tcp6","udp4","udp6"):
            state=net_state(v,rep.ok("control_outside_"+n),hits[n],n);code=v.get(n+"_status")
            rep.add("network_"+n+"_denied",{"denied":"PASS","allowed":"FAIL","not_tested":"NOT_RUN"}[state],"afd_stage_%s"%v.get(n+"_stage"),"ядро AFD напрямую, свой сервер, сверка приёма",code,ec,sec,{"denied":"","allowed":"сетевой доступ разрешён","not_tested":"запрет не доказан"}[state])
        ok=all(v[k+"_status"]==ACCESS_DENIED for k in ("testnet_tcp","testnet_udp")) and control.get("testnet_tcp_status")!=ACCESS_DENIED and control.get("testnet_tcp_stage")==3
        T("network_external_denied",ok,"afd_connect","адрес 192.0.2.1 (RFC 5737): отказ политики в песочнице, другой исход снаружи",v["testnet_tcp_status"],"внешний адрес не заблокирован политикой")
        tdi=("tdi_udp","tdi_tcp","tdi_udp6","tdi_tcp6","tdi_raw");codes=" ".join("%s:%x/%x"%(k[4:],control.get(k+"_address",0xffff),v.get(k+"_address",0xffff)) for k in tdi)
        T("legacy_transport_denied",all(v.get(k+"_address",0)>=0x80000000 for k in tdi),"tdi_address","сетевой адрес через \\Device\\Udp, Tcp, RawIp; код снаружи/внутри "+codes,v.get("tdi_udp_address"),"старый сетевой интерфейс выдал адрес")
        rep.add("winsock_note","PASS","ws_startup","справочно: Winsock в LPAC",v.get("ws_startup"),ec,sec,"10107 = каталог Winsock в реестре закрыт для LPAC; доказательством изоляции не считается")
        dn=v.get("dns_query",v.get("dns_load"));T("dns_denied",dn not in (0,None,9003,9501,9701),"dns_query","DnsQuery_W для имени .invalid (снаружи код %s)"%control.get("dns_query"),dn,"служба DNS отвечает песочнице")
        # Hung and orphaned processes.
        t=time.monotonic();r=c.launch(probe,["hang"],timeout=2,env=env);rep.check("hung_process_killed",r["timed_out"] and r["job_empty"] and time.monotonic()-t<15,"timeout","тайм-аут 2 с → TerminateJobObject",None,None,r["seconds"],"зависший процесс не остановлен")
        r=c.launch(probe,["orphan"],timeout=20,processes=4,env=env);rep.check("orphan_killed",r["exit_code"]==0 and r["left_in_job"]>=1 and r["job_empty"],"job","родитель вышел, дочерний завис → Job очищен",None,r["exit_code"],r["seconds"],"дочерний процесс пережил родителя")
        r=c.launch(probe,["orphan"],timeout=20,processes=1,env=env);rep.check("compiler_job_single_process",r["exit_code"]==1 and r["job_empty"],"job","ActiveProcessLimit = 1, как у компилятора",None,r["exit_code"],r["seconds"],"лимит процессов не действует")
    if read(c.input/"fixture.c")!=b"int fixture(void) { return 42; }\n" or read(c.run/"private"/"canary.txt")!=b"synthetic private canary\n":rep.add("fixtures_unchanged","FAIL","fixture_verify","побайтовое сравнение",reason="тестовый файл изменён из песочницы")
    else:rep.add("fixtures_unchanged","PASS","fixture_verify","побайтовое сравнение")

def compiler(c,cancel=None,step=None,log=None):
    """Bind builder.build to the sandbox: one process per step, network-less LPAC, own log file."""
    def write(n,b):
        p=c.input/n
        if p.exists():plain(p).unlink()
        put(p,b)
    def run(name,args,timeout):
        for n in ("apple.s","app.o","app.bin"):
            if args[-1]==n and (c.output/n).exists():os.unlink(c.output/n)
        f=c.run/("step-"+name+"-"+uuid.uuid4().hex[:8]+".log");r=c.launch(c.toolchain/"zig.exe",args,timeout=timeout,processes=1,log=f,cancel=cancel)
        data=read(f,8<<20)
        if step:step(name,r)
        if log:log(name,r,data)
        if r["cancelled"]:raise builder.BuildError("cancelled")
        if r["timed_out"]:raise builder.BuildError("compiler_timeout")
        return r["exit_code"],data
    def output(n,limit):plain(c.output,True);return read(c.output/n,limit)
    return write,run,output

def compile_tests(c,rep):
    write,run,output=compiler(c);inc=c.toolchain/"include";info={}
    def timed(name,args,timeout):
        t=time.monotonic();code,log=run(name,args,timeout);info[name]=(code,round(time.monotonic()-t,2));return code,log
    try:
        write("app.c",b"__attribute__((section(\"__TEXT,__start\"),used)) unsigned start(void) { return 0x12345678u; }\n");code,log=timed("zig_compile",builder.compile_args(inc),90)
        rep.check("zig_starts",code==0,"zig_compile","zig clang внутри LPAC, один процесс",None,code,info["zig_compile"][1],"Zig не запустился или вернул ошибку")
        text,_=builder.layout(output("apple.s",1<<20).decode("utf8")) if code==0 else (".err",0);write("layout.s",text.encode())
        code,_=timed("assemble",builder.assemble_args(),60);obj=output("app.o",1<<20) if code==0 else b""
        # movw r0,#0x5678 ; movt r0,#0x1234 exist only since ARMv6T2/ARMv7
        rep.check("armv7_object",obj[:6]==b"\x7fELF\x01\x01" and obj[18:20]==b"\x28\x00" and bytes.fromhex("780605e3340241e3") in obj,"zig_assemble","объект ARM с инструкциями ARMv7 movw/movt",None,code,info["assemble"][1],"в объекте нет кода ARMv7")
        write("link.ld",builder.LINK_LD.encode());code,_=timed("link",["ld.lld","-T","../input/link.ld","app.o","-o","app.bin"],60);elf=output("app.bin",1<<20) if code==0 else b""
        rep.check("armv7_link",elf[:6]==b"\x7fELF\x01\x01" and elf[16:20]==b"\x02\x00\x28\x00" and elf[24:28]==b"\x00\x20\x00\x00","zig_link","zig ld.lld: ELF EXEC, ARM, точка входа 0x2000",None,code,info["link"][1],"линковка не удалась")
        t=time.monotonic();meta={"bundle_id":"kz.studio.selftest","name":"Classic Studio Test"}
        r=builder.build(read(HERE/"testapp.c"),meta,inc,write,run,output)
        rep.check("test_ipa",len(r["ipa"])>1000,"ipa","полный цикл: C → Mach-O ARMv7 → IPA, проверка хешей, версии iOS и библиотек",None,0,round(time.monotonic()-t,2))
        try:builder.build(b"int broken( { return zz; }\n",meta,inc,write,run,output);bad=None
        except builder.BuildError as e:bad=e
        rep.check("compiler_error_reported",bool(bad) and bad.kind=="compiler_error" and bad.errors[0].get("line")==1,"zig_compile","намеренная ошибка в C",None,None,None,"ошибка компилятора не распознана")
        return r
    except builder.BuildError as e:rep.add("test_ipa","FAIL","ipa","полный цикл",reason=e.kind)

def crash_test(base,toolchain,windows,rep):
    """Kill the host in the middle of a run: Windows must kill the sandboxed process, and the next start must clean up."""
    x=subprocess.run([sys.executable,"-I","-B",str(HERE/"preflight.py"),"--crash-child",str(base)],capture_output=True,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:pid=int(x.stdout.split()[-1])
    except (IndexError,ValueError):rep.add("host_crash_kills_child","ERROR","crash","аварийное завершение хоста",None,x.returncode,None,"тестовый хост не запустил процесс");return
    api=Container(base,None,windows);from lpac_native import APIs
    k=APIs();h=k.OpenProcess(0x100000,False,pid);dead=not h or k.WaitForSingleObject(h,10000)==0
    if h:k.CloseHandle(h)
    rep.check("host_crash_kills_child",dead,"crash","JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, хост завершён аварийно",None,x.returncode,None,"процесс пережил аварию хоста")
    n=recover(base,toolchain,windows);rep.check("crash_cleanup",n>=1 and not list(base.glob("ledger-*.json")),"crash","журнал ledger: профиль, ACL и папка убраны",None,None,None,"остались следы аварийного запуска")
def crash_child(base):
    c=Container(base,None,Path(os.environ["SystemRoot"]));c.__enter__();put(c.input/"cs_probe.exe",read(HERE/"cs_probe.exe"))
    def running(cc,job,root):print(root,flush=True);os._exit(77)
    c.launch(c.input/"cs_probe.exe",["hang"],timeout=20,running=running)

FLAG_TESTS={"lpac":("lpac_token","lpac_effective"),"appcontainer":("appcontainer","ordinary_appcontainer_control"),"no_capabilities":("no_capabilities",),"native_startup_ok":("native_startup",),
 "private_read_denied":("private_read_denied","traversal_denied","reparse_denied","other_project_denied"),"private_write_denied":("private_write_denied","fixtures_unchanged"),"all_packages_read_denied":("lpac_effective",),
 "input_write_denied":("input_write_denied","fixtures_unchanged"),"sdk_write_denied":("sdk_write_denied",),"output_write_ok":("output_write","input_and_sdk_readable"),"child_lpac":("child_started","child_lpac","child_in_job","child_isolated"),
 "loopback_denied":("control_outside_tcp4","control_outside_tcp6","control_outside_udp4","control_outside_udp6","network_tcp4_denied","network_tcp6_denied","network_udp4_denied","network_udp6_denied","network_external_denied","legacy_transport_denied","winsock_denied_in_appcontainer","dns_denied"),
 "armv7_compile_ok":("zig_starts","armv7_object","compiler_error_reported"),"armv7_link_ok":("armv7_link","test_ipa"),"job_empty":("in_job","hung_process_killed","orphan_killed","compiler_job_single_process","host_crash_kills_child","crash_cleanup"),
 "ordinary_control_ok":("ordinary_appcontainer_control",)}
assert set(FLAG_TESTS)==set(FLAGS)
SECURITY_FLAGS=("lpac","appcontainer","no_capabilities","private_read_denied","private_write_denied","all_packages_read_denied","input_write_denied","sdk_write_denied","output_write_ok","child_lpac","loopback_denied","ordinary_control_ok","native_startup_ok")
def summary(rep):
    r={k:rep.ok(*v) for k,v in FLAG_TESTS.items()};r["version"]=VERSION
    r["stage"]="passed" if all(r[k] for k in FLAGS) and all(t["status"]=="PASS" for t in rep.tests) else "checks_failed";return r

def execute(bridge,toolchain,windows,base=None,ask=True):
    if ask:consent("Полная проверка безопасности "+VERSION+"?\nСоздаст временный профиль AppContainer и искусственные файлы внутри папки проекта. На время проверки даст профилю чтение выделенной папки компилятора. Личные файлы не читаются. Интернет не используется. Займёт около минуты.")
    base=Path(base) if base else build_root(bridge);dest=gate_path(bridge.root);rep=Report();t0=time.time();run_id=uuid.uuid4().hex;tc="";phase="lock"
    with file_lock(base/"sandbox-0511.lock"):
        if dest.exists():plain(dest).unlink() # A previous success never survives a new attempt.
        try:
            phase="recover";recover(base,toolchain,windows)
            phase="toolchain";tc=toolchain_check(toolchain);rep.add("toolchain_pinned","PASS","toolchain","SHA-256 zig.exe и заголовков")
            phase="container"
            with Container(base,toolchain,windows) as c:
                phase="security";security(c,rep)
                if all(rep.ok(*FLAG_TESTS[k]) for k in SECURITY_FLAGS):phase="compile";compile_tests(c,rep)
                else:rep.add("test_ipa","NOT_RUN","ipa","полный цикл",reason="компиляция не запускалась: не пройдена изоляция")
            rep.check("cleanup",not c.warning,"cleanup","профиль, ACL и папка запуска удалены",None,None,None,"остались следы запуска")
            phase="crash";crash_test(base,toolchain,windows,rep)
        except NativeError as e:rep.add("run_"+phase,"ERROR",e.stage,"хост",e.code,reason="этап остановлен: "+e.stage)
        except Exception as e:rep.add("run_"+phase,"ERROR",phase,"хост",getattr(e,"winerror",None),reason=type(e).__name__)
    done={t["name"] for t in rep.tests}
    for names in FLAG_TESTS.values():
        for n in names:
            if n not in done:done.add(n);rep.add(n,"NOT_RUN","—","—",reason="до этой проверки не дошли")
    r=summary(rep);full={**r,"run":run_id,"time":t0,"seconds":round(time.time()-t0,1),"windows":platform.version(),"config":config_digest(bridge.root,tc),"tests":rep.tests}
    atomic_json(dest,full);return full

def text(r):
    n={s:sum(t["status"]==s for t in r["tests"]) for s in ("PASS","FAIL","ERROR","NOT_RUN")}
    a=["Classic Studio MCP "+r["version"]+" — проверка безопасности","Windows "+r["windows"]+", "+str(r["seconds"])+" с","Итог: "+("ПРОЙДЕНО, сборка разрешена" if r["stage"]=="passed" else "НЕ ПРОЙДЕНО, сборка заблокирована"),"PASS %(PASS)d · FAIL %(FAIL)d · ERROR %(ERROR)d · NOT_RUN %(NOT_RUN)d"%n,""]
    for t in r["tests"]:
        w=t["windows_error"];a.append("%-8s %-34s %s%s%s"%(t["status"],t["name"],t["mechanism"]+(" · этап "+t["stage"] if t["stage"].startswith("afd_") else ""),"" if w in (None,0) else " · код "+(hex(w) if w>99999 else str(w)),"" if not t["reason"] else " · "+t["reason"]))
    return "\n".join(a)+"\n"

def main():
    if os.name!="nt":sys.exit("Только Windows. Сборка остаётся заблокированной.")
    if len(sys.argv)==3 and sys.argv[1]=="--crash-child":crash_child(Path(sys.argv[2]))
    sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    loc=os.environ.get("LOCALAPPDATA");win=os.environ.get("SystemRoot")
    if not loc or not win:sys.exit("Нет путей Windows")
    try:
        b=Bridge(Path(loc)/"ClassicStudio"/"v2"/"Projects");r=execute(b,HERE/"toolchain",Path(win),ask="--yes-synthetic" not in sys.argv)
        reports=HERE.parent/"mcp-reports" if HERE.name.startswith("mcp-") else HERE/"mcp-reports";reports.mkdir(exist_ok=True)
        stamp=time.strftime("%Y%m%d-%H%M%S");put(reports/("security-"+stamp+".txt"),text(r).encode("utf8"));put(reports/("security-"+stamp+".json"),json.dumps(r,ensure_ascii=False,indent=1).encode("utf8"))
        print(text(r));print(json.dumps({k:v for k,v in r.items() if k in FLAGS or k in ("stage","version")},sort_keys=True));print("Отчёт: mcp-reports\\security-"+stamp+".txt")
        sys.exit(0 if r["stage"]=="passed" else 2)
    except (Denied,TimeoutError) as e:sys.exit(str(e))
if __name__=="__main__":main()
