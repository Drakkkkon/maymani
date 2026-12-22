"""Read-only IPA / Mach-O analysis for iPad 1 (ARMv7, iOS 5.1.1). Nothing is executed or unpacked to disk. Not a recompiler."""
import hashlib,plistlib,re,struct,zipfile
CPU={12:"ARM",0x100000c:"ARM64",7:"x86",0x1000007:"x86_64"};SUB={6:"armv6",9:"armv7",11:"armv7s",12:"armv7k"}
# Public frameworks present on the device with iOS 5.1.1.
IOS5=set("AVFoundation Accelerate Accounts AddressBook AddressBookUI AssetsLibrary AudioToolbox AudioUnit CFNetwork CoreAudio CoreBluetooth CoreData CoreFoundation CoreGraphics CoreImage CoreLocation CoreMIDI CoreMedia CoreMotion CoreTelephony CoreText CoreVideo EventKit EventKitUI ExternalAccessory Foundation GLKit GSS GameKit IOKit ImageIO MapKit MediaPlayer MessageUI MobileCoreServices NewsstandKit OpenAL OpenGLES QuartzCore QuickLook Security StoreKit SystemConfiguration Twitter UIKit iAd".split())
MAX=64<<20
def ver(x):return "%d.%d%s"%(x>>16,x>>8&255,".%d"%(x&255) if x&255 else "")
def text(b):return "".join(c for c in b.decode("utf8","replace") if c.isprintable())[:200]
def num(v):
    m=re.match(r"\d{1,3}(?:\.\d{1,3}){0,2}\Z",str(v));return tuple(int(x) for x in str(v).split(".")) if m else None

def macho(m):
    if len(m)<28:raise ValueError("Mach-O слишком короткий")
    magic,cpu,sub,kind,n,size,flags=struct.unpack_from("<7I",m);is64=magic==0xfeedfacf
    if magic not in (0xfeedface,0xfeedfacf):raise ValueError("Не Mach-O")
    off=32 if is64 else 28;end=off+size;sub&=0xffffff
    if n>4000 or end>len(m):raise ValueError("Повреждены команды загрузки")
    r={"cpu":SUB.get(sub,"ARM/%d"%sub) if cpu==12 else CPU.get(cpu,hex(cpu)),"executable":kind==2,"min_ios":None,"sdk":None,"encrypted":False,"signed":False,"libraries":[],"weak_libraries":[],"imports":0}
    sym=None
    for _ in range(n):
        if off+8>end:raise ValueError("Повреждены команды загрузки")
        c,l=struct.unpack_from("<2I",m,off)
        if l<8 or off+l>end:raise ValueError("Повреждены команды загрузки")
        if c in (12,0x80000018,0x8000001f) and l>=24:
            o=struct.unpack_from("<I",m,off+8)[0]
            if o<l:r["weak_libraries" if c==0x80000018 else "libraries"].append(text(m[off+o:off+l].split(b"\0")[0]))
        elif c==0x25 and l>=16:r["min_ios"],r["sdk"]=map(ver,struct.unpack_from("<2I",m,off+8))
        elif c==0x32 and l>=20:r["min_ios"],r["sdk"]=map(ver,struct.unpack_from("<2I",m,off+12))
        elif c in (0x21,0x2c) and l>=20:r["encrypted"]=struct.unpack_from("<I",m,off+16)[0]!=0
        elif c==0x1d:r["signed"]=True
        elif c==2 and l>=24:sym=struct.unpack_from("<4I",m,off+8)
        off+=l
    names=[]
    if sym:
        so,ns,st,ss=sym;w=16 if is64 else 12
        if ns<=2000000 and so+ns*w<=len(m) and st+ss<=len(m):
            for i in range(ns):
                x,t=struct.unpack_from("<IB",m,so+i*w)
                if not t&0xe0 and t&0x0e==0 and t&1 and x<ss:
                    e=m.find(b"\0",st+x,st+ss);names.append(text(m[st+x:e if e>=0 else st+ss]))
    r["imports"]=len(names);r["import_names"]=sorted(set(names));return r

