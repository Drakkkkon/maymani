"""Единый указатель актуальных одобренных версий. Один файл, одна подпись издателя.
Файл заменяется целиком, поэтому при сбое остаётся прежний указатель. Номер указателя не может уменьшиться."""
import json,os,re,time,urllib.error,urllib.request,uuid
from pathlib import Path
import hub_sdk as sdk
ROOT=Path(__file__).resolve().parent
URL='https://raw.githubusercontent.com/Drakkkkon/maymani/main/updates/current.json'
LIMIT=2*1024*1024
NAME='current.json'
class Refused(ValueError):pass
def keys():return json.loads((ROOT/'trust.json').read_text('utf8'))['publishers']
def opened(raw,trusted=None):
 """Проверяет подпись и вид записей. Возвращает содержимое."""
 from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
 from cryptography.exceptions import InvalidSignature
 if len(raw)>LIMIT:raise Refused('Указатель слишком большой')
 try:
  e=json.loads(raw);body=e['payload'].encode('utf8');sig=bytes.fromhex(e['signature']);who=e['publisher']
 except (ValueError,KeyError,TypeError,AttributeError):raise Refused('Указатель повреждён')
 if who not in (keys() if trusted is None else trusted):raise Refused('Указатель подписан незнакомым ключом')
 try:Ed25519PublicKey.from_public_bytes(bytes.fromhex(who)).verify(sig,body)
 except (InvalidSignature,ValueError):raise Refused('Подпись указателя не совпала')
 return checked(json.loads(body))
def seal(payload,private):
 """Подписывает указатель. Вызывается только при выпуске."""
 from cryptography.hazmat.primitives import serialization as s
 checked(payload);body=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
 pub=private.public_key().public_bytes(s.Encoding.Raw,s.PublicFormat.Raw).hex()
 return json.dumps(dict(publisher=pub,signature=private.sign(body.encode('utf8')).hex(),payload=body),ensure_ascii=False).encode('utf8')
def rel(p):
 if not isinstance(p,str) or not p or len(p)>300:raise Refused('Неверный путь')
 try:sdk.parts(p)
 except ValueError:raise Refused('Неверный путь')
 return p
def checked(d):
 if not isinstance(d,dict) or d.get('format')!=1 or type(d.get('serial')) is not int or not isinstance(d.get('apps'),list) or not d['apps']:raise Refused('Незнакомый вид указателя')
 seen=set()
 for a in d['apps']:
  try:
   for x in [a,*a.get('members',[])]:
    if sdk.safe_id(x['id']) in seen:raise Refused('Повтор программы '+x['id'])
    seen.add(x['id'])
    if not isinstance(x['name'],str) or not 0<len(x['name'])<=80:raise Refused('Неверное название')
    if x.get('exe'):rel(x['exe'])
   for u in (a.get('site'),a.get('ipad')):
    if u and not str(u).startswith('https://'):raise Refused('Неверный адрес')
   if a.get('local'):rel(a['local']['exe'])
   w=a.get('windows')
   if w:
    if w['type'] not in ('portable','setup') or not sdk.version_key(w['version']) or not sdk.release_supported(w):raise Refused('Неверная сборка '+a['id'])
    rel(w['exe']);address(w['url'])
    if len(sdk.parts(w['file']))!=1:raise Refused('Неверное имя файла')
    if w['type']=='setup':
     if not all(re.fullmatch(r'/[A-Z]{1,20}',s) for s in w['silent']):raise Refused('Неверные параметры установщика')
     if w.get('dir'):rel(w['dir'])
   g=a.get('android')
   if g and (not re.fullmatch(r'[A-Za-z0-9_.]{3,120}',g['pkg']) or type(g['versionCode']) is not int or not re.fullmatch('[0-9a-f]{64}',g['sha256']) or not re.fullmatch('[0-9a-f]{64}',g['cert'])):raise Refused('Неверная сборка Android '+a['id'])
  except (KeyError,TypeError,AttributeError):raise Refused('Неполная запись указателя')
 return d
def address(u):
 if isinstance(u,str) and re.fullmatch(r'gitlab:[\w./%-]{5,400}',u) and '..' not in u:return u
 return sdk.trusted(u,True)
class Channel:
 """Подписанный указатель: вложенный в программу, сохранённый и свежий. Верх берёт больший номер."""
 def __init__(self,home,url=URL,trusted=None,opener=None):
  self.home=Path(home);self.url=url;self.trusted=trusted;self.opener=opener;self.data=None
 def file(self):return self.home/NAME
 def load(self):
  best=None
  for p in (ROOT/NAME,self.file()):
   try:d=opened(p.read_bytes(),self.trusted)
   except (OSError,ValueError):continue
   if best is None or d['serial']>best['serial']:best=d
  self.data=best or dict(format=1,serial=0,apps=[]);return self.data
 def note(self):
  try:return json.loads((self.home/'current.meta').read_text('utf8'))
  except (OSError,ValueError):return {}
 def keep(self,raw,**meta):
  self.home.mkdir(parents=True,exist_ok=True)
  if raw is not None:
   t=self.home/(uuid.uuid4().hex+'.tmp')
   try:
    with t.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(t,self.file())
   finally:t.unlink(missing_ok=True)
  sdk._atomic_json(self.home/'current.meta',{**self.note(),**meta})
 def refresh(self):
  """True, если пришёл новый указатель. При сбое прежний остаётся."""
  if self.data is None:self.load()
  o=self.opener or urllib.request.build_opener(sdk.TrustedRedirect());h={'User-Agent':'MoiSayty/1'};tag=self.note().get('etag')
  if tag and self.file().is_file():h['If-None-Match']=tag
  try:
   with o.open(urllib.request.Request(self.url,headers=h),timeout=20) as r:raw=r.read(LIMIT+1);tag=r.headers.get('ETag') or ''
  except urllib.error.HTTPError as e:
   if e.code==304:self.keep(None,at=time.time());return False
   raise
  d=opened(raw,self.trusted)
  if d['serial']<self.data['serial']:raise Refused('Указатель старше сохранённого')
  new=d['serial']>self.data['serial'];self.keep(raw,etag=tag,at=time.time());self.data=d;return new
 def age(self):return time.time()-float(self.note().get('at') or 0)
def fits(w,build,arch):
 """Подходит ли сборка этому компьютеру."""
 return bool(w) and build>=int(w.get('os') or 0) and arch in (w.get('arch','x64'),'arm64' if w.get('arch','x64')=='x64' else '')
