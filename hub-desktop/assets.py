import json,urllib.request,concurrent.futures
from pathlib import Path
from urllib.parse import quote
from PIL import Image
root=Path(__file__).resolve().parent
base='https://raw.githubusercontent.com/Drakkkkon/maymani/main/'
programs=json.loads((root/'programs.json').read_text('utf8'))
def fetch(src):
 if not src or src.startswith('/') or '..' in Path(src).parts:return False
 path=root/'site-assets'/src
 if path.exists():return True
 try:
  r=urllib.request.Request(base+quote(src,safe='/'),headers={'User-Agent':'Hub-preview'})
  with urllib.request.urlopen(r,timeout=12) as resp:
   data=resp.read(9*1024*1024+1)
   if len(data)>9*1024*1024:raise ValueError('file too large')
  path.parent.mkdir(parents=True,exist_ok=True)
  # store only images, not arbitrary payloads
  if path.suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
   import io
   with Image.open(io.BytesIO(data)) as im:im.load()
  elif path.suffix.lower()=='.svg':
   if b'<svg' not in data[:2048]:raise ValueError('not SVG')
  else:return False
  tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_bytes(data);tmp.replace(path)
  return True
 except Exception as e:print(src,str(e));return False
if __name__=='__main__':
 paths=set()
 for p in programs:
  paths.add(p['icon'])
  # Keep offline galleries for archived multipart Android releases too.
  for release in p['versions']:
   if release.get('apkParts'):
    paths.update(s['src'] for s in release.get('shots',[])[:3])
  # Latest available screenshot pair, plus Windows and web current edition when different.
  for vs in [p['versions'],[x for x in p['versions'] if x.get('kind')=='exe'],[x for x in p['versions'] if x.get('kind')=='web']]:
   r=next((r for r in vs if r.get('shots')),None)
   if r:
    for s in r['shots'][:3 if r.get('apkParts') else 2]:paths.add(s['src'])
 with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
  res=list(ex.map(fetch,sorted(paths)))
 print('Assets',sum(res),'of',len(res))
