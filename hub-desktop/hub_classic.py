"""Hub 0.5 — personal desktop store."""
import os,sys,time,json,re,subprocess,uuid,threading,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from concurrent.futures import ThreadPoolExecutor
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
import catalog as cat
from notifications import notify
import hub_sdk as sdk
from store import Store,h,v,frame,button,label,Feature,icon
from assets import fetch
import manager
import discovery
from import_ui import ImportDialog
from phone import Phone
from apk_panel import open_apk
HUB_VERSION="0.6.5"
ROOT=Path(__file__).resolve().parent
SUITE=ROOT/'suite'
BASE=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))
HOME=BASE/'Hub'
def app_pix(a,size=48):
 if a.get('local') and a.get('target') and Path(a['target']).is_file():
  return QFileIconProvider().icon(QFileInfo(a['target'])).pixmap(size,size)
 path=ROOT/a.get('icon','')
 if path.is_file():
  pm=QIcon(str(path)).pixmap(size,size)
  if not pm.isNull():return pm
 key='monitor' if a.get('category')!='Игры' else 'play'
 return icon(key,'#5d86c9').pixmap(size,size)
def art(a,size=48):
 w=QLabel();w.setFixedSize(size,size);w.setAlignment(Qt.AlignCenter);w.setPixmap(app_pix(a,size));return w
def textwrap(t,maxn=125):return t if len(t)<=maxn else t[:maxn].rsplit(' ',1)[0]+'…'
def pixshot(s):
 p=cat.image_path(s)
 return QPixmap(str(p)) if p and p.is_file() else QPixmap()
class Shot(QWidget):
 def __init__(self,s,height=140,color='#243242',click=None):
  super().__init__();self.s=s;self.pm=pixshot(s) if s else QPixmap();self.bg=QColor(color);self.setFixedHeight(height);self.click=click
  if click and not self.pm.isNull():self.setCursor(Qt.PointingHandCursor)
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform);w,h=self.width(),self.height();r=QRectF(0,0,w,h)
  p.setPen(Qt.NoPen);p.setBrush(self.bg);p.drawRoundedRect(r,8,8)
  if not self.pm.isNull():
   width=min(w-12,(h-12)*self.pm.width()/max(1,self.pm.height()));height=width*self.pm.height()/max(1,self.pm.width())
   p.drawPixmap(QRectF((w-width)/2,(h-height)/2,width,height),self.pm,QRectF(self.pm.rect()))
  else:
   p.setPen(QColor('#becbd9'));p.setFont(QFont('Segoe UI',10));p.drawText(self.rect(),Qt.AlignCenter,'Снимок отсутствует' if not self.s else 'Снимок не загружен')
  p.end()
 def mousePressEvent(self,e):
  if self.click and not self.pm.isNull():self.click(self.s)
class InstallWizard(QWizard):
 def __init__(self,origin,a):
  super().__init__(origin);self.setWindowTitle('Мастер установки — '+a['name']);self.resize(530,350);self.origin=origin;self.a=a;self.entry=None
  p=QWizardPage();p.setTitle(a['name']);p.setSubTitle('Однократная настройка запуска')
  l=QVBoxLayout(p);l.addWidget(art(a,72));l.addWidget(label('Программа будет открываться отдельно от Hub.','body',True))
  self.mode=QComboBox();self.path=QLineEdit();self.path.setPlaceholderText('Путь к установленному EXE')
  if a['suite']:
   self.mode.addItem('Установить встроенную сборку','suite')
   if origin.production_exe(a):self.mode.insertItem(0,'Обнаруженная установка Windows','exe');self.mode.setCurrentIndex(0);self.path.setText(str(origin.production_exe(a)))
  else:
   self.mode.addItem('Установленная программа Windows','exe')
   if a.get('site'):self.mode.addItem('Веб-ярлык (открывать в браузере)','web')
  self.win=next((r for r in a['versions'] if r.get('kind')=='exe'),None)
  if os.name=='nt' and not a['suite'] and a['id']!='ilife' and self.win and manager.release_supported(self.win):
   self.mode.insertItem(0,'Скачать и установить из GitHub','download');self.mode.setCurrentIndex(0)
  l.addWidget(self.mode);self.pick=button('Выбрать EXE',self.select);l.addLayout(h(self.path,self.pick))
  win=next((r for r in a['versions'] if r.get('kind')=='exe'),None)
  if win:l.addWidget(button('Открыть страницу установщика Windows',lambda:QDesktopServices.openUrl(QUrl(cat.release_url(a,win)))))
  info=label('Для новых Windows-программ сначала запусти их собственный мастер. Затем укажи установленный EXE. Данные останутся в исходном расположении.','muted',True);l.addWidget(info);l.addStretch()
  self.mode.currentIndexChanged.connect(self.changed);self.changed();self.addPage(p)
  p2=QWizardPage();p2.setTitle('Готово к добавлению');p2.setSubTitle('Ярлык появится на нижней панели.')
  v2=QVBoxLayout(p2);v2.addWidget(label('Двойное нажатие откроет программу без повторного запуска мастера.','body',True));v2.addStretch();self.addPage(p2)
 def select(self):
  f=QFileDialog.getOpenFileName(self,'Выбери установленную программу','','Программы (*.exe);;Все файлы (*)')[0]
  if f:self.path.setText(f)
 def changed(self,*_):
  show=self.mode.currentData()=='exe';self.path.setVisible(show);self.pick.setVisible(show)
 def accept(self):
  mode=self.mode.currentData();a=self.a
  if mode=='exe':
   p=Path(self.path.text())
   if not p.is_file() or (os.name=='nt' and p.suffix.lower()!='.exe'):QMessageBox.warning(self,'Путь','Выбери установленный EXE.');return
   self.entry={'mode':'exe','path':str(p.resolve())}
  elif mode=='web':self.entry={'mode':'web','url':a['site']}
  elif mode=='download':self.entry={'mode':'download','release':self.win}
  else:self.entry={'mode':'suite','version':'0.11.0'}
  super().accept()
