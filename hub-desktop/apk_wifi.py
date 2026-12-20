"""Allegro Personal 24.1: pinned release, verified cache and local delivery."""
import hashlib,os,shutil,threading,urllib.request,time,secrets,ipaddress,subprocess,socket
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
NAME='Allegro_Personal_v24.1_WiFi.apk'
DIGEST='91701dcb21219cb63e4ee76e6db7e42f53ae49dd4b229a59534ad309aa0fdbd1'
PARTS=[["1VgksqnlEMU7JW1T8xrHHzUdP9VOluE4G",94371840,"4807fc8a7a41a2907db9086e0da7242f271d080224e0f5d561bfb1b8666ffaef"],["12VaiFWvw99AOiXQXugy8NhMJeD1_xCMd",94371840,"afd709888a8fae166fb1389febc42baf869a2630c0d3dccd01d34737a1c53773"],["1tnLMT8UhMzfKAAaI3ZOcXOFXE911HW8v",94371840,"192319721cbcec25c9f3250d00f824bd6040dc3fdbaa5d8b366fa54bdae40693"],["12FqDEIQtI_BjZgdgGAn-SdkIm7WXp3j2",61625966,"591bbfc4ca83d6d6839fa162362adf2640d602c43bfb5f7e551c1f5ca01ff860"]]
SIZE=sum(i[1] for i in PARTS)
BLOCK=256*1024

def hashfile(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def valid(p,n,h):
 return p.is_file() and p.stat().st_size==n and hashfile(p)==h
def build(folder,notify,stop):
 folder.mkdir(exist_ok=True,parents=True)
 target=folder/NAME
 notify('Проверка готового APK',0)
 if valid(target,SIZE,DIGEST):return target
 def check():
  if stop.is_set():raise InterruptedError('Отменено')
 tmp=folder/(NAME+'.assembling')
 done=0
 pieces=[]
 for j,(id,n,sha) in enumerate(PARTS,1):
  check()
  path=folder/(NAME+'.part'+str(j));pieces.append(path)
  if not valid(path,n,sha):
   url='https://drive.usercontent.google.com/download?id='+id+'&export=download&confirm=t'
   for attempt in range(3):
    check()
    try:
     title='Google Диск   ·   Часть %d из 4'%j
     notify(title,done*80//SIZE)
     req=urllib.request.Request(url,headers={'User-Agent':'Hub-Windows/0.6.5'})
     with urllib.request.urlopen(req,timeout=90) as r,path.open('wb') as f:
      if 'html' in r.headers.get('Content-Type',''):raise ValueError('Google Диск не отдал файл. Проверьте лимит скачиваний.')
      digest=hashlib.sha256()
      while data:=r.read(BLOCK):
       check()
       if f.tell()+len(data)>n:raise ValueError('Размер части превышает ожидаемый')
       f.write(data);digest.update(data)
       notify(title+'   ·   %.1f / %.1f МБ'%(f.tell()/1e6,n/1e6),(done+f.tell())*80//SIZE)
      if f.tell()!=n or digest.hexdigest()!=sha:raise ValueError('Проверка части %d не прошла'%j)
     break
    except (OSError,ValueError):
     check()
     if attempt==2:raise
     stop.wait(2)
  done+=n
 try:
  digest=hashlib.sha256()
  with tmp.open('wb') as out:
   for path in pieces:
    with path.open('rb') as src:
     while data:=src.read(BLOCK):
      check();out.write(data);digest.update(data)
      notify('Сборка APK   ·   Проверка SHA-256',80+out.tell()*20//SIZE)
   if out.tell()!=SIZE or digest.hexdigest()!=DIGEST:raise ValueError('Контрольная сумма APK не совпала')
  tmp.replace(target)
  for path in pieces:path.unlink(missing_ok=True)
  return target
 finally:tmp.unlink(missing_ok=True)

def private(ip):
 try:return any(ipaddress.IPv4Address(ip) in ipaddress.ip_network(n) for n in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12','169.254.0.0/16'))
 except ValueError:return False
def share(ip,path,notify):
 token='/'+secrets.token_urlsafe(20)+'/'+NAME
 lock=threading.Lock()
 finished=threading.Event()
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def setup(self):
   super().setup();self.connection.settimeout(30)
  def do_HEAD(self):self.serve(False)
  def do_GET(self):self.serve(True)
  def serve(self,body):
   if self.path!=token or finished.is_set():self.send_error(404);return
   if not lock.acquire(False):self.send_error(409);return
   try:
    if finished.is_set():self.send_error(410);return
    self.send_response(200)
    self.send_header('Content-Type','application/vnd.android.package-archive')
    self.send_header('Content-Disposition','attachment; filename="'+NAME+'"')
    self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(SIZE));self.end_headers()
    if not body:return
    with path.open('rb') as f:
     while data:=f.read(BLOCK):
      if finished.is_set():return
      self.wfile.write(data);notify('Передача по Wi-Fi',f.tell()*100//SIZE)
     self.wfile.flush()
    finished.set();notify('APK отправлен. Откройте загрузки браузера на телефоне.',100)
   except OSError:
    if not finished.is_set():notify('Связь прервана. Отсканируйте код повторно.',0)
   finally:lock.release()
 server=ThreadingHTTPServer((ip,0),Handler)
 def serve():
  server.timeout=.4;end=time.monotonic()+600
  try:
   while not finished.is_set():
    server.handle_request()
    if time.monotonic()>end and not lock.locked():
     finished.set();notify('Срок ссылки истёк. Создайте новый QR-код.',0)
  finally:server.server_close()
 threading.Thread(target=serve,daemon=True).start()
 return 'http://%s:%d%s'%(ip,server.server_port,token),finished

def wireless():
 exe=shutil.which('adb')
 if not exe:return []
 result=subprocess.run([exe,'devices'],capture_output=True,text=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 devices=[]
 for row in result.stdout.splitlines():
  a=row.split()
  if len(a)==2 and a[1]=='device' and ((':' in a[0] and private(a[0].split(':')[0])) or '_adb-tls-connect._tcp' in a[0]):devices.append(a[0])
 return devices

def push(device,path,notify,stop):
 exe=shutil.which('adb')
 if not exe or device not in wireless():raise ValueError('Сопряжённый телефон ADB отключён')
 remote='/sdcard/Download/Allegro_24.1_'+secrets.token_hex(4)+'.apk'
 def run(*args):
  p=subprocess.Popen([exe,'-s',device,*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  end=time.monotonic()+600
  while True:
   try:data=p.communicate(timeout=.4)[0];break
   except subprocess.TimeoutExpired:
    if stop.is_set() or time.monotonic()>end:
     p.kill();p.communicate();raise InterruptedError('Передача прервана')
  if p.returncode:raise OSError('Ошибка ADB — '+data.decode(errors='replace')[-240:])
  return data.decode(errors='replace')
 notify('Отправка APK в «Загрузки» по Wi-Fi',0)
 run('push',str(path),remote+'.part')
 notify('Проверка APK на телефоне',95)
 if not run('shell','sha256sum',remote+'.part').startswith(DIGEST+' '):raise ValueError('APK на телефоне не прошёл проверку')
 run('shell','mv',remote+'.part',remote)
 return 'Готово. Откройте «Загрузки» → '+remote.split('/')[-1]
