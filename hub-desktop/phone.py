import os,socket,ssl,hashlib,tempfile,zipfile,json,time,threading,ipaddress,shutil
from pathlib import Path
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from store import frame,button,h,label
PORT=43724
HOME=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'Hub'/'phones'
def local(ip):
 a=ipaddress.IPv4Address(ip)
 return a.is_loopback or any(a in ipaddress.ip_network(n) for n in ['10.0.0.0/8','192.168.0.0/16','172.16.0.0/12','169.254.0.0/16'])
def discover():
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
  s.bind(('',PORT));s.settimeout(1)
  end=time.monotonic()+12
  while time.monotonic()<end:
   try:data,(ip,_)=s.recvfrom(100)
   except socket.timeout:continue
   if data==b'Allegro24-sync-1' and local(ip):return ip
 raise ValueError('Телефон не найден. Введите его IPv4 вручную.')
def songs(z):
 return [i for i in z.infolist() if i.filename.lower().endswith(('.ogg','.mp3'))]
def prepare(path,out,control=lambda:''):
 seen=set()
 with zipfile.ZipFile(path) as z,zipfile.ZipFile(out,'w',allowZip64=False) as dest:
  items=songs(z)
  if not items or len(items)>5000 or sum(i.file_size for i in items)>2000000000:raise ValueError('Нужен ZIP с MP3 или OGG до 2 ГБ после распаковки')
  for i in items:
   n=i.filename
   if len(n.split('/'))>32 or any(p in ('','.','..') or len(p.encode())>240 for p in n.split('/')) or any(c in n for c in '\\:\r\n') or len(n.encode())>900 or not i.file_size:raise ValueError('Проверьте имя и размер файла '+n)
   if n.lower().endswith('.ogg'):n=n.split('/')[-1]
   if n in seen:raise ValueError('Повтор имени внутри ZIP — '+n)
   seen.add(n)
   with z.open(i) as src,dest.open(zipfile.ZipInfo(n),'w') as dst:
    while chunk:=src.read(1048576):
     while control()=='pause':time.sleep(.15)
     if control()=='cancel':raise ValueError('Отменено')
     dst.write(chunk)
 out.seek(0);digest=hashlib.sha256()
 while b:=out.read(1048576):digest.update(b)
 return digest.hexdigest(),out.tell()
class Link:
 def __init__(self,ip,report,check,pinned=None):
  if not local(ip):raise ValueError('Укажите локальный IPv4')
  ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
  self.s=ctx.wrap_socket(socket.create_connection((ip,PORT),5),server_hostname='allegro')
  self.s.settimeout(600);self.f=self.s.makefile('rb')
  fp=hashlib.sha256(self.s.getpeercert(True)).hexdigest()
  if pinned and fp!=pinned:self.close();raise ValueError("Изменился отпечаток телефона")
  HOME.mkdir(parents=True,exist_ok=True);key=HOME/fp
  if not key.exists() and not check(fp):
   self.close();raise ValueError('Подключение отменено')
  r=self.ask(op='hello',token=key.read_text() if key.exists() else '')
  if 'code' in r:
   report('Сверьте отпечаток '+fp[:12]+' на телефоне и введите код  '+r['code'])
   r=self.read()
  if not r.get('token'):raise ValueError('Нет подтверждения')
  key.write_text(r['token']);self.model=r['model'];self.fp=fp
 def read(self):
  line=self.f.readline(4000000)
  if not line:raise ConnectionError('Связь прервана')
  r=json.loads(line)
  if 'err' in r:raise ValueError(r['err'])
  return r
 def ask(self,**data):
  self.s.sendall(json.dumps(data,ensure_ascii=False).encode()+b'\n');return self.read()
 def close(self):
  try:self.s.shutdown(socket.SHUT_RDWR)
  except OSError:pass
  self.f.close();self.s.close()
 def send(self,f,sha,size,control,progress):
  offset=int(self.ask(op='begin',sha=sha,size=size)['offset'])
  f.seek(offset);start=time.monotonic();base=offset
  while offset<size:
   if control()=='cancel':
    self.ask(op='cancel');raise ValueError('Отменено')
   if control()=='pause':
    self.ask(op='ping');time.sleep(.3);start=time.monotonic();base=offset;continue
   b=f.read(524288)
   self.s.sendall(json.dumps(dict(op='data',count=len(b))).encode()+b'\n'+b)
   offset+=len(b)
   if self.read()['offset']!=offset:raise ValueError('Ошибка записи')
   progress(offset,size,(offset-base)/max(.01,time.monotonic()-start))
  return self.ask(op='finish')
