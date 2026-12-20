from pathlib import Path
from contextlib import closing
import os,sqlite3,hashlib,shutil,json,urllib.request,tempfile
def digest(p):
 with open(p,'rb') as f:
  h=hashlib.sha256()
  while b:=f.read(1048576):h.update(b)
  return h.hexdigest()
def index(db,folder):
 with closing(sqlite3.connect(db)) as con, con:
  con.execute('create table if not exists files(path text primary key,size integer,hash text,body text,root text)')
  if 'mtime' not in [r[1] for r in con.execute('pragma table_info(files)')]:con.execute('alter table files add column mtime integer')
  if 'index_rev' not in [r[1] for r in con.execute('pragma table_info(files)')]:con.execute('alter table files add column index_rev integer default 0')
  con.execute('create index if not exists filehash on files(hash)')
  con.execute('create temp table seen(path text primary key)')
  if not Path(folder).is_dir():raise ValueError('Папка недоступна')
  skip=0;walk_errors=[]
  for root,dirs,files in os.walk(folder,onerror=walk_errors.append):
   dirs[:]=[d for d in dirs if not Path(root,d).is_symlink() and not getattr(Path(root,d),'is_junction',lambda:False)()]
   for n in files:
    p=Path(root,n)
    if p.is_symlink() or not p.is_file() or str(p).startswith(str(db)):continue
    try:
     st=p.stat()
     con.execute('insert or ignore into seen values(?)',(str(p),))
     if con.execute('select 1 from files where path=? and size=? and mtime=? and index_rev=1',(str(p),st.st_size,st.st_mtime_ns)).fetchone():continue
     body=''
     if p.suffix.lower() in ('.txt','.md','.csv','.json','.py','.log','.ini','.xml','.html','.yaml','.yml'):
      with p.open('rb') as f:body=f.read(262144).decode('utf8','replace').casefold()
     con.execute('insert or replace into files(path,size,hash,body,root,mtime,index_rev) values(?,?,?,?,?,?,1)',(str(p),st.st_size,digest(p),body,folder,st.st_mtime_ns))
    except OSError:skip+=1
  skip+=len(walk_errors)
  if not skip:con.execute('delete from files where root=? and path not in (select path from seen)',(folder,))
 return skip
def transfer(src,folder):
 src=Path(src);dest=Path(folder)/src.name
 with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
  tmp=Path(f.name)
 try:
  shutil.copyfile(src,tmp)
  if digest(tmp)!=digest(src):raise IOError('Ошибка сверки')
  if os.name=='nt':tmp.rename(dest)
  else:os.link(tmp,dest)
  return str(dest)
 finally:tmp.unlink(missing_ok=True)
def council(question,models,port,roles=None):
 if not models or not question.strip():raise ValueError('Укажи модели и вопрос')
 url='http://127.0.0.1:'+str(int(port))+'/api/chat'
 def chat(model,prompt):
  body=json.dumps(dict(model=model,stream=False,keep_alive=0,messages=[dict(role='user',content=prompt)],options={'num_ctx':4096,'num_predict':700})).encode()
  with urllib.request.urlopen(urllib.request.Request(url,body,{'Content-Type':'application/json'}),timeout=600) as r:return json.load(r)['message']['content']
 result=[];first=None
 for i,m in enumerate(models):
  pool=roles or ['Архитектор','Критик','Практик','Редактор'];role=pool[i%len(pool)]
  try:
   answer=chat(m,role+'. Ответь кратко по-русски. '+question+'\n'+('\n'.join(result)[-3200:]))
   if not answer.strip():raise ValueError('Пустой ответ')
   result.append(role+' · '+m+'\n'+answer)
   if not first:first=m
  except Exception as e:result.append(role+' · '+m+'\nОшибка: '+str(e))
 if first:
  try:result.append('Итог\n'+chat(first,'Составь общий ответ по-русски, отрази разногласия. '+question+'\n'+'\n'.join(result)[-6500:]))
  except Exception as e:result.append('Итог недоступен: '+str(e))
 return '\n\n'.join(result)
