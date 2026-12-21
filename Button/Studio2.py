import os,sys,time,zipfile,json,re,subprocess,hashlib,shutil,tempfile,uuid,threading,traceback,io,contextlib
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtNetwork import QLocalServer
frozen=getattr(sys,'frozen',False)
HERE=Path(sys.executable if frozen else __file__).resolve().parent
ROOT=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ClassicStudio'/'v2'
HOME=ROOT/'Projects'

FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
builder=(Path(__file__).parent/'builder.txt').read_text('utf8')
prefix,ref,tail=builder.split("'''",2)
sha=lambda b:hashlib.sha256(b).hexdigest()
def load(p,d=None):return json.loads(p.read_text('utf8')) if p.is_file() else d
def write(p,data):
 q=p.with_name(uuid.uuid4().hex+'.tmp');q.write_text(data,'utf8');q.replace(p)
def save(p,d):write(p,json.dumps(d,ensure_ascii=False,indent=2))
def info(p):return load(p/'project.json')
def ipa(p):return p/'Build'/(p.name+'.ipa')
def fresh(p):return ipa(p).exists() and load(p/'last.json',{}).get('input')==stamp(p)
def stamp(p):return sha((p/'app.c').read_bytes()+(p/'project.json').read_bytes())
def run(cmd,limit=90,**kwargs):
 r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=limit,creationflags=FLAGS,**kwargs)
 text=r.stdout.decode('utf8','replace')
 if r.returncode:raise RuntimeError(text[-3000:] or 'Код ошибки '+str(r.returncode))
 return text
def compileipa(p):
 t=time.monotonic();d=info(p);before=stamp(p);src=(p/'app.c').read_text('utf8')
 zig=HERE/'ziglang'/('zig.exe' if os.name=='nt' else 'zig')
 if not zig.exists() and not frozen:
  import ziglang
  zig=Path(ziglang.__file__).parent/zig.name
 report=['Classic Studio 0.2.0   /   '+p.name,'Target: arm-ios.5.1   •   ARMv7   •   Cortex-A8']
 with tempfile.TemporaryDirectory() as tmp:
  wd=Path(tmp)
  def invoke(*args):
   text=run([str(zig),*args],cwd=wd)
   report.append('✓  zig '+args[0]+'   →   '+args[-1])
   if 'warning:' in text:report.append(text.strip())
  b=tail[tail.index("Path('app.c')"):]
  b=b[:b.index('def run(')]+b[b.index("run('cc'"):]
  b=b.replace("Path('","fp('").replace("zipfile.ZipFile('ButtonWin.ipa'","zipfile.ZipFile(fp('ButtonWin.ipa')").replace("bid='kz.classic.gallery5'","bid=identif").replace("DisplayName='Галерея UIKit'","DisplayName=caption")
  if d['type']=='canvas':
   b=b.replace("['UIInterfaceOrientationLandscapeRight','UIInterfaceOrientationLandscapeLeft']","['UIInterfaceOrientationPortrait']").replace('UIInterfaceOrientationLandscapeRight','UIInterfaceOrientationPortrait')
  import struct,plistlib
  exec(compile(b,'builder','exec'),dict(code=src,run=invoke,fp=lambda n:wd/n,struct=struct,plistlib=plistlib,zipfile=zipfile,hashlib=hashlib,caption=d['name'],identif=d['id'],print=lambda *a:None))
  pkg=wd/'ButtonWin.ipa'
  with zipfile.ZipFile(pkg) as f:
   assert f.testzip()==None and plistlib.loads(f.read('Payload/Button.app/Info.plist'))['CFBundleIdentifier']==d['id']
   assert struct.unpack('<III',f.read('Payload/Button.app/Button')[:12])==(0xfeedface,12,9)
  if stamp(p)!=before:raise ValueError('Проект изменён во время сборки')
  dest=ipa(p);dest.parent.mkdir(exist_ok=True)
  tmpfile=dest.with_suffix('.new');shutil.copyfile(pkg,tmpfile);tmpfile.replace(dest)
  h=sha(dest.read_bytes())
  report+=['✓  Mach-O ARMv7   •   Info.plist   •   ZIP','SHA-256   '+h]
  save(p/'last.json',dict(input=before,hash=h,sec=round(time.monotonic()-t,2),log='\n'.join(report)))
 return '\n'.join(report)
