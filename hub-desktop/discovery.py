"""Read-only Windows app inventory and reversible, explicitly selected desktop shortcuts."""
import os,sys,re,json,hashlib,shutil,uuid,subprocess,base64,time
from pathlib import Path
ALIASES={
 'money':['mymoney','моиденьги','мойденьги'],'ilife':['ilife','ilifelite','ilifedesktop'],
 'polka':['геометрияполки','moepolka','shelfgeometry'],'topsecret':['mytopsecret','моесекреты'],
 'oldbook':['oldbook95','oldbook'],'cows':['моекоровы','moecows','moekorovy'],
 'grabber':['moegrabber','моеgrabber','моеgrаббер','мойграббер'],
 'nakleyki':['moenakleyki','моенаклейки'],'gorod':['moegorod','моегород','belleepoque','belleépoque'],
 'limity':['moelimity','моелимиты'],'memy':['moememy','моемемы'],'lenta':['moelenta','моелента'],
 'novelly':['moenovelly','моеновеллы'],'anubis':['anubis','анубис'],'podpiski':['moepodpiski','моеподписки'],
 'ochistka':['moeochistka','мояочистка','moeochischenie'],'oblako':['moeoblako','моеоблако'],
 'hub':['moesayty','moesites','моиcайты','моесайты','моисайты'],
 'godot':['superhorror','superhorror16bit'],'terminalkvest':['terminalkvest','терминалквест'],
 'allegro':['allegro','аллегро'],'medieval':['medievalidle'],'marscolony':['marscolony'],
 'anlimited':['anlimited','анлимитед'],'retro':['moeretro','моеретро'],'comics':['ipadcomics','moecomics'],
 'youtube':['moeyoutube','мойyoutube','moeyoutubeserver'],'klik':['klik','клик'],'bookplus':['bookplus','book+','книгиplus'],
 'ai-center':['aicenter','аицентр','aiцентр'],'ai-bridge':['aibridge'],'toadmeet':['toadmeet','местовстречиотжабитьнельзя'],
 'iArchive':['iarchive'],'iDevices':['idevices'],'iMaterial':['imaterial'],'iDirector':['idirector'],
 'iCouncil':['icouncil'],'iTester':['itester'],'iEpoch':['iepoch']}
BAD=re.compile(r'(?i)(?:^|[ _.-])(unins\d*|uninstall|setup|install|installer|update|updater|crashpad|crashreport|repair|redist|uninstallhelper|vc_redist)(?:$|[ _.-])')
WRAPPERS={'cmd.exe','powershell.exe','pwsh.exe','explorer.exe','rundll32.exe','wscript.exe','cscript.exe','msiexec.exe','regsvr32.exe','schtasks.exe','conhost.exe','control.exe','mmc.exe','python.exe','pythonw.exe','node.exe'}
def norm(s):
 import unicodedata
 s=unicodedata.normalize('NFKD',str(s).casefold())
 return ''.join(c for c in s if c.isalnum())
def canon(s):
 s=Path(str(s)).stem if str(s).lower().endswith(('.exe','.lnk')) else str(s)
 return norm(re.sub(r'(?i)[ _.-]+(?:v?\d+(?:\.\d+)*)(?:[-_ ](?:alpha|beta))?$','',s))
def file_key(p):
 # Windows shell shortcuts may return the long path while Python's TEMP is
 # represented with an 8.3 alias. Use a single canonical key for both.
 path=os.path.abspath(str(p))
 if os.name=='nt' and not path.startswith(('\\\\','//')):
  try:path=str(Path(path).resolve(strict=False))
  except (OSError,ValueError):pass
 return os.path.normcase(path).casefold()
def good_exe(path):
 try:
  p=Path(os.path.expandvars(str(path).strip().strip('"')))
  if str(p).startswith(('\\\\','//')) or not p.is_absolute() or p.suffix.lower()!='.exe' or p.name.casefold() in WRAPPERS or BAD.search(p.stem) or re.search(r'(?i)(setup|installer|unins\d*)$',p.stem):return None
  if p.stem.casefold() in ('hub','personalhub'):return None
  if p.is_file() and not p.is_symlink():return p.resolve()
 except (OSError,ValueError):pass
 return None
def match_id(name,target,apps):
 # Exact canonical name or strong, explicit executable alias; never fuzzy substring.
 names={canon(name),canon(Path(target).name)}
 hits=[]
 for a in apps:
  if a['id'].startswith('local-'):continue
  alias={norm(x) for x in ALIASES.get(a['id'],[])}
  # Short generic catalogue names must not accidentally match unrelated Windows utilities.
  if a['id'] not in {'hub','retro','comics','youtube','money','topsecret','limity','lenta','oblako','iArchive','iDevices','iMaterial','iDirector','iCouncil','iTester','iEpoch'}:alias.add(norm(a['name']))
  if names & alias:hits.append(a['id'])
 return hits[0] if len(hits)==1 else None
