"""Испытание на настоящей Windows (временная машина GitHub). Настоящие сборки владельца, настоящий указатель, настоящее окно.
Запускается встроенным Python установленного каталога. Ничего не публикует."""
import os,sys,json,time,subprocess,shutil,ctypes,urllib.request,zipfile,traceback
from pathlib import Path
L=Path(os.environ['LOCALAPPDATA']);ROOT=L/'Programs/Hub';HOME=L/'Hub';OUT=Path(sys.argv[1]).resolve();OUT.mkdir(exist_ok=True)
os.environ['QT_PLUGIN_PATH']=str(ROOT/'runtime/PyQt5/Qt5/plugins');sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'suite'))
import hub,links,winfo,channel,discovery
from PyQt5.QtTest import QTest
res=[];bad=0
def check(name,ok,info=''):
 global bad
 bad+=not ok;res.append(dict(name=name,ok=bool(ok),info=str(info)));print(('ПРОШЛО  ' if ok else 'ОШИБКА  ')+name+('  · '+str(info) if info!='' else ''),flush=True)
def desk(target=None,folder=None):
 return [p for p,r in links.listing(DESK) if (not target or links.same(r['target'],target)) and (not folder or links.inside(r['target'],folder))]
DESK=discovery.desktop_path();A='https://github.com/Drakkkkon/maymani/raw/archives/';TMP=OUT/'files';TMP.mkdir(exist_ok=True)
def get(u):
 p=TMP/u.rsplit('/',1)[-1]
 if not p.is_file():urllib.request.urlretrieve(u,p)
 return p
def wait(fn,sec=240):
 t=time.monotonic()
 while time.monotonic()-t<sec:
  QTest.qWait(100)
  if fn():return True
 return False
def grab(w,n):
 QTest.qWait(400);w.grab().save(str(OUT/(n+'.png')))
