"""Hub SDK 1.0 — local event protocol and verified GitHub updates (stdlib only).
No telemetry, automatic network reporting or application data access.
"""
import hashlib, json, os, re, time, uuid, sys, urllib.request
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
SDK_VERSION="1.0.0"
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

def read_manifest(url,opener=None):
 """Limit remote JSON and redirects to the same allowlist as package downloads."""
 trusted(url,True)
 opener=opener or urllib.request.build_opener(TrustedRedirect())
 with opener.open(urllib.request.Request(url,headers={'User-Agent':'HubSDK/'+SDK_VERSION}),timeout=15) as response:
  raw=response.read(65537)
 if len(raw)>65536:raise ValueError('Манифест слишком большой')
 data=json.loads(raw)
 if not isinstance(data,dict):raise ValueError('Некорректный манифест')
 return data

def manifest_release(data,filename,version=None):
 """Turn a manifest into a strictly verified release descriptor."""
 v=data.get('version','')
 if not isinstance(v,str) or not re.fullmatch(r'\d{1,6}\.\d{1,6}\.\d{1,6}',v):raise ValueError('Некорректный номер версии')
 if version is not None and v!=version:raise ValueError('Версия пакета не совпадает')
 r=dict(v=v,file=filename,sha256=data.get('sha256'),size=data.get('size'))
 if type(r['size']) is not int or not release_supported(r) or len(parts(filename))!=1:raise ValueError('Нет проверяемого файла в манифесте')
 return r

def home_path():
 return Path(os.getenv('HUB_NOTIFY_ROOT') or Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'Hub')

def _atomic_json(path,data):
 path=Path(path)
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.parent/(uuid.uuid4().hex+'.tmp')
 try:
  with tmp.open('x',encoding='utf8') as f:
   json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
  os.replace(tmp,path)
 finally:tmp.unlink(missing_ok=True)

def notify(root,source,title,message):
 """Backwards-compatible local, per-user notification queue. No network."""
 try:
  payload=dict(id=uuid.uuid4().hex,source=safe_id(source),title=str(title)[:200],message=str(message)[:4000],timestamp=time.time())
  _atomic_json(Path(root)/'notifications'/(payload['id']+'.json'),payload)
  return payload
 except (OSError,ValueError,TypeError):return None

OPS={'launch','process_exit','installer','update_check','update_install','catalog_sync','uncaught','background_task','startup','shutdown'}
ERRORS={'OSError','FileNotFoundError','PermissionError','TimeoutError','ConnectionError','ConnectionRefusedError','ValueError','TypeError','RuntimeError','IndexError','KeyError','MemoryError','ImportError','ModuleNotFoundError','JSONDecodeError','HTTPError','URLError','SSLError','CalledProcessError','Exception','AbnormalExit'}
DIAG_SCHEMA=1
DIAG_FIELDS={'schema','id','timestamp','app_id','app_version','sdk_version','operation','error_type','exit_code'}

def diagnostics_enabled(root=None):
 try:
  p=Path(root or home_path())/'diagnostics-settings.json'
  if not p.exists():return True
  if p.is_symlink() or p.stat().st_size>4096:return False
  return json.loads(p.read_text('utf8')).get('enabled') is True
 except (OSError,ValueError,TypeError,AttributeError):return False

def set_diagnostics_enabled(root,enabled):
 _atomic_json(Path(root)/'diagnostics-settings.json',{'enabled':bool(enabled)})

def safe_version(v):
 v=str(v or '')
 return v if re.fullmatch(r'\d{1,6}(?:\.\d{1,6}){1,3}(?:-(?:alpha|beta|rc)(?:[.\d]{0,6}))?',v) else ''

def _record_valid(d):
 if not isinstance(d,dict) or set(d)!=DIAG_FIELDS:return False
 if type(d['schema']) is not int or d['schema']!=DIAG_SCHEMA:return False
 if not isinstance(d['id'],str) or not re.fullmatch(r'[0-9a-f]{32}',d['id']):return False
 if not isinstance(d['app_id'],str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,70}',d['app_id']):return False
 if not isinstance(d['app_version'],str) or safe_version(d['app_version'])!=d['app_version']:return False
 if not isinstance(d['sdk_version'],str) or safe_version(d['sdk_version'])!=d['sdk_version'] or not d['sdk_version']:return False
 if not isinstance(d['operation'],str) or d['operation'] not in OPS:return False
 if not isinstance(d['error_type'],str) or d['error_type'] not in ERRORS:return False
 if type(d['timestamp']) not in (int,float) or not 0<d['timestamp']<4102444800:return False
 return d['exit_code'] is None or type(d['exit_code']) is int and -2147483648<=d['exit_code']<=4294967295

def report_error(app_id,version,operation,error=None,exit_code=None,root=None):
 """Record allowlisted metadata only; exception messages/paths/tracebacks are NEVER persisted.
 The app opts out with the shared settings file; reporting cannot break app execution.
 """
 try:
  root=Path(root or home_path())
  if not diagnostics_enabled(root):return None
  if operation not in OPS:return None
  et='AbnormalExit' if error is None and exit_code is not None else type(error).__name__ if error is not None else 'Exception'
  if et not in ERRORS:et='Exception'
  record=dict(schema=DIAG_SCHEMA,id=uuid.uuid4().hex,timestamp=time.time(),app_id=safe_id(app_id),
              app_version=safe_version(version),sdk_version=SDK_VERSION,operation=operation,error_type=et,
              exit_code=exit_code if type(exit_code) is int and -2147483648<=exit_code<=4294967295 else None)
  if not _record_valid(record):return None
  directory=root/'diagnostics'
  _atomic_json(directory/(record['id']+'.json'),record)
  # Bounded retention: only files written in this protocol, not other user files.
  try:
   records=read_diagnostics(root,limit=1000)
   for old in records[200:]:
    p=directory/(old['id']+'.json')
    if not p.is_symlink():p.unlink(missing_ok=True)
  except OSError:pass
  return record
 except (OSError,ValueError,TypeError):return None

def read_diagnostics(root=None,limit=200):
 """Read a bounded, strictly validated local diagnostic inbox."""
 root=Path(root or home_path());directory=root/'diagnostics';items=[]
 try:
  if directory.is_symlink():return []
  for p in directory.glob('*.json'):
   try:
    if p.is_symlink() or not p.is_file() or p.stat().st_size>4096:continue
    d=json.loads(p.read_text('utf8'))
    if _record_valid(d) and p.stem==d['id']:items.append(d)
   except (OSError,ValueError,TypeError):continue
 except OSError:return []
 return sorted(items,key=lambda d:(d['timestamp'],d['id']),reverse=True)[:max(0,min(int(limit),1000))]

def export_report(records):
 """Export exactly the reviewed, validated data; nothing is uploaded."""
 records=list(records)[:200]
 if any(not _record_valid(d) for d in records):raise ValueError('Некорректная запись диагностики')
 return json.dumps({'format':'hub-diagnostics/1','records':records},ensure_ascii=False,indent=2,allow_nan=False)

def install_error_hook(app_id,version,root=None):
 """Forward unhandled Python exceptions to the local inbox and preserve previous hook."""
 previous=sys.excepthook
 def hook(typ,value,tb):
  if not isinstance(value,(KeyboardInterrupt,SystemExit)):
   report_error(app_id,version,'uncaught',error=value,root=root)
  previous(typ,value,tb)
 sys.excepthook=hook
 return previous

