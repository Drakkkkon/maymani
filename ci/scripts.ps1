# CI only: run the shipped .cmd files as the owner does, with a space in the user folder, embeddable Python and real dialogs.
$ErrorActionPreference='Stop'
$user="$env:RUNNER_TEMP\ASUS F15"; $loc="$user\AppData\Local"; $studio="$loc\Programs\ClassicStudio"; $root="$loc\ClassicStudio\v2\Projects"
New-Item -ItemType Directory -Force "$studio\runtime\Lib\site-packages","$root\photopost","$user\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup" | Out-Null
Invoke-WebRequest https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip -OutFile py.zip; Expand-Archive py.zip "$studio\runtime" -Force
Copy-Item zig\ziglang "$studio\runtime\Lib\site-packages\ziglang" -Recurse
Copy-Item classic-mcp\previous\classic_mcp-0.5.10.py "$studio\classic_mcp.py"
Copy-Item classic-mcp\testapp.c "$root\photopost\app.c"
[IO.File]::WriteAllText("$root\photopost\project.json",'{"id":"kz.classic.photopost","name":"Test","type":"gallery"}')
[IO.File]::WriteAllText("$loc\ClassicStudio\v2\mcp-allowed.json",'{"projects":{"photopost":"kz.classic.photopost"}}')
$env:LOCALAPPDATA=$loc; $env:APPDATA="$user\AppData\Roaming"
$pkg="$user\Downloads\ClassicStudio MCP"; New-Item -ItemType Directory -Force "$user\Downloads" | Out-Null; Copy-Item classic-mcp $pkg -Recurse
$clicker={ param($n)
 Add-Type 'using System;using System.Runtime.InteropServices;public class W{[DllImport("user32.dll",CharSet=CharSet.Unicode)]public static extern IntPtr FindWindow(string c,string t);[DllImport("user32.dll")]public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);}'
 for($i=0;$i -lt 1200;$i++){ $h=[W]::FindWindow('#32770','Classic Studio MCP'); if($h -ne [IntPtr]::Zero){ Start-Sleep -Milliseconds 300; [W]::PostMessage($h,0x111,[IntPtr]$n,[IntPtr]0)|Out-Null; "clicked $n"; Start-Sleep 1 }; Start-Sleep -Milliseconds 200 } }
function Go($name,$in){ $global:LASTEXITCODE=0; "`n=== $name"; $in | cmd /c "`"$pkg\$name`"" 2>&1 | ForEach-Object { "$_" }; "=== exit $LASTEXITCODE"; $script:rc=$LASTEXITCODE }
function Need($ok,$what){ if(-not $ok){ throw "FAILED: $what" } else { "OK: $what" } }
"--- owner answers No"; $j=Start-Job $clicker -ArgumentList 7
Go '01-install.cmd' "Y`n"; Need ($rc -ne 0) 'refusal stops installation'; Need (-not (Test-Path "$studio\mcp-0.5.11")) 'nothing installed after refusal'
Stop-Job $j; Remove-Job $j -Force; "--- owner answers Yes"; $j=Start-Job $clicker -ArgumentList 6
Go '01-install.cmd' "Y`n"; Need ($rc -eq 0) 'installed'
Go '04-session-status.cmd' "`n"; Need ($rc -eq 0) 'status'
Go '08-full-test.cmd' "`n"; Need ($rc -eq 0) 'full test'
Go '07-test-lpac.cmd' "`n"; Need ($rc -eq 0) 'old 07 name works'
Need ((Get-ChildItem "$studio\mcp-reports\*.txt").Count -ge 2) 'reports written'
Go '02-start-session.cmd' "`n"; Need ($rc -eq 0) 'session start'
"--- stdio client (Claude Desktop command line)"
$py="$studio\runtime\python.exe"; $f="$studio\classic_mcp.py"
$q='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}'+"`n"+'{"jsonrpc":"2.0","method":"notifications/initialized"}'+"`n"+'{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"diagnostics","arguments":{}}}'+"`n"
$o=$q | & $py -X utf8 -B $f; $o; Need (($o -join '') -match '\\"state\\": \\"passed\\"') 'stdio works and sees the passed gate'
"--- server"; $p=Start-Process $py -ArgumentList '-X','utf8','-B',"`"$studio\mcp-0.5.11\server.py`"",'--no-browser' -PassThru -RedirectStandardOutput srv.txt
for($i=0;$i -lt 40 -and -not (Select-String -Quiet 'http://127.0.0.1:8766' srv.txt);$i++){Start-Sleep -Milliseconds 500}
$key=(Select-String '/#(\S+)' srv.txt).Matches[0].Groups[1].Value
$api={param($a,$b) (Invoke-RestMethod "http://127.0.0.1:8766/api/$a" -Method Post -Headers @{'X-Panel-Key'=$key} -ContentType 'application/json' -Body $b)}
$tok=(& $api 'client/add' '{"name":"Claude"}').data.token
function Tool($n,$a){ $r=Invoke-RestMethod http://127.0.0.1:8765/mcp -Method Post -Headers @{Authorization="Bearer $tok"} -ContentType 'application/json' -Body ('{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"'+$n+'","arguments":'+$a+'}}'); $r.result.content[0].text | ConvertFrom-Json }
$b=Tool 'build' '{"project":"photopost"}'; for($i=0;$i -lt 90;$i++){ $s=Tool 'job_status' ('{"project":"photopost","job":"'+$b.job+'"}'); if($s.state -in 'completed','failed'){break}; Start-Sleep 1 }
$s | ConvertTo-Json -Depth 5; Need ($s.state -eq 'completed') 'IPA built through the installed server'
Go '03-stop-session.cmd' "`n"; Need ($rc -eq 0) 'stop'
Stop-Process $p; Start-Sleep 1
Go '10-autostart-on.cmd' "Y`n"; Get-Content "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\ClassicStudioMCP.cmd"; Go '11-autostart-off.cmd' "`n"; Need (-not (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\ClassicStudioMCP.cmd")) 'autostart removed'
Go '05-rollback.cmd' "Y`n"; Need ($rc -eq 0) 'rollback'; Need ((Get-FileHash "$studio\classic_mcp.py").Hash -eq (Get-FileHash classic-mcp\previous\classic_mcp-0.5.10.py).Hash) '0.5.10 restored exactly'
Stop-Job $j; Receive-Job $j; "ALL SCRIPT TESTS PASSED"
