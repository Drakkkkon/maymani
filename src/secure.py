"""Single-use, pinned TLS 1.3 file pickup. No filenames supplied by the network."""
import socket,ssl,hashlib,secrets,tempfile,datetime,time,struct,threading,base64,os,shutil
from pathlib import Path
from features import local
from PyQt5.QtWidgets import *
from PyQt5.QtCore import QSaveFile,QIODevice,QTimer

def identity():
 from cryptography import x509
 from cryptography.hazmat.primitives import hashes,serialization as ser
 from cryptography.hazmat.primitives.asymmetric import ec
 key=ec.generate_private_key(ec.SECP256R1())
 name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'iDevices')])
 now=datetime.datetime.now(datetime.timezone.utc)
 cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
       .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
       .not_valid_after(now+datetime.timedelta(minutes=15)).sign(key,hashes.SHA256()))
 ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_3
 with tempfile.TemporaryDirectory() as d:
  f=Path(d)/'identity.pem'
  f.write_bytes(cert.public_bytes(ser.Encoding.PEM)+key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
  ctx.load_cert_chain(str(f))
 return ctx,cert.fingerprint(hashes.SHA256())

def exact(s,n):
 b=bytearray()
 while len(b)<n:
  part=s.recv(n-len(b))
  if not part:raise EOFError('Соединение прервано')
  b.extend(part)
 return bytes(b)

class Offer:
 def __init__(self,addr,file):
  if not local(addr):raise ValueError('Нужен локальный IPv4')
  self.file=Path(file);self.ctx,pin=identity();self.token=secrets.token_bytes(16)
  self.listener=socket.socket();self.listener.bind((addr,0));self.listener.listen(3);self.listener.settimeout(.4)
  self.code=addr+':'+str(self.listener.getsockname()[1])+':'+base64.urlsafe_b64encode(pin+self.token).decode()
  self.stop=threading.Event()
 def serve(self,progress=lambda done,total:None):
  end=time.monotonic()+300
  with self.listener:
   while not self.stop.is_set() and time.monotonic()<end:
    try:c,(ip,_)=self.listener.accept()
    except socket.timeout:continue
    with c:
     if not local(ip):continue
     c.settimeout(5);accepted=False
     try:
      with self.ctx.wrap_socket(c,server_side=True) as s:
       if not secrets.compare_digest(exact(s,16),self.token) or self.stop.is_set():continue
       accepted=True;s.settimeout(30)
       with self.file.open('rb') as f:
        left=os.fstat(f.fileno()).st_size;total=left;s.sendall(struct.pack('!Q',left));h=hashlib.sha256();progress(0,total)
        while left:
         if self.stop.is_set():return 'Отменено'
         data=f.read(min(left,262144))
         if not data:raise EOFError('Файл изменился')
         s.sendall(data);h.update(data);left-=len(data);progress(total-left,total)
        s.sendall(h.digest())
        if exact(s,2)!=b'OK':raise IOError('Нет подтверждения')
        return 'Получатель подтвердил сохранение • '+h.hexdigest()
     except (OSError,EOFError):
      if accepted:raise
  return 'Приглашение закрыто'

def receive(code,file,progress=lambda done,total:None,stop=None):
 def check():
  if stop is not None and stop.is_set():raise InterruptedError('Получение отменено')
 check()
 ip,port,key=code.strip().split(':');key=base64.urlsafe_b64decode(key)
 if not local(ip) or len(key)!=48 or not 1024<=int(port)<=65535:raise ValueError('Неверное приглашение')
 path=Path(file)
 if path.exists():raise FileExistsError('Выбери новое имя')
 ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.minimum_version=ssl.TLSVersion.TLSv1_3
 # Trust the certificate fingerprint from the separate invitation channel.
 ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
 with socket.create_connection((ip,int(port)),timeout=10) as c,ctx.wrap_socket(c) as s:
  if not secrets.compare_digest(hashlib.sha256(s.getpeercert(True)).digest(),key[:32]):raise ValueError('Сертификат не совпал')
  s.settimeout(30);s.sendall(key[32:]);left=struct.unpack('!Q',exact(s,8))[0]
  if left>shutil.disk_usage(path.parent).free-64*1024**2:raise IOError('Не хватает места')
  total=left;progress(0,total);h=hashlib.sha256()
  with tempfile.TemporaryDirectory(dir=path.parent) as d:
   temp=Path(d)/'incoming'
   with temp.open('xb') as f:
    while left:
     check();b=exact(s,min(left,262144));f.write(b);h.update(b);left-=len(b);progress(total-left,total)
   if not secrets.compare_digest(h.digest(),exact(s,32)):raise IOError('Контрольная сумма не совпала')
   check()
   if os.name=='nt':os.rename(temp,path)
   else:os.link(temp,path)
  s.sendall(b'OK');return 'Сохранено • '+str(path)+' • '+h.hexdigest()

def meter(dlg,box):
 state=[(0,None)]
 bar=QProgressBar();bar.setRange(0,0);box.addWidget(bar)
 label=QLabel('Ожидание соединения…');box.addWidget(label)
 def progress(done,total):state[0]=(done,total)
 def update():
  done,total=state[0]
  if total is None:return
  bar.setRange(0,1000);bar.setValue(int(1000*done/max(1,total)) if total else 1000)
  label.setText(f'{done/1048576:.2f} / {total/1048576:.2f} МиБ')
 timer=QTimer(dlg);timer.timeout.connect(update);timer.start(100)
 return progress

def share(w,log):
 if getattr(w,'busy',False):return
 file=QFileDialog.getOpenFileName(w,'Отправить один файл')[0]
 if not file:return
 ips=sorted({x[4][0] for x in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET) if local(x[4][0])})
 ip,ok=QInputDialog.getItem(w,'iDevices','IPv4 этого компьютера в домашней сети',ips,0,True)
 if not ok:return
 offer=Offer(ip.strip(),file)
 dlg=QDialog(w);dlg.setWindowTitle('Передача TLS 1.3');box=QVBoxLayout(dlg)
 box.addWidget(QLabel('Один файл • '+Path(file).name+'\nПередай код лично или через защищённый чат.\nКто получит код, сможет скачать файл. Срок ожидания 5 минут.'))
 code=QLineEdit(offer.code);code.setReadOnly(True);code.setMinimumWidth(730);box.addWidget(code)
 w.btn('Скопировать код',lambda:QApplication.clipboard().setText(offer.code),box)
 progress=meter(dlg,box)
 w.btn('Остановить',dlg.reject,box);dlg.finished.connect(lambda *_:offer.stop.set())
 def run():
  try:return offer.serve(progress)
  except Exception as e:return 'Передача прервана • '+str(e)
 def done(result):
  dlg.accept();log.appendPlainText(result)
  if QApplication.clipboard().text()==offer.code:QApplication.clipboard().clear()
 w.job(run,done);dlg.exec()

def pickup(w,log):
 if getattr(w,'busy',False):return
 code,ok=QInputDialog.getText(w,'Получение TLS 1.3','Код от доверенного отправителя')
 if ok and code:
  f=QFileDialog.getSaveFileName(w,'Новое имя с расширением файла')[0]
  if not f:return
  stop=threading.Event();dlg=QDialog(w);dlg.setWindowTitle('Получение файла')
  box=QVBoxLayout(dlg);box.addWidget(QLabel(Path(f).name));progress=meter(dlg,box)
  w.btn('Отменить',dlg.reject,box);dlg.finished.connect(lambda *_:stop.set())
  def run():
   try:return receive(code,f,progress,stop)
   except Exception as e:return 'Получение прервано • '+str(e)
  def done(result):dlg.accept();log.appendPlainText(result)
  w.job(run,done);dlg.exec()
