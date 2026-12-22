"""Local LPAC fixture launcher. No command interface is exported to MCP."""
import ctypes as C
from ctypes import wintypes as W
import os,subprocess,time
from pathlib import Path

P=C.c_void_p
SIZE=C.c_size_t
DWORD=W.DWORD
HANDLE=W.HANDLE
class NativeError(Exception):
    def __init__(self,stage,code=0):
        self.stage=stage;self.code=int(code)
        super().__init__(stage)

class STARTUPINFO(C.Structure):
    _fields_=[("cb",DWORD),("lpReserved",W.LPWSTR),("lpDesktop",W.LPWSTR),("lpTitle",W.LPWSTR),
              *[(n,DWORD) for n in ("dwX","dwY","dwXSize","dwYSize","dwXCountChars","dwYCountChars","dwFillAttribute","dwFlags")],
              ("wShowWindow",W.WORD),("cbReserved2",W.WORD),("lpReserved2",P),
              ("hStdInput",HANDLE),("hStdOutput",HANDLE),("hStdError",HANDLE)]
class STARTUPINFOEX(C.Structure):
    _fields_=[("StartupInfo",STARTUPINFO),("lpAttributeList",P)]
class PROCESS_INFORMATION(C.Structure):
    _fields_=[("hProcess",HANDLE),("hThread",HANDLE),("dwProcessId",DWORD),("dwThreadId",DWORD)]
class SECURITY_CAPABILITIES(C.Structure):
    _fields_=[("AppContainerSid",P),("Capabilities",P),("CapabilityCount",DWORD),("Reserved",DWORD)]
class BASIC_LIMIT(C.Structure):
    _fields_=[("PerProcessUserTimeLimit",C.c_longlong),("PerJobUserTimeLimit",C.c_longlong),("LimitFlags",DWORD),
              ("MinimumWorkingSetSize",SIZE),("MaximumWorkingSetSize",SIZE),("ActiveProcessLimit",DWORD),
              ("Affinity",SIZE),("PriorityClass",DWORD),("SchedulingClass",DWORD)]
