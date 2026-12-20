from desktop import *
from PyQt5.QtGui import QPen,QBrush,QPainterPath,QLinearGradient
from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import QGraphicsDropShadowEffect

class Redesigned(Desktop):
 def render(self):
  for q in self.findChildren(QWidget,options=Qt.FindDirectChildrenOnly):q.hide();q.setParent(None);q.deleteLater()
  palettes={
   'iArchive':('#eae5d9','#f6f2e8','#fffdf7','#302e28','#827568','#d7ccb9','#efe3cb','#f3ead8','#9a713b'),
   'iDevices':('#e4e9ed','#f3f6f8','#ffffff','#25313b','#687887','#d0dbe2','#e0edf2','#eaf2f5','#277e92'),
   'iMaterial':('#202125','#25272b','#303237','#eef0f3','#a9acb1','#41434a','#4d3b2a','#373a40','#c58547'),
   'iDirector':('#181a21','#20232c','#292d37','#f0f0f2','#a4a9b7','#414653','#493a45','#333843','#bb765c'),
   'iCouncil':('#101c2c','#152238','#1c2b43','#edf4ff','#a3b7d0','#304462','#243b59','#253a54','#5b8be4'),
   'iTester':('#e4eaee','#f6f8f9','#ffffff','#25323a','#62737f','#d6e0e5','#dfeee8','#eef3f5','#228565'),
   'iEpoch':('#1c3442','#233d4c','#284554','#f4f6ed','#bdcbd0','#4d6874','#38596a','#365362','#b7a16d')}
  self.bg,self.surface,self.card,self.text,self.muted,self.line,self.soft,self.hover,self.ac=palettes[self.name]
  self.dark=self.name in ['iMaterial','iDirector','iCouncil','iEpoch']
  self.setAttribute(Qt.WA_StyledBackground,True)
  self.setStyleSheet(f'Redesigned{{background:{self.bg};}} QWidget{{font-family:"Open Sans";font-size:13px;color:{self.text};}} QPushButton{{background:{self.card};border:1px solid {self.line};border-radius:6px;padding:4px 8px;}} QPushButton:hover{{background:{self.hover};}} QLineEdit{{background:{self.card};border:1px solid {self.line};border-radius:6px;padding:6px 10px;}} QSlider::groove:horizontal{{height:4px;background:{self.line};border-radius:2px;}} QSlider::sub-page:horizontal{{background:{self.ac};border-radius:2px;}} QSlider::handle:horizontal{{background:{self.ac};border:1px solid {self.text};width:13px;height:13px;margin:-5px 0;border-radius:7px;}}')
  self.bar()
  getattr(self,self.name[1:].lower()+'_new')()
 def bar(self):
  self.frame(self,0,0,1440,45,self.bg,self.bg,0)
  logo=self.frame(self,15,9,27,27,self.ac,self.ac,6);self.icon(logo,self.cfg[0],4,4,19,'#fff')
  self.label(self,self.name,53,2,130,41,15,True)
  self.label(self,'Демонстрационный прототип',185,4,340,37,11,color=self.muted)
  for i,t in enumerate(['─','□','×']):
   q=self.btn(self,t,1295+i*48,0,48,44);q.setStyleSheet(f'QPushButton{{background:transparent;border:0;font-size:18px;}} QPushButton:hover{{background:{self.hover};}}')
   if i==2:q.clicked.connect(self.close)
   if i==0:q.clicked.connect(self.showMinimized)
   if i==1:q.clicked.connect(lambda:self.showNormal() if self.isMaximized() else self.showMaximized())
 def smallbutton(self,p,t,x,y,w=38,ico_=None,active=False): 
  b=self.btn(p,t,x,y,w,32,ico_,False)
  if active:b.setStyleSheet(f'QPushButton{{background:{self.soft};border:1px solid {self.ac};color:{self.text};border-radius:5px;padding:4px;}}')
  return b
 def textfont(self,p,t,x,y,w,h,s=13,bold=False,color=None,family='Open Sans',align=Qt.AlignLeft|Qt.AlignVCenter):
  l=self.label(p,t,x,y,w,h,s,bold,color,align);l.setStyleSheet(l.styleSheet()[:-1]+f'font-family:"{family}";}}');return l
 def status(self,t,r=''):
  self.frame(self,0,872,1440,28,self.bg,self.bg,0);self.label(self,t,18,874,970,23,11,color=self.muted);self.label(self,r or 'Предпросмотр · данные примера',1000,874,422,23,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
 def heading(self,p,t,desc,x,y,w=650):
  self.label(p,t,x,y,w,45,27,True);self.label(p,desc,x,y+46,w,25,12,color=self.muted)
 def paper(self,p,x,y,w,h,title,subtitle=''):
  sh=self.frame(p,x+3,y+5,w,h,'#ded6c7','#ded6c7',3)
  q=self.frame(p,x,y,w,h,'#fffefa','#d7cdbb',3);self.textfont(q,title,20,28,w-40,42,19,True,'#463b2b','Georgia',Qt.AlignCenter)
  self.textfont(q,subtitle,20,69,w-40,20,10,False,'#8a7e6c','Open Sans',Qt.AlignCenter)
  self.rule(q,23,105,w-46);return q
 def archive_new(self):
  nav=self.frame(self,10,52,205,808,'#e8e0cf','#d8cbb7',8)
  self.textfont(nav,'Архив',19,15,170,42,25,True,'#4c3c28','Georgia')
  self.label(nav,'Локальная библиотека',19,63,170,23,11,color=self.muted)
  for i,(ic,t) in enumerate([('archive','Все документы'),('folder','Коллекции'),('clock-3','Недавние'),('copy','Дубликаты'),('scan-search','Индекс текста'),('settings','Настройки')]):
   y=112+i*43;b=self.btn(nav,t,12,y,181,37,ic);b.setStyleSheet(f'QPushButton{{text-align:left;padding-left:11px;background:{"#d6c6a7" if i==0 else "transparent"};border:0;border-radius:5px;color:#554632;}} QPushButton:hover{{background:#d8c9b2;}}')
  self.label(nav,'КОЛЛЕКЦИИ',19,399,170,24,10,True,self.muted)
  for i,(t,n) in enumerate([('Издательство','386'),('Разработка','528'),('Личное','370')]):
   self.icon(nav,'folder',19,440+i*37,17,'#92774e');self.label(nav,t,45,432+i*37,111,32,12);self.label(nav,n,153,432+i*37,35,32,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  self.rule(nav,18,685,168);self.label(nav,'1 284 файла',19,700,166,31,19,True);self.label(nav,'18,6 ГБ · на этом ПК',19,738,170,23,11,color=self.muted)
  p=self.frame(self,226,52,1204,808,self.surface,self.line,8)
  self.textfont(p,'Все документы',24,16,600,53,31,True,'#4b3b28','Georgia')
  self.label(p,'Поиск, сортировка и просмотр оригиналов',25,70,570,25,12,color=self.muted)
  e=QLineEdit(p);e.setGeometry(729,28,290,36);e.setPlaceholderText('Поиск по содержимому…');self.btn(p,'Добавить',1031,28,147,36,'folder-plus',True)
  for i,(t,w) in enumerate([('Все файлы',109),('Документы',120),('Изображения',128),('Архивы',100)]):
   x=[24,140,267,402][i];self.smallbutton(p,t,x,110,w,active=i==0)
  self.rule(p,24,152,1155)
  f=self.frame(p,24,167,683,615,'#fffdf7','#d9cdbb',6)
  self.label(f,'Название',16,7,300,30,11,True,self.muted);self.label(f,'Тип',410,7,106,30,11,True,self.muted);self.label(f,'Размер',550,7,108,30,11,True,self.muted)
  files=[('file-text','Договор поставки','Издательство · 19 дек.','PDF','2,4 МБ'),('file-text','Список книг','Издательство · 18 дек.','XLSX','318 КБ'),('image','Paris_10_Facade','Разработка · 18 дек.','PNG','4,6 МБ'),('file-archive','iLife_3.0.0','Разработка · 19 дек.','ZIP','124 МБ'),('file-text','Сценарий','Личное · 16 дек.','DOCX','224 КБ'),('image','IMG_0428','Личное · 19 дек.','JPG','8,7 МБ'),('file-code','index','Разработка · 17 дек.','HTML','12 КБ')]
  choices=[]
  for i,(ic,t,sub,ext,size) in enumerate(files):
   y=44+i*77;a=self.frame(f,6,y,670,72,'#eee4cf' if i==0 else '#fffdf7','#e4d9c5' if i==0 else '#fffdf7',4);self.icon(a,ic,12,16,31,'#9a713b');self.label(a,t,57,7,334,31,15,True);self.label(a,sub,57,38,330,21,11,color=self.muted);self.label(a,ext,405,17,110,33,12,color=self.muted);self.label(a,size,545,17,110,33,12);choices.append(a)
  r=self.frame(p,720,167,458,615,'#e9dfcc','#d9cdbb',6)
  self.label(r,'ПРОСМОТР ДОКУМЕНТА',16,9,417,28,10,True,color='#8a7350')
  doc=self.paper(r,66,51,326,418,'Договор поставки','ОБРАЗЕЦ ДОКУМЕНТА')
  self.textfont(doc,'Предмет договора',25,115,276,26,13,True,'#493d2d','Georgia')
  for i,w in enumerate([263,273,250,271,185,267,272,221,271,256,142]):
   self.frame(doc,25,151+i*14,w,3,'#bdb6a6','#bdb6a6',1)
  self.textfont(doc,'Подписи сторон',25,327,268,26,12,True,'#493d2d','Georgia')
  self.frame(doc,25,374,108,1,'#b6ad96','#b6ad96',0);self.frame(doc,174,374,108,1,'#b6ad96','#b6ad96',0)
  self.label(r,'Договор поставки.pdf',20,485,411,26,16,True);self.label(r,'PDF  •  2,4 МБ  •  Текст распознан',20,519,411,24,12,color=self.muted)
  self.btn(r,'Открыть оригинал',20,565,214,34,'file-text',True);self.btn(r,'Свойства',243,565,195,34,'settings-2')
  self.status('Индекс завершён · 96% распознано','Архив · просмотр оригиналов')
 def devices_new(self):
  # Desktop media-manager inspired organization; device selection across the horizontal toolbar.
  band=self.frame(self,12,53,1416,112,'#edf2f5','#d0dbe2',9)
  for i,(ic,t,sub) in enumerate([('laptop','Ноутбук','Подключён'),('monitor','Рабочий ПК','В сети'),('smartphone','Телефон','В сети'),('tablet','iPad','Не в сети')]):
   x=14+i*250;c=self.frame(band,x,10,238,92,'#dcecf2' if i==0 else '#f8fafb','#9ebec9' if i==0 else '#d8e0e6',7);self.icon(c,ic,16,19,46,'#32798b');self.label(c,t,76,13,145,36,15,True);self.label(c,sub,76,49,145,25,11,color='#32805f' if i<3 else self.muted)
  self.btn(band,'Подключить устройство',1044,32,348,42,'plus',True)
  s=self.frame(self,12,178,235,682,'#e9eef1','#d0dbe2',7);self.label(s,'ASUS TUF Dash F15',18,14,201,38,15,True)
  for i,(ic,t) in enumerate([('monitor','Обзор'),('folder','Общие файлы'),('image','Фото'),('file-text','Документы'),('clipboard','Буфер обмена'),('activity','Производительность'),('shield','Резервные копии')]):
   y=62+43*i;b=self.btn(s,t,10,y,215,36,ic);b.setStyleSheet(f'QPushButton{{text-align:left;padding-left:12px;background:{"#d3e7ee" if i==0 else "transparent"};border:0;border-radius:5px;}} QPushButton:hover{{background:#dce9ef;}}')
  self.label(s,'СИНХРОНИЗАЦИЯ',18,414,201,25,11,True,self.muted);self.label(s,'Последнее соединение:',18,452,201,23,11,color=self.muted);self.label(s,'Сегодня, 12:30',18,478,201,26,13,True);self.btn(s,'Настройки сети',14,624,207,36,'settings-2')
  p=self.frame(self,259,178,1169,682,'#fff','#d0dbe2',7)
  self.label(p,'ASUS TUF Dash F15',34,19,764,48,29,True);self.label(p,'Информация об устройстве',35,69,620,25,12,color=self.muted)
  self.tag(p,'В сети',1014,27,118,'green')
  # Vector laptop displayed by the running Qt widget.
  screen=self.frame(p,55,125,400,232,'#252e39','#242b33',12);display=self.frame(screen,11,10,378,208,'#2a5878','#33485b',6)
  display.setStyleSheet('QFrame{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1a324f,stop:.55 #498fa5,stop:1 #b7d6d7);border:1px solid #202837;border-radius:5px;}')
  self.icon(display,'monitor',145,65,88,'#e6f6fb');self.label(display,'Windows 11',0,157,378,38,16,True,'#e4f3f7',Qt.AlignCenter)
  base=self.frame(p,31,359,448,21,'#b8c4cb','#a1aeb8',7);self.frame(base,170,0,110,5,'#82949e','#82949e',1)
  self.label(p,'Ноутбук · текущее устройство',30,388,450,30,12,color=self.muted,align=Qt.AlignCenter)
  details=[('Операционная система','Windows 11'),('Процессор','Intel Core i7'),('Графика','NVIDIA RTX 3060 · 6 ГБ'),('Оперативная память','16 ГБ'),('Сеть','Wi-Fi · локальная сеть'),('Батарея','82%')]
  for i,(a,b) in enumerate(details):
   y=118+i*46;self.label(p,a,505,y,245,34,13,color=self.muted);self.label(p,b,770,y,360,34,14,True);self.rule(p,505,y+39,625)
  self.rule(p,34,432,1097);self.label(p,'Хранилище',34,444,500,33,18,True);self.label(p,'410 ГБ из 931 ГБ занято',804,444,325,33,13,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  total=1097;offset=34
  for width,color in [(175,'#6396b2'),(112,'#88b4bd'),(197,'#8092a5'),(613,'#e3e9ed')]:
   self.frame(p,offset,490,width,17,color,color,2);offset+=width
  for i,(t,co) in enumerate([('Программы','#6396b2'),('Медиа','#88b4bd'),('Другие файлы','#8092a5'),('Свободно','#e3e9ed')]):
   x=34+i*230;self.frame(p,x,527,11,11,co,co,2);self.label(p,t,x+19,517,200,30,12,color=self.muted)
  self.rule(p,34,567,1097);self.btn(p,'Синхронизировать',34,594,210,42,'refresh-cw',True);self.btn(p,'Отправить файлы',255,594,220,42,'send');self.btn(p,'Резервная копия',486,594,220,42,'shield');self.label(p,'Только локальная сеть',778,594,347,42,13,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  self.status('3 устройства в сети · показатели демонстрационные','Управление устройством')
 def material_new(self):
  toolbar=self.frame(self,0,45,1440,48,self.surface,self.line,0)
  self.label(toolbar,'Paris / Facade / Limestone',15,3,337,40,14,True)
  for i,(t,w) in enumerate([('Материалы',112),('2D-карты',103),('Узлы',83),('Предпросмотр',140)]):
   self.smallbutton(toolbar,t,[365,485,596,687][i],8,w,active=i==2)
  self.btn(toolbar,'Импорт',1150,7,106,34,'upload');self.btn(toolbar,'Экспорт PBR',1266,7,157,34,'download',True)
  assets=self.frame(self,8,102,212,758,self.surface,self.line,5);self.label(assets,'Библиотека',13,4,187,30,14,True)
  e=QLineEdit(assets);e.setGeometry(10,40,192,32);e.setPlaceholderText('Поиск материала')
  for i,(name,file) in enumerate([('Известняк','tex0.png'),('Высота / камень','tex3.png'),('Нормали','tex1.png'),('Шероховатость','tex2.png')]):
   y=87+i*150;f=self.frame(assets,10,y,192,138,self.soft if i==0 else self.card,self.ac if i==0 else self.line,4);self.pic(f,file,6,6,180,98);self.label(f,name,10,107,173,24,12,True)
  self.btn(assets,'Новый материал',10,710,192,34,'plus')
  view=self.frame(self,229,102,893,438,'#24282e','#41434a',5);self.label(view,'Материал · 3D',14,3,260,31,13,True);self.smallbutton(view,'Сфера',627,4,85,'box',True);self.smallbutton(view,'Свет',717,4,76,'sun');self.smallbutton(view,'Сброс',798,4,83,'rotate-ccw')
  self.pic(view,'sphere.png',4,39,885,391,True)
  for i,(letter,co) in enumerate([('X','#ca645c'),('Y','#8ebc78'),('Z','#679ad2')]):self.label(view,letter,832-i*24,49,22,22,13,True,co,Qt.AlignCenter)
  self.label(view,'PBR · предпросмотр материала',15,401,450,25,11,color='#b9bec7')
  graph=self.frame(self,229,548,893,312,'#202229','#41434a',5)
  graphTitle=self.label(graph,'Граф материала',13,4,350,32,14,True);graphAdd=self.btn(graph,'Добавить узел',743,4,137,31,'plus')
  self.grid_lines(graph,0,40,893,270,32,'#2b2e36')
  # Cables behind node widgets.
  self.curves(graph,[(190,124,272,95,'#d7a86d'),(190,124,272,215,'#ae8a67'),(460,98,522,145,'#d7a86d'),(460,218,522,202,'#899fc6'),(688,148,723,148,'#94c2a5')])
  self.node(graph,17,80,173,103,'Источник','#74634e',[('Известняк','RGB')],'tex0.png')
  self.node(graph,272,62,188,94,'Цвет поверхности','#8b6c43',[('Base Color','RGB')])
  self.node(graph,272,180,188,92,'Карта нормалей','#665b89',[('Strength','0.44')])
  self.node(graph,522,93,166,155,'PBR-шейдер','#496f65',[('Base Color','●'),('Roughness','0.76'),('Normal','●'),('Metallic','0.00')])
  self.node(graph,723,107,153,84,'Выход','#614e54',[('Surface','●')]);graphTitle.raise_();graphAdd.raise_()
  right=self.frame(self,1130,102,302,758,self.surface,self.line,5);self.label(right,'Инспектор',14,4,274,33,15,True)
  self.label(right,'Известняк · PBR',14,45,274,32,16,True);self.rule(right,14,85,274);self.label(right,'Поверхность',14,92,274,30,14,True)
  for i,(t,v) in enumerate([('Масштаб',58),('Контраст',35),('Шероховатость',76),('Рельеф',44),('Металличность',0)]):self.slider(right,t,132+i*48,v)
  self.rule(right,14,379,274);self.label(right,'Карты материала',14,389,274,30,14,True)
  for i,(t,tex) in enumerate([('Base color','tex0.png'),('Normal','tex1.png'),('Roughness','tex2.png'),('Height','tex3.png')]):
   y=429+i*55;self.pic(right,tex,14,y,49,42);self.label(right,t,74,y,184,37,12);self.label(right,'✓',259,y,29,37,14,True,'#83b494')
  self.rule(right,14,660,274);self.label(right,'Разрешение экспорта',14,672,155,25,12,color=self.muted);self.label(right,'2048 × 2048',170,672,117,25,12,True,align=Qt.AlignRight|Qt.AlignVCenter);self.btn(right,'Экспортировать',14,710,274,34,'download',True)
  self.status('Известняк · процедурные карты · демонстрационный граф','iMaterial · визуальный редактор')
 def grid_lines(self,p,x,y,w,h,s,co):
  for xx in range(x,x+w,s):self.frame(p,xx,y,1,h,co,co,0)
  for yy in range(y,y+h,s):self.frame(p,x,yy,w,1,co,co,0)
 def curves(self,p,lines):
  canvas=QLabel(p);canvas.setGeometry(0,0,p.width(),p.height());pix=QPixmap(p.width(),p.height());pix.fill(Qt.transparent);paint=QPainter(pix);paint.setRenderHint(QPainter.Antialiasing)
  for x,y,x2,y2,co in lines:
   path=QPainterPath(QPointF(x,y));dx=max(35,abs(x2-x)*.5);path.cubicTo(x+dx,y,x2-dx,y2,x2,y2);paint.setPen(QPen(QColor(co),2));paint.drawPath(path)
  paint.end();canvas.setPixmap(pix);canvas.setStyleSheet("QLabel{background:transparent;border:0;}");canvas.setAttribute(Qt.WA_TransparentForMouseEvents)
 def node(self,p,x,y,w,h,t,co,rows,tex=None):
  f=self.frame(p,x,y,w,h,'#34373f','#5d6068',6);head=self.frame(f,1,1,w-2,27,co,co,4);self.label(head,t,9,0,w-18,27,12,True,'#fff')
  for i,(a,b) in enumerate(rows):
   self.label(f,a,10,30+i*26,w-66,25,11,color='#d5d7de');self.label(f,b,w-62,30+i*26,53,25,11,color='#e7cfaa',align=Qt.AlignRight|Qt.AlignVCenter)
  if tex:self.pic(f,tex,10,58,w-20,35)
  self.frame(f,w-5,40,7,7,'#d2b580','#d2b580',3);self.frame(f,0,40,7,7,'#8ea9c1','#8ea9c1',3)
 def director_new(self):
  top=self.frame(self,10,51,1420,78,self.surface,self.line,7);self.icon(top,'clapperboard',16,18,36,'#d5987e');self.label(top,'Ночной Париж',65,9,380,32,22,True);self.label(top,'Проект фильма · Раскадровка',65,44,380,24,12,color=self.muted)
  for i,(t,w) in enumerate([('Проект',89),('Сценарий',105),('Кадры',98),('Монтаж',102)]):self.smallbutton(top,t,455+i*117,24,w,active=i==2)
  self.btn(top,'Воспроизвести',1100,20,148,38,'play');self.btn(top,'Добавить кадр',1260,20,146,38,'plus',True)
  left=self.frame(self,10,141,225,510,self.surface,self.line,7);self.label(left,'Сцены',16,7,193,34,16,True)
  for i,(title,timing,shot) in enumerate([('01 · Вступление','00:00 – 00:12',0),('02 · Поворот','00:12 – 00:24',2),('03 · Новый квартал','00:24 – 00:36',3),('04 · Ночная улица','00:36 – 01:00',1)]):
   y=49+i*111;c=self.frame(left,8,y,209,102,self.soft if i==3 else self.card,'#b77d66' if i==3 else self.line,6);self.pic(c,f'film{shot}.jpg',8,9,86,62);self.label(c,title,102,4,101,62,12,True,wrap=True);self.label(c,timing,10,75,188,18,10,color=self.muted)
  view=self.frame(self,246,141,820,510,'#11141a','#414653',7);self.label(view,'Сцена 04 · Кадр 02',15,4,555,33,14,True);self.smallbutton(view,'16:9',646,4,71);self.smallbutton(view,'Сетка',723,4,82,'grid-2x2')
  self.pic(view,'film1.jpg',8,47,804,420,True);self.label(view,'00:00:48:12',17,477,260,25,11,color='#d1d3dc');self.label(view,'Общий план   /   35 мм',498,477,305,25,11,color='#d1d3dc',align=Qt.AlignRight|Qt.AlignVCenter)
  inspector=self.frame(self,1077,141,353,510,self.surface,self.line,7);self.label(inspector,'Кадр 04.02',16,7,318,35,16,True);self.tag(inspector,'На раскадровке',16,47,143)
  self.label(inspector,'Ночная улица',16,83,320,36,20,True)
  self.label(inspector,'Улица освещена фонарями. Медленный проезд камеры вдоль мокрой мостовой.',16,125,321,80,13,color=self.muted,wrap=True)
  self.rule(inspector,16,214,320)
  for i,(a,b) in enumerate([('Объектив','35 мм'),('План','Общий'),('Длительность','12 сек.'),('Камера','Движение вперёд')]):
   y=225+i*40;self.label(inspector,a,16,y,148,30,12,color=self.muted);self.label(inspector,b,163,y,172,30,12,True,align=Qt.AlignRight|Qt.AlignVCenter)
  self.rule(inspector,16,388,320);self.label(inspector,'Свет и звук',16,396,315,33,14,True);self.label(inspector,'Тёплые фонари · городской шум',16,434,320,25,12,color=self.muted);self.btn(inspector,'Редактировать сцену',16,469,320,30,'file-text')
  strip=self.frame(self,10,663,1420,197,'#14161c','#414653',7);self.label(strip,'РАСКАДРОВКА   /   СЦЕНА 04',16,3,375,31,12,True,'#d0b0a6');self.label(strip,'00:36 – 01:00',1104,3,296,31,12,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  # Film perforations are part of the actual control's frame.
  for y in [40,171]:
   for x in range(15,1400,28):self.frame(strip,x,y,14,8,'#3b414b','#3b414b',2)
  for i,(t,tc) in enumerate([('04.01 · Вход','00:36'),('04.02 · Улица','00:42'),('04.03 · Фонарь','00:48'),('04.04 · Фасад','00:54'),('04.05 · Деталь','01:00')]):
   x=16+i*279;f=self.frame(strip,x,53,266,111,'#392f36' if i==1 else '#1e222b','#db967a' if i==1 else '#333843',5);self.pic(f,f'film{i}.jpg',4,4,173,101);self.label(f,t,181,6,80,59,11,True,'#e5d6d0',wrap=True);self.label(f,tc,181,79,80,24,12,color=self.muted)
  self.status('24 fps · 1920 × 1080 · превизуализация из демонстрационной сцены','5 кадров в сцене')
 def council_new(self):
  head=self.frame(self,10,51,1420,79,self.surface,self.line,8);self.label(head,'Совет по архитектуре iArchive',20,6,745,42,25,True);self.label(head,'Локальные модели и облачные API · сессия № 04',22,48,728,25,12,color=self.muted);self.tag(head,'Раунд 2 из 3',1011,26,128);self.btn(head,'Новый совет',1151,22,248,38,'plus',True)
  graph=self.frame(self,10,141,925,554,'#111c2b','#304462',8);graphTitle=self.label(graph,'Карта обсуждения',17,7,500,33,16,True)
  graphSub=self.label(graph,'4 участника · синтез предложений',17,40,500,23,11,color=self.muted)
  self.grid_lines(graph,0,72,925,482,36,'#19293d')
  self.curves(graph,[(281,158,360,276,'#5b8be4'),(646,158,565,277,'#a58be5'),(281,422,360,320,'#4eaf9c'),(646,422,565,320,'#d1a26d')])
  data=[(20,88,'A','Архитектор','Qwen · локально','#6396eb','SQLite + индекс','Предложение готово'),(646,88,'D','Дизайнер','Gemma · локально','#b59af1','Поиск прежде всего','Предложение готово'),(20,352,'K','Критик','GPT · API','#5fcab4','Безопасность файлов','Проверяет решение'),(646,352,'R','Разработчик','Coder · локально','#d5a76f','План реализации','Ожидает синтеза')]
  for x,y,letter,title,model,color,idea,state in data:
   f=self.frame(graph,x,y,259,155,'#1d2e46',color,9);self.avatar(f,letter,13,12,39,color);self.label(f,title,64,8,181,31,16,True);self.label(f,model,64,39,181,23,11,color='#a9bfd9');self.rule(f,13,71,232);self.label(f,idea,13,81,232,30,13,True);self.label(f,'●  '+state,13,116,232,25,11,color=color)
  center=self.frame(graph,358,219,209,129,'#263e61','#7eacf7',12);self.icon(center,'brain-circuit',89,13,31,'#a9c7ff');self.label(center,'Синтез',0,49,209,32,19,True,'#e8f1ff',Qt.AlignCenter);self.label(center,'Единое решение',0,85,209,25,12,color='#b0c7eb',align=Qt.AlignCenter)
  self.label(graph,'Связи показывают ход обсуждения, а не реальную активность моделей.',20,513,870,26,11,color='#a3b7d0');graphTitle.raise_();graphSub.raise_()
  feed=self.frame(self,946,141,484,554,self.surface,self.line,8);self.label(feed,'Дискуссия',16,8,450,32,16,True);self.tag(feed,'Раунд 2',365,12,104)
  for i,(letter,who,col,msg) in enumerate([('A','Архитектор','#6396eb','Предлагаю SQLite и отдельный фоновый индекс. Оригинальные файлы остаются на диске.'),('D','Дизайнер','#b59af1','Главный экран — быстрый поиск, фильтры и предпросмотр оригинала.'),('K','Критик','#5fcab4','Не удалять дубликаты автоматически. Все действия с оригиналами требуют подтверждения.')]):
   y=53+i*153;self.avatar(feed,letter,16,y,35,col);self.label(feed,who,62,y,390,32,14,True,col);self.label(feed,msg,62,y+34,402,89,13,color='#d3dfef',wrap=True);self.rule(feed,16,y+138,451)
  self.label(feed,'Демонстрационные реплики',16,519,452,24,11,color=self.muted)
  ask=self.frame(self,10,710,1420,150,self.surface,self.line,8);self.label(ask,'Твой запрос совету',16,7,1350,29,14,True);prompt=QLineEdit(ask);prompt.setGeometry(16,40,1156,42);prompt.setPlaceholderText('Например, как безопасно хранить файлы и синхронизировать метаданные?');self.btn(ask,'Отправить',1184,40,217,42,'send',True);self.label(ask,'Настройки обсуждения',16,99,203,30,12,color=self.muted)
  for i,t in enumerate(['3 раунда','Критика включена','Один итоговый ответ']):self.smallbutton(ask,t,222+i*195,98,185,active=i==1)
  self.status('Демонстрационная сессия · сетевые вызовы не выполняются','Архитектура · 4 роли')
 def tester_new(self):
  # Dense utility, retained tables but prioritized failures and the live-looking test runner.
  nav=self.frame(self,10,52,205,808,'#e8eef1','#d6e0e5',7);self.label(nav,'iLife',18,10,169,39,21,True);self.label(nav,'Набор тестов · Windows',18,51,169,24,11,color=self.muted)
  for i,(ic,t) in enumerate([('layout-dashboard','Обзор'),('list-checks','Сценарии'),('play-circle','Прогоны'),('bug','Ошибки'),('image','Снимки'),('file-text','Отчёты')]):
   y=100+i*45;b=self.btn(nav,t,10,y,185,38,ic);b.setStyleSheet(f'QPushButton{{text-align:left;padding-left:12px;background:{"#d7e9e4" if i==2 else "transparent"};border:0;border-radius:5px;}} QPushButton:hover{{background:#dce8e7;}}')
  self.label(nav,'ТЕСТОВЫЕ НАБОРЫ',18,427,169,23,10,True,self.muted)
  for i,(t,n) in enumerate([('Базовый функционал','12'),('Интерфейс','8'),('Синхронизация','4')]):
   self.label(nav,t,18,461+i*36,132,28,11);self.label(nav,n,151,461+i*36,37,28,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  self.btn(nav,'Настройки',12,746,181,38,'settings-2')
  p=self.frame(self,226,52,1204,808,self.surface,self.line,8)
  self.label(p,'Прогон № 018',24,10,682,50,28,True);self.label(p,'iLife / Автоматическая проверка интерфейса',25,60,680,26,12,color=self.muted)
  self.btn(p,'Запустить тесты',980,27,199,40,'play',True);self.btn(p,'Отчёт',856,27,114,40,'file-text')
  bar=self.frame(p,24,96,1155,84,self.card,self.line,7)
  for i,(title,num,color) in enumerate([('Всего','24','#34434a'),('Успешно','20','#228565'),('Ошибки','2','#c25d51'),('Пропущено','2','#927a4b')]):
   x=16+i*188;self.label(bar,title,x,5,174,25,11,color=self.muted);self.label(bar,num,x,29,174,43,27,True,color)
  self.label(bar,'Результат прогона',782,5,353,25,11,color=self.muted)
  start=782
  for w,c in [(291,'#2e9675'),(29,'#ce7669'),(29,'#c8b98c')]:self.frame(bar,start,36,w,12,c,c,2);start+=w
  self.label(bar,'42 с  ·  83% успешно',782,52,353,23,11,color=self.muted)
  f=self.frame(p,24,193,741,400,self.card,self.line,7);self.label(f,'Сценарии',15,5,550,34,15,True);self.smallbutton(f,'Все статусы',599,6,128,'filter')
  rows=[('Открытие главной страницы','Успех','0,8 с'),('Переход в «Итоги дня»','Успех','1,2 с'),('Добавление задачи','Успех','2,3 с'),('Проверка тёмной темы','Ошибка','1,1 с'),('Сохранение дневника','Успех','1,8 с'),('Синхронизация карточки','Ошибка','4,4 с')]
  self.table(f,['Сценарий','Статус','Время'],rows,[414,191,130],2,48,347,3,['circle-check','circle-check','circle-check','circle-alert','circle-check','circle-alert'])
  d=self.frame(p,777,193,402,400,self.card,self.line,7);self.label(d,'Ошибка 04 · Контраст',16,5,370,36,16,True);self.tag(d,'Требует внимания',16,47,149,'amber')
  for i,t in enumerate(['Эталон','Результат']):
   x=16+i*184;self.label(d,t,x,84,170,23,11,color=self.muted);v=self.frame(d,x,110,174,145,'#202833','#53606d',5);self.frame(v,8,9,158,19,'#334153','#334153',3);k=self.frame(v,8,39,158,82,'#2b3848','#db945c' if i else '#47586a',4);self.label(k,'Итоги дня',8,8,142,29,13,True,'#536173' if i else '#e3eaf2');self.frame(k,8,45,142,22,'#3c4d61','#3c4d61',3)
  self.label(d,'theme.contrast',16,267,370,31,14,True);self.label(d,'Контраст текста ниже ожидаемого значения.',16,300,370,40,12,color=self.muted,wrap=True);self.btn(d,'Открыть сравнение',16,350,370,35,'image')
  log=self.frame(p,24,606,1155,176,'#1b2630','#354653',7);self.label(log,'Журнал выполнения',16,4,780,32,14,True,'#edf2f4');self.label(log,'DEMO  •  42 с',816,6,320,28,11,color='#9eb1be',align=Qt.AlignRight|Qt.AlignVCenter)
  for i,(t,c) in enumerate([('[10:42:03] PASS    navigation.day_summary','#addebf'),('[10:42:05] PASS    task.create','#addebf'),('[10:42:06] FAIL    theme.contrast  —  недостаточный контраст','#efb1a4'),('[10:42:11] FAIL    sync.card       —  демонстрационный таймаут','#efb1a4'),('[10:42:42] END     20 passed / 2 failed / 2 skipped','#b6c9db')]):self.textfont(log,t,16,38+i*25,1119,25,12,False,c,'DejaVu Sans Mono')
  self.status('Прогон завершён · результаты демонстрационные','Windows UI · проверка интерфейса')
 def epoch_new(self):
  # Map itself is the canvas; floating translucent overlays leave geographic context visible.
  atlas=self.pic(self,'atlas.jpg',0,45,1440,827)
  tool=self.frame(self,15,58,564,51,'rgba(29,48,61,220)','#78909a',8);self.label(tool,'Атлас мира',15,0,172,51,19,True,'#f1f3e9');mapbtn=self.smallbutton(tool,'Карта',193,9,96,'map',True);globebtn=self.smallbutton(tool,'Глобус',299,9,112,'globe');layersbtn=self.smallbutton(tool,'Слои',421,9,128,'layers')
  for i,t in enumerate(['+','−','⌖']):self.smallbutton(self,t,19,130+i*44,40)
  # Floating translucent panels with content-informed placement.
  panel=self.frame(self,1085,58,337,596,'rgba(25,41,52,218)','#78909a',9)
  self.label(panel,'ИСТОРИЧЕСКИЙ АТЛАС',17,8,304,28,11,True,'#b9c9cc');bigyear=self.label(panel,'1900',17,38,302,78,52,True,'#f0e3c1')
  self.label(panel,'Выбранный год',19,117,300,27,13,color='#bccbd0');self.rule(panel,17,152,301)
  self.label(panel,'Европа',17,167,300,41,23,True,'#f1f3e9');self.label(panel,'Континентальный вид',17,209,300,27,12,color='#b8cbd1')
  self.label(panel,'Слои карты',17,251,304,33,16,True)
  for i,t in enumerate(['Географические контуры','Города','Исторические границы','Железные дороги','Исторические события']):
   ch=QCheckBox(t,panel);ch.setGeometry(17,292+i*38,306,31);ch.setChecked(i<2);ch.setEnabled(i<2);ch.setStyleSheet('QCheckBox{color:#f0f3ec;background:transparent;border:0;font-size:12px;} QCheckBox:disabled{color:#90a4ac;} QCheckBox::indicator{width:15px;height:15px;}')
  self.rule(panel,17,490,301);self.label(panel,'Источник карты: данные QGIS. Контуры современные; исторические данные не подключены.',17,505,301,76,12,color='#b9c9cc',wrap=True)
  # Timeline overlay at bottom, leaving entire map as workspace.
  timeline=self.frame(self,168,718,1104,137,'rgba(25,41,52,230)','#78909a',9)
  self.label(timeline,'Хронология',18,5,390,32,16,True,'#f1f3e9');year=self.label(timeline,'1900 год',845,5,239,32,20,True,'#f0e3c1',Qt.AlignRight|Qt.AlignVCenter)
  play=self.btn(timeline,'',18,51,46,35,'play');sl=QSlider(Qt.Horizontal,timeline);sl.setGeometry(77,51,1008,35);sl.setRange(1800,2000);sl.setValue(1900)
  for i,t in enumerate(['1800','1825','1850','1875','1900','1925','1950','1975','2000']):
   self.label(timeline,t,75+i*121,94,50,25,11,color='#c0d0d4')
  sl.valueChanged.connect(lambda n:(year.setText(str(n)+' год'),bigyear.setText(str(n))))
  play.clicked.connect(lambda:sl.setValue(min(2000,sl.value()+1)))
  def showmap(globe=False):
   pix=QPixmap(str(P/('globe.png' if globe else 'atlas.jpg')));atlas.setPixmap(pix.scaled(1440,827,Qt.KeepAspectRatio if globe else Qt.IgnoreAspectRatio,Qt.SmoothTransformation))
  mapbtn.clicked.connect(lambda:showmap(False));globebtn.clicked.connect(lambda:showmap(True));layersbtn.clicked.connect(lambda:panel.setVisible(not panel.isVisible()))
  self.status('Предпросмотр карты · современные границы · исторический режим пока макет','География: QGIS')
if __name__=='__main__':
 app=QApplication(sys.argv)
 if '--capture' in sys.argv:
  for name in APPS:
   w=Redesigned(name);w.show();app.processEvents();w.grab().save(str(P/(name+'_Design2.png')));print(name,flush=True);w.close();app.processEvents()
 else:
  name=next((a for a in sys.argv[1:] if a in APPS),'iArchive');w=Redesigned(name);w.show();sys.exit(app.exec())
