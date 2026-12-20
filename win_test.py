import os,sys,subprocess,secrets,time,tempfile
from pathlib import Path
sys.path.insert(0,'src')
from features import automation
from extra import run_steps
with tempfile.TemporaryDirectory() as d:
 title='FluentTest-'+secrets.token_hex(8)
 marker=Path(d)/'result'
 script="""Add-Type -AssemblyName System.Windows.Forms
 $f=New-Object System.Windows.Forms.Form
 $f.Text=$env:TITLE
 $b=New-Object System.Windows.Forms.Button
 $b.Text='ConfirmTest'
 $b.Width=170
 $b.FlatStyle='System'
 $b.AccessibleName='ConfirmTest'
 $b.AccessibleRole='PushButton'
 $f.StartPosition='CenterScreen'
 $b.Add_Click({[IO.File]::AppendAllText($env:MARKER,'X')})
 $f.Controls.Add($b)
 $f.TopMost=$true
 [void]$f.ShowDialog()"""
 p=subprocess.Popen(['powershell.exe','-NoProfile','-STA','-Command',script],env=dict(os.environ,TITLE=title,MARKER=str(marker)))
 try:
  report=run_steps([[title,'ConfirmTest',False],[title,'ConfirmTest',True],[title,'AbsentButton',False],[title,'ConfirmTest',True]],wait=7)
  print(report)
  assert len(report)==3 and report[-1][-1].startswith('Ошибка') and marker.read_text()=='X'
 finally:
  p.terminate();p.wait()
print('UI Automation PASS')

