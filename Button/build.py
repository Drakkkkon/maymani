import sys,subprocess,struct,plistlib,zipfile,hashlib,platform
from pathlib import Path
print(platform.platform(),flush=True)
code=r'''
typedef void *Id;
typedef unsigned U;
typedef struct {float x,y,w,h;} Rect;
#define F(n,t) ((t)(*(volatile U*)(0x4000+4*(n))))
#define cls(s) F(0,Id(*)(const char*))(s)
#define sel(s) F(1,Id(*)(const char*))(s)
#define send F(2,Id(*)(Id,Id,...))
#define msg(o,s,...) send(o,sel(s),##__VA_ARGS__)
#define str(s) send(cls("NSString"),sel("stringWithUTF8String:"),s)
#define make(s) msg(msg(cls(s),"alloc"),"init")
static Id window;
static U count;
static void step(const char *label){
 Id path=msg(str("~/Documents/Button-start.txt"),"stringByExpandingTildeInPath");
 msg(str(label),"writeToFile:atomically:encoding:error:",path,1,4,0);
}
static Id getWindow(Id self,Id cmd){return window;}
static void tap(Id self,Id cmd,Id sender){
 char buf[64];
 F(7,int(*)(char*,U,const char*,...))(buf,sizeof buf,"Нажатий: %u",++count);
 msg(sender,"setTitle:forState:",str(buf),0);
}
static signed char launch(Id self,Id cmd,Id app,Id opts){
 step("03 launch");
 Rect frame={0,0,768,1024},button={239,454,290,68};
 window=msg(msg(cls("UIWindow"),"alloc"),"initWithFrame:",frame);
 Id root=make("UIViewController");
 Id view=msg(root,"view");
 msg(view,"setBackgroundColor:",send(cls("UIColor"),sel("groupTableViewBackgroundColor")));
 step("04 window");
 Id b=msg(cls("UIButton"),"buttonWithType:",1);
 msg(b,"setFrame:",button);
 msg(b,"setAutoresizingMask:",45);
 msg(b,"setTitle:forState:",str("Нажми меня"),0);
 msg(b,"addTarget:action:forControlEvents:",self,sel("tap:"),64);
 msg(view,"addSubview:",b);
 msg(window,"setRootViewController:",root);
 step("05 button");
 msg(window,"makeKeyAndVisible");
 step("06 visible");
 return 1;
}
__attribute__((used)) void boot(int argc,char **argv){
 volatile U *vars=(volatile U*)0x4080;
 vars[0]=argc; vars[1]=(U)argv;vars[2]=(U)(argv+argc+1);vars[3]=(U)argv[0];
 Id pool=make("NSAutoreleasePool");
 step("01 runtime");
 Id c=F(3,Id(*)(Id,const char*,U))(cls("NSObject"),"ButtonDelegate",0);
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("application:didFinishLaunchingWithOptions:"),(Id)launch,"c@:@@");
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("tap:"),(Id)tap,"v@:@");
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("window"),(Id)getWindow,"@@:");
 F(5,void(*)(Id))(c);
 step("02 UIApplicationMain");
 int rc=F(6,int(*)(int,char**,Id,Id))(argc,argv,0,str("ButtonDelegate"));
 msg(pool,"drain");
 F(8,void(*)(int))(rc);
}
__attribute__((naked,section("__TEXT,__start"))) void start(void){
 __asm__ volatile("ldr r0,[sp]\nadd r1,sp,#4\nbic sp,sp,#7\nb _boot");
}
'''
Path('app.c').write_text(code,encoding='utf8')
Path('link.ld').write_text('''ENTRY(_start)
SECTIONS { . = 0x2000; .text : { *(.start) *(.text*) *(.rodata*) }
 . = 0x4100; .bss (NOLOAD) : { *(.bss*) *(COMMON) }
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }''')
def run(*a): subprocess.run([sys.executable,'-m','ziglang',*a],check=True)
run('cc','-target','arm-ios.5.1','-mcpu=cortex_a8','-marm','-Os','-g0','-ffreestanding','-fno-stack-protector','-fno-omit-frame-pointer','-S','app.c','-o','apple.s')
asm=[]
for line in Path('apple.s').read_text().splitlines():
 l=line.strip()
 if l.startswith(('.ios_version_min','.no_dead_strip','.subsections_via_symbols')):continue
 if l.startswith('.section'):line='.section .start,"ax"' if '__start' in l else '.text'
 if l.startswith('.zerofill'):line='.comm '+l.split(',')[2]+',4,4'
 asm.append(line)
