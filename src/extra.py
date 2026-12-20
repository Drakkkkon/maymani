from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from engines import atomic_json
from features import automation
from pathlib import Path
import json,time,tempfile,os

def run_steps(steps,action=automation):
 report=[]
 for title,button,click in steps:
  try:report.append([title,button,action(title,button,click)])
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
 def run():
  if not steps:return
  summary='\n'.join(items.item(i).text() for i in range(items.count()))
  if QMessageBox.question(dlg,'Выполнить показанные шаги?',summary,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  def done(report):
   f=w.home/f'run-{time.time_ns()}.json';atomic_json(f,report)
   QMessageBox.information(w,'Выполнение остановлено' if report[-1][2].startswith('Ошибка') else 'Готово','\n'.join(' • '.join(r) for r in report)+'\n'+str(f))
  dlg.accept();w.job(lambda:run_steps(steps),done)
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