def local_id(target):return 'local-'+hashlib.sha256(file_key(target).encode()).hexdigest()[:20]
def ps_json(script,timeout=35):
 if os.name!='nt':return None
 enc=base64.b64encode(script.encode('utf-16le')).decode()
 flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 ps=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
 p=subprocess.run([str(ps),'-NoLogo','-NoProfile','-NonInteractive','-EncodedCommand',enc],capture_output=True,timeout=timeout,creationflags=flags)
 if p.returncode:raise OSError('Windows не смог прочитать ярлыки.')
 return json.loads(p.stdout.decode('utf-8-sig'))
def desktop_path():
 if os.name!='nt':return None
 # Known folder resolution follows OneDrive / redirected Desktop; not a guessed path.
 import ctypes
 from ctypes import wintypes
 class GUID(ctypes.Structure):_fields_=[('Data1',wintypes.DWORD),('Data2',wintypes.WORD),('Data3',wintypes.WORD),('Data4',ctypes.c_ubyte*8)]
 g=GUID.from_buffer_copy(uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641').bytes_le)
 p=ctypes.c_wchar_p()
 f=ctypes.windll.shell32.SHGetKnownFolderPath;f.argtypes=[ctypes.POINTER(GUID),wintypes.DWORD,wintypes.HANDLE,ctypes.POINTER(ctypes.c_wchar_p)];f.restype=ctypes.c_long
 if f(ctypes.byref(g),0,None,ctypes.byref(p))!=0:raise OSError('Не удалось определить рабочий стол Windows.')
 try:return Path(p.value)
 finally:
  ctypes.windll.ole32.CoTaskMemFree.argtypes=[ctypes.c_void_p];ctypes.windll.ole32.CoTaskMemFree(ctypes.cast(p,ctypes.c_void_p))
def read_links():
 # WScript only reads existing LNK properties; no shortcut or app is executed.
 # The COM known-folder path is also the path used by the reversible importer.
 # .NET's DesktopDirectory can differ on redirected or freshly initialised profiles.
 try:personal=desktop_path()
 except OSError:personal=None
 resolved="'" + str(personal).replace("'", "''") + "'" if personal else "[Environment]::GetFolderPath('DesktopDirectory')"
 script="$personalDesktop="+resolved+"\n"+r"""
$ErrorActionPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$roots=@(
 @{path=$personalDesktop;kind='desktop';deep=$false},
 @{path=[Environment]::GetFolderPath('CommonDesktopDirectory');kind='public';deep=$false},
 @{path=[Environment]::GetFolderPath('Programs');kind='start';deep=$true},
 @{path=[Environment]::GetFolderPath('CommonPrograms');kind='start';deep=$true})
$w=New-Object -ComObject WScript.Shell
$out=@()
foreach($r in $roots) {
 if(-not $r.path){continue}
 $fs=if($r.deep){Get-ChildItem -LiteralPath $r.path -Filter '*.lnk' -File -Force -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1500}else{Get-ChildItem -LiteralPath $r.path -Filter '*.lnk' -File -Force -ErrorAction SilentlyContinue | Select-Object -First 500}
 foreach($f in $fs){
  try{$s=$w.CreateShortcut($f.FullName);if($s.TargetPath){$out+=@{name=$f.BaseName;target=$s.TargetPath;shortcut=$f.FullName;source=$r.kind;working=$s.WorkingDirectory;args=$s.Arguments}}}catch{}
 }
}
ConvertTo-Json -InputObject @($out) -Compress -Depth 4
"""
 return ps_json(script,45) or []
def registry_rows():
 import winreg
 out=[];key=r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
 for root,view in ((winreg.HKEY_CURRENT_USER,0),(winreg.HKEY_LOCAL_MACHINE,winreg.KEY_WOW64_64KEY),(winreg.HKEY_LOCAL_MACHINE,winreg.KEY_WOW64_32KEY)):
  try:
   with winreg.OpenKey(root,key,0,winreg.KEY_READ|view) as base:
    for i in range(min(winreg.QueryInfoKey(base)[0],5000)):
     try:
      with winreg.OpenKey(base,winreg.EnumKey(base,i)) as k:
       def val(n,default=''):
        try:return winreg.QueryValueEx(k,n)[0]
        except OSError:return default
       name=str(val('DisplayName'));location=str(val('InstallLocation'));ico=str(val('DisplayIcon'))
       if not name or val('SystemComponent',0)==1 or val('ReleaseType') in ('Update','Hotfix','Security Update'):continue
       out.append(dict(name=name,location=location,icon=ico,version=str(val('DisplayVersion')),source='registry'))
     except OSError:continue
  except OSError:pass
 return out
def target_registry(row,apps):
 icon=row.get('icon','').strip()
 # Windows display icon may be quoted and end with a resource index; do not run registry commands.
 m=re.match(r'^"([^"]+\.exe)"(?:\s*,\s*-?\d+)?$',icon,re.I)
 target=m.group(1) if m else re.sub(r',\s*-?\d+\s*$','',icon)
 p=good_exe(target)
 if p:return p
 loc=Path(os.path.expandvars(row.get('location','').strip('"')))
 if str(loc).startswith(('\\\\','//')) or not loc.is_absolute() or not loc.is_dir():return None
 try:
  choices=[q for f in list(loc.iterdir())[:350] if (q:=good_exe(f))]
  matched=[f for f in choices if canon(f.name)==canon(row['name']) or match_id(row['name'],f,apps) and match_id(f.stem,f,apps)==match_id(row['name'],f,apps)]
  return matched[0] if len(matched)==1 else choices[0] if len(choices)==1 else None
 except OSError:return None
def portable_rows(roots,apps,known_only=True):
 out=[];visited=0
 for root in roots:
  try:
   root=Path(root)
   if not root.is_dir() or root.is_symlink():continue
   # bounded, shallow traversal; no entire disk scan.
   for base,dirs,files in os.walk(root,followlinks=False):
    visited+=1
    if visited>1500:return out
    rel=Path(base).relative_to(root)
    dirs[:]=[d for d in dirs[:150] if not (Path(base)/d).is_symlink() and not d.startswith('.') and d.lower() not in ('runtime','node_modules','windows','appdata','data','cache','resources','assets')]
    if len(rel.parts)>=2:dirs[:]=[]
    for name in files[:300]:
     p=good_exe(Path(base)/name)
     if p and (not known_only or match_id(p.stem,p,apps)):
      out.append(dict(name=p.stem,target=str(p),source='folder'))
      if len(out)>=500:return out
  except OSError:pass
 return out
def assemble(apps,links,registries=(),extra=(),desktop=None):
 result={}
 def add(row):
  p=good_exe(row.get('target',''))
  if not p:return
  aid=match_id(row.get('name',''),p,apps);key=file_key(p)
  name=next((a['name'] for a in apps if a['id']==aid),row.get('name') or p.stem)
  c=result.setdefault(key,dict(id=aid or local_id(p),known=bool(aid),name=name,target=str(p),source=row['source'],version='',shortcut='',desktop_links=[],working='',args=''))
  if row.get('version'):c['version']=row['version']
  if row.get('shortcut') and not c['shortcut']:
   try:
    link=Path(row['shortcut'])
    if link.is_file() and not link.is_symlink() and link.suffix.lower()=='.lnk':
     c['shortcut']=str(link);c['shortcut_sha256']=digest(link);c['working']=row.get('working','');c['args']=row.get('args','')
   except OSError:pass
  if row.get('source')=='desktop' and desktop:
   try:
    f=Path(row['shortcut'])
    if f.parent.resolve()==Path(desktop).resolve() and f.suffix.lower()=='.lnk' and f.is_file() and not f.is_symlink():
     c['desktop_links'].append(dict(path=str(f),sha256=digest(f)))
   except (OSError,ValueError):pass
 for link in links:add(link)
 for row in registries:
  p=target_registry(row,apps)
  if p:add(dict(row,target=str(p)))
 for row in extra:add(row)
 return sorted(result.values(),key=lambda c:(not c['known'],c['name'].casefold(),c['target'].casefold()))
def scan(apps,extra_folder=None):
 if os.name!='nt':return []
 try:desk=desktop_path()
 except OSError:desk=None
 try:links=read_links()
 except (OSError,subprocess.TimeoutExpired,ValueError):links=[]
 roots=[Path(os.environ.get('LOCALAPPDATA',''))/'Programs',Path.home()/'Downloads']
 # Program Files known suite paths; registry/shortcuts cover other installations.
 for var in ('ProgramFiles','ProgramFiles(x86)'):
  if os.environ.get(var):roots.append(Path(os.environ[var])/'FluentDesktop')
 extra=portable_rows(roots,apps)
 if extra_folder:extra+=portable_rows([extra_folder],apps,known_only=False)
 return assemble(apps,links,registry_rows(),extra,desk)
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic_json(path,data):
 tmp=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
 try:
  tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8');os.replace(tmp,path)
 finally:tmp.unlink(missing_ok=True)
def make_entry(home,c):
 p=good_exe(c['target'])
 if not p:raise FileNotFoundError('Исполняемый файл больше не найден.')
 e=dict(mode='exe',path=str(p),target=str(p),imported=True,version=c.get('version',''))
 if c.get('shortcut'):
  src=Path(c['shortcut'])
  if not src.is_file() or src.is_symlink() or src.suffix.lower()!='.lnk':raise FileNotFoundError('Выбранный ярлык больше не существует.')
  if src.is_file() and not src.is_symlink() and src.suffix.lower()=='.lnk':
   if digest(src)!=c.get('shortcut_sha256'):raise ValueError('Ярлык изменился после обнаружения.')
   root=Path(home)/'Launchers';root.mkdir(parents=True,exist_ok=True)
   d=root/(uuid.uuid4().hex+'.lnk')
   shutil.copy2(src,d)
   if digest(src)!=c.get('shortcut_sha256') or digest(d)!=c.get('shortcut_sha256'):d.unlink(missing_ok=True);raise OSError('Не удалось сохранить ярлык.')
   e.update(mode='shortcut',path=str(d),target=str(p))
 return e
def hide_link(home,record,aid,desktop):
 # Create and verify restoration data before removing the original LNK. Never touch EXE/data.
 link=Path(record['path']);desktop=Path(desktop).resolve()
 if link.parent.resolve()!=desktop or link.suffix.lower()!='.lnk' or link.is_symlink() or not link.is_file() or link.stem.casefold()=='hub':raise ValueError('Разрешены только выбранные личные ярлыки .lnk.')
 sha=digest(link)
 if sha!=record['sha256']:raise ValueError('Ярлык изменился после обнаружения.')
 root=Path(home)/'HiddenDesktop'/uuid.uuid4().hex;root.mkdir(parents=True,exist_ok=False)
 backup=root/'shortcut.lnk';shutil.copy2(link,backup)
 if digest(backup)!=sha:raise OSError('Резервная копия не прошла проверку.')
 r=dict(app_id=aid,original=str(link),sha256=sha,status='pending',name=link.name)
 atomic_json(root/'record.json',r)
 if digest(link)!=sha:raise OSError('Ярлык изменился; оригинал оставлен.')
 link.unlink()
 r['status']='hidden';atomic_json(root/'record.json',r)
 return r
def saved_links(home,aid=None):
 out=[]
 for f in (Path(home)/'HiddenDesktop').glob('*/record.json'):
  try:
   r=json.loads(f.read_text('utf8'))
   if r.get('status') in ('pending','hidden') and (aid is None or r.get('app_id')==aid):out.append((f,r))
  except (OSError,ValueError):continue
 return out
def restore_links(home,desktop,aid=None):
 failures=[];restored=0;desktop=Path(desktop).resolve()
 for f,r in saved_links(home,aid):
  try:
   name=r['name']
   if Path(name).name!=name or '/' in name or '\\' in name or not name.lower().endswith('.lnk'):raise ValueError('Некорректное имя ярлыка')
   backup=f.parent/'shortcut.lnk'
   if digest(backup)!=r['sha256']:raise ValueError('Контрольная сумма копии не совпадает.')
   dst=desktop/name
   if dst.exists() and dst.is_file() and not dst.is_symlink() and digest(dst)==r['sha256']:pass
   else:
    # Never overwrite a shortcut created in the meantime; use alternate filename.
    i=0
    while dst.exists() or dst.is_symlink():
     i+=1;dst=desktop/(Path(name).stem+' (Hub '+str(i)+').lnk')
    with backup.open('rb') as src,dst.open('xb') as out:shutil.copyfileobj(src,out)
    if digest(dst)!=r['sha256']:raise OSError('Восстановление не прошло проверку.')
   r['status']='restored';r['restored_to']=str(dst);atomic_json(f,r);restored+=1
  except (OSError,ValueError,KeyError) as e:failures.append(str(r.get('name','Ярлык'))+': '+str(e))
 return restored,failures
if __name__=='__main__' and '--restore-all' in sys.argv:
 home=Path(os.environ['LOCALAPPDATA'])/'Hub'
 try:
  n,errors=restore_links(home,desktop_path())
  sys.exit(1 if errors else 0)
 except Exception:sys.exit(1)