types=['UIButton','UILabel','UISwitch','UISlider','UITextField','UIProgressView','UISearchBar','UITextView','UISegmentedControl','UIStepper','UIActivityIndicatorView','UIPageControl']
ru=['Кнопка','Надпись','Переключатель','Ползунок','Строка ввода','Прогресс','Поиск','Текстовое поле','Сегменты','Шаговый ввод','Индикатор','Страницы']
sym=['E8FB','E8D2','E7E8','E9E9','E70F','E9D9','E721','E8A5','E8FD','E948','E895','E8A9']
defaults=[[1,'Мой первый экран',120,92,528,68],[4,'Введите имя',116,218,536,60],[1,'Уведомления',98,330,270,52],[2,'',514,342,79,28],[3,'',116,454,536,44],[5,'',116,545,536,20],[0,'Нажми меня',194,696,380,84]]
def body(items):
 lines=[]
 for i,text,x,y,w,h in items:
  s='"'+text.replace('\\','\\\\').replace('"','\\"').replace('\n',' ').replace('\r',' ')+'"'
  r=f'R({x},{y},{w},{h})'
  if i==0:line=f'button(v,1,1,{s},{r});'
  elif i==1:line=f'label(v,{s},{r});'
  elif i==8:line='a=msg(alloc("UISegmentedControl"),"initWithItems:",arr(str("День"),str("Неделя"),str("Месяц")));put(v,a,'+r+');msg(a,"setSelectedSegmentIndex:",0);msg(a,"release");'
  else:
   line=f'a=put(v,obj("{types[i]}"),{r});'+{2:'msg(a,"setOn:",1);',3:'fset(a,"setValue:",.5f);act(a,2,4096);',4:'msg(a,"setBorderStyle:",3);msg(a,"setPlaceholder:",str('+s+'));act(a,3,1<<19);',5:'progress=a;fset(a,"setProgress:",.5f);',6:'msg(a,"setPlaceholder:",str('+s+'));',7:'msg(a,"setText:",str('+s+'));',10:'msg(a,"startAnimating");',11:'msg(a,"setNumberOfPages:",4);msg(a,"setCurrentPage:",1);'}.get(i,'')
  lines.append(' '+line)
 return '\n'.join(lines)
start='// Studio: begin';end='// Studio: end'
def template(items):
 return ref[:ref.index('static Id title')]+r'''
static void tap(Id self,Id cmd,Id b){
 U t=num(b,"tag");
 if(t==1){char buf[64];msg(area,"endEditing:",1);
 F(7,int(*)(char*,U,const char*,...))(buf,64,"Нажатий: %u",++count);
 msg(b,"setTitle:forState:",str(buf),0);}
 if(t==2 && progress)fset(progress,"setProgress:",F(2,float(*)(Id,Id))(b,sel("value")));
 if(t==3)msg(b,"resignFirstResponder");
}
static signed char launch(Id self,Id cmd,Id app,Id opts){
 owner=self;
 window=msg(alloc("UIWindow"),"initWithFrame:",R(0,0,768,1024));
 Id root=obj("UIViewController");Id v=msg(root,"view");area=v;
 bg(v,"groupTableViewBackgroundColor");Id a=0;
// Studio: begin
'''+body(items)+r'''
// Studio: end
 msg(window,"setRootViewController:",root);msg(window,"makeKeyAndVisible");return 1;
}
'''+ '\n'.join(l for l in ref[ref.index('__attribute__((used))'):].splitlines() if not l.strip().startswith(('controller(','meth(')))+'\n'
def create(name,kind):
 key='gallery' if kind=='gallery' else 'screen'+uuid.uuid4().hex[:8]
 p=HOME/key;p.mkdir()
 save(p/'project.json',dict(name=name,type=kind,id='kz.classic.gallery5' if kind=='gallery' else 'kz.studio.'+key))
 if kind=='canvas':save(p/'layout.json',defaults)
 write(p/'app.c',ref if kind=='gallery' else template(defaults))
 return p
def init():
 HOME.mkdir(parents=True,exist_ok=True)
 if not list(HOME.glob('*/project.json')):
  create('Галерея UIKit','gallery');create('Первый экран','canvas')
def projects():return sorted([x.parent for x in HOME.glob('*/project.json')],key=lambda p:info(p)['name'])
def sync(p,items):
 c=(p/'app.c').read_text('utf8')
 if c.count(start)!=1 or c.count(end)!=1 or c.index(start)>c.index(end):raise ValueError('Восстанови границы Studio в app.c')
 write(p/'app.c',c.split(start)[0]+start+'\n'+body(items)+'\n'+end+c.split(end)[1]);save(p/'layout.json',items)
