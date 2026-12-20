import tempfile,unittest
from pathlib import Path
import discovery as d
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.desk=self.root/'Desktop';self.desk.mkdir();self.home=self.root/'Hub';self.home.mkdir()
  self.apps=[dict(id='ilife',name='iLife'),dict(id='money',name='Мои деньги'),dict(id='klik',name='Клик')]
  self.exe=self.root/'iLifeLite.exe';self.exe.write_bytes(b'fixture executable')
  self.lnk=self.desk/'iLife.lnk';self.lnk.write_bytes(b'fixture shell link')
 def tearDown(self):self.t.cleanup()
 def rows(self):
  return d.assemble(self.apps,[dict(name='iLife',target=str(self.exe),shortcut=str(self.lnk),source='desktop',args='--test')],desktop=self.desk)
 def test_read_only_then_import(self):
  rows=self.rows();self.assertEqual(len(rows),1);r=rows[0];self.assertEqual(r['id'],'ilife');self.assertTrue(self.lnk.exists())
  e=d.make_entry(self.home,r);self.assertEqual(e['mode'],'shortcut');self.assertEqual(Path(e['path']).read_bytes(),self.lnk.read_bytes());self.assertTrue(self.lnk.exists());self.assertTrue(self.exe.exists())
 def test_hide_restore_preserve(self):
  r=self.rows()[0];d.make_entry(self.home,r);d.hide_link(self.home,r['desktop_links'][0],'ilife',self.desk)
  self.assertFalse(self.lnk.exists());self.assertTrue(self.exe.exists());self.assertEqual(len(d.saved_links(self.home)),1)
  self.assertEqual(d.restore_links(self.home,self.desk),(1,[]));self.assertEqual(self.lnk.read_bytes(),b'fixture shell link')
  self.assertEqual(d.restore_links(self.home,self.desk),(0,[]))
 def test_restore_conflict(self):
  r=self.rows()[0];d.hide_link(self.home,r['desktop_links'][0],'ilife',self.desk);self.lnk.write_bytes(b'new shortcut')
  self.assertEqual(d.restore_links(self.home,self.desk),(1,[]));self.assertEqual(self.lnk.read_bytes(),b'new shortcut');self.assertEqual((self.desk/'iLife (Hub 1).lnk').read_bytes(),b'fixture shell link')
 def test_changed_or_other_location(self):
  r=self.rows()[0];self.lnk.write_bytes(b'changed')
  with self.assertRaises(ValueError):d.hide_link(self.home,r['desktop_links'][0],'ilife',self.desk)
  with self.assertRaises(ValueError):d.make_entry(self.home,r)
  self.assertTrue(self.lnk.exists())
  with self.assertRaises(ValueError):d.hide_link(self.home,{'path':str(self.exe),'sha256':d.digest(self.exe)},'ilife',self.desk)
 def test_detect_known_portable_not_installer(self):
  p=self.root/'Klik.exe';p.write_bytes(b'exe');q=self.root/'MyMoney_Setup.exe';q.write_bytes(b'installer')
  rows=d.portable_rows([self.root],self.apps)
  self.assertEqual({Path(r['target']).name for r in rows},{'iLifeLite.exe','Klik.exe'})
  self.assertIsNone(d.good_exe(q))
 def test_public_shortcut_not_hidden(self):
  rows=d.assemble(self.apps,[dict(name='iLife',target=str(self.exe),shortcut=str(self.lnk),source='public')],desktop=self.desk)
  self.assertFalse(rows[0]['desktop_links'])
if __name__=='__main__':unittest.main(verbosity=2)
