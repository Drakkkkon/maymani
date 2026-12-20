import tempfile, unittest
from pathlib import Path
from quality_gate import validate
class QualityTests(unittest.TestCase):
 def test_release_contract(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);artifact=p/'setup.exe';artifact.write_bytes(b'MZfixture')
   ch=p/'CHANGELOG.md';ch.write_text('Release 1.0.0','utf8')
   a=p/'a.png';b=p/'b.png';a.write_bytes(b'\x89PNG\r\n\x1a\none');b.write_bytes(b'\x89PNG\r\n\x1a\ntwo')
   self.assertEqual(validate(artifact,'1.0.0',[a,b],ch)['size'],9)
   with self.assertRaises(ValueError):validate(artifact,'1.0.0',[a,a],ch)
   with self.assertRaises(ValueError):validate(artifact,'2.0.0',[a,b],ch)
   artifact.write_bytes(b'bad')
   with self.assertRaises(ValueError):validate(artifact,'1.0.0',[a,b],ch)
if __name__=='__main__':unittest.main()
