import io,tempfile,zipfile,hashlib,unittest,stat
from pathlib import Path
import manager
class Fake:
 def __init__(self,data):self.data=data
 def open(self,*a,**kw):return io.BytesIO(self.data)
class Tests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.home=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def meta(self,b,v='1.2.0',name='Game.zip'):return dict(file=name,size=len(b),sha256=hashlib.sha256(b).hexdigest(),v=v)
 def archive(self,entries):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for k,v in entries:z.writestr(k,v)
  return b.getvalue()
 def test_install_and_preserve(self):
  b=self.archive([('Game.exe',b'fake PE for extraction unit test'),('data/save.txt',b'old')]);r=self.meta(b)
  p=manager.download(self.home,'https://github.com/Drakkkkon/test/releases/download/v1/Game.zip',r,opener=Fake(b))
  root,files=manager.unpack(self.home,'game',r,p);self.assertEqual(files,[root/'Game.exe'])
  old=root/'data'/'save.txt';old.write_text('user work')
  root2,_=manager.unpack(self.home,'game',r,p)
  self.assertNotEqual(root,root2);self.assertEqual(old.read_text(),'user work')
 def test_wrong_hash(self):
  b=b'hello';r=self.meta(b)
  with self.assertRaises(ValueError):manager.download(self.home,'https://github.com/Drakkkkon/test/releases/download/v1/Game.zip',r,opener=Fake(b'xxxxx'))
  self.assertFalse(list(self.home.rglob('*.part')))
 def test_cancel(self):
  b=b'hello';r=self.meta(b)
  with self.assertRaises(InterruptedError):manager.download(self.home,'https://github.com/Drakkkkon/test/releases/download/v1/Game.zip',r,cancel=lambda:True,opener=Fake(b))
  self.assertFalse(list(self.home.rglob('*.part')))
 def test_bad_paths(self):
  for path in ['../escape.exe','/bad.exe','C:/bad.exe','x/../bad.exe','CON.exe','x\\bad.exe','a/b.exe:stream','bad. /bad.exe']:
   b=self.archive([(path,b'x')]);f=self.home/'bad.zip';f.write_bytes(b)
   with self.subTest(path=path),self.assertRaises(ValueError):manager.unpack(self.home,'game',self.meta(b),f)
  self.assertFalse(list(self.home.rglob('.staging-*')))
 def test_symlink_duplicate(self):
  item=zipfile.ZipInfo('file.exe');item.create_system=3;item.external_attr=(stat.S_IFLNK|0o777)<<16
  for entries in [[(item,b'../escape')],[('x.exe',b'one'),('X.EXE',b'two')]]:
   b=self.archive(entries);f=self.home/'bad.zip';f.write_bytes(b)
   with self.assertRaises(ValueError):manager.unpack(self.home,'game',self.meta(b),f)
 def test_urls_versions(self):
  for url in ('http://github.com/Drakkkkon/test','https://github.com/Other/test','https://example.com/Drakkkkon/test'):
   with self.assertRaises(ValueError):manager.trusted(url,True)
  self.assertTrue(manager.available_update({'version':'1.1.0'},self.meta(b'x')))
  self.assertFalse(manager.available_update({'version':'1.3.0'},self.meta(b'x')))
  self.assertFalse(manager.available_update({},self.meta(b'x')))
  self.assertLess(manager.version_key('1.2.0-alpha'),manager.version_key('1.2.0'))
if __name__=='__main__':unittest.main(verbosity=2)