class Hub(Store):
 def __init__(self):
  QMainWindow.__init__(self);self.resize(1440,940);self.setMinimumSize(1160,760);self.setWindowTitle('Hub '+HUB_VERSION+' — Мои приложения');self.setWindowIcon(QIcon(str(ROOT/'icons'/'Hub.ico')))
  self.home=HOME;self.home.mkdir(parents=True,exist_ok=True);self.cfg=self.home/'hub.json';self.state={'dark':False,'installed':{},'read':[],'background':True,'sync_on_start':True,'local_apps':{},'import_prompt_seen':False}
  try:self.state.update(json.loads(self.cfg.read_text('utf8')))
  except (OSError,ValueError):pass
  try:data=json.loads((self.home/'programs.json').read_text('utf8'))
  except (OSError,ValueError):data=None
  self.apps=cat.load(data)+list(self.state.get('local_apps',{}).values());self.page='Обзор';self.category='Все';self.icons_only=False;self.query='';self.selected='bookplus';self.release_idx=0;self.events=[];self.seen=set();self.pool=ThreadPoolExecutor(4);self.processes=[];self.external=[];self.syncing=False;self.exiting=False;self.installing=False;self.scanning=False
  self.diagnostics=[];self.seen_diagnostics=set();self.diag_filter='all'
  self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(800)
  self.tray=None
  if QSystemTrayIcon.isSystemTrayAvailable():
   self.tray=QSystemTrayIcon(QIcon(str(ROOT/'icons'/'Hub.ico')),self);menu=QMenu();menu.addAction('Открыть Hub',lambda:(self.showNormal(),self.raise_()));menu.addAction('Выход',self.exit_app);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.showNormal() if reason==QSystemTrayIcon.DoubleClick else None);self.tray.show()
  self.shell();self.poll(show=False)
  self.auto_timer=QTimer(self);self.auto_timer.timeout.connect(self.auto_sync);self.auto_timer.start(30*60*1000)
  if os.name=='nt' and self.state.get('sync_on_start'):QTimer.singleShot(2500,self.auto_sync)
 def save(self):
  tmp=self.cfg.with_suffix('.tmp');tmp.write_text(json.dumps(self.state,ensure_ascii=False,indent=2),'utf8');tmp.replace(self.cfg)
 def app(self,i):return next((a for a in self.apps if a['id']==i),None)
 def production_exe(self,a):
  if os.name=='nt' and a['id']=='ilife':
   base=BASE/'Programs'/'iLife Lite'
   try:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\kz.drakkkkon.ilifelite') as k:base=Path(winreg.QueryValueEx(k,'InstallDir')[0])
   except OSError:pass
   p=base/'iLifeLite.exe'
   if p.is_file():return p
  p=BASE/'Programs'/'FluentDesktop'/'Apps'/a['id']/(a['id']+'.exe')
  return p if os.name=='nt' and p.is_file() else None
 def installed(self,a):
  entry=self.state['installed'].get(a['id'])
  if entry and (entry.get('mode')=='web' or (Path(entry.get('path','')).is_file() and (entry.get('mode')!='shortcut' or Path(entry.get('target','')).is_file()))):return True
  return self.production_exe(a) is not None
 def latest_win(self,a):
  return next((r for r in a['versions'] if r.get('kind')=='exe'),None)
 def has_update(self,a):
  return a['id']!='ilife' and not a.get('local') and manager.available_update(self.state['installed'].get(a['id']),self.latest_win(a))
 def auto_sync(self):
  if self.state.get('sync_on_start') and not self.syncing and not self.installing:self.sync(quiet=True)
 def guarded_install(self,a,r):
  if os.name!='nt':QMessageBox.information(self,'Windows','Установщик предназначен для Windows.');return
  if self.installing:return
  if not manager.release_supported(r):QMessageBox.warning(self,'Файл','Для этой версии нет проверяемого пакета. Открой страницу проекта.');return
  url=cat.release_url(a,r)
  message=f"{a['name']} · {r['v']}\n{r['file']}\n{int(r['size'])/1048576:.1f} МиБ\n\nЗагрузка с GitHub, затем обязательная проверка SHA-256. EXE будет запущен только после отдельного подтверждения."
  if self.installed(a):
   message+='\n\nПрежняя папка не удаляется. Перед обновлением закрой программу и сохрани локальные данные. Перенос данных между переносимыми версиями зависит от самой программы.'
  if QMessageBox.question(self,'Установить версию?',message)!=QMessageBox.Yes:return
  self.installing=True
  try:
   path=self.progress_task('Загрузка и проверка',lambda progress,cancel:manager.download(self.home,url,r,progress,cancel))
   if path is None:return
   target=Path(path);dest=None
   if target.suffix.lower()=='.zip':
    result=self.progress_task('Распаковка в отдельную папку',lambda progress,cancel:manager.unpack(self.home,a['id'],r,target,progress,cancel))
    if result is None:return
    dest,choices=result
    if len(choices)==1:target=choices[0]
    else:
     options=[str(p.relative_to(dest)) for p in choices]
     chosen,ok=QInputDialog.getItem(self,'Файл запуска','Выбери основной EXE программы:',options,0,False)
     if not ok:return
     target=dest/chosen
   elif not re.search(r'(?i)(setup|install)',target.stem):
    # standalone exe: copy to a version-specific folder, not the download cache
    root=self.home/'Installed'/manager.safe_id(a['id'])/(r['sha256'][:18]+'-'+uuid.uuid4().hex[:6]);root.mkdir(parents=True)
    target=Path(shutil.copy2(target,root/target.name))
   if re.search(r'(?i)(setup|install)',target.stem):
    if QMessageBox.question(self,'Запуск оригинального мастера',f'Контрольная сумма пакета совпала. Запустить {target.name}?\nWindows может предупредить об отсутствии цифровой подписи.')!=QMessageBox.Yes:return
    proc=subprocess.Popen([str(target)],cwd=str(target.parent))
    result=self.progress_task('Ожидание завершения мастера',lambda progress,cancel:self.await_installer(proc,cancel))
    if result!=0:
     if result is not None:sdk.report_error(a['id'],r['v'],'installer',exit_code=result,root=self.home)
     if result is not None:QMessageBox.warning(self,'Установка',f'Мастер завершился с кодом {result}.')
     return
    detected=self.production_exe(a)
    selected=QFileDialog.getOpenFileName(self,'Выбери установленный EXE',str(detected or BASE/'Programs'),'Программы (*.exe)')[0]
    if not selected:return
    target=Path(selected)
   self.register(a,{'mode':'exe','path':str(target.resolve()),'version':r['v'],'managed':True})
   notify(self.home,a['id'],'Установка завершена',f'Версия {r["v"]} добавлена в библиотеку.')
  except Exception as e:
   sdk.report_error(a['id'],r.get('v',''),'installer',e,root=self.home)
   QMessageBox.warning(self,'Не удалось установить',str(e))
  finally:self.installing=False
 def await_installer(self,proc,cancel):
  while proc.poll() is None:
   if cancel():return None # no killing external installer
   time.sleep(.25)
  return proc.returncode
 def progress_task(self,title,work):
  d=QProgressDialog(title,'Отмена',0,100,self);d.setWindowModality(Qt.WindowModal);d.setAutoClose(False);d.setAutoReset(False);d.setMinimumDuration(0)
  stop=threading.Event();pos=[0,0]
  def progress(n,t):pos[:]=[n,t]
  future=self.pool.submit(work,progress,stop.is_set)
  loop=QEventLoop();timer=QTimer(d)
  def tick():
   if d.wasCanceled():stop.set()
   if pos[1]:d.setValue(min(100,int(pos[0]*100/pos[1])))
   else:d.setRange(0,0)
   if future.done():loop.quit()
  d.canceled.connect(stop.set);timer.timeout.connect(tick);timer.start(120);d.show()
  loop.exec_();timer.stop();d.close()
  try:return future.result()
  except InterruptedError:return None
 def check_hub_update(self):
  def fetch_manifest():
   url='https://raw.githubusercontent.com/Drakkkkon/maymani/hub-desktop/hub-desktop/manifest.json'
   data=sdk.read_manifest(url)
   v=data.get('version','')
   if not re.fullmatch(r'\d+\.\d+\.\d+',v):raise ValueError('Некорректный номер версии')
   return sdk.manifest_release(data,'Hub-Setup-'+v+'.exe')
  def done(r):
   if not manager.available_update({'version':HUB_VERSION},r):
    QMessageBox.information(self,'Обновления','Установлена актуальная версия Hub.');return
   if os.name!='nt':QMessageBox.information(self,'Обновления','Доступна версия '+r['v']+' для Windows.');return
   if QMessageBox.question(self,'Новая версия Hub','Установить Hub '+r['v']+'? Настройки и данные сохраняются.')!=QMessageBox.Yes:return
   try:
    url='https://github.com/Drakkkkon/maymani/releases/download/hub-v'+r['v']+'/'+r['file']
    path=self.progress_task('Загрузка Hub',lambda progress,cancel:manager.download(self.home,url,r,progress,cancel))
    if path:
     subprocess.Popen([str(path)],cwd=str(path.parent));self.exit_app()
   except Exception as e:
    sdk.report_error('hub',HUB_VERSION,'update_install',e,root=self.home)
    QMessageBox.warning(self,'Обновления',str(e))
  self.wait_job(self.pool.submit(fetch_manifest),done,operation='update_check')
 def start_with_windows(self,enabled):
  if os.name!='nt':return
  import winreg
  key=r'Software\Microsoft\Windows\CurrentVersion\Run'
  exe=ROOT/'Hub.exe'
  command=f'"{exe}" --background' if exe.is_file() else f'"{sys.executable}" "{ROOT/"hub.py"}" --background'
  try:
   with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key) as k:
    if enabled:winreg.SetValueEx(k,'PersonalHub',0,winreg.REG_SZ,command)
    else:
     try:winreg.DeleteValue(k,'PersonalHub')
     except FileNotFoundError:pass
  except OSError as e:QMessageBox.warning(self,'Автозапуск',str(e));self.render()
 def auto_enabled(self):
  if os.name!='nt':return False
  try:
   import winreg
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as k:return bool(winreg.QueryValueEx(k,'PersonalHub')[0])
  except OSError:return False
 def setting(self,key,val):self.state[key]=bool(val);self.save()
 def exit_app(self):
  self.exiting=True;QApplication.instance().quit()

 def register(self,a,entry,notice=True):
  if entry['mode']=='suite':
   p=self.home/'Apps'/a['id']/'launch.py';p.parent.mkdir(parents=True,exist_ok=True)
   code="import os,sys,runpy\nfrom pathlib import Path\nroot=Path("+repr(str(ROOT))+")\nsys.path.insert(0,str(root))\nfrom notifications import notify\nnotify("+repr(str(self.home))+","+repr(a['id'])+",'Приложение запущено','Открыто в отдельном окне.')\ntry:\n os.environ['HUB_NOTIFY_ROOT']="+repr(str(self.home))+"\n sys.path.insert(0,str(root/'suite'))\n sys.argv=[str(root/'suite'/'start.py'),"+repr(a['id'])+"]\n runpy.run_path(str(root/'suite'/'start.py'),run_name='__main__')\nfinally:\n notify("+repr(str(self.home))+","+repr(a['id'])+",'Приложение закрыто','Рабочий сеанс завершён.')\n"
   p.write_text(code,'utf8');entry={'mode':'suite','path':str(p),'version':'0.11.0'}
  self.state['installed'][a['id']]=entry;self.save()
  if notice:notify(self.home,a['id'],'Добавлено в библиотеку','Доступно на нижней панели быстрого запуска.')
  self.update_dock();self.render()
 def install(self,a):
  if self.installed(a):return self.launch(a)
  dlg=InstallWizard(self,a)
  if dlg.exec_()==QDialog.Accepted:
   if dlg.entry['mode']=='download':self.guarded_install(a,dlg.entry['release'])
   else:self.register(a,dlg.entry)
 def launch(self,a):
  entry=self.state['installed'].get(a['id'])
  if not entry or (entry.get('mode')!='web' and not Path(entry.get('path','')).is_file()):
   p=self.production_exe(a)
   if not p:return
   entry={'mode':'exe','path':str(p)}
  try:
   if entry['mode']=='web':QDesktopServices.openUrl(QUrl(entry['url']));notify(self.home,a['id'],'Открыт веб-ярлык','Сайт открыт в браузере.');return
   p=Path(entry['path'])
   if not p.is_file():raise FileNotFoundError('Файл запуска отсутствует. Укажи актуальный путь в библиотеке.')
   if entry['mode']=='shortcut':
    if not Path(entry['target']).is_file():raise FileNotFoundError('Исходная программа не найдена.')
    if os.name!='nt':raise OSError('Ярлыки Windows открываются только на Windows.')
    os.startfile(str(p));notify(self.home,a['id'],'Программа запущена','Открыта через исходный ярлык Windows.');return
   if entry['mode']=='suite':
    exe=Path(sys.executable)
    if os.name=='nt' and (exe.parent/'pythonw.exe').exists():exe=exe.parent/'pythonw.exe'
    proc=subprocess.Popen([str(exe),str(p)],cwd=str(SUITE));self.processes.append(proc);self.external.append((a['id'],proc))
   else:
    env=os.environ.copy();env['HUB_NOTIFY_ROOT']=str(self.home);env['HUB_APP_ID']=a['id']
    proc=subprocess.Popen([str(p)],cwd=str(p.parent),env=env);self.processes.append(proc);self.external.append((a['id'],proc));notify(self.home,a['id'],'Программа запущена','Запуск отдельного процесса.')
  except OSError as e:
   sdk.report_error(a['id'],entry.get('version',''),'launch',e,root=self.home)
   QMessageBox.warning(self,'Не удалось открыть',str(e))
 def unlink(self,a):
  if a['id'] not in self.state['installed']:return
  if QMessageBox.question(self,'Удалить ярлык','Удалить запись из Hub? Приложение и его данные останутся.')!=QMessageBox.Yes:return
  if discovery.saved_links(self.home,a['id']):
   if QMessageBox.question(self,'Восстановление ярлыков','Вернуть личные ярлыки этой программы на рабочий стол перед удалением записи?')!=QMessageBox.Yes:return
   try:
    _,errors=discovery.restore_links(self.home,discovery.desktop_path(),a['id'])
    if errors:raise OSError('\n'.join(errors))
   except Exception as e:QMessageBox.warning(self,'Не удалось вернуть ярлык',str(e));return
  self.state['installed'].pop(a['id'])
  if a.get('local'):self.state['local_apps'].pop(a['id'],None);self.apps=[x for x in self.apps if x['id']!=a['id']]
  self.save();self.update_dock();self.render()
 def theme(self):
  super().theme()
  p=self.colors();self.setStyleSheet(self.styleSheet()+f"""
   QDialog {{background:{p['bg']};}}
   QTreeWidget {{background:{p['card']};alternate-background-color:{p['soft']};border:1px solid {p['line']};border-radius:7px;outline:none;}}
   QTreeWidget::item {{padding:4px 5px;color:{p['fg']};}}
   QTreeWidget::item:selected {{background:{p['selection']};color:{p['fg']};}}
   QHeaderView::section {{background:{p['soft']};color:{p['mute']};border:0;border-bottom:1px solid {p['line']};padding:7px;font-size:12px;}}
   QToolButton {{background:{p['card']};color:{p['fg']};border:1px solid {p['line']};border-radius:10px;padding:5px;}}
   QToolButton:hover {{background:{p['selection']};}}
   QFrame#dock {{background:{p['card']};border:1px solid {p['line']};border-radius:14px;}}
   QListWidget#dockList {{background:transparent;border:0;outline:none;}}
   QListWidget#dockList::item {{border-radius:10px;padding:2px;}}
   QListWidget#dockList::item:selected {{background:{p['selection']};}}
   QListWidget#releaseList {{background:{p['card']};border:1px solid {p['line']};border-radius:9px;padding:4px;outline:none;}}
   QListWidget#releaseList::item {{padding:9px 5px;border-radius:6px;}}
   QListWidget#releaseList::item:selected {{background:{p['selection']};color:{p['fg']};}}
   QComboBox{{background:{p['card']};border:1px solid {p['line']};padding:8px;border-radius:7px;}}
   QComboBox QAbstractItemView{{background:{p['card']};color:{p['fg']};selection-background-color:{p['selection']};}}
   QFrame#featurecard{{background:#22334c;border-radius:14px;}}
   QLabel#featureTitle{{font-size:28px;color:#fff;font-weight:600;}}
   QLabel#featureText{{font-size:13px;color:#dbe6f4;}}
   QLabel#featureOver{{font-size:12px;color:#b5d3fd;font-weight:600;}}
   """)
 def shell(self):
  self.theme();root=QWidget();root.setObjectName('root');self.setCentralWidget(root);outer=QVBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
  body=QWidget();rr=QHBoxLayout(body);rr.setContentsMargins(0,0,0,0);rr.setSpacing(0);outer.addWidget(body,1)
  rail=QFrame();rail.setObjectName('rail');rail.setFixedWidth(190);r=QVBoxLayout(rail);r.setContentsMargins(13,22,13,14);r.setSpacing(7)
  logo=QLabel();logo.setPixmap(QIcon(str(ROOT/'icons'/'Hub.ico')).pixmap(38,38));r.addLayout(h(logo,v(label('Hub','brand'),label('Мои приложения','muted'),spacing=0)));r.addSpacing(23)
  self.nav={}
  for n,k in [('Обзор','layout-dashboard'),('Каталог','grid-2x2'),('Игры','play-circle'),('Библиотека','layers'),('Платформы','layers'),('Телефон','smartphone'),('Обновления','refresh-cw'),('Уведомления','messages-square'),('Диагностика','list-checks'),('Настройки','settings')]:
   b=button(n,lambda _,n=n:self.go(n),'nav',k,self.colors()['mute']);b.setMinimumHeight(42);r.addWidget(b);self.nav[n]=b
  r.addStretch();r.addWidget(label('Мои сайты  •  GitHub','muted'));r.addWidget(button('Открыть сайт',lambda:QDesktopServices.openUrl(QUrl(cat.SITE+'index.html')),'link'))
  rr.addWidget(rail)
  main=QWidget();m=QVBoxLayout(main);m.setContentsMargins(25,18,25,13);m.setSpacing(10)
  self.search=QLineEdit();self.search.setFixedWidth(300);self.search.setPlaceholderText('Поиск приложений и игр');self.search.addAction(icon('search',self.colors()['mute']),QLineEdit.LeadingPosition);self.search.setClearButtonEnabled(True);self.search.setText(self.query);self.search.textChanged.connect(self.search_changed)
  self.bell=button('0',lambda:self.go('Уведомления'),'button','messages-square',self.colors()['mute'])
  m.addLayout(h(label('Личный магазин','muted'),None,self.search,self.bell,button('',self.toggle,'button','sun-moon',self.colors()['mute'])))
  self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);m.addWidget(self.scroll,1);rr.addWidget(main,1)
  dockbox=QFrame();dockbox.setObjectName('dock');dl=QHBoxLayout(dockbox);dl.setContentsMargins(9,5,9,5)
  self.dock=QListWidget();self.dock.setObjectName('dockList');self.dock.setViewMode(QListView.IconMode);self.dock.setFlow(QListView.LeftToRight);self.dock.setWrapping(False);self.dock.setMovement(QListView.Static);self.dock.setIconSize(QSize(46,46));self.dock.setGridSize(QSize(64,58));self.dock.setFixedHeight(62);self.dock.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded);self.dock.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.dock.itemDoubleClicked.connect(lambda i:self.launch(self.app(i.data(Qt.UserRole))))
  dl.addWidget(self.dock);bottom=QHBoxLayout();bottom.setContentsMargins(15,0,15,12);bottom.addStretch();bottom.addWidget(dockbox);bottom.addStretch();outer.addLayout(bottom)
  self.update_dock();self.update_badge();self.render()
 def update_dock(self):
  if not hasattr(self,'dock'):return
  self.dock.clear();apps=[a for a in self.apps if self.installed(a)]
  for a in apps:
   it=QListWidgetItem(QIcon(app_pix(a,64)),'');it.setData(Qt.UserRole,a['id']);it.setToolTip(a['name']+' • двойное нажатие');self.dock.addItem(it)
  self.dock.setFixedWidth(min(1050,max(66,len(apps)*65+8)))
  self.dock.parentWidget().setVisible(bool(apps))
 def update_badge(self):
  if hasattr(self,'bell'):self.bell.setText(str(sum(e['id'] not in self.state['read'] for e in self.events)))
 def poll(self,show=True):
  remaining=[]
  for aid,proc in self.external:
   rc=proc.poll()
   if rc is None:remaining.append((aid,proc))
   else:
    notify(self.home,aid,'Приложение закрыто',f'Процесс завершился (код {rc}).')
    if rc!=0:
     entry=self.state.get('installed',{}).get(aid,{})
     sdk.report_error(aid,entry.get('version',''),'process_exit',exit_code=rc,root=self.home)
  self.external=remaining
  self.processes=[p for p in self.processes if p.poll() is None]
  queue=self.home/'notifications';queue.mkdir(exist_ok=True);events=[]
  for p in queue.glob('*.json'):
   try:
    if p.stat().st_size>32768:continue
    e=json.loads(p.read_text('utf8'))
    if not self.app(e['source']) and e['source']!='hub':continue
    if not all(isinstance(e[k],str) for k in ('id','title','message','source')):continue
    if not isinstance(e['timestamp'],(int,float)):continue
    events.append(e)
    if e['id'] not in self.seen:
     self.seen.add(e['id'])
     if show and self.tray:self.tray.showMessage((self.app(e['source']) or {'name':'Hub'})['name']+' · '+e['title'],e['message'],QSystemTrayIcon.Information,3500)
   except (ValueError,OSError,KeyError,TypeError):continue
  events.sort(key=lambda x:x['timestamp'],reverse=True);changed=events!=self.events;self.events=events;self.update_badge()
  if changed and self.page=='Уведомления':self.render()
  records=[d for d in sdk.read_diagnostics(self.home) if d['app_id']=='hub' or self.app(d['app_id'])]
  diag_changed=records!=self.diagnostics;self.diagnostics=records
  for d in records:
   if d['id'] in self.seen_diagnostics:continue
   self.seen_diagnostics.add(d['id'])
   if show and self.tray:
    name=(self.app(d['app_id']) or {'name':'Hub'})['name']
    self.tray.showMessage('Диагностика · '+name,'Зафиксировано событие. Подробности в Hub → Диагностика.',QSystemTrayIcon.Warning,5000)
  self.seen_diagnostics.intersection_update(d['id'] for d in records)
  if diag_changed and self.page=='Диагностика':self.render()
 def toggle(self):self.state['dark']=not self.state['dark'];self.save();self.shell()
 def go(self,p):self.page=p;self.query='';self.search.blockSignals(True);self.search.clear();self.search.blockSignals(False);self.render()
 def search_changed(self,t):
  if self.page=='Платформы':
   self.query=t;self.platform_refresh();return
  self.query=t;self.category='Все';self.page='Каталог';self.render()
 def header(self,l,t,desc='',action=None):
  l.addLayout(h(v(label(t,'title'),label(desc,'muted'),spacing=3),None,*([action] if action else [])))
 def render(self):
  if not hasattr(self,'phone_panel'): self.phone_panel=Phone()
  self.phone_panel.setParent(None)
  self.search.setPlaceholderText('Проект, версия или изменение' if self.page=='Платформы' else 'Поиск приложений и игр')
  for n,b in self.nav.items():
   b.setObjectName('selected' if n==self.page else 'nav');b.style().unpolish(b);b.style().polish(b)
  w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(1,1,1,6);l.setSpacing(12);self.scroll.setWidget(w)
  if self.page=='Обзор':self.overview(l)
  elif self.page in ('Каталог','Игры'):self.catalog_page(l)
  elif self.page=='Библиотека':self.library(l)
  elif self.page=='Платформы':self.platforms_page(l)
  elif self.page=='Телефон':
   l.addWidget(self.phone_panel);self.phone_panel.show()
   self.phone_panel.colors(self.colors(),self.state['dark'],self.styleSheet())
   for child in self.phone_panel.findChildren(QWidget):child.style().unpolish(child);child.style().polish(child);child.update()
  elif self.page=='Обновления':self.updates(l)
  elif self.page=='Уведомления':self.inbox(l)
  elif self.page=='Диагностика':self.diagnostics_page(l)
  elif self.page=='Настройки':self.settings(l)
  else:self.detail(l,self.app(self.page))
 def action(self,a,kind='primary'):
  exists=self.installed(a)
  if self.has_update(a):return button('Обновить',lambda:self.guarded_install(a,self.latest_win(a)),kind,'refresh-cw','#fff' if kind=='primary' else self.colors()['blue'])
  return button('Открыть' if exists else 'Установить',lambda:self.launch(a) if self.installed(a) else self.install(a),kind,'play' if exists else 'download','#fff' if kind=='primary' else self.colors()['blue'])
 def shot(self,a):
  # First actual source screenshot available; historical labels kept on the detail page.
  for r in a['versions']:
   for s in cat.display_shots(r):
    if not pixshot(s).isNull():return s
  return None
 def tile(self,a):
  s=self.shot(a);screen=Shot(s,118,'#293b50',lambda _:self.go(a['id']))
  # App icons have independent silhouettes and are not painted into uniform tiles.
  return frame(screen,h(art(a,47),v(label(a['name'],'app',True),label(a['category'],'muted'),spacing=2),None),label(textwrap(a['description'],90),'body',True),None,h(self.action(a),button('Подробнее',lambda:self.go(a['id']))),pad=10,spacing=7)
 def overview(self,l):
  count=len(self.apps);releases=sum(len(a['versions']) for a in self.apps)
  self.header(l,'Обзор',f'{count} проектов · {releases} записей версий',button('Синхронизировать',self.sync,'button','refresh-cw',self.colors()['mute']))
  a=self.app('gorod');s=self.shot(a)
  left=QWidget();lv=v(label('BELLE ÉPOQUE','featureOver'),label('Город, который\nты строишь','featureTitle'),label('Градостроительная игра из твоего каталога.','featureText',True),None,h(button('Открыть страницу',lambda:self.go(a['id']),'heroBtn'),None),spacing=12);lv.setContentsMargins(6,12,5,12);left.setLayout(lv)
  hero=Feature((left,2),(Shot(s,214,'#1d3142',lambda _:self.go(a['id'])),3));hero.setMinimumHeight(260);l.addWidget(hero)
  l.addLayout(h(label('Приложения и игры','section'),None,button('Весь каталог  ›',lambda:self.go('Каталог'),'link')))
  grid=QGridLayout();grid.setSpacing(12)
  for i,n in enumerate(['iMaterial','bookplus','klik','money']):
   grid.addWidget(self.tile(self.app(n)),0,i);grid.setColumnStretch(i,1)
  l.addLayout(grid)
  l.addWidget(frame(h(art(self.app('hub'),40),(v(label('Мои сайты','app'),label('Программы, игры, версии и журналы из GitHub','muted'),spacing=3),1),button('Каталог',lambda:self.go('Каталог'))),kind='subtle',pad=11));l.addStretch()
 def catalog_page(self,l):
  apps=[a for a in self.apps if (self.page!='Игры' or a['category']=='Игры')]
  cats=['Все','Документы','Творчество','Утилиты','ИИ','Игры','Мобильные','Локальные']
  if self.page=='Каталог':
   apps=[a for a in apps if self.category=='Все' or a['category']==self.category]
  if self.query:apps=[a for a in apps if self.query.casefold() in (a['name']+' '+a['description']).casefold()]
  self.header(l,'Игры' if self.page=='Игры' else 'Каталог',f'{len(apps)} проектов · данные «Моих сайтов»',button('Карточки' if self.icons_only else 'Все значки',self.toggle_icons))
  if self.page=='Каталог':
   chip=h()
   for c in cats:chip.addWidget(button(c,lambda _,c=c:self.filter(c),'active' if self.category==c else 'chip'))
   chip.addStretch();l.addLayout(chip)
  grid=QGridLayout();grid.setSpacing(12)
  cols=8 if self.icons_only else 4
  for i,a in enumerate(apps):
   if self.icons_only:
    b=QToolButton();b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon);b.setIcon(QIcon(app_pix(a,112)));b.setIconSize(QSize(94,94));b.setText(a['name'] if len(a['name'])<=18 else a['name'][:16]+'…');b.setToolTip(a['name']);b.setCursor(Qt.PointingHandCursor);b.setMinimumHeight(132);b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed);b.clicked.connect(lambda _,a=a:self.go(a['id']))
    grid.addWidget(b,i//cols,i%cols)
   else:grid.addWidget(self.tile(a),i//cols,i%cols)
  for i in range(cols):grid.setColumnStretch(i,1)
  l.addLayout(grid);l.addStretch()
 def filter(self,c):self.category=c;self.render()
 def toggle_icons(self):self.icons_only=not self.icons_only;self.render()
 def detail(self,l,a):
  if not a:return
  if a.get('local'):
   self.header(l,a['name'],'Локальная программа Windows')
   l.addWidget(frame(h(art(a,100),(v(label(a['name'],'title'),label(a['target'],'muted',True),self.action(a),button('Удалить запись из Hub',lambda:self.unlink(a))),1)),pad=18));l.addStretch();return
  r=a['versions'][0] if a['versions'] else {}
  l.addLayout(h(button('‹  Каталог',lambda:self.go('Каталог'),'link'),None))
  left=frame(art(a,86),label(a['name'],'title',True),label(a['description'],'body',True),self.action(a),button('Скачать / страница',lambda:QDesktopServices.openUrl(QUrl(cat.release_url(a,r)))),button('История версий',lambda:self.open_updates(a['id'])),label(a['category']+' · '+r.get('v','—'),'muted'),None,pad=18);left.setFixedWidth(314)
  s=self.shot(a);right=frame(label('Интерфейс','section'),Shot(s,385,'#28354a',self.view_shot),label(s.get('cap','') if s else 'Нет опубликованного снимка','muted',True))
  l.addLayout(h(left,(right,1)))
  if a.get('site'):l.addWidget(frame(h(label('Веб-версия','app'),None,button('Открыть сайт',lambda:QDesktopServices.openUrl(QUrl(a['site']))))))
  l.addStretch()
 def library(self,l):
  apps=[a for a in self.apps if self.installed(a)]
  self.header(l,'Библиотека',f'{len(apps)} установленных или зарегистрированных программ и игр',button('Найти на компьютере',self.scan_local,'primary','search','#fff'))
  for a in apps:
   mode=self.state['installed'].get(a['id'],{}).get('mode','exe');kind='Веб-ярлык' if mode=='web' else 'Локальная сборка' if mode=='suite' else 'Добавлено с ПК' if self.state['installed'].get(a['id'],{}).get('imported') else 'Windows'
   row=[art(a,52),(v(label(a['name'],'app'),label(a['category'],'muted'),spacing=3),1),label(kind+(' · '+self.state['installed'][a['id']].get('version','') if self.state['installed'].get(a['id'],{}).get('version') else ''),'muted'),self.action(a)]
   if a['id'] in self.state['installed']:row.append(button('Убрать',lambda _,a=a:self.unlink(a)))
   l.addWidget(frame(h(*row),pad=12))
  if not apps:l.addWidget(label('Выбери приложение из каталога или найди уже установленные.','muted'))
  l.addWidget(frame(h((v(label('Перенос ярлыков','app'),label('Добавь установленные приложения и освободи рабочий стол.','muted',True)),1),button('Импорт из папки',self.scan_folder),button('Вернуть ярлыки',self.restore_desktop))))
  l.addStretch()
 def view_shot(self,s):
  pm=pixshot(s)
  if pm.isNull():return
  dlg=QDialog(self);dlg.setWindowTitle(s.get('cap','Скриншот'));dlg.resize(1120,760)
  sc=QScrollArea();pic=QLabel();pic.setPixmap(pm);pic.setAlignment(Qt.AlignCenter);sc.setWidget(pic)
  lay=QVBoxLayout(dlg);lay.addWidget(sc);lay.addWidget(label(s.get('cap',''),'muted',True));dlg.exec()
 def open_updates(self,aid):
  self.selected=aid;self.release_idx=0;self.go('Обновления')
 def platforms_page(self,l):
  rows=cat.portable_releases(self.apps)
  self.header(l,'Другие платформы','Все версии вне Windows из «Моё_Сайты»',button('Обновить',lambda:self.sync()))
  types=QComboBox();types.addItems(['Все платформы']+sorted({r['platform'] for r in rows}))
  projects=QComboBox();projects.setMaximumWidth(300);projects.addItem('Все проекты','')
  for name,pid in sorted({(r['app'],r['pid']) for r in rows}):projects.addItem(name,pid)
  types.setCurrentText(getattr(self,'mobile_type','Все платформы'))
  projects.setCurrentIndex(max(0,projects.findData(getattr(self,'mobile_project',''))))
  count=label('','muted')
  l.addLayout(h(types,projects,None,count))
  listing=QListWidget();listing.setObjectName('releaseList');listing.setMinimumWidth(310);listing.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
  self.platform_list=listing;self.platform_types=types;self.platform_projects=projects
  title=label('','section',True);subtitle=label('','muted',True);name=label('','body',True)
  notes=QTextBrowser();notes.setFrameShape(QFrame.NoFrame);notes.setStyleSheet('background:transparent;padding:4px;');notes.setMinimumHeight(135)
  filename=label('','muted',True);filename.setTextInteractionFlags(Qt.TextSelectableByMouse)
  selected={}
  download=button('Скачать',lambda:QDesktopServices.openUrl(QUrl(selected['url'])),'primary')
  apk_button=button('APK по Wi-Fi',lambda:open_apk(self),'primary')
  site=button('Моё_Сайты',lambda:QDesktopServices.openUrl(QUrl(selected['page'])))
  gallery=QWidget();strip=h();strip.setContentsMargins(0,0,0,0);gallery.setLayout(strip)
  self.platform_gallery=gallery
  panel=frame(title,subtitle,name,label('Что изменилось','section'),(notes,1),gallery,filename,h(apk_button,download,site,None),pad=19)
  l.addLayout(h((listing,4),(panel,6)),1)
  def select(idx):
   if idx<0:return
   r=listing.item(idx).data(Qt.UserRole);selected.clear();selected.update(r)
   self.mobile_key=(r['pid'],r['version'],r['file'])
   apk_button.setVisible(r['pid']=='allegro' and r['file']=='Allegro_Personal_v24.1_WiFi.apk')
   title.setText(r['app']+'  ·  '+r['version']);subtitle.setText(r['platform']+'   /   '+(r['date'] or 'Дата не указана'))
   name.setText(r['title']);notes.setPlainText('\n\n'.join('•  '+str(s) for s in r['changes']) or 'Для этой версии журнал не опубликован.')
   while strip.count():
    old=strip.takeAt(0).widget();old.hide();old.deleteLater()
   shots=r.get('shots') or []
   gallery.setVisible(bool(shots))
   for s in shots:
    if pixshot(s).isNull():
     card=button('Открыть снимок',lambda _,s=s:QDesktopServices.openUrl(QUrl(cat.SITE+s['src'])),'link')
    else:
     card=Shot(s,104,'#2a394d',self.view_shot)
    card.setToolTip(s.get('cap','Снимок'));strip.addWidget(card,1)
   filename.setText(r['file'] or '');download.setEnabled(bool(r['url']))
   download.setText(('Скачать по частям' if r['parts'] else 'Скачать') if r['url'] else ('Закрытый архив' if r['private'] else 'Нет файла'))
  def refresh(*_):
   self.mobile_type=types.currentText();self.mobile_project=projects.currentData()
   listing.blockSignals(True);listing.clear();idx=0;ids=set()
   for r in rows:
    if types.currentIndex() and self.mobile_type!=r['platform']:continue
    if self.mobile_project and self.mobile_project!=r['pid']:continue
    if self.query.strip().casefold() not in ' '.join(map(str,[r['app'],r['version'],r['title'],r['file'],*r['changes']])).casefold():continue
    if (r['pid'],r['version'],r['file'])==getattr(self,'mobile_key',None):idx=listing.count()
    ext=Path(r['file']).suffix[1:].upper()
    item=QListWidgetItem(r['app']+'  ·  '+r['version']+'\n'+'   '.join(filter(None,[r['platform'],ext,r['date']])))
    item.setToolTip(r['file'] or r['title']);item.setData(Qt.UserRole,r);listing.addItem(item);ids.add(r['pid'])
   listing.blockSignals(False);panel.setVisible(bool(ids))
   count.setText(f'Проектов {len(ids)}   ·   Версий {listing.count()}' if ids else 'По этим фильтрам ничего нет')
   if ids:listing.setCurrentRow(idx)
  types.currentIndexChanged.connect(refresh);projects.currentIndexChanged.connect(refresh);listing.currentRowChanged.connect(select)
  self.platform_refresh=refresh;refresh()
 def updates(self,l):
  waiting=sum(self.has_update(a) for a in self.apps)
  self.header(l,'Обновления',f'Доступно обновлений: {waiting} · история всех {len(self.apps)} проектов',button('Обновить каталог',self.sync,'button','refresh-cw',self.colors()['mute']))
  outer=QWidget();ly=QHBoxLayout(outer);ly.setContentsMargins(0,0,0,0);ly.setSpacing(12)
  self.rl=QListWidget();self.rl.setObjectName('releaseList');self.rl.setIconSize(QSize(33,33));self.rl.setFixedWidth(270);self.rl.setMinimumHeight(600)
  for a in self.apps:
   if a.get('local'):continue
   t=QListWidgetItem(QIcon(app_pix(a,48)),a['name']+'   ·   '+str(len(a['versions'])));t.setData(Qt.UserRole,a['id']);self.rl.addItem(t)
   if a['id']==self.selected:self.rl.setCurrentItem(t)
  ly.addWidget(self.rl)
  self.releaseBox=QScrollArea();self.releaseBox.setWidgetResizable(True);ly.addWidget(self.releaseBox,1)
  l.addWidget(outer,1);self.rl.currentItemChanged.connect(lambda i,_:self.select_release_app(i.data(Qt.UserRole)) if i else None);self.release_detail()
 def select_release_app(self,aid):self.selected=aid;self.release_idx=0;self.release_detail()
 def release_detail(self):
  a=self.app(self.selected) or self.apps[0];vs=a['versions'];i=max(0,min(self.release_idx,len(vs)-1));r=vs[i] if vs else {}
  w=QWidget();d=QVBoxLayout(w);d.setContentsMargins(0,0,3,0);d.setSpacing(11);self.releaseBox.setWidget(w)
  versions=QComboBox()
  for z in vs:versions.addItem(z.get('v','—')+'  ·  '+cat.PLATS.get(z.get('kind'),'Файл')+'  ·  '+z.get('date','')+'  '+textwrap(z.get('name',''),50))
  if vs:versions.setCurrentIndex(i)
  versions.setMinimumWidth(280);versions.currentIndexChanged.connect(self.change_release)
  title=h(art(a,56),(v(label(a['name'],'section'),label('Версия '+r.get('v','—')+'  ·  '+cat.PLATS.get(r.get('kind'),'Файл')+'  ·  '+r.get('date',''),'muted'),spacing=4),1),button('Страница / файл',lambda:QDesktopServices.openUrl(QUrl(cat.release_url(a,r)))))
  d.addWidget(frame(title,h(label('Версия','muted'),(versions,1)),pad=13))
  if a['id']!='ilife' and r.get('kind')=='exe' and manager.release_supported(r) and os.name=='nt':d.addWidget(button('Установить эту версию',lambda:self.guarded_install(a,r),'primary'))
  items=r.get('items',[])
  if len(items)>4 or sum(len(str(x)) for x in items)>650:
   notes=QScrollArea();notes.setWidgetResizable(True);notes.setFixedHeight(156);notes.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
   body=QWidget();nl=QVBoxLayout(body);nl.setContentsMargins(0,0,8,0);nl.setSpacing(6)
   for x in items:nl.addWidget(label('•  '+str(x),'body',True))
   nl.addStretch();notes.setWidget(body)
   d.addWidget(frame(label(r.get('name') or 'Что изменилось','section',True),notes,pad=13,spacing=7))
  else:
   d.addWidget(frame(label(r.get('name') or 'Что изменилось','section',True),*[label('•  '+str(x),'body',True) for x in items],pad=15,spacing=8))
  sr=cat.display_shots(r);padded=sr+[None]*(2-len(sr));imgs=h()
  for s in padded:
   view=Shot(s,190,'#2a394d',self.view_shot)
   cap=s.get('cap','Опубликованный снимок') if s else 'Не опубликован — не заменяем иллюстрацией'
   imgs.addWidget(frame(view,label(cap,'muted',True),pad=8,spacing=7),1)
  d.addLayout(h(label('Снимки обновления','section'),None,button('Загрузить доступные',lambda:self.load_shots(sr),'link')))
  d.addLayout(imgs)
  details=[]
  for k in ('flag','warn'):
   if r.get(k):details.append(label(str(r[k]),'muted',True))
  if r.get('file'):details.append(label('Файл: '+r['file'],'muted',True))
  if r.get('size'):details.append(label(f"Размер: {r['size']/1048576:.1f} МиБ",'muted'))
  if r.get('sha256'):details.append(label('SHA-256: '+r['sha256'],'muted',True))
  if details:d.addWidget(frame(*details,pad=12))
  d.addStretch()
 def change_release(self,i):self.release_idx=i;self.release_detail()
 def load_shots(self,shots):
  paths=[s['src'] for s in shots if not s.get('local') and pixshot(s).isNull()]
  if not paths:return
  f=self.pool.submit(lambda:[fetch(p) for p in paths]);self.wait_job(f,lambda _:self.release_detail() if self.page=='Обновления' else None)
 def wait_job(self,f,done,quiet=False,operation='background_task'):
  timer=QTimer(self)
  def poll():
   if not f.done():return
   timer.stop()
   try:done(f.result())
   except Exception as e:
    self.syncing=False
    sdk.report_error('hub',HUB_VERSION,operation,e,root=self.home)
    if not quiet:QMessageBox.warning(self,'Ошибка',str(e))
  timer.timeout.connect(poll);timer.start(150)
 def sync(self,quiet=False):
  if self.syncing:return
  self.syncing=True
  f=self.pool.submit(cat.fresh)
  def done(data):
   self.syncing=False
   self.apps=cat.load(data)+list(self.state.get('local_apps',{}).values());tmp=self.home/'programs.tmp';tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8');tmp.replace(self.home/'programs.json')
   if not quiet:notify(self.home,'hub','Каталог синхронизирован',f'{len(data)} проектов с «Моих сайтов»; история обновлена.')
   waiting=[a['name'] for a in self.apps if self.has_update(a)]
   if waiting and waiting!=self.state.get('last_update_notice'):
    notify(self.home,'hub','Доступны обновления',', '.join(waiting));self.state['last_update_notice']=waiting;self.save()
   self.update_dock();self.render()
  self.wait_job(f,done,quiet,operation='catalog_sync')
 def inbox(self,l):
  self.header(l,'Уведомления',f'{sum(e["id"] not in self.state["read"] for e in self.events)} непрочитанных',button('Прочитать все',self.read_all))
  for e in self.events[:100]:
   a=self.app(e['source']) or {'name':'Hub','icon':'','category':'Утилиты'}
   mark='Новое' if e['id'] not in self.state['read'] else ''
   l.addWidget(frame(h(art(a,48),(v(label(a['name']+' · '+e['title'],'app',True),label(e['message'],'body',True),label(time.strftime('%d.%m.%Y  %H:%M',time.localtime(e['timestamp'])),'muted'),spacing=5),1),label(mark,'accent')),pad=13))
  if not self.events:l.addWidget(label('Пока уведомлений нет.','muted'))
  l.addStretch()
 def read_all(self):self.state['read']=[e['id'] for e in self.events];self.save();self.update_badge();self.render()
 def diagnostics_toggle(self,enabled):
  try:sdk.set_diagnostics_enabled(self.home,enabled)
  except OSError as e:QMessageBox.warning(self,'Диагностика','Не удалось сохранить настройку.');return
  self.render()
 def filtered_diagnostics(self):
  return [d for d in self.diagnostics if self.diag_filter=='all' or d['app_id']==self.diag_filter]
 def change_diagnostics_filter(self,value):
  self.diag_filter=value;self.render()
 def preview_report(self,records):
  if not records:QMessageBox.information(self,'Диагностика','Нет событий для отчёта.');return
  report=sdk.export_report(records)
  dlg=QDialog(self);dlg.setWindowTitle('Предпросмотр отчёта для ChatGPT');dlg.resize(680,480);layout=QVBoxLayout(dlg)
  layout.addWidget(label('Проверь содержимое. Отчёт не отправляется автоматически: нажми «Скопировать», затем вставь его в чат.','body',True))
  editor=QPlainTextEdit();editor.setReadOnly(True);editor.setPlainText(report);layout.addWidget(editor,1)
  def copy_report():
   QApplication.clipboard().setText(report);dlg.accept()
  layout.addLayout(h(None,button('Отмена',dlg.reject),button('Скопировать',copy_report,'primary')))
  dlg.exec_()
 def diagnostics_page(self,l):
  self.header(l,'Диагностика',f'Hub SDK {sdk.SDK_VERSION} · локальные события',button('Подготовить отчёт',lambda:self.preview_report(self.filtered_diagnostics()),'primary'))
  enabled=sdk.diagnostics_enabled(self.home)
  toggle=QCheckBox('Собирать новые диагностические события на этом компьютере');toggle.setChecked(enabled);toggle.toggled.connect(self.diagnostics_toggle)
  l.addWidget(frame(label('Конфиденциальность','app'),toggle,label('Только ID приложения, версия, операция, тип ошибки, код завершения и время. Без документов, токенов, содержимого ошибок, путей и автоматической отправки. Хранятся последние 200 событий.','muted',True)))
  combo=QComboBox();combo.addItem('Все программы','all')
  for aid in sorted({d['app_id'] for d in self.diagnostics}):
   combo.addItem((self.app(aid) or {'name':'Hub'})['name'],aid)
  index=combo.findData(self.diag_filter)
  if index<0:self.diag_filter='all';index=0
  combo.setCurrentIndex(index);combo.currentIndexChanged.connect(lambda _ : self.change_diagnostics_filter(combo.currentData()))
  records=self.filtered_diagnostics();l.addWidget(frame(h(label(f'Событий: {len(records)}','app'),None,combo)))
  names={'launch':'Запуск','process_exit':'Ненулевой код завершения','installer':'Установка','update_check':'Проверка обновления','update_install':'Установка обновления','catalog_sync':'Синхронизация каталога','uncaught':'Необработанное исключение','background_task':'Фоновая задача','startup':'Запуск SDK-клиента','shutdown':'Завершение'}
  for d in records:
   a=self.app(d['app_id']) or {'name':'Hub','icon':'icons/Hub.png','category':'Утилиты'}
   detail=names.get(d['operation'],d['operation'])+' · '+d['error_type']
   if d['exit_code'] is not None:detail+=' · код '+str(d['exit_code'])
   version=d['app_version'] or 'версия неизвестна'
   l.addWidget(frame(h(art(a,42),(v(label(a['name']+' · '+version,'app',True),label(detail,'body',True),label(time.strftime('%d.%m.%Y  %H:%M',time.localtime(d['timestamp'])),'muted')),1),button('Отчёт',lambda _,d=d:self.preview_report([d])))))
  if not records:l.addWidget(label('Нет диагностических событий для выбранных программ.','muted',True))
  l.addStretch()
 def settings(self,l):
  self.header(l,'Настройки','Hub '+HUB_VERSION+' · личный магазин')
  l.addWidget(frame(h(v(label('Обновление самого Hub','app'),label('Текущая версия '+HUB_VERSION,'muted')),None,button('Проверить',self.check_hub_update))))
  l.addWidget(frame(h(v(label('Оформление','app'),label('Светлая или тёмная тема','muted')),None,button('Светлая' if self.state['dark'] else 'Тёмная',self.toggle))))
  l.addWidget(frame(h(v(label('Уведомления','app'),label('Локальная очередь от программ; Windows — системный трей при доступности','muted',True)),None,button('Открыть',lambda:self.go('Уведомления')))))
  l.addWidget(frame(h(v(label('Диагностика','app'),label('Локальные отчёты Hub SDK, передача только по твоему действию','muted',True)),None,button('Открыть',lambda:self.go('Диагностика')))))
  auto=QCheckBox('Запускать Hub вместе с Windows');auto.setChecked(self.auto_enabled());auto.setEnabled(os.name=='nt');auto.toggled.connect(self.start_with_windows)
  bg=QCheckBox('Сворачивать в трей при закрытии');bg.setChecked(self.state.get('background',True));bg.toggled.connect(lambda v:self.setting('background',v))
  syn=QCheckBox('Проверять каталог в фоне каждые 30 минут');syn.setChecked(self.state.get('sync_on_start',True));syn.toggled.connect(lambda v:self.setting('sync_on_start',v))
  l.addWidget(frame(label('Фоновая работа','app'),auto,bg,syn))
  l.addWidget(frame(label('Рабочий стол','app'),label(f'Сохранено ярлыков для восстановления: {len(discovery.saved_links(self.home))}','muted'),h(button('Найти программы',self.scan_local),button('Вернуть ярлыки',self.restore_desktop),None)))
  l.addWidget(frame(label('Каталог и пользовательские данные','app'),label(str(self.home),'muted',True)));l.addStretch()

 def first_run_import(self):
  if os.name!='nt' or self.state.get('import_prompt_seen'):return
  self.state['import_prompt_seen']=True;self.save()
  if QMessageBox.question(self,'Настройка Hub','Найти уже установленные программы и предложить добавить их в библиотеку?\n\nHub не будет ничего удалять или перемещать без твоего согласия.')==QMessageBox.Yes:self.scan_local()
 def scan_folder(self):
  path=QFileDialog.getExistingDirectory(self,'Выбери папку с уже распакованными программами')
  if path:self.scan_local(folder=path)
 def scan_local(self,checked=False,folder=None):
  if os.name!='nt':QMessageBox.information(self,'Windows','Обнаружение реальных установок доступно в Windows.');return
  if self.scanning:return
  self.scanning=True
  snapshot=[a.copy() for a in self.apps]
  d=QProgressDialog('Поиск установленных программ…','Отмена',0,0,self);d.setWindowModality(Qt.WindowModal);d.setMinimumDuration(0);d.setAutoClose(False);d.show()
  future=self.pool.submit(discovery.scan,snapshot,folder);timer=QTimer(d)
  def done():
   if not future.done():return
   timer.stop();self.scanning=False;cancelled=d.wasCanceled();d.close()
   if cancelled:return
   try:rows=future.result()
   except Exception as e:QMessageBox.warning(self,'Поиск программ',str(e));return
   if not rows:QMessageBox.information(self,'Поиск завершён','Подходящих EXE не найдено. Можно выбрать папку с распакованными программами.');return
   dlg=ImportDialog(self,rows,app_pix)
   if dlg.exec_()==QDialog.Accepted:
    n,hidden,errors=self.import_candidates(dlg.selected,dlg.hide_selected,discovery.desktop_path())
    msg=f'Добавлено или обновлено записей: {n}. Скрыто ярлыков: {hidden}.'
    if errors:msg+='\n\nНекоторые действия не выполнены:\n'+'\n'.join(errors[:8])
    QMessageBox.information(self,'Импорт завершён',msg)
  timer.timeout.connect(done);timer.start(150)
 def import_candidates(self,rows,hide=False,desktop=None):
  n=0;hidden=0;errors=[]
  for c in rows:
   a=self.app(c['id'])
   old=self.state['installed'].get(c['id'])
   if old and discovery.file_key(old.get('target',old.get('path','')))!=discovery.file_key(c['target']):
    errors.append(c['name']+': уже добавлена другая копия');continue
   try:
    entry=discovery.make_entry(self.home,c)
    if not a:
     a=dict(id=c['id'],name=c['name'],category='Локальные',description='Установлено на этом компьютере.',local=True,target=c['target'],icon='',site=None,page='',versions=[],suite=False,groups={})
     self.state['local_apps'][a['id']]=a;self.apps.append(a)
    # Save the launch registration before any selected desktop shortcut is hidden.
    self.state['installed'][a['id']]=entry;self.save();n+=1
    if hide and desktop:
     for link in c['desktop_links']:
      try:discovery.hide_link(self.home,link,a['id'],desktop);hidden+=1
      except Exception as e:errors.append(Path(link['path']).name+': '+str(e))
   except Exception as e:errors.append(c['name']+': '+str(e))
  if n:notify(self.home,'hub','Импорт программ',f'Добавлено {n}, перемещено ярлыков {hidden}.')
  self.update_dock();self.go('Библиотека')
  return n,hidden,errors
 def restore_desktop(self):
  if not discovery.saved_links(self.home):QMessageBox.information(self,'Ярлыки','В резервной папке нет скрытых ярлыков.');return
  if os.name!='nt':return
  if QMessageBox.question(self,'Возврат ярлыков','Вернуть все сохранённые ярлыки на рабочий стол? Существующие файлы не будут перезаписаны.')!=QMessageBox.Yes:return
  try:
   n,errors=discovery.restore_links(self.home,discovery.desktop_path())
   QMessageBox.information(self,'Возврат ярлыков',f'Возвращено: {n}.'+ ('\nОшибки:\n'+'\n'.join(errors) if errors else ''))
   self.render()
  except Exception as e:QMessageBox.warning(self,'Возврат ярлыков',str(e))

 def closeEvent(self,e):
  if self.installing:e.ignore();return
  if self.tray and self.state.get('background') and not self.exiting:self.hide();e.ignore();return
  self.pool.shutdown(wait=False);e.accept()

if __name__=='__main__':
 if os.name=='nt':
  plugin_dir=ROOT/'runtime'/'PyQt5'/'Qt5'/'plugins'
  if plugin_dir.is_dir():os.environ['QT_PLUGIN_PATH']=str(plugin_dir)
  import ctypes
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Drakkkkon.Hub')
  ctypes.windll.kernel32.CreateMutexW.restype=ctypes.c_void_p
  hub_mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\Drakkkkon.PersonalHub')
 QApplication.setAttribute(Qt.AA_EnableHighDpiScaling);app=QApplication(sys.argv);app.setStyle('Fusion')
 HOME.mkdir(parents=True,exist_ok=True);lock=QLockFile(str(HOME/'instance.lock'));lock.setStaleLockTime(0)
 if not lock.tryLock(100):
  if '--background' not in sys.argv:QMessageBox.information(None,'Hub','Hub уже запущен. Открой его в системном трее.')
  sys.exit(0)
 sdk.install_error_hook('hub',HUB_VERSION,HOME)
 w=Hub()
 if '--background' not in sys.argv or not w.tray:
  w.show();QTimer.singleShot(700,w.first_run_import)
 sys.exit(app.exec())
