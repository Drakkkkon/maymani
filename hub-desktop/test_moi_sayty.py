"""Испытания раздела 13: установка, обновление, обрыв, повреждение, несовместимость, откат, офлайн, подпись, ярлыки."""
import hashlib,http.server,io,json,os,random,shutil,sys,tempfile,threading,unittest,urllib.request,zipfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization as ser
import channel,installer,library,links,winfo
KEY=Ed25519PrivateKey.generate();PUB=KEY.public_key().public_bytes(ser.Encoding.Raw,ser.PublicFormat.Raw).hex()
PE=Path(sys.executable).read_bytes() if os.name=='nt' else b'MZ'+bytes(126) # Windows заглядывает внутрь файла, для которого делает ярлык
H=lambda b:hashlib.sha256(b).hexdigest()
def pack(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for n,d in files.items():z.writestr(n,d)
 return b.getvalue()
class Web:
 """Настоящий HTTP-сервер на этом компьютере: умеет докачку, обрыв и подмену."""
 def __init__(self):
  self.files={};self.cut={};self.log=[];S=self
  class R(http.server.BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_GET(self):
    S.log.append((self.path,self.headers.get('Range')));b=S.files.get(self.path)
    if b is None:self.send_error(404);return
    tag='"'+H(b)[:16]+'"'
    if self.headers.get('If-None-Match')==tag:self.send_response(304);self.end_headers();return
    at=int((self.headers.get('Range') or 'bytes=0-')[6:-1]);self.send_response(206 if at else 200);self.send_header('Content-Length',str(len(b)-at));self.send_header('ETag',tag);self.end_headers();n=S.cut.get(self.path)
    if n:
     k=n.pop(0)
     if not n:S.cut.pop(self.path)
     if k is not None:self.wfile.write(b[at:at+k]);self.wfile.flush();self.connection.close();return
    self.wfile.write(b[at:])
  self.http=http.server.ThreadingHTTPServer(('127.0.0.1',0),R);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.base='http://127.0.0.1:%d'%self.http.server_port
 def open(self,req,timeout=None):
  u='/'+req.full_url.split('/',3)[3];return urllib.request.urlopen(urllib.request.Request(self.base+u,headers=dict(req.header_items())),timeout=5)
 def close(self):self.http.shutdown();self.http.server_close()
U='https://github.com/Drakkkkon/t/raw/archives/'
class Case(unittest.TestCase):
 def setUp(self):
  self.t=Path(tempfile.mkdtemp());self.addCleanup(shutil.rmtree,self.t,True);self.home=self.t/'Hub';self.desk=self.t/'Стол';self.desk.mkdir();self.web=Web();self.addCleanup(self.web.close)
  self.ins=installer.Installer(self.home,self.desk,self.t/'Programs',opener=self.web,wait=lambda s:None);self.chan=channel.Channel(self.home,U+'current.json',[PUB],self.web);self.serial=1
 def app(self,v,extra=None,i='klik',big=0):
  exe=PE+('%s %s'%(i,v)).encode()+random.Random(v).randbytes(big);b=pack({'Klik/Klik.exe':exe,'Klik/data/levels.txt':('levels '+v).encode(),'Klik/data/options.ini':b'sound=1',**(extra or {})});f='Klik_%s.zip'%v;self.web.files['/Drakkkkon/t/raw/archives/'+f]=b
  return dict(type='portable',version=v,url=U+f,file=f,size=len(b),sha256=H(b),exe='Klik/Klik.exe',exe_sha256=H(exe),unpacked=len(b),os=17763,arch='x64',notes=['Что нового'],known={H(exe):v})
 def publish(self,*apps,serial=None):
  self.serial=serial or self.serial+1;d=dict(format=1,serial=self.serial,apps=[dict(id=i,name=i.title(),kind='app',about='о программе',**x) for i,x in apps]);self.web.files['/Drakkkkon/t/raw/archives/current.json']=channel.seal(d,KEY);return d
 def lib(self,build=26300,arch='x64'):
  l=library.Library(self.home,self.chan,self.ins,build,arch);return l
class Pointer(Case):
 def test_signed_and_fresh(self):
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.assertTrue(self.chan.refresh());self.assertFalse(self.chan.refresh());self.assertEqual(self.chan.data['serial'],2)
 def test_foreign_key_and_changed_text(self):
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.chan.refresh();good=self.chan.file().read_bytes();e=json.loads(good);p='/Drakkkkon/t/raw/archives/current.json'
  self.web.files[p]=json.dumps({**e,'payload':e['payload'].replace('1.0.0','9.0.0')}).encode();self.assertRaises(channel.Refused,self.chan.refresh)
  other=Ed25519PrivateKey.generate();self.web.files[p]=channel.seal(json.loads(e['payload']),other);self.assertRaises(channel.Refused,self.chan.refresh);self.assertEqual(self.chan.file().read_bytes(),good)
 def test_older_pointer_refused(self):
  self.publish(('klik',{'windows':self.app('2.0.0')}),serial=9);self.chan.refresh();self.publish(('klik',{'windows':self.app('1.0.0')}),serial=5);self.assertRaises(channel.Refused,self.chan.refresh);self.assertEqual(channel.Channel(self.home,trusted=[PUB]).load()['serial'],9)
 def test_broken_download_keeps_old(self):
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.chan.refresh();p='/Drakkkkon/t/raw/archives/current.json';self.publish(('klik',{'windows':self.app('2.0.0')}));self.web.cut[p]=[40]
  with self.assertRaises(Exception):self.chan.refresh()
  self.assertEqual(channel.Channel(self.home,trusted=[PUB]).load()['serial'],2);self.assertFalse(list(self.home.glob('*.tmp')))
 def test_one_card_per_program(self):
  w=self.app('1.0.0');self.assertRaises(channel.Refused,channel.checked,dict(format=1,serial=1,apps=[dict(id='a',name='A',windows=w),dict(id='a',name='B')]))
 def test_dangerous_records(self):
  w=self.app('1.0.0')
  for bad in (dict(url='https://evil.example/a.zip'),dict(url='http://github.com/Drakkkkon/a.zip'),dict(exe='../../x.exe'),dict(sha256='00'),dict(type='setup',silent=['/S','&calc']),dict(file='a/b.zip')):
   with self.subTest(bad):self.assertRaises(ValueError,channel.checked,dict(format=1,serial=1,apps=[dict(id='a',name='A',windows={**w,**bad})]))
 def test_shipped_pointer(self):
  p=Path(channel.__file__).with_name('current.json')
  if not p.is_file():self.skipTest('указатель ещё не собран')
  d=channel.opened(p.read_bytes());ids=[x['id'] for a in d['apps'] for x in [a,*a.get('members',[])]];self.assertEqual(len(ids),len(set(ids)))
  for a in d['apps']:self.assertFalse(winfo.trial(a['name']),a['name']);self.assertNotRegex(a['name'],r'\d+\.\d+')
class Life(Case):
 def ready(self,*v,**k):
  w=self.app(*v,**k);self.publish(('klik',{'windows':w}));self.chan.refresh();return self.lib()
 def test_install_update_keeps_everything(self):
  l=self.ready('1.0.0');c=l.app('klik');self.assertIsNone(c['exe']);self.assertEqual(l.updates(),[]);exe=l.obtain(c);self.assertTrue(exe.is_file());self.assertEqual(l.app('klik')['version'],'1.0.0');self.assertEqual(l.updates(),[])
  d=exe.parent/'data';(d/'save.dat').write_bytes(b'mine');(d/'options.ini').write_text('sound=0')
  l=self.ready('1.1.0');self.assertEqual([c['id'] for c in l.updates()],['klik']);new=l.obtain(l.app('klik'));self.assertEqual(new,exe);self.assertEqual((d/'save.dat').read_bytes(),b'mine');self.assertEqual((d/'options.ini').read_text(),'sound=0');self.assertEqual((d/'levels.txt').read_text(),'levels 1.1.0')
  self.assertEqual(l.updates(),[]);self.assertEqual(len([c for c in l.cards() if c['id']=='klik']),1);self.assertEqual(sorted(p.name for p in self.ins.folder('klik').iterdir()),['current','previous','state.json'])
 def test_rollback_and_declined(self):
  l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));l=self.ready('1.1.0');l.obtain(l.app('klik'));(exe.parent/'data/save.dat').write_bytes(b'later');c=l.app('klik');self.assertTrue(l.can_back(c));l.back(c)
  c=l.app('klik');self.assertEqual(c['version'],'1.0.0');self.assertEqual((exe.parent/'data/save.dat').read_bytes(),b'later');self.assertEqual(l.updates(),[],'от этой версии отказались');l=self.ready('1.2.0');self.assertEqual(len(l.updates()),1);l.obtain(l.app('klik'));self.assertEqual(l.app('klik')['version'],'1.2.0')
 def test_refusing_changes_nothing(self):
  l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));b=exe.read_bytes();l=self.ready('1.1.0');self.assertRaises(InterruptedError,l.obtain,l.app('klik'),cancel=lambda:True);self.assertEqual(exe.read_bytes(),b);self.assertEqual(l.app('klik')['version'],'1.0.0');self.assertEqual(len(self.lib().updates()),1)
 def test_connection_breaks_and_resumes(self):
  l=self.ready('1.0.0',big=900000);p='/Drakkkkon/t/raw/archives/Klik_1.0.0.zip';self.web.cut[p]=[300000,200000];l.obtain(l.app('klik'));R=[r for n,r in self.web.log if n==p];self.assertEqual(len(R),3);self.assertIsNone(R[0]);self.assertEqual(R[1],'bytes=300000-');self.assertEqual(R[2],'bytes=500000-')
 def test_connection_lost_for_good(self):
  l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));b=exe.read_bytes();l=self.ready('1.1.0',big=600000);p='/Drakkkkon/t/raw/archives/Klik_1.1.0.zip';self.web.cut[p]=[100000,0,0,0]
  with self.assertRaisesRegex(installer.Failed,'Связь прервалась'):l.obtain(l.app('klik'))
  self.assertEqual(exe.read_bytes(),b);l.obtain(l.app('klik'));self.assertEqual([r for n,r in self.web.log if n==p][-1],'bytes=100000-');self.assertEqual(l.app('klik')['version'],'1.1.0')
 def test_damaged_and_replaced_package(self):
  l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));b=exe.read_bytes();l=self.ready('1.1.0');p='/Drakkkkon/t/raw/archives/Klik_1.1.0.zip';good=self.web.files[p]
  for bad in (good[:-1]+bytes([good[-1]^1]),good+b'more',good[:-20]):
   self.web.files[p]=bad
   with self.assertRaises(installer.Failed):l.obtain(l.app('klik'))
   self.assertEqual(exe.read_bytes(),b);self.assertEqual(l.app('klik')['version'],'1.0.0')
  self.assertFalse(list(self.home.rglob('new-*')))
 def test_incompatible(self):
  w={**self.app('1.0.0'),'os':99999};self.publish(('klik',{'windows':w}),('polka',{'site':'https://drakkkkon.github.io/p/'}));self.chan.refresh();l=self.lib();self.assertEqual([c['id'] for c in l.cards()],['polka']);self.assertRaises(ValueError,l.obtain,dict(app=dict(id='klik',windows=w),exe=None,pack='klik',name='',about=''));self.assertFalse((self.home/'Downloads').exists())
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.chan.refresh();self.assertEqual(self.lib(arch='x86').cards(),[]);self.assertEqual(len(self.lib(arch='arm64').cards()),1)
 def test_zip_slip(self):
  w=self.app('1.0.0',{'../../evil.exe':b'MZ'});self.publish(('klik',{'windows':w}));self.chan.refresh();l=self.lib()
  with self.assertRaises(installer.Failed):l.obtain(l.app('klik'))
  self.assertFalse(list(self.t.rglob('evil.exe')))
 def test_power_lost_at_every_step(self):
  """Питание пропадает перед каждой заменой папки: после запуска всегда стоит целая рабочая версия."""
  real=os.rename
  for update in (1,2):
   for step in range(4):
    with self.subTest(update=update,step=step):
     shutil.rmtree(self.home,True);self.chan.data=None;l=self.ready('1.0.0');exe=l.obtain(l.app('klik'))
     if update==2:l=self.ready('1.1.0');l.obtain(l.app('klik'))
     want=l.app('klik')['version'];l=self.ready('1.2.0');n=[0];rec=self.ins.recover
     def cut(a,b):
      if n[0]>=step:raise SystemExit
      n[0]+=1;real(a,b)
     self.ins.recover=lambda i:False if n[0] else rec(i);installer.os.rename=cut
     try:
      try:l.obtain(l.app('klik'));gone=False
      except SystemExit:gone=True
     finally:installer.os.rename=real;del self.ins.recover
     self.ins.recover_all();v=self.lib().app('klik')['version'];self.assertEqual(v,want if gone else '1.2.0');self.assertTrue(exe.is_file());self.assertFalse([p for p in self.ins.folder('klik').iterdir() if p.name.startswith(('new-','old-'))])
     if gone:l=self.lib();l.obtain(l.app('klik'));self.assertEqual(l.app('klik')['version'],'1.2.0')
 def test_power_lost_in_rollback(self):
  real=os.rename
  for step in range(3):
   with self.subTest(step):
    shutil.rmtree(self.home,True);self.chan.data=None;l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));l=self.ready('1.1.0');l.obtain(l.app('klik'));n=[0]
    def cut(a,b):
     if n[0]>=step:raise SystemExit
     n[0]+=1;real(a,b)
    installer.os.rename=cut
    try:self.assertRaises(SystemExit,l.back,l.app('klik'))
    finally:installer.os.rename=real
    self.ins.recover_all();c=self.lib().app('klik');self.assertEqual(c['version'],'1.1.0');self.assertTrue(self.ins.can_rollback('klik'));self.assertTrue((self.ins.folder('klik')/'previous').is_dir())
 def test_open_program_is_not_touched(self):
  l=self.ready('1.0.0');exe=l.obtain(l.app('klik'));l=self.ready('1.1.0');old=winfo.running;winfo.running=lambda f:['Klik.exe']
  try:self.assertRaises(installer.Busy,l.obtain,l.app('klik'))
  finally:winfo.running=old
  self.assertEqual(l.app('klik')['version'],'1.0.0');self.assertTrue(exe.is_file())
 def test_offline(self):
  l=self.ready('1.0.0');l.obtain(l.app('klik'));self.web.close()
  with self.assertRaises(OSError):self.chan.refresh()
  c=channel.Channel(self.home,U+'current.json',[PUB],self.web);l=library.Library(self.home,c,self.ins,26300,'x64');self.assertTrue(l.app('klik')['exe'].is_file());self.assertEqual(l.app('klik')['version'],'1.0.0')
 def test_two_devices_agree(self):
  l=self.ready('1.0.0');l.obtain(l.app('klik'));other=Path(tempfile.mkdtemp());self.addCleanup(shutil.rmtree,other,True);c=channel.Channel(other,U+'current.json',[PUB],self.web);c.refresh();self.ready('1.1.0');c.refresh();self.assertEqual(c.data,self.chan.data)
 def test_adopts_old_copy_without_deleting_it(self):
  l=self.ready('1.0.0');b=(l.obtain(l.app('klik'))).read_bytes();shutil.rmtree(self.home);old=self.t/'Downloads/Klik_Windows_v1.0.0/Klik/Klik.exe';old.parent.mkdir(parents=True);old.write_bytes(b);self.home.mkdir();(self.home/'hub.json').write_text(json.dumps({'dark':True,'installed':{'klik':dict(mode='exe',path=str(old),target=str(old),imported=True,version='')},'cloud_root':'X','private_mode':True}))
  self.chan.data=None;self.ready('1.1.0');w=self.chan.data['apps'][0]['windows'];w['known'][H(b)]='1.0.0';l=self.lib();c=l.app('klik');self.assertEqual((c['exe'],c['version']),(old,'1.0.0'));l.obtain(c);c=l.app('klik');self.assertEqual(c['version'],'1.1.0');self.assertTrue(old.is_file());self.assertEqual(len(l.cards()),1);s=json.loads((self.home/'hub.json').read_text());self.assertEqual((s['cloud_root'],s['dark'],s['private_mode']),('X',True,True))
  self.assertTrue(l.can_back(c));l.back(c);self.assertEqual(l.app('klik')['exe'],old)
 def test_unknown_version_is_not_guessed(self):
  self.ready('1.1.0');p=self.t/'Klik.exe';p.write_bytes(b'MZ something');l=self.lib();l.state['installed']['klik']=dict(mode='exe',path=str(p));c=l.app('klik');self.assertEqual(c['version'],'');self.assertEqual(l.updates(),[])
