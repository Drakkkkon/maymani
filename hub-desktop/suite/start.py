import sys,os,ctypes,traceback,json
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
sys.path.insert(0,str(root))
import hub_sdk as sdk
SDK_NAME=sys.argv[1] if len(sys.argv)>1 else 'suite'
try:
 SDK_APP_VERSION=json.loads((root/'updates.json').read_text('utf8'))['version']
except (OSError,ValueError,KeyError):SDK_APP_VERSION=''
sdk.install_error_hook(SDK_NAME,SDK_APP_VERSION)
try:
 if os.name=='nt':
  plugins=root/'runtime/PyQt5/Qt5/plugins'
  if plugins.is_dir():os.environ['QT_PLUGIN_PATH']=str(plugins)
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('FluentDesktop.'+SDK_NAME)
 from work import *
 QApplication.setAttribute(Qt.AA_UseDesktopOpenGL)
 app=QApplication(sys.argv)
 w=Window(SDK_NAME)
 w.setWindowIcon(QIcon(str(root/(SDK_NAME+'.ico'))))
 def update():
  import subprocess,re
  operation='update_check'
  url='https://raw.githubusercontent.com/Drakkkkon/maymani/fluent-desktop/updates.json'
  try:
   data=sdk.read_manifest(url)
   version=data.get('version','')
   if not isinstance(version,str) or not re.fullmatch(r'\d{1,6}\.\d{1,6}\.\d{1,6}',version):raise ValueError('Версия')
   if sdk.version_key(version)<=sdk.version_key(SDK_APP_VERSION):
    QMessageBox.information(w,'Обновления','Установлена версия '+SDK_APP_VERSION+'. Новых версий нет');return
   release=sdk.manifest_release(data,'MasterInstaller.exe')
   if QMessageBox.question(w,'Обновление','Скачать и запустить мастер версии '+version+'? Перед установкой закрой остальные окна пакета.')!=QMessageBox.Yes:return
   operation='update_install'
   path=sdk.download(sdk.home_path(),'https://github.com/Drakkkkon/maymani/releases/download/fluent-v'+version+'/MasterInstaller.exe',release)
   if QMessageBox.question(w,'Установка','Размер и SHA-256 совпали. Запустить мастер?')!=QMessageBox.Yes:return
   subprocess.Popen([str(path)]);w.close()
  except Exception as e:
   sdk.report_error(SDK_NAME,SDK_APP_VERSION,operation,e)
   QMessageBox.warning(w,'Не удалось обновить',str(e))
 w.up.clicked.connect(update)
 standalone=not os.getenv('HUB_NOTIFY_ROOT')
 if standalone:sdk.notify(sdk.home_path(),SDK_NAME,'Приложение запущено','Открыто в отдельном окне.')
 w.show()
 rc=app.exec()
 if standalone:sdk.notify(sdk.home_path(),SDK_NAME,'Приложение закрыто','Рабочий сеанс завершён.')
 if rc:sdk.report_error(SDK_NAME,SDK_APP_VERSION,'process_exit',exit_code=rc)
 sys.exit(rc)
except Exception as e:
 sdk.report_error(SDK_NAME,SDK_APP_VERSION,'startup',e)
 if os.name=='nt':
  ctypes.windll.user32.MessageBoxW(0,traceback.format_exc(),'Fluent Desktop',16)
  sys.exit(1)
 else:raise
