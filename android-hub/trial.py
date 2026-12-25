"""Испытание «Моих сайтов» в эмуляторе Android 12: настоящие APK владельца, настоящая установка с подтверждением Android.
Это эмулятор, а не Huawei и не Redmi Pad Pro. Подпись пробная."""
import re,subprocess,sys,time,urllib.request
from pathlib import Path
OUT=Path(sys.argv[2]);OUT.mkdir(exist_ok=True);APK=sys.argv[1];ME='kz.drakkkkon.moesayty';KLIK='kz.klik.game';bad=0
R='https://raw.githubusercontent.com/Drakkkkon/maymani/archives/'
def adb(*a,ok=True):
 r=subprocess.run(['adb',*a],capture_output=True,timeout=180);t=r.stdout.decode('utf8','replace');return t if ok else t+r.stderr.decode('utf8','replace')
def sh(c):return adb('shell',c)
def check(n,ok,i=''):
 global bad
 bad+=not ok;print(('ПРОШЛО  ' if ok else 'ОШИБКА  ')+n+('  · '+str(i) if i!='' else ''),flush=True)
def nodes():
 sh('uiautomator dump /sdcard/u.xml');x=sh('cat /sdcard/u.xml');return [(m[1],m[2],m[3],[int(v) for v in re.findall(r'\d+',m[4])]) for m in re.finditer(r'<node[^>]*? text="([^"]*)"[^>]*? package="([^"]*)" content-desc="([^"]*)"[^>]*? bounds="([^"]*)"',x)]
def find(t,pkg=None,sec=25,exact=True):
 e=time.time()+sec
 while time.time()<e:
  for a,p,d,b in nodes():
   if (not pkg or p==pkg) and any((x.strip()==t if exact else t in x) for x in (a,d)):return b
  time.sleep(1)
def tap(t,**k):
 b=find(t,**k)
 if not b:print('   нет на экране:',t,[n[0] or n[2] for n in nodes() if n[0] or n[2]][:25]);return False
 sh('input tap %d %d'%((b[0]+b[2])//2,(b[1]+b[3])//2));time.sleep(1.5);return True
def shot(n):(OUT/(n+'.png')).write_bytes(subprocess.run(['adb','exec-out','screencap','-p'],capture_output=True).stdout)
def code(p):
 m=re.search(r'versionCode=(\d+)',sh('dumpsys package '+p));return int(m[1]) if m else -1
def until(fn,sec=90):
 e=time.time()+sec
 while time.time()<e:
  if fn():return True
  time.sleep(1.5)
 return False
urllib.request.urlretrieve(R+'klik/Klik_v0.3.0-alpha.apk','klik3.apk');adb('install','klik3.apk');v0=code(KLIK);print('Android',sh('getprop ro.build.version.release').strip(),'Клик',v0)
print(adb('install','-g',APK,ok=False).strip());sh('appops set '+ME+' REQUEST_INSTALL_PACKAGES allow');first=sh('dumpsys package '+KLIK+' | grep firstInstallTime').strip()
t=sh('am start -W -n '+ME+'/.MainActivity');ms=re.search(r'TotalTime: (\d+)',t);check('Окно открылось',bool(ms),(ms[1]+' мс') if ms else t);check('Каталог показывает «Клик»',bool(find('Клик',exact=False)));time.sleep(2);shot('1-программы')
TAB=find('Программы');tap('Обновления',exact=False);time.sleep(1);shot('2-обновления');b=[n for n in nodes() if 'Клик' in n[0]];check('Доступно обновление «Клика»',bool(b))
check('Нажата кнопка «Обновить»',tap('Обновить Клик') or tap('Обновить',sec=5));ok=until(lambda:any('packageinstaller' in n[1] for n in nodes()),90);check('Подтверждение показывает сам Android',ok);shot('3-подтверждение')
for w in ('Update','UPDATE','Install','INSTALL','Обновить','Установить'):
 if any(n[0]==w and 'packageinstaller' in n[1] for n in nodes()):tap(w);break
ok=until(lambda:code(KLIK)==6,60);check('Клик обновлён поверх',ok,(v0,code(KLIK)));check('Это та же установка, данные не удалялись',sh('dumpsys package '+KLIK+' | grep firstInstallTime').strip()==first)
for w in ('Done','DONE','Готово'):
 if any(n[0]==w for n in nodes()):tap(w);break
if ME not in sh('dumpsys activity activities | grep -i resumed'):sh('am start -n '+ME+'/.MainActivity')
check('Обновлений не осталось',bool(find('Все программы обновлены',exact=False,sec=30)));shot('4-всё-обновлено')
sh('input tap %d %d'%((TAB[0]+TAB[2])//2,(TAB[1]+TAB[3])//2));time.sleep(2);sh('am force-stop '+ME);sh('am start -W -n '+ME+'/.MainActivity');tap('Анлимитед',exact=False);time.sleep(1);shot('5-карточка');tap('Установить');until(lambda:any('packageinstaller' in n[1] for n in nodes()),60)
for w in ('Cancel','CANCEL','Отмена'):
 if any(n[0]==w and 'packageinstaller' in n[1] for n in nodes()):tap(w);break
time.sleep(3);check('Отказ владельца: программа не установлена',code('kz.drakkkkon.anlimited')==-1);check('После отказа снова можно установить',bool(find('Установить',sec=15)))
sh('svc wifi disable; svc data disable');sh('am force-stop '+ME);sh('am start -W -n '+ME+'/.MainActivity');check('Без интернета каталог открывается',bool(find('Клик',exact=False)));shot('6-без-интернета');sh('svc wifi enable; svc data enable')
time.sleep(20);m=re.search(r'TOTAL(?: PSS)?:?\s+(\d+)',sh('dumpsys meminfo '+ME));print('ЗАМЕР память, МБ:',int(m[1])//1024 if m else '?');print('ИТОГ: ошибок',bad);sys.exit(1 if bad else 0)
