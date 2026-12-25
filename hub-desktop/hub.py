"""Мои сайты: единый каталог программ, игр и сайтов. Две страницы: «Программы» и «Обновления»."""
import os,sys,time,json,subprocess,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'suite'))
START=time.perf_counter()
from concurrent.futures import ThreadPoolExecutor
from PyQt5.QtCore import Qt,QTimer,QObject,pyqtSignal,QSize,QUrl,QRectF,QLockFile,QFileSystemWatcher,QEvent
from PyQt5.QtGui import QIcon,QPixmap,QPainter,QColor,QDesktopServices,QKeySequence,QPalette
from PyQt5.QtWidgets import QApplication,QMainWindow,QWidget,QFrame,QLabel,QToolButton,QScrollArea,QLineEdit,QVBoxLayout,QHBoxLayout,QGridLayout,QProgressBar,QCheckBox,QSystemTrayIcon,QMenu,QSizePolicy,QShortcut,QFileIconProvider,QGraphicsOpacityEffect
from PyQt5.QtCore import QFileInfo
import hub_sdk as sdk
from store import Store,label,button,frame,h,v,icon
import channel,winfo
from installer import Installer,Busy,Failed
from library import Library
HUB_VERSION="1.0.0"
TITLE='Мои сайты'
BASE=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))
HOME=BASE/'Hub'
CHECK=6*3600
def picture(i,exe,size,ratio=1.0):
 """Объёмная иконка из набора Hub; у чужой программы — её собственная."""
 n=round(size*ratio)
 for p in (ROOT/'icons'/(i+'.png'),HOME/'icons'/(i+'.png')):
  if p.is_file():
   m=QPixmap(str(p))
   if not m.isNull():m=m.scaled(n,n,Qt.KeepAspectRatio,Qt.SmoothTransformation);m.setDevicePixelRatio(ratio);return m
 if exe and Path(exe).is_file() and os.name=='nt':
  m=QFileIconProvider().icon(QFileInfo(str(exe))).pixmap(n,n)
  if not m.isNull():return m
 return icon('monitor','#5d86c9').pixmap(size,size)
class Signals(QObject):
 done=pyqtSignal(object,object,object);step=pyqtSignal(str,str,float)
class Tile(QToolButton):
 def __init__(self,c,click,ratio):
  super().__init__();self.card=c;self.setObjectName('tile');self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon);self.setIconSize(QSize(96,96));self.setFixedSize(148,156);self.setCursor(Qt.PointingHandCursor)
  self.setIcon(QIcon(picture(c['id'],c['exe'],96,ratio)));n=c['name'];self.setText(self.fontMetrics().elidedText(n,Qt.ElideRight,134));self.setToolTip(n if self.text()!=n else '');self.setAccessibleName(n);self.clicked.connect(lambda:click(c['id']))
