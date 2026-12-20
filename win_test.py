import os,sys,subprocess,secrets,time,tempfile
from pathlib import Path
sys.path.insert(0,'src')
from features import automation
from extra import run_steps
with tempfile.TemporaryDirectory() as d:
 title='FluentTest-'+secrets.token_hex(8)
 marker=Path(d)/'result'
 script="""Add-Type -AssemblyName PresentationFramework
 $f=New-Object System.Windows.Window
 $f.Title=$env:TITLE
 $f.Width=320
 $f.Height=200
 $b=New-Object System.Windows.Controls.Button
 $b.Content='ConfirmTest'
 [System.Windows.Automation.AutomationProperties]::SetName($b,'ConfirmTest')
 $f.Content=$b
 $b.Add_Click({[IO.File]::AppendAllText($env:MARKER,'X')})

 $f.TopMost=$true
 [void]$f.ShowDialog()"""
 p=subprocess.Popen(['powershell.exe','-NoProfile','-STA','-Command',script],env=dict(os.environ,TITLE=title,MARKER=str(marker)))
 try:
  report=run_steps([[title,'ConfirmTest',False],[title,'ConfirmTest',True],[title,'AbsentButton',False],[title,'ConfirmTest',True]],wait=3)
  print(report)
  assert len(report)==3 and report[-1][-1].startswith('Ошибка') and marker.read_text()=='X'
 finally:
  p.terminate();p.wait()
print('UI Automation PASS')