class Setup(Case):
 """Программа со своим установщиком: он изображён функцией, настоящие проверяются на Windows."""
 def run_with(self,ok=True):
  b=b'MZ setup';self.web.files['/Drakkkkon/t/raw/archives/S.exe']=b;w=dict(type='setup',version='2.0.0',url=U+'S.exe',file='S.exe',size=len(b),sha256=H(b),exe='App.exe',dir='My App',silent=['/S'],os=0,arch='x64',notes=[]);p=self.t/'Programs/My App'
  def run(a,limit):
   self.assertEqual(a[1:],['/S']);self.assertEqual(Path(a[0]).read_bytes(),b);p.mkdir(parents=True,exist_ok=True);(p/'App.exe').write_bytes(b'MZ 2' if ok else b'half');return 0 if ok else 5
  return w,p,run
 def test_update_and_back(self):
  w,p,run=self.run_with();p.mkdir(parents=True);(p/'App.exe').write_bytes(b'MZ 1');(p/'user.db').write_bytes(b'mine');f=self.ins.download(w);self.ins.setup('app',w,f,run=run);self.assertEqual((p/'App.exe').read_bytes(),b'MZ 2');self.assertEqual((p/'user.db').read_bytes(),b'mine');self.assertTrue(self.ins.can_rollback('app'));self.ins.rollback('app');self.assertEqual((p/'App.exe').read_bytes(),b'MZ 1');self.ins.rollback('app');self.assertEqual((p/'App.exe').read_bytes(),b'MZ 2')
 def test_failed_setup_returns_files(self):
  w,p,run=self.run_with(False);p.mkdir(parents=True);(p/'App.exe').write_bytes(b'MZ 1');f=self.ins.download(w)
  with self.assertRaisesRegex(installer.Failed,'возвращена'):self.ins.setup('app',w,f,run=run)
  self.assertEqual((p/'App.exe').read_bytes(),b'MZ 1');self.assertFalse(self.ins.can_rollback('app'))