def analyze(path):
    out={"file":path.name,"analysis_only":True,"note":"Это анализ готового файла. Исходный код из IPA не восстанавливается; для работы на iPad 1 современное приложение нужно собирать из исходников."}
    h=hashlib.sha256()
    if path.stat().st_size>1<<30:raise ValueError("IPA больше 1 ГиБ")
    with path.open("rb") as f:
        while b:=f.read(1<<20):h.update(b)
    out["sha256"]=h.hexdigest();bad=[]
    try:
        with zipfile.ZipFile(path) as z:
            items=z.infolist()
            if len(items)>50000:raise ValueError("Слишком много файлов в архиве")
            apps={m[1] for i in items if (m:=re.match(r"Payload/([^/]+\.app)/",i.filename))}
            if len(apps)!=1:raise ValueError("В IPA должна быть ровно одна папка Payload/*.app")
            root="Payload/"+apps.pop()+"/";names={i.filename:i for i in items}
            def get(n,limit):
                i=names.get(n)
                if i is None:raise ValueError("Нет файла "+text(n[len(root):].encode()))
                if i.file_size>limit or i.flag_bits&1:raise ValueError("Файл слишком большой или зашифрован")
                with z.open(i) as f:b=f.read(limit+1)
                if len(b)>limit:raise ValueError("Файл слишком большой")
                return b
            p=plistlib.loads(get(root+"Info.plist",4<<20))
            if not isinstance(p,dict):raise ValueError("Некорректный Info.plist")
            exe=p.get("CFBundleExecutable")
            if not isinstance(exe,str) or "/" in exe or "\\" in exe:raise ValueError("Некорректное имя исполняемого файла")
            m=get(root+exe,MAX);out["resources"]={"files":len(items),"unpacked_bytes":sum(i.file_size for i in items),"nib":sum(i.filename.endswith(".nib") for i in items),"storyboards":sum(".storyboardc/" in i.filename for i in items),"asset_catalog":root+"Assets.car" in names,"embedded_frameworks":sorted({x[1] for i in items if (x:=re.match(re.escape(root)+r"Frameworks/([^/]+)",i.filename))})[:50]}
    except zipfile.BadZipFile:raise ValueError("Архив IPA повреждён")
    out["plist"]={k:p.get(k) if isinstance(p.get(k),(str,int,bool,list,type(None))) else None for k in ("CFBundleIdentifier","CFBundleDisplayName","CFBundleShortVersionString","MinimumOSVersion","UIDeviceFamily","UIRequiredDeviceCapabilities")}
    slices=[]
    if m[:4]==b"\xca\xfe\xba\xbe":
        n=struct.unpack_from(">I",m,4)[0]
        if n>16:raise ValueError("Повреждён fat-заголовок")
        for i in range(n):
            _,_,o,l,_=struct.unpack_from(">5I",m,8+20*i)
            if o+l>len(m):raise ValueError("Повреждён fat-заголовок")
            slices.append(macho(m[o:o+l]))
    else:slices.append(macho(m))
    arm=next((s for s in slices if s["cpu"]=="armv7"),None) or next((s for s in slices if s["cpu"]=="armv6"),None)
    if not arm:bad.append("Нет кода ARMv7 (есть: "+", ".join(s["cpu"] for s in slices)+"): процессор iPad 1 его не выполнит")
    minimum=[v for v in (num(p.get("MinimumOSVersion")),num(arm["min_ios"]) if arm else None) if v]
    if any(v>(5,1,1) for v in minimum):bad.append("Минимальная iOS новее 5.1.1: "+", ".join(".".join(map(str,v)) for v in minimum))
    fam=p.get("UIDeviceFamily")
    if fam and 2 not in [int(x) if str(x).isdigit() else x for x in (fam if isinstance(fam,list) else [fam])]:out["warning"]="Приложение для iPhone: на iPad откроется в маленьком окне"
    if arm:
        miss=[]
        for l in arm["libraries"]:
            f=re.search(r"/([^/]+)\.framework/",l)
            if l.startswith("@") or "/swift/" in l or f and l.startswith("/System/") and f[1] not in IOS5:miss.append(l)
        if miss:bad.append("Библиотеки, которых нет в iOS 5.1.1: "+", ".join(miss[:20]))
        if arm["encrypted"]:bad.append("Исполняемый файл защищён FairPlay (DRM). Защита не снимается")
        if not arm["signed"]:bad.append("Нет подписи; для jailbreak нужна хотя бы ldid-подпись")
        names=arm.pop("import_names");out["imports_sample"]=names[:80]
    for s in slices:s.pop("import_names",None)
    out["slices"]=slices;out["blockers"]=bad;out["looks_compatible"]=not bad
    out["limits"]="Проверяются архитектура, версия, библиотеки и шифрование. Вызовы методов Objective-C и работа на устройстве не проверяются."
    return out
