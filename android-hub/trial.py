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
# Содержимое окна uiautomator видит через раз, поэтому нажатия идут по местам на экране, а итог берётся у самого Android.
W,H=map(int,re.search(r'(\d+)x(\d+)',sh('wm size')).groups());D=int(re.search(r'(\d+)',sh('wm density'))[1])/160
def at(x,y,wait=2):sh('input tap %d %d'%(x,y));time.sleep(wait)
def button(*words):
 """Кнопка в окне подтверждения самого Android."""
 for n in nodes():
  if n[0].strip().lower() in words and 'packageinstaller' in n[1]:at((n[3][0]+n[3][2])//2,(n[3][1]+n[3][3])//2);return True
asked=lambda:any('packageinstaller' in n[1] for n in nodes())
t=sh('am start -W -n '+ME+'/.MainActivity');ms=re.search(r'TotalTime: (\d+)',t);check('Окно открылось',bool(ms),(ms[1]+' мс') if ms else t);time.sleep(5);shot('1-программы')
at(W*.54,24*D+68*D,3);shot('2-обновления');at(W/2,290*D+16*D,1)
ok=until(asked,90);check('Подтверждение обновления показывает сам Android',ok);shot('3-подтверждение');button('update','install','обновить','установить')
ok=until(lambda:code(KLIK)==6,60);check('Клик обновлён поверх',ok,(v0,code(KLIK)));check('Это та же установка, данные не удалялись',sh('dumpsys package '+KLIK+' | grep firstInstallTime').strip()==first);time.sleep(3)
button('done','готово');sh('am start -n '+ME+'/.MainActivity');time.sleep(3);shot('4-всё-обновлено')
sh('am force-stop '+ME);sh('am start -W -n '+ME+'/.MainActivity');time.sleep(5);at(W*.515,350*D+18*D);shot('5-карточка');at(W/2,H-(48+28+22+8)*D,1)
ok=until(asked,60);check('Подтверждение установки показывает сам Android',ok);shot('6-подтверждение');button('cancel','отмена');time.sleep(3);check('Отказ владельца: программа не установлена',code('kz.drakkkkon.anlimited')==-1);shot('7-после-отказа')
at(W/2,H-(48+28+22+8)*D,1);ok=until(asked,60);check('После отказа можно передумать',ok);button('install','установить');check('Новая программа установлена',until(lambda:code('kz.drakkkkon.anlimited')==10000,60),code('kz.drakkkkon.anlimited'));time.sleep(3);button('done','готово')
sh('svc wifi disable; svc data disable');sh('am force-stop '+ME);sh('am start -W -n '+ME+'/.MainActivity');time.sleep(5);check('Без интернета окно открывается',ME in sh('dumpsys activity activities | grep -i resumed'));shot('8-без-интернета');sh('svc wifi enable; svc data enable')
time.sleep(20);m=re.search(r'TOTAL(?: PSS)?:?\s+(\d+)',sh('dumpsys meminfo '+ME));print('ЗАМЕР память, МБ:',int(m[1])//1024 if m else '?');print('ИТОГ: ошибок',bad);sys.exit(1 if bad else 0)
