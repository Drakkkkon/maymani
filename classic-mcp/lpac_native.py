"""Trusted host side of the build sandbox (Windows): LPAC token, Job Object, ACLs. No command interface is exported to MCP."""
import ctypes as C
from ctypes import wintypes as W
import json,os,re,stat,subprocess,time,uuid
from pathlib import Path

P=C.c_void_p;SIZE=C.c_size_t;DWORD=W.DWORD;HANDLE=W.HANDLE
AAP="*S-1-15-2-1";ARAP="*S-1-15-2-2"
class NativeError(Exception):
    def __init__(self,stage,code=0):
        self.stage=stage;self.code=int(code);super().__init__(stage)

class STARTUPINFO(C.Structure):
    _fields_=[("cb",DWORD),("lpReserved",W.LPWSTR),("lpDesktop",W.LPWSTR),("lpTitle",W.LPWSTR),
              *[(n,DWORD) for n in ("dwX","dwY","dwXSize","dwYSize","dwXCountChars","dwYCountChars","dwFillAttribute","dwFlags")],
              ("wShowWindow",W.WORD),("cbReserved2",W.WORD),("lpReserved2",P),("hStdInput",HANDLE),("hStdOutput",HANDLE),("hStdError",HANDLE)]
class STARTUPINFOEX(C.Structure):_fields_=[("StartupInfo",STARTUPINFO),("lpAttributeList",P)]
class PROCESS_INFORMATION(C.Structure):_fields_=[("hProcess",HANDLE),("hThread",HANDLE),("dwProcessId",DWORD),("dwThreadId",DWORD)]
class SECURITY_CAPABILITIES(C.Structure):_fields_=[("AppContainerSid",P),("Capabilities",P),("CapabilityCount",DWORD),("Reserved",DWORD)]
class SECURITY_ATTRIBUTES(C.Structure):_fields_=[("nLength",DWORD),("lpSecurityDescriptor",P),("bInheritHandle",W.BOOL)]
class BASIC_LIMIT(C.Structure):
    _fields_=[("PerProcessUserTimeLimit",C.c_longlong),("PerJobUserTimeLimit",C.c_longlong),("LimitFlags",DWORD),
              ("MinimumWorkingSetSize",SIZE),("MaximumWorkingSetSize",SIZE),("ActiveProcessLimit",DWORD),("Affinity",SIZE),("PriorityClass",DWORD),("SchedulingClass",DWORD)]
