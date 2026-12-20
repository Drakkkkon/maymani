import os,sys,time,tempfile,threading,http.server,json
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'suite'))
from work import *
from PyQt5.QtTest import QTest
from PIL import Image
app=QApplication([]);app.setStyle('Fusion');QSettings.setDefaultFormat(QSettings.IniFormat)
with tempfile.TemporaryDirectory() as d:
 os.environ['LOCALAPPDATA']=d
 QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,d)
 tmp=Path(d);home=tmp/'FluentData'
 def capture(w,n,s):
  app.processEvents();QTest.qWait(150);assert w.grab().save(str(root/'previews'/f'{n}-{s}.png'))
 def openw(n):
  w=Window(n);w.resize(1280,760);w.show();app.processEvents();return w
 def click(w,t):next(b for b in w.findChildren(QPushButton) if b.text()==t).click()
 def wait(w):
  end=time.monotonic()+8
  while getattr(w,'busy',False) and time.monotonic()<end:QTest.qWait(70)
  assert not getattr(w,'busy',False)
 def dlgshot(w,n):
  dlg=app.activeModalWidget()
  if dlg:
   capture(dlg,n,'2');dlg.reject()
 for n in ['iArchive','iDevices','iMaterial','iDirector','iCouncil','iTester','iEpoch']:
  w=openw(n);capture(w,n,'1');w.close()
 # Indexed documents, real database and actual selected result.
 from engines import index,batch
 folder=tmp/'Документы';folder.mkdir();(folder/'План.txt').write_text('Проект материалов\nАрхив тестовых документов\nПроверка поиска и индекса.',encoding='utf8');(folder/'Заметки.md').write_text('План на неделю',encoding='utf8')
 index(home/'iArchive'/'files.sqlite',str(folder));w=openw('iArchive')
 w.findChildren(QListWidget)[0].setCurrentRow(0);capture(w,'iArchive','2');w.close()
 # Real transfer invitation dialog, cancel without disclosing a live invitation.
 import secure
 f=tmp/'demo.txt';f.write_text('Тест передачи')
 w=openw('iDevices')
 with patch.object(QFileDialog,'getOpenFileName',return_value=(str(f),'')),patch.object(QInputDialog,'getItem',return_value=('127.0.0.1',True)),patch.object(secure,'local',lambda x:True):
  def shot():
   dlg=app.activeModalWidget()
   if dlg:
    # The invitation is sensitive until cancelled; do not display its code in the deliverable.
    for e in dlg.findChildren(QLineEdit):e.setEchoMode(QLineEdit.Password)
    capture(dlg,'iDevices','2');dlg.reject()
  QTimer.singleShot(250,shot);click(w,'Отправить по TLS');wait(w)
 w.close()
 # Actual material generation from the demo photo, then choose the calculated normal map.
 w=openw('iMaterial')
 with patch.object(QFileDialog,'getOpenFileName',return_value=(str(root/'suite'/'tex0.png'),'')):click(w,'Открыть фото')
 wait(w)
 q=next(l for l in w.findChildren(QListWidget) if l.count() and l.item(0).text()=='BaseColor')
 q.setCurrentRow(next(i for i in range(q.count()) if q.item(i).text()=='Normal'));capture(w,'iMaterial','2');w.close()
 # Real storyboard with duration labels and notes.
 story=[[str(root/'suite'/f'film{i}.jpg'),f'Тестовый кадр {i+1}. Камера неподвижна.',3+i] for i in range(3)]
 (home/'iDirector'/'story.json').write_text(json.dumps(story,ensure_ascii=False),'utf8');w=openw('iDirector');capture(w,'iDirector','2');w.close()
 # Actual local test server deliberately rejects one model: report demonstrates partial success.
 class Handler(http.server.BaseHTTPRequestHandler):
  def do_POST(self):
   x=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
   if x['model']=='test-offline':self.send_response(503);self.end_headers();return
   self.send_response(200);self.end_headers();self.wfile.write(json.dumps({'message':{'content':'Тестовый ответ локального сервера.'}},ensure_ascii=False).encode())
  def log_message(self,*a):pass
 with http.server.HTTPServer(('127.0.0.1',0),Handler) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  w=openw('iCouncil');edits=w.findChildren(QLineEdit);edits[0].setText('test-ready, test-offline');w.findChildren(QSpinBox)[0].setValue(server.server_port)
  next(x for x in w.findChildren(QPlainTextEdit) if not x.isReadOnly()).setPlainText('Проверка частичного отказа (тестовый сервер)')
  click(w,'Обсудить');wait(w);capture(w,'iCouncil','2');w.close();server.shutdown()
 # Report history shows actual comparison of sample images.
 p=tmp/'reference.png';q=tmp/'actual.png';Image.new('RGB',(32,32),'blue').save(p);Image.new('RGB',(32,32),'red').save(q)
 (home/'iTester'/'cases.json').write_text(json.dumps([[str(p),str(q),8]]),'utf8')
 (home/'iTester'/'report-demo.json').write_text(json.dumps(batch([[str(p),str(q),8]]),ensure_ascii=False),'utf8')
 w=openw('iTester');QTimer.singleShot(200,lambda:dlgshot(w,'iTester'));click(w,'История прогонов');w.close()
 # No 0.11 changes in Epoch; second view documents existing map not a new feature.
 w=openw('iEpoch');sl=w.findChildren(QSlider)[0];sl.setValue(1889);capture(w,'iEpoch','2');w.close()
print('Suite capture complete')
