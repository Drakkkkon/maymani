[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$root="$env:LOCALAPPDATA\Programs\Hub";$hub="$env:LOCALAPPDATA\Hub"
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
./hub-desktop/measure.ps1 -Name 'Мои сайты 1.0.0' -Seconds 60
"УКАЗАТЕЛЬ $((Get-Item "$root\current.json").Length) байт"
@'
import os,sys
from pathlib import Path
L=Path(os.environ['LOCALAPPDATA']);R=L/'Programs/Hub';os.environ['QT_PLUGIN_PATH']=str(R/'runtime/PyQt5/Qt5/plugins');sys.path.insert(0,str(R));sys.path.insert(0,str(R/'suite'))
import hub
show=hub.Main.show
def then(w):show(w);hub.QTimer.singleShot(1500,lambda:w.return_old(hub.HOME/'UpdateBackups/before-1.0.0'))
hub.Main.show=then;hub.main()
'@ | Set-Content back.py -Encoding utf8NoBOM
& "$root\runtime\python.exe" -X utf8 back.py;Start-Sleep 9
$k=Get-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub
$same=(Get-FileHash "$root\hub.py").Hash -eq (Get-FileHash "$hub\UpdateBackups\before-1.0.0\hub.py").Hash
$ok=$same -and -not (Test-Path "$root\channel.py") -and $k.DisplayVersion -eq '0.6.5' -and (Get-Process pythonw -ErrorAction SilentlyContinue) -and (Test-Path "$([Environment]::GetFolderPath('DesktopDirectory'))\Hub.lnk")
if($ok){"ПРОШЛО  Возвращение к прежнему Hub: $($k.DisplayName) $($k.DisplayVersion)"}else{"ОШИБКА  Возвращение к прежнему Hub: файлы=$same версия=$($k.DisplayVersion) channel=$(Test-Path "$root\channel.py") окно=$(Get-Process pythonw -ErrorAction SilentlyContinue)";exit 1}
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
