"""ARMv7 / iOS 5.1 pipeline. Zig (clang, assembler, lld) runs only through `run(step, args, timeout)`, i.e. inside the sandbox.
The host only transforms text, packs bytes and verifies. No `zig cc`: it starts a second process; `zig clang` and `zig ld.lld` do not."""
import hashlib,io,plistlib,re,struct,zipfile
from pathlib import Path
from verify_ipa import verify_ipa
HERE=Path(__file__).absolute().parent
ZIG_VERSION="0.13.0"
SPACE=40960
LINK_LD='''ENTRY(_start)
SECTIONS { . = 0x2000; .text : { *(.start) *(.text*) *(.rodata*) }
 . = 0xc100; .bss (NOLOAD) : { *(.bss*) *(COMMON) } ASSERT(. <= 0xd000, "bss_too_large")
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }'''
IMPORTS=[(n,o) for n,o in zip('objc_getClass sel_registerName objc_msgSend objc_allocateClassPair class_addMethod objc_registerClassPair UIApplicationMain snprintf exit socket connect send recv close setsockopt inet_addr CGImageSourceCreateWithURL CGImageSourceCreateThumbnailAtIndex CFRelease'.split(),[2]*6+[4,1,1]+[1]*7+[5,5,6])]
LIBS=['/usr/lib/libSystem.B.dylib','/usr/lib/libobjc.A.dylib','/System/Library/Frameworks/Foundation.framework/Foundation','/System/Library/Frameworks/UIKit.framework/UIKit','/System/Library/Frameworks/ImageIO.framework/ImageIO','/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation']

class BuildError(Exception):
    def __init__(self,kind,errors=()):
        self.kind=kind;self.errors=list(errors);super().__init__(kind)

def cc_flags(include):return [str(include) if x=="@INCLUDE@" else x for x in (HERE/"cc_flags.txt").read_text("ascii").splitlines()]
def compile_args(include,src="../input/app.c",out="apple.s"):return ["clang",*cc_flags(include),"-fno-color-diagnostics","-ferror-limit=30","-S",src,"-o",out]
def assemble_args(src="../input/layout.s",out="app.o"):return ["clang","--no-default-config","-target","arm-unknown-unknown-eabi","-mcpu=cortex-a8","-marm","-fno-color-diagnostics","-c",src,"-o",out]
def link_args(script="../input/link.ld",obj="app.o",out="app.bin"):return ["ld.lld","-T",script,"--oformat=binary",obj,"-o",out]

DIAG=re.compile(r"(?:.*[\\/])?(app\.c|layout\.s):(\d{1,6}):(\d{1,5}):\s*(fatal error|error|warning):\s*(.*)")
def clean(text):
    """Compiler text for the AI: no absolute paths, no control characters."""
    text=re.sub(r"(?i)(?:\\\\\?\\)?[a-z]:[\\/][^'\"\n]*","<path>",text);text=re.sub(r"(?<![\w.])/(?:[\w.@ -]+/)+[\w.@-]*","<path>",text)
    return "".join(c for c in text if c.isprintable())[:300]
def diagnostics(log):
    out=[]
    for line in log.decode("utf8","replace").splitlines():
        m=DIAG.match(line)
        if m:out.append({"kind":m[4].replace("fatal ",""),"file":m[1],"line":int(m[2]),"column":int(m[3]),"message":clean(m[5])})
        elif "ld.lld: error:" in line or line.startswith("lld:"):out.append({"kind":"error","file":"link","message":clean(line)})
    return sorted(out,key=lambda x:x["kind"]!="error")[:30]