class IO_COUNTERS(C.Structure):
    _fields_=[(n,C.c_ulonglong) for n in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
class EXTENDED_LIMIT(C.Structure):
    _fields_=[("BasicLimitInformation",BASIC_LIMIT),("IoInfo",IO_COUNTERS),("ProcessMemoryLimit",SIZE),("JobMemoryLimit",SIZE),("PeakProcessMemoryUsed",SIZE),("PeakJobMemoryUsed",SIZE)]
class ACCOUNTING(C.Structure):
    _fields_=[(n,C.c_longlong) for n in ("TotalUserTime","TotalKernelTime","ThisPeriodTotalUserTime","ThisPeriodTotalKernelTime")]+[(n,DWORD) for n in ("TotalPageFaultCount","TotalProcesses","ActiveProcesses","TotalTerminatedProcesses")]
class PIDLIST(C.Structure):_fields_=[("Assigned",DWORD),("Count",DWORD),("Ids",SIZE*64)]
class GENERIC_MAPPING(C.Structure):_fields_=[(n,DWORD) for n in ("Read","Write","Execute","All")]

def attribute_names(buf,n):
    """Names of TOKEN_SECURITY_ATTRIBUTES_INFORMATION. Every pointer must stay inside the returned buffer."""
    base=C.addressof(buf)
    if n<16:return []
    count=DWORD.from_buffer_copy(buf,4).value;ptr=C.c_ulonglong.from_buffer_copy(buf,8).value
    if count==0:return []
    if count>64 or ptr<base or ptr+count*40>base+n:raise NativeError("token_attributes_bounds")
    out=[]
    for i in range(count):
        o=ptr-base+i*40;length=W.WORD.from_buffer_copy(buf,o).value;q=C.c_ulonglong.from_buffer_copy(buf,o+8).value
        if length%2 or q<base or q+length>base+n:raise NativeError("token_attributes_bounds")
        out.append(buf.raw[q-base:q-base+length].decode("utf-16-le","replace"))
    return out

class APIs:
    def __init__(self):
        if os.name!="nt":raise NativeError("windows_only")
        if C.sizeof(P)!=8:raise NativeError("x64_python_required")
        self.k=C.WinDLL("kernel32",use_last_error=True);self.a=C.WinDLL("advapi32",use_last_error=True);self.u=C.WinDLL("userenv",use_last_error=True)
        def bind(lib,n,r,*args):
            f=getattr(lib,n);f.restype=r;f.argtypes=list(args);setattr(self,n,f)
        H=HANDLE;D=DWORD;B=W.BOOL;S=W.LPCWSTR;k=self.k;a=self.a;PP=C.POINTER
        bind(k,"InitializeProcThreadAttributeList",B,P,D,D,PP(SIZE));bind(k,"UpdateProcThreadAttribute",B,P,D,SIZE,P,SIZE,P,P);bind(k,"DeleteProcThreadAttributeList",None,P)
        bind(k,"CreateProcessW",B,S,W.LPWSTR,P,P,B,D,P,S,P,PP(PROCESS_INFORMATION))
        bind(k,"CreateJobObjectW",H,P,S);bind(k,"SetInformationJobObject",B,H,C.c_int,P,D);bind(k,"AssignProcessToJobObject",B,H,H);bind(k,"IsProcessInJob",B,H,H,PP(B))
        bind(k,"QueryInformationJobObject",B,H,C.c_int,P,D,P);bind(k,"TerminateJobObject",B,H,W.UINT);bind(k,"TerminateProcess",B,H,W.UINT)
        bind(k,"ResumeThread",D,H);bind(k,"WaitForSingleObject",D,H,D);bind(k,"GetExitCodeProcess",B,H,PP(D));bind(k,"OpenProcess",H,D,B,D)
        bind(k,"CloseHandle",B,H);bind(k,"LocalFree",P,P);bind(k,"CreateFileW",H,S,D,D,P,D,D,H)
        bind(a,"OpenProcessToken",B,H,D,PP(H));bind(a,"GetTokenInformation",B,H,C.c_int,P,D,PP(D));bind(a,"DuplicateTokenEx",B,H,D,P,C.c_int,C.c_int,PP(H))
        bind(a,"AccessCheck",B,P,H,D,PP(GENERIC_MAPPING),P,PP(D),PP(D),PP(B));bind(a,"ConvertStringSecurityDescriptorToSecurityDescriptorW",B,S,D,PP(P),PP(D))
        bind(a,"EqualSid",B,P,P);bind(a,"ConvertSidToStringSidW",B,P,PP(W.LPWSTR));bind(a,"FreeSid",P,P)
        bind(self.u,"CreateAppContainerProfile",C.c_long,S,S,S,P,D,PP(P));bind(self.u,"DeleteAppContainerProfile",C.c_long,S)
    def ok(self,value,stage):
        if not value:raise NativeError(stage,C.get_last_error())
        return value
    def access(self,imp,sddl):
        """Kernel access decision for this very token against an in-memory descriptor (documented AccessCheck)."""
        sd=P();self.ok(self.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl,1,C.byref(sd),None),"sddl")
        try:
            m=GENERIC_MAPPING(1,2,4,7);priv=C.create_string_buffer(1024);n=DWORD(1024);got=DWORD();yes=W.BOOL()
            self.ok(self.AccessCheck(sd,imp,1,C.byref(m),priv,C.byref(n),C.byref(got),C.byref(yes)),"access_check")
            return bool(yes.value) and got.value==1
        finally:self.LocalFree(sd)
    def token(self,process,sid=None):
        h=HANDLE();self.ok(self.OpenProcessToken(process,10,C.byref(h)),"token_open")
        imp=HANDLE()
        try:
            def query(n,size):
                b=C.create_string_buffer(size);used=DWORD();self.ok(self.GetTokenInformation(h,n,b,size,C.byref(used)),"token_class_"+str(n));return b,used.value
            r={"appcontainer":DWORD.from_buffer_copy(query(29,4)[0]).value==1,"no_capabilities":DWORD.from_buffer_copy(query(30,4096)[0]).value==0}
            # Class 46 is refused for user mode by Windows itself (87 for every token), so it can neither prove nor disprove LPAC.
            b=C.create_string_buffer(4);used=DWORD();ok=self.GetTokenInformation(h,46,b,4,C.byref(used))
            r["token_class46_error"]=0 if ok else C.get_last_error()
            if ok and DWORD.from_buffer_copy(b).value==0 and r["appcontainer"]:r["class46_says_no"]=True
            b,n=query(39,8192);r["noallapppkg"]="WIN://NOALLAPPPKG" in attribute_names(b,n)
            self.ok(self.DuplicateTokenEx(h,8,None,1,2,C.byref(imp)),"token_duplicate")
            o="O:SYG:SYD:(A;;1;;;WD)"
            r["kernel_everyone_only_denied"]=not self.access(imp,o)
            r["kernel_all_packages_denied"]=not self.access(imp,o+"(A;;1;;;AC)")
            r["kernel_restricted_packages_granted"]=self.access(imp,o+"(A;;1;;;S-1-15-2-2)")
            b,_=query(25,256);q=P.from_buffer(b).value;t=W.LPWSTR();self.ok(self.ConvertSidToStringSidW(q,C.byref(t)),"sid_convert")
            r["low_integrity"]=t.value=="S-1-16-4096";self.LocalFree(C.cast(t,P))
            if sid:
                b,_=query(31,4096);actual=P.from_buffer(b).value
                if not actual or not self.EqualSid(sid,actual):raise NativeError("sid_mismatch")
                r["container_sid_match"]=True
            r["lpac"]=lpac_from(r)
            return r
        finally:
            if imp:self.CloseHandle(imp)
            self.CloseHandle(h)
    def profile(self,name):
        sid=P();hr=self.CreateAppContainerProfile(name,name,"Classic Studio build sandbox",None,0,C.byref(sid))
        if hr!=0:raise NativeError("profile_create",hr & 0xffffffff)
        return sid
    def sid_text(self,sid):
        out=W.LPWSTR();self.ok(self.ConvertSidToStringSidW(sid,C.byref(out)),"sid_convert")
        try:return out.value
        finally:self.LocalFree(C.cast(out,P))

