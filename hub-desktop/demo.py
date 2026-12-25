import os,tempfile,time
from pathlib import Path
t=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=t.name
from hub_classic import *
from PyQt5.QtTest import QTest
(ROOT/'screenshots').mkdir(exist_ok=True)
app=QApplication([]);app.setStyle('Fusion');w=Hub();w.resize(1440,940);w.show()
def shot(n):
 app.processEvents();QTest.qWait(120);assert w.grab().save(str(ROOT/'screenshots'/n))
# One-time preview installation wizard (actual Qt wizard, no fabricated screen).
a=w.app('iArchive')
def finish_wizard():
 dlg=app.activeModalWidget()
 if not isinstance(dlg,InstallWizard):return
 dlg.grab().save(str(ROOT/'screenshots'/'Hub_06_InstallWizard.png'))
 dlg.next();dlg.accept()
QTimer.singleShot(250,finish_wizard);w.install(a);assert w.installed(a)
for n in ['iDevices','iMaterial','iDirector','iCouncil','iTester','iEpoch']:w.register(w.app(n),{'mode':'suite'},notice=False)
# An actual web-shortcut, distinct from a native game install.
w.register(w.app('gorod'),{'mode':'web','url':w.app('gorod')['site']},notice=False)
assert len(w.apps)>=39 and sum(len(a['versions']) for a in w.apps)>=564
w.poll(False);w.go('Обзор');shot('Hub_01_Overview.png')
w.go('Каталог');shot('Hub_02_Catalog.png');w.toggle_icons();shot('Hub_09_AllIcons.png');w.toggle_icons()
w.go('Игры');w.toggle();shot('Hub_03_Games_Dark.png')
w.open_updates('iMaterial');w.toggle();shot('Hub_04_Changelog_Materials.png')
w.open_updates('klik');shot('Hub_05_Changelog_Klik.png')
# Double-click the dock icon; real separate app writes a notice.
w.go('Библиотека');app.processEvents()
it=w.dock.item(0);rect=w.dock.visualItemRect(it)
QTest.mouseClick(w.dock.viewport(),Qt.LeftButton,pos=rect.center());QTest.mouseDClick(w.dock.viewport(),Qt.LeftButton,pos=rect.center());QTest.qWait(700)
assert w.processes and w.processes[-1].poll() is None
w.processes[-1].terminate();w.processes[-1].wait(timeout=6)
w.poll(False);assert any(e['source']=='iArchive' and 'запущено' in e['title'] for e in w.events)
# Actual site refresh (metadata), also creates a Hub notification.
w.sync();end=time.monotonic()+25
while w.syncing and time.monotonic()<end:QTest.qWait(100)
assert not w.syncing
w.poll(False);w.go('Уведомления');shot('Hub_07_Notifications.png')
w.go('Библиотека');shot('Hub_08_Library.png');w.go('Настройки');shot('Hub_10_Settings.png')
w.go('Каталог');w.search.setText('Клик');assert w.query=='Клик'
w.close();app.processEvents()
print('PASS: catalogue, version history, real installation wizard, dock double click, subprocess notification, sync, dark/light, screenshots')
