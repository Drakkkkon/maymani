# Время запуска, память, процессор и сеть установленного каталога на этой машине.
param([string]$Entry='hub.py',[string]$Name='Мои сайты',[int]$Seconds=60)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$root="$env:LOCALAPPDATA\Programs\Hub";$times=@()
foreach($n in 1..5){$t=[Diagnostics.Stopwatch]::StartNew();$p=Start-Process "$root\runtime\pythonw.exe" "`"$root\$Entry`"" -PassThru
 while($p.MainWindowHandle -eq 0 -and $t.ElapsedMilliseconds -lt 60000 -and -not $p.HasExited){Start-Sleep -Milliseconds 20;$p.Refresh()}
 $times+=$t.ElapsedMilliseconds;if($n -lt 5){Stop-Process $p -Force;Start-Sleep 2}}
Start-Sleep 15;$p.Refresh();$c0=$p.TotalProcessorTime.TotalSeconds;Start-Sleep $Seconds;$p.Refresh();$c=$p.TotalProcessorTime.TotalSeconds-$c0
"ЗАМЕР $Name | окно, мс: $($times -join ', ') | память, МБ: $([math]::Round($p.WorkingSet64/1MB)) (своя $([math]::Round($p.PrivateMemorySize64/1MB))) | процессор за $Seconds с покоя: $([math]::Round($c,2)) с"
Stop-Process $p -Force
