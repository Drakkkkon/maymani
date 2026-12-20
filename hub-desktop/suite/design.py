from PyQt5 import sip
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtSvg import QSvgRenderer
import json,platform,shutil,os
from pathlib import Path
P=Path(__file__).parent
icons=json.loads((P/'icon-data.json').read_text('utf8'))
def icon(key,color):
 raw=''.join('<'+tag+' '+' '.join(f'{k}="{v}"' for k,v in attrs.items())+'/>' for tag,attrs in icons[key])
 svg=QSvgRenderer(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{raw}</svg>'.encode())
 pm=QPixmap(40,40);pm.fill(Qt.transparent);p=QPainter(pm);svg.render(p);p.end();return QIcon(pm)
def label(text,size=14,bold=False,color='',serif=False):
 q=QLabel(text);q.setTextFormat(Qt.PlainText)
 q.setStyleSheet(('color:'+color+';' if color else '')+f'font-size:{size}px;font-weight:{600 if bold else 400};'+('font-family:Georgia,serif;' if serif else ''))
 return q
def add(l,*args):
 for a in args:
  if a is None:l.addStretch()
  elif isinstance(a,tuple):l.addWidget(*a)
  elif isinstance(a,QLayout):l.addLayout(a)
  else:l.addWidget(a)
 return l
def row(*args):return add(QHBoxLayout(),*args)
def panel(*args,bg='',pad=13):
 q=QFrame();q.setObjectName('panel')
 if bg:q.setStyleSheet('QFrame#panel{background:'+bg+';}')
 l=QVBoxLayout(q);l.setContentsMargins(pad,pad,pad,pad);l.setSpacing(9);add(l,*args);return q
def picture(name,x,y):
 q=QLabel();q.setAlignment(Qt.AlignCenter);q.setPixmap(QPixmap(str(P/name)).scaled(x,y,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation).copy(0,0,x,y));return q
def gather(layout):
 items=[]
 while layout.count():
  it=layout.takeAt(0)
  if it.layout():items.extend(gather(it.layout()))
  elif it.widget() is not None:items.append(it.widget())
 return items
class Graph(QWidget):
 def __init__(self,roles,models):
  super().__init__();self.roles=roles;self.models=models;self.setMinimumSize(430,260)
  for e in (roles,models):e.textChanged.connect(self.updateGraph)
 def updateGraph(self,*a):self.update()
 def paintEvent(self,e):
  p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);W=self.width();H=self.height()
  p.setPen(QColor('#1c2c43'))
  for x in range(0,W,23):p.drawLine(x,0,x,H)
  for y in range(0,H,23):p.drawLine(0,y,W,y)
  def node(x,y,w,h,c,a,b):
   r=QRectF(x,y,w,h);p.setPen(QColor(c));p.setBrush(QColor('#1e304b'));p.drawRoundedRect(r,9,9)
   p.setPen(Qt.white);p.setFont(QFont('Segoe UI',10,QFont.Bold));p.drawText(r.adjusted(5,0,-5,-17),Qt.AlignCenter,p.fontMetrics().elidedText(a,Qt.ElideRight,int(w)-12))
   p.setFont(QFont('Segoe UI',9));p.setPen(QColor('#b1c7de'));p.drawText(r.adjusted(5,26,-5,0),Qt.AlignCenter,p.fontMetrics().elidedText(b,Qt.ElideRight,int(w)-12))
  roles=[s.strip() for s in self.roles.text().split(',') if s.strip()];models=[s.strip() for s in self.models.text().split(',') if s.strip()]
  for i,a in enumerate(roles[:4]):
   x=W*(.66 if i%2 else .02);y=H*(.59 if i>=2 else .08);c=['#528dff','#a88adf','#51babb','#daa85e'][i]
   line=QPainterPath(QPointF(x+.16*W,y+.16*H));line.cubicTo(W*.5,y+.16*H,W*.3 if i%2 else W*.7,H*.5,W*.5,H*.5);p.setPen(QPen(QColor(c),2));p.setBrush(Qt.NoBrush);p.drawPath(line)
   node(x,y,.32*W,H*.32,c,a,models[i] if i<len(models) else 'Модель не выбрана')
  node(W*.37,H*.38,W*.26,H*.24,'#668bd1','Синтез','Совет ИИ')
  p.end()