css="""
QWidget{font:14px 'Segoe UI';color:#152849;background:transparent}
#root{background:#f4f7fc}
#rail{background:qlineargradient(x1:0,y1:0,x2:0.3,y2:1,stop:0 #daeaff,stop:0.54 #e4ecfa,stop:1 #eae5fc);border-right:1px solid #d9e0ed}
#card{background:#fff;border-radius:14px;border:1px solid #dfe5ef}
#hero{border-radius:17px;background:qlineargradient(x1:0,y1:1,x2:1,y2:0,stop:0 #143383,stop:.6 #295ed1,stop:1 #6184f0)}
QPushButton{background:white;border:1px solid #d5dfeb;border-radius:8px;padding:0 9px;font-weight:600}
QPushButton:hover{background:#e9f2ff;border-color:#728ef5}
QPushButton:disabled{color:#8192ac;background:#e4eaf3}
QPushButton#primary{color:white;background:#2456cc;border:0}
QPushButton#primary:hover{background:#143eab}
QLineEdit,QSpinBox,QComboBox{border:1px solid #ced9e9;border-bottom:2px solid #9dadc4;background:white;border-radius:6px;padding:4px}
QLineEdit:focus,QSpinBox:focus{border-bottom:2px solid #2964dd}
QPlainTextEdit{font:14px 'Consolas';border:none;background:white;selection-background-color:#b1d1ff;selection-color:#182c4a}
QScrollBar:vertical{background:#f3f5fa;width:9px}
QScrollBar::handle:vertical{background:#adbedc;border-radius:4px;min-height:32px}
"""
ink='#142a48';muted='#526789';blue='#2356c5';green='#087657'
def box(w,x,y,a,b,style='card'):
 q=QFrame(w);q.setGeometry(x,y,a,b)
 if style.startswith('#'):q.setStyleSheet('QFrame#tile{background:'+style+';border-radius:10px}');q.setObjectName('tile')
 else:q.setObjectName(style)
 return q
def lab(w,s,x,y,a,b=24,size=14,color=ink,bold=0,font='Segoe UI',center=False):
 l=QLabel(w);l.setTextFormat(Qt.PlainText);l.setText(s);l.setGeometry(x,y,a,b)
 l.setStyleSheet(f"font:{600 if bold else 400} {size}px '{font}';color:{color};background:transparent;border:none")
 l.setAlignment(Qt.AlignCenter if center else Qt.AlignVCenter|Qt.AlignLeft);return l
def ico(w,s,x,y,size=21,color=blue):
 return lab(w,chr(int(s,16)),x,y,size+8,size+8,size,color,0,'Segoe MDL2 Assets',True)
def btn(w,s,x,y,a,f,primary=False,h=37):
 b=QPushButton(s,w);b.setGeometry(x,y,a,h);b.setCursor(Qt.PointingHandCursor)
 if primary:b.setObjectName('primary')
 b.clicked.connect(lambda checked=False:f());return b
def badge(w,s,x,y,a,good=False):
 q=box(w,x,y,a,28,'#def6eb' if good else '#eaf0ff');lab(q,s,0,0,a,28,12,green if good else blue,1,center=True)
def openpath(p):QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
def edit(w,s,x,y,a):
 e=QLineEdit(s,w);e.setGeometry(x,y,a,35);return e
def tile(w,s,x,y,c=blue):
 q=box(w,x,y,46,46,'#e7eeff' if c==blue else '#e9f8f4');ico(q,s,7,7,24,c)
def textblock(w,s,x,y,width,h):
 l=lab(w,s,x,y,width,h,14,muted);l.setWordWrap(True);return l
class Art(QWidget):
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
  for radius in [174,139,104]:p.setBrush(QColor(225,245,255,19));p.drawEllipse(QPoint(188,90),radius,radius)
  p.translate(172,86);p.rotate(-12)
  def draw(x,y,w,h,c,r=8):
   p.setBrush(QColor(c));p.drawRoundedRect(x,y,w,h,r,r)
  draw(-98,-56,208,136,'#1941a2',13);draw(-105,-66,208,136,'#112650',13);draw(-93,-54,177,113,'#f6faff')
  draw(-93,-54,177,22,'#a5c5f7');draw(-93,-43,177,12,'#a5c5f7',0);draw(-92,-31,54,89,'#e2edff',2)
  for k in range(4):draw(-86,-22+20*k,40,12,'#5180df' if not k else '#bbcff2',4)
  for k in range(3):draw(-23,-16+k*20,89-15*k,6,['#507dd6','#b4c6e9','#b4c6e9'][k],3)
  draw(-23,38,56,12,'#4474ec',4);draw(89,-4,9,9,'#8290bb',4)
  p.rotate(12);draw(40,10,82,62,'#c5f5ef',12);p.setPen(QColor('#1654b3'));p.setFont(QFont('Consolas',21,QFont.Bold));p.drawText(QRect(40,10,82,62),Qt.AlignCenter,'</>');p.end()
