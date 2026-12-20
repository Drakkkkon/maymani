import sys,os,ctypes,traceback
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
try:
 if os.name=='nt':
  plugins=root/'runtime/PyQt5/Qt5/plugins'
  if plugins.is_dir():os.environ['QT_PLUGIN_PATH']=str(plugins)
  user=ctypes.windll.user32
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('FluentDesktop.'+sys.argv[1])
 from work import *
 QApplication.setAttribute(Qt.AA_UseDesktopOpenGL)
 app=QApplication(sys.argv)
 name=sys.argv[1]
 
 w=Window(name)
 w.setWindowIcon(QIcon(str(root/(name+'.ico'))))
 def update():
  import urllib.request,json,hashlib,tempfile,subprocess
  from urllib.parse import urlparse
  url='https://raw.githubusercontent.com/Drakkkkon/maymani/fluent-desktop/'
  try:
   with urllib.request.urlopen(url+'updates.json',timeout=12) as f: data=json.load(f)
   version=data['version']
   if tuple(map(int,version.split('.'))) <= (0,11,0):
    QMessageBox.information(w,'Обновления','Установлена версия 0.11.0. Новых версий нет');return
   if QMessageBox.question(w,'Обновление','Скачать и запустить мастер версии '+version+'? Перед установкой закрой остальные окна пакета.')!=QMessageBox.Yes:return
   import re
   if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version):raise ValueError('Версия')
   path=Path(tempfile.mkdtemp())/'MasterInstaller.exe'
   with urllib.request.urlopen('https://github.com/Drakkkkon/maymani/releases/download/fluent-v'+version+'/MasterInstaller.exe',timeout=45) as f:
    path.write_bytes(f.read())
   if hashlib.sha256(path.read_bytes()).hexdigest()!=data['sha256']:raise ValueError('Контрольная сумма не совпала')
   subprocess.Popen([str(path)]);w.close()
  except Exception as e:QMessageBox.warning(w,'Не удалось проверить обновление',str(e))
 w.up.clicked.connect(update)
 w.show();sys.exit(app.exec())
except Exception:
 if os.name=='nt':ctypes.windll.user32.MessageBoxW(0,traceback.format_exc(),'Fluent Desktop',16)
 else:raise
