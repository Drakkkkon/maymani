"""Personal Windows desktop app catalogue prototype; native Qt widgets."""
import os,sys,json,time,re,subprocess,urllib.request,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
SUITE=ROOT/'suite'
sys.path.insert(0,str(SUITE))
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from design import icon
APPS=[
 ('iArchive','Архив документов','Документы','archive','#b1834b','Поиск, индексация, дубликаты и просмотр документов.','Работайте с личным архивом, не меняя расположение оригиналов.'),
 ('iDevices','Мои устройства','Утилиты','monitor-smartphone','#268198','Устройства, сетевые папки и защищённый обмен.','Копируйте файлы и проверяйте их целостность в локальной сети.'),
 ('iMaterial','Мастерская материалов','Творчество','boxes','#c7834a','PBR-карты, текстуры и импорт 3D-моделей.','Создавайте карты цвета, высоты, шероховатости и нормалей из фотографий. Просматривайте материалы на 3D-геометрии.'),
 ('iDirector','Киностудия','Творчество','clapperboard','#bd765b','Раскадровки, монтажные ленты и экспорт PDF.','Собирайте визуальную историю по кадрам и задавайте длительность, заметки и последовательность сцен.'),
 ('iCouncil','Совет ИИ','Искусственный интеллект','brain-circuit','#5379ce','Обсуждения с локальными моделями Ollama.','Распределяйте роли между моделями, сохраняйте дискуссии и формируйте общий итог.'),
 ('iTester','Тестирование','Утилиты','list-checks','#228971','Сравнение снимков и сценарии Windows.','Создавайте наборы эталонов, сравнивайте изображения и проверяйте результаты автоматизации.'),
 ('iEpoch','Исторический атлас','Документы','globe','#ad853d','Исторические события на интерактивной карте.','Перемещайтесь по хронологии, добавляйте события и импортируйте собственные данные.'),
]
VERSION=json.loads((SUITE/'updates.json').read_text())['version']
BASE=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))
HOME=BASE/'iHubStorePreview'
# All app sessions in this prototype have their own isolated data, never production data.
if __name__=='__main__':os.environ['LOCALAPPDATA']=str(HOME/'AppData')
RELEASE='https://github.com/Drakkkkon/maymani/releases/tag/fluent-v'
MANIFEST='https://raw.githubusercontent.com/Drakkkkon/maymani/fluent-desktop/updates.json'
def ver(v):
 if not isinstance(v,str) or not re.fullmatch(r'\d+\.\d+\.\d+',v):raise ValueError('Некорректная версия')
 return tuple(map(int,v.split('.')))
def online():
 url=MANIFEST+'?t='+str(int(time.time()))
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'iHub-Store'}),timeout=12) as f:
  x=json.load(f);ver(x['version'])
  if not re.fullmatch('[0-9a-f]{64}',x.get('sha256','')):raise ValueError('Некорректный SHA-256')
  return x
def label(t,style='body',wrap=False):
 w=QLabel(t);w.setTextFormat(Qt.PlainText);w.setObjectName(style);w.setWordWrap(wrap);return w
def h(*args,spacing=10):
 l=QHBoxLayout();l.setSpacing(spacing);return add(l,*args)
def v(*args,spacing=8):
 l=QVBoxLayout();l.setSpacing(spacing);return add(l,*args)
def add(l,*args):
 for a in args:
  if a is None:l.addStretch()
  elif isinstance(a,tuple):
   if isinstance(a[0],QLayout):l.addLayout(*a)
   else:l.addWidget(*a)
  elif isinstance(a,QLayout):l.addLayout(a)
  else:l.addWidget(a)
 return l
def frame(*args,kind='surface',pad=14,spacing=9):
 f=QFrame();f.setObjectName(kind);l=v(*args,spacing=spacing);l.setContentsMargins(pad,pad,pad,pad);f.setLayout(l);return f
def button(t,fn,kind='button',ic=None,col='#526479'):
 b=QPushButton(t);b.setObjectName(kind);b.setCursor(Qt.PointingHandCursor)
 if ic:b.setIcon(icon(ic,col));b.setIconSize(QSize(17,17))
 b.clicked.connect(fn);return b