class Canvas(QWidget):
 def __init__(self,parent,ui):
  super().__init__(parent);self.ui=ui;self.setGeometry(159,41,384,502);self.setMouseTracking(True)
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.fillRect(self.rect(),QColor('#f2f4fa'))
  for x in range(8,384,12):
   p.setPen(QColor('#d6deec'))
   for y in range(8,502,12):p.drawPoint(x,y)
  for k,(i,s,x,y,w,h) in enumerate(self.ui.items):
   r=QRectF(x/2,y/2,w/2,h/2);p.setPen(Qt.NoPen);p.setBrush(QColor('#ffffff'))
   if i!=1:p.drawRoundedRect(r,6,6)
   if i in [3,5]:
    p.setPen(QPen(QColor('#becde6'),4));p.drawLine(r.left()+4,r.center().y(),r.right()-4,r.center().y());p.setPen(QPen(QColor(blue),4));p.drawLine(r.left()+4,r.center().y(),r.center().x(),r.center().y())
    if i==3:p.setPen(QPen(QColor('#93a5d0'),1));p.drawEllipse(r.center(),8,8)
   elif i==2:
    p.setBrush(QColor('#169d84'));p.drawRoundedRect(r,8,8);p.setBrush(Qt.white);p.drawEllipse(QPointF(r.right()-8,r.center().y()),6,6)
   else:
    p.setPen(QColor(blue if i==0 else ink));p.setFont(QFont('Segoe UI',10 if i!=1 or k else 14,QFont.DemiBold));p.drawText(r,Qt.AlignCenter,s or ru[i])
   if self.ui.sel==k:
    p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor('#2e67fa'),2));p.drawRoundedRect(r.adjusted(-3,-3,3,3),6,6);p.setBrush(Qt.white)
    for a in [r.topLeft(),r.topRight(),r.bottomLeft(),r.bottomRight()]:p.drawRect(QRectF(a.x()-3,a.y()-3,6,6))
  p.end()
 def mousePressEvent(self,e):
  self.drag=None
  for k in reversed(range(len(self.ui.items))):
   _,_,x,y,w,h=self.ui.items[k]
   if QRectF(x/2,y/2,w/2,h/2).adjusted(-4,-4,4,4).contains(e.position()):
    self.ui.select(k);self.drag=(e.position(),x,y);break
 def mouseMoveEvent(self,e):
  if not e.buttons() or not getattr(self,'drag',None):return
  p,x,y=self.drag;v=e.position()-p;m=self.ui.items[self.ui.sel];m[2]=max(0,min(768-m[4],int(x+v.x()*2)));m[3]=max(0,min(1004-m[5],int(y+v.y()*2)));self.ui.select(self.ui.sel)
 def mouseReleaseEvent(self,e):
  if getattr(self,'drag',None):self.ui.commit();self.drag=None
class High(QSyntaxHighlighter):
 def highlightBlock(self,t):
  for pat,c in [(r'\b(static|void|Id|return|if|for|else|char|U|typedef|unsigned|float|int|define)\b','#7452c9'),(r'\b\w+(?=\()','#1658ad'),(r'"[^"]*"','#087963'),(r'//.*','#8190a8')]:
   for m in re.finditer(pat,t):self.setFormat(m.start(),len(m[0]),QColor(c))
