$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
function Check($n,$ok,$i=''){if($ok){"ПРОШЛО  $n $i"}else{"ОШИБКА  $n $i";$script:bad=1}}
$bad=0;$root="$env:LOCALAPPDATA\Programs\Hub";$hub="$env:LOCALAPPDATA\Hub";$desk=[Environment]::GetFolderPath('DesktopDirectory')
Invoke-WebRequest https://github.com/Drakkkkon/maymani/releases/download/hub-v0.6.5/Hub-Setup-0.6.5.exe -OutFile old.exe
Start-Process ./old.exe '/S' -Wait
Check 'Прежний Hub 0.6.5 стоит' ((Test-Path "$root\hub.py") -and (Test-Path "$desk\Hub.lnk"))
./hub-desktop/measure.ps1 -Name 'Hub 0.6.5' -Seconds 30
# Признаки закрытых модулей Hub 0.8: сами модули в открытый репозиторий не выкладываются
New-Item -ItemType Directory -Force $hub | Out-Null
Set-Content "$root\mycloud.py" '# метка' -Encoding utf8; Add-Content "$root\hub.py" "`n# метка прежнего окна" -Encoding utf8
Set-Content "$hub\hub.json" '{"dark":true,"installed":{},"cloud_root":"D:\\MyCloud","private_mode":false,"read":[]}' -Encoding utf8NoBOM
$h=(Get-FileHash "$root\hub.py").Hash;$new=(Get-ChildItem package -Filter *.exe)[0].FullName
$t=[Diagnostics.Stopwatch]::StartNew();$p=Start-Process $new '/S' -Wait -PassThru
Check 'Установка поверх закончилась' ($p.ExitCode -eq 0) "код $($p.ExitCode), $([int]$t.Elapsed.TotalSeconds) с"
Check 'Окно прежнего Hub сохранено как было' ((Get-FileHash "$root\hub_classic.py").Hash -eq $h)
Check 'Копия прежнего Hub в резерве' ((Get-FileHash "$hub\UpdateBackups\before-1.0.0\hub.py").Hash -eq $h)
Check 'Модули MyCloud на месте' (Test-Path "$root\mycloud.py")
Check 'Настройки не изменились' ((Get-Content "$hub\hub.json" -Raw) -match 'MyCloud')
$l=@(Get-ChildItem $desk -Filter *.lnk | Where-Object {$_.BaseName -in 'Hub','Мои сайты'});Check 'Ярлык каталога один' ($l.Count -eq 1 -and $l[0].BaseName -eq 'Мои сайты') ($l.Name -join ', ')
$k=@(Get-ChildItem HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall | ForEach-Object {Get-ItemProperty $_.PSPath} | Where-Object {$_.InstallLocation -eq $root});Check 'В списке программ Windows одна запись' ($k.Count -eq 1 -and $k[0].DisplayVersion -eq '1.0.0') "$($k.DisplayName) $($k.DisplayVersion)"
# Обновление каталога, пока он открыт: установщик ждёт закрытия и сам открывает новый
Start-Process "$root\Hub.exe";Start-Sleep 8;$a=Get-Process pythonw -ErrorAction SilentlyContinue;Check 'Каталог открылся через Hub.exe' ($null -ne $a)
$s=Start-Process $new '/S /RELAUNCH' -PassThru;Start-Sleep 6;Check 'Установщик ждёт закрытия' (-not $s.HasExited)
$a.CloseMainWindow() | Out-Null;$s.WaitForExit(120000) | Out-Null;Start-Sleep 8
Check 'После обновления каталог открылся сам' ($null -ne (Get-Process pythonw -ErrorAction SilentlyContinue)) "код $($s.ExitCode)"
Get-Process pythonw -ErrorAction SilentlyContinue | ForEach-Object {$_.CloseMainWindow()|Out-Null};Start-Sleep 3;Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
Set-Content "$hub\hub.json" '{"dark":false,"installed":{},"cloud_root":"D:\\MyCloud","private_mode":false,"read":[]}' -Encoding utf8NoBOM
Remove-Item "$root\mycloud.py"
exit $bad