class Extras(Case):
 def test_trial_names(self):
  for n in ('iLife 3.0 Test','Клик beta','App RC2','Book dev','Проверка'):self.assertTrue(winfo.trial(n),n)
  for n in ('Терминал Квест','iTester','Тестер','Device','Klik','Мои деньги'):self.assertFalse(winfo.trial(n),n)
 def test_versions_in_paths(self):
  self.assertEqual(winfo.path_version('C:/D/Klik_Windows_v0.2.0-alpha/Klik/Klik.exe'),'0.2.0-alpha');self.assertEqual(winfo.path_version('/D/MedievalIdle.exe'),'')
 def test_list_only(self):
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.chan.refresh();l=self.lib();a=l.obtain(l.app('klik'));b=self.t/'x/Klik.exe';b.parent.mkdir();b.write_bytes(b'MZ');E=l.extras([dict(name='Клик',target=str(b),id='klik',known=True),dict(name='Клик',target=str(a),id='klik',known=True)]);self.assertEqual([e['path'] for e in E],[str(b)]);self.assertTrue(b.is_file());self.assertEqual(len(l.extras([dict(name='Мое_Сайты',target=str(b),id='hub',known=True)])),1)
class Release(Case):
 def test_gate(self):
  import release
  w=self.app('1.1.0');f=self.t/w['file'];f.write_bytes(self.web.files['/Drakkkkon/t/raw/archives/'+w['file']]);P=dict(format=1,sha256=w['sha256'],size=w['size'],version='1.1.0',tests='40 тестов прошли');two=['drive','local']
  self.assertEqual(release.allowed(P,f,True,two),[])
  for a,k in (((P,f,False,two),'не подтвердил'),((P,f,True,['local','local']),'Google Drive'),((P,f,True,['local','release']),'Google Drive'),(({**P,'tests':'неизвестно'},f,True,two),'проверок'),(({**P,'tests':'запуск 5: с ошибкой'},f,True,two),'проверок'),(({**P,'sha256':'0'*64},f,True,two),'паспортом')):self.assertTrue(any(k in x for x in release.allowed(*a)),k)
  d=dict(format=1,serial=3,apps=[dict(id='klik',name='Клик',windows=self.app('1.0.0'))]);n=release.put(d,'klik','windows',P,f,w['url'],['Новое']);self.assertEqual(n['apps'][0]['windows']['version'],'1.1.0');self.assertGreater(n['serial'],3);self.assertEqual(len(n['apps']),1);self.assertEqual(d['apps'][0]['windows']['version'],'1.0.0');self.assertRaises(ValueError,release.put,n,'klik','windows',P,f,w['url'],[''])
