import tempfile,sys,os,threading,http.server
sys.path.insert(0,'src')
from work import *
from PIL import Image
app=QApplication([])
with tempfile.TemporaryDirectory() as d:
 os.environ['LOCALAPPDATA']=d
 for f in P.glob('*.ico'):
  w=Window(f.stem);w.show();app.processEvents();assert w.grab().width()>500;print(f.stem,w.width());w.close()
 a=Path(d)/'a';a.mkdir();b=a.parent/'b';b.mkdir()
 for n,c in enumerate(['blue','red']):Image.new('RGB',(32,32),c).save(a/f'{n}.png')
 transfer(a/'0.png',b);assert 'Совпадает' in folder_report(a,b,True)
 assert 'Только слева' in folder_report(a,b)
 index(a.parent/'db',str(a));assert sqlite3.connect(a.parent/'db').execute('select count(*) from files').fetchone()[0]==2
 m=maps(a/'0.png',512,20);assert sphere(m,45).size==(320,320)
 animatic([[str(a/f'{n}.png'),'',n+1] for n in range(2)],b/'out.gif')
 with Image.open(b/'out.gif') as im:assert im.n_frames==2;im.seek(1);assert im.info['duration']==2000
 class Handler(http.server.BaseHTTPRequestHandler):
  def do_GET(self):
   self.send_response(200);self.end_headers();self.wfile.write(b'{"models":[{"name":"test"}],"message":{"content":"ok"}}')
  do_POST=do_GET
 with http.server.HTTPServer(('127.0.0.1',0),Handler) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  assert available(server.server_port)==['test'];assert council('q',['test'],server.server_port).count('ok')==2;server.shutdown()
 print('PASS')
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
 root=Path(d);src=root/'src';src.mkdir();dst=root/'dst';dst.mkdir()
 f=src/'sample.png';Image.new('RGB',(10,10),'green').save(f)
 db=root/'cache';index(db,str(src))
 with patch('engines.digest',side_effect=AssertionError):index(db,str(src))
 pack=Path(portable([[str(f),'note',2]],dst));pack=pack.rename(root/'moved')
 rel=json.loads((pack/'story.json').read_text())[0][0]
 assert digest(pack/rel)==digest(f)
 (src/'sub').mkdir();(src/'sub'/'a.txt').write_text('new')
 copy_tree(src,dst);assert next(dst.rglob('a.txt')).read_text()=='new'
 Image.new('RGB',(10,10),'red').save(f)
 assert [r['status'] for r in batch([(f,f,0),(str(f),str(pack/rel),0),(str(f),'missing',0)])]==['PASS','FAIL','ERROR']
 csvfile=root/'data.csv';csvfile.write_text('year,longitude,latitude,title\n1900,2,48,Paris\n')
 assert import_events(csvfile)==[[1900,2,48,'Paris']]
 f.unlink();index(db,str(src));assert sqlite3.connect(db).execute('select count(*) from files').fetchone()[0]==1
 print('0.4 tests passed')
import extra
with tempfile.TemporaryDirectory() as d:
 p=Path(d);f=p/'test.png';im=Image.new('RGB',(60,60),'red');im.putpixel((0,0),(0,255,0));im.save(f)
 m=maps(f,512,40,True)['BaseColor'];assert m.getpixel((0,0))==m.getpixel((511,511))
 extra.storyboard([[str(f),'Тест & <план>',3],[str(f),'Конец',7]],p/'out.pdf');assert (p/'out.pdf').read_bytes().startswith(b'%PDF')
 def fake(a,b,c):
  if b=='stop':raise ValueError('stop')
  return 'ok'
 assert len(extra.run_steps([['w',x,False] for x in ['first','stop','skip']],fake))==2
 print('0.6 PASS')
import mesh,struct,threading,features
for cube in (True,False):
 raw=mesh.model({key:Image.new('RGB',(8,8),'red') for key in ['BaseColor','Normal','Roughness']},cube,2,.6)
 magic,version,total,n=struct.unpack_from('<4sIII',raw)
 assert (magic,version,total)==(b'glTF',2,len(raw))
 doc=json.loads(raw[20:20+n]);buf=raw[28+n:]
 assert len(buf)==doc['buffers'][0]['byteLength']
 for v in doc['bufferViews'][4:]:assert buf[v['byteOffset']:][:4]==b'\x89PNG'
 assert doc['accessors'][3]['count']==(36 if cube else 11904)
calls=[]
def delayed(a,b,c):
 calls.append(c)
 if len(calls)==1:raise RuntimeError('loading')
 return 'ok'
assert extra.run_steps([['w','b',True]],delayed,2)[0][-1]=='ok' and calls==[False,False,True]
stop=threading.Event();stop.set()
assert extra.run_steps([['w','b',True]],delayed,2,stop)[0][-1]=='Остановлено' and len(calls)==3
assert features.local('192.168.1.2') and not any(map(features.local,['8.8.8.8','127.0.0.1','::1','google.com']))
class FakeSocket:
 def recvfrom(self,n):
  if hasattr(self,'sent'):raise BlockingIOError()
  return b'iDevices/? aabbccddee',('192.168.1.2',48764)
 def sendto(self,data,addr):self.sent=(data,addr)
from types import SimpleNamespace
peer=SimpleNamespace(sock=FakeSocket(),only=QCheckBox(),reply={},peers={},list=QListWidget(),uid='1122334455')
peer.only.setChecked(True);features.PeerDialog.tick(peer)
assert peer.sock.sent==(b'iDevices/1 1122334455',('192.168.1.2',48764)) and peer.list.count()==1
print('0.7 PASS')
