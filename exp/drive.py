import sys,os,subprocess,uuid,platform,ctypes as C
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import lpac_native as N
P=C.c_void_p
print(platform.version(),sys.getwindowsversion())
class SAA(C.Structure):_fields_=[("Sid",P),("Attributes",C.c_uint)]
api=N.APIs();cv=api.a.ConvertStringSidToSidW;cv.argtypes=[C.c_wchar_p,C.POINTER(P)]
RR="S-1-15-3-1024-1065365936-1281604716-3511738428-1654721687-432734479-3232135806-4053264122-3456934681"
def go(label,lpac,caps,flags,exp):
    d=Path(os.environ["RUNNER_TEMP"])/("x"+uuid.uuid4().hex);i=d/"input";o=d/"output";i.mkdir(parents=True);o.mkdir()
    (i/"exp.exe").write_bytes(Path(exp).read_bytes());nm="CSx."+uuid.uuid4().hex;sid=api.profile(nm);t="*"+api.sid_text(sid)
    for a in ([str(d),"/grant:r",t+":(RX)"],[str(i),"/grant:r",t+":(OI)(CI)(RX)"],[str(o),"/grant:r",t+":(OI)(CI)(M)"],[str(o),"/setintegritylevel","(OI)(CI)L"]):subprocess.run(["icacls",*a],check=True,capture_output=True)
    ar=(SAA*4)()
    for k,c in enumerate(caps):
        p=P();assert cv(c,C.byref(p));ar[k].Sid=p;ar[k].Attributes=4
    sc=N.SECURITY_CAPABILITIES(sid,C.cast(ar,P) if caps else None,len(caps),0)
    n=2 if lpac else 1;size=N.SIZE();api.InitializeProcThreadAttributeList(None,n,0,C.byref(size));b=C.create_string_buffer(size.value)
    api.ok(api.InitializeProcThreadAttributeList(b,n,0,C.byref(size)),"i");api.ok(api.UpdateProcThreadAttribute(b,0,0x20009,C.byref(sc),C.sizeof(sc),None,None),"s")
    pol=C.c_uint(1)
    if lpac:api.ok(api.UpdateProcThreadAttribute(b,0,0x2000f,C.byref(pol),4,None,None),"l")
    si=N.STARTUPINFOEX();si.StartupInfo.cb=C.sizeof(si);si.lpAttributeList=C.cast(b,P);pi=N.PROCESS_INFORMATION()
    env="\0".join(sorted(["SystemRoot=C:\\Windows","PATH=C:\\Windows\\System32","TEMP="+str(o),"TMP="+str(o),"LOCALAPPDATA="+str(o),"USERPROFILE="+str(o),"APPDATA="+str(o)]))+"\0\0"
    e=str(i/"exp.exe");api.ok(api.CreateProcessW(e,C.create_unicode_buffer('"%s" -p'%e),None,None,False,0x80400|flags,C.create_unicode_buffer(env),str(o),C.byref(si),C.byref(pi)),"launch")
    w=api.WaitForSingleObject(pi.hProcess,100000);c=C.c_uint();api.GetExitCodeProcess(pi.hProcess,C.cast(C.byref(c),C.POINTER(N.DWORD)));api.TerminateProcess(pi.hProcess,1)
    print("=====",label,"wait",w,"exit",hex(c.value));f=o/"exp.txt"
    print(f.read_text() if f.exists() else "NO OUTPUT",flush=True)
NW=0x08000000;DT=8;E=sys.argv[2]
for a in [("AC",0,[],NW),("LPAC",1,[],NW),("LPAC detached",1,[],DT),("LPAC registryRead",1,[RR],NW)]:
    try:go(*a,E)
    except Exception as x:print("=====",a[0],type(x).__name__,getattr(x,"stage",""),getattr(x,"code",""),x)