def lpac_from(r):
    """LPAC token type: all independent facts must agree. Behaviour on real files is reported separately."""
    return all(r.get(k) is True for k in ("appcontainer","noallapppkg","kernel_everyone_only_denied","kernel_all_packages_denied","kernel_restricted_packages_granted")) and not r.get("class46_says_no")

def reparse(p):
    s=p.lstat();return stat.S_ISLNK(s.st_mode) or bool(getattr(s,"st_file_attributes",0)&1024)

def remove_tree(p):
    """Delete only our own run directory; links and junctions are removed as links, never entered."""
    if reparse(p):
        try:os.rmdir(p)
        except OSError:os.unlink(p)
        return
    if p.is_dir():
        for x in list(p.iterdir()):remove_tree(x)
        p.rmdir()
    else:p.unlink()

RUN=re.compile(r"run-[a-f0-9]{32}\Z");NAME=re.compile(r"ClassicStudio\.Build\.[a-f0-9]{32}\Z");SID=re.compile(r"S-1-15-2(-\d{1,10}){7}\Z")

class Container:
    """One disposable AppContainer profile and one new run directory. Grants are written to a ledger first, so a crash is cleaned later."""
    def __init__(self,base,toolchain,windows,keep=False):
        self.base=Path(base);self.toolchain=Path(toolchain) if toolchain else None;self.windows=Path(windows);self.keep=keep
        self.warning=False;self.sid=None;self.api=None;self.cancel=None
    def icacls(self,path,*args):
        if path!=self.toolchain and path!=self.run and self.run not in path.parents:raise NativeError("acl_scope")
        if reparse(path):raise NativeError("acl_link")
        try:x=subprocess.run([str(self.windows/"System32"/"icacls.exe"),str(path),*args,"/Q"],capture_output=True,timeout=120,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except (OSError,subprocess.TimeoutExpired):raise NativeError("acl_unavailable")
        if x.returncode:raise NativeError("acl_failed",x.returncode)
    def __enter__(self):
        self.api=APIs();n=uuid.uuid4().hex;self.name="ClassicStudio.Build."+n;self.run=self.base/("run-"+n);self.run.mkdir()
        self.input=self.run/"input";self.output=self.run/"output";self.ledger=self.base/("ledger-"+n+".json")
        self.input.mkdir();self.output.mkdir()
        try:
            self.sid=self.api.profile(self.name);self.sidtext=self.api.sid_text(self.sid);t="*"+self.sidtext
            with self.ledger.open("x",encoding="ascii") as f:
                json.dump({"name":self.name,"sid":self.sidtext,"run":self.run.name},f);f.flush();os.fsync(f.fileno())
            self.icacls(self.run,"/grant:r",t+":(RX)");self.icacls(self.input,"/grant:r",t+":(OI)(CI)(RX)")
            self.icacls(self.output,"/grant:r",t+":(OI)(CI)(M)");self.icacls(self.output,"/setintegritylevel","(OI)(CI)L")
            if self.toolchain:self.icacls(self.toolchain,"/grant:r",t+":(OI)(CI)(RX)")
        except BaseException:
            self.close();raise
        return self
    def close(self):
        if self.sid:
            if self.toolchain:
                try:self.icacls(self.toolchain,"/remove:g","*"+self.sidtext)
                except Exception:self.warning=True
            self.api.FreeSid(self.sid);self.sid=None
            if self.api.DeleteAppContainerProfile(self.name)!=0:self.warning=True
        if not self.keep:
            try:remove_tree(self.run)
            except OSError:self.warning=True
        if not self.warning and self.ledger.exists():self.ledger.unlink()
    def __exit__(self,*a):self.close();return False
    def env(self,**extra):
        # Synthetic profile paths only: no host PATH, user name, tokens or caches are inherited.
        o=str(self.output);w=str(self.windows)
        return {"SystemRoot":w,"WINDIR":w,"PATH":w+"\\System32","TEMP":o,"TMP":o,"USERPROFILE":o,"LOCALAPPDATA":o,"APPDATA":o,"ZIG_GLOBAL_CACHE_DIR":o+"\\zig-global","ZIG_LOCAL_CACHE_DIR":o+"\\zig-local",**extra}
    def launch(self,exe,args=(),timeout=60,processes=1,lpac=True,log=None,cancel=None,running=None,env=None):
        """Suspended start -> token verified by the host -> Job assigned -> resume. Every exit path empties the Job."""
        cancel=cancel or self.cancel;api=self.api;r={"exit_code":None,"timed_out":False,"cancelled":False,"job_empty":False};t0=time.monotonic()
        handles=[];n=3 if lpac else 2;size=SIZE();api.InitializeProcThreadAttributeList(None,n,0,C.byref(size))
        if not 0<size.value<1<<20:raise NativeError("attribute_size")
        buf=C.create_string_buffer(size.value);api.ok(api.InitializeProcThreadAttributeList(buf,n,0,C.byref(size)),"attribute_init")
        pi=PROCESS_INFORMATION();job=None;assigned=False
        def fopen(path,access,mode):
            sa=SECURITY_ATTRIBUTES(C.sizeof(SECURITY_ATTRIBUTES),None,True);h=api.CreateFileW(str(path),access,1,C.byref(sa),mode,128,None)
            if h in (None,C.c_void_p(-1).value):raise NativeError("stdio",C.get_last_error())
            handles.append(h);return h
        try:
            caps=SECURITY_CAPABILITIES(self.sid,None,0,0);policy=DWORD(1)
            api.ok(api.UpdateProcThreadAttribute(buf,0,0x20009,C.byref(caps),C.sizeof(caps),None,None),"security_capabilities")
            if lpac:api.ok(api.UpdateProcThreadAttribute(buf,0,0x2000f,C.byref(policy),C.sizeof(policy),None,None),"lpac_policy")
            # Exactly two inheritable handles: NUL for input and one host-created log file.
            hin=fopen("NUL",0x80000000,3);hout=fopen(log or "NUL",0x40000000,1 if log else 3)
            hl=(HANDLE*2)(hin,hout);api.ok(api.UpdateProcThreadAttribute(buf,0,0x20002,hl,C.sizeof(hl),None,None),"handle_list")
            si=STARTUPINFOEX();si.StartupInfo.cb=C.sizeof(si);si.lpAttributeList=C.cast(buf,P);si.StartupInfo.dwFlags=0x100
            si.StartupInfo.hStdInput=hin;si.StartupInfo.hStdOutput=hout;si.StartupInfo.hStdError=hout
            command=C.create_unicode_buffer(subprocess.list2cmdline([str(exe),*args]));e=env or self.env()
            environment=C.create_unicode_buffer("\0".join(k+"="+v for k,v in sorted(e.items(),key=lambda x:x[0].upper()))+"\0\0")
            job=api.ok(api.CreateJobObjectW(None,None),"job_create")
            lim=EXTENDED_LIMIT();lim.BasicLimitInformation.LimitFlags=0x2000|0x8|0x200|0x400;lim.BasicLimitInformation.ActiveProcessLimit=processes;lim.JobMemoryLimit=3<<30
            api.ok(api.SetInformationJobObject(job,9,C.byref(lim),C.sizeof(lim)),"job_limits")
            ui=DWORD(0xff);api.ok(api.SetInformationJobObject(job,4,C.byref(ui),4),"job_ui_limits")
            api.ok(api.CreateProcessW(str(exe),command,None,None,True,0x80000|0x400|0x4|0x08000000,environment,str(self.output),C.byref(si),C.byref(pi)),"launch")
            r["token"]=api.token(pi.hProcess,self.sid);r["pid"]=pi.dwProcessId
            if not (r["token"]["appcontainer"] and r["token"]["no_capabilities"] and r["token"]["lpac"] is lpac):raise NativeError("token_not_expected")
            api.ok(api.AssignProcessToJobObject(job,pi.hProcess),"job_assign");assigned=True
            if api.ResumeThread(pi.hThread)!=1:raise NativeError("resume",C.get_last_error())
            until=t0+timeout
            while True:
                w=api.WaitForSingleObject(pi.hProcess,100)
                if w==0:break
                if w!=258:raise NativeError("wait",C.get_last_error())
                if cancel and cancel():r["cancelled"]=True;break
                if time.monotonic()>=until:r["timed_out"]=True;break
                if running:running(self,job,pi.dwProcessId)
            if not (r["cancelled"] or r["timed_out"]):
                code=DWORD();api.ok(api.GetExitCodeProcess(pi.hProcess,C.byref(code)),"exit_code");r["exit_code"]=code.value
            r["left_in_job"]=len(self.pids(job))
        finally:
            try:
                if pi.hProcess and not assigned:api.TerminateProcess(pi.hProcess,1);api.WaitForSingleObject(pi.hProcess,5000)
                if job:
                    api.TerminateJobObject(job,1);until=time.monotonic()+10
                    while time.monotonic()<until:
                        acc=ACCOUNTING()
                        if api.QueryInformationJobObject(job,1,C.byref(acc),C.sizeof(acc),None) and acc.ActiveProcesses==0:
                            r["job_empty"]=True;r["processes_total"]=acc.TotalProcesses;break
                        time.sleep(.05)
            finally:
                for h in (pi.hThread,pi.hProcess,job,*handles):
                    if h:api.CloseHandle(h)
                api.DeleteProcThreadAttributeList(buf)
        r["seconds"]=round(time.monotonic()-t0,2)
        if not r["job_empty"]:raise NativeError("job_not_empty")
        return r
    def pids(self,job):
        x=PIDLIST()
        if not self.api.QueryInformationJobObject(job,3,C.byref(x),C.sizeof(x),None):raise NativeError("job_pids",C.get_last_error())
        return [int(x.Ids[i]) for i in range(min(x.Count,64))]
    def inspect(self,job,pid):
        """The host looks at a descendant itself, it does not ask it."""
        h=self.api.OpenProcess(0x1000,False,pid)
        if not h:raise NativeError("child_open",C.get_last_error())
        try:
            r=self.api.token(h,self.sid);inside=W.BOOL();self.api.ok(self.api.IsProcessInJob(h,job,C.byref(inside)),"child_job");r["in_our_job"]=bool(inside.value);return r
        finally:self.api.CloseHandle(h)

def recover(base,toolchain,windows):
    """Finish the cleanup of runs whose host process died. Only names from our own ledger that pass strict patterns."""
    done=0
    for f in list(Path(base).glob("ledger-*.json")):
        if reparse(f) or f.stat().st_size>1024:raise NativeError("ledger_invalid")
        v=json.loads(f.read_text("ascii"))
        if set(v)!={"name","sid","run"} or not NAME.fullmatch(v["name"]) or not SID.fullmatch(v["sid"]) or not RUN.fullmatch(v["run"]):raise NativeError("ledger_invalid")
        c=Container(base,toolchain,windows);c.api=APIs();c.run=Path(base)/v["run"];ok=True
        if toolchain and Path(toolchain).exists():
            try:c.icacls(Path(toolchain),"/remove:g","*"+v["sid"])
            except NativeError:ok=False
        if c.api.DeleteAppContainerProfile(v["name"])!=0:ok=False
        if c.run.exists():
            try:remove_tree(c.run)
            except OSError:ok=False
        if ok:f.unlink();done+=1
    return done
