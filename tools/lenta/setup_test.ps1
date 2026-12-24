# Установка, обновление поверх, откат, удаление. Данные пользователя должны пережить всё.
param([string]$setup)
$ErrorActionPreference = 'Stop'; $app = "$env:LOCALAPPDATA\Programs\MoeLenta\MoeLenta.exe"; $data = "$env:LOCALAPPDATA\MoeLenta"; $bad = 0
function Ok($name, $cond) { if ($cond) { "  ✓ $name" } else { "  ✗ $name"; $script:bad++ } }
function Setup($more) { $p = Start-Process $setup -ArgumentList (@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART') + $more) -PassThru; if (!$p.WaitForExit(120000)) { throw 'установщик завис' }; $p.ExitCode }
Ok 'установка без прав администратора' ((Setup @('/TASKS=desktop')) -eq 0 -and (Test-Path $app))
Ok 'ярлыки' ((Test-Path "$([Environment]::GetFolderPath('Programs'))\Мое_лента.lnk") -and (Test-Path "$([Environment]::GetFolderPath('Desktop'))\Мое_лента.lnk"))
Ok 'копия установщика для отката' (Test-Path "$data\setups\*.exe")
$p = Start-Process $app -PassThru; Start-Sleep 15; Ok 'программа работает' (!$p.HasExited); Ok 'база создана' (Test-Path "$data\web")
Set-Content "$data\copies-mark.txt" 'x'
Ok 'установка поверх запущенной программы' ((Setup @('/RELAUNCH')) -eq 0); Start-Sleep 8
Ok 'программа открылась снова' (@(Get-Process MoeLenta -ErrorAction SilentlyContinue).Count -ge 1); Ok 'данные на месте после обновления' ((Test-Path "$data\copies-mark.txt") -and (Test-Path "$data\web"))
$un = Get-ChildItem "$env:LOCALAPPDATA\Programs\MoeLenta\unins*.exe" | Select-Object -First 1
$p = Start-Process $un.FullName -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES' -PassThru; $p.WaitForExit(60000) | Out-Null; Start-Sleep 6
Ok 'удаление' (!(Test-Path $app)); Ok 'данные остались после удаления' (Test-Path "$data\copies-mark.txt"); Ok 'автозапуск снят' (!(Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name MoeLenta -ErrorAction SilentlyContinue))
"Установщик: не прошло $bad"; exit $bad