def layout(asm):
    """Darwin assembly -> one flat ELF image at 0x2000 (same rules as the 0.5.x packer)."""
    lines=[];data=False
    for line in asm.splitlines():
        l=line.strip()
        if l.startswith(('.data_region','.end_data_region','.ios_version_min','.no_dead_strip','.subsections_via_symbols')):continue
        if l.startswith(('.section\t__DATA,__data','.section __DATA,__data')):data=True
        if l.startswith('.section'):line='.section .start,"ax"' if '__start' in l else '.text'
        if l.startswith('.zerofill'):
            a=l.split('@')[0].split(',')
            if len(a)<4:raise BuildError("unexpected_assembly")
            # 0.5.x always reserved 4 bytes here, so static arrays overlapped their neighbours. Real size and alignment now.
            line='.comm '+a[2]+','+str(int(a[3]))+','+str(max(4,1<<int(a[4])) if len(a)>4 else 4)
        lines.append(line)
    return '\n'.join(lines)+'\n',data

def pack(raw,meta):
    """Mach-O MH_EXECUTE, cputype 12/9 (ARMv7), min iOS 5.1, ad-hoc CodeDirectory for a jailbroken device; zipped as IPA."""
    if raw[:4]!=bytes.fromhex('00009de5'):raise BuildError("bad_entry_point")
    if len(raw)>=SPACE:raise BuildError("image_too_large_or_initialized_data")
    bid=meta["bundle_id"];land=meta.get("landscape",True)
    names=['UIInterfaceOrientationLandscapeRight','UIInterfaceOrientationLandscapeLeft'] if land else ['UIInterfaceOrientationPortrait']
    plist=plistlib.dumps(dict(CFBundleIdentifier=bid,CFBundleExecutable='Button',CFBundleName=meta.get("short_name","PhotoPost"),CFBundleDisplayName=meta["name"],CFBundlePackageType='APPL',UIFileSharingEnabled=True,CFBundleVersion='3',CFBundleShortVersionString='0.3',CFBundleInfoDictionaryVersion='6.0',CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='5.1',UIDeviceFamily=[2],UIRequiredDeviceCapabilities=['armv7'],UISupportedInterfaceOrientations=names,UIInterfaceOrientation=names[0],UIStatusBarHidden=False))
    le=lambda *x:struct.pack('<'+'I'*len(x),*x);be=lambda *x:struct.pack('>'+'I'*len(x),*x)
    z=lambda s:s.encode()+b'\0';pad=lambda b,n:b.ljust((len(b)+n-1)//n*n,b'\0');name=lambda s:s.encode().ljust(16,b'\0')
    cmd=lambda n,b:le(n,len(b)+8)+b
    seg=lambda s,addr,size,off,fs,prot,section=b'':cmd(1,name(s)+le(addr,size,off,fs,prot,prot,len(section)//68,0)+section)
    sec=lambda a,b,addr,size,off,flags:name(a)+name(b)+le(addr,size,off,2,0,0,flags,0,0)
    st=b'\0';sy=b'';bind=b'';k=len(IMPORTS)
    for i,(n,ordn) in enumerate(IMPORTS):
        sy+=le(len(st),1|(ordn<<24),0);st+=z('_'+n);bind+=bytes([0x10+ordn,0x40])+z('_'+n)+bytes([0x51,0x72,i*4,0x90])
    bind=pad(bind+b'\0',4);ind=le(*range(k));st=pad(st,4);base=0xc000;link=pad(bind+sy+ind+st,16);sigoff=base+len(link)
    ident=z(bid);pages=(sigoff+4095)//4096;cdsize=44+len(ident)+20*(pages+1);sigsize=20+cdsize;linksize=len(link)+sigsize
    commands=[seg('__PAGEZERO',0,4096,0,0,0),seg('__TEXT',4096,45056,0,45056,5,sec('__text','__TEXT',8192,len(raw),4096,0x80000400)),seg('__DATA',49152,4096,45056,4096,3,sec('__nl_symbol_ptr','__DATA',49152,76,45056,6)+sec('__program_vars','__DATA',49228,20,45132,0)+sec('__data','__DATA',49248,4000,45152,0)),seg('__LINKEDIT',53248,4096,base,linksize,1),cmd(0x80000022,le(0,0,base,len(bind),0,0,0,0,0,0)),cmd(2,le(base+len(bind),k,base+len(bind)+len(sy)+len(ind),len(st))),cmd(11,le(0,0,0,0,0,k,0,0,0,0,0,0,base+len(bind)+len(sy),k,0,0,0,0)),cmd(14,le(12)+pad(z('/usr/lib/dyld'),4)),cmd(0x25,le(0x50100,0x50100)),cmd(5,le(1,17,*([0]*15),8192,0))]
    commands+=[cmd(12,le(24,2,0x10000,0x10000)+pad(z(l),4)) for l in LIBS]
    commands+=[cmd(0x1b,hashlib.sha256(raw).digest()[:16]),cmd(0x1d,le(sigoff,sigsize))]
    lc=b''.join(commands);m=(le(0xfeedface,12,9,2,len(commands),len(lc),0x85)+lc).ljust(4096,b'\0')
    m=((m+raw).ljust(45132,b"\0")+le(4096,0xc080,0xc084,0xc088,0xc08c)+bytes(32)+le(0,0,0,0xc090)+z("Button")).ljust(base,b'\0')+link
    sha=lambda b:hashlib.sha1(b).digest()
    cd=be(0xfade0c02,cdsize,0x20001,2,44+len(ident)+20,44,1,pages,sigoff)+bytes([20,1,0,12])+be(0)+ident+sha(plist)+b''.join(sha(m[i:i+4096]) for i in range(0,sigoff,4096))
    m+=be(0xfade0cc0,sigsize,1,0,20)+cd
    if len(m)!=sigoff+sigsize or linksize>4096:raise BuildError("pack_layout")
    f=io.BytesIO()
    with zipfile.ZipFile(f,'w') as a:
        for filename,data,mode in [('Button',m,0o100755),('Info.plist',plist,0o100644)]:
            e=zipfile.ZipInfo('Payload/Button.app/'+filename,(2026,12,21,0,0,0));e.create_system=3;e.external_attr=mode<<16;a.writestr(e,data,zipfile.ZIP_DEFLATED)
    return f.getvalue()

def build(source,meta,include,write_input,run,read_output,stage=lambda s:None):
    """run(name,args,timeout)->(exit_code,log bytes); read_output(name,limit)->bytes of a finished regular file."""
    write_input("app.c",source);write_input("link.ld",LINK_LD.encode())
    stage("compiling");code,log=run("compile",compile_args(include),90);diag=diagnostics(log)
    if code:raise BuildError("compiler_error",[d for d in diag if d["kind"]=="error"] or [{"kind":"error","message":"compiler exit "+str(code)}])
    text,data=layout(read_output("apple.s",8<<20).decode("utf8"));write_input("layout.s",text.encode())
    if data:diag.append({"kind":"warning","file":"app.c","message":"Initialized writable data is placed in read-only memory; writing to it crashes on the iPad. Assign such variables at run time or declare them const."})
    stage("assembling");code,log=run("assemble",assemble_args(),60)
    if code:raise BuildError("assembler_error",diagnostics(log) or [{"kind":"error","message":"assembler exit "+str(code)}])
    obj=read_output("app.o",4<<20)
    if obj[:6]!=b"\x7fELF\x01\x01" or obj[18:20]!=b"\x28\x00":raise BuildError("object_not_armv7")
    stage("linking");code,log=run("link",link_args(),60)
    if code:raise BuildError("linker_error",diagnostics(log) or [{"kind":"error","message":"linker exit "+str(code)}])
    stage("packaging");ipa=pack(read_output("app.bin",4<<20),meta)
    stage("verifying");digest=verify_ipa(ipa,meta["bundle_id"])
    return {"ipa":ipa,"sha256":digest,"warnings":[d for d in diag if d["kind"]=="warning"]}
