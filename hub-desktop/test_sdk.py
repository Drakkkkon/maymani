"""SDK safety and cross-application interoperability tests (without network)."""
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import hub_sdk as sdk

class Fake:
 def __init__(self,data):self.data=data
 def open(self,*args,**kwargs):return io.BytesIO(self.data)

class SDKTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.home=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_notifications_are_atomic_and_compatible(self):
  e=sdk.notify(self.home,'iArchive','Готово','Событие')
  p=self.home/'notifications'/(e['id']+'.json')
  self.assertEqual(json.loads(p.read_text('utf8')),e)
  self.assertFalse(list(self.home.rglob('*.tmp')))
 def test_error_report_excludes_exception_text_and_paths(self):
  d=sdk.report_error('ilife','2.23.2','startup',ValueError('TOKEN=SECRET C:\\Users\\Private\\diary.db'),root=self.home)
  self.assertEqual(d['error_type'],'ValueError')
  self.assertEqual(set(d),sdk.DIAG_FIELDS)
  data=sdk.export_report(sdk.read_diagnostics(self.home))
  self.assertNotIn('SECRET',data)
  self.assertNotIn('diary.db',data)
  self.assertEqual(json.loads(data)['records'],[d])
 def test_shared_opt_out_preserves_history(self):
  sdk.report_error('hub','0.6.0','startup',RuntimeError(),root=self.home)
  sdk.set_diagnostics_enabled(self.home,False)
  self.assertIsNone(sdk.report_error('iTester','0.13.0','uncaught',ValueError(),root=self.home))
  self.assertEqual(len(sdk.read_diagnostics(self.home)),1)
  sdk.set_diagnostics_enabled(self.home,True)
  self.assertIsNotNone(sdk.report_error('iTester','0.13.0','process_exit',exit_code=7,root=self.home))
  self.assertEqual(len(sdk.read_diagnostics(self.home)),2)
 def test_unknown_fields_and_invalid_ids_are_rejected(self):
  d=sdk.report_error('hub','0.6.0','update_check',ValueError(),root=self.home)
  p=self.home/'diagnostics'/(d['id']+'.json')
  p.write_text(json.dumps(dict(d,secret='PRIVATE')),encoding='utf8')
  self.assertEqual(sdk.read_diagnostics(self.home),[])
  with self.assertRaises(ValueError):sdk.export_report([dict(d,secret='PRIVATE')])
  self.assertIsNone(sdk.report_error('../bad','0.6.0','startup',ValueError(),root=self.home))
  self.assertIsNone(sdk.report_error('hub','0.6.0','private_operation',ValueError(),root=self.home))
 def test_home_path_shared(self):
  with patch.dict(os.environ,{'HUB_NOTIFY_ROOT':str(self.home)}):
   sdk.report_error('iArchive','0.13.0','startup',RuntimeError())
   self.assertEqual(sdk.home_path(),self.home)
   self.assertEqual(len(sdk.read_diagnostics(self.home)),1)
 def test_manifest_and_download(self):
  body=b'MZtest'
  data=dict(version='0.6.0',size=len(body),sha256=hashlib.sha256(body).hexdigest())
  url='https://raw.githubusercontent.com/Drakkkkon/test/main/manifest.json'
  d=sdk.read_manifest(url,Fake(json.dumps(data).encode()))
  release=sdk.manifest_release(d,'Setup.exe')
  self.assertTrue(sdk.available_update({'version':'0.5.2'},release))
  self.assertFalse(sdk.available_update({'version':'0.6.0'},release))
  f=sdk.download(self.home,'https://github.com/Drakkkkon/test/releases/download/v0.6.0/Setup.exe',release,opener=Fake(body))
  self.assertEqual(f.read_bytes(),body)
  with self.assertRaises(ValueError):sdk.read_manifest('https://example.com/manifest.json',Fake(b'{}'))
  with self.assertRaises(ValueError):sdk.read_manifest(url,Fake(b' '*66000))
  with self.assertRaises(ValueError):sdk.manifest_release(dict(data,size=None),'Setup.exe')
  with self.assertRaises(ValueError):sdk.manifest_release(data,'../Setup.exe')
  with self.assertRaises(ValueError):sdk.manifest_release(dict(data,version='http://evil'),'Setup.exe')
 def test_error_hook_preserves_handler(self):
  import sys
  prev=sys.excepthook;called=[]
  try:
   sys.excepthook=lambda *args:called.append(args[0])
   sdk.install_error_hook('hub','0.6.0',self.home)
   sys.excepthook(ValueError,ValueError('secret'),None)
   self.assertEqual(called,[ValueError]);self.assertEqual(len(sdk.read_diagnostics(self.home)),1)
  finally:sys.excepthook=prev
 def test_retention(self):
  for i in range(203):sdk.report_error('hub','0.6.0','process_exit',exit_code=i,root=self.home)
  self.assertEqual(len(list((self.home/'diagnostics').glob('*.json'))),200)
  self.assertEqual(sdk.read_diagnostics(self.home)[0]['exit_code'],202)

if __name__=='__main__':unittest.main()