from PyQt5.QtGui import *
from store import v
ROOT=Path(__file__).resolve().parent
def styled(s,key):return label(s,key)
def mb(n):return ('%.1f МБ'%(n/1e6) if n>=100000 else '%.1f КБ'%(n/1000)).replace('.',',')
def pic(n,w):
 b=QLabel();b.setPixmap(QPixmap(str(ROOT/'icons'/(n+'.png'))).scaled(w,w,Qt.KeepAspectRatio,Qt.SmoothTransformation));return b
def text(s,size=14,col='',weight=400):
 w=label(s);w.setStyleSheet('font-size:%dpx;font-weight:%d;'%(size,weight)+('color:'+col+';' if col else ''));return w
def bar(val):
 b=QProgressBar();b.setRange(0,100);b.setValue(val);b.setFixedHeight(8);b.setTextVisible(False);b.setStyleSheet('QProgressBar{background:rgba(130,150,180,0.22);border:0;border-radius:4px}QProgressBar::chunk{background:#438beb;border-radius:4px}');return b
class Device(QWidget):
 def __init__(self):
  super().__init__();self.setFixedSize(128,144)
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
  p.setPen(Qt.NoPen)
  for i in range(9,0,-1):
   p.setBrush(QColor(26,64,108,5));p.drawRoundedRect(24-i,7-i//2,68+2*i,132+i,15,15)
  p.setBrush(QColor('#192735'));p.drawRoundedRect(23,3,69,135,14,14)
  g=QLinearGradient(25,6,88,132);g.setColorAt(0,QColor('#97dff6'));g.setColorAt(.42,QColor('#427fe0'));g.setColorAt(1,QColor('#212c65'));p.setBrush(g);p.drawRoundedRect(26,6,63,129,12,12)
  p.setBrush(QColor('#142239'));p.drawRoundedRect(49,9,18,4,2,2)
  p.drawPixmap(31,37,53,53,QPixmap(str(ROOT/'icons/allegro.png')))
  p.setPen(QPen(Qt.white,2,Qt.SolidLine,Qt.RoundCap));p.drawLine(46,129,69,129)
  for i,d in enumerate([3,8,14,9,18,10,5,12,7,3]):p.drawLine(39+i*4,105-d//2,39+i*4,105+d//2)
  p.setPen(QPen(QColor('#548cda'),3,Qt.SolidLine,Qt.RoundCap))
  for r in (8,15,22):p.drawArc(106-r,42-r,2*r,2*r,40*16,93*16)
  p.end()
class Phone(QWidget):
 confirm=pyqtSignal(str,object);row=pyqtSignal(int,str)
 status=pyqtSignal(str);updated=pyqtSignal(dict);progress=pyqtSignal(int);done=pyqtSignal()
 def __init__(self):
  super().__init__();self.setAcceptDrops(True);self.link=None;self.mode='';self.paths=[];self.busy=False
  l=QVBoxLayout(self);l.setContentsMargins(0,0,0,0);l.setSpacing(14)
  from apk_panel import open_apk
  l.addLayout(h(label('Синхронизация телефона','title'),None,button('Allegro 24.1  ·  APK по Wi-Fi',lambda:open_apk(self),'primary')))
  l.setAlignment(Qt.AlignTop)
  self.rows=[];self.jobs=[]
  self.ip=QLineEdit();self.ip.setPlaceholderText('IPv4 телефона для ручного подключения')
  self.note=label('','muted',True);self.note.hide()
  self.connectbtn=button('Найти устройства',lambda:self.run(self.connect_phone),'primary')
  self.ip.textChanged.connect(lambda s:self.connectbtn.setText('Подключить' if s.strip() else 'Найти устройства'))
  a=v(text('Первое подключение',19,'',600),spacing=21)
  for i,(title,body) in enumerate([('Откройте Allegro на телефоне','В Grand Piano выберите «Wi-Fi · Hub».'),('Сверьте отпечаток','Подтвердите совпадение на компьютере.'),('Введите код в Allegro','После подключения выберите архивы в Hub.')]):
   n=styled(str(i+1),'chip');n.setAlignment(Qt.AlignCenter);n.setFixedSize(36,36)
   a.addLayout(h(n,(v(text(title,15,'',600),styled(body,'hint'),spacing=5),1),spacing=13))
  self.code=styled('— — —   — — —','pin')
  self.help=styled('Код появится после проверки телефона','hint');self.help.setWordWrap(True)
  b=frame(text('Код подключения',16,'',600),self.code,self.help,self.ip,kind='subtle',pad=22,spacing=12)
  self.pair=QWidget();self.pair.setLayout(v(frame(h(Device(),(v(text('Подключите телефон по Wi-Fi',22,'',600),styled('Ноутбук и телефон должны быть в одной сети.','desc'),styled('Передача идёт напрямую, без облака.','desc'),spacing=10),1),self.connectbtn,spacing=18),pad=22),frame(h((a,3),(b,2),spacing=22),pad=26),spacing=16))
  self.pair.layout().setContentsMargins(0,0,0,0);l.addWidget(self.pair)
  self.info=text('',22,'',600);self.addrlabel=styled('','hint');self.free=text('',20,'',600)
  self.online=frame(h(Device(),(v(self.info,styled('●  Телефон подключён','ok'),self.addrlabel,spacing=9),1),v(styled('Свободно на телефоне','hint'),self.free,spacing=7),button('Отключить',self.stop),spacing=28),pad=16)
  l.addWidget(self.online);l.addWidget(self.note)
  self.panel=QWidget();l.addWidget(self.panel);q=QVBoxLayout(self.panel);q.setContentsMargins(0,0,0,0);q.setSpacing(14)
  self.addbtn=button('＋  Добавить ZIP',self.select);self.resetbtn=button('Очистить',self.clear)
  q.addLayout(h(label('Музыкальные архивы','section'),None,self.resetbtn,self.addbtn))
  self.empty=styled('Перетащите сюда ZIP с записями MP3 или OGG','desc');self.empty.setMinimumHeight(64);self.empty.setAlignment(Qt.AlignCenter)
  self.queue=v(self.empty,spacing=0);q.addWidget(frame(self.queue,pad=16))
  self.summary=text('',15,'',600);self.send=button('Отправить на телефон  →',lambda:self.run(self.transfer),'primary')
  self.order=frame(h(pic('allegro',48),(v(self.summary,styled('Allegro   ·   Проверка и распаковка на телефоне','hint')),1),self.send,spacing=16),pad=16);q.addWidget(self.order)
  self.pause=button('Пауза',self.toggle,'primary');self.bar=bar(0);self.percent=styled('0 %','accent');self.now=text('',16,'',600)
  self.live=frame(h((v(h(self.now,None,self.percent),self.bar,spacing=12),1),self.pause,button('Отменить',self.cancel),spacing=16),pad=19);q.addWidget(self.live);self.live.hide()
  self.music=QListWidget();self.music.setFixedHeight(146);self.music.setAcceptDrops(False)
  self.library=frame(h(label('Музыка на телефоне','section'),None,button('Обновить',lambda:self.run(self.refresh)),button('Удалить выбранное',self.remove)),self.music)
  q.addWidget(self.library)
  self.confirm.connect(self.verify);self.row.connect(self.mark)
  self.status.connect(self.message);self.progress.connect(self.bar.setValue);self.bar.valueChanged.connect(lambda n:self.percent.setText(str(n)+' %'));self.updated.connect(self.update_list);self.done.connect(self.idle)
  self.update_list({});self.summary_update()
 def colors(self,p,dark,base):
  green='#62d8ad' if dark else '#157553'
  self.setStyleSheet(base+f"""
  QLabel#hint,QLabel#desc{{color:{p['mute']};font-size:13px}}
  QLabel#desc{{font-size:15px}}
  QLabel#ok{{color:{green};font-size:14px;font-weight:600}}
  QLabel#accent,QLabel#pin,QLabel#chip,QLabel#zip{{color:{p['blue']};font-weight:600;font-size:16px}}
  QLabel#pin{{font-size:36px}}
  QLabel#chip,QLabel#zip{{background:{p['selection']};border-radius:18px}}
  QLabel#zip{{border-radius:8px;font-size:12px}}
  QFrame#rule{{background:{p['line']};border:0}}
  QListWidget::item{{padding:7px}}
  """)
 def message(self,s):
  if 'и введите код  ' in s:
   pin=s[-6:];self.code.setText(pin[:3]+'  '+pin[3:]);self.help.setText('Введите код на телефоне и нажмите «Подтвердить».');s=s.split(' и введите')[0]
  else:
   self.code.setText('— — —   — — —');self.help.setText('Код появится после проверки телефона')
  self.note.setText(s);self.note.setVisible(bool(s) and not s.startswith('Подключено  ·'))
 def summary_update(self):
  sizes=[size for cb,size,_ in self.rows if cb.isChecked()]
  self.summary.setText('Выбрано архивов   ·   %d      %s'%(len(sizes),mb(sum(sizes))))
  self.send.setEnabled(bool(sizes) and not self.busy);self.resetbtn.setVisible(bool(self.rows));self.empty.setVisible(not self.rows);self.order.setVisible(bool(self.rows) and self.live.isHidden())
 def addrow(self,p,n):
  size=os.path.getsize(p);cb=QCheckBox();cb.setChecked(True);cb.toggled.connect(self.summary_update)
  badge=styled('ZIP','zip');badge.setFixedSize(45,39);badge.setAlignment(Qt.AlignCenter)
  name=Path(p);title=text(name.stem.replace('_',' '),15,'',600);title.setToolTip(p)
  sub=styled(name.name+'   ·   Треков '+str(n),'hint')
  for x in (title,sub):x.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
  status=styled('Готов к отправке','hint');status.setFixedWidth(172)
  length=text(mb(size));length.setFixedWidth(95)
  row=QWidget();row.setMinimumHeight(69 if self.rows else 44);layout=v(spacing=0);row.setLayout(layout);layout.setContentsMargins(0,0,0,0)
  if self.rows:
   line=QFrame();line.setObjectName('rule');line.setFixedHeight(1);layout.addSpacing(12);layout.addWidget(line);layout.addSpacing(12)
  layout.addLayout(h(cb,badge,(v(title,sub,spacing=4),1),length,status,spacing=15))
  self.rows.append((cb,size,status));self.paths.append(p);self.queue.addWidget(row);self.summary_update()
 def mark(self,j,t):
  if j>=len(self.jobs):return
  i=self.jobs[j][0];status=self.rows[i][2];status.setToolTip(t)
  ok=t.startswith('Готово');status.setObjectName('ok' if ok else 'accent' if t=='Проверка' else 'hint')
  status.style().unpolish(status);status.style().polish(status)
  status.setText(('Уже на телефоне' if 'добавлено 0 ' in t else 'На телефоне') if ok else t.replace('.0 МБ',' МБ'))
  self.now.setText('Отправка архива %d из %d'%(j+1,len(self.jobs)))
 def verify(self,fp,answer):
  answer[1]=QMessageBox.question(self,'Проверка телефона','Сравните отпечаток на экране Allegro с этим кодом — '+fp[:12]+'. Они совпадают?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
  answer[0].set()
 def check(self,fp):
  a=[threading.Event(),False];self.confirm.emit(fp,a);return a[0].wait(80) and a[1]
 def idle(self):
  self.busy=False;self.mode='';self.pause.setText('Пауза');self.live.hide();self.connectbtn.setEnabled(True);self.addbtn.setEnabled(True);self.resetbtn.setEnabled(True)
  for cb,_,status in self.rows:
   cb.setEnabled(True)
   if status.objectName()!='ok':status.setObjectName('hint');status.setText('Готов к отправке');status.style().polish(status)
  self.summary_update()
 def run(self,fn):
  if self.busy:return
  if fn==self.transfer:
   self.jobs=[(i,p) for i,p in enumerate(self.paths) if self.rows[i][0].isChecked()]
   if not self.jobs:return
   for i,unused in self.jobs:self.rows[i][2].setObjectName('hint');self.rows[i][2].setText('В очереди');self.rows[i][2].style().polish(self.rows[i][2])
   self.now.setText('Подготовка архивов');self.live.show();self.order.hide();self.bar.setValue(0)
  for cb,_,_ in self.rows:cb.setEnabled(False)
  for b in (self.connectbtn,self.addbtn,self.resetbtn,self.send):b.setEnabled(False)
  self.busy=True;self.addr=self.ip.text().strip()
  def worker():
   try:fn()
   except Exception as e:
    self.status.emit(str(e))
    if isinstance(e,OSError):self.disconnect_link()
   finally:self.done.emit()
  threading.Thread(target=worker,daemon=True).start()
 def disconnect_link(self):
  a,self.link=self.link,None
  if a:a.close()
  self.updated.emit({})
 def stop(self):
  self.cancel();self.disconnect_link();self.status.emit('Отключено')
 def connect_phone(self):
  self.disconnect_link();self.status.emit('Поиск телефона…')
  ip=self.addr or discover()
  a=Link(ip,self.status.emit,self.check)
  if self.mode=='cancel':a.close();return
  self.lastip=ip;self.link=a;self.refresh();self.status.emit('Подключено  ·  '+ip+'  ·  '+a.fp[:12])
 def refresh(self):
  if not self.link:raise ValueError('Сначала подключите телефон')
  self.updated.emit(dict(self.link.ask(op='list'),model=self.link.model))
 def update_list(self,d):
  self.pair.setVisible(not d);self.online.setVisible(bool(d));self.panel.setVisible(bool(d))
  if d:
   self.info.setText(d['model'] or 'Телефон');self.free.setText(('%.2f ГБ'%(d['free']/1e9)).replace('.',','));self.addrlabel.setText('Allegro Personal   ·   '+self.lastip)
  self.music.clear();self.music.addItems(d.get('files',[]))
 def remove(self):
  i=self.music.currentItem()
  if not i or self.busy or not self.link:return
  name=i.text()
  if QMessageBox.question(self,'Удаление','Удалить с телефона «'+name+'»?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
   def task():
    self.status.emit('Подтвердите удаление на телефоне');self.link.ask(op='delete',name=name);self.refresh();self.status.emit('Удалено')
   self.run(task)
 def clear(self):
  if self.busy:return
  self.paths.clear();self.rows.clear()
  while self.queue.count()>1:self.queue.takeAt(1).widget().deleteLater()
  self.summary_update();self.message('')
 def dragEnterEvent(self,e):
  if e.mimeData().hasUrls():e.acceptProposedAction()
 def dropEvent(self,e):self.add([u.toLocalFile() for u in e.mimeData().urls()]);e.acceptProposedAction()
 def select(self):self.add(QFileDialog.getOpenFileNames(self,'Музыка','','ZIP (*.zip)')[0])
 def add(self,paths):
  if self.busy:return
  for p in paths:
   if not p.lower().endswith('.zip') or p in self.paths:continue
   try:
    with zipfile.ZipFile(p) as z:n=len(songs(z))
    self.addrow(p,n)
   except Exception as e:self.message(str(e))
 def toggle(self):
  if self.busy and self.mode!='cancel':
   self.mode='' if self.mode=='pause' else 'pause';self.pause.setText('Продолжить' if self.mode else 'Пауза')
 def cancel(self):
  if self.busy:self.mode='cancel'
 def transfer(self):
  if not self.link or not self.paths:raise ValueError('Подключите телефон и выберите ZIP')
  total=skips=0
  for j,(_,p) in enumerate(self.jobs,1):
   title=f'{j} из {len(self.jobs)}  ·  {Path(p).name}'
   self.status.emit(title+'  ·  Проверка ZIP');self.progress.emit(0)
   with tempfile.TemporaryFile() as f:
    self.row.emit(j-1,'Проверка');sha,size=prepare(p,f,lambda:self.mode)
    def report(pos,n,s):
     self.row.emit(j-1,f"{pos/1e6:.1f} / {n/1e6:.1f} МБ");self.progress.emit(int(100*pos/n));self.status.emit(title+('  ·  Распаковка…' if pos==n else '  ·  %.1f МБ/с  ·  осталось %d с'%(s/1e6,(n-pos)/max(1,s))))
    if self.mode=='cancel':raise ValueError('Отменено')
    original=self.link
    for attempt in range(4):
     try:
      if attempt:self.link=Link(self.lastip,self.status.emit,lambda fp:fp==original.fp,original.fp)
      r=self.link.send(f,sha,size,lambda:self.mode,report);break
     except OSError:
      if self.mode=='cancel' or attempt==3:raise
      self.status.emit('Восстанавливаю соединение…');time.sleep(2)
      if not self.link:raise
      self.link.close()
    self.row.emit(j-1,'Готово   ·   добавлено %d   ·   пропущено %d'%(r['added'],r['skipped']))
    total+=r['added'];skips+=r['skipped'];self.refresh()
  self.progress.emit(100);self.status.emit(f'Готово  ·  Добавлено {total}  ·  Пропущено {skips}')
