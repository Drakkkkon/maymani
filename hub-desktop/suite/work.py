import extra
import features
from engines import *
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
import sys,io,time,platform
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).parent
images='Изображения (*.jpg *.jpeg *.png *.bmp *.webp)'
def pix(im):
 buf=io.BytesIO();im.save(buf,'PNG');p=QPixmap();p.loadFromData(buf.getvalue());return p
class Window(QWidget):
 def __init__(self,name):
  super().__init__();self.resize(1130,740);self.setWindowTitle({'iArchive':'Архив','iDevices':'Девайс','iMaterial':'Материалы','iDirector':'Режиссёр','iCouncil':'Совет','iTester':'Тестер','iEpoch':'Эпоха'}[name]+'   •   0.11.0 α')
  self.hub_name=name
  self.home=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'FluentData'/name;self.home.mkdir(parents=True,exist_ok=True)
  self.pool=ThreadPoolExecutor(1);self.settings=QSettings('FluentDesktop',name)
  self.v=QVBoxLayout(self);self.v.setContentsMargins(20,16,20,16);self.v.setSpacing(12);self.head=self.row();self.title=QLabel(name);self.title.setStyleSheet('font-size:25px;font-weight:bold');self.head.addWidget(self.title);self.head.addStretch();self.up=QPushButton('Обновления');self.head.addWidget(self.up)
  self.status=QLabel('Готово');self.bar=self.row();getattr(self,name)();self.v.addWidget(self.status)
  import design
  design.apply(self,name)
  if name in ('iTester','iMaterial'):
   bar=QHBoxLayout();self.v.insertLayout(self.v.count()-1,bar);bar.addStretch()
   if name=='iTester':self.btn('История прогонов',self.history,bar)
   else:
    self.btn('Сохранить материал',self.save_material,bar);self.btn('Открыть материал',self.open_material,bar)
 def row(self):
  l=QHBoxLayout();self.v.addLayout(l);return l
 def btn(self,t,fn,l=None,main=False):
  b=QPushButton(t);(l if l is not None else self.bar).addWidget(b);b.clicked.connect(lambda:self.safe(fn))
  if main:b.setObjectName('go')
  return b
 def safe(self,f):
  try:f()
  except Exception as e:QMessageBox.warning(self,'Не удалось выполнить',str(e))
 def job(self,f,done):
  if getattr(self,'busy',False):return
  self.busy=True;self.status.setText('Обработка…');future=self.pool.submit(f);timer=QTimer(self)
  def poll():
   if future.done():
    timer.stop();self.busy=False;self.status.setText('Готово')
    def finish():
     result=future.result()
     try:
      root=os.getenv('HUB_NOTIFY_ROOT')
      if root:
       from notifications import notify
       notify(Path(root),self.hub_name,'Обработка завершена','Фоновая задача завершилась. Результат доступен в приложении.')
     except (ImportError,OSError):pass
     done(result)
    self.safe(finish)
  timer.timeout.connect(poll);timer.start(150)
 def split(self,*widgets):
  s=QSplitter();self.v.addWidget(s,1)
  for w in widgets:s.addWidget(w)
  s.setSizes([400]+[680]*(len(widgets)-1))
 def report(self,visual,t=0):
  left=QFileDialog.getExistingDirectory(self,'Левая папка • эталоны')
  if not left:return
  right=QFileDialog.getExistingDirectory(self,'Правая папка • результаты')
  if not right:return
  def display(txt):
   dlg=QDialog(self);dlg.resize(820,510);dlg.setWindowTitle('Сравнение файлов верхнего уровня')
   box=QVBoxLayout(dlg);area=QPlainTextEdit(txt);area.setReadOnly(True);box.addWidget(area)
   def save():
    f=QFileDialog.getSaveFileName(dlg,'Отчёт','report.txt','Текст (*.txt)')[0]
    if f:Path(f).write_text(txt,'utf8')
   self.btn('Сохранить отчёт',save,box);dlg.exec()
  self.job(lambda:folder_report(left,right,visual,t),display)
 def closeEvent(self,e):
  if getattr(self,'busy',False):self.status.setText('Дождись окончания операции перед закрытием');e.ignore()
  else:self.pool.shutdown(wait=False);e.accept()
 def iArchive(self):
  db=self.home/'files.sqlite';search=QLineEdit();search.setPlaceholderText('Имя, путь или текст');self.bar.addWidget(search,1);dups=QCheckBox('Только дубликаты');self.bar.addWidget(dups)
  files=QListWidget();info=QPlainTextEdit();info.setReadOnly(True);self.split(files,info)
  page=0
  def show(*args,offset=0):
   nonlocal page
   page=max(0,offset)
   files.clear();info.clear()
   if not db.exists():return
   with closing(sqlite3.connect(db)) as c, c:
    c.create_function('fold',1,str.casefold)
    q='select path,size from files where (instr(fold(path),?) or instr(body,?))'
    if dups.isChecked():q+=' and hash in (select hash from files group by hash having count(*)>1)'
    for p,n in c.execute(q+' order by hash,path limit 1000 offset ?',[search.text().casefold()]*2+[page]):
     i=QListWidgetItem(Path(p).name+'   ·   '+str(n)+' Б');i.setData(256,p);i.setToolTip(p);files.addItem(i)
   self.status.setText(f'Страница {page//1000+1} • показано {files.count()} • оригиналы остаются на месте')
  def scan():
   p=QFileDialog.getExistingDirectory(self,'Индексировать папку')
   if p:self.job(lambda:index(db,p),lambda n:(show(),self.status.setText(self.status.text()+f' • пропущено {n}')))
  def preview(i):
   if not i:return
   p=Path(i.data(256));info.setPlainText(str(p))
   if p.is_file() and p.suffix.lower() in ['.txt','.md','.csv','.json','.py','.log','.ini','.xml','.html','.yaml','.yml']:
    with p.open('rb') as f:info.appendPlainText('\n'+f.read(262144).decode('utf8','replace'))
  files.currentItemChanged.connect(preview);files.itemDoubleClicked.connect(lambda i:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(i.data(256)).parent))))
  self.btn('Индексировать папку',scan,main=True);search.returnPressed.connect(show);dups.toggled.connect(show);self.btn('Найти',show);show()
  def refresh():
   if not db.exists():return scan()
   with closing(sqlite3.connect(db)) as c, c:folders=[r[0] for r in c.execute('select distinct root from files')]
   def run():
    return sum(index(db,f) for f in folders if Path(f).is_dir())
   self.job(run,lambda n:(show(),self.status.setText(f'Пропущено файлов: {n}')))
  def clear():
   if db.exists() and not getattr(self,'busy',False) and QMessageBox.question(self,'Очистить индекс','Удалить только индекс? Файлы останутся на месте.')==QMessageBox.Yes:
    with closing(sqlite3.connect(db)) as c, c:c.execute('delete from files')
    show()
  self.btn('Обновить индекс',refresh);self.btn('Очистить индекс',clear)
  nav=self.row();self.btn('Предыдущие 1000',lambda:show(offset=page-1000),nav);self.btn('Следующие 1000',lambda:show(offset=page+1000) if files.count()==1000 else None,nav)
  def imageview():
   if not files.currentItem():return
   f=files.currentItem().data(256);reader=QImageReader(f);reader.setAutoTransform(True)
   if not reader.canRead():raise ValueError('Выбери изображение')
   reader.setScaledSize(reader.size().scaled(930,610,Qt.KeepAspectRatio))
   dlg=QDialog(self);dlg.setWindowTitle(Path(f).name);box=QVBoxLayout(dlg);im=QLabel();im.setPixmap(QPixmap.fromImage(reader.read()));box.addWidget(im);dlg.exec()
  self.btn('Просмотр фото',imageview,nav)
  self.btn('Копировать путь',lambda:QApplication.clipboard().setText(files.currentItem().data(256)) if files.currentItem() else None,nav)
 def iDevices(self):
  self.bar.addWidget(QLabel(platform.node()+'   •   '+platform.system()+' '+platform.release()))
  target=QLineEdit(self.settings.value('folder',''));target.setPlaceholderText('Папка устройства или сетевой ресурс Windows');self.v.addWidget(target)
  log=QPlainTextEdit();log.setReadOnly(True);self.v.addWidget(log,1)
  def select():
   p=QFileDialog.getExistingDirectory(self,'Папка обмена')
   if p:target.setText(p);self.settings.setValue('folder',p);usage()
  def usage():
   p=target.text() or str(self.home);u=shutil.disk_usage(p);log.appendPlainText(f'{p}   •   свободно {u.free/2**30:.1f} из {u.total/2**30:.1f} ГБ')
  def send():
   dest=target.text()
   if not dest or not Path(dest).is_dir():raise ValueError('Выбери папку назначения')
   files=QFileDialog.getOpenFileNames(self,'Передать копии')[0]
   def run():
    rows=[]
    for p in files:
     try:rows.append('SHA-256 совпал   '+transfer(p,dest))
     except Exception as e:rows.append(str(e))
    return '\n'.join(rows)
   if files:self.job(run,log.appendPlainText)
  self.btn('Папка устройства',select);self.btn('Проверить место',usage);self.btn('Передать копии',send,main=True);log.setPlainText('Передача через подключённые диски и общие папки Windows. Совпадающие имена не перезаписываются.')
  self.btn('Сравнить папки',lambda:self.report(False))
  def tree():
   dest=target.text()
   if not dest:raise ValueError('Сначала выбери папку устройства')
   src=QFileDialog.getExistingDirectory(self,'Папка для копирования')
   if src and QMessageBox.question(self,'Копировать с подпапками?',src+' → '+dest)==QMessageBox.Yes:self.job(lambda:copy_tree(src,dest),log.appendPlainText)
  self.btn('Передать папку',tree,self.row())
  self.btn("Обнаружение в LAN",lambda:features.PeerDialog(self).exec(),self.row())
  import secure
  tls=self.row();self.btn("Отправить по TLS",lambda:secure.share(self,log),tls,True);self.btn("Получить по коду",lambda:secure.pickup(self,log),tls)
  fav=self.home/'destinations.json';places=json.loads(fav.read_text('utf8')) if fav.exists() else []
  tools=self.row();combo=QComboBox();tools.addWidget(combo,1);combo.addItems(places);combo.activated[str].connect(target.setText)
  def pin(add):
   if add:
    p=target.text().strip()
    if not p or not Path(p).is_dir():raise ValueError('Сначала выбери доступную папку')
    if p not in places:places.append(p)
   elif combo.currentIndex()>=0:places.pop(combo.currentIndex())
   atomic_json(fav,places);combo.clear();combo.addItems(places)
  self.btn('Запомнить папку',lambda:pin(True),tools);self.btn('Убрать из избранного',lambda:pin(False),tools)
 def iMaterial(self):
  size=QComboBox();size.addItems(['512','1024','2048','4096']);size.setCurrentIndex(1);power=QSpinBox();power.setRange(1,100);power.setValue(30)
  for w in [QLabel('Размер'),size,QLabel('Рельеф'),power]:self.bar.addWidget(w)
  names=QListWidget();view=QLabel();view.setAlignment(Qt.AlignCenter);self.split(names,view);self.maps={}
  tile=QCheckBox("Зеркальная плитка");self.bar.addWidget(tile)
  def render():
   if not hasattr(self,'src'):return load()
   args=self.src,int(size.currentText()),power.value(),tile.isChecked()
   def ready(m):
    self.maps=m;names.clear();names.addItems(m.keys());names.setCurrentRow(0);self.status.setText(args[0])
   self.job(lambda:maps(*args),ready)
  def load():
   f=QFileDialog.getOpenFileName(self,'Исходная текстура','',images)[0]
   if f:self.src=f;render()
  def export():
   if not self.maps:return
   p=QFileDialog.getExistingDirectory(self,'Экспорт PNG')
   if p:
    out=Path(tempfile.mkdtemp(prefix='PBR-',dir=p))
    for k,v in self.maps.items():v.save(out/(k+'.png'))
    self.status.setText(str(out))
  names.currentTextChanged.connect(lambda n:view.setPixmap(pix(self.maps[n]).scaled(490,490,Qt.KeepAspectRatio,Qt.SmoothTransformation)) if n else None)
  self.btn('Открыть фото',load,main=True);self.btn('Пересчитать',render);self.btn('Экспорт PNG',export);self.status.setText('Центральный квадрат фотографии • высота и шероховатость оцениваются по яркости')
  controls=self.row();turn=QSlider(Qt.Horizontal);turn.setRange(-180,180)
  def rotate():
   if self.maps:
    m=self.maps;val=turn.value();self.job(lambda:sphere(m,val),lambda im:view.setPixmap(pix(im).scaled(460,460,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
  self.btn('Сфера',rotate,controls);controls.addWidget(QLabel('Поворот текстуры'));controls.addWidget(turn);turn.sliderReleased.connect(rotate)
  def preset(save):
   if save:
    f=QFileDialog.getSaveFileName(self,'Настройки','material.json','JSON (*.json)')[0]
    if f:atomic_json(Path(f),[size.currentText(),power.value(),turn.value(),tile.isChecked()])
   else:
    f=QFileDialog.getOpenFileName(self,'Настройки','','JSON (*.json)')[0]
    if f:
     a,b,c,*flags=json.loads(Path(f).read_text('utf8'));tile.setChecked(bool(flags and flags[0]))
     if size.findText(a)<0 or not 1<=b<=100 or not -180<=c<=180:raise ValueError('Неверные параметры')
     size.setCurrentText(a);power.setValue(b);turn.setValue(c)
     if hasattr(self,'src'):render()
  self.btn('Сохранить настройки',lambda:preset(True),controls);self.btn('Загрузить настройки',lambda:preset(False),controls)
  self.btn("3D • OpenGL",lambda:features.preview(self),controls,True)
  import importer
  self.btn("Импорт модели • OBJ, STL, PLY, GLB",lambda:importer.browse(self),self.row())
  def save_material():
   if not self.maps:raise ValueError('Сначала создай карты')
   dest=QFileDialog.getExistingDirectory(self,'Папка библиотеки материалов')
   if dest:
    snapshot=self.maps.copy();self.job(lambda:material_save(snapshot,dest),self.status.setText)
  def open_material():
   file=QFileDialog.getOpenFileName(self,'Материал','','JSON (*.json)')[0]
   if not file:return
   def ready(m):
    if hasattr(self,'src'):del self.src
    self.maps=m;size.setCurrentText(str(m['BaseColor'].width));names.clear();names.addItems(m.keys());names.setCurrentRow(0);self.status.setText(file)
   self.job(lambda:material_load(file),ready)
  self.save_material=save_material;self.open_material=open_material
 def iDirector(self):
  path=self.home/'story.json';shots=json.loads(path.read_text('utf8')) if path.exists() else []
  board=QListWidget();board.setIconSize(QSize(128,80));board.setDragDropMode(QAbstractItemView.InternalMove)
  pane=QWidget();box=QVBoxLayout(pane);view=QLabel('Добавь изображения в раскадровку');view.setAlignment(Qt.AlignCenter);box.addWidget(view,2);note=QPlainTextEdit();note.setPlaceholderText('Действие, камера, свет, звук');box.addWidget(note);duration=QSpinBox();duration.setRange(1,3600);duration.setSuffix(' с');box.addWidget(duration);self.split(board,pane)
  def save(write=True):
   rows=[board.item(i).data(256) for i in range(board.count())];stamp=0
   for i,r in enumerate(rows):
    board.item(i).setText(f'{stamp//60:02}:{stamp%60:02} · {Path(r[0]).name} ({r[2]} с)');stamp+=r[2]
   if not write:return
   tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(rows,ensure_ascii=False),'utf8');tmp.replace(path);self.status.setText(f'{len(rows)} кадров • {sum(r[2] for r in rows)} с • автосохранение • изображения хранятся по исходным путям')
  def add(row):
   it=QListWidgetItem(QIcon(row[0]),Path(row[0]).name);it.setData(256,row);board.addItem(it)
  def load():
   for f in QFileDialog.getOpenFileNames(self,'Кадры','',images)[0]:add([f,'',5])
   board.setCurrentRow(board.count()-1);save()
  def select(it):
   if not it:view.clear();return
   p,n,d=it.data(256)
   if Path(p).is_file():view.setPixmap(QPixmap(p).scaled(650,390,Qt.KeepAspectRatio,Qt.SmoothTransformation))
   else:view.setText('Исходный кадр недоступен')
   note.blockSignals(True);note.setPlainText(n);note.blockSignals(False);duration.blockSignals(True);duration.setValue(d);duration.blockSignals(False)
  def edit():
   it=board.currentItem()
   if it:it.setData(256,[it.data(256)[0],note.toPlainText(),duration.value()]);save()
  for r in shots:add(r)
  board.currentItemChanged.connect(select);board.setCurrentRow(0);
  if shots:save(False)
  note.textChanged.connect(edit);duration.valueChanged.connect(edit);board.model().rowsMoved.connect(lambda *a:QTimer.singleShot(0,save))
  timer=QTimer(self);timer.setSingleShot(True)
  def play(i):
   if 0<=i<board.count():board.setCurrentRow(i);timer.start(duration.value()*1000)
  timer.timeout.connect(lambda:play(board.currentRow()+1))
  self.btn('Добавить кадры',load,main=True);self.btn('С начала',lambda:play(0));self.btn('Стоп',timer.stop);self.btn('Убрать кадр',lambda:(board.takeItem(board.currentRow()),save()))
  def export():
   f=QFileDialog.getSaveFileName(self,'Экспорт','story.json','JSON (*.json)')[0]
   if f:save();shutil.copyfile(path,f)
  self.btn('Сохранить копию',export)
  def gif():
   rows=[board.item(i).data(256) for i in range(board.count())]
   f=QFileDialog.getSaveFileName(self,'Аниматик','story.gif','GIF (*.gif)')[0]
   if f:self.job(lambda:animatic(rows,f),lambda _:self.status.setText('Сохранено '+f))
  def restore():
   f=QFileDialog.getOpenFileName(self,'Открыть проект','','JSON (*.json)')[0]
   if not f:return
   rows=json.loads(Path(f).read_text('utf8'))
   if not isinstance(rows,list) or not all(isinstance(r,list) and len(r)==3 and isinstance(r[0],str) and isinstance(r[1],str) and isinstance(r[2],int) and 1<=r[2]<=3600 and Path(r[0]).suffix.lower() in ('.jpg','.png','.jpeg','.bmp','.webp') for r in rows):raise ValueError('Некорректный проект')
   if QMessageBox.question(self,'Сменить проект','Заменить текущую доску? Предыдущая сохранится в резервной копии.')!=QMessageBox.Yes:return
   for r in rows:
    if not Path(r[0]).is_absolute():
     if Path(r[0]).name!=r[0]:raise ValueError('Неверное имя кадра')
     r[0]=str(Path(f).parent/r[0])
   timer.stop()
   if path.exists():shutil.copyfile(path,self.home/('backup-'+str(time.time_ns())+'.json'))
   board.clear()
   for r in rows:add(r)
   board.setCurrentRow(0);save()
  self.btn('Открыть',restore);self.btn('Экспорт GIF',gif)
  def pack():
   dest=QFileDialog.getExistingDirectory(self,'Создать переносимый проект')
   rows=[board.item(i).data(256) for i in range(board.count())]
   if dest:self.job(lambda:portable(rows,dest),self.status.setText)
  self.btn('Проект вместе с изображениями',pack,self.row())
  def pdf():
   f=QFileDialog.getSaveFileName(self,'Раскадровка','story.pdf','PDF (*.pdf)')[0]
   if f:extra.storyboard([board.item(i).data(256) for i in range(board.count())],f);self.status.setText(f)
  self.btn('Раскадровка PDF',pdf,self.row())
 def iCouncil(self):
  models=QLineEdit(self.settings.value('models',''));models.setPlaceholderText('Названия моделей Ollama через запятую');self.bar.addWidget(models,1);port=QSpinBox();port.setRange(1,65535);port.setValue(11434);self.bar.addWidget(port)
  hist=QListWidget();out=QPlainTextEdit();out.setReadOnly(True);self.split(hist,out);q=QPlainTextEdit();q.setMaximumHeight(115);q.setPlaceholderText('Вопрос совету • отправляется только локальному Ollama');self.v.addWidget(q)
  hist.currentTextChanged.connect(lambda t:out.setPlainText((self.home/t).read_text('utf8')) if t else None);hist.addItems(sorted([p.name for p in self.home.glob('*.txt')],reverse=True))
  roles=QLineEdit(self.settings.value('roles','Архитектор, Критик, Практик, Редактор'));roles.setPlaceholderText('Роли по порядку моделей');row=self.row();row.addWidget(QLabel('Роли через запятую'));row.addWidget(roles)
  def run():
   m=[s.strip() for s in models.text().split(',') if s.strip()];prompt=q.toPlainText().strip();p=port.value()
   if not m or not prompt:raise ValueError('Укажи модели и вопрос')
   self.settings.setValue('models',models.text())
   def done(answer):
    path=self.home/(time.strftime('%Y-%m-%d %H-%M-%S')+'-'+str(time.time_ns())+'.txt');path.write_text(prompt+'\n\n'+answer,'utf8');hist.insertItem(0,path.name);hist.setCurrentRow(0)
   pool=[r.strip() for r in roles.text().split(',') if r.strip()];self.settings.setValue('roles',roles.text());self.job(lambda:council(prompt,m,p,pool),done)
  self.btn('Обсудить',run,main=True)
  def choose():
   def done(names):
    if not names:return self.status.setText('Локальные модели отсутствуют')
    n,ok=QInputDialog.getItem(self,'Ollama','Добавить модель в совет',names,0,False)
    if ok:models.setText(', '.join(filter(None,[models.text().strip(),n])))
   p=port.value();self.job(lambda:available(p),done)
  self.btn('Модели Ollama',choose);hist.setCurrentRow(0)
  tools=self.row();query=QLineEdit();query.setPlaceholderText('Поиск по тексту обсуждений • Enter');tools.addWidget(query)
  def find():
   for i in range(hist.count()):
    item=hist.item(i);item.setHidden(query.text().casefold() not in (self.home/item.text()).read_text('utf8').casefold())
  query.returnPressed.connect(lambda:self.safe(find))
  def export():
   f=QFileDialog.getSaveFileName(self,'Экспорт','Council.md','Markdown (*.md)')[0]
   if f:Path(f).write_text(out.toPlainText(),'utf8')
  self.btn('Экспорт Markdown',export,tools)
  self.btn('Вставить последние 3000 символов в запрос',lambda:q.appendPlainText(out.toPlainText()[-3000:]),tools)
 def iTester(self):
  a=QLineEdit();b=QLineEdit();t=QSpinBox();t.setRange(0,255);t.setValue(8)
  for e,n in [(a,'Эталон'),(b,'Результат')]:
   self.btn(n,lambda e=e:e.setText(QFileDialog.getOpenFileName(self,'Снимок','',images)[0]));self.bar.addWidget(e)
  self.bar.addWidget(QLabel('Допуск'));self.bar.addWidget(t)
  view=QLabel('Белые пиксели на маске обозначают различия');view.setAlignment(Qt.AlignCenter);self.v.addWidget(view,1)
  def run():
   args=a.text(),b.text(),t.value()
   def done(r):
    count,mask=r;self.mask=mask;view.setPixmap(pix(mask).scaled(640,270,Qt.KeepAspectRatio));self.status.setText(f'{count} изменённых пикселей • {100*count/mask.width/mask.height:.4f}% • допуск {args[2]}')
   self.job(lambda:compare(*args),done)
  def export():
   if hasattr(self,'mask'):
    f=QFileDialog.getSaveFileName(self,'Маска','diff.png','PNG (*.png)')[0]
    if f:self.mask.save(f)
  self.btn('Сравнить',run,main=True);self.btn('Сохранить маску',export)
  self.btn('Сравнить папки',lambda:self.report(True,t.value()),self.row())
  file=self.home/'cases.json';cases=json.loads(file.read_text('utf8')) if file.exists() else []
  tools=self.row();combo=QComboBox();tools.addWidget(combo,1)
  def fill():
   combo.clear()
   for x,y,n in cases:combo.addItem(Path(x).name+' → '+Path(y).name+'  ±'+str(n))
  def add():
   if not all(Path(x.text()).is_file() for x in [a,b]):raise ValueError('Выбери оба файла')
   pair=[a.text(),b.text(),t.value()]
   if pair not in cases:cases.append(pair);atomic_json(file,cases);fill()
  def remove():
   if combo.currentIndex()>=0:cases.pop(combo.currentIndex());atomic_json(file,cases);fill()
  def suite():
   if not cases:return
   snapshot=cases.copy()
   def done(results):
    self.resultsTable(results)
    path=self.home/('report-'+str(time.time_ns())+'.json');atomic_json(path,results)
    self.status.setText(str(path));dlg=QDialog(self);dlg.resize(780,430);box=QVBoxLayout(dlg);txt=QPlainTextEdit(json.dumps(results,indent=2,ensure_ascii=False));txt.setReadOnly(True);box.addWidget(txt);dlg.exec()
   self.job(lambda:batch(snapshot),done)
  def select_case(i):
   if 0<=i<len(cases):
    x,y,n=cases[i];a.setText(x);b.setText(y);t.setValue(n)
  combo.currentIndexChanged.connect(select_case)
  fill();self.btn('Запомнить пару',add,tools);self.btn('Убрать пару',remove,tools);self.btn('Прогнать набор',suite,tools,True)
  self.btn("Проверить окно Windows",lambda:features.test_window(self),self.row())
  self.btn('Сценарий Windows',lambda:extra.sequence(self),tools)
  def history():
   paths=sorted(self.home.glob('report-*.json'),reverse=True)
   dlg=QDialog(self);dlg.resize(930,520);dlg.setWindowTitle('История прогонов')
   box=QVBoxLayout(dlg);choose=QComboBox();area=QPlainTextEdit();area.setReadOnly(True);box.addWidget(choose);box.addWidget(area,1)
   for p in paths:choose.addItem(time.strftime('%d.%m.%Y %H:%M:%S',time.localtime(p.stat().st_mtime)),str(p))
   def display():
    if not choose.currentData():area.setPlainText('Пока нет завершённых наборов.');return
    results=json.loads(Path(choose.currentData()).read_text('utf8'))
    counts={k:sum(r.get('status')==k for r in results) for k in ('PASS','FAIL','ERROR')}
    area.setPlainText('  •  '.join(f'{k}: {v}' for k,v in counts.items())+'\n\n'+json.dumps(results,indent=2,ensure_ascii=False))
   choose.currentIndexChanged.connect(lambda _:self.safe(display));display()
   def save():
    if not choose.currentData():return
    f=QFileDialog.getSaveFileName(dlg,'Копия отчёта','report.json','JSON (*.json)')[0]
    if f:shutil.copyfile(choose.currentData(),f)
   self.btn('Экспорт копии JSON',save,box);dlg.exec()
  self.history=history
 def iEpoch(self):
  scene=QGraphicsScene(self);view=QGraphicsView(scene);view.setDragMode(QGraphicsView.ScrollHandDrag);self.v.addWidget(view,1)
  year=QSlider(Qt.Horizontal);year.setRange(1800,2026);year.setValue(1900);self.v.addWidget(year);label=QLabel();self.bar.addWidget(label)
  data=self.home/'events.json';rows=json.loads(data.read_text('utf8')) if data.exists() else [[1889,2.29,48.86,'Париж • Эйфелева башня'],[1900,2.35,48.86,'Париж • Всемирная выставка'],[1961,63.34,45.92,'Байконур • полёт Гагарина']]
  def draw():
   scene.clear();scene.addPixmap(QPixmap(str(P/'atlas.jpg')));label.setText(str(year.value())+' год')
   for y,lon,lat,title in rows:
    if y!=year.value():continue
    x=(lon+85)*1440/190;z=(77-lat)*852/114;scene.addEllipse(x-6,z-6,12,12,QPen(Qt.white),QBrush(QColor('#bd4535')));item=scene.addSimpleText(title,QFont('Sans',12));item.setPos(x+8,z-38);rect=scene.addRect(item.sceneBoundingRect().adjusted(-5,-3,5,3),QPen(Qt.NoPen),QBrush(QColor('#192a39')));rect.setZValue(1);item.setZValue(2);item.setBrush(QBrush(Qt.white))
   self.status.setText('Современная подложка QGIS • события выбранного года • перетаскивай карту')
  def add():
   text,ok=QInputDialog.getText(self,'Событие','Долгота, широта, название')
   if ok:
    x,y,n=text.split(',',2);x,y=float(x),float(y)
    if not (-85<=x<=105 and -37<=y<=77 and n.strip()):raise ValueError('Вне карты')
    rows.append([year.value(),x,y,n]);atomic_json(data,rows);refill();draw()
  year.valueChanged.connect(draw);self.btn('−',lambda:view.scale(.8,.8));self.btn('+',lambda:view.scale(1.25,1.25));self.btn('Вся карта',lambda:view.fitInView(scene.itemsBoundingRect(),Qt.KeepAspectRatio));self.btn('Добавить событие',add,main=True)
  self.btn('Следующий год с событиями',lambda:rows and year.setValue(min([r[0] for r in rows if r[0]>year.value()] or [min(r[0] for r in rows)])));draw();QTimer.singleShot(0,lambda:view.fitInView(scene.itemsBoundingRect(),Qt.KeepAspectRatio))

  events=QComboBox();tools=self.row();tools.addWidget(events,1)
  def refill():
   events.clear()
   for i,r in sorted(enumerate(rows),key=lambda x:x[1][0]):events.addItem(str(r[0])+' • '+r[3],i)
  def focus():
   i=events.currentData()
   if i is None:return
   y,x,z,_=rows[i];year.setValue(y);view.resetTransform();view.scale(1.8,1.8);view.centerOn((x+85)*1440/190,(77-z)*852/114)
  def remove():
   i=events.currentData()
   if i is not None and QMessageBox.question(self,'Удалить событие',events.currentText()+'?')==QMessageBox.Yes:
    rows.pop(i);atomic_json(data,rows);refill();draw()
  refill();events.setCurrentIndex(next((i for i in range(events.count()) if rows[events.itemData(i)][0]==year.value()),-1));self.btn('На карте',focus,tools);self.btn('Удалить событие',remove,tools)

  def csv_io(save):
   import csv
   if save:
    f=QFileDialog.getSaveFileName(self,'События','events.csv','CSV (*.csv)')[0]
    if f:
     with open(f,'w',encoding='utf-8-sig',newline='') as stream:
      writer=csv.writer(stream);writer.writerow(['year','longitude','latitude','title']);writer.writerows(rows)
   else:
    f=QFileDialog.getOpenFileName(self,'События','','CSV (*.csv)')[0]
    if f:
     new=import_events(f);combined=rows.copy()
     for r in new:
      if r not in combined:combined.append(r)
     atomic_json(data,combined);rows[:]=combined;refill();draw()
  self.btn('Импорт CSV',lambda:csv_io(False),tools);self.btn('Экспорт CSV',lambda:csv_io(True),tools)

  editbar=self.row();search=QLineEdit();search.setPlaceholderText('Поиск события или года');editbar.addWidget(search,1)
  def filter_events(txt):
   events.clear()
   for i,r in sorted(enumerate(rows),key=lambda x:x[1][0]):
    title=str(r[0])+' • '+r[3]
    if txt.casefold() in title.casefold():events.addItem(title,i)
  search.textChanged.connect(filter_events)
  def edit():
   i=events.currentData()
   if i is None:return
   y,x,z,t=rows[i];v,ok=QInputDialog.getText(self,'Изменить событие','Год, долгота, широта, название',text=f'{y},{x},{z},{t}')
   if not ok:return
   a,b,c,d=v.split(',',3);a,b,c=int(a),float(b),float(c)
   if not (1800<=a<=2026 and -85<=b<=105 and -37<=c<=77 and d.strip()):raise ValueError('Проверь год, координаты и название')
   updated=rows.copy();updated[i]=[a,b,c,d.strip()];atomic_json(data,updated);rows[:]=updated;search.clear();refill();events.setCurrentIndex(events.findData(i));year.setValue(a);draw();focus()
  self.btn('Изменить событие',edit,editbar)
