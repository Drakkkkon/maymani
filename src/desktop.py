import os,sys,json,html
from pathlib import Path
from PyQt5.QtWidgets import *
from PyQt5.QtGui import QFont,QPixmap,QPainter,QIcon,QColor
from PyQt5.QtCore import Qt,QSize,QRect,QByteArray
from PyQt5.QtSvg import QSvgRenderer
P=Path(__file__).resolve().parent
IC=json.loads((P/'icon-data.json').read_text(encoding='utf-8'))
APPS={
'iArchive':('archive','Библиотека файлов','Локальный индекс · 3 папки под наблюдением','#2868bf',False,[('layout-dashboard','Обзор'),('folder','Все файлы'),('scan-search','Поиск по смыслу'),('copy','Дубликаты'),('clock-3','Недавние'),('archive','Архивы')],1,[('folder-plus','Добавить папку'),('refresh-cw','Сканировать')]),
'iDevices':('monitor-smartphone','Мои устройства','Домашняя сеть · локальное подключение','#247b91',False,[('layout-dashboard','Обзор'),('monitor-smartphone','Устройства'),('arrow-left-right','Передача файлов'),('clipboard','Буфер обмена'),('activity','Мониторинг'),('shield','Безопасность')],1,[('plus','Добавить устройство'),('refresh-cw','Обновить')]),
'iMaterial':('layers-3','Редактор материала','Проекты / Париж / Известняк — фасад','#4c8cce',True,[('folder-open','Проекты'),('boxes','Библиотека'),('layers','Редактор материала'),('image','Карты текстур'),('scan','Бесшовность'),('download','Экспорт')],2,[('download','Экспорт PBR'),('upload','Импорт фото')]),
'iDirector':('clapperboard','Раскадровка','Ночной Париж / Сцена 04 — улица','#9270c9',True,[('folder-open','Проекты'),('file-text','Сценарий'),('panels-top-left','Раскадровка'),('video','Камеры'),('users','Персонажи'),('list-checks','План съёмок')],2,[('plus','Добавить кадр'),('play','Просмотр')]),
'iCouncil':('messages-square','Совет ИИ','Рабочая сессия · Архитектура приложения','#456cc5',False,[('messages-square','Обсуждения'),('users','Советы'),('brain-circuit','Модели'),('workflow','Сценарии'),('file-text','Решения'),('history','История')],0,[('plus','Новая сессия'),('settings-2','Настроить совет')]),
'iTester':('bug','Проверка интерфейса','Проект / iLife / Windows · тестовый прогон','#278471',False,[('layout-dashboard','Обзор'),('list-checks','Тестовые сценарии'),('play-circle','Прогоны'),('image','Сравнение скриншотов'),('bug','Ошибки'),('file-text','Отчёты')],2,[('play','Запустить тесты'),('settings-2','Настроить')]),
'iEpoch':('globe','Исторический атлас','Европа · исторический режим','#377c91',True,[('globe','Карта мира'),('clock-3','Хронология'),('landmark','Государства'),('building-2','Города'),('book-open','Источники'),('bookmark','Закладки')],0,[('globe','Режим глобуса'),('layers','Слои карты')])}
def ico(name,color,sz=20):
    body=''.join('<'+el+' '+ ' '.join(f'{k}="{html.escape(str(v))}"' for k,v in attrs.items())+'/>' for el,attrs in IC.get(name,[]))
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{sz}" height="{sz}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    pix=QPixmap(sz,sz);pix.fill(Qt.transparent);q=QPainter(pix);QSvgRenderer(QByteArray(svg.encode())).render(q);q.end();return pix
class Desktop(QWidget):
 def __init__(self,name):
  super().__init__();self.name=name;self.cfg=APPS[name];self.dark=self.cfg[4];self.ac=self.cfg[3];self.setWindowTitle(name+' — Предпросмотр');self.resize(1440,900);self.setWindowFlags(Qt.Window);self.render()
 def render(self):
  for q in self.findChildren(QWidget,options=Qt.FindDirectChildrenOnly):q.hide();q.setParent(None);q.deleteLater()
  self.bg,self.surface,self.card,self.text,self.muted,self.line,self.soft,self.hover=('#1d222b','#242a34','#2d3541','#edf1f6','#a8b3c3','#424b58','#2b4057','#37414f') if self.dark else ('#e9edf3','#f8fafc','#ffffff','#202630','#667180','#dce2e9','#e3ecfa','#edf1f6')
  self.setStyleSheet(f'QWidget {{font-family:"Open Sans";font-size:13px;color:{self.text};}} QPushButton {{border:1px solid {self.line};background:{self.card};border-radius:6px;padding:6px 10px;}} QPushButton:hover{{background:{self.hover};}} QLineEdit {{background:{self.card};border:1px solid {self.line};padding:6px 10px;border-radius:6px;}} QSlider::groove:horizontal{{height:5px;background:{self.hover};border-radius:2px;}} QSlider::sub-page:horizontal{{background:{self.ac};border-radius:2px;}} QSlider::handle:horizontal{{background:{self.ac};border:2px solid {self.card};width:15px;height:15px;margin:-5px 0;border-radius:8px;}} QCheckBox::indicator{{width:15px;height:15px;border:1px solid {self.muted};border-radius:3px;background:{self.card};}} QCheckBox::indicator:checked{{background:{self.ac};}}')
  self.setAttribute(Qt.WA_StyledBackground,True);self.setStyleSheet(self.styleSheet()+f'Desktop{{background:{self.bg};}}')
  icon,title,desc,ac,dark,nav,active,tools=self.cfg
  logo=self.frame(self,17,10,28,27,ac,ac,7);self.icon(logo,icon,4,3,20,'white')
  self.label(self,self.name,55,4,150,38,14,True);self.label(self,'Предпросмотр',147,4,220,38,12,color=self.muted)
  for i,t in enumerate(['─','□','×']):
   q=self.btn(self,t,1290+i*48,1,47,39);q.setStyleSheet('QPushButton{background:transparent;border:0;font-size:19px;} QPushButton:hover{background:'+self.hover+';}')
   if i==2:q.clicked.connect(self.close)
  s=QLineEdit(self);s.setGeometry(16,60,201,35);s.setPlaceholderText('Поиск');self.icon(self,'search',192,68,16,self.muted)
  self.label(self,'РАБОЧАЯ ОБЛАСТЬ',24,111,190,20,10,True,self.muted)
  for i,(ico_,n) in enumerate(nav):
   y=141+i*44;b=QPushButton(n,self);b.setGeometry(12,y,205,40);b.setIcon(QIcon(ico(ico_,self.ac if i==active else self.muted,18)));b.setIconSize(QSize(18,18));b.setStyleSheet(f'QPushButton{{text-align:left;padding-left:12px;background:{self.soft if i==active else "transparent"};border:0;border-radius:6px;font-weight:{"600" if i==active else "400"};}} QPushButton:hover{{background:{self.hover};}}');b.clicked.connect(lambda _,nn=n:self.notice(nn)); 
   if i==active:self.frame(self,12,y+9,3,22,ac,ac,2)
  self.navbottom('sun-moon','Оформление',753,lambda:self.switch());self.navbottom('settings','Настройки',796,lambda:self.notice('Настройки'));self.frame(self,16,844,201,1,self.line,self.line,0);self.avatar(self,'А',24,856,33,ac);self.label(self,'Александр',67,854,147,18,12,True);self.label(self,'Локальный профиль',67,872,147,17,10,color=self.muted)
  m=self.frame(self,232,44,1200,848,self.surface,self.line,10);self.main=m
  self.label(m,title,28,16,700,43,28,True);self.label(m,desc,28,59,690,21,12,color=self.muted)
  right=1172
  for i,(ico_,n) in enumerate(tools):
   w=max(132,len(n)*8+38);right-=w;self.btn(m,n,right,30,w,36,ico_,i==0);right-=8
  self.frame(m,0,819,1200,1,self.line,self.line,0);self.label(m,'●  Предпросмотр интерфейса · демонстрационные данные',28,821,770,24,11,color=self.muted);self.label(m,self.name+'  /  Fluent Design',919,821,253,24,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  getattr(self,self.name[1:].lower())(m)
 def notice(self,t):QToolTip.showText(self.mapToGlobal(self.rect().bottomRight())-__import__('PyQt5.QtCore',fromlist=['QPoint']).QPoint(330,70),'Предпросмотр: '+t,self)
 def switch(self):self.dark=not self.dark;self.render()
 def frame(self,p,x,y,w,h,bg=None,border=None,r=8):
  f=QFrame(p);f.setGeometry(x,y,w,h);f.setStyleSheet(f'QFrame{{background:{bg or self.card};border:1px solid {border or self.line};border-radius:{r}px;}}');return f
 def label(self,p,t,x,y,w,h,s=13,bold=False,color=None,align=Qt.AlignVCenter|Qt.AlignLeft,wrap=False):
  a=QLabel(t,p);a.setGeometry(x,y,w,h);a.setWordWrap(wrap);a.setAlignment(align);a.setStyleSheet(f'QLabel{{background:transparent;border:0;color:{color or self.text};font-size:{s}px;font-weight:{"600" if bold else "400"};}}');return a
 def icon(self,p,n,x,y,sz=19,color=None):
  l=QLabel(p);l.setGeometry(x,y,sz,sz);l.setPixmap(ico(n,color or self.ac,sz));l.setStyleSheet('background:transparent;border:0');return l
 def btn(self,p,t,x,y,w,h=34,i=None,primary=False):
  b=QPushButton(t,p);b.setGeometry(x,y,w,h);b.setCursor(Qt.PointingHandCursor)
  if i:b.setIcon(QIcon(ico(i,'#ffffff' if primary else self.text,16)));b.setIconSize(QSize(16,16))
  if primary:b.setStyleSheet(f'QPushButton{{color:white;background:{self.ac};border:1px solid {self.ac};border-radius:6px;}} QPushButton:hover{{background:{self.ac};}}')
  b.clicked.connect(lambda:self.notice(t));return b
 def navbottom(self,i,t,y,action):
  b=QPushButton(t,self);b.setGeometry(12,y,205,39);b.setIcon(QIcon(ico(i,self.muted,18)));b.setStyleSheet(f'QPushButton{{text-align:left;background:transparent;border:0;padding-left:12px;}} QPushButton:hover{{background:{self.hover};}}');b.clicked.connect(action)
 def avatar(self,p,t,x,y,size=34,c=None):
  f=self.frame(p,x,y,size,size,self.soft,self.soft,size//2);self.label(f,t,0,0,size,size,14,True,c or self.ac,Qt.AlignCenter);return f
 def tag(self,p,t,x,y,w=90,kind=''):
  bg,co=('#244537','#91dfb2') if self.dark else ('#dff2e6','#26774c')
  if kind=='amber':bg,co=('#493d29','#ebc77d') if self.dark else ('#fff0d3','#916617')
  if not kind:bg,co=self.soft,("#bad5f1" if self.dark else self.ac)
  f=self.frame(p,x,y,w,25,bg,bg,5);self.label(f,t,0,0,w,25,11,False,co,Qt.AlignCenter);return f
 def rule(self,p,x,y,w):self.frame(p,x,y,w,1,self.line,self.line,0)
 def lineitem(self,p,a,b,y,w=256):
  self.label(p,a,16,y,w-110,30,12,color=self.muted);self.label(p,b,w-90,y,104,30,12,True,align=Qt.AlignVCenter|Qt.AlignRight);self.rule(p,16,y+34,w-16)
 def section(self,p,t,y=13,x=16,w=500):self.label(p,t,x,y,w,25,15,True)
 def pic(self,p,file,x,y,w,h,fit=False):
  l=QLabel(p);l.setGeometry(x,y,w,h);l.setStyleSheet('background:#18212b;border-radius:6px;border:0;');pix=QPixmap(str(P/file));l.setPixmap(pix.scaled(w,h,Qt.KeepAspectRatio if fit else Qt.IgnoreAspectRatio,Qt.SmoothTransformation));l.setAlignment(Qt.AlignCenter);return l
 def metrics(self,p,items):
  for i,(ico_,title,value,sub) in enumerate(items):
   f=self.frame(p,28+i*289,100,275,108);self.label(f,title,16,10,210,22,12,color=self.muted);self.icon(f,ico_,240,13,18);self.label(f,value,16,32,250,37,28,True);self.label(f,sub,16,75,250,22,11,color=self.muted)
 def table(self,p,heads,rows,widths,x=0,y=58,h=430,selected=-1,icons=None):
  w=sum(widths);t=QTableWidget(len(rows),len(heads),p);t.setGeometry(x,y,w,h);t.setColumnCount(len(heads));t.setHorizontalHeaderLabels(heads);t.verticalHeader().hide();t.horizontalHeader().setFixedHeight(37);t.setShowGrid(False);t.setSelectionBehavior(QAbstractItemView.SelectRows);t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff);t.setStyleSheet(f'QTableWidget{{background:{self.card};border:0;outline:0;selection-background-color:{self.soft};selection-color:{self.text};}} QTableWidget::item{{border-bottom:1px solid {self.line};padding:9px;}} QHeaderView::section{{color:{self.muted};background:{self.card};border:0;border-bottom:1px solid {self.line};padding-left:10px;font-size:11px;}}');t.setAlternatingRowColors(False)
  for j,c in enumerate(widths):t.setColumnWidth(j,c)
  for i,row in enumerate(rows):
   t.setRowHeight(i,51)
   for j,v in enumerate(row):
    it=QTableWidgetItem(v);it.setForeground(QColor(self.text if j==0 else self.muted));it.setFont(QFont('Open Sans',10,QFont.DemiBold if j==0 else QFont.Normal))
    if j==0 and icons:it.setIcon(QIcon(ico(icons[i],self.ac,20)))
    if v=='Успех':it.setForeground(QColor('#2b8b63'))
    if v=='Ошибка':it.setForeground(QColor('#bf8540'))
    t.setItem(i,j,it)
  if selected>=0:t.selectRow(selected)
  return t
 def archive(self,m):
  self.metrics(m,[('files','Файлы','1 284','В локальном индексе'),('hard-drive','Объём','18,6 ГБ','3 папки'),('copy','Дубликаты','24','Можно освободить 860 МБ'),('scan-search','Распознано','96%','Текст и метаданные')])
  f=self.frame(m,28,223,834,579);self.section(f,'Все файлы');self.btn(f,'Фильтр',705,12,112,i='filter')
  rows=[('Договор поставки.pdf','Документы','2,4 МБ','Сегодня 10:42'),('IMG_0428.jpg','Фотографии','8,7 МБ','Сегодня 09:18'),('Издательство','Документы','—','19 дек.'),('iLife_3.0.0.zip','Проекты','124 МБ','19 дек.'),('Список книг.xlsx','Документы','318 КБ','18 дек.'),('Paris_10_Facade.png','Проекты','4,6 МБ','18 дек.'),('index.html','Проекты','12 КБ','17 дек.'),('Сценарий.docx','Документы','224 КБ','16 дек.')]
  self.table(f,['Имя','Папка','Размер','Изменён'],rows,[350,175,115,190],2,56,470,0,['file-text','image','folder','file-archive','file-text','image','file-code','file-text']);self.label(f,'8 файлов из 1 284',16,535,290,23,11,color=self.muted)
  d=self.frame(m,876,223,296,579);self.section(d,'Свойства файла');v=self.frame(d,16,55,264,152,self.hover,self.hover,7);paper=self.frame(v,90,16,85,119,'#ffffff','#c9d1db',4);self.label(paper,'ДОГОВОР',9,10,68,18,10,True,'#41536a')
  for i in range(10):self.frame(paper,10,32+i*7,55 if i%3 else 43,3,'#dbe2ec','#dbe2ec',0)
  self.label(d,'Договор поставки.pdf',16,219,260,28,15,True);self.tag(d,'Текст распознан',16,252,128,'green')
  for i,(a,b) in enumerate([('Тип','PDF'),('Размер','2,4 МБ'),('Папка','Документы'),('Индекс','Локальный')]):self.lineitem(d,a,b,292+i*40,264)
  self.section(d,'Метки',458);self.tag(d,'Договор',16,490,80);self.tag(d,'Поставщик',103,490,105);self.btn(d,'Открыть файл',16,530,264,i='file-text')
 def devices(self,m):
  ds=[('laptop','ASUS TUF Dash F15','Windows 11 · 192.168.1.24','82%','RTX 3060',True),('monitor','Рабочий ПК','Windows 11 · 192.168.1.18','—','GTX 1050 Ti',True),('smartphone','Мой телефон','Android · 192.168.1.32','67%','Wi-Fi',True),('tablet','iPad','iOS 5.1.1 · локальный мост','—','Wi-Fi',False)]
  for j,(ic,name,desc,b,g,on) in enumerate(ds):
   f=self.frame(m,28+j*289,100,275,174);a=self.frame(f,16,15,48,48,self.soft,self.soft,8);self.icon(a,ic,9,9,30);self.tag(f,'В сети' if on else 'Не в сети',174,15,83,'green' if on else '')
   self.label(f,name,16,74,249,28,16,True);self.label(f,desc,16,105,249,23,11,color=self.muted);self.rule(f,16,134,242);self.icon(f,'battery-medium',16,145,17,self.muted);self.label(f,b,39,141,65,24,12);self.label(f,g,120,141,138,24,12,align=Qt.AlignVCenter|Qt.AlignRight)
  f=self.frame(m,28,289,834,513);self.section(f,'Передача между устройствами');self.btn(f,'Отправить файл',652,12,165,i='send',primary=True)
  well=self.frame(f,16,56,801,160,self.hover,self.hover,7);self.icon(well,'laptop',105,45,56);self.label(well,'Ноутбук',75,110,115,25,13,True,align=Qt.AlignCenter);self.icon(well,'monitor',627,45,56);self.label(well,'Рабочий ПК',592,110,130,25,13,True,align=Qt.AlignCenter);self.label(well,'Локальная сеть',281,23,240,30,12,color=self.muted,align=Qt.AlignCenter);self.frame(well,221,76,365,3,self.ac,self.ac,1);self.icon(well,'arrow-left-right',383,64,30);self.tag(well,'Шифрованный канал',319,106,162)
  self.section(f,'Последние передачи',235);self.table(f,['Файл','Направление','Статус'],[('iLife_Setup.exe','Ноутбук → ПК','Готово'),('Paris_scene.zip','ПК → Ноутбук','Готово'),('Фото (14 файлов)','Телефон → Ноутбук','Готово')],[326,290,213],2,274,199,icons=['file','file-archive','image'])
  d=self.frame(m,876,289,296,513);self.section(d,'Состояние ноутбука');self.icon(d,'laptop',16,58,32);self.label(d,'ASUS TUF Dash F15',60,54,225,25,14,True);self.label(d,'Активное устройство',60,79,225,22,11,color=self.muted);self.rule(d,16,113,264)
  for i,(t,val,num) in enumerate([('Процессор','21%',21),('Оперативная память','7,4 / 16 ГБ',46),('Видеопамять','2,1 / 6 ГБ',35),('SSD','410 / 931 ГБ',44)]):
   y=131+77*i;self.label(d,t,16,y,190,22,12);self.label(d,val,172,y,106,22,12,True,align=Qt.AlignVCenter|Qt.AlignRight);self.frame(d,16,y+29,264,7,self.hover,self.hover,3);self.frame(d,16,y+29,int(264*num/100),7,self.ac,self.ac,3)
  self.tag(d,'Демонстрационные показатели',16,459,234)
 def slider(self,p,t,y,val):
  self.label(p,t,16,y,143,24,12,color=self.muted);sl=QSlider(Qt.Horizontal,p);sl.setGeometry(150,y,92,24);sl.setRange(0,100);sl.setValue(val);v=self.label(p,str(val)+'%',245,y,42,24,11,True,align=Qt.AlignRight|Qt.AlignVCenter);sl.valueChanged.connect(lambda n:v.setText(str(n)+'%'));return sl
 def material(self,m):
  f=self.frame(m,28,100,834,513);self.section(f,'3D-просмотр');self.btn(f,'Сфера',529,12,84,i='box');self.btn(f,'Студия',620,12,91,i='sun');self.btn(f,'Сброс',719,12,98,i='rotate-ccw');self.pic(f,'sphere.png',8,58,818,446,True);self.btn(f,'Вращение',22,70,112,i='move')
  t=self.frame(m,28,626,834,176);self.section(t,'Карты материала');self.label(t,'Процедурные образцы',600,13,214,25,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  for i,n in enumerate(['Base color','Normal','Roughness','Height']):
   x=16+i*203;self.pic(t,'tex'+str(i)+'.png',x,48,191,91);self.label(t,n,x,143,191,22,12)
  d=self.frame(m,876,100,296,702);self.section(d,'Параметры материала');self.icon(d,'layers',17,60,33);self.label(d,'Известняк',61,53,225,25,15,True);self.label(d,'PBR · камень',61,79,225,22,12,color=self.muted);self.rule(d,16,113,264);self.section(d,'Поверхность',126)
  for i,(t,v) in enumerate([('Шероховатость',76),('Рельеф',44),('Масштаб',58),('Металличность',0),('Контраст',35)]):self.slider(d,t,160+i*41,v)
  self.rule(d,16,374,264);self.section(d,'Цвет',389);self.frame(d,16,427,39,32,'#bfb5a1','#bfb5a1',5);self.label(d,'Тёплый известняк',67,427,210,32,12);self.rule(d,16,477,264);self.section(d,'Экспорт',489)
  for i,(a,b) in enumerate([('Разрешение','2048 × 2048'),('Формат','PNG'),('Карты','4')]):self.lineitem(d,a,b,521+i*40,264)
  self.btn(d,'Экспортировать',16,652,264,i='download',primary=True)
 def director(self,m):
  f=self.frame(m,28,100,834,493);self.section(f,'Кадр 04.02 · Общий план');self.btn(f,'Камера 01',589,12,110,i='camera');self.btn(f,'Сетка',707,12,110,i='grid-2x2');self.pic(f,'scene.png',8,58,818,426,True);self.label(f,'Превизуализация · 16:9',281,455,275,22,11,color='#d7dce8',align=Qt.AlignCenter)
  t=self.frame(m,28,607,834,195);self.section(t,'Монтажный план');self.label(t,'00:00:36 / 24 fps',607,13,213,25,12,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter)
  for i,s in enumerate(['00:00','00:08','00:16','00:24','00:32']):self.label(t,s,118+i*143,49,100,20,10,color=self.muted)
  self.label(t,'Видео',16,78,97,38,12);self.label(t,'Звук',16,130,97,38,12)
  for x,w,txt,sel in [(118,176,'04.01  Вход',False),(300,229,'04.02  Улица',True),(535,281,'04.03  Деталь',False)]:
   v=self.frame(t,x,78,w,38,self.soft,self.ac if sel else self.line,5);self.label(v,txt,11,0,w-18,38,11,sel,'#d7c5f6')
  v=self.frame(t,118,130,698,38,'#28483e','#416e61',5);self.label(v,'Атмосфера города  ━ ┅ ━ ━ ┅ ━ ━ ┅ ━ ━ ┅ ━ ━ ┅ ━ ━ ┅ ━',12,0,680,38,11,color='#b5e3ca')
  d=self.frame(m,876,100,296,702);self.section(d,'Свойства кадра');self.tag(d,'04.02',16,55,68);self.tag(d,'В работе',91,55,94,'amber');self.label(d,'Ночная улица',16,100,264,30,18,True);self.label(d,'Камера неподвижна. Улица освещена фонарями. Мягкое отражение света на мокрой мостовой.',16,138,264,77,13,color=self.muted,wrap=True);self.rule(d,16,223,264)
  for i,(a,b) in enumerate([('Тип плана','Общий'),('Объектив','35 мм'),('Длительность','12 сек.'),('Формат','16:9')]):self.lineitem(d,a,b,233+i*42,264)
  self.section(d,'Свет',414)
  for i,(t,v) in enumerate([('Ключевой',65),('Заполняющий',24),('Экспозиция',45)]):self.slider(d,t,450+i*45,v)
  self.rule(d,16,596,264);self.btn(d,'Открыть сцену',16,624,264,i='file-text')
 def council(self,m):
  f=self.frame(m,28,100,834,702);self.section(f,'Как лучше устроить iArchive?');self.tag(f,'Раунд 2 / 3',701,13,116)
  well=self.frame(f,16,55,801,83,self.hover,self.hover,6);self.label(well,'Александр · запрос',14,7,766,25,11,color=self.muted);self.label(well,'Спроектируйте локальный файловый архив без передачи личных данных в облако.',14,34,766,38,14,wrap=True)
  agents=[('А','Архитектор','Qwen · локально','#3974c3'),('Д','Дизайнер','Gemma · локально','#9a6ac6'),('К','Критик','GPT · API','#229477'),('Р','Разработчик','Coder · локально','#bb8452')]
  msgs=['Предлагаю хранить метаданные в SQLite, а оригинальные файлы оставлять на диске. Индексирование должно быть отдельным фоновым процессом.','Интерфейс лучше построить вокруг поиска. Список результатов слева, карточка выбранного файла справа. Не нужно показывать технические настройки на главном экране.','Важно исключить автоматическое удаление файлов. Дубликаты должны попадать в отдельное окно проверки, а действия с оригиналами — требовать подтверждения.']
  for i,msg in enumerate(msgs):
   y=153+i*125;a=agents[i];self.avatar(f,a[0],18,y,38,a[3]);self.label(f,a[1],69,y,260,23,14,True);self.label(f,'Демо-ответ',682,y,135,23,11,color=self.muted,align=Qt.AlignRight|Qt.AlignVCenter);self.label(f,msg,69,y+31,734,65,13,wrap=True);self.rule(f,16,y+113,801)
  v=self.frame(f,16,531,801,96,self.hover,self.hover,6);self.label(v,'Предварительное решение',14,10,770,25,14,True);self.label(v,'Локальный индекс, безопасные операции с файлами, простой поиск и явное подтверждение изменений.',14,40,770,44,13,wrap=True)
  e=QLineEdit(f);e.setGeometry(16,645,651,40);e.setPlaceholderText('Добавить вопрос совету…');self.btn(f,'Отправить',681,645,136,40,'send',True)
  d=self.frame(m,876,100,296,702);self.section(d,'Участники совета')
  for i,(a,n,mod,c) in enumerate(agents):
   y=55+i*74;self.avatar(d,a,16,y,38,c);self.label(d,n,65,y,205,24,14,True);self.label(d,mod,65,y+25,205,20,11,color=self.muted);self.frame(d,263,y+12,8,8,'#40b684','#40b684',4);self.rule(d,16,y+60,264)
  self.section(d,'Порядок обсуждения',370)
  for i,(t,v) in enumerate([('1. Предложения','Готово'),('2. Критика','Текущий'),('3. Решение','Ожидание')]):self.lineitem(d,t,v,410+i*45,264)
  self.label(d,'Модели и ответы в прототипе демонстрационные.',16,565,264,50,12,color=self.muted,wrap=True);self.btn(d,'Редактировать состав',16,640,264,i='users')
 def tester(self,m):
  self.metrics(m,[('list-checks','Сценарии','24','Тестовый набор'),('circle-check','Успешно','20','83,3%'),('circle-alert','Ошибки','2','Ещё 2 сценария пропущены'),('clock-3','Длительность','42 с','Демонстрационный прогон')]);f=self.frame(m,28,223,834,579);self.section(f,'Результаты тестов');self.btn(f,'Все статусы',681,12,136,i='filter')
  rows=[('Открытие главной страницы','Успех','0,8 с'),('Переход в «Итоги дня»','Успех','1,2 с'),('Добавление задачи','Успех','2,3 с'),('Проверка тёмной темы','Ошибка','1,1 с'),('Сохранение дневника','Успех','1,8 с'),('Синхронизация карточки','Ошибка','4,4 с')]
  self.table(f,['Сценарий','Статус','Время'],rows,[480,195,155],2,56,349,3, ['circle-check','circle-check','circle-check','circle-alert','circle-check','circle-alert'])
  self.section(f,'Журнал выполнения',416);log=self.frame(f,16,451,801,112,'#18212c','#18212c',6)
  for i,t in enumerate(['[10:42:03] PASS  navigation.day_summary','[10:42:05] PASS  task.create','[10:42:06] FAIL  theme.contrast — недостаточный контраст','[10:42:11] FAIL  sync.card — демонстрационный таймаут']):self.label(log,t,12,8+i*23,776,23,11,color='#e4bd84' if 'FAIL' in t else '#a8d3c0')
  d=self.frame(m,876,223,296,579);self.section(d,'Детали ошибки');self.tag(d,'Визуальное сравнение',16,54,177,'amber');self.label(d,'Тёмная тема',16,92,264,31,17,True)
  for i,t in enumerate(['Эталон','Результат']):
   x=16+i*135;self.label(d,t,x,132,127,23,11,color=self.muted);v=self.frame(d,x,159,128,105,'#202833','#53606d',5);self.frame(v,7,8,113,13,'#334153','#334153',3);k=self.frame(v,7,29,113,60,'#2b3848','#db945c' if i else '#47586a',3);self.label(k,'Итоги дня',6,5,100,23,10,True,'#536173' if i else '#e3eaf2');self.frame(k,6,31,101,17,'#3c4d61','#3c4d61',3)
  self.rule(d,16,282,264)
  self.lineitem(d,'Сценарий','theme.contrast',296,264);self.lineitem(d,'Серьёзность','Средняя',338,264)
  self.label(d,'Пример: текст карточки недостаточно контрастный в тёмной теме.',16,390,264,69,12,wrap=True,color=self.muted);self.btn(d,'Открыть сравнение',16,469,264,i='image');self.btn(d,'Сформировать отчёт',16,527,264,i='file-text',primary=True)
 def epoch(self,m):
  f=self.frame(m,28,100,834,560);year=self.label(f,'1900 год',16,13,170,29,18,True);self.tag(f,'Демонстрационная карта',155,15,192);self.btn(f,'Карта',551,12,89,i='map');self.btn(f,'Глобус',650,12,93,i='globe');self.btn(f,'+',754,12,62)
  self.pic(f,'globe.png',8,58,818,493,True);self.label(f,'Современные контуры · исторические границы не подключены',21,521,790,24,11,color='#c4d2df')
  t=self.frame(m,28,674,834,128);self.section(t,'Хронология');val=self.label(t,'1900',720,12,97,27,20,True,align=Qt.AlignRight|Qt.AlignVCenter);sl=QSlider(Qt.Horizontal,t);sl.setGeometry(70,52,746,28);sl.setRange(1800,2000);sl.setValue(1900);btn=self.btn(t,'',16,52,41,30,'play');btn.clicked.connect(lambda:sl.setValue(sl.value()+1))
  for i,n in enumerate(['1800','1850','1900','1950','2000']):self.label(t,n,70+i*176,91,62,20,11,color=self.muted)
  d=self.frame(m,876,100,296,702);self.section(d,'Сведения об эпохе');yr=self.label(d,'1900',16,52,264,51,35,True);self.label(d,'Выбранный год',16,109,264,22,12,color=self.muted);self.rule(d,16,145,264);self.section(d,'Слои карты',161)
  for i,a in enumerate(['Государства','Города','Границы','Железные дороги','Исторические события']):
   cb=QCheckBox(a,d);cb.setGeometry(16,205+i*47,264,34);cb.setChecked(i<3);self.rule(d,16,243+i*47,264)
  self.section(d,'Источники',460);self.label(d,'Для этой версии использованы современные контуры стран. Исторические данные и проверенные источники будут подключены при разработке.',16,502,264,113,12,color=self.muted,wrap=True);self.btn(d,'Сохранить год',16,640,264,i='bookmark')
  sl.valueChanged.connect(lambda n:(year.setText(str(n)+' год'),yr.setText(str(n)),val.setText(str(n))))
if __name__=='__main__':
 app=QApplication(sys.argv)
 if '--capture' in sys.argv:
  for name in APPS:
   w=Desktop(name);w.show();app.processEvents();w.grab().save(str(P/(name+'_Fluent.png')));print(name,w.size().width(),w.size().height(),flush=True);w.close();app.processEvents()
 else:
  name=next((a for a in sys.argv[1:] if a in APPS),'iArchive');w=Desktop(name);w.show();sys.exit(app.exec())
