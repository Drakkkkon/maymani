"""Что стоит на этом компьютере: версии файлов, записи программ, запущенные процессы. Только чтение."""
import os,re,sys
from pathlib import Path
UNINSTALL=r'Software\Microsoft\Windows\CurrentVersion\Uninstall'
def build():return sys.getwindowsversion().build if os.name=='nt' else 0
def arch():
 import platform
 m=platform.machine().lower();return 'x64' if m in ('amd64','x86_64') else 'arm64' if m in ('arm64','aarch64') else m
def registry(key):
 """Запись «Приложения и возможности»: {'version','name','dir'} или {}."""
 if os.name!='nt' or not key:return {}
 import winreg
 for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
  try:
   with winreg.OpenKey(root,UNINSTALL+'\\'+key) as k:
    def v(n):
     try:return str(winreg.QueryValueEx(k,n)[0])
     except OSError:return ''
    return dict(version=v('DisplayVersion').strip(),name=v('DisplayName'),dir=v('InstallLocation').strip().strip('"').rstrip('\\'),root=root)
  except OSError:pass
 return {}
def set_version(key,version):
 """Возвращает прежний номер в записи Windows после отката."""
 if os.name!='nt':return
 import winreg
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,UNINSTALL+'\\'+key,0,winreg.KEY_SET_VALUE) as k:winreg.SetValueEx(k,'DisplayVersion',0,winreg.REG_SZ,version)
 except OSError:pass
def file_version(path):
 if os.name!='nt':return ''
 import ctypes
 from ctypes import wintypes as w
 V=ctypes.windll.version;n=V.GetFileVersionInfoSizeW(str(path),None)
 if not n:return ''
 b=ctypes.create_string_buffer(n)
 if not V.GetFileVersionInfoW(str(path),0,n,b):return ''
 p=ctypes.c_void_p();u=w.UINT()
 if not V.VerQueryValueW(b,'\\',ctypes.byref(p),ctypes.byref(u)) or u.value<52:return ''
 d=(w.DWORD*13).from_address(p.value);v=[d[2]>>16,d[2]&0xFFFF,d[3]>>16,d[3]&0xFFFF]
 while len(v)>3 and v[-1]==0:v.pop()
 return '.'.join(map(str,v)) if any(v) else ''
def running(folder):
 """Имена программ, запущенных из этой папки."""
 if os.name!='nt':return []
 import ctypes
 from ctypes import wintypes as w
 from links import inside
 K=ctypes.windll.kernel32;P=ctypes.windll.psapi;K.OpenProcess.restype=w.HANDLE;K.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];K.CloseHandle.argtypes=[w.HANDLE]
 K.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
 ids=(w.DWORD*8192)();got=w.DWORD();out=[]
 if not P.EnumProcesses(ids,ctypes.sizeof(ids),ctypes.byref(got)):return []
 for i in ids[:got.value//4]:
  h=K.OpenProcess(0x1000,False,i)
  if not h:continue
  try:
   b=ctypes.create_unicode_buffer(2048);n=w.DWORD(2048)
   if K.QueryFullProcessImageNameW(h,0,b,ctypes.byref(n)) and inside(b.value,folder):out.append(Path(b.value).name)
  finally:K.CloseHandle(h)
 return sorted(set(out))
TRIAL=re.compile(r'(?i)(?:^|[\W_])(?:test|тест|beta|бета|dev|rc\d*|debug|preview|проверка)(?:$|[\W_\d])')
def trial(text):return bool(TRIAL.search(str(text)))
def path_version(path):
 """Номер из имени файла или двух ближайших папок: Klik_Windows_v0.2.0-alpha."""
 p=Path(path)
 for s in (p.stem,*[x.name for x in list(p.parents)[:2]]):
  m=re.search(r'(?i)(?:^|[ _-])v?(\d+\.\d+(?:\.\d+)?(?:-(?:alpha|beta|rc)[.\d]*)?)(?:$|[ _)-])',s)
  if m:return m[1]
 return ''