class Film(QWidget):
 def __init__(self,board):
  super().__init__();self.board=board;self.setFixedHeight(124)
  for sig in (board.currentRowChanged,board.model().rowsInserted,board.model().rowsRemoved,board.model().rowsMoved,board.model().dataChanged):sig.connect(self.refresh)
 def refresh(self,*a):not sip.isdeleted(self) and self.update()
 def mousePressEvent(self,e):
  i=max(0,self.board.currentRow()-2)+int(5*e.x()/self.width())
  if i<self.board.count():self.board.setCurrentRow(i)
 def paintEvent(self,e):
  p=QPainter(self);p.fillRect(self.rect(),QColor('#11131a'));W=self.width()//5
  for x in range(5,self.width(),22):
   for y in (4,114):p.fillRect(x,y,12,6,QColor('#42434a'))
  for j in range(5):
   i=max(0,self.board.currentRow()-2)+j;it=self.board.item(i);x=j*W+5
   if not it and self.board.count():continue
   img=it.icon().pixmap(148,84) if it else QPixmap(str(P/f'film{j}.jpg')).scaled(148,84,Qt.KeepAspectRatio)
   p.drawPixmap(x+3,21,img);p.setPen(QColor('#ecaa86' if i==self.board.currentRow() else '#707887'));p.drawRect(x,15,W-8,93);p.drawText(x+157,53,f'{i+1:02}');p.drawText(x+157,79,str(it.data(256)[2])+' с' if it else '·')
  p.end()