class IO_COUNTERS(C.Structure):
    _fields_=[(n,C.c_ulonglong) for n in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
class EXTENDED_LIMIT(C.Structure):
    _fields_=[("BasicLimitInformation",BASIC_LIMIT),("IoInfo",IO_COUNTERS),("ProcessMemoryLimit",SIZE),("JobMemoryLimit",SIZE),("PeakProcessMemoryUsed",SIZE),("PeakJobMemoryUsed",SIZE)]
class ACCOUNTING(C.Structure):
    _fields_=[(n,C.c_longlong) for n in ("TotalUserTime","TotalKernelTime","ThisPeriodTotalUserTime","ThisPeriodTotalKernelTime")]+[(n,DWORD) for n in ("TotalPageFaultCount","TotalProcesses","ActiveProcesses","TotalTerminatedProcesses")]

class APIs:
    def __init__(self):
        if os.name!="nt":raise NativeError("windows_only")
        self.k=C.WinDLL("kernel32",use_last_error=True)
        self.a=C.WinDLL("advapi32",use_last_error=True)
        self.u=C.WinDLL("userenv",use_last_error=True)
        def bind(lib,n,r,*args):
            f=getattr(lib,n);f.restype=r;f.argtypes=list(args);setattr(self,n,f)
        H=HANDLE;D=DWORD;B=W.BOOL;S=W.LPCWSTR
        bind(self.k,"InitializeProcThreadAttributeList",B,P,D,D,C.POINTER(SIZE))
        bind(self.k,"UpdateProcThreadAttribute",B,P,D,SIZE,P,SIZE,P,P)
        bind(self.k,"DeleteProcThreadAttributeList",None,P)
        bind(self.k,"CreateProcessW",B,S,W.LPWSTR,P,P,B,D,P,S,P,C.POINTER(PROCESS_INFORMATION))
        bind(self.k,"CreateJobObjectW",H,P,S)
        bind(self.k,"SetInformationJobObject",B,H,C.c_int,P,D)
        bind(self.k,"AssignProcessToJobObject",B,H,H)
        bind(self.k,"QueryInformationJobObject",B,H,C.c_int,P,D,P)
        bind(self.k,"TerminateJobObject",B,H,W.UINT)
        bind(self.k,"TerminateProcess",B,H,W.UINT)
        bind(self.k,"ResumeThread",D,H)
        bind(self.k,"WaitForSingleObject",D,H,D)
        bind(self.k,"GetExitCodeProcess",B,H,C.POINTER(D))
        bind(self.k,"CloseHandle",B,H)
        bind(self.k,"LocalFree",P,P)
        bind(self.a,"OpenProcessToken",B,H,D,C.POINTER(H))
        bind(self.a,"GetTokenInformation",B,H,C.c_int,P,D,C.POINTER(D))
        bind(self.a,"EqualSid",B,P,P)
        bind(self.a,"ConvertSidToStringSidW",B,P,C.POINTER(W.LPWSTR))
        bind(self.a,"FreeSid",P,P)
        bind(self.u,"CreateAppContainerProfile",C.c_long,S,S,S,P,D,C.POINTER(P))
        bind(self.u,"DeleteAppContainerProfile",C.c_long,S)
    def ok(self,value,stage):
        if not value:raise NativeError(stage,C.get_last_error())
        return value
    def token(self,process,sid=None):
        h=HANDLE()
        self.ok(self.OpenProcessToken(process,8,C.byref(h)),"token_open")
        try:
            def query(n,size):
                b=C.create_string_buffer(size);used=DWORD()
                self.ok(self.GetTokenInformation(h,n,b,size,C.byref(used)),"token_class_"+str(n))
                return b
            def number(n):return DWORD.from_buffer_copy(query(n,4)).value
            app=number(29)==1
            try:
                lpac=number(46)==1
            except NativeError as e:
                if e.stage!="token_class_46" or e.code not in (50,87):raise
                lpac=None
            caps=DWORD.from_buffer_copy(query(30,4096)[:4]).value==0
            if sid:
                b=query(31,4096);actual=P.from_buffer(b).value
                if not actual or not self.EqualSid(sid,actual):raise NativeError("sid_mismatch")
            return {"lpac":app and lpac is not False,"no_capabilities":caps,"token_lpac_unavailable":lpac is None,"appcontainer":app}
        finally:self.CloseHandle(h)
    def profile(self,name):
        sid=P();hr=self.CreateAppContainerProfile(name,name,"Classic Studio local fixture",None,0,C.byref(sid))
        if hr!=0:raise NativeError("profile_create",hr & 0xffffffff)
        return sid
    def sid_text(self,sid):
        out=W.LPWSTR()
        self.ok(self.ConvertSidToStringSidW(sid,C.byref(out)),"sid_convert")
        try:return out.value
        finally:self.LocalFree(C.cast(out,P))
    def launch(self,sid,exe,script,work,env,report,timeout=240,control=False,native=False,args=()):
        # No inherited handles, no shell, suspended until token and Job verified.
        size=SIZE()
        self.InitializeProcThreadAttributeList(None,1 if control else 2,0,C.byref(size))
        if not 0<size.value<1024*1024:raise NativeError("attribute_size")
        buf=C.create_string_buffer(size.value)
        self.ok(self.InitializeProcThreadAttributeList(buf,1 if control else 2,0,C.byref(size)),"attribute_init")
        pi=PROCESS_INFORMATION();job=None;assigned=False
        try:
            caps=SECURITY_CAPABILITIES(sid,None,0,0);policy=DWORD(0 if control else 1)
            self.ok(self.UpdateProcThreadAttribute(buf,0,0x20009,C.byref(caps),C.sizeof(caps),None,None),"security_capabilities")
            if not control:
                self.ok(self.UpdateProcThreadAttribute(buf,0,0x2000f,C.byref(policy),C.sizeof(policy),None,None),"lpac_policy")
            si=STARTUPINFOEX();si.StartupInfo.cb=C.sizeof(si);si.lpAttributeList=C.cast(buf,P)
            command=C.create_unicode_buffer(subprocess.list2cmdline(([str(exe),*args] if native else [str(exe),"-I","-B",str(script)])))
            environment=C.create_unicode_buffer("\0".join(k+"="+v for k,v in sorted(env.items(),key=lambda x:x[0].upper()))+"\0\0")
            job=self.ok(self.CreateJobObjectW(None,None),"job_create")
            limits=EXTENDED_LIMIT();limits.BasicLimitInformation.LimitFlags=0x2000|0x8
            limits.BasicLimitInformation.ActiveProcessLimit=16
            self.ok(self.SetInformationJobObject(job,9,C.byref(limits),C.sizeof(limits)),"job_limits")
            self.ok(self.CreateProcessW(str(exe),command,None,None,False,0x80000|0x400|0x4|0x08000000,environment,str(work),C.byref(si),C.byref(pi)),"launch")
            report.update(self.token(pi.hProcess,sid))
            if not all(report[k] for k in (("appcontainer","no_capabilities") if control else ("lpac","no_capabilities"))):raise NativeError("token_not_lpac")
            self.ok(self.AssignProcessToJobObject(job,pi.hProcess),"job_assign");assigned=True
            if self.ResumeThread(pi.hThread)!=1:raise NativeError("resume")
            status=self.WaitForSingleObject(pi.hProcess,timeout*1000)
            if status!=0:raise NativeError("probe_timeout" if status==258 else "wait",status)
            code=DWORD()
            self.ok(self.GetExitCodeProcess(pi.hProcess,C.byref(code)),"exit_code")
            if code.value:raise NativeError("probe_process_failed",code.value)
        finally:
            try:
                if pi.hProcess and not assigned:
                    self.TerminateProcess(pi.hProcess,1)
                    self.WaitForSingleObject(pi.hProcess,5000)
                if job:
                    # Never leave child processes running, even on normal exit.
                    self.TerminateJobObject(job,1)
                    until=time.monotonic()+5
                    while time.monotonic()<until:
                        accounting=ACCOUNTING()
                        if self.QueryInformationJobObject(job,1,C.byref(accounting),C.sizeof(accounting),None) and accounting.ActiveProcesses==0:
                            report["job_empty"]=True;break
                        time.sleep(.1)
            finally:
                if pi.hThread:self.CloseHandle(pi.hThread)
                if pi.hProcess:self.CloseHandle(pi.hProcess)
                if job:self.CloseHandle(job)
                self.DeleteProcThreadAttributeList(buf)
        if not report.get("job_empty"):raise NativeError("job_not_empty")