Path('layout.s').write_text(chr(10).join(asm)+chr(10))
run('cc','-target','arm-freestanding-eabi','-mcpu=cortex_a8','-marm','-c','layout.s','-o','app.o')
run('ld.lld','-T','link.ld','--oformat=binary','app.o','-o','app.bin')
raw=Path('app.bin').read_bytes()
print(len(raw),raw[:16].hex())
assert len(raw)<8192 and raw[:4]==bytes.fromhex('00009de5')
bid='kz.classic.buttonprobe'
plist=plistlib.dumps(dict(CFBundleIdentifier=bid,CFBundleExecutable='Button',CFBundleName='Button',CFBundleDisplayName='Кнопка',CFBundlePackageType='APPL',UIFileSharingEnabled=True,CFBundleVersion='2',CFBundleShortVersionString='1.1',CFBundleInfoDictionaryVersion='6.0',CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='5.1',UIDeviceFamily=[2],UIRequiredDeviceCapabilities=['armv7'],UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'],UIStatusBarHidden=True))
def le(*x):return struct.pack('<'+'I'*len(x),*x)
def be(*x):return struct.pack('>'+'I'*len(x),*x)
def z(s):return s.encode()+b'\0'
def pad(b,n):return b.ljust((len(b)+n-1)//n*n,b'\0')
def name(s):return s.encode().ljust(16,b'\0')
def cmd(n,b):return le(n,len(b)+8)+b
def seg(s,addr,size,off,fs,prot,section=b''):
 return cmd(1,name(s)+le(addr,size,off,fs,prot,prot,len(section)//68,0)+section)
def sec(a,b,addr,size,off,flags):return name(a)+name(b)+le(addr,size,off,2,0,0,flags,0,0)
libs=['/usr/lib/libSystem.B.dylib','/usr/lib/libobjc.A.dylib','/System/Library/Frameworks/Foundation.framework/Foundation','/System/Library/Frameworks/UIKit.framework/UIKit']
names='objc_getClass sel_registerName objc_msgSend objc_allocateClassPair class_addMethod objc_registerClassPair UIApplicationMain snprintf exit'.split()
st=b'\0';sy=b'';bind=b''
for i,(n,ordn) in enumerate(zip(names,[2]*6+[4,1,1])):
 sy+=le(len(st),1|(ordn<<24),0)
 st+=z('_'+n)
 bind+=bytes([0x10+ordn,0x40])+z('_'+n)+bytes([0x51,0x72,i*4,0x90])
bind=pad(bind+b'\0',4)
ind=le(*range(9)); st=pad(st,4)
base=0x4000
link=pad(bind+sy+ind+st,16)
sigoff=base+len(link)
ident=z(bid)
pages=(sigoff+4095)//4096
cdsize=44+len(ident)+20*(pages+1)
sigsize=20+cdsize
linksize=len(link)+sigsize
commands=[seg('__PAGEZERO',0,4096,0,0,0),seg('__TEXT',4096,12288,0,12288,5,sec('__text','__TEXT',8192,len(raw),4096,0x80000400)),seg('__DATA',16384,4096,12288,4096,3,sec('__nl_symbol_ptr','__DATA',16384,36,12288,6)+sec('__program_vars','__DATA',16420,20,12324,0)+sec('__data','__DATA',16440,4040,12344,0)),seg('__LINKEDIT',20480,4096,base,linksize,1),cmd(0x80000022,le(0,0,base,len(bind),0,0,0,0,0,0)),cmd(2,le(base+len(bind),9,base+len(bind)+len(sy)+len(ind),len(st))),cmd(11,le(0,0,0,0,0,9,0,0,0,0,0,0,base+len(bind)+len(sy),9,0,0,0,0)),cmd(14,le(12)+pad(z('/usr/lib/dyld'),4)),cmd(0x25,le(0x50100,0x50100)),cmd(5,le(1,17,*([0]*15),8192,0))]
commands += [cmd(12,le(24,2,0x10000,0x10000)+pad(z(l),4)) for l in libs]
commands += [cmd(0x1b,hashlib.sha256(raw).digest()[:16]),cmd(0x1d,le(sigoff,sigsize))]
lc=b''.join(commands)
m=(le(0xfeedface,12,9,2,len(commands),len(lc),0x85)+lc).ljust(4096,b'\0')
m=((m+raw).ljust(12324,b"\0")+le(4096,0x4080,0x4084,0x4088,0x408c)+bytes(72)+le(0,0,0,0x4090)+z("Button")).ljust(base,b'\0')+link
def sha(b):return hashlib.sha1(b).digest()
cd=be(0xfade0c02,cdsize,0x20001,2,44+len(ident)+20,44,1,pages,sigoff)+bytes([20,1,0,12])+be(0)+ident+sha(plist)+b''.join(sha(m[i:i+4096]) for i in range(0,sigoff,4096))
m+=be(0xfade0cc0,sigsize,1,0,20)+cd
assert len(m)==sigoff+sigsize and linksize<=4096
Path('ButtonExec').write_bytes(m)
with zipfile.ZipFile('ButtonWin.ipa','w') as f:
 for filename,data,mode in [('Button',m,0o100755),('Info.plist',plist,0o100644)]:
  entry=zipfile.ZipInfo('Payload/Button.app/'+filename,(2026,12,21,0,0,0))
  entry.create_system=3
  entry.external_attr=mode<<16
  f.writestr(entry,data,zipfile.ZIP_DEFLATED)
print(hashlib.sha256(Path('ButtonWin.ipa').read_bytes()).hexdigest())