class Signals(QObject):finish=Signal(object)
class Window(QWidget):
 pages=['Проекты','Редактор','Конструктор','Компоненты','Сборка','Устройства','Интеграции','Настройки']
 icons=['E8F1','E943','E8A1','ECA5','E768','E8CC','E71B','E713']
 def __init__(self):
  super().__init__();init();self.cfg=load(ROOT/'prefs.json',{});self.p=next((p for p in projects() if p.name==self.cfg.get('last')),projects()[0])
  self.setWindowTitle('Classic Studio   •   0.2.0');self.resize(1180,766);self.setMinimumSize(900,600);self.setStyleSheet(css)
  outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0);scroll=QScrollArea();scroll.setFrameShape(QFrame.NoFrame);outer.addWidget(scroll)
  self.root=QWidget();self.root.setFixedSize(1160,740);self.root.setObjectName('root');scroll.setWidget(self.root);scroll.setAlignment(Qt.AlignCenter)
  self.page=None;self.edit=None;self.busy=False;self.sel=0;self.udid='';self.status='Подключи iPad и нажми «Найти».';self.log='';self.shot=None;self.signal=Signals();self.signal.finish.connect(self.finish)
  self.go(0)
  QShortcut(QKeySequence('Ctrl+S'),self,activated=self.persist);QShortcut(QKeySequence('Ctrl+B'),self,activated=self.build)
 def persist(self):
  if self.edit is not None and self.edit.document().isModified():
   if stamp(self.p)!=self.original:raise ValueError('Файл изменился на диске. Скопируй правки перед перезапуском.')
   write(self.p/'app.c',self.edit.toPlainText());self.original=stamp(self.p);self.edit.document().setModified(False);self.saved.setText('Сохранено')
 def closeEvent(self,e):
  if self.busy:e.ignore();return
  try:self.persist()
  except Exception as ex:e.ignore();QMessageBox.warning(self,'Редактор',str(ex))
 def pref(self):save(ROOT/'prefs.json',self.cfg)
 def task(self,f,cb):
  if self.busy:return
  self.busy=True;self.root.setEnabled(False);self.cb=cb;QApplication.setOverrideCursor(Qt.WaitCursor)
  def work():
   try:r=f()
   except Exception as ex:r=ex
   self.signal.finish.emit(r)
  threading.Thread(target=work,daemon=True).start()
 def finish(self,r):
  self.busy=False;self.root.setEnabled(True);QApplication.restoreOverrideCursor();self.cb(r)
 def go(self,n,p=None):
  if self.busy:return
  self.persist();self.edit=None
  if p:self.p=p;self.log='';self.cfg['last']=p.name;self.pref()
  if n==2 and info(self.p)['type']!='canvas':
   q=next((p for p in projects() if info(p)['type']=='canvas'),None)
   if not q:q=create('Первый экран','canvas')
   self.p=q;self.cfg["last"]=q.name;self.pref();self.log=''
  if self.page:self.page.hide();self.page.deleteLater()
  self.n=n;self.page=box(self.root,0,0,1160,740,'root');rail=box(self.page,0,0,219,740,'rail')
  logo=box(rail,18,23,40,40,blue);ico(logo,'E943',4,4,24,'white');lab(rail,'Classic Studio',68,21,145,42,19,ink,1)
  lab(rail,'РАЗРАБОТКА',23,100,163,20,11,muted,1)
  for i,s in enumerate(self.pages):
   y=135+47*i+(45 if i>=4 else 0)
   if i==4:lab(rail,'ИНСТРУМЕНТЫ',23,337,175,20,11,muted,1)
   if i==n:
    box(rail,11,y,196,41,'#ffffff');q=box(rail,12,y+9,4,23,'');q.setStyleSheet('background:#2866da;border-radius:2px')
   ico(rail,self.icons[i],22,y+7,19,blue if i==n else ink);lab(rail,s,59,y,146,41,15,blue if i==n else ink,int(i==n))
   b=btn(rail,'',11,y,196,lambda i=i:self.go(i),h=41);b.setStyleSheet('QPushButton{background:transparent;border:none} QPushButton:hover{background:rgba(92,132,221,28)}')
  lab(rail,'CLASSIC STUDIO  /  0.2.0',23,651,190,25,11,muted,1);lab(rail,'Windows   •   ARMv7',23,679,180,24,13,ink)
  self.w=w=box(self.page,247,0,884,740,'')
  lab(w,self.pages[n],0,19,480,47,29,ink,1)
  lab(w,'Рабочая область   /   '+info(self.p)['name'],2,65,500,22,13,muted)
  btn(w,'Собрать IPA',731,32,153,self.build,True,41)
  [self.home,self.editor,self.design,self.library,self.buildview,self.device,self.links,self.settings][n]()
  self.page.show()
 def home(self):
  w=self.w;hero=box(w,0,111,884,202,'hero');p=self.p
  lab(hero,'АКТИВНЫЙ ПРОЕКТ',29,22,390,24,12,'#cfdeff',1);lab(hero,info(p)['name'],28,49,556,50,32,'white',1);lab(hero,'iPad 1    /    iOS 5.1.1    /    '+info(p)['id'],30,103,560,25,14,'#e1edff')
  btn(hero,'Открыть код',29,143,145,lambda:self.go(1));btn(hero,'Папка проекта',186,143,160,lambda:openpath(p))
  art=Art(hero);art.setGeometry(532,0,352,202)
  lab(w,'Мои проекты',1,341,280,40,21,ink,1);btn(w,'Импорт ZIP',581,342,132,self.importzip);btn(w,'+  Новый проект',725,342,159,self.new,True)
  sc=QScrollArea(w);sc.setGeometry(0,400,884,314);sc.setFrameShape(QFrame.NoFrame);inner=QWidget();inner.setFixedSize(864,max(290,105*len(projects())));sc.setWidget(inner)
  for i,q in enumerate(projects()):
   row=box(inner,0,i*105,863,93);canvas=info(q)['type']=='canvas';tile(row,'E8A1' if canvas else 'ECA5',19,23,green if canvas else blue)
   lab(row,info(q)['name'],82,14,350,33,17,ink,1);lab(row,'Макет   •   768 × 1004' if canvas else 'Пример   •   Две панели',82,49,382,24,13,muted)
   badge(row,'IPA готов' if fresh(q) else 'Исходники',448,32,113,fresh(q))
   btn(row,'Макет' if canvas else 'Код',600,27,101,lambda q=q,c=canvas:self.go(2 if c else 1,q))
   btn(row,'Выбрать',714,27,124,lambda q=q:self.go(0,q))
 def new(self):
  name,yes=QInputDialog.getText(self,'Новый проект','Название экрана iPad')
  if yes and name.strip():self.go(2,create(name.strip()[:35],'canvas'))
 def archive(self,to):
  self.persist()
  with zipfile.ZipFile(to,'w',zipfile.ZIP_DEFLATED) as z:
   for f in ['project.json','app.c','layout.json']:
    if (self.p/f).exists():z.write(self.p/f,f)
 def export(self):
  f,_=QFileDialog.getSaveFileName(self,'Экспорт',self.p.name+'.zip','ZIP (*.zip)')
  if f:self.archive(f)
 def importzip(self):
  f,_=QFileDialog.getOpenFileName(self,'Проект Classic Studio','','ZIP (*.zip)')
  if not f:return
  with zipfile.ZipFile(f) as z:
   if sum(i.file_size for i in z.infolist())>4000000:raise ValueError('Слишком большой проект')
   d=json.loads(z.read('project.json'));c=z.read('app.c').decode('utf8');kind=d['type']
   if kind not in ['canvas','gallery'] or not re.fullmatch('[a-zA-Z0-9.-]+',d['id']):raise ValueError('Неверные параметры проекта')
   if kind=='canvas':
    layout=json.loads(z.read('layout.json'));body(layout)
   p=HOME/('import'+uuid.uuid4().hex[:8]);p.mkdir();save(p/'project.json',d);write(p/'app.c',c)
   if kind=='canvas':save(p/'layout.json',layout)
  self.go(1,p)
 def editor(self):
  w=self.w;btn(w,'Экспорт ZIP',586,34,131,self.export)
  q=box(w,0,108,883,608);tile(q,'E943',17,13);lab(q,'app.c',76,12,120,26,17,ink,1);self.saved=lab(q,'Сохранено',76,37,145,22,12,green)
  find=edit(q,'',382,17,214);find.setPlaceholderText('Найти в файле')
  btn(q,'Далее',603,16,82,lambda:self.find(find.text()));btn(q,'Сохранить',698,16,165,self.persist)
  self.edit=e=QPlainTextEdit(q);e.setGeometry(23,79,842,480);e.setLineWrapMode(QPlainTextEdit.NoWrap);self.original=stamp(self.p)
  e.setPlainText((self.p/'app.c').read_text('utf8'));self.hl=High(e.document());e.textChanged.connect(lambda:self.saved.setText('Есть изменения'))
  lab(q,'C   /   UIKit через Objective-C Runtime                 UTF-8                       Ctrl+S   Сохранить        Ctrl+B   Собрать',21,567,848,28,13,muted)
 def find(self,s):
  if not self.edit.find(s):self.edit.moveCursor(QTextCursor.Start);self.edit.find(s)
 def design(self):
  w=self.w;self.items=load(self.p/'layout.json');self.sel=min(max(0,self.sel),len(self.items)-1)
  q=box(w,0,109,700,605);lab(q,'Схема iPad    /    768 × 1004',16,7,520,26,13,muted,1)
  for i in range(12):
   b=btn(q,'+ '+ru[i],10,48+42*i,135,lambda i=i:self.add(i),h=34);b.setStyleSheet('font-size:12px;text-align:left;padding-left:6px')
  self.canvas=Canvas(q,self);lab(q,'Перетащи элемент. Изменения сохраняются в app.c.',160,552,524,40,13,muted)
  side=box(w,560,109,324,605);lab(side,'Свойства',20,14,279,37,20,ink,1);self.desc=lab(side,'',21,56,282,31,15,blue,1,'Consolas')
  lab(side,'Текст',21,101,160,25,13,muted);self.caption=edit(side,'',20,130,280);self.caption.textEdited.connect(self.change)
  self.dims=[]
  for i,k in enumerate(['X','Y','Ширина','Высота']):
   x=20+i%2*147;y=186+i//2*78;lab(side,k,x,y,134,22,13,muted)
   a=QSpinBox(side);a.setGeometry(x,y+24,132,34);a.setRange(1 if i>1 else 0,1004 if i%2 else 768);self.dims.append(a);a.valueChanged.connect(self.change)
  btn(side,'Удалить элемент',20,363,280,self.remove);btn(side,'Открыть app.c',20,413,280,lambda:self.go(1),True)
  textblock(side,'Макет отражает координаты. Вид элементов определит UIKit на устройстве.',20,469,281,106)
  self.select(self.sel)
 def select(self,k):
  self.sel=k;m=self.items[k];self.desc.setText(types[m[0]]);self.caption.setText(m[1]);self.caption.setEnabled(m[0] in [0,1,4,6,7])
  for a,n in zip(self.dims,m[2:]):a.blockSignals(True);a.setValue(n);a.blockSignals(False)
  self.canvas.update()
 def change(self,*a):
  m=self.items[self.sel];m[1]=self.caption.text();m[2:]=[q.value() for q in self.dims];m[2]=min(m[2],768-m[4]);m[3]=min(m[3],1004-m[5]);self.canvas.update();self.commit()
 def commit(self):sync(self.p,self.items)
 def add(self,i):
  if self.n!=2:self.go(2)
  w,h={2:(79,30),3:(360,42),5:(360,24),7:(400,155),9:(96,32),10:(40,40)}.get(i,(312,56))
  self.items.append([i,ru[i] if i in [0,1,4,6,7] else '',384-w//2,590+(len(self.items)%7)*12,w,h]);self.select(len(self.items)-1);self.commit()
 def remove(self):
  if len(self.items)>1:self.items.pop(self.sel);self.select(0);self.commit()
 def library(self):
  w=self.w;lab(w,'12 элементов   •   Добавление в последний макет iPad',0,104,790,32,15,muted)
  for i,s in enumerate(types):
   q=box(w,i%3*298,151+i//3*142,286,130);tile(q,sym[i],14,15,blue if i%2 else green)
   lab(q,ru[i],72,14,206,25,15,ink,1);lab(q,s,72,40,210,23,13,muted,0,'Consolas')
   btn(q,'+  Добавить',14,81,255,lambda i=i:self.add(i),h=33)
 def build(self):
  if self.busy:return
  self.go(4);self.log='Сборка…';self.viewer.setPlainText(self.log);self.task(lambda:compileipa(self.p),self.built)
 def built(self,r):
  self.log=str(r);self.go(4)
  if not isinstance(r,Exception) and self.cfg.get('auto') and self.udid:self.install()
 def buildview(self):
  w=self.w;ok=fresh(self.p);d=load(self.p/'last.json',{});q=box(w,0,110,884,122);tile(q,'E73E' if ok else 'E768',22,26,green if ok else blue)
  lab(q,'IPA собран' if ok else 'Нужна сборка',85,17,450,37,22,ink,1)
  lab(q,ipa(self.p).name+'    •    ARMv7    •    '+str(d.get('sec','—'))+' с',86,63,480,29,14,muted)
  btn(q,'Папка IPA',579,39,126,lambda:openpath(ipa(self.p).parent)).setEnabled(ok)
  btn(q,'К устройству',718,39,142,lambda:self.go(5),True)
  q=box(w,0,250,884,467);lab(q,'Журнал сборки',20,11,478,44,19,ink,1)
  btn(q,'Копировать',724,14,139,lambda:QApplication.clipboard().setText(self.viewer.toPlainText()))
  self.viewer=v=QPlainTextEdit(q);v.setGeometry(19,67,846,375);v.setReadOnly(True);v.setStyleSheet("background:#13223b;color:#d2eaff;font:14px Consolas;padding:16px;border-radius:11px")
  v.setPlainText(self.log or d.get('log','Нажми «Собрать IPA», чтобы запустить компилятор.').replace('\n','\n\n'))
 def device(self):
  w=self.w;q=box(w,0,110,884,245);tile(q,'E8CC',22,22)
  lab(q,'iPad   /   '+('Подключён' if self.udid else 'Ожидание подключения'),84,19,560,36,21,ink,1)
  self.mode=QComboBox(q);self.mode.addItems(['USB','Wi-Fi']);self.mode.setCurrentIndex(int(self.cfg.get('wifi',False)));self.mode.setGeometry(84,71,211,36);self.mode.currentIndexChanged.connect(self.modechange)
  btn(q,'Найти',311,71,120,self.detect,True);btn(q,'Настройки',714,70,144,lambda:self.go(7))
  textblock(q,self.status[:218],84,110,760,66)
  auto=QCheckBox('Устанавливать после успешной сборки на выбранный iPad',q);auto.setGeometry(84,180,740,38);auto.setChecked(bool(self.cfg.get('auto')));auto.toggled.connect(self.toggle)
  for i,(t,d,f,s) in enumerate([('Установка IPA','Текущая сборка и выбранное устройство',self.install,'Установить'),('Снимок экрана','Нужен совместимый образ разработчика на iPad',self.capture,'Снять экран'),('Галерея устройства','Открыть локальную папку со снимками',lambda:openpath(ROOT/'Screens'),'Открыть')]):
   q=box(w,0,373+114*i,884,101);tile(q,['E896','E722','EB9F'][i],20,26);lab(q,t,85,15,540,31,17,ink,1);lab(q,d,85,48,555,31,14,muted)
   b=btn(q,s,689,31,172,f);b.setEnabled(i==2 or bool(self.udid) and (i!=0 or fresh(self.p)))
 def toggle(self,v):self.cfg['auto']=v;self.pref()
 def modechange(self,i):self.cfg['wifi']=bool(i);self.pref();self.udid='';self.status='Выполни поиск в выбранном режиме.';self.go(5)
 def detect(self):self.integration('detect')
 def install(self):self.integration('install')
 def capture(self):self.integration('capture')
 def notice(self,r):self.integration('notice',r)
 def tool(self,n):return self.integration('tool',n)
 def args(self):return self.integration('args')
 def links(self):
  w=self.w;linked=cloud=False
  if (HERE/'connections.py').exists():
   linked,cloud=self.integration('states')
  for i,(k,name,desc,state,actions) in enumerate([
  ('E80F','Hub','Добавляет приложение в локальную библиотеку. Перед добавлением закрой Hub, включая значок в трее.','Найден' if linked else 'Не найден',[('Добавить в Hub',self.register),('Запустить Hub',self.runhub)]),
  ('E753','MyCloud','Сохранение в существующий зашифрованный блок. Пароль используется только для выбранной операции.','Папка задана' if cloud else 'Нет папки',[('Исходники',lambda:self.backup(0)),('Сборка IPA',lambda:self.backup(1)),('Папка',lambda:self.folder('cloud'))]),
  ('E71B','MCP   /   stdio','Локальный сервер для просмотра проектов, чтения app.c и запуска сборки. Нужен клиент MCP с поддержкой stdio.','Локально',[('Копировать конфигурацию',self.mcp),('Проверить',self.checkmcp)])]):
   q=box(w,0,109+i*205,884,190);tile(q,k,22,21,green if i==1 else blue);lab(q,name,84,20,440,36,21,ink,1);badge(q,state,704,24,151,i==2 or bool(cloud if i else linked))
   textblock(q,desc,85,60,714,54);x=85
   for title,f in actions:
    a=243 if len(title)>17 else 162;btn(q,title,x,130,a,f);x+=a+12
 def integration(self,fn,*args):
  data=(HERE/'connections.py').read_bytes()
  if sha(data)!='a8ca137df63069a8b73e82c0ef5d456db8b44775ac39e80e58b5f5b2904980a5':raise ValueError('Проверь комплектность архива Studio.')
  mod=globals().copy();exec(compile(data,'connections.py','exec'),mod);return mod[fn](self,*args)
 def register(self):self.integration('register')
 def runhub(self):self.integration('runhub')
 def backup(self,i):self.integration('backup',i)
 def mcp(self):self.integration('mcp')
 def checkmcp(self):self.integration('checkmcp')
 def ok(self,t):QMessageBox.information(self,'Classic Studio',t)
 def folder(self,k):
  d=QFileDialog.getExistingDirectory(self,'Выбери папку')
  if d:self.cfg[k]=d;self.pref();self.go(self.n)
 def settings(self):
  w=self.w
  for i,(name,value,action,cap) in enumerate([('Папка проектов',str(HOME),lambda:openpath(HOME),'Открыть'),('Утилиты libimobiledevice',self.cfg.get('tools','Выбери папку с idevice_id, ideviceinstaller и idevicescreenshot'),lambda:self.folder('tools'),'Выбрать'),('Снимки экрана',str(ROOT/'Screens'),lambda:openpath(ROOT/'Screens'),'Открыть'),('Компилятор','Zig 0.13.0   /   arm-ios.5.1   /   Cortex-A8',lambda:self.go(4),'К сборке')]):
   q=box(w,0,110+118*i,884,104);lab(q,name,20,14,630,32,17,ink,1);lab(q,value,20,49,675,30,14,muted).setToolTip(value);btn(q,cap,713,31,148,action)
  q=box(w,0,587,884,123,'#e5edff');lab(q,'Classic Studio   0.2.0',22,15,568,37,18,blue,1);textblock(q,'Для iPad первого поколения с iOS 5.1.1. Сборки используют системный UIKit на планшете. Проекты хранятся локально до ручного экспорта.',22,50,825,61)
def main():
 init();(ROOT/'Screens').mkdir(exist_ok=True)
 if '--build' in sys.argv:
  n=sys.argv[-1];p=next(x for x in projects() if x.name==n);compileipa(p);return
 app=QApplication(sys.argv)
 def fail(t,v,tb):
  if '--capture' in sys.argv:
   Path('failure.txt').write_text(''.join(traceback.format_exception(t,v,tb)),'utf8');os._exit(3)
  QMessageBox.warning(None,'Classic Studio',str(v)[:800])
 sys.excepthook=fail
 if '--capture' in sys.argv:
  for p in projects():compileipa(p)
 w=Window();w.show()
 if '--capture' in sys.argv:
  refp,canvas=projects()
  for n in range(8):
   w.go(n,canvas if n==2 else refp)
   if n==2:w.select(6)
   if n==1:w.edit.find('static Id button');w.edit.centerCursor()
   for k in range(5):app.processEvents()
   assert w.root.grab().save('Studio'+str(n)+'.png')
  return
 sys.exit(app.exec())
if __name__=='__main__':main()
