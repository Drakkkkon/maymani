import sys,subprocess,struct,plistlib,zipfile,hashlib,platform
from pathlib import Path
print(platform.platform(),flush=True)
code=r'''
typedef void *Id;
typedef unsigned U;
typedef struct {float x,y,w,h;} Rect;
#define F(n,t) ((t)(*(volatile U*)(0xc000+4*(n))))
#define cls(s) F(0,Id(*)(const char*))(s)
#define sel(s) F(1,Id(*)(const char*))(s)
#define send F(2,Id(*)(Id,Id,...))
#define msg(o,s,...) send(o,sel(s),##__VA_ARGS__)
#define str(s) send(cls("NSString"),sel("stringWithUTF8String:"),s)
#define make(s) msg(msg(cls(s),"alloc"),"init")
static Id window;

static void step(const char *label){
 Id path=msg(str("~/Documents/Gallery-start.txt"),"stringByExpandingTildeInPath");
 msg(str(label),"writeToFile:atomically:encoding:error:",path,1,4,0);
}
static Id getWindow(Id self,Id cmd){return window;}
#define R(x,y,w,h) ((Rect){x,y,w,h})
#define meth(c,n,f,s) F(4,int(*)(Id,Id,Id,const char*))(c,sel(n),(Id)f,s)
#define num(o,s) ((U)msg(o,s))
#define ns(a) str(a)
static Id owner,nav,detail,master,search,tabs,area,out,field,slider,progress,pop,sw;
static U count,page;
static Id obj(char *n){Id x=make(n);return msg(x,"autorelease");}
static Id alloc(char*n){return msg(cls(n),"alloc");}
static void bg(Id v,char*n){Id col=msg(cls("UIColor"),n);msg(v,"setBackgroundColor:",col);}
static Id put(Id parent,Id child,Rect frame){
 msg(child,"setFrame:",frame);msg(parent,"addSubview:",child);return child;
}
static Id label(Id parent,char*s,Rect r){
 Id l=put(parent,obj("UILabel"),r);bg(l,"clearColor");msg(l,"setText:",str(s));msg(l,"setTextAlignment:",1);msg(l,"setNumberOfLines:",0);return l;
}
static void act(Id b,U tag,U event){
 msg(b,"setTag:",tag);msg(b,"addTarget:action:forControlEvents:",owner,sel("tap:"),event);
}
static Id button(Id p,U type,U tag,char*s,Rect r){
 Id b=msg(cls("UIButton"),"buttonWithType:",type);put(p,b,r);
 if(s)msg(b,"setTitle:forState:",str(s),0);act(b,tag,64);return b;
}
static U percent(float v){union{float value;U bits;}a={v};U e=a.bits>>23;if(e<119)return 0;if(e>=127)return 100;U k=150-e;return (((a.bits&8388607)|8388608)*100+(1u<<(k-1)))>>k;}
static void fset(Id o,char*n,float f){F(2,void(*)(Id,Id,float))(o,sel(n),f);}
static Id arr(Id a,Id b,Id c){return msg(cls("NSArray"),"arrayWithObjects:",a,b,c,0);}
static Id title(U i){
 if(i==0)return str("Кнопки");
 if(i==1)return str("Ползунок и переключатель");
 if(i==2)return str("Текст и клавиатура");
 if(i==3)return str("Окна и меню");
 if(i==4)return str("Таблица настроек");
 return str("Переходы");
}
static U indexFor(U row){
 Id q=msg(search,"text");
 if(!q||!num(q,"length"))return row;
 Id query=msg(q,"lowercaseString");
 for(U i=0;i<6;i++){
 Id s=msg(title(i),"lowercaseString");
 Id parts=msg(s,"componentsSeparatedByString:",query);
 if(num(parts,"count")>1){if(!row)return i;row--;}
 }return 6;
}
static U rows(Id me,Id cmd,Id table,U section){
 if(table!=master)return 4;
 U n=0;while(n<6&&indexFor(n)<6)n++;return n;
}
static Id cell(Id me,Id cmd,Id table,Id path){
 U i=num(path,"row");
 Id c=msg(alloc("UITableViewCell"),"initWithStyle:reuseIdentifier:",0,0);
 Id l=msg(c,"textLabel");
 if(table==master){msg(l,"setText:",title(indexFor(i)));msg(c,"setAccessoryType:",1);}
 else{
 Id s=str(i==0?"Уведомления":i==1?"Звук сообщений":i==2?"Показывать миниатюры":"Сбросить переключатели");
 msg(l,"setText:",s);
 if(i<3){Id a=obj("UISwitch");msg(a,"setOn:",i!=1);msg(c,"setAccessoryView:",a);msg(c,"setSelectionStyle:",0);}
 }
 return msg(c,"autorelease");
}
static Id tabitem(U kind,U tag){return msg(alloc("UITabBarItem"),"initWithTabBarSystemItem:tag:",kind,tag);}
static void openPage(U n){
 step("07 opening section");
 msg(search,"resignFirstResponder");msg(area,"endEditing:",1);msg(area,"removeFromSuperview");
 area=obj("UIView");put(msg(detail,"view"),area,R(0,0,703,654));
 page=n;out=field=slider=progress=sw=0;
 msg(detail,"setTitle:",title(n));bg(area,"groupTableViewBackgroundColor");
 label(area,n==0?"UIButton":n==1?"UISwitch   ·   UISlider   ·   UIProgressView":n==2?"UITextField   ·   UITextView":n==3?"UIAlertView   ·   UIActionSheet   ·   UIPopoverController":n==4?"UITableView   ·   Grouped":"UINavigationController",R(15,34,673,40));
 if(n==0){
 button(area,1,1,"Нажми меня",R(211,109,281,60));
 button(area,2,2,0,R(147,224,44,44));button(area,4,3,0,R(330,224,44,44));button(area,5,4,0,R(513,224,44,44));
 label(area,"Подробнее",R(87,277,164,34));label(area,"Информация",R(270,277,164,34));label(area,"Добавить",R(453,277,164,34));
 out=label(area,"Коснись любой кнопки",R(36,348,631,72));
 }else if(n==1){
 sw=put(area,obj("UISwitch"),R(311,100,80,30));msg(sw,"setOn:",1);act(sw,5,4096);
 slider=put(area,obj("UISlider"),R(107,197,489,40));fset(slider,"setValue:",.5f);act(slider,6,4096);
 progress=put(area,obj("UIProgressView"),R(107,282,489,15));fset(progress,"setProgress:",.5f);
 out=label(area,"50 %",R(30,318,643,52));
 label(area,"Переключатель включает и выключает ползунок.",R(32,404,639,62));
 }else if(n==2){
 field=put(area,obj("UITextField"),R(62,94,579,40));msg(field,"setBorderStyle:",3);msg(field,"setPlaceholder:",str("Введи текст и нажми «Готово»"));msg(field,"setClearButtonMode:",1);msg(field,"setReturnKeyType:",9);act(field,7,1<<19);
 button(area,1,7,"Готово",R(85,152,191,46));
 out=put(area,obj("UITextView"),R(62,220,579,228));msg(out,"setText:",str("Здесь можно редактировать несколько строк текста."));button(area,1,8,"Скрыть клавиатуру",R(309,152,307,46));
 }else if(n==3){
 button(area,1,9,"Предупреждение",R(162,104,379,50));button(area,1,10,"Меню действий",R(162,181,379,50));button(area,1,11,"Всплывающее окно",R(162,258,379,50));
 out=label(area,"Нажми за пределами окна, чтобы закрыть его.",R(20,485,663,80));
 }else if(n==4){
 Id table=msg(alloc("UITableView"),"initWithFrame:style:",R(0,84,703,405),1);msg(table,"setDataSource:",owner);msg(table,"setDelegate:",owner);msg(area,"addSubview:",table);msg(table,"release");
 label(area,"Изменения действуют только на этом экране.",R(45,510,613,56));
 }else{
 button(area,1,12,"Открыть следующую страницу",R(126,134,451,56));
 label(area,"Для возврата нажми системную кнопку слева вверху.",R(41,244,621,89));
 }
 step("08 section ready");
}
static void choose(Id me,Id cmd,Id table,Id path){
 U i=num(path,"row");msg(table,"deselectRowAtIndexPath:animated:",path,1);
 if(table==master){msg(nav,"popToRootViewControllerAnimated:",0);openPage(indexFor(i));}
 else if(i==3)msg(table,"reloadData");
}
static void filter(Id me,Id cmd,Id bar,Id text){msg(master,"reloadData");}
static void done(Id me,Id cmd,Id bar){msg(bar,"resignFirstResponder");}
static void tab(Id me,Id cmd,Id bar,Id item){
 U tag=num(item,"tag");msg(nav,"popToRootViewControllerAnimated:",0);
 if(tag==20){openPage(0);msg(search,"becomeFirstResponder");}
 else openPage(tag==21?0:4);
}
static signed char rotate(Id me,Id cmd,U o){return o==3||o==4;}
static void tap(Id me,Id cmd,Id b){
 U t=num(b,"tag");char buf[64];
 if(t==1){F(7,int(*)(char*,U,const char*,...))(buf,64,"Нажатий: %u",++count);msg(b,"setTitle:forState:",str(buf),0);msg(out,"setText:",str("UIButtonTypeRoundedRect"));}
 if(t>=2&&t<=4)msg(out,"setText:",str(t==2?"Detail Disclosure":t==3?"Info Dark":"Contact Add"));
 if(t==5){U on=num(sw,"isOn")&255;msg(slider,"setEnabled:",on);msg(out,"setText:",str(on?"Ползунок включён":"Ползунок выключен"));}
 if(t==6){float v=F(2,float(*)(Id,Id))(slider,sel("value"));fset(progress,"setProgress:",v);F(7,int(*)(char*,U,const char*,...))(buf,64,"%u %%",percent(v));msg(out,"setText:",str(buf));}
 if(t==7||t==8){msg(area,"endEditing:",1);if(t==7)msg(out,"setText:",send(field,sel("text")));}
 if(t==9){Id a=msg(alloc("UIAlertView"),"initWithTitle:message:delegate:cancelButtonTitle:otherButtonTitles:",str("Галерея UIKit"),str("Системное окно iOS 5"),0,str("Закрыть"),0);msg(a,"show");msg(a,"release");}
 if(t==10){Id a=msg(alloc("UIActionSheet"),"initWithTitle:delegate:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:",str("Выбери действие"),owner,str("Отмена"),0,str("Первый вариант"),str("Второй вариант"),0);msg(a,"showFromRect:inView:animated:",R(162,181,379,50),area,1);msg(a,"release");}
 if(t==11){msg(pop,"release");Id vc=obj("GalleryPage");Id v=msg(vc,"view");bg(v,"whiteColor");label(v,"Настоящее окно iPad",R(5,10,290,52));button(v,1,13,"Закрыть",R(60,76,180,46));pop=msg(alloc("UIPopoverController"),"initWithContentViewController:",vc);typedef struct{float x,y;}Size;Size size={300,146};msg(pop,"setPopoverContentSize:",size);msg(pop,"presentPopoverFromRect:inView:permittedArrowDirections:animated:",R(162,258,379,50),area,15,1);}
 if(t==13)msg(pop,"dismissPopoverAnimated:",1);
 if(t==12){Id vc=obj("GalleryPage");msg(vc,"setTitle:",str("Вторая страница"));Id v=msg(vc,"view");bg(v,"groupTableViewBackgroundColor");label(v,"Переход выполнен",R(10,144,680,50));button(v,1,14,"Вернуться",R(220,220,263,48));msg(nav,"pushViewController:animated:",vc,1);}
 if(t==14)msg(nav,"popViewControllerAnimated:",1);
}
static void sheet(Id me,Id cmd,Id a,U idx){if(page==3&&idx<2)msg(out,"setText:",str(idx?"Второй вариант":"Первый вариант"));}
static signed char launch(Id self,Id cmd,Id app,Id opts){
 owner=self;step("03 window");
 window=msg(alloc("UIWindow"),"initWithFrame:",R(0,0,768,1024));
 Id left=obj("GalleryPage");msg(left,"setTitle:",str("Галерея UIKit"));
 Id lv=msg(left,"view");bg(lv,"whiteColor");
 search=put(lv,obj("UISearchBar"),R(0,0,320,44));msg(search,"setPlaceholder:",str("Найти раздел"));msg(search,"setDelegate:",self);
 master=put(lv,obj("UITableView"),R(0,44,320,660));msg(master,"setDataSource:",self);msg(master,"setDelegate:",self);
 Id ln=msg(alloc("GalleryNav"),"initWithRootViewController:",left);
 detail=obj("GalleryPage");nav=msg(alloc("GalleryNav"),"initWithRootViewController:",detail);
 tabs=put(msg(detail,"view"),obj("UITabBar"),R(0,655,703,49));
 Id first=tabitem(1,21);Id items=arr(first,tabitem(8,20),tabitem(7,22));
 msg(tabs,"setItems:",items);msg(tabs,"setSelectedItem:",first);msg(tabs,"setDelegate:",self);
 step("04 split");
 Id split=obj("GallerySplit");Id controllers=arr(ln,nav,0);msg(split,"setViewControllers:",controllers);
 msg(window,"setRootViewController:",split);
 openPage(0);
 msg(window,"makeKeyAndVisible");step("06 visible");return 1;
}
static void controller(char*base,char*name){
 Id c=F(3,Id(*)(Id,const char*,U))(cls(base),name,0);meth(c,"shouldAutorotateToInterfaceOrientation:",rotate,"c@:i");F(5,void(*)(Id))(c);
}
__attribute__((used)) void boot(int argc,char **argv){
 volatile U *vars=(volatile U*)0xc080;
 vars[0]=argc; vars[1]=(U)argv;vars[2]=(U)(argv+argc+1);vars[3]=(U)argv[0];
 Id pool=make("NSAutoreleasePool");
 step("01 runtime");
 controller("UIViewController","GalleryPage");controller("UINavigationController","GalleryNav");controller("UISplitViewController","GallerySplit");
 Id c=F(3,Id(*)(Id,const char*,U))(cls("NSObject"),"ButtonDelegate",0);
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("application:didFinishLaunchingWithOptions:"),(Id)launch,"c@:@@");
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("tap:"),(Id)tap,"v@:@");
 F(4,int(*)(Id,Id,Id,const char*))(c,sel("window"),(Id)getWindow,"@@:");
 meth(c,"tableView:numberOfRowsInSection:",rows,"i@:@i");
 meth(c,"tableView:cellForRowAtIndexPath:",cell,"@@:@@");
 meth(c,"tableView:didSelectRowAtIndexPath:",choose,"v@:@@");
 meth(c,"searchBar:textDidChange:",filter,"v@:@@");
 meth(c,"searchBarSearchButtonClicked:",done,"v@:@");
 meth(c,"tabBar:didSelectItem:",tab,"v@:@@");
 meth(c,"actionSheet:clickedButtonAtIndex:",sheet,"v@:@i");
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
 . = 0xc100; .bss (NOLOAD) : { *(.bss*) *(COMMON) }
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }''')
def run(*a): subprocess.run([sys.executable,'-m','ziglang',*a],check=True)
run('cc','-target','arm-ios.5.1','-mcpu=cortex_a8','-marm','-Os','-fno-jump-tables','-g0','-ffreestanding','-fno-stack-protector','-fno-omit-frame-pointer','-S','app.c','-o','apple.s')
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
assert len(raw)<40960 and raw[:4]==bytes.fromhex('00009de5')
bid='kz.classic.gallery5'
plist=plistlib.dumps(dict(CFBundleIdentifier=bid,CFBundleExecutable='Button',CFBundleName='Button',CFBundleDisplayName='Галерея UIKit',CFBundlePackageType='APPL',UIFileSharingEnabled=True,CFBundleVersion='2',CFBundleShortVersionString='1.1',CFBundleInfoDictionaryVersion='6.0',CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='5.1',UIDeviceFamily=[2],UIRequiredDeviceCapabilities=['armv7'],UISupportedInterfaceOrientations=['UIInterfaceOrientationLandscapeRight','UIInterfaceOrientationLandscapeLeft'],UIInterfaceOrientation="UIInterfaceOrientationLandscapeRight",UIStatusBarHidden=False))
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
base=0xc000
link=pad(bind+sy+ind+st,16)
sigoff=base+len(link)
ident=z(bid)
pages=(sigoff+4095)//4096
cdsize=44+len(ident)+20*(pages+1)
sigsize=20+cdsize
linksize=len(link)+sigsize
commands=[seg('__PAGEZERO',0,4096,0,0,0),seg('__TEXT',4096,45056,0,45056,5,sec('__text','__TEXT',8192,len(raw),4096,0x80000400)),seg('__DATA',49152,4096,45056,4096,3,sec('__nl_symbol_ptr','__DATA',49152,36,45056,6)+sec('__program_vars','__DATA',49188,20,45092,0)+sec('__data','__DATA',49208,4040,45112,0)),seg('__LINKEDIT',53248,4096,base,linksize,1),cmd(0x80000022,le(0,0,base,len(bind),0,0,0,0,0,0)),cmd(2,le(base+len(bind),9,base+len(bind)+len(sy)+len(ind),len(st))),cmd(11,le(0,0,0,0,0,9,0,0,0,0,0,0,base+len(bind)+len(sy),9,0,0,0,0)),cmd(14,le(12)+pad(z('/usr/lib/dyld'),4)),cmd(0x25,le(0x50100,0x50100)),cmd(5,le(1,17,*([0]*15),8192,0))]
commands += [cmd(12,le(24,2,0x10000,0x10000)+pad(z(l),4)) for l in libs]
commands += [cmd(0x1b,hashlib.sha256(raw).digest()[:16]),cmd(0x1d,le(sigoff,sigsize))]
lc=b''.join(commands)
m=(le(0xfeedface,12,9,2,len(commands),len(lc),0x85)+lc).ljust(4096,b'\0')
m=((m+raw).ljust(45092,b"\0")+le(4096,0xc080,0xc084,0xc088,0xc08c)+bytes(72)+le(0,0,0,0xc090)+z("Button")).ljust(base,b'\0')+link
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
