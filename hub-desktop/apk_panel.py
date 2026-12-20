import os,threading,io
from pathlib import Path
from PyQt5.QtCore import *
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtNetwork import QNetworkInterface
from store import h,v,label,button,frame
import apk_wifi as apk
import segno
guard=threading.Lock()
class Delivery(QDialog):
 progress=pyqtSignal(str,int)
 ready=pyqtSignal(str)
 failed=pyqtSignal(str)
 def __init__(self,parent):
  super().__init__(parent);self.setWindowTitle('Hub  ·  Allegro Personal 24.1');self.setFixedWidth(620)
  self.stop=threading.Event();self.serving=None;self.active=False;self.path=None
  self.folder=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'Hub'/'APK'
  l=QVBoxLayout(self);l.setContentsMargins(24,22,24,22);l.setSpacing(14)
  art=QLabel();art.setPixmap(QPixmap(str(Path(__file__).parent/'icons/allegro.png')).scaled(68,68,Qt.KeepAspectRatio,Qt.SmoothTransformation))
  l.addLayout(h(art,(v(label('Allegro Personal 24.1','section'),label('Android ARM64   ·   329 МиБ   ·   4 части','muted')),1)))
  self.target=QComboBox();self.target.setMinimumWidth(282)
  self.scan=button('Обновить',self.targets)
  self.tip=label('','muted',True)
  self.target.currentIndexChanged.connect(self.changed)
  l.addWidget(frame(label('Куда отправить','app'),h((self.target,1),self.scan),self.tip))
  self.note=label('Hub скачает части с Google Диска, проверит их и соберёт APK.','body',True)
  self.bar=QProgressBar();self.bar.setRange(0,100);self.bar.setValue(0)
  self.bar.setStyleSheet('QProgressBar{border:0;border-radius:6px;background:rgba(115,141,178,0.2);text-align:center;height:18px} QProgressBar::chunk{background:#448beb;border-radius:6px}')
  self.qr=QLabel();self.qr.setAlignment(Qt.AlignCenter);self.qr.hide()
  l.addWidget(self.note);l.addWidget(self.bar);l.addWidget(self.qr)
  self.showfile=button('Открыть папку',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))))
  self.showfile.hide()
  self.cancel=button('Закрыть',self.reject)
  self.go=button('Скачать и отправить',self.start,'primary')
  l.addLayout(h(self.showfile,None,self.cancel,self.go))
  self.progress.connect(self.report);self.ready.connect(self.complete);self.failed.connect(self.error)
  self.targets()
 def targets(self):
  self.target.clear()
  for i in QNetworkInterface.allInterfaces():
   if not i.flags() & QNetworkInterface.IsUp:continue
   for entry in i.addressEntries():
    ip=entry.ip().toString()
    if apk.private(ip):self.target.addItem('QR   ·   '+i.humanReadableName()+'   '+ip,('qr',ip))
  self.target.addItem('Только собрать на компьютере',('pc',''))
  if apk.shutil.which('adb'):
   def poll():
    try:
     for serial in apk.wireless():self.found.emit(serial)
    except Exception:pass
   try:self.found.disconnect()
   except TypeError:pass
   self.found.connect(self.add_device)
   threading.Thread(target=poll,daemon=True).start()
  self.changed()
 found=pyqtSignal(str)
 def add_device(self,serial):
  if not self.active and self.target.findText('ADB   ·   '+serial)<0:self.target.addItem('ADB   ·   '+serial,('adb',serial))
 def changed(self):
  if not self.target.currentData():return
  self.endshare()
  mode,_=self.target.currentData()
  self.tip.setText({'qr':'Выберите сеть ноутбука. После сборки отсканируйте QR-код камерой телефона в той же сети. Используйте домашнюю сеть.','pc':'Файл останется в папке Hub. Для отправки подключитесь к Wi-Fi и обновите список. Для прямой отправки доступен уже сопряжённый беспроводной ADB из PATH.','adb':'Hub передаст APK прямо в папку Download на выбранном телефоне и сверит контрольную сумму.'}[mode])
  self.go.setText('Собрать APK' if mode=='pc' else 'Собрать и отправить')
  if self.path:self.note.setText('APK готов. Выберите способ передачи.')
 def report(self,msg,n):
  self.note.setText(msg);self.bar.setValue(n)
  if self.serving and self.serving.is_set():self.qr.hide();self.go.setEnabled(True);self.go.setText('Новый QR-код')
 def busy(self,b):
  self.active=b
  for x in (self.scan,self.target,self.go):x.setEnabled(not b)
  self.cancel.setText('Отменить' if b else 'Закрыть')
 def endshare(self):
  if self.serving:self.serving.set()
  self.serving=None;self.qr.hide();self.go.setEnabled(not self.active)
 def reject(self):
  if self.active:
   self.stop.set();self.note.setText('Отмена…');return
  self.endshare();super().reject()
 def start(self):
  if self.active:return
  self.endshare();self.busy(True);self.stop.clear()
  mode,addr=self.target.currentData()
  def work():
   try:
    if not guard.acquire(False):raise RuntimeError('Сборка уже запущена')
    try:
     self.path=apk.build(self.folder,self.progress.emit,self.stop)
     if self.stop.is_set():raise InterruptedError('Отменено')
     msg=apk.push(addr,self.path,self.progress.emit,self.stop) if mode=='adb' else ''
    finally:guard.release()
    self.ready.emit(msg)
   except Exception as e:self.failed.emit(str(e))
  threading.Thread(target=work,daemon=True).start()
 def error(self,s):
  self.endshare();self.busy(False);self.note.setText(s);self.showfile.setVisible(bool(self.path))
 def complete(self,msg):
  self.busy(False);self.showfile.show()
  mode,addr=self.target.currentData()
  if mode!='qr':self.report(msg or 'APK собран. SHA-256 совпадает.',100);return
  try:
   url,self.serving=apk.share(addr,self.path,self.progress.emit)
   out=io.BytesIO();segno.make_qr(url,error='m').save(out,kind='png',scale=4,border=4)
   pm=QPixmap()
   if not pm.loadFromData(out.getvalue()):raise ValueError('Не удалось вывести QR-код')
   self.qr.setPixmap(pm);self.qr.show();self.go.setEnabled(False)
   self.report('APK проверен. Отсканируйте код и откройте ссылку. Она действует 10 минут для одной загрузки. Оставьте окно открытым.',100)
  except Exception as e:self.error(str(e))

def open_apk(parent):
 dlg=Delivery(parent);dlg.exec_();dlg.endshare();dlg.deleteLater()