def maps(path,size,strength,tile=False):
 from PIL import Image,ImageOps,ImageChops,ImageFilter
 with Image.open(path) as im:
  c=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(size,size))
 if tile:
  half=size//2
  part=c.resize((half,half))
  c.paste(part,(0,0));c.paste(ImageOps.mirror(part),(half,0))
  c.paste(ImageOps.flip(c.crop((0,0,size,half))),(0,half))
 h=ImageOps.grayscale(c).filter(ImageFilter.GaussianBlur(1))
 n=normal_map(h,strength,tile)
 return dict(BaseColor=c,Height=h,Normal=n,Roughness=ImageOps.invert(h).point(lambda v:80+v*.6))
def normal_map(height,strength,tile=False):
 import numpy as np
 from PIL import Image
 h=np.asarray(height.convert('L'),dtype=np.float32)/255
 rows,cols=h.shape
 edge='wrap' if tile else 'edge'
 padded=np.pad(h,1,mode=edge)
 result=np.empty((rows,cols,3),dtype=np.uint8)
 for i in range(0,rows,128):
  j=min(i+128,rows)
  dx=(padded[i+1:j+1,2:]-padded[i+1:j+1,:-2])*strength*.5
  dy=(padded[i+2:j+2,1:-1]-padded[i:j,1:-1])*strength*.5
  inv=1/np.sqrt(1+dx*dx+dy*dy)
  result[i:j]=np.rint((np.stack((-dx*inv,dy*inv,inv),axis=-1)+1)*127.5).clip(0,255).astype('uint8')
 return Image.fromarray(result,'RGB')
def compare(a,b,t):
 from PIL import Image,ImageChops
 with Image.open(a) as x,Image.open(b) as y:
  if x.size!=y.size:raise ValueError('Различаются размеры изображений')
  d=ImageChops.difference(x.convert('RGB'),y.convert('RGB'))
  r,g,b=d.split();mask=ImageChops.lighter(ImageChops.lighter(r,g),b).point(lambda v:255 if v>t else 0)
  return mask.histogram()[255],mask

def folder_report(a,b,visual=False,tolerance=0):
 def names(folder):
  return {f.name:f for f in Path(folder).iterdir() if f.is_file() and not f.is_symlink() and (not visual or f.suffix.lower() in ('.png','.jpg','.jpeg','.bmp','.webp'))}
 left,right=names(a),names(b)
 report=[]
 for name in sorted(left.keys()|right.keys()):
  try:
   if name not in right:state='Только слева'
   elif name not in left:state='Только справа'
   elif visual:
    count,mask=compare(left[name],right[name],tolerance)
    state=f'Изменено {count} пикс.' if count else 'Совпадает'
   else:state='Совпадает' if digest(left[name])==digest(right[name]) else 'Содержимое отличается'
  except Exception as e:state=str(e)
  report.append(state+'    '+name)
 return '\n'.join([f'{len(report)} файлов   •   {a}   →   {b}']+report)

def sphere(m,angle):
 from PIL import Image
 import math
 color=m['BaseColor'].resize((512,256)).load()
 norm=m['Normal'].resize((512,256)).load()
 result=Image.new('RGB',(320,320),'#171d28');pixels=result.load()
 for j in range(320):
  y=(j-160)/149
  if abs(y)>1:continue
  v=min(255,int(256*(.5+math.asin(y)/math.pi)))
  for i in range(320):
   x=(i-160)/149;d=1-x*x-y*y
   if d<0:continue
   z=math.sqrt(d);u=int(512*(.5+angle/360+math.atan2(x,z)/(2*math.pi)))%512
   nx,ny,_=norm[u,v];light=.2+.93*max(0,.68*z-.46*x-.58*y+(256-nx-ny)/390)
   pixels[i,j]=tuple(min(255,int(c*light)) for c in color[u,v])
 return result

def animatic(rows,path):
 from PIL import Image,ImageOps
 if not rows or len(rows)>100:raise ValueError('Выбери от 1 до 100 кадров')
 frames=[];times=[]
 for f,n,d in rows:
  with Image.open(f) as im:frames.append(ImageOps.pad(ImageOps.exif_transpose(im).convert('RGB'),(640,360)).quantize(128))
  times.append(d*1000)
 with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as tmp:dest=Path(tmp.name)
 try:
  frames[0].save(dest,format='GIF',save_all=True,append_images=frames[1:],duration=times,loop=0)
  dest.replace(path)
 finally:dest.unlink(missing_ok=True)