class Badge(QWidget):
 def __init__(self,a=None,size=48):
  super().__init__();self.a=a;self.setFixedSize(size,size)
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);s=self.width();c=QColor(self.a[4] if self.a else '#4a70bd')
  g=QLinearGradient(0,0,s,s);g.setColorAt(0,c.lighter(125));g.setColorAt(1,c.darker(120))
  p.setPen(Qt.NoPen);p.setBrush(g);p.drawRoundedRect(QRectF(0,0,s,s),s*.25,s*.25)
  k=self.a[3] if self.a else 'grid-2x2';n=round(s*.6);p.drawPixmap((s-n)//2,(s-n)//2,icon(k,'#fff').pixmap(n,n));p.end()
class Preview(QWidget):
 """Draw actual screenshots of the application's previously captured Qt window, not generated mockups."""
 def __init__(self,a,height=140,wide=False):
  super().__init__();self.a=a;self.pm=QPixmap(str(ROOT/'previews'/(a[0]+'.png')));self.setMinimumHeight(height);self.setMaximumHeight(height);self.wide=wide
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform);w,h=self.width(),self.height();r=QRectF(0,0,w,h)
  path=QPainterPath();path.addRoundedRect(r,10,10);p.setClipPath(path)
  c=QColor(self.a[4]);g=QLinearGradient(0,0,w,h);g.setColorAt(0,c.darker(175 if self.wide else 155));g.setColorAt(1,c.darker(120) if self.wide else c.lighter(120));p.fillRect(r,g)
  # framed real application screenshot. No overlaid fictional UI or feature claims.
  gap=10 if not self.wide else 9
  pw=min(w-gap*2,(h-gap*2)*self.pm.width()/max(1,self.pm.height()));ph=pw*self.pm.height()/max(1,self.pm.width())
  x=(w-pw)/2;y=(h-ph)/2
  p.setPen(Qt.NoPen);p.setBrush(QColor(0,0,0,50));p.drawRoundedRect(QRectF(x-3,y+3,pw+6,ph+5),6,6)
  p.drawPixmap(QRectF(x,y,pw,ph),self.pm,QRectF(self.pm.rect()));p.end()
class Feature(QFrame):
 def __init__(self,*a):
  super().__init__();self.setObjectName('hero');l=h(*a,spacing=24);l.setContentsMargins(24,22,22,22);self.setLayout(l);self.setMinimumHeight(284)
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);g=QLinearGradient(0,0,self.width(),self.height());g.setColorAt(0,QColor('#1b2638'));g.setColorAt(.7,QColor('#383a49'));g.setColorAt(1,QColor('#70553e'))
  p.setPen(Qt.NoPen);p.setBrush(g);p.drawRoundedRect(QRectF(self.rect()),16,16);p.end()
