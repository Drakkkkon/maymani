import os,sys,tempfile,threading,sqlite3,concurrent.futures,json
from pathlib import Path
sys.path.insert(0,'src')
from engines import *
from importer import vertex_normals
from PIL import Image
import numpy as np,secure
with tempfile.TemporaryDirectory() as d:
 p=Path(d)
 # Archive's database migration keeps old rows, then reindexes formerly truncated content.
 src=p/'docs';src.mkdir();f=src/'hello.txt';f.write_text('x'*40000+'NEEDLE',encoding='utf8')
 db=p/'old.sqlite';st=f.stat()
 with closing(sqlite3.connect(db)) as con, con:
  con.execute('create table files(path text primary key,size integer,hash text,body text,root text,mtime integer)')
  con.execute('insert into files values(?,?,?,?,?,?)',(str(f),st.st_size,digest(f),'x'*32768,str(src),st.st_mtime_ns))
 index(db,str(src))
 with closing(sqlite3.connect(db)) as con, con:assert 'needle' in con.execute('select body from files').fetchone()[0]
 # Normal maps are approximately unit-length even at high strength.
 h=Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(64,1)))
 n=np.asarray(normal_map(h,100)).astype(float)/127.5-1
 assert np.abs(np.linalg.norm(n,axis=2)-1).max()<.014
 assert np.all(np.asarray(normal_map(Image.new('L',(8,8),0),60))==[128,128,255])
 v=np.array([[0.,0.,0.],[1,0,0],[0,1,0],[9,9,9]])
 assert np.allclose(vertex_normals(v,np.array([[0,1,2]])),[[0,0,1]]*4)
 image=p/'color.png';Image.new('RGB',(512,512),'blue').save(image)
 m=maps(image,512,30);manifest=material_save(m,p)
 loaded=material_load(manifest);assert all(a.tobytes()==loaded[k].tobytes() for k,a in m.items())
 # Transfer cancellation doesn't leave a partial target; successful progress reaches total.
 secure.local=lambda ip:ip=='127.0.0.1'
 source=p/'source';source.write_bytes(os.urandom(1024000))
 stop=threading.Event();output=p/'cancelled'
 with concurrent.futures.ThreadPoolExecutor(1) as pool:
  offer=secure.Offer('127.0.0.1',source);job=pool.submit(offer.serve)
  def cancel(done,total):
   if done:stop.set()
  try:secure.receive(offer.code,output,cancel,stop)
  except InterruptedError:pass
  else:raise AssertionError('cancel was not honored')
  assert not output.exists()
  try:job.result(timeout=10)
  except (EOFError,OSError):pass
 with concurrent.futures.ThreadPoolExecutor(1) as pool:
  offer=secure.Offer('127.0.0.1',source)
  sent=[];received=[];job=pool.submit(offer.serve,lambda a,b:sent.append((a,b)))
  output=p/'complete';secure.receive(offer.code,output,lambda a,b:received.append((a,b)))
  assert 'подтвердил' in job.result(timeout=10)
  assert sent[-1]==received[-1]==(source.stat().st_size,)*2 and digest(source)==digest(output)
 # Stored pairs restore fields and threshold in actual Qt widget.
 from work import Window,QApplication,QComboBox,QLineEdit,QSpinBox
 os.environ['LOCALAPPDATA']=d;home=p/'FluentData'/'iTester';home.mkdir(parents=True)
 atomic_json(home/'cases.json',[[str(image),str(image),2],['second.png','third.png',19]])
 app=QApplication([]);w=Window('iTester');w.show();app.processEvents()
 combo=w.findChildren(QComboBox)[0];combo.setCurrentIndex(1);app.processEvents()
 assert {'second.png','third.png'}.issubset({e.text() for e in w.findChildren(QLineEdit)})
 assert w.findChildren(QSpinBox)[0].value()==19
 w.close()
 print('0.11: archive migration, normalized maps, portable material, TLS cancellation and progress, saved test case PASS')
