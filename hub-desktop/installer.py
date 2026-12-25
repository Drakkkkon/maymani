"""Установка, обновление и откат. Одна программа — одна рабочая папка — один ярлык.
Installed/<id>/current   рабочая версия, путь не меняется никогда
Installed/<id>/previous  прежняя рабочая версия для отката
Installed/<id>/state.json какой шаг замены идёт; по нему незавершённая замена отменяется при запуске."""
import hashlib,json,os,re,shutil,stat,subprocess,time,urllib.error,urllib.request,uuid,zipfile
from pathlib import Path
import hub_sdk as sdk
import links,winfo
PROGRAM=re.compile(r'(?i)\.(exe|dll|pyd|so|pck|jar|pak|bin|dat|asar|ocx|sys)$')
class Busy(Exception):
 """Программа открыта: замена не начиналась."""
class Failed(Exception):
 """Обновление не удалось, прежняя версия на месте."""
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tree(p):return sum(f.stat().st_size for f in Path(p).rglob('*') if f.is_file())
def patient(fn,*a,tries=12):
 """Антивирус и Проводник на миг держат новые файлы: замена повторяется несколько секунд."""
 for n in range(tries):
  try:return fn(*a)
  except PermissionError:
   if n==tries-1:raise
   time.sleep(.25)