themes={
'iArchive':'f4efe6 fffdf8 ece3d2 473a2a ddcfb8 986932 archive Архив',
'iDevices':'edf2f7 ffffff e0eff5 233747 cfdde6 207f94 monitor-smartphone Устройства',
'iMaterial':'191b20 27292e 34373d eceef1 41444d c67c35 boxes Материалы',
'iDirector':'11141a 1d212b 302c34 f3eff1 363947 bc765b clapperboard Киностудия',
'iCouncil':'0b1524 152239 1e304b e4edff 2b425e 497bd4 brain-circuit Совет',
'iTester':'eef3f7 ffffff e0eee9 243443 d2dfe3 14846c list-checks Тестирование',
'iEpoch':'152e3a 203d4b 304e58 f5eedc 49616a aa813c globe Атлас'}
def apply(w,name):
 bg,card,soft,fg,line,ac,key,title=themes[name].split()
 bg,card,soft,fg,line,ac=['#'+s for s in (bg,card,soft,fg,line,ac)]
 w.resize(1340,810)
 w.setStyleSheet(f'''
 QWidget{{font:13px "Segoe UI";color:{fg};background:{bg}}}
 QLabel,QCheckBox,QSlider{{background:transparent}}
 QFrame#panel{{background:{card};border:1px solid {line};border-radius:9px}}
 QPushButton,QComboBox,QSpinBox,QLineEdit,QListWidget,QPlainTextEdit,QListView{{background:{card};border:1px solid {line};border-radius:6px;padding:7px}}
 QPushButton{{padding:8px 11px}} QPushButton:hover,QPushButton#go:hover{{background:{soft};color:{fg};border-color:{ac}}}
 QPushButton#go{{background:{ac};color:white;border:1px solid {ac}}}
 QPushButton#side{{text-align:left;border:0;background:transparent;padding:10px}}
 QPushButton#side:hover,QListWidget::item:selected,QListView::item:selected{{background:{soft};color:{fg}}}
 QListWidget::item,QListView::item{{padding:10px;border-bottom:1px solid {line}}}
 QSlider::groove:horizontal{{height:5px;background:{line};border-radius:2px}}QSlider::sub-page:horizontal{{background:{ac}}}
 QSlider::handle:horizontal{{background:{ac};width:14px;margin:-5px 0;border-radius:7px}}
 QProgressBar{{background:{soft};border:0;border-radius:5px;height:10px}} QProgressBar::chunk{{background:{ac};border-radius:5px}}
 ''')
 items=gather(w.v);w.v.setContentsMargins(14,10,14,8);w.v.setSpacing(9)
 def get(t):return [v for v in items if isinstance(v,t)]
 buttons=w.findChildren(QPushButton,options=Qt.FindDirectChildrenOnly)[1:]

 def b(i,ico='',side=False,text=''):
  q=buttons[i]
  if text:q.setToolTip(q.text());q.setText(text)
  if side:q.setObjectName('side')
  if ico:q.setIcon(icon(ico,'#ffffff' if q.objectName()=='go' else fg))
  return q
 def sidebar(caption,*args,width=205):
  q=panel(label(caption,18,True,serif=name=='iArchive'),*args,bg=soft);q.setFixedWidth(width);return q
 edits=get(QLineEdit);spins=get(QSpinBox);combos=get(QComboBox);texts=get(QPlainTextEdit)
 split=get(QSplitter)
 if split:
  s=split[0];left,right=s.widget(0),s.widget(1);left.setParent(w);right.setParent(w);s.hide()
 for q in get(QLabel):
  if q not in (w.status,w.title):q.hide()
 w.title.setText({'iArchive':'Архив','iDevices':'Девайс','iMaterial':'Материалы','iDirector':'Режиссёр','iCouncil':'Совет','iTester':'Тестер','iEpoch':'Эпоха'}[name]);w.title.setStyleSheet('font-size:17px;font-weight:600')
 logo=QLabel();logo.setPixmap(icon(key,ac).pixmap(26,26));w.up.setIcon(icon('refresh-cw',fg))
 top=row(logo,w.title,label('    /    '+title+'      ·      Fluent Desktop',12),None,w.up)
 w.v.addLayout(top);w.status.setStyleSheet('font-size:12px;');w.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
 def body(*args):w.v.addLayout(row(*args),1)
 if name=='iArchive':
  side=sidebar('Архив',label('Личная библиотека',12),b(0,'folder-plus',True),b(2,'refresh-cw',True),get(QCheckBox)[0],None,b(3,'archive',True))
  left.setIconSize(QSize(25,25));ic=icon('file-text',ac)
  def decorate(parent,a,z):
   for i in range(a,z+1):left.item(i).setIcon(ic)
  left.model().rowsInserted.connect(decorate);decorate(None,0,left.count()-1)
  empty=label('Добавьте папку в индекс, чтобы увидеть документы.',12,False,ac)
  def emptyCheck(*a):not sip.isdeleted(left) and not sip.isdeleted(empty) and empty.setVisible(left.count()==0)
  left.model().rowsInserted.connect(emptyCheck);left.model().modelReset.connect(emptyCheck);emptyCheck()
  right.setStyleSheet('background:#fffef9;color:#4d4030;font:15px Georgia;padding:24px;border:1px solid #ddcfba')
  right.setPlaceholderText('Выберите документ для просмотра')
  library=panel(row(label('Все документы',25,True,serif=True),None,(edits[0],1),b(1,'search')),label('ФАЙЛЫ     /     НАЗВАНИЕ И РАЗМЕР',11,True),empty, (left,1),row(b(4),None,b(5)))
  body(side,(library,5),(panel(label('ПРОСМОТР ДОКУМЕНТА',11,True),(right,1),row(b(6,'image'),b(7,'copy')),bg=soft),3))
 elif name=='iDevices':
  w.v.addLayout(row(b(0,'hard-drive'),b(4,'folder'),b(5,'wifi'),None,b(6,'send'),b(7,'download')))
  device=label('');device.setAlignment(Qt.AlignCenter);pm=QPixmap(350,192);pm.fill(Qt.transparent);p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing)
  p.setPen(Qt.NoPen);p.setBrush(QColor('#273746'));p.drawRoundedRect(20,4,310,170,10,10)
  gradient=QRadialGradient(175,140,225);gradient.setColorAt(0,QColor('#52bcc9'));gradient.setColorAt(1,QColor('#153056'));p.setBrush(gradient);p.drawRoundedRect(28,12,294,154,4,4)
  p.drawPixmap(155,56,icon('monitor','#ffffff').pixmap(40,40));p.setPen(Qt.white);p.drawText(QRect(28,102,294,40),Qt.AlignCenter,platform.system()+' '+platform.release().split('-')[0])
  p.setPen(Qt.NoPen);p.setBrush(QColor('#a1b4c0'));p.drawRoundedRect(2,174,346,13,5,5);p.end();device.setPixmap(pm)
  info=panel(label(platform.node() or 'Компьютер',24,True),label(platform.platform()),label('Архитектура     '+platform.machine()),label('Процессоры     '+str(os.cpu_count())),label('Система             '+platform.system()+' '+platform.release()))
  space=QProgressBar();space.setTextVisible(False);space.setFixedHeight(12);desc=label('')
  def capacity():
   try:
    u=shutil.disk_usage(edits[0].text() or str(w.home));space.setValue(round(100*u.used/u.total));desc.setText(f'Хранилище     {u.used/2**30:.1f} из {u.total/2**30:.1f} ГБ')
   except OSError:desc.setText('Папка недоступна');space.setValue(0)
  capacity();edits[0].editingFinished.connect(capacity);b(1).clicked.connect(capacity);b(0).clicked.connect(capacity)
  body(sidebar('Этот компьютер',b(1,'activity',True),b(3,'files',True),b(2,'copy',True),None,label('ИЗБРАННОЕ',11,True),b(8,'bookmark',True),b(9,'minus',True),width=222),(panel(row((device,2),(info,3)),desc,space,row(edits[0],combos[0]),label('Журнал передачи',16,True),(texts[0],1),pad=20),1))
 elif name=='iDirector':
  preview,note,duration=gather(right.layout());right.hide()
  preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);preview.setStyleSheet('background:#0c0e13')
  left.setIconSize(QSize(104,68));left.setFixedWidth(200)
  stack=QStackedWidget();demo=QListWidget();demo.setIconSize(QSize(96,58))
  for i in range(5):demo.addItem(QListWidgetItem(QIcon(str(P/f'film{i}.jpg')),f'Демо {i+1:02}'))
  stack.addWidget(demo);stack.addWidget(left);stack.setFixedWidth(206)
  demo.currentRowChanged.connect(lambda i:preview.setPixmap(QPixmap(str(P/f'film{i}.jpg')).scaled(650,375,Qt.KeepAspectRatio,Qt.SmoothTransformation)) if i>=0 else None)
  def refresh(*a):
   if sip.isdeleted(left) or sip.isdeleted(stack):return
   stack.setCurrentWidget(left if left.count() else demo)
   if not left.count():preview.setPixmap(QPixmap(str(P/'film1.jpg')).scaled(650,375,Qt.KeepAspectRatio,Qt.SmoothTransformation))
  left.model().rowsInserted.connect(refresh);left.model().modelReset.connect(refresh)
  left.model().rowsRemoved.connect(lambda *_:QTimer.singleShot(0,refresh));refresh();demo.setCurrentRow(1) if not left.count() else None
  w.v.addLayout(row(label('Раскадровка',21,True),None,b(5,'folder-open'),b(4),b(7,'archive',text='Упаковать'),b(6),b(8,'file-text'),b(0,'plus')))
  body(panel(label('Сцены',16,True),(stack,1),b(3)),(panel(row(label('Монитор',16,True),None,b(1,'play'),b(2)),(preview,1),pad=9),4),(panel(label('Параметры кадра',16,True),label('Длительность, с'),duration,label('Действие, камера и свет'),(note,1)),2))
  caption=label('',12,True)
  def updateCaption(*a):not sip.isdeleted(left) and not sip.isdeleted(caption) and caption.setText('МОНТАЖНАЯ ЛЕНТА    /    '+(str(left.count())+' кадров' if left.count() else 'демонстрация • кадры не добавлены'))
  left.model().rowsInserted.connect(updateCaption);left.model().rowsRemoved.connect(updateCaption);updateCaption()
  add(w.v,caption,Film(left))
 elif name=='iCouncil':
  roles=edits[1];models=edits[0];roles.setMinimumWidth(250)
  w.v.addLayout(row(label('Совет ИИ',23,True),None,(models,2),spins[0],b(1,'brain-circuit')))
  left.setMaximumHeight(126);right.setPlaceholderText('Здесь появятся ответы участников совета.')
  body((panel(label('Карта обсуждения',17,True),(Graph(roles,models),1),row(label('Первые четыре роли'),(roles,1)),bg='#101d2e'),5),(panel(label('Дискуссия',17,True),(right,1),row(b(2),b(3,'copy',text='В запрос')),edits[2],left),3))
  texts[0].setFixedHeight(74);w.v.addWidget(panel(label('Ваш вопрос совету',14,True),row((texts[0],1),b(0,'send'))))
 elif name=='iMaterial':
  turn=get(QSlider)[0];right.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
  right.setPixmap(QPixmap(str(P/'sphere.png')).scaled(650,362,Qt.KeepAspectRatio,Qt.SmoothTransformation))
  left.setIconSize(QSize(74,62));left.setSpacing(2)
  def decorate(*a):
   import io
   for i in range(left.count()):
    it=left.item(i);img=w.maps.get(it.text())
    if img:
     thumb=img.copy();thumb.thumbnail((100,74));buf=io.BytesIO();thumb.save(buf,'PNG');pm=QPixmap();pm.loadFromData(buf.getvalue());it.setIcon(QIcon(pm))
  left.model().rowsInserted.connect(lambda *_:QTimer.singleShot(0,decorate))
  samples=QListWidget();samples.setIconSize(QSize(92,70))
  for i,t in enumerate(['Цвет','Нормали','Высота','Рельеф']):samples.addItem(QListWidgetItem(QIcon(str(P/f'tex{i}.png')),t))
  samples.setSelectionMode(QAbstractItemView.NoSelection)
  stack=QStackedWidget();stack.addWidget(samples);stack.addWidget(left)
  left.model().rowsInserted.connect(lambda *_:stack.setCurrentWidget(left))
  w.v.addLayout(row(label('Мастерская материалов',20,True),None,b(7,'box',text='Импорт модели'),b(0,'folder-open'),b(2,'download')))
  rail=panel(label('Карты',17,True),(stack,1),label('Образцы до загрузки',11));rail.setFixedWidth(212)
  graph=row()
  for i,(t,c) in enumerate([('Источник','#785834'),('Высота','#665087'),('Нормали','#456f70'),('PBR','#894b4b')]):
   if i:graph.addWidget(label('→',18))
   graph.addWidget(panel(label(t,12,True),picture('tex'+str([0,3,2,0][i])+'.png',74,44),bg=c,pad=6),1)
  inspector=panel(label('Инспектор',17,True),label('Разрешение'),combos[0],label('Рельеф'),spins[0],get(QCheckBox)[0],b(1,'refresh-cw'),label('Вращение сферы'),turn,b(3,'globe'),None,b(4),b(5),b(6,'box'))
  inspector.setFixedWidth(214)
  body(rail,(panel(label('Материал   /   Просмотр',14,True),(right,1),label('Схема обработки',13,True),graph),1),inspector)
 elif name=='iTester':
  view=get(QLabel)[2];view.show();view.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);view.setScaledContents(False)
  view.setText('Выберите эталон и результат для сравнения');view.setWordWrap(True)
  side=sidebar('iTester',b(8,'monitor',True,text='Проверить окно'),b(9,'workflow',True),b(4,'folder',True),None,b(3,'download',True),width=215)
  log=QPlainTextEdit();log.setReadOnly(True);log.setFixedHeight(104);log.setStyleSheet('background:#182733;color:#9cd8bf;font:12px Consolas;padding:10px')
  timer=QTimer(w)
  def record():
   if log.property('prev')!=w.status.text():log.setProperty('prev',w.status.text());log.appendPlainText(QTime.currentTime().toString('HH:mm:ss')+'    '+w.status.text())
  timer.timeout.connect(record);timer.start(450);record()
  count=label('',21,True,'#14846c')
  def tally(*a):not sip.isdeleted(count) and not sip.isdeleted(combos[0]) and count.setText(str(combos[0].count())+'  пар в наборе')
  tally();combos[0].model().rowsInserted.connect(tally);combos[0].model().modelReset.connect(tally)
  table=QTableWidget(0,3);table.setHorizontalHeaderLabels(['Сценарий','Статус','Пиксели']);table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);table.verticalHeader().hide();table.setEditTriggers(QAbstractItemView.NoEditTriggers);table.setSelectionBehavior(QAbstractItemView.SelectRows)
  table.setStyleSheet('QTableWidget{background:white;border:1px solid #dae2e6;gridline-color:#e6edf2}QHeaderView::section{background:#e7eff3;padding:8px;border:0}')
  def results(data=None,*a):
   if sip.isdeleted(table) or sip.isdeleted(combos[0]):return
   if not isinstance(data,list):data=[]
   table.setRowCount(len(data) or combos[0].count())
   for i in range(table.rowCount()):
    item=data[i] if data else {};state=item.get('status','Готов')
    for j,text in enumerate([combos[0].itemText(i) if not data else Path(item['reference']).name,state,str(item.get('changed','—'))]):
     cell=QTableWidgetItem(text);table.setItem(i,j,cell)
     if j==1:cell.setForeground(QColor({'PASS':'#198769','ERROR':'#a97928','FAIL':'#be4936'}.get(text,'#526b84')))
  w.resultsTable=results;combos[0].model().rowsInserted.connect(results);combos[0].model().modelReset.connect(results);results()
  table.cellClicked.connect(lambda i,j:combos[0].setCurrentIndex(i))
  body(side,(panel(row(label('Прогон тестов',23,True),None,count,b(7,'play')),row(b(0,'image'),(edits[0],1),b(1,'image'),(edits[1],1),label('Допуск'),spins[0],b(2)),row((combos[0],1),b(5),b(6)),(panel(row((table,4),(panel(label('Маска различий',15,True),(view,1),bg='#e8eff5'),5))),1),label('Журнал выполнения',14,True),log),1))
 elif name=='iEpoch':
  view=get(QGraphicsView)[0];year=get(QSlider)[0];yr=get(QLabel)[1];yr.show();yr.setStyleSheet('font-size:31px;font-weight:bold')
  view.setFrameShape(QFrame.NoFrame);view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
  view.setBackgroundBrush(QColor('#214558'))
  box=QGridLayout();box.setContentsMargins(0,0,0,0);box.addWidget(view,0,0,3,3);box.setColumnStretch(1,1);box.setRowStretch(1,1)
  tools=panel(row(label('Атлас мира',20,True),b(0),b(1),b(2,'map')),bg='rgba(17,39,52,225)',pad=8)
  box.addWidget(tools,0,0,Qt.AlignTop|Qt.AlignLeft)
  combos[0].setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);combos[0].setMinimumContentsLength(8)
  details=panel(label('ИСТОРИЧЕСКАЯ КАРТА',12,True),yr,label('События',17,True),edits[0],combos[0],row(b(5),b(9,text='Изменить')),b(3,'plus'),b(6),row(b(7),b(8)),label('Границы современные  ·  QGIS',11),bg='rgba(17,39,52,218)',pad=16)
  details.setFixedWidth(306);box.addWidget(details,0,2,2,1,Qt.AlignTop)
  timebar=panel(row(label('Хронология',16,True),None,b(4,'play')),row(label('1800'),(year,1),label('2026')),bg='rgba(17,39,52,230)')
  box.addWidget(timebar,2,0,1,2);w.v.addLayout(box,1)
  def center():
   view.resetTransform();view.scale(max(view.viewport().width()/1440,view.viewport().height()/852),max(view.viewport().width()/1440,view.viewport().height()/852));view.centerOn(720,426)
  QTimer.singleShot(5,center)
 w.v.addWidget(w.status)
 w.setStyleSheet(w.styleSheet()+"\n")
