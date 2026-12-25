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
 from hub_classic import *
 from PyQt5.QtTest import QTest
 app=QApplication([]);app.setStyle('Fusion')
 w=Hub();w.state['sync_on_start']=False;w.resize(1440,940);w.show();QTest.qWait(180)
 assert w.app('ilife')['icon']=='icons/ilife.png'
 assert len(w.apps)>=38
 w.go('Каталог');w.toggle_icons();QTest.qWait(100)
 assert w.grab().save(str(Path.cwd()/'Hub-Windows.png'))
 w.go('Платформы');QTest.qWait(100)
 assert w.platform_list.count()>0
 w.platform_types.setCurrentText('iPad')
 w.platform_projects.setCurrentIndex(w.platform_projects.findData('allegro'))
 assert w.platform_list.count()>=9
 w.search.setText('0.2.6')
 assert w.platform_list.count()==1 and w.platform_list.item(0).data(Qt.UserRole)['parts']
 w.search.clear();QTest.qWait(100)
 assert w.grab().save(str(Path.cwd()/'Hub-Windows-Platforms.png'))
 w.platform_types.setCurrentText('Android');w.search.setText('Keys15');QTest.qWait(140)
 assert w.platform_list.count()==1 and w.platform_gallery.layout().count()==3
 assert all(not w.platform_gallery.layout().itemAt(i).widget().pm.isNull() for i in range(3))
 assert w.grab().save(str(Path.cwd()/'Hub-Windows-Allegro.png'))
 w.search.setText('Allegro_Personal_v24.1_WiFi.apk');QTest.qWait(140)
 assert w.platform_list.count()==1 and w.platform_gallery.layout().count()==3
 assert all(not w.platform_gallery.layout().itemAt(i).widget().pm.isNull() for i in range(3))
 assert w.grab().save(str(Path.cwd()/'Hub-Windows-Allegro241.png'))
 w.search.clear()
 # Diagnostics page of installed build: synthetic records, never actual user data.
 import hub_sdk as sdk
 record=sdk.report_error('iArchive','0.11.0','update_check',ValueError('QA PRIVATE PATH'),root=w.home)
 assert record and 'QA PRIVATE PATH' not in sdk.export_report([record])
 w.poll(False);w.go('Диагностика');QTest.qWait(100)
 assert record in w.diagnostics and w.page=='Диагностика'
 assert w.grab().save(str(Path.cwd()/'Hub-Windows-Diagnostics.png'))
 # Confirm the opt-out is shared by all applications and does not erase history.
 w.diagnostics_toggle(False)
 assert sdk.report_error('ilife','2.23.2','startup',RuntimeError(),root=w.home) is None
 assert record in sdk.read_diagnostics(w.home)
 w.diagnostics_toggle(True)
 w.register(w.app('iArchive'),{'mode':'suite'},notice=False);w.launch(w.app('iArchive'));QTest.qWait(1200)
 assert w.processes and w.processes[-1].poll() is None
 p=w.processes[-1];p.terminate();p.wait(timeout=10)
 w.poll(False)
 assert any(x['source']=='iArchive' and 'запущено' in x['title'] for x in w.events)
 assert any(x['app_id']=='iArchive' and x['operation']=='process_exit' for x in w.diagnostics)
 # Windows integration: exercise actual WScript-created test shortcut and restore it.
 import shutil,uuid,discovery
 desk=discovery.desktop_path();desk.mkdir(parents=True,exist_ok=True);target=(Path(temp)/'Klik.exe').resolve();shutil.copy2(sys.executable,target)
 lnk=desk/('Hub-QA-'+uuid.uuid4().hex+'.lnk')
 def quote(x):return "'"+str(x).replace("'","''")+"'"
 try:
  discovery.ps_json("$ErrorActionPreference='Stop'; "+'$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut('+quote(lnk)+'); $s.TargetPath='+quote(target)+'; $s.Arguments="--fixture"; $s.Save(); [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); ConvertTo-Json -InputObject @($true) -Compress')
  assert lnk.is_file(), 'Windows failed to create test shortcut'
  links=discovery.read_links()
  fixture=[r for r in links if r.get('shortcut') and discovery.file_key(r['shortcut'])==discovery.file_key(lnk)]
  assert fixture, 'Created Windows shortcut was not enumerated by read_links'
  assert discovery.file_key(fixture[0]['target'])==discovery.file_key(target), 'WScript returned a different target for synthetic shortcut'
  assert discovery.good_exe(fixture[0]['target']) is not None, 'Synthetic executable rejected by inventory filter'
  rows=discovery.assemble(w.apps,links,desktop=desk)
  row=next((r for r in rows if discovery.file_key(r['target'])==discovery.file_key(target)),None)
  assert row is not None, 'Synthetic executable not found in assembled Windows inventory'
  assert row['id']=='klik' and row['desktop_links']
  n,hidden,errors=w.import_candidates([row],True,desk)
  assert (n,hidden,errors)==(1,1,[]) and target.exists() and not lnk.exists()
  assert discovery.restore_links(w.home,desk)==(1,[]) and lnk.exists()
 finally:lnk.unlink(missing_ok=True)
 w.exiting=True;w.close();app.processEvents()
print('Installed Windows runtime and suite launch OK')