class Installer:
 def __init__(self,home,desktop=None,programs=None,opener=None,gitlab=None,wait=time.sleep):
  self.home=Path(home);self.root=self.home/'Installed';self.desktop=desktop;self.opener=opener;self.gitlab=gitlab;self.wait=wait
  self.programs=Path(programs or Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'Programs')
 def folder(self,i):return self.root/sdk.safe_id(i)
 # --- скачивание -------------------------------------------------------------------
 def download(self,w,progress=lambda n,t:None,cancel=lambda:False):
  """Докачивает после обрыва. Файл получает имя, только когда размер и SHA-256 совпали."""
  size=int(w['size']);sha=w['sha256'].lower();box=self.home/'Downloads'/sha;dest=box/w['file'];part=box/(w['file']+'.part');box.mkdir(parents=True,exist_ok=True)
  if dest.is_file() and dest.stat().st_size==size and digest(dest)==sha:progress(size,size);return dest
  if shutil.disk_usage(box).free<size+int(w.get('unpacked') or 0)+200*1024*1024:raise Failed('Мало места на диске')
  if w['url'].startswith('gitlab:'):
   if not self.gitlab:raise Failed('Для закрытой программы нужен вход в GitLab')
   part.unlink(missing_ok=True)
   with part.open('xb') as f:self.gitlab(w['url'][7:],f)
  else:
   sdk.trusted(w['url'],True);last=None
   for n in range(4):
    if n:self.wait(1.5*n)
    try:self._pull(w['url'],part,size,progress,cancel);last=None;break
    except InterruptedError:raise
    except urllib.error.HTTPError as e:
     last=e
     if e.code in (401,403,404,410):break
     if e.code==416:part.unlink(missing_ok=True)
    except (OSError,EOFError) as e:last=e # обрыв: часть файла остаётся, продолжим с неё
   if last is not None:raise Failed('Файл пропал с сервера' if getattr(last,'code',0) in (404,410) else 'Связь прервалась. Скачанное сохранено, нажмите ещё раз')
  if part.stat().st_size!=size or digest(part)!=sha:
   part.unlink(missing_ok=True);raise Failed('Файл повреждён или подменён. Установка остановлена')
  patient(os.replace,part,dest);return dest
 def _pull(self,url,part,size,progress,cancel):
  have=part.stat().st_size if part.is_file() else 0
  if have>size:part.unlink();have=0
  if have==size:return
  h={'User-Agent':'MoiSayty/1'}
  if have:h['Range']='bytes=%d-'%have
  o=self.opener or urllib.request.build_opener(sdk.TrustedRedirect())
  with o.open(urllib.request.Request(url,headers=h),timeout=40) as r:
   if have and getattr(r,'status',200)!=206:have=0
   with part.open('ab' if have else 'wb') as f:
    while True:
     if cancel():raise InterruptedError
     b=r.read(256*1024)
     if not b:break
     have+=len(b)
     if have>size:raise Failed('Файл больше обещанного. Установка остановлена')
     f.write(b);progress(have,size)
  if have<size:raise EOFError
 # --- переносимые программы ---------------------------------------------------------
 def _unpack(self,src,to,w,progress,cancel):
  """Распаковка во временную папку рядом. Возвращает список файлов с SHA-256."""
  files={};to.mkdir(parents=True)
  if src.suffix.lower()!='.zip':
   shutil.copy2(src,to/w['exe']);return {w['exe']:digest(to/w['exe'])}
  with zipfile.ZipFile(src) as z:
   E=z.infolist();total=sum(i.file_size for i in E);done=0;seen=set()
   if len(E)>sdk.MAX_FILES or total>sdk.MAX_EXTRACT:raise Failed('Архив слишком большой')
   for i in E:
    if cancel():raise InterruptedError
    mode=i.external_attr>>16
    try:pp=sdk.parts(i.filename)
    except ValueError:raise Failed('В архиве опасное имя файла')
    key='/'.join(pp)
    if i.flag_bits&1 or stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR) or key.casefold() in seen:raise Failed('Архив устроен неправильно')
    seen.add(key.casefold());out=to.joinpath(*pp)
    if i.is_dir():out.mkdir(parents=True,exist_ok=True);continue
    out.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256()
    with z.open(i) as a,out.open('xb') as b:
     while x:=a.read(1<<20):
      if cancel():raise InterruptedError
      b.write(x);h.update(x);done+=len(x);progress(done,total)
    files[key]=h.hexdigest()
  return files
 def _state(self,i,**v):sdk._atomic_json(self.folder(i)/'state.json',v)
 def status(self,i):
  try:return json.loads((self.folder(i)/'state.json').read_text('utf8'))
  except (OSError,ValueError):return {}
 def _carry(self,old,files,new):
  """Файлы, которые человек или программа создали либо изменили в старой папке, переходят в новую."""
  n=0
  for p in old.rglob('*'):
   if not p.is_file() or p.is_symlink():continue
   k=p.relative_to(old).as_posix();q=new/k
   if k in files and (PROGRAM.search(k) or digest(p)==files[k]):continue
   if k not in files and q.exists() and PROGRAM.search(k):continue
   q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);n+=1
  return n
 def portable(self,i,w,src,progress=lambda n,t:None,cancel=lambda:False):
  box=self.folder(i);cur=box/'current';prev=box/'previous';new=box/('new-'+uuid.uuid4().hex[:8]);box.mkdir(parents=True,exist_ok=True);self.recover(i);s=self.status(i)
  if cur.is_dir() and (r:=winfo.running(cur)):raise Busy(', '.join(r))
  try:
   files=self._unpack(src,new,w,progress,cancel);exe=new.joinpath(*w['exe'].split('/'))
   if not exe.is_file() or files.get(w['exe'])!=w['exe_sha256']:raise Failed('В пакете не та программа')
   with exe.open('rb') as f:
    if f.read(2)!=b'MZ':raise Failed('В пакете не программа Windows')
   if cur.is_dir():self._carry(cur,s.get('files',{}),new)
  except zipfile.BadZipFile:shutil.rmtree(new,ignore_errors=True);raise Failed('Архив повреждён')
  except BaseException:shutil.rmtree(new,ignore_errors=True);raise
  old=box/('old-'+uuid.uuid4().hex[:8])
  self._state(i,**{**s,'step':'swap','new':new.name,'old':old.name})
  try:
   if prev.is_dir():patient(os.rename,prev,old)
   if cur.is_dir():
    try:patient(os.rename,cur,prev)
    except PermissionError:
     raise Busy('')
   patient(os.rename,new,cur)
   if digest(cur.joinpath(*w['exe'].split('/')))!=w['exe_sha256']:raise Failed('Проверка после установки не прошла')
   self._state(i,version=w['version'],package=w['sha256'],exe=w['exe'],files=files,previous={k:s[k] for k in ('version','package','exe','files') if k in s} if prev.is_dir() else None)
  except BaseException:self.recover(i);raise
  shutil.rmtree(old,ignore_errors=True)
  return cur.joinpath(*w['exe'].split('/'))
 def recover(self,i):
  """Прерванная замена: возвращает прежнюю рабочую папку. True, если пришлось чинить."""
  box=self.folder(i);s=self.status(i);cur=box/'current';prev=box/'previous'
  if s.get('step')=='back': # прерванный откат отменяется: рабочей остаётся версия, с которой он начинался
   side=box/s['new']
   if side.is_dir():
    if cur.is_dir():patient(os.rename,cur,prev)
    patient(os.rename,side,cur)
   self._state(i,**{k:v for k,v in s.items() if k not in ('step','new','old')});return True
  if s.get('step')!='swap':
   for p in box.glob('new-*'):shutil.rmtree(p,ignore_errors=True)
   return False
  new=box/s['new'];old=box/s['old']
  if not new.is_dir() and cur.is_dir() and prev.is_dir() and s.get('version'):patient(os.rename,cur,new) # новая уже встала, но проверка не закончена
  elif not new.is_dir() and cur.is_dir() and not s.get('version'):patient(os.rename,cur,new)
  if not cur.is_dir() and prev.is_dir():patient(os.rename,prev,cur)
  if old.is_dir() and not prev.is_dir():patient(os.rename,old,prev)
  shutil.rmtree(new,ignore_errors=True);self._state(i,**{k:v for k,v in s.items() if k not in ('step','new','old')});return True
 def recover_all(self):
  try:names=[p.name for p in self.root.iterdir() if (p/'state.json').is_file()]
  except OSError:return []
  return [n for n in names if self.recover(n)]
 def can_rollback(self,i):
  s=self.status(i);return bool(s.get('previous')) and ((self.folder(i)/'previous').is_dir() or (self.folder(i)/'previous-setup').is_dir())
 def rollback(self,i):
  """Прежняя версия снова рабочая, нынешняя становится прежней. Файлы человека переходят с собой."""
  box=self.folder(i);s=self.status(i);p=s.get('previous')
  if not self.can_rollback(i):raise Failed('Прежней версии нет')
  if (box/'previous-setup').is_dir():return self._setup_back(i,s)
  cur=box/'current';prev=box/'previous';side=box/('new-'+uuid.uuid4().hex[:8])
  if r:=winfo.running(cur):raise Busy(', '.join(r))
  self._carry(cur,s.get('files',{}),prev)
  self._state(i,**{**s,'step':'back','new':side.name,'old':''})
  try:patient(os.rename,cur,side)
  except PermissionError:self._state(i,**s);raise Busy('')
  patient(os.rename,prev,cur);patient(os.rename,side,prev)
  self._state(i,**p,previous={k:s[k] for k in ('version','package','exe','files') if k in s});return cur.joinpath(*p['exe'].split('/'))
 # --- программы со своим установщиком -------------------------------------------------
 def place(self,w):
  r=winfo.registry(w.get('reg'));d=Path(r['dir']) if r.get('dir') else self.programs/w['dir'];return d if d.is_dir() else self.programs/w['dir']
 def setup(self,i,w,src,cancel=lambda:False,limit=600,run=None):
  """Запускает проверенный установщик поверх прежней версии. Не получилось — возвращает прежние файлы."""
  box=self.folder(i);box.mkdir(parents=True,exist_ok=True);place=self.place(w);had=place.is_dir() and place.joinpath(*w['exe'].split('/')).is_file();before=winfo.registry(w.get('reg')).get('version','');keep=box/'previous-setup';s=self.status(i)
  if had and (r:=winfo.running(place)):raise Busy(', '.join(r))
  if w.get('inner'):
   out=box/('new-'+uuid.uuid4().hex[:8]);out.mkdir()
   with zipfile.ZipFile(src) as z,z.open(w['inner']) as a,(out/'setup.exe').open('xb') as b:shutil.copyfileobj(a,b)
   src=out/'setup.exe'
  fresh=box/('keep-'+uuid.uuid4().hex[:8])
  try:
   if had:
    if shutil.disk_usage(box).free<tree(place)*1.1:raise Failed('Мало места для резервной копии')
    shutil.copytree(place,fresh)
   code=(run or self._run)([str(src),*w['silent']],limit)
   got=winfo.registry(w.get('reg')).get('version','') if os.name=='nt' else w['version']
   ok=code==0 and self.place(w).joinpath(*w['exe'].split('/')).is_file() and (not w.get('reg') or got==w['version'])
   if not ok:
    if had:self._put_back(fresh,place);winfo.set_version(w['reg'],before) if w.get('reg') and before else None
    raise Failed('Установщик не закончил работу. Прежняя версия возвращена' if had else 'Установщик не закончил работу')
   if had:
    if keep.is_dir():shutil.rmtree(keep,ignore_errors=True)
    patient(os.rename,fresh,keep)
   self._state(i,version=w['version'],package=w['sha256'],exe=w['exe'],reg=w.get('reg'),dir=str(self.place(w)),previous=dict(version=before or s.get('version',''),exe=w['exe']) if had else None)
   return self.place(w).joinpath(*w['exe'].split('/'))
  finally:
   shutil.rmtree(fresh,ignore_errors=True)
   for p in box.glob('new-*'):shutil.rmtree(p,ignore_errors=True)
 def _run(self,args,limit):
  p=subprocess.Popen(args,cwd=str(Path(args[0]).parent))
  try:return p.wait(limit)
  except subprocess.TimeoutExpired:return -1 # чужой установщик не прерываем, но и успехом не считаем
 def _put_back(self,copy,place):
  for p in copy.rglob('*'):
   if p.is_file():
    q=place/p.relative_to(copy);q.parent.mkdir(parents=True,exist_ok=True);patient(shutil.copy2,p,q)
 def _setup_back(self,i,s):
  box=self.folder(i);place=Path(s['dir'])
  if r:=winfo.running(place):raise Busy(', '.join(r))
  now=box/('keep-'+uuid.uuid4().hex[:8]);shutil.copytree(place,now);self._put_back(box/'previous-setup',place);shutil.rmtree(box/'previous-setup',ignore_errors=True);patient(os.rename,now,box/'previous-setup')
  p=s['previous']
  if s.get('reg') and p.get('version'):winfo.set_version(s['reg'],p['version'])
  self._state(i,**{**s,'version':p.get('version',''),'package':'','previous':dict(version=s['version'],exe=s['exe'])});return place.joinpath(*s['exe'].split('/'))
 # --- один постоянный ярлык ------------------------------------------------------------
 def shortcuts(self,target):
  return [p for p,r in links.listing(self.desktop) if r['target'] and links.same(r['target'],target)] if self.desktop else []
 def shortcut(self,name,exe,icon=None,about='',old=()):
  """Оставляет ровно тот ярлык, что уже есть; создаёт, только если его нет. Ярлык прежней копии направляется на новую, а сам сохраняется в резерве."""
  if not self.desktop or os.name!='nt':return None
  if h:=self.shortcuts(exe):return h[0]
  name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','',name).strip(' .') or 'Программа';dst=Path(self.desktop)/(name+'.lnk')
  for t in old:
   for p in self.shortcuts(t):
    self.reserve(p)
    if p!=dst:p.unlink()
  if dst.exists():
   r=links.read(dst)
   if r and r['target'] and Path(r['target']).is_file() and not links.same(r['target'],exe) and not any(links.same(r['target'],t) for t in old):dst=Path(self.desktop)/(name+' (Мои сайты).lnk')
  return links.write(dst,exe,icon,about=about)
 def reserve(self,p):
  d=self.home/'ShortcutBackup'/time.strftime('%Y%m%d-%H%M%S');d.mkdir(parents=True,exist_ok=True);q=d/(uuid.uuid4().hex[:6]+'-'+p.name);shutil.copy2(p,q)
  if digest(p)!=digest(q):raise Failed('Не удалось сохранить прежний ярлык')
  return q
 def tidy(self,before,place):
  """После обновления чужой установщик снова выкладывает ярлыки, которых на столе не было. Возвращает стол к прежнему виду."""
  n=0
  for p,r in links.listing(self.desktop) if self.desktop else []:
   if p.name not in before and r['target'] and links.inside(r['target'],place):p.unlink();n+=1
  return n
