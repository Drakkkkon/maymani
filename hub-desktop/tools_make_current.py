"""Собирает единый указатель актуальных версий из настоящих файлов. Ничего не публикует.
python tools_make_current.py --site путь/к/maymani --builds папка --out current.payload.json
Файл, которого нет или чей SHA-256 не совпал с записью каталога, в указатель не попадает: сборка остановится."""
import argparse,hashlib,json,re,sys,time,urllib.request,zipfile
from pathlib import Path
from urllib.parse import quote
import hub_sdk as sdk
HERE=Path(__file__).resolve().parent
RAW='https://github.com/Drakkkkon/maymani/raw/archives/'
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def site(root):
 s=(Path(root)/'js/data.js').read_text('utf8');return {p['id']:p for p in json.loads(s[s.index('{'):s.rindex('}')+1])['programs']}
def fetch(url,cache):
 cache.mkdir(parents=True,exist_ok=True);p=cache/(hashlib.sha256(url.encode()).hexdigest()[:16]+'-'+url.rsplit('/',1)[-1])
 if not p.is_file():
  t=p.with_suffix('.part')
  with urllib.request.urlopen(url,timeout=180) as r,t.open('wb') as f:
   while b:=r.read(1<<20):f.write(b)
  t.replace(p)
 return p
def short(items):
 """Одна-две короткие строки для страницы «Обновления»."""
 out=[]
 for t in items or []:
  t=re.sub(r'\s+',' ',re.sub(r'^[^\w«"(]+','',str(t))).strip()
  if len(t)>150:t=t[:150].rsplit(' ',1)[0].rstrip(' ,;:—-')+'…'
  if t:out.append(t)
  if len(out)==2:break
 return out
def windows(a,rows,cache,known):
 w=dict(a['windows']);src=w.pop('source',None);url=w.get('url') or RAW+quote(src,safe='/');row=None
 if src:
  row=next((r for r in rows if r.get('path')==src),None)
  if not row:raise ValueError(a['id']+': нет записи каталога для '+src)
 p=fetch(url,cache);h=digest(p);n=p.stat().st_size
 if row and (row['sha256'].lower()!=h or row['size']!=n):raise ValueError(a['id']+': файл на сервере не совпал с каталогом')
 if row and row['v']!=w['version']:raise ValueError(a['id']+': версия не совпала')
 w.update(url=url,file=url.rsplit('/',1)[-1],size=n,sha256=h,os=17763,arch='x64')
 if not w.get('notes'):w['notes']=short((row or {}).get('items') or next((r.get('items') for r in rows if r.get('v')==w['version'] and r.get('items')),[]))
 if w['type']=='portable':
  with zipfile.ZipFile(p) as z:
   n={i.filename.replace('\\','/'):i for i in z.infolist()}
   if w['exe'] not in n:raise ValueError(a['id']+': в архиве нет '+w['exe'])
   w['exe_sha256']=hashlib.sha256(z.read(n[w['exe']])).hexdigest();w['unpacked']=sum(i.file_size for i in n.values())
  w['known']={k:v for k,v in known.get(a['id'],{}).items()};w['known'][w['exe_sha256']]=w['version']
 return w
def android(a,apks,rows):
 g=next((x for x in apks if x['id']==a['id']),None)
 if not g:raise ValueError(a['id']+': нет проверенного APK')
 row=next((r for r in rows if (r.get('apk') or r).get('sha256')==g['sha256']),{})
 o={k:g[k] for k in ('pkg','versionCode','version','url','file','size','sha256','cert','minSdk','abis')};o['notes']=a.get('android_notes') or short(row.get('items'))
 if a.get('android_also'):o['also']=a['android_also']
 if a.get('android_certs'):o['certs']=a['android_certs'] # прежний ключ до ротации
 return o
def build(root,cache,known,apks,serial=None,now=None):
 src=json.loads((HERE/'catalog_src/apps.json').read_text('utf8'))['apps'];S=site(root);out=[]
 for a in src:
  rows=(S.get(a['id']) or {}).get('versions',[]);e={k:a[k] for k in ('id','name','kind','about','site','local','members','ipad') if k in a}
  if 'windows' in a:e['windows']=windows(a,rows,cache,known)
  if a.get('android'):e['android']=android(a,apks,rows)
  out.append(e)
 now=now or time.time();return dict(format=1,channel='stable',serial=serial or int(time.strftime('%Y%m%d%H%M',time.gmtime(now))),issued=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(now)),apps=out)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for n in ('site','cache','known','apks','out'):p.add_argument('--'+n,required=True)
 x=p.parse_args();d=build(x.site,Path(x.cache),json.loads(Path(x.known).read_text()),json.loads(Path(x.apks).read_text()))
 Path(x.out).write_text(json.dumps(d,ensure_ascii=False,indent=1),'utf8');print(len(d['apps']),'программ, номер',d['serial'])
