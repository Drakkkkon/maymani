"""Prepare known source inputs for CI without checking in large binaries."""
import hashlib,io,json,os,subprocess,sys,urllib.request,zipfile
from pathlib import Path
P=Path(__file__).resolve().parent
os.chdir(P)
url='https://raw.githubusercontent.com/Drakkkkon/maymani/fluent-v0.11.0/FluentSource.zip'
with urllib.request.urlopen(url,timeout=45) as f:b=f.read(10*1024*1024)
assert hashlib.sha256(b).hexdigest()=='c6693b47cd74e12634b6013371a8a8c35c451e7b3ae9a26bafe618ab18f6a350','Suite checksum mismatch'
with zipfile.ZipFile(io.BytesIO(b)) as z:
 for f in z.infolist():
  if not f.filename.startswith('src/') or f.is_dir():continue
  name=f.filename.removeprefix('src/')
  if '/' in name or '\\' in name or name in ('','..','.'):raise ValueError(name)
  dst=P/'suite'/name;dst.parent.mkdir(exist_ok=True)
  if not dst.exists():dst.write_bytes(z.read(f))
import catalog
(P/'programs.json').write_text(json.dumps(catalog.fresh(),ensure_ascii=False,indent=2),encoding='utf8')
(P/'icons').mkdir(exist_ok=True);(P/'previews').mkdir(exist_ok=True)
assert (P/'icons/Hub.png').is_file(), 'Missing committed 3D icons'
from PIL import Image
for f in (P/'icons').glob('*.png'):
 Image.open(f).save(f.with_suffix('.ico'),sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
 if f.stem in {'iArchive','iDevices','iMaterial','iDirector','iCouncil','iTester','iEpoch'}:Image.open(f).save(P/'suite'/(f.stem+'.ico'),sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
subprocess.run([sys.executable,'assets.py'],check=True)
assert (P/'site-assets/icons/ilife.png').is_file()