class Store(QMainWindow):
 def __init__(self):
  super().__init__();self.setWindowTitle('iHub — Личный каталог приложений');self.resize(1440,920);self.setMinimumSize(1160,780)
  self.home=HOME;self.managed=self.home/'Apps';self.managed.mkdir(parents=True,exist_ok=True);self.cfg=self.home/'store.json'
  self.state={'dark':False,'external':[]}
  try:self.state.update(json.loads(self.cfg.read_text('utf8')))
  except (OSError,ValueError):pass
  self.page='Обзор';self.category='Все';self.query='';self.remote=None;self.status='Облачная версия ещё не проверена';self.checked=False;self.pool=ThreadPoolExecutor(1);self.processes=[]
  self.shell()
 def save(self):
  f=self.cfg.with_suffix('.tmp');f.write_text(json.dumps(self.state,ensure_ascii=False,indent=2),'utf8');f.replace(self.cfg)
 def app(self,n):return next(a for a in APPS if a[0]==n)
 def installed(self,a):return (self.managed/a[0]/'launch.py').is_file()
 def register(self,a):
  folder=self.managed/a[0];folder.mkdir(exist_ok=True);p=folder/'launch.py'
  code="import os,sys,runpy\nfrom pathlib import Path\nroot=Path("+repr(str(SUITE))+")\nos.environ['LOCALAPPDATA']="+repr(str(self.home/'AppData'))+"\nsys.path.insert(0,str(root))\nsys.argv=[str(root/'start.py'),"+repr(a[0])+"]\nrunpy.run_path(str(root/'start.py'),run_name='__main__')\n"
  temp=folder/'launch.tmp';temp.write_text(code,'utf8');temp.replace(p)
 def install(self,a):
  try:self.register(a);self.render()
  except OSError as e:QMessageBox.warning(self,'Установка не удалась',str(e))
 def uninstall(self,a,confirm=True):
  if confirm and QMessageBox.question(self,'Удалить из библиотеки',f'Удалить {a[0]}? Пользовательские данные останутся.\nОбщие компоненты не удаляются.')!=QMessageBox.Yes:return
  p=self.managed/a[0]/'launch.py';p.unlink(missing_ok=True)
  try:p.parent.rmdir()
  except OSError:pass
  self.render()
 def launch(self,a):
  p=self.managed/a[0]/'launch.py'
  if not p.is_file():return
  try:
   exe=Path(sys.executable)
   if os.name=='nt' and (exe.parent/'pythonw.exe').is_file():exe=exe.parent/'pythonw.exe'
   self.processes.append(subprocess.Popen([str(exe),str(p)],cwd=str(SUITE)))
  except OSError as e:QMessageBox.warning(self,'Не удалось открыть',str(e))
 def external(self):
  f=QFileDialog.getOpenFileName(self,'Добавить свою программу','','Программы (*.exe);;Все файлы (*)')[0]
  if f and not any(x['path']==f for x in self.state['external']):
   self.state['external'].append({'name':Path(f).stem,'path':f});self.save();self.render()
 def launch_external(self,x):
  try:self.processes.append(subprocess.Popen([x['path']],cwd=str(Path(x['path']).parent)))
  except OSError as e:QMessageBox.warning(self,'Ошибка запуска',str(e))
 def remove_external(self,x):
  self.state['external'].remove(x);self.save();self.render()
 def colors(self):
  return dict(bg='#171c24',rail='#131820',card='#242b36',line='#34404e',fg='#edf1f7',mute='#a8b4c5',soft='#202837',hover='#303d50',blue='#75aaff',primary='#3975d1',selection='#2a3c58') if self.state['dark'] else dict(bg='#f3f5f7',rail='#eef1f5',card='#ffffff',line='#dfe5ec',fg='#202938',mute='#64748a',soft='#f8f9fb',hover='#e8eff8',blue='#2e62a9',primary='#2464b9',selection='#d9e7fa')
 def theme(self):
  p=self.colors()
  self.setStyleSheet(f"""
  QWidget {{font-family:'Segoe UI','DejaVu Sans';font-size:13px;background:transparent;color:{p['fg']};}}
  QMainWindow,QWidget#root {{background:{p['bg']};}}
  QFrame#rail {{background:{p['rail']};border-right:1px solid {p['line']};}}
  QFrame#surface {{background:{p['card']};border:1px solid {p['line']};border-radius:11px;}}
  QFrame#subtle {{background:{p['soft']};border:1px solid {p['line']};border-radius:10px;}}
  QLabel#title {{font-size:30px;font-weight:600;}} QLabel#section {{font-size:21px;font-weight:600;}}
  QLabel#app {{font-size:16px;font-weight:600;}} QLabel#brand {{font-size:23px;font-weight:650;}}
  QLabel#muted {{font-size:12px;color:{p['mute']};}} QLabel#accent {{font-size:12px;color:{p['blue']};font-weight:600;}}
  QLabel#featureTitle {{font-size:29px;color:#ffffff;font-weight:600;}} QLabel#featureText {{font-size:14px;color:#dde5ef;}}
  QLabel#featureOver {{font-size:12px;color:#e7c6a9;font-weight:600;}}
  QPushButton {{background:{p['soft']};border:1px solid {p['line']};border-radius:7px;padding:8px 14px;font-size:13px;}}
  QPushButton:hover {{background:{p['hover']};border-color:{p['blue']};}}
  QPushButton#primary {{background:{p['primary']};color:white;border-color:{p['primary']};font-weight:600;}}
  QPushButton#primary:hover {{background:#245aa5;}}
  QPushButton#heroBtn {{background:#ffffff;color:#25354a;font-weight:600;border:1px solid #fff;}}
  QPushButton#nav {{background:transparent;border:0;text-align:left;padding:11px 10px;font-weight:500;}}
  QPushButton#nav:hover {{background:{p['hover']};}}
  QPushButton#selected {{background:{p['selection']};border:0;text-align:left;padding:11px 10px;color:{p['blue']};font-weight:600;}}
  QPushButton#link {{background:transparent;border:0;color:{p['blue']};text-align:left;padding:7px;}}
  QPushButton#link:hover {{background:{p['hover']};}}
  QPushButton#chip {{border-radius:15px;background:{p['card']};padding:7px 14px;}}
  QPushButton#active {{border-radius:15px;background:{p['selection']};border-color:{p['selection']};color:{p['blue']};font-weight:600;padding:7px 14px;}}
  QLineEdit {{background:{p['card']};border:1px solid {p['line']};padding:9px 11px;border-radius:8px;}}
  QScrollArea {{border:0;}} QScrollBar:vertical {{background:transparent;width:8px;}} QScrollBar::handle:vertical {{background:{p['line']};min-height:30px;border-radius:4px;}} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
  """)
 def shell(self):
  self.theme();root=QWidget();root.setObjectName('root');self.setCentralWidget(root)
  row=QHBoxLayout(root);row.setContentsMargins(0,0,0,0);row.setSpacing(0)
  rail=QFrame();rail.setObjectName('rail');rail.setFixedWidth(186);r=QVBoxLayout(rail);r.setContentsMargins(12,22,12,18);r.setSpacing(7)
  r.addLayout(h(Badge(None,40),v(label('iHub','brand'),label('Личный каталог','muted'),spacing=0),spacing=9));r.addSpacing(23)
  self.nav={}
  for n,k in [('Обзор','layout-dashboard'),('Каталог','grid-2x2'),('Библиотека','layers'),('Обновления','refresh-cw'),('Настройки','settings')]:
   b=button(n,lambda _,n=n:self.go(n),'nav',k,self.colors()['mute']);b.setMinimumHeight(43);r.addWidget(b);self.nav[n]=b
  r.addStretch();r.addWidget(label('Личные приложения','muted'));r.addWidget(label('Windows 11  ·  iHub','muted'))
  row.addWidget(rail)
  content=QWidget();m=QVBoxLayout(content);m.setContentsMargins(28,20,28,20);m.setSpacing(13)
  self.search=QLineEdit();self.search.setPlaceholderText('Поиск по каталогу');self.search.setFixedWidth(318);self.search.setText(self.query);self.search.setClearButtonEnabled(True);self.search.addAction(icon('search',self.colors()['mute']),QLineEdit.LeadingPosition);self.search.textChanged.connect(self.search_changed)
  m.addLayout(h(label('Мои программы','muted'),None,self.search,button('' ,self.toggle,'button','sun-moon',self.colors()['mute'])))
  self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);m.addWidget(self.scroll,1);row.addWidget(content,1);self.render()
 def toggle(self):self.state['dark']=not self.state['dark'];self.save();self.shell()
 def go(self,p):self.page=p;self.query='';self.search.blockSignals(True);self.search.clear();self.search.blockSignals(False);self.render()
 def search_changed(self,t):self.query=t;self.category='Все';self.page='Каталог';self.render()
 def header(self,l,title,desc='',action=None):
  a=[label(title,'title')]
  if desc:a.append(label(desc,'muted'))
  l.addLayout(h(v(*a,spacing=3),None,*([action] if action else [])))
 def render(self):
  for n,b in self.nav.items():
   b.setObjectName('selected' if n==self.page else 'nav');b.style().unpolish(b);b.style().polish(b)
  w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(1,1,1,6);l.setSpacing(14);self.scroll.setWidget(w)
  if self.page=='Обзор':self.overview(l)
  elif self.page=='Каталог':self.catalog(l)
  elif self.page=='Библиотека':self.library(l)
  elif self.page=='Обновления':self.updates(l)
  elif self.page=='Настройки':self.settings(l)
  else:self.detail(l,self.app(self.page))
 def action(self,a,kind='primary'):
  exists=self.installed(a)
  return button('Открыть' if exists else 'Установить',lambda:self.launch(a) if self.installed(a) else self.install(a),kind,'play' if exists else 'download','#fff' if kind=='primary' else self.colors()['blue'])
 def tile(self,a,with_preview=True):
  title=label(a[0],'app');title.setCursor(Qt.PointingHandCursor);title.mousePressEvent=lambda e:self.go(a[0])
  top=h(Badge(a,42),v(title,label(a[1],'muted'),spacing=2),None)
  # description and real install/open buttons.
  items=[]
  if with_preview:
   screen=Preview(a,130);screen.setCursor(Qt.PointingHandCursor);screen.mousePressEvent=lambda e:self.go(a[0]);items.append(screen)
  items.extend([top,label(a[5],'body',True),None,h(self.action(a),button('Подробнее',lambda:self.go(a[0]),'button'))])
  return frame(*items,spacing=9,pad=11)
 def overview(self,l):
  self.header(l,'Обзор','Твоя личная коллекция приложений.')
  a=self.app('iMaterial')
  text=QWidget();tl=v(label('iMaterial  ·  Мастерская материалов','featureOver'),label('От фотографии\nк 3D-материалу','featureTitle'),label('Генерация текстур, PBR-карт и просмотр моделей.', 'featureText',True),None,h(self.action(a,'heroBtn'),button('Подробнее',lambda:self.go(a[0]),'heroBtn'),None),spacing=10);tl.setContentsMargins(0,8,0,8);text.setLayout(tl);text.setMinimumWidth(355)
  f=Feature((text,2),(Preview(a,250,True),3));l.addWidget(f)
  l.addLayout(h(label('Твои инструменты','section'),None,button('Весь каталог  ›',lambda:self.go('Каталог'),'link')))
  grid=QGridLayout();grid.setSpacing(14)
  for i,n in enumerate(['iArchive','iDirector','iCouncil','iTester']):
   grid.addWidget(self.tile(self.app(n)),0,i);grid.setColumnStretch(i,1)
  l.addLayout(grid)
  c=sum(self.installed(a) for a in APPS)
  l.addWidget(frame(h(Badge(None,40),v(label('Библиотека','app'),label(f'{c} из {len(APPS)} приложений установлено в этом профиле','muted'),spacing=2),None,button('Открыть библиотеку',lambda:self.go('Библиотека'))),kind='subtle',pad=12))
  l.addStretch()
 def catalog(self,l):
  self.header(l,'Каталог',f'{len(APPS)} приложений Fluent Desktop')
  cats=h()
  for k in ['Все','Творчество','Документы','Утилиты','Искусственный интеллект']:
   cats.addWidget(button(k,lambda _,k=k:self.filter(k),'active' if self.category==k else 'chip'))
  cats.addStretch();l.addLayout(cats)
  apps=[a for a in APPS if (self.category=='Все' or self.category==a[2]) and self.query.casefold() in ' '.join(a[:3]+a[5:]).casefold()]
  grid=QGridLayout();grid.setSpacing(12)
  for i,a in enumerate(apps):
   grid.addWidget(self.tile(a),i//4,i%4)
  for i in range(4):grid.setColumnStretch(i,1)
  l.addLayout(grid)
  if not apps:l.addWidget(label('Ничего не найдено.','muted'))
  l.addStretch()
 def filter(self,k):self.category=k;self.render()
 def library(self,l):
  installed=[a for a in APPS if self.installed(a)]
  self.header(l,'Библиотека',f'{len(installed)} установлено • личные программы',button('Добавить EXE',self.external,'button','plus',self.colors()['mute']))
  l.addLayout(h(label('Установленные','section'),None,label('Версия  /  Действия','muted')))
  for a in installed:
   l.addWidget(frame(h(Badge(a,48),(v(label(a[0],'app'),label(a[1],'muted'),spacing=2),2),(label(a[5],'muted',True),3),label(VERSION,'muted'),self.action(a),button('Удалить',lambda _,a=a:self.uninstall(a))),pad=12))
  if not installed:l.addWidget(frame(label('Установи приложение из каталога.','muted'),button('Каталог',lambda:self.go('Каталог'))))
  l.addSpacing(8);l.addLayout(h(label('Добавленные программы','section'),None))
  if not self.state['external']:l.addWidget(frame(label('Сюда можно добавить iLife или любое установленное приложение Windows.','muted',True),h(button('Выбрать EXE',self.external),None),kind='subtle',pad=14))
  for x in self.state['external']:
   l.addWidget(frame(h(Badge(None,38),v(label(x['name'],'app'),label(x['path'],'muted',True),spacing=2),None,button('Открыть',lambda _,x=x:self.launch_external(x),'primary'),button('Убрать из списка',lambda _,x=x:self.remove_external(x))),pad=12))
  l.addStretch()
 def detail(self,l,a):
  l.addLayout(h(button('‹  Каталог',lambda:self.go('Каталог'),'link'),None))
  left=frame(Badge(a,76),label(a[0],'title'),label(a[1],'section',True),label(a[6],'body',True),self.action(a),label(a[2]+'  ·  Версия '+VERSION,'muted'),None,pad=18,spacing=13);left.setFixedWidth(324)
  right=frame(label('Интерфейс','section'),Preview(a,434,True),label('Скриншот действующей версии '+VERSION,'muted'),pad=13)
  l.addLayout(h(left,(right,1),spacing=14))
  details=frame(label('Сведения','section'),h(v(label('Платформа','muted'),label('Windows 11 x64')),None,v(label('Запуск','muted'),label('Отдельное окно')),None,v(label('Хранилище','muted'),label('Локальное')),None,v(label('Обновления','muted'),label('Fluent Desktop'))),pad=16)
  l.addWidget(details);l.addStretch()
 def updates(self,l):
  self.header(l,'Обновления','Облачный канал Fluent Desktop',button('Проверить',self.check,'primary','refresh-cw','#fff'))
  state='Доступна версия '+self.remote['version'] if self.remote and ver(self.remote['version'])>ver(VERSION) else ('Актуальная версия' if self.remote else 'Проверка обновлений')
  actions=[button('Открыть релиз',lambda:QDesktopServices.openUrl(QUrl(RELEASE+self.remote['version'])),'primary')] if self.remote and ver(self.remote['version'])>ver(VERSION) else []
  l.addWidget(frame(h(Badge(None,56),v(label(state,'section'),label(self.status,'muted',True),spacing=5),None,*actions),pad=18))
  l.addLayout(h(label('Установленные компоненты','section'),None))
  for a in APPS:
   if self.installed(a):l.addWidget(frame(h(Badge(a,38),v(label(a[0],'app'),label(a[1],'muted'),spacing=2),None,label(VERSION,'muted'),label('В составе пакета','accent')),pad=11))
  l.addStretch()
 def check(self):
  if getattr(self,'inprogress',False):return
  self.inprogress=True;self.status='Связь с GitHub…';self.render();f=self.pool.submit(online);timer=QTimer(self)
  def poll():
   if not f.done():return
   timer.stop();self.inprogress=False
   try:self.remote=f.result();self.status='GitHub · версия '+self.remote['version']+' · SHA-256 опубликован'
   except Exception as e:self.remote=None;self.status='Не удалось проверить: '+str(e)
   self.checked=True
   if self.page=='Обновления':self.render()
  timer.timeout.connect(poll);timer.start(150)
 def settings(self,l):
  self.header(l,'Настройки','Личные параметры магазина')
  l.addWidget(frame(h(v(label('Тема оформления','app'),label('Меняется только iHub.','muted')),None,button('Светлая' if self.state['dark'] else 'Тёмная',self.toggle)),pad=15))
  l.addWidget(frame(label('Каталог установленных приложений','app'),label(str(self.managed),'muted',True),h(button('Открыть папку',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.managed)))),None),pad=15))
  l.addWidget(frame(label('Данные приложений','app'),label('Удаление записи о программе не удаляет пользовательские данные.','muted',True),pad=15));l.addStretch()
 def closeEvent(self,e):self.pool.shutdown(wait=False);e.accept()
if __name__=='__main__':
 QApplication.setAttribute(Qt.AA_EnableHighDpiScaling);app=QApplication(sys.argv);app.setStyle('Fusion');w=Store();w.show();sys.exit(app.exec())
