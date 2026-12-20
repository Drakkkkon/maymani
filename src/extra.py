from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from engines import atomic_json
from features import automation
from pathlib import Path
import json,time,tempfile,os

def run_steps(steps,action=automation,wait=0,stop=None):
 report=[]
 for title,button,click in steps:
  try:
   deadline=time.monotonic()+wait
   while wait:
    if stop and stop.is_set():break
    try:
     result=action(title,button,False);break
    except RuntimeError:
     if time.monotonic()>=deadline:raise
     time.sleep(.35)
   if stop and stop.is_set():
    report.append([title,button,'Остановлено']);break
   if not wait or click:result=action(title,button,click)
   report.append([title,button,result])
  except Exception as e:
   report.append([title,button,'Ошибка • '+str(e)]);break
  if click:time.sleep(.5)
 return report

def sequence(w):
 path=w.home/'steps.json'
 steps=json.loads(path.read_text('utf8')) if path.exists() else []
 dlg=QDialog(w);dlg.setWindowTitle('Сценарий Windows • UI Automation');dlg.resize(670,510)
 box=QVBoxLayout(dlg);items=QListWidget();box.addWidget(items)
 a=QLineEdit();b=QLineEdit();a.setPlaceholderText('Точный заголовок тестового окна');b.setPlaceholderText('Имя кнопки')
 box.addWidget(a);box.addWidget(b);mode=QComboBox();mode.addItems(['Проверить наличие','Нажать']);box.addWidget(mode)
 bar=QHBoxLayout();box.addLayout(bar)
 def refresh():
  items.clear()
  for i,(x,y,z) in enumerate(steps):items.addItem(f'{i+1}. {x}  →  {mode.itemText(int(z))}  «{y}»')
 def change(add):
  if add:
   if not a.text().strip() or not b.text().strip():raise ValueError('Заполни оба поля')
   steps.append([a.text().strip(),b.text().strip(),bool(mode.currentIndex())])
  elif items.currentRow()>=0:steps.pop(items.currentRow())
  atomic_json(path,steps);refresh()
 wait=QSpinBox();wait.setRange(0,60);wait.setPrefix('Ожидание кнопки до ');wait.setSuffix(' с');wait.setValue(5);box.addWidget(wait)
 def move(delta):
  i=items.currentRow();j=i+delta
  if i>=0 and 0<=j<len(steps):
   steps.insert(j,steps.pop(i));atomic_json(path,steps);refresh();items.setCurrentRow(j)
 w.btn('↑',lambda:move(-1),bar);w.btn('↓',lambda:move(1),bar)
 def run():
  if getattr(w,'busy',False):raise ValueError('Дождись завершения текущей операции')
  if not steps:return
  summary='\n'.join(items.item(i).text() for i in range(items.count()))
  if QMessageBox.question(dlg,'Выполнить показанные шаги?',summary,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  import threading
  stop=threading.Event();seconds=wait.value()
  progress=QProgressDialog('Выполняю сценарий…','Остановить после текущей операции',0,0,w)
  progress.setWindowModality(Qt.WindowModal);progress.canceled.connect(stop.set);progress.show()
  def done(report):
   progress.close()
   f=w.home/f'run-{time.time_ns()}.json';atomic_json(f,report)
   QMessageBox.information(w,'Выполнение остановлено' if report[-1][2].startswith(('Ошибка','Остановлено')) else 'Готово','\n'.join(' • '.join(r) for r in report)+'\n'+str(f))
  dlg.accept();w.job(lambda:run_steps(steps,wait=seconds,stop=stop),done)
 refresh();w.btn('Добавить',lambda:change(True),bar);w.btn('Удалить шаг',lambda:change(False),bar);w.btn('Запустить…',run,bar,True);dlg.exec()

def storyboard(rows,path):
 if not rows:raise ValueError('Добавь кадры')
 from html import escape
 doc=QTextDocument();doc.setDefaultFont(QFont('Sans',11));doc.setPageSize(QSizeF(550,760))
 html=['<h1>Раскадровка</h1>'];elapsed=0
 for i,(file,n,d) in enumerate(rows):
  img=QImage(file)
  if img.isNull():raise ValueError('Кадр недоступен '+file)
  img=img.scaled(440,245,Qt.KeepAspectRatio,Qt.SmoothTransformation)
  url='frame:'+str(i);doc.addResource(QTextDocument.ImageResource,QUrl(url),img)
  html.append(('<div style="page-break-before:always">' if i else '<div>')+f'<h2>Кадр {i+1} · {elapsed//60:02}:{elapsed%60:02} · {d} с</h2><img src="{url}"><p>'+escape(n).replace('\n','<br>')+'</p></div>');elapsed+=d
 doc.setHtml(''.join(html))
 with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as f:tmp=Path(f.name)
 try:
  writer=QPdfWriter(str(tmp));writer.setResolution(72);doc.print_(writer);del writer
  if tmp.stat().st_size<500:raise IOError('Ошибка экспорта PDF')
  tmp.replace(path)
 finally:tmp.unlink(missing_ok=True)
