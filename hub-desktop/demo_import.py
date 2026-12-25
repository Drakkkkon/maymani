"""Qt import workflow screenshot using temporary filesystem fixtures, never personal data."""
import os,tempfile
from pathlib import Path
t=tempfile.TemporaryDirectory();base=Path(t.name);os.environ['LOCALAPPDATA']=str(base/'LocalAppData')
from hub_classic import *
from PyQt5.QtTest import QTest
app=QApplication([]);app.setStyle('Fusion');w=Hub();w.resize(1440,940);w.show()
def snap(widget,file):
 app.processEvents();QTest.qWait(120);assert widget.grab().save(str(ROOT/'screenshots'/file))
w.go('Каталог');w.toggle_icons();snap(w,'Hub-0.5-Icons.png')
w.go('Игры');w.toggle();snap(w,'Hub-0.5-Games.png')
w.toggle();w.go('Обзор');snap(w,'Hub-0.5-Overview.png')
desk=base/'Рабочий стол';desk.mkdir()
programs=base/'Programs';programs.mkdir()
links=[];portable=[]
for ident,exe in [('ilife','iLifeLite.exe'),('money','MyMoney.exe'),('klik','Klik.exe'),('bookplus','BookPlus.exe'),('iArchive','iArchive.exe'),('iMaterial','iMaterial.exe'),('gorod','Moe_gorod.exe')]:
 a=w.app(ident);p=programs/exe;p.write_bytes(b'test executable fixture')
 link=desk/(a['name']+'.lnk');link.write_bytes(b'test shortcut '+ident.encode())
 links.append(dict(name=a['name'],target=str(p),shortcut=str(link),source='desktop'))
p=programs/'SampleEditor.exe';p.write_bytes(b'fixture only');portable.append(dict(name='Sample Editor',target=str(p),source='folder'))
rows=discovery.assemble(w.apps,links,extra=portable,desktop=desk);assert len(rows)==8
dlg=ImportDialog(w,rows,app_pix);dlg.show();dlg.hide.setChecked(True);snap(dlg,'Hub-0.5-Import.png')
assert len(dlg.checked)==7 and len(list(desk.glob('*.lnk')))==7
dlg.close()
selected=[rows[i] for i in sorted(dlg.checked)]
n,hidden,errors=w.import_candidates(selected,True,desk)
assert not errors and n==7 and hidden==7
assert not list(desk.glob('*.lnk')) and len(list(programs.glob('*.exe')))==8
snap(w,'Hub-0.5-Library.png')
n,errors=discovery.restore_links(w.home,desk);assert n==7 and not errors and len(list(desk.glob('*.lnk')))==7
w.go('Настройки');snap(w,'Hub-0.5-Settings.png');w.exiting=True;w.close()
print('PASS: real Qt screens, read-only selection, import registration, seven test shortcut backups and recovery, all EXEs preserved')