def available(port):
 with urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/api/tags',timeout=5) as f:
  return [m['name'] for m in json.load(f)['models']]

def atomic_json(path,value):
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w',encoding='utf8') as f:
  tmp=Path(f.name);json.dump(value,f,ensure_ascii=False,indent=2)
 try:tmp.replace(path)
 finally:tmp.unlink(missing_ok=True)

def batch(rows):
 results=[]
 for a,b,t in rows:
  try:
   count,mask=compare(a,b,t)
   results.append(dict(reference=a,actual=b,tolerance=t,changed=count,status='FAIL' if count else 'PASS'))
  except Exception as e:results.append(dict(reference=a,actual=b,tolerance=t,status='ERROR',error=str(e)))
 return results

def portable(rows,dest):
 if not rows:raise ValueError('Доска пуста')
 out=Path(tempfile.mkdtemp(prefix='Storyboard-',dir=dest))
 result=[]
 for i,(file,n,d) in enumerate(rows):
  src=Path(file);name=f'{i+1:04d}'+src.suffix.lower()
  shutil.copyfile(src,out/name);result.append([name,n,d])
 atomic_json(out/'story.json',result)
 return str(out)

def import_events(path):
 import csv
 with open(path,encoding='utf-8-sig',newline='') as f:
  events=[]
  for i,r in enumerate(csv.DictReader(f),2):
   y,x,z,t=int(r['year']),float(r['longitude']),float(r['latitude']),r['title'].strip()
   if not (1800<=y<=2026 and -85<=x<=105 and -37<=z<=77 and t):raise ValueError(f'Проверь строку {i}')
   events.append([y,x,z,t])
  return events

def copy_tree(src,dst):
 a,b=Path(src).resolve(),Path(dst).resolve()
 if a==b or a in b.parents or b in a.parents:raise ValueError('Выбери непересекающиеся папки')
 if not a.is_dir() or not b.is_dir():raise ValueError('Укажи две папки')
 out=Path(tempfile.mkdtemp(prefix='Copy-',dir=b));errors=[];count=0
 for root,dirs,files in os.walk(a,onerror=lambda e:errors.append(str(e))):
  dirs[:]=[n for n in dirs if not Path(root,n).is_symlink() and not getattr(Path(root,n),'is_junction',lambda:False)()]
  folder=out/Path(root).relative_to(a);folder.mkdir(exist_ok=True,parents=True)
  for n in files:
   f=Path(root,n)
   if f.is_symlink() or not f.is_file():continue
   try:transfer(f,folder);count+=1
   except OSError as e:errors.append(str(e))
 return f'{out} • проверено файлов: {count} • ошибок: {len(errors)}\n'+'\n'.join(errors)

# Portable material snapshots: fixed filenames, no external path references.
def material_save(maps,dest):
 if set(maps)!=set(('BaseColor','Height','Normal','Roughness')):raise ValueError('Сначала создай карты')
 out=Path(tempfile.mkdtemp(prefix='Material-',dir=dest))
 try:
  for name,image in maps.items():image.save(out/(name+'.png'))
  atomic_json(out/'material.json',{'format':1,'size':list(maps['BaseColor'].size)})
 except Exception:
  shutil.rmtree(out,ignore_errors=True);raise
 return str(out/'material.json')

def material_load(path):
 from PIL import Image
 path=Path(path);data=json.loads(path.read_text('utf8'))
 if data.get('format')!=1:raise ValueError('Неизвестный формат материала')
 size=tuple(data.get('size',[]))
 if len(size)!=2 or size[0]!=size[1] or size[0] not in (512,1024,2048,4096):raise ValueError('Недопустимый размер')
 result={}
 for name in ('BaseColor','Height','Normal','Roughness'):
  with Image.open(path.parent/(name+'.png')) as im:
   if im.size!=size:raise ValueError('Размер карты '+name+' не совпадает')
   result[name]=im.convert('RGB' if name in ('BaseColor','Normal') else 'L')
 return result
