import os,sys,tempfile
sys.path.insert(0,'src')
from work import *
app=QApplication([])
with tempfile.TemporaryDirectory() as d:
 os.environ['LOCALAPPDATA']=d
 for n in sorted(P.glob('*.ico')):
  w=Window(n.stem);w.resize(1280,740);w.show();app.processEvents();app.processEvents()
  print(n.stem,w.size(),w.minimumSizeHint());assert w.width()<=1360 and w.height()<=820 and w.up.isVisible()
  assert w.grab().save(n.stem+'.png');w.close()
