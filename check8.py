import sys,os,tempfile,concurrent.futures
from pathlib import Path
sys.path.insert(0,'src')
import mesh,importer,secure,trimesh
from PIL import Image
def check():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d);maps={k:Image.new('RGB',(16,16),c) for k,c in [('BaseColor','red'),('Normal','#8080ff'),('Roughness','#888888')]}
  for ext in ('obj','glb','ply','stl'):
   f=p/('test.'+ext);trimesh.creation.box().export(str(f))
   data=importer.load(f);assert len(data[1])==12
   out=p/'copy.glb';out.write_bytes(importer.export(data,maps,2))
   assert len(importer.load(out)[1])==12
   print(ext,'PASS')
  original=secure.local
  try:
   secure.local=lambda ip:ip=='127.0.0.1'
   src=p/'source';src.write_bytes(os.urandom(1024000));dest=p/'received'
   with concurrent.futures.ThreadPoolExecutor(1) as pool:
    offer=secure.Offer('127.0.0.1',src);job=pool.submit(offer.serve)
    try:
     for i in (0,60):
      a,b,c=offer.code.split(':');code=a+':'+b+':'+c[:i]+('A' if c[i]!='A' else 'B')+c[i+1:]
      try:secure.receive(code,dest)
      except (ValueError,OSError,EOFError):pass
      else:raise AssertionError('Invalid invitation accepted')
      assert not dest.exists()
     secure.receive(offer.code,dest);assert src.read_bytes()==dest.read_bytes()
     assert 'подтвердил' in job.result(timeout=10)
     try:secure.receive(offer.code,dest)
     except FileExistsError:pass
     else:raise AssertionError('Overwrite')
     print('TLS 1.3 PASS')
    finally:offer.stop.set()
  finally:secure.local=original
if __name__=='__main__':check()