class Grid(QWidget):
 """Сетка сама подбирает число столбцов под ширину окна."""
 def __init__(self,tiles):
  super().__init__();self.tiles=tiles;self.g=QGridLayout(self);self.g.setContentsMargins(0,0,0,0);self.g.setSpacing(8);self.g.setSizeConstraint(QGridLayout.SetNoConstraint);self.setMinimumWidth(310);self.cols=0;self.fit()
 def fit(self):
  n=max(2,(self.width()+8)//156)
  if n==self.cols:return
  for i in range(self.cols+1):self.g.setColumnStretch(i,0)
  self.cols=n
  for i,t in enumerate(self.tiles):self.g.addWidget(t,i//n,i%n,Qt.AlignHCenter|Qt.AlignTop)
  for i in range(n):self.g.setColumnStretch(i,1)
  self.setFixedHeight(-(-len(self.tiles)//n)*164-8)
 def resizeEvent(self,e):self.fit();super().resizeEvent(e)
class Sheet(QWidget):
 """Карточка поверх страницы. Закрывается кнопкой, клавишей Esc или щелчком рядом."""
 def __init__(self,win,box):
  super().__init__(win.centralWidget());self.win=win;self.box=box;self.setGeometry(win.centralWidget().rect());l=QVBoxLayout(self);l.setContentsMargins(24,24,24,24);l.addWidget(box,0,Qt.AlignCenter);self.show();self.raise_()
 def paintEvent(self,e):
  p=QPainter(self);p.fillRect(self.rect(),QColor(8,14,24,150 if self.win.dark else 96))
 def mousePressEvent(self,e):
  if not self.box.geometry().contains(e.pos()):self.win.close_sheet()
class Look:
 """Оформление прежнего Hub: те же цвета и размеры, взятые из store.py."""
 def __init__(self,dark):self.state={'dark':dark};self.text=''
 def colors(self):return Store.colors(self)
 def setStyleSheet(self,t):self.text=t
class Main(QMainWindow):
 def __init__(self,home=HOME,chan=None,ins=None,lib=None):
  super().__init__();self.home=Path(home);self.home.mkdir(parents=True,exist_ok=True);self.chan=chan or channel.Channel(self.home)
  if ins is None:
   import discovery
   try:desk=discovery.desktop_path()
   except OSError:desk=None
   ins=Installer(self.home,desk,BASE/'Programs',gitlab=self.gitlab)
  self.ins=ins;self.ins.recover_all();self.lib=lib or Library(self.home,self.chan,self.ins);self.state=self.lib.state;self.pool=ThreadPoolExecutor(2);self.sig=Signals();self.sig.done.connect(self._done);self.sig.step.connect(self._step)
  self.page='Программы';self.sheet=None;self.sheet_id=None;self.jobs={};self.queue=[];self.failed={};self.checking=False;self.exiting=False;self.query='';self.rows={};self.processes=[];self.classic=None;self.more=False;self.note='';self.after=None
  self.setWindowTitle(TITLE);self.setWindowIcon(QIcon(str(ROOT/'icons'/'Hub.png')));self.resize(1120,760);self.setMinimumSize(640,520)
  self.shell();self.tray=None;self.setup_tray()
  self.clock=QTimer(self);self.clock.setTimerType(Qt.VeryCoarseTimer);self.clock.timeout.connect(self.check);self.clock.start(CHECK*1000)
  if self.state.get('sync_on_start',True) and self.chan.age()>CHECK:QTimer.singleShot(1500,self.check)
 # --- вид ---
 @property
 def dark(self):
  d=self.state.get('dark')
  if d is None:
   d=False
   if os.name=='nt':
    try:
     import winreg
     with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:d=winreg.QueryValueEx(k,'AppsUseLightTheme')[0]==0
    except OSError:pass
  return bool(d)
 def theme(self):
  base=Look(self.dark);Store.theme(base);p=self.pal=base.colors()
  self.setStyleSheet(base.text+f"""
  QToolButton#tile {{background:{p['bg']};border:1px solid {p['bg']};border-radius:12px;padding:10px 4px 6px 4px;font-size:13px;color:{p['fg']};}}
  QToolButton#tile:hover {{background:{p['card']};border-color:{p['line']};}}
  QToolButton#tile:pressed {{background:{p['selection']};}}
  QToolButton#tile:focus {{border-color:{p['blue']};}}
  QToolButton#gear {{background:transparent;border:0;border-radius:8px;padding:9px;}} QToolButton#gear:hover {{background:{p['hover']};}} QToolButton#gear:focus {{border:1px solid {p['blue']};}}
  QFrame#sheet {{background:{p['card']};border:1px solid {p['line']};border-radius:16px;}}
  QLabel#name {{font-size:24px;font-weight:600;}} QLabel#group {{font-size:14px;color:{p['mute']};font-weight:600;}} QLabel#bad {{font-size:13px;color:{'#ff9d92' if self.dark else '#b3261e'};}}
  QLabel#about {{font-size:14px;color:{p['mute']};}} QLabel#count {{background:{p['primary']};color:#fff;border-radius:9px;font-size:11px;font-weight:600;padding:1px 6px;}}
  QPushButton#primary {{padding:9px 24px;font-size:14px;}} QPushButton#primary:disabled {{background:{p['line']};border-color:{p['line']};color:{p['mute']};}} QPushButton#primary:focus,QPushButton#button:focus,QPushButton#nav:focus,QPushButton#selected:focus {{border:1px solid {p['blue']};}}
  QProgressBar {{background:{p['line']};border:0;border-radius:3px;max-height:6px;min-height:6px;}} QProgressBar::chunk {{background:{p['primary']};border-radius:3px;}}
  QLabel#brand {{font-size:20px;}} QCheckBox {{spacing:10px;padding:5px 0;}} QCheckBox::indicator {{width:18px;height:18px;border:1px solid {p['mute']};border-radius:5px;background:{p['bg']};}} QCheckBox::indicator:checked {{background:{p['primary']};border-color:{p['primary']};image:url({(ROOT/'icons'/'ui-check.png').as_posix()});}} QCheckBox::indicator:focus {{border-color:{p['blue']};}} QToolTip {{background:{p['card']};color:{p['fg']};border:1px solid {p['line']};padding:4px;}}
  """)
 def shell(self):
  self.close_sheet();self.theme();root=QWidget();root.setObjectName('root');self.setCentralWidget(root);row=QHBoxLayout(root);row.setContentsMargins(0,0,0,0);row.setSpacing(0)
  rail=QFrame();rail.setObjectName('rail');rail.setFixedWidth(204);r=QVBoxLayout(rail);r.setContentsMargins(13,22,13,14);r.setSpacing(6)
  logo=QLabel();logo.setPixmap(picture('Hub',None,38,self.devicePixelRatioF()));r.addLayout(h(logo,label(TITLE,'brand'),None));r.addSpacing(20);self.nav={}
  for n,k in (('Программы','grid-2x2'),('Обновления','refresh-cw')):
   b=button(n,lambda _,n=n:self.go(n),'nav',k,self.pal['mute']);b.setMinimumHeight(44);b.setFocusPolicy(Qt.TabFocus);self.nav[n]=b
  self.badge=label('','count');self.badge.setAttribute(Qt.WA_TransparentForMouseEvents);self.badge.setFixedHeight(18);self.badge.setAlignment(Qt.AlignCenter);bl=QHBoxLayout(self.nav['Обновления']);bl.setContentsMargins(0,0,10,0);bl.addStretch();bl.addWidget(self.badge,0,Qt.AlignVCenter)
  for b in self.nav.values():r.addWidget(b)
  r.addStretch();self.gear=QToolButton();self.gear.setObjectName('gear');self.gear.setIcon(icon('settings',self.pal['mute']));self.gear.setIconSize(QSize(20,20));self.gear.setToolTip('Настройки');self.gear.setAccessibleName('Настройки');self.gear.setCursor(Qt.PointingHandCursor);self.gear.clicked.connect(self.settings);r.addWidget(self.gear,0,Qt.AlignLeft)
  row.addWidget(rail);main=QWidget();m=QVBoxLayout(main);m.setContentsMargins(30,22,18,0);m.setSpacing(14)
  self.title=label(self.page,'title');self.search=QLineEdit();self.search.setPlaceholderText('Найти программу');self.search.setAccessibleName('Найти программу');self.search.setMinimumWidth(130);self.search.setMaximumWidth(240);self.search.addAction(icon('search',self.pal['mute']),QLineEdit.LeadingPosition);self.search.setClearButtonEnabled(True);self.search.setText(self.query);self.search.textChanged.connect(self.find)
  self.all=button('Обновить всё',self.update_all,'primary');m.addLayout(h(self.title,None,self.search,self.all));m.itemAt(0).layout().setContentsMargins(0,0,12,0)
  self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);m.addWidget(self.scroll,1);row.addWidget(main,1)
  QShortcut(QKeySequence('Esc'),root,self.close_sheet);QShortcut(QKeySequence('Ctrl+F'),root,lambda:(self.go('Программы'),self.search.setFocus()));QShortcut(QKeySequence('F5'),root,self.check);self.render();self.scroll.setFocus()
 def resizeEvent(self,e):
  super().resizeEvent(e)
  if self.sheet:self.sheet.setGeometry(self.centralWidget().rect())
 def go(self,p):self.page=p;self.close_sheet();self.render();self.scroll.setFocus()
 def find(self,t):self.query=t;self.programs()
 def render(self):
  self.updates=self.lib.updates();n=len(self.updates)+bool(self.own_update())
  for k,b in self.nav.items():b.setObjectName('selected' if k==self.page else 'nav');b.style().unpolish(b);b.style().polish(b)
  self.badge.setText(str(n));self.badge.setVisible(bool(n));self.title.setText(self.page);self.search.setVisible(self.page=='Программы');self.all.setVisible(self.page=='Обновления' and n>0)
  self.programs() if self.page=='Программы' else self.updates_page()
  if self.sheet_id:self.card(self.sheet_id)
 def fill(self,*items):
  w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(0,0,12,24);l.setSpacing(10)
  for i in items:
   if i is None:l.addStretch()
   elif isinstance(i,QWidget):l.addWidget(i)
   else:l.addLayout(i)
  l.addStretch();self.scroll.setWidget(w)
 def programs(self):
  q=self.query.strip().casefold().replace('ё','е');C=[c for c in self.lib.cards() if q in (c['name']+' '+c['about']).casefold().replace('ё','е')];R=self.devicePixelRatioF()
  here=[c for c in C if c['exe']];rest=[c for c in C if not c['exe']];items=[]
  if here:items+=[Grid([Tile(c,self.card,R) for c in here])]
  if rest:
   if here:g=label('Можно открыть или установить','group');g.setContentsMargins(6,22,0,4);items+=[g]
   items+=[Grid([Tile(c,self.card,R) for c in rest])]
  if not C:items=[label('Ничего не нашлось.' if q else 'Список программ пуст. Подключитесь к интернету и нажмите F5.','about')]
  self.fill(*items)
 # --- карточка ---
 def close_sheet(self):
  if self.sheet:self.sheet.hide();self.sheet.deleteLater()
  if self.sheet:self.scroll.setFocus()
  self.sheet=None;self.sheet_id=None;self.more=False
 def open_sheet(self,*items,width=440):
  if self.sheet:self.sheet.hide();self.sheet.deleteLater()
  f=frame(*items,kind='sheet',pad=28,spacing=12);f.setFixedWidth(min(width,self.width()-48));self.sheet=Sheet(self,f);f.setFocusPolicy(Qt.TabFocus);f.setFocus();return f
 def card(self,i):
  c=self.lib.app(i)
  if not c:return self.close_sheet()
  if self.sheet_id!=i:self.more=False
  pic=QLabel();pic.setPixmap(picture(c['id'],c['exe'],128,self.devicePixelRatioF()));pic.setAlignment(Qt.AlignCenter);name=label(c['name'],'name',True);name.setAlignment(Qt.AlignCenter);about=label(c['about'],'about',True);about.setAlignment(Qt.AlignCenter);items=[pic,name,about]
  job=self.jobs.get(c['pack']);w=c['app'].get('windows');site=c['site'];second=[];new=self.lib.newer(c)
  if job:items+=[self.bar(job),h(None,button('Отмена',lambda:self.cancel(c['pack'])),None)]
  else:
   if c['exe']:main=button('Открыть',lambda:self.launch(c),'primary')
   elif w and c['can']:main=button('Установить',lambda:self.start(c),'primary')
   elif site:main=button('Открыть сайт',lambda:self.site(site),'primary')
   else:
    g=c['app'].get('android');u=c['app'].get('ipad') or (g and 'https://drakkkkon.github.io/maymani/'+{'godot':'godot'}.get(c['id'],c['id'])+'.html');main=button('Открыть страницу',lambda:self.site(u),'primary')
    items+=[self.center('Ставится на '+('iPad через Classic Studio.' if c['app'].get('ipad') else 'телефоне или планшете Android.'))]
   items+=[h(None,main,None)]
   if new:second.append(button('Обновить',lambda:self.start(c)))
   if site and (c['exe'] or w and c['can']):second.append(button('Открыть сайт',lambda:self.site(site),'link'))
   if second:items+=[h(None,*second,None)]
   if e:=self.failed.get(c['pack']):t=label(e,'bad',True);t.setAlignment(Qt.AlignCenter);items.append(t)
   if self.note:items.append(self.center(self.note));self.note=''
   if c['exe']:
    if not self.more:items.append(h(None,button('Подробнее',lambda:self.expand(i),'link'),None))
    else:
     ver=c['version'] or 'не определена';items.append(self.center('Версия '+ver+('' if c['version'] or not w else '. Проверенная сборка: '+w['version'])))
     acts=[button('Вернуть ярлык',lambda:self.relink(c))]
     if self.lib.can_back(c):acts.append(button('Вернуть прежнюю версию',lambda:self.back(c)))
     if w and c['can'] and not c['version'] and not w.get('self'):acts.append(button('Поставить проверенную',lambda:self.start(c)))
     items.append(v(*[h(None,a,None) for a in acts],spacing=6))
  self.open_sheet(*items);self.sheet_id=i;self.sheet.box.setAccessibleName(c['name'])
  if not job:main.setFocus()
 def expand(self,i):self.more=True;self.card(i)
 def center(self,t):
  x=label(t,'muted',True);x.setAlignment(Qt.AlignCenter);return x
 def bar(self,job):
  b=QProgressBar();b.setTextVisible(False);b.setRange(0,1000 if job['part']>=0 else 0);b.setValue(int(max(0,job['part'])*1000));t=label(job['text'],'muted');job['widgets'].append((b,t));return frame(b,t,kind='plain',pad=0,spacing=6)
 # --- обновления ---
 def own_update(self):
  a=next((a for a in (self.chan.data or {}).get('apps',[]) if a['id']=='hub'),None);w=a and a.get('windows')
  return a if w and channel.fits(w,self.lib.build,self.lib.arch) and sdk.version_key(w['version'])>sdk.version_key(HUB_VERSION) else None
 def updates_page(self):
  items=[];own=self.own_update()
  for c in self.updates:items.append(self.update_row(c['pack'],c['id'] if c['pack']==c['id'] else 'Hub',c['app']['name'],c['app']['windows']['notes'],lambda _=0,c=c:self.start(c),c['exe']))
  if own:items.append(self.update_row('hub','Hub',TITLE,own['windows']['notes'],lambda _=0:self.start_own(own),None))
  if not items:
   ok=QLabel();ok.setPixmap(icon('check-circle',self.pal['blue']).pixmap(40,40));ok.setAlignment(Qt.AlignCenter);t=label('Проверяю обновления…' if self.checking else 'Все программы обновлены','section');t.setAlignment(Qt.AlignCenter);w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(0,130,0,0);l.setSpacing(14);l.addWidget(ok);l.addWidget(t);items=[w]
  self.all.setEnabled(not self.jobs);self.fill(*items)
 def update_row(self,pack,pic,name,notes,go,exe):
  p=QLabel();p.setPixmap(picture(pic,exe,64,self.devicePixelRatioF()));text=v(None,label(name,'app'),label(' '.join(notes) or 'Исправления и улучшения.','about',True),spacing=4);job=self.jobs.get(pack)
  if job:text.addWidget(self.bar(job));act=button('Отмена',lambda:self.cancel(pack))
  else:
   act=button('Обновить',go,'primary')
   if e:=self.failed.get(pack):text.addWidget(label(e,'bad',True))
  text.addStretch();act.setAccessibleName(('Отмена: ' if job else 'Обновить: ')+name);return frame(h(p,(text,1),(act,0,Qt.AlignVCenter),spacing=18),pad=16)
 def update_all(self):
  for c in list(self.updates):self.start(c)
  if own:=self.own_update():self.start_own(own)
 # --- работа в фоне: по одной установке за раз ---
 def start(self,c):self.enqueue(c['pack'],lambda job,c=c:self.lib.obtain(c,lambda n,t:self.tell(job,'',n/max(1,t)),job['stop'].is_set,self.ico(c['id']),lambda t:self.tell(job,t,0)))
 def enqueue(self,pack,work):
  if pack in self.jobs:return
  self.failed.pop(pack,None);self.jobs[pack]=dict(id=pack,text='В очереди',part=-1,stop=threading.Event(),widgets=[],work=work,last=0);self.queue.append(pack);self.render();self.next()
 def next(self):
  if not self.queue or any(j.get('live') for j in self.jobs.values()):return
  job=self.jobs[self.queue.pop(0)];job['live']=True;f=self.pool.submit(job['work'],job);f.add_done_callback(lambda f,job=job:self.sig.done.emit('job',job['id'],f))
 def tell(self,job,text,part):
  t=time.monotonic()
  if text or t-job['last']>.1 or part>=1:job['last']=t;self.sig.step.emit(job['id'],text,part)
 def _step(self,i,text,part):
  j=self.jobs.get(i)
  if not j:return
  if text:j['stage']=text
  j['part']=part;j['text']='Отменяю…' if j['stop'].is_set() else j.get('stage','')+(f' · {int(part*100)} %' if part>0 else '…');live=[]
  for b,t in j['widgets']:
   try:b.setRange(0,1000);b.setValue(int(part*1000));t.setText(j['text']);live.append((b,t))
   except RuntimeError:pass # строку уже перерисовали
  j['widgets']=live
 def cancel(self,i):
  j=self.jobs.get(i)
  if not j:return
  j['stop'].set()
  if i in self.queue:self.queue.remove(i);self.jobs.pop(i);self.render()
 def _done(self,kind,i,f):
  if kind=='check':return self._checked(f)
  self.jobs.pop(i,None)
  try:r=f.result()
  except InterruptedError:pass
  except Busy as e:self.failed[i]='Программа открыта. Закройте её и нажмите ещё раз.'
  except Exception as e:
   self.failed[i]=str(e) if isinstance(e,(Failed,ValueError)) else 'Не получилось. Прежняя версия на месте, попробуйте ещё раз.';sdk.report_error(i,'','update_install',e,root=self.home)
  else:
   if i=='hub' and r:self.exit_app();return
  self.state=self.lib.state;self.render();self.next()
 def start_own(self,a):
  def work(job):
   w=a['windows'];self.tell(job,'Скачивание',0);f=self.ins.download(w,lambda n,t:self.tell(job,'',n/max(1,t)),job['stop'].is_set)
   if os.name!='nt':raise Failed('Обновление каталога ставится в Windows')
   subprocess.Popen([str(f),*w['silent'],'/RELAUNCH'],cwd=str(f.parent));return True
  self.enqueue('hub',work)
 # --- проверка указателя ---
 def check(self,*_):
  if self.checking:return
  self.checking=True;f=self.pool.submit(self._refresh);f.add_done_callback(lambda f:self.sig.done.emit('check',None,f))
  if self.page=='Обновления' and not self.jobs:self.render()
 def _refresh(self):
  new=self.chan.refresh()
  try:self.private()
  except Exception as e:sdk.report_error('hub',HUB_VERSION,'catalog_sync',e,root=self.home)
  return new
 def _checked(self,f):
  self.checking=False
  try:f.result()
  except Exception as e:self.offline=True;sdk.report_error('hub',HUB_VERSION,'update_check',e,root=self.home)
  else:self.offline=False
  if not self.jobs:self.render()
  if self.tray and not self.isVisible():
   names=[c['app']['name'] for c in self.updates]
   if names and names!=self.state.get('last_update_notice'):self.state['last_update_notice']=names;self.lib.save();self.tray.showMessage(TITLE,'Есть обновления: '+', '.join(names),QSystemTrayIcon.Information,6000)
 # --- закрытые программы: прежний вход GitLab прежнего Hub, если он есть ---
 def gitlab(self,path,out=None):
  import private_channel as ch
  return ch.api(ch.verify()+'/'+path,out=out)
 def private(self):
  if not self.state.get('private_mode') or not (ROOT/'private_channel.py').is_file():return
  p=self.home/'private.json';raw=self.gitlab('repository/files/updates%2Fcurrent.json/raw?ref=main');d=channel.opened(raw);t=p.with_suffix('.tmp');t.write_bytes(raw);os.replace(t,p);self.lib.private=d['apps']
 def private_cache(self):
  try:self.lib.private=channel.opened((self.home/'private.json').read_bytes())['apps']
  except (OSError,ValueError):pass
 # --- действия карточки ---
 def ico(self,i):
  """Значок ярлыка лежит в папке данных: обновление каталога его не трогает."""
  src=ROOT/'icons'/(i+'.ico')
  if not src.is_file():return None
  d=self.home/'icons'/(i+'.ico');d.parent.mkdir(parents=True,exist_ok=True)
  if not d.is_file() or d.stat().st_size!=src.stat().st_size:
   import shutil
   shutil.copy2(src,d)
  return d
 def site(self,u):QDesktopServices.openUrl(QUrl(u))
 def launch(self,c):
  try:
   env=os.environ.copy();env['HUB_NOTIFY_ROOT']=str(self.home);env['HUB_APP_ID']=c['id']
   for k in ('QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH'):env.pop(k,None)
   self.processes=[p for p in self.processes if p.poll() is None]+[subprocess.Popen([str(c['exe'])],cwd=str(Path(c['exe']).parent),env=env)];self.close_sheet()
  except OSError as e:self.failed[c['pack']]='Не удалось открыть. Файл программы пропал или занят.';sdk.report_error(c['id'],c['version'],'launch',e,root=self.home);self.card(c['id'])
 def relink(self,c):
  try:p=self.ins.shortcut(c['name'],c['exe'],self.ico(c['id']),c['about']);self.note='Ярлык на рабочем столе: '+p.stem if p else 'Ярлыки создаются только в Windows.'
  except Exception as e:self.note='Ярлык создать не удалось.';sdk.report_error(c['id'],c['version'],'background_task',e,root=self.home)
  self.card(c['id'])
 def back(self,c):
  try:self.lib.back(c,self.ico(c['id']));self.note='Прежняя версия возвращена.';self.failed.pop(c['pack'],None)
  except Busy:self.failed[c['pack']]='Программа открыта. Закройте её и нажмите ещё раз.'
  except Exception as e:self.failed[c['pack']]=str(e) if isinstance(e,(Failed,ValueError)) else 'Вернуть не удалось. Нынешняя версия на месте.';sdk.report_error(c['id'],c['version'],'update_install',e,root=self.home)
  i=c['id'];self.render();self.card(i)
 # --- настройки ---
 def settings(self,*_):
  def box(t,on,fn,tip=''):
   x=QCheckBox(t);x.setChecked(bool(on));x.toggled.connect(fn);x.setToolTip(tip);return x
  def put(k):return lambda on:(self.state.__setitem__(k,on),self.lib.save(),k=='show_phone' and self.render_under())
  at=self.chan.note().get('at');when='ещё не было' if not at else time.strftime('%d.%m.%Y, %H:%M',time.localtime(at));theme=QHBoxLayout();theme.setSpacing(6);d=self.state.get('dark')
  for t,val in (('Как в Windows',None),('Светлая',False),('Тёмная',True)):theme.addWidget(button(t,lambda _,val=val:self.set_theme(val),'active' if d is val else 'chip'))
  theme.addStretch();items=[h(label('Настройки','name'),None,button('Готово',self.close_sheet)),label('Оформление','group'),theme,label('Работа','group'),
   box('Проверять обновления при запуске и каждые 6 часов',self.state.get('sync_on_start',True),put('sync_on_start')),
   box('Оставаться у часов после закрытия окна',self.state.get('background'),lambda on:(self.state.__setitem__('background',on),self.lib.save(),self.setup_tray())),
   box('Запускать вместе с Windows',self.autostart(),self.set_autostart),
   box('Показывать программы для телефона и iPad',self.state.get('show_phone'),put('show_phone')),
   label('Последняя проверка: '+when+('. Связи нет' if getattr(self,'offline',False) else ''),'muted'),h(button('Проверить сейчас',lambda:(self.close_sheet(),self.go('Обновления'),self.check())),button('Лишние копии',self.extras),None)]
  if (ROOT/'hub_classic.py').is_file():items+=[label('Телефон, MyCloud, журналы и история версий','group'),h(button('Открыть прежний Hub',self.open_classic),None)]
  old=self.home/'UpdateBackups'/'before-1.0.0'
  foot=[label(TITLE+' '+HUB_VERSION,'muted'),None]
  if os.name=='nt' and (old/'hub.py').is_file():foot.append(button('Вернуться к прежнему Hub',lambda:self.return_old(old),'link'))
  items+=[h(*foot)];self.sheet_id=None;self.open_sheet(*items,width=500)
 def render_under(self):
  s=self.sheet;self.sheet_id=None;self.render()
  if s:s.raise_()
 def set_theme(self,val):self.state['dark']=val;self.lib.save();self.shell();self.settings()
 def extras(self,*_):
  import discovery
  try:rows=discovery.scan([dict(id=a['id'],name=a['name']) for a in self.lib.apps()]+[dict(id='hub',name='Мое_Сайты')])
  except Exception as e:rows=[];sdk.report_error('hub',HUB_VERSION,'background_task',e,root=self.home)
  E=self.lib.extras(rows);items=[h(label('Лишние копии','name'),None,button('Готово',self.close_sheet)),label('Здесь только список. «Мои сайты» ничего не удаляют.' if E else 'Лишних копий не нашлось.','about',True)]
  for e in E[:8]:items.append(frame(label(e['name']+('  ·  проверочная' if e['trial'] else ''),'app'),label(e['path'],'muted',True),kind='subtle',pad=10,spacing=3))
  if len(E)>8:items.append(label('И ещё '+str(len(E)-8),'muted'))
  self.open_sheet(*items,width=620)
 def autostart(self):
  if os.name!='nt':return False
  import winreg
  try:
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as k:return bool(winreg.QueryValueEx(k,'PersonalHub')[0])
  except OSError:return False
 def set_autostart(self,on):
  if os.name!='nt':return
  import winreg
  try:
   with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as k:
    if on:winreg.SetValueEx(k,'PersonalHub',0,winreg.REG_SZ,f'"{ROOT/"Hub.exe"}" --background')
    else:winreg.DeleteValue(k,'PersonalHub')
  except OSError as e:sdk.report_error('hub',HUB_VERSION,'background_task',e,root=self.home)
 # --- прежний Hub открывается целиком, со всеми своими разделами ---
 def open_classic(self,*_):
  self.close_sheet();import hub_classic as old
  self.lib.save();self.classic=w=old.Hub();w.setAttribute(Qt.WA_DeleteOnClose,False)
  if w.tray:w.tray.hide()
  w.tray=None;w.setWindowTitle('Прежний Hub');w.installEventFilter(self);w.show();self.hide()
 def return_old(self,old):
  """Возвращает файлы прежнего Hub из копии, сделанной при установке. Программы, настройки и загрузки не трогает."""
  import shutil,winreg,links
  try:
   ver=(old/'version.txt').read_text('utf8',errors='ignore').strip()
   for p in old.iterdir():
    if p.is_file() and p.name not in ('version.txt','state.bak'):shutil.copy2(p,ROOT/p.name)
   for n in ('channel.py','installer.py','library.py','links.py','winfo.py','trust.json','current.json','hub_classic.py'):
    if not (old/n).is_file():(ROOT/n).unlink(missing_ok=True)
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,winfo.UNINSTALL+'\\PersonalHub',0,winreg.KEY_SET_VALUE) as k:
    winreg.SetValueEx(k,'DisplayName',0,winreg.REG_SZ,'Hub')
    if ver:winreg.SetValueEx(k,'DisplayVersion',0,winreg.REG_SZ,ver)
   for f in self.ins.shortcuts(ROOT/'Hub.exe'):
    if f.stem==TITLE:os.replace(f,f.with_name('Hub.lnk'))
  except OSError as e:
   sdk.report_error('hub',HUB_VERSION,'update_install',e,root=self.home);self.open_sheet(label('Не получилось','name'),label('Закройте другие окна Hub и попробуйте ещё раз. Копия прежнего Hub цела.','about',True),h(None,button('Понятно',self.close_sheet,'primary')));return
  self.after=ROOT/'Hub.exe';self.exit_app()
 def eventFilter(self,o,e):
  if o is self.classic and e.type()==QEvent.Close and not getattr(o,'installing',False):QTimer.singleShot(0,self.leave_classic)
  return False
 def leave_classic(self):
  w=self.classic
  if not w or w.isVisible():return
  for t in (w.timer,w.auto_timer):t.stop()
  self.classic=None;self.lib.load();self.state=self.lib.state;w.deleteLater();self.shell();self.show()
 # --- значок у часов и сообщения программ ---
 def setup_tray(self):
  on=bool(self.state.get('background')) and QSystemTrayIcon.isSystemTrayAvailable()
  if on and not self.tray:
   self.tray=QSystemTrayIcon(self.windowIcon(),self);self.menu=QMenu();self.menu.addAction('Открыть',self.front);self.menu.addAction('Выход',self.exit_app);self.tray.setContextMenu(self.menu);self.tray.activated.connect(lambda r:self.front() if r in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick) else None);self.tray.messageClicked.connect(lambda:(self.front(),self.go('Обновления')));self.tray.show()
   q=self.home/'notifications';q.mkdir(exist_ok=True);self.heard={p.name for p in q.glob('*.json')};self.watch=QFileSystemWatcher([str(q)],self);self.watch.directoryChanged.connect(self.hear)
  elif not on and self.tray:self.tray.hide();self.tray=None;self.watch.deleteLater()
  QApplication.instance().setQuitOnLastWindowClosed(False)
 def hear(self,d):
  for p in Path(d).glob('*.json'):
   if p.name in self.heard:continue
   self.heard.add(p.name)
   try:
    if p.stat().st_size>32768:continue
    e=json.loads(p.read_text('utf8'));c=self.lib.app(e['source'])
    if c and self.tray:self.tray.showMessage(c['name']+' · '+str(e['title'])[:120],str(e['message'])[:400],QSystemTrayIcon.Information,4000)
   except (OSError,ValueError,KeyError,TypeError):continue
 def front(self):
  if self.classic:self.classic.showNormal();self.classic.activateWindow();return
  self.showNormal();self.raise_();self.activateWindow()
 def exit_app(self):self.exiting=True;self.close()
 def closeEvent(self,e):
  if any(j.get('live') for j in self.jobs.values()) and not self.exiting:
   for j in self.jobs.values():j['stop'].set()
   e.ignore();self.hide();QTimer.singleShot(300,self.close);return # недокачанное сохранится, замена закончится или отменится целиком
  if self.tray and not self.exiting:self.hide();e.ignore();return
  self.lib.save();self.pool.shutdown(wait=False);e.accept();QApplication.instance().quit()
def main():
 if os.name=='nt':
  q=ROOT/'runtime'/'PyQt5'/'Qt5'/'plugins'
  if q.is_dir():os.environ['QT_PLUGIN_PATH']=str(q)
  import ctypes
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Drakkkkon.Hub');ctypes.windll.kernel32.CreateMutexW.restype=ctypes.c_void_p;global mutex;mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\Drakkkkon.PersonalHub')
 QApplication.setAttribute(Qt.AA_EnableHighDpiScaling);QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps);app=QApplication(sys.argv);app.setStyle('Fusion');app.setApplicationName(TITLE)
 HOME.mkdir(parents=True,exist_ok=True);lock=QLockFile(str(HOME/'instance.lock'));lock.setStaleLockTime(0)
 if not lock.tryLock(100):
  try:(HOME/'show.flag').write_text('1')
  except OSError:pass
  return 0
 sdk.install_error_hook('hub',HUB_VERSION,HOME);w=Main();w.private_cache()
 (HOME/'show.flag').write_text('');eye=QFileSystemWatcher([str(HOME/'show.flag')]);eye.fileChanged.connect(lambda _:w.front())
 if '--background' not in sys.argv or not w.tray:w.show()
 if '--measure' in sys.argv:QTimer.singleShot(0,lambda:(app.processEvents(),print(json.dumps({'ms':round((time.perf_counter()-START)*1000)}),flush=True),w.exit_app()))
 code=app.exec_();lock.unlock()
 if w.after:
  if os.name=='nt':ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(mutex))
  subprocess.Popen([str(w.after)],cwd=str(ROOT)) # замок и метка уже отпущены, прежний Hub откроется сразу
 return code
if __name__=='__main__':sys.exit(main())
