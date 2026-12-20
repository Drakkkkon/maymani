"""Windows runner: exercise the installed embedded runtime, not the source venv."""
import os,sys,tempfile
from pathlib import Path
root=Path(os.environ['LOCALAPPDATA'])/'Programs'/'Hub'
assert (root/'Hub.exe').is_file()
os.environ['QT_PLUGIN_PATH']=str(root/'runtime'/'PyQt5'/'Qt5'/'plugins')
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(root))
import numpy,trimesh,cryptography
with tempfile.TemporaryDirectory() as temp:
 os.environ['LOCALAPPDATA']=temp
 from hub import *
 from PyQt5.QtTest import QTest
 app=QApplication([]);app.setStyle('Fusion')
 w=Hub();w.state['sync_on_start']=False;w.resize(1440,940);w.show();QTest.qWait(180)
 assert w.app('ilife')['icon']=='site-assets/icons/ilife.png'
 assert len(w.apps)>=38
 w.go('Каталог');w.toggle_icons();QTest.qWait(100)
 assert w.grab().save(str(Path.cwd()/'Hub-Windows.png'))
 w.register(w.app('iArchive'),{'mode':'suite'},notice=False);w.launch(w.app('iArchive'));QTest.qWait(1200)
 assert w.processes and w.processes[-1].poll() is None
 p=w.processes[-1];p.terminate();p.wait(timeout=10)
 w.poll(False)
 assert any(x['source']=='iArchive' and 'запущено' in x['title'] for x in w.events)
 w.exiting=True;w.close();app.processEvents()
print('Installed Windows runtime and suite launch OK')