@unittest.skipUnless(os.name=='nt','только Windows')
class Shortcuts(Case):
 def test_one_permanent_link(self):
  self.publish(('klik',{'windows':self.app('1.0.0')}));self.chan.refresh();l=self.lib();exe=l.obtain(l.app('klik'));p,=self.desk.glob('*.lnk');self.assertEqual(p.stem,'Klik');self.assertTrue(links.same(links.read(p)['target'],exe));b=p.read_bytes()
  self.publish(('klik',{'windows':self.app('1.1.0')}));self.chan.refresh();l=self.lib();l.obtain(l.app('klik'));self.assertEqual([x.read_bytes() for x in self.desk.glob('*.lnk')],[b]);p.unlink();self.ins.shortcut('Клик',exe);self.assertEqual([x.stem for x in self.desk.glob('*.lnk')],['Клик'])
 def test_old_link_is_moved_not_doubled(self):
  old=self.t/'Старая/Klik.exe';old.parent.mkdir();old.write_bytes(PE);links.write(self.desk/'Клик 0.2.lnk',old);new=self.t/'new/Klik.exe';new.parent.mkdir();new.write_bytes(PE);self.ins.shortcut('Клик',new,old=[old]);p,=self.desk.glob('*.lnk');self.assertEqual(p.stem,'Клик');self.assertTrue(links.same(links.read(p)['target'],new));self.assertEqual(len(list((self.home/'ShortcutBackup').rglob('*.lnk'))),1)
if __name__=='__main__':unittest.main(verbosity=2)