def main():
 # Как на ноутбуке владельца: прежние копии в «Загрузках», старые установщики, лишняя проверочная копия
 D=Path.home()/'Downloads';D.mkdir(exist_ok=True)
 for u,to in ((A+'klik/Klik_Windows_v0.2.0-alpha.zip','Klik_Windows_v0.2.0-alpha'),(A+'marscolony/MarsColony_v0.2.0_Windows.zip','Mars-Colony-Windows'),(A+'bookplus/BookPlus_Windows_v0.2.0-alpha.zip','BookPlus_Windows_v0.2.0-alpha'),(A+'medieval/MedievalIdle_v1.4.0_Windows.zip','')):
  with zipfile.ZipFile(get(u)) as z:z.extractall(D/to)
 for u,a in ((A+'money/MyMoney_Setup_v4.16.0.exe',['/S']),('https://github.com/Drakkkkon/maymani/releases/download/fluent-v0.9.0/MasterInstaller.exe',['/S']),('https://github.com/Drakkkkon/ilife/releases/download/v2.23.2/iLife_Desktop_Setup_v2.23.2.exe',['/S']),(A+'limity/Moe_limity_Setup_1.2.0.exe',['/S'])):subprocess.run([str(get(u)),*a],timeout=240)
 subprocess.run(['taskkill','/f','/im','Moe_limity.exe'],capture_output=True)
 trial=L/'Programs/iLife 3.0 Test';shutil.copytree(L/'Programs/iLife Lite',trial,dirs_exist_ok=True);links.write(DESK/'iLife 3.0 Test.lnk',trial/'iLifeLite.exe')
 for p in desk(folder=L/'Programs/FluentDesktop'):p.unlink() # владелец убрал эти семь ярлыков со стола
 links.write(DESK/'Клик 0.2.0.lnk',D/'Klik_Windows_v0.2.0-alpha/Klik/Klik.exe')
 save=Path(os.environ['APPDATA'])/'Klik';save.mkdir(exist_ok=True);(save/'klik.properties').write_text('coins=777\n')
 s=json.loads((HOME/'hub.json').read_text('utf8')) if (HOME/'hub.json').is_file() else {}
 s.update(dark=False,sync_on_start=False);s.setdefault('installed',{}).update({i:dict(mode='exe',path=str(p),target=str(p),imported=True,version='') for i,p in (('klik',D/'Klik_Windows_v0.2.0-alpha/Klik/Klik.exe'),('marscolony',D/'Mars-Colony-Windows/Mars-Colony.exe'),('bookplus',D/'BookPlus_Windows_v0.2.0-alpha/BookPlus.exe'),('medieval',D/'MedievalIdle.exe'))});(HOME/'hub.json').write_text(json.dumps(s),'utf8')
 app=hub.QApplication([]);app.setStyle('Fusion');w=hub.Main(HOME);w.show();QTest.qWait(600)
 C={c['id']:c for c in w.lib.cards()};print(sorted((c['id'],c['version']) for c in C.values() if c['exe']))
 check('Каталог показывает карточки',len(C)>=28,len(C));check('Карточки не повторяются',len({c['name'] for c in C.values()})==len(C))
 for i,v in (('klik','0.2.0-alpha'),('marscolony','0.2.0'),('bookplus','0.2.0-alpha'),('medieval','1.4.0'),('money','4.16.0'),('ilife','2.23.2'),('limity','1.2.0')):check('Версия определена по настоящим данным: '+i,C[i]['version']==v,C[i]['version'])
 U=[c['pack'] for c in w.updates];check('В обновлениях только то, что вправду новее',sorted(U)==['bookplus','fluent','klik','marscolony','medieval','money'],U)
 grab(w,'01-Программы');w.go('Обновления');grab(w,'02-Обновления');w.go('Программы');w.card('klik');grab(w,'03-Карточка');w.close_sheet()
 w.extras();QTest.qWait(300);grab(w,'04-Лишние-копии');rows=w.lib.extras(discovery.scan([dict(id=a['id'],name=a['name']) for a in w.lib.apps()]));check('Проверочная копия найдена и не показана программой',any('3.0 Test' in e['path'] and e['trial'] for e in rows) and len([c for c in w.lib.cards() if 'iLife' in c['name']])==1,[e['name'] for e in rows]);w.close_sheet();w.settings();grab(w,'05-Настройки');w.close_sheet()
 # Обновление одной кнопкой: Клик
 old=C['klik']['exe'];w.start(C['klik']);w.go('Обновления');QTest.qWait(500);grab(w,'06-Обновление-идёт');wait(lambda:not w.jobs);c=w.lib.app('klik')
 check('Клик обновлён кнопкой',c['version']=='0.4.2-alpha',(c['version'],w.failed));check('Прежняя копия Клика не удалена',old.is_file());P=desk(c['exe']);check('У Клика один ярлык и он открывает новую версию',len(P)==1 and not desk(old),[p.name for p in P]);check('Название ярлыка без номера',P and P[0].stem=='Клик');check('Сохранения Клика на месте',(save/'klik.properties').read_text()=='coins=777\n')
 icon=links.read(P[0])['icon'] if P else '';check('У ярлыка своя иконка',Path(icon).is_file(),icon)
 # Запуск с рабочего стола без открытого каталога
 os.startfile(str(P[0]));t=c['exe'].parent;ok=wait(lambda:winfo.running(t),40);check('Программа открывается ярлыком',ok,winfo.running(t))
 w.failed.clear();c2={**c,'app':{**c['app'],'windows':{**c['app']['windows'],'version':'9.9.9'}}};w.start(c2);wait(lambda:not w.jobs,60);check('Открытую программу обновление не трогает','открыта' in w.failed.get('klik','').lower(),w.failed);subprocess.run(['taskkill','/f','/t','/im','Klik.exe'],capture_output=True);subprocess.run(['taskkill','/f','/im','javaw.exe'],capture_output=True);wait(lambda:not winfo.running(t),20);w.failed.clear()
 w.launch(w.lib.app('klik'));check('Программа открывается из каталога',wait(lambda:winfo.running(t),40));subprocess.run(['taskkill','/f','/t','/im','Klik.exe'],capture_output=True);subprocess.run(['taskkill','/f','/im','javaw.exe'],capture_output=True);wait(lambda:not winfo.running(t),20)
 # Программы со своими установщиками
 (L/'Programs/My Money/моя заметка.txt').write_text('важно','utf8');before={p.name for p in desk()}
 for i in ('money','fluent'):
  w.start(next(c for c in w.lib.cards() if c['pack']==i))
 wait(lambda:not w.jobs,300);m=w.lib.app('money');check('Мои деньги обновлены поверх',m['version']=='4.30.0' and winfo.registry('kz.drakkkkon.mymoneywin')['version']=='4.30.0',(m['version'],w.failed));check('Файл человека в папке программы цел',(L/'Programs/My Money/моя заметка.txt').read_text('utf8')=='важно');check('Семь программ Fluent обновлены одним пакетом',w.lib.app('iTester')['version']=='0.13.0',w.lib.app('iTester')['version']);check('Рабочий стол после обновления прежний',{p.name for p in desk()}==before,sorted({p.name for p in desk()}^before))
 w.lib.back(w.lib.app('money'));m=w.lib.app('money');check('Откат настоящего установщика',m['version']=='4.16.0' and winfo.file_version(m['exe']).startswith('4.16'),(m['version'],winfo.file_version(m['exe'])));w.render();check('Отклонённая версия больше не предлагается','money' not in [c['pack'] for c in w.updates])
 # Установка новой программы и «Обновить всё»
 w.start(w.lib.app('mashinka'));wait(lambda:not w.jobs);c=w.lib.app('mashinka');check('Новая программа установлена',c['version']=='1.0.0' and len(desk(c['exe']))==1,(c['version'],w.failed));w.go('Обновления');w.update_all();wait(lambda:not w.jobs,400);check('«Обновить всё» закончило работу',not w.updates and not w.failed,([c['pack'] for c in w.updates],w.failed));grab(w,'07-Всё-обновлено')
 check('Прежние копии в «Загрузках» целы',(D/'MedievalIdle.exe').is_file() and (D/'Mars-Colony-Windows/Mars-Colony.exe').is_file())
 for n in ('medieval','marscolony','bookplus'):
  e=w.lib.app(n)['exe'];p=subprocess.Popen([str(e)],cwd=str(e.parent));time.sleep(8);live=p.poll() is None;check('После обновления запускается: '+n,live,p.returncode);subprocess.run(['taskkill','/f','/t','/pid',str(p.pid)],capture_output=True)
 # Без интернета
 w.chan.url='https://raw.githubusercontent.com/Drakkkkon/maymani/нет/current.json'.encode('idna' if False else 'ascii','ignore').decode();n=len(w.lib.cards());hub.Main.check(w);wait(lambda:not w.checking,60);check('Без указателя в сети каталог прежний',len(w.lib.cards())==n and w.offline);w.render()
 w.go('Программы');w.card('klik');w.expand('klik');grab(w,'08-Подробнее');w.back(w.lib.app('klik'));check('Возврат к прежней копии Клика',w.lib.app('klik')['version']=='0.2.0-alpha' and len(desk(w.lib.app('klik')['exe']))==1,(w.lib.app('klik')['version'],[p.name for p in desk()]));w.close_sheet();w.lib.state['declined'].clear();w.start(w.lib.app('klik'));wait(lambda:not w.jobs);check('И снова вперёд',w.lib.app('klik')['version']=='0.4.2-alpha',w.failed)
 w.set_theme(True);w.close_sheet();grab(w,'09-Тёмная');w.set_theme(None);w.close_sheet()
 # Прежний Hub целиком
 w.open_classic();QTest.qWait(1500);o=w.classic;check('Прежний Hub открывается из настроек',o and o.isVisible() and len(o.nav)>=10,len(o.nav) if o else '');o.go('Каталог');grab(o,'10-Прежний-Hub');o.close();check('После него снова новое окно',wait(lambda:w.isVisible() and not w.classic,20))
 w.exit_app();QTest.qWait(300)
 (OUT/'result.json').write_text(json.dumps(res,ensure_ascii=False,indent=1),'utf8');print('ИТОГ:',len(res)-bad,'из',len(res))
try:main()
except Exception:traceback.print_exc();print('ИТОГ: испытание прервано');sys.exit(1)
sys.stdout.flush();os._exit(1 if bad else 0)
