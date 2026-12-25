"""Выпуск: из паспорта сборки Classic Studio в единый указатель. Сам ничего не публикует: готовит новый подписанный файл.
python release.py --pointer updates/current.json --passport "Klik.zip.паспорт-1.json" --file Klik.zip --id klik --platform windows --url https://… --notes "Что нового" --approved --key publisher.pem
Условия: владелец подтвердил (--approved), проверки записаны, файл совпал с паспортом и две независимые копии прочитаны обратно."""
import argparse,getpass,json,os,sys,time,uuid,zipfile,hashlib
from pathlib import Path
import channel
import hub_sdk as sdk
from installer import digest
PLACES={'local':'этот компьютер','drive':'Google Drive','release':'GitHub Releases','package':'MyCloud'}
def allowed(passport,file,approved,copies):
 """Причины отказа. Пустой список означает, что выпускать можно."""
 no=[]
 if not approved:no.append('владелец не подтвердил выпуск')
 if passport.get('format')!=1 or not passport.get('sha256'):no.append('паспорт не распознан')
 elif digest(file)!=passport['sha256'] or Path(file).stat().st_size!=passport['size']:no.append('файл не совпал с паспортом')
 t=str(passport.get('tests') or 'неизвестно').lower()
 if t in ('','неизвестно') or 'с ошибкой' in t or 'не прош' in t:no.append('нет успешных проверок в паспорте')
 if len({c for c in copies if c in PLACES})<2 or 'drive' not in copies:no.append('нет проверенной копии в Google Drive и второй независимой копии')
 return no
def put(d,i,platform,passport,file,url,notes,now=None):
 """Заменяет одну запись: у программы на платформе всегда один указатель. Старшая версия младшей не заменяется."""
 d=json.loads(json.dumps(d));a=next((a for a in d['apps'] if a['id']==i),None)
 if not a or platform not in a:raise ValueError('Этой программы нет в указателе: добавьте её в catalog_src/apps.json')
 w=a[platform];v=passport['version']
 if not sdk.version_key(v) or sdk.version_key(v)<=sdk.version_key(w['version']):raise ValueError('Версия '+v+' не новее, чем '+w['version'])
 w.update(version=v,url=url,file=url.rsplit('/',1)[-1],size=passport['size'],sha256=passport['sha256'],notes=notes)
 if platform=='windows' and w['type']=='portable':
  with zipfile.ZipFile(file) as z:
   n={x.filename.replace('\\','/'):x for x in z.infolist()}
   if w['exe'] not in n:raise ValueError('В архиве нет '+w['exe'])
   w['exe_sha256']=hashlib.sha256(z.read(n[w['exe']])).hexdigest();w['unpacked']=sum(x.file_size for x in n.values());w.setdefault('known',{})[w['exe_sha256']]=v
 if platform=='android':raise ValueError('Для Android номер сборки и подпись читаются из APK: tools_make_current.py')
 now=now or time.time();d['serial']=max(d['serial']+1,int(time.strftime('%Y%m%d%H%M',time.gmtime(now))));d['issued']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(now));return channel.checked(d)
def main():
 p=argparse.ArgumentParser()
 for n in ('pointer','passport','file','id','url','key'):p.add_argument('--'+n,required=True)
 p.add_argument('--platform',default='windows');p.add_argument('--notes',nargs='+',required=True);p.add_argument('--approved',action='store_true');p.add_argument('--copies',nargs='*',default=[]);p.add_argument('--out');x=p.parse_args()
 P=json.loads(Path(x.passport).read_text('utf8'));no=allowed(P,x.file,x.approved,x.copies)
 if no:print('Выпуск остановлен: '+'; '.join(no)+'.');return 1
 from cryptography.hazmat.primitives import serialization as s
 k=s.load_pem_private_key(Path(x.key).read_bytes(),(os.environ.get('HUB_KEY_PASSWORD') or getpass.getpass('Пароль ключа издателя: ')).encode())
 raw=channel.seal(put(channel.opened(Path(x.pointer).read_bytes()),x.id,x.platform,P,x.file,x.url,x.notes),k);channel.opened(raw);out=Path(x.out or x.pointer);t=out.with_name(uuid.uuid4().hex+'.tmp');t.write_bytes(raw);os.replace(t,out);print('Готово:',out);return 0
if __name__=='__main__':sys.exit(main())
