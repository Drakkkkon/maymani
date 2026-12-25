"""Что показать человеку: программы из указателя, найденные на компьютере и закрытые. Без окна и без сети.
Настройки остаются в прежнем hub.json, поэтому возврат к прежнему Hub ничего не теряет."""
import json,os
from pathlib import Path
import hub_sdk as sdk
import links,winfo
from channel import fits
from installer import digest
CLASSIC=dict(id='classic-studio',name='Classic Studio',kind='app',about='Среда, в которой собираются ваши программы.',local={'dir':'ClassicStudio','exe':'ClassicStudio.exe'})
HIDDEN={'hub','MySites'}
class Library:
 def __init__(self,home,channel,installer,build=None,arch=None):
  self.home=Path(home);self.cfg=self.home/'hub.json';self.channel=channel;self.ins=installer;self.build=winfo.build() if build is None else build;self.arch=winfo.arch() if arch is None else arch;self.private=[];self.load()
 def load(self):
  self.state={'dark':None,'installed':{},'background':False,'sync_on_start':True,'local_apps':{}}
  try:
   d=json.loads(self.cfg.read_text('utf8'))
   if isinstance(d,dict):self.state.update(d)
  except (OSError,ValueError):pass
  for k in ('installed','local_apps'):
   if not isinstance(self.state.get(k),dict):self.state[k]={}
 def save(self):
  self.home.mkdir(parents=True,exist_ok=True);t=self.cfg.with_suffix('.tmp');t.write_text(json.dumps(self.state,ensure_ascii=False,indent=2),'utf8');os.replace(t,self.cfg)
 # --- где стоит и какая версия ---
 def entry(self,i):
  e=self.state['installed'].get(i) or {};p=e.get('target') if e.get('mode')=='shortcut' else e.get('path');return (Path(p),e) if p and e.get('mode') in ('exe','shortcut') and Path(p).is_file() else (None,e)
 def place(self,a,w=None,exe=None):
  w=w or a.get('windows') or a.get('local') or {}
  if not w.get('dir'):return None
  p=self.ins.place(w).joinpath(*(exe or w['exe']).split('/'));return p if p.is_file() else None
 def exe(self,a):
  i=a['id'];w=a.get('windows') or {}
  if w.get('type')=='portable':
   s=self.ins.status(i);p=self.ins.folder(i)/'current'
   if s.get('exe') and (q:=p.joinpath(*s['exe'].split('/'))).is_file():return q
  return self.place(a) or self.entry(i)[0]
 def _sha(self,p):
  """SHA-256 программы считается один раз, пока файл не изменился."""
  t=p.stat();k=str(p);c=self.state.setdefault('prints',{});v=c.get(k)
  if not v or v[0]!=t.st_size or v[1]!=t.st_mtime_ns:v=c[k]=[t.st_size,t.st_mtime_ns,digest(p)]
  return v[2]
 def version(self,a,exe):
  """Номер по настоящим байтам, затем по записи Windows, свойствам файла и имени папки. Не вышло — пусто, без догадок."""
  w=a.get('windows') or a.get('local') or {}
  if w.get('type')=='portable':
   if v:=(w.get('known') or {}).get(self._sha(exe)):return v
   if links.inside(exe,self.ins.folder(a['id'])/'current'):return self.ins.status(a['id']).get('version','')
   return winfo.path_version(exe)
  r=winfo.registry(w.get('reg'))
  if a['id']=='ilife':r={} # iLife обновляет себя сама, поэтому верим файлу
  return r.get('version') or winfo.file_version(exe) or self.entry(a['id'])[1].get('version','') or winfo.path_version(exe)
 # --- карточки ---
 def apps(self):
  if self.channel.data is None:self.channel.load()
  seen=set();out=[]
  for a in [*self.channel.data['apps'],*self.private,CLASSIC]:
   if a['id'] not in seen and a['id'] not in HIDDEN:seen.add(a['id']);out.append(a)
  return out
 def app(self,i):return next((c for c in self.cards(True) if c['id']==i),None)
 def cards(self,phone=None):
  """Одна карточка на программу. Телефонные и iPad-программы видны, только если это включено."""
  phone=self.state.get('show_phone',False) if phone is None else phone;out=[];taken=set()
  for a in self.apps():
   w=a.get('windows');ok=fits(w,self.build,self.arch)
   if a.get('members'):
    base=self.place(a);v=self.version(a,base) if base else ''
    for m in a['members']:
     p=self.place(a,exe=m['exe']);taken.add(str(p).casefold())
     out.append(dict(id=m['id'],pack=a['id'],name=m['name'],about=m['about'],kind='app',site=None,exe=p,version=v if p else '',app=a,can=ok,where='Windows'))
    continue
   p=self.exe(a);taken.add(str(p).casefold())
   if not p and not ok and not a.get('site') and not phone:continue
   if not p and a.get('local') and not a.get('site') and not (phone and (a.get('android') or a.get('ipad'))):continue
   out.append(dict(id=a['id'],pack=a['id'],name=a['name'],about=a['about'],kind=a['kind'],site=a.get('site'),exe=p,version=self.version(a,p) if p else '',app=a,can=ok,where='Windows' if w or p else 'Сайт' if a.get('site') else 'Android' if a.get('android') else 'iPad'))
  known={c['id'] for c in out}
  for i,l in self.state['local_apps'].items():
   p,_=self.entry(i)
   if p and str(p).casefold() not in taken and i not in known and not winfo.trial(p):out.append(dict(id=i,pack=i,name=l.get('name') or p.stem,about='Программа этого компьютера.',kind='app',site=None,exe=p,version='',app={},can=False,where='Windows',own=True))
  return sorted(out,key=lambda c:(not c['exe'],c['name'].casefold().replace('ё','е')))
 def newer(self,c):
  w=c['app'].get('windows') or {}
  if not c['exe'] or not c['can'] or not c['version'] or w.get('self'):return False
  a=sdk.version_key(c['version']);b=sdk.version_key(w['version']);return bool(a and b and b>a)
 def updates(self):
  """Только то, что стоит здесь, подходит этому компьютеру и действительно новее. Пакет показывается одной строкой."""
  out=[];seen=set()
  for c in self.cards(False):
   if self.newer(c) and c['pack'] not in seen and self.state.get('declined',{}).get(c['pack'])!=c['app']['windows']['version']:seen.add(c['pack']);out.append(c)
  return out
 # --- лишние копии: только список, ничего не удаляется ---
 def extras(self,rows):
  import discovery
  apps=[dict(id=a['id'],name=a['name']) for a in self.apps() if not a.get('members')]+[dict(id='hub',name='Мое_Сайты')];out=[]
  for r in rows:
   p=Path(r['target']);i=r['id'] if r.get('known') else discovery.match_id(r['name'],p,apps)
   a=next((x for x in self.apps() if x['id']==i),None);main=self.exe(a) if a else None
   if i=='hub':out.append(dict(name=r['name']+'  ·  прежний каталог',path=str(p),id=i,main='',trial=False));continue
   if winfo.trial(r['name']) or winfo.trial(p.parent.name) or main and not links.same(main,p):out.append(dict(name=r['name'],path=str(p),id=i,main=str(main or ''),trial=winfo.trial(r['name']+' '+p.parent.name)))
  return out
 # --- действия ---
 def remember(self,c,exe,version,old=None):
  i=c['pack'];e=self.state['installed'].get(i)
  if old and not links.same(old,exe):self.state.setdefault('before',{})[i]=e or dict(mode='exe',path=str(old),target=str(old))
  self.state['installed'][i]=dict(mode='exe',path=str(exe),target=str(exe),version=version,managed=True);self.state.get('declined',{}).pop(i,None);self.save()
 def obtain(self,c,progress=lambda n,t:None,cancel=lambda:False,icon=None,stage=lambda t:None):
  """Установить или обновить одной кнопкой. Возвращает путь к программе."""
  a=c['app'];w=a['windows'];i=a['id']
  if not fits(w,self.build,self.arch):raise ValueError('Эта сборка не подходит компьютеру')
  had=c['exe'];desk={p.name for p,_ in links.listing(self.ins.desktop)} if self.ins.desktop else set()
  if had and (r:=winfo.running(self.ins.place(w) if w['type']=='setup' else Path(had).parent)):
   from installer import Busy
   raise Busy(', '.join(r))
  stage('Скачивание');f=self.ins.download(w,progress,cancel)
  if cancel():raise InterruptedError
  stage('Установка')
  if w['type']=='portable':
   exe=self.ins.portable(i,w,f,progress,cancel);self.remember(c,exe,w['version'],had)
   try:self.ins.shortcut(c['name'],exe,icon,c['about'],[had] if had else [])
   except OSError as e:sdk.report_error(i,w['version'],'background_task',e,root=self.home) # программа уже стоит; ярлык можно вернуть из карточки
  else:
   exe=self.ins.setup(i,w,f,cancel)
   if had:self.ins.tidy(desk,self.ins.place(w))
   self.remember(c,exe,w['version'])
  return exe
 def back(self,c,icon=None):
  """Прежняя рабочая версия. Отменённая версия больше не предлагается, пока не выйдет следующая."""
  i=c['pack'];new=c['version'];e=self.state.get('before',{}).get(i)
  if self.ins.can_rollback(i):exe=self.ins.rollback(i);v=self.ins.status(i).get('version','')
  elif e and Path(e.get('target') or e.get('path','')).is_file():
   exe=Path(e.get('target') or e['path']);v=e.get('version','');s=self.ins.folder(i);cur=s/'current'
   if r:=winfo.running(cur):
    from installer import Busy
    raise Busy(', '.join(r))
   if cur.is_dir():os.rename(cur,s/('previous' if not (s/'previous').is_dir() else 'set-aside'));self.ins._state(i)
   self.state['before'].pop(i)
   self.state['installed'][i]=e;self.ins.shortcut(c['name'],exe,icon,c['about'],[c['exe']])
   self.state.setdefault('declined',{})[i]=new;self.save();return exe
  else:raise ValueError('Прежней версии нет')
  self.state['installed'][i]=dict(mode='exe',path=str(exe),target=str(exe),version=v,managed=True);self.state.setdefault('declined',{})[i]=new;self.save();return exe
 def can_back(self,c):
  e=self.state.get('before',{}).get(c['pack'],{});p=e.get('target') or e.get('path');return self.ins.can_rollback(c['pack']) or bool(p and Path(p).is_file() and not links.same(p,c['exe'] or ''))
