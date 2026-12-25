# Ставит настоящие установщики владельца на чистую Windows и записывает, что они сделали. Ничего не публикует.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$items=@(
 @{id='money';url='https://github.com/Drakkkkon/maymani/raw/archives/money/MyMoney_Setup_v4.30.0.exe';args='/S'},
 @{id='ilife';url='https://github.com/Drakkkkon/maymani/raw/archives/ilife/iLife_Lite_Setup_v2.16.0.exe';args='/S'},
 @{id='limity';url='https://github.com/Drakkkkon/maymani/raw/archives/limity/Moe_limity_Setup_1.2.0.exe';args='/S'},
 @{id='novelly';url='https://github.com/Drakkkkon/maymani/raw/archives/novelly/Moe_novelly_v1.0.0_Windows.zip';args='/S'},
 @{id='gorod';url='https://github.com/Drakkkkon/maymani/raw/archives/gorod/Moe_gorod_Setup_1.53.1.exe';args='/S'},
 @{id='youtube';url='https://github.com/Drakkkkon/maymani/releases/download/youtube-v0.6.0/Moe_youtube_server_Setup_v0.6.0.exe';args='/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'},
 @{id='fluent';url='https://github.com/Drakkkkon/maymani/releases/download/fluent-v0.13.0/MasterInstaller.exe';args='/S'},
 @{id='ai-center';url='https://drakkkkon.github.io/maymani/ai-center/AI-Center-Setup-0.2.0.exe';args='/S'})
function Keys {
 Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall' -ErrorAction SilentlyContinue | ForEach-Object {$_.Name}
}
function Links { Get-ChildItem ([Environment]::GetFolderPath('DesktopDirectory')),([Environment]::GetFolderPath('Programs')) -Filter *.lnk -Recurse -ErrorAction SilentlyContinue | ForEach-Object {$_.FullName} }
$w=New-Object -ComObject WScript.Shell
New-Item -ItemType Directory -Force probe | Out-Null
foreach($i in $items){
 $k0=@(Keys);$l0=@(Links);$p0=@(Get-Process | ForEach-Object Id)
 $f=Join-Path probe ([IO.Path]::GetFileName($i.url))
 Invoke-WebRequest $i.url -OutFile $f
 if($f -like '*.zip'){Expand-Archive $f "probe\$($i.id)" -Force;$f=(Get-ChildItem "probe\$($i.id)" -Filter *.exe -Recurse | Select-Object -First 1).FullName}
 $t=Get-Date
 $p=Start-Process (Resolve-Path $f) -ArgumentList $i.args -PassThru
 $done=$p.WaitForExit(180000)
 if(-not $done){$p.Kill()}
 "=== $($i.id) exit=$($p.ExitCode) done=$done sec=$([int]((Get-Date)-$t).TotalSeconds)"
 Start-Sleep 2
 foreach($k in @(Keys)|Where-Object{$k0 -notcontains $_}){$v=Get-ItemProperty ("Registry::"+$k);"KEY $k";"  name=$($v.DisplayName) version=$($v.DisplayVersion) dir=$($v.InstallLocation) icon=$($v.DisplayIcon) quiet=$($v.QuietUninstallString) un=$($v.UninstallString)"}
 foreach($l in @(Links)|Where-Object{$l0 -notcontains $_}){$s=$w.CreateShortcut($l);"LNK $l -> $($s.TargetPath) $($s.Arguments) icon=$($s.IconLocation)"}
 foreach($q in Get-Process|Where-Object{$p0 -notcontains $_.Id -and $_.Path -like "$env:LOCALAPPDATA*"}){"RUN $($q.Path)"}
}
Get-ChildItem "$env:LOCALAPPDATA\Programs" | ForEach-Object {$_.Name;Get-ChildItem $_.FullName -Filter *.exe -Recurse | ForEach-Object {"   $($_.FullName) fv=$($_.VersionInfo.FileVersion) pv=$($_.VersionInfo.ProductVersion) $((Get-FileHash $_.FullName).Hash.Substring(0,12))"}}
