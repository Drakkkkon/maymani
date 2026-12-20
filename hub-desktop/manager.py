"""Verified package downloads and non-destructive portable installs."""
import hashlib, os, re, shutil, stat, tempfile, urllib.request, uuid, zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
MAX_DOWNLOAD=1024**3
MAX_EXTRACT=3*1024**3
MAX_FILES=30000
HOSTS={'github.com','raw.githubusercontent.com','drakkkkon.github.io','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com','media.githubusercontent.com'}
RESERVED={'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}
def safe_id(x):
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,70}',str(x)):raise ValueError('Некорректный идентификатор')
 return str(x)
def trusted(url,initial=False):
 p=urlparse(url);host=(p.hostname or '').lower()
 if p.scheme!='https' or host not in HOSTS or p.username or p.password or p.port not in (None,443):
  raise ValueError('Неподдерживаемый адрес загрузки')
 if initial:
  if host in ('github.com','raw.githubusercontent.com') and not p.path.lower().startswith('/drakkkkon/'):
   raise ValueError('Ссылка должна вести на репозиторий владельца')
  if host not in {'github.com','raw.githubusercontent.com','drakkkkon.github.io'}:raise ValueError('Недопустимый источник')
 return url
class TrustedRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  trusted(newurl)
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def release_supported(r):
 try:
  return bool(re.fullmatch(r'[0-9a-fA-F]{64}',str(r.get('sha256',''))) and 0<int(r.get('size',0))<=MAX_DOWNLOAD and Path(r.get('file','')).suffix.lower() in ('.exe','.zip'))
 except (ValueError,TypeError):return False
def download(home,url,r,progress=lambda n,t:None,cancel=lambda:False,opener=None):
 if not release_supported(r):raise ValueError('Нет размера, SHA-256 или поддерживаемого формата.')
 trusted(url,True)
 name=Path(r['file']).name
 if name!=r['file'] or len(parts(name))!=1:raise ValueError('Недопустимое имя')
 digest=r['sha256'].lower();size=int(r['size']);cache=Path(home)/'Downloads'/digest;cache.mkdir(parents=True,exist_ok=True);dest=cache/name
 if dest.is_file() and dest.stat().st_size==size:
  with dest.open('rb') as f:
   if hashlib.file_digest(f,'sha256').hexdigest()==digest:progress(size,size);return dest
 partial=cache/(uuid.uuid4().hex+'.part');opener=opener or urllib.request.build_opener(TrustedRedirect())
 try:
  with opener.open(urllib.request.Request(url,headers={'User-Agent':'Hub/0.4'}),timeout=35) as src,partial.open('xb') as out:
   total=0;h=hashlib.sha256()
   while True:
    if cancel():raise InterruptedError('Загрузка отменена')
    chunk=src.read(256*1024)
    if not chunk:break
    total+=len(chunk)
    if total>size:raise ValueError('Файл больше указанного размера')
    out.write(chunk);h.update(chunk);progress(total,size)
   if total!=size or h.hexdigest()!=digest:raise ValueError('Размер или SHA-256 не совпадает; запуск заблокирован')
  os.replace(partial,dest);return dest
 finally:
  partial.unlink(missing_ok=True)
def parts(name):
 if '\\' in name or '\x00' in name:raise ValueError('Недопустимый путь в ZIP')
 p=PurePosixPath(name)
 if p.is_absolute() or not p.parts:raise ValueError('Недопустимый путь в ZIP')
 for x in p.parts:
  if x in ('..','.') or any(c in x for c in ':*?"<>|') or x[-1:] in ('.',' ') or x.split('.')[0].upper() in RESERVED:raise ValueError('Недопустимый путь в ZIP')
 return p.parts
def unpack(home,aid,release,archive,progress=lambda n,t:None,cancel=lambda:False):
 aid=safe_id(aid);v=re.sub(r'[^0-9A-Za-z._-]','_',str(release.get('v','version')))[:90].strip('.') or 'version'
 root=Path(home)/'Installed'/aid;root.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.staging-',dir=root));dest=root/(v+'-'+release.get('sha256','')[:10]+'-'+uuid.uuid4().hex[:8])
 try:
  with zipfile.ZipFile(archive) as z:
   entries=z.infolist();total=sum(i.file_size for i in entries)
   if len(entries)>MAX_FILES or total>MAX_EXTRACT:raise ValueError('Архив превышает допустимый размер')
   seen={};done=0
   for i in entries:
    if cancel():raise InterruptedError('Установка отменена')
    pp=parts(i.filename);key='/'.join(pp).casefold()
    mode=i.external_attr>>16
    if (i.flag_bits&1) or stat.S_ISLNK(mode) or (stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR)):raise ValueError('Неподдерживаемая запись ZIP')
    if key in seen:raise ValueError('Повторяющийся путь ZIP')
    seen[key]=i.is_dir()
    out=stage.joinpath(*pp)
    if i.is_dir():out.mkdir(parents=True,exist_ok=True);continue
    out.parent.mkdir(parents=True,exist_ok=True)
    with z.open(i) as src,out.open('xb') as f:
     while True:
      if cancel():raise InterruptedError('Установка отменена')
      buf=src.read(256*1024)
      if not buf:break
      f.write(buf);done+=len(buf);progress(done,total)
   all_exe=sorted((p.relative_to(stage) for p in stage.rglob('*') if p.is_file() and p.suffix.lower()=='.exe' and not re.search(r'(?i)(unins|uninstall|crashpad|crashreport|vc_redist|dxsetup|updater|update-helper)',p.name)),key=lambda p:(len(p.parts),str(p).casefold()))
   if not all_exe:raise ValueError('В архиве нет исполняемых файлов Windows')
  stage.rename(dest)
  return dest,[dest/p for p in all_exe]
 except BaseException:
  shutil.rmtree(stage,ignore_errors=True);raise
def version_key(s):
 # Numeric version ordering; alpha/beta/rc are below same final version.
 m=re.match(r'^(\d+(?:\.\d+)*)(.*)$',str(s))
 if not m:return None
 nums=tuple(int(n) for n in m.group(1).split('.'))
 suffix=m.group(2).lower()
 tier=0 if 'alpha' in suffix else 1 if 'beta' in suffix else 2 if 'rc' in suffix else 3 if not suffix else -1
 return (nums+(0,)*max(0,4-len(nums)),tier,suffix)
def available_update(entry,r):
 if not entry or not r or not entry.get('version') or not release_supported(r):return False
 a=version_key(entry['version']);b=version_key(r.get('v',''))
 return a is not None and b is not None and b>a
