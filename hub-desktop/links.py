"""Ярлыки Windows без PowerShell: чтение .lnk разбором файла, запись через системный IShellLink."""
import os,struct,time
from pathlib import Path
def _z(b,at,wide=False):
 if wide:
  e=at
  while e+1<len(b) and b[e:e+2]!=b'\0\0':e+=2
  return b[at:e].decode('utf-16le','replace')
 e=b.find(b'\0',at);b=b[at:e if e>=0 else len(b)]
 for enc in (('mbcs','cp1251') if os.name=='nt' else ('utf8','cp1251')):
  try:return b.decode(enc)
  except (UnicodeDecodeError,LookupError):pass
 return b.decode('latin1')
def read(path):
 """{'target','arguments','working','icon'} или None. Ничего не запускает."""
 try:
  p=Path(path)
  if p.stat().st_size>262144:return None
  b=p.read_bytes()
  if len(b)<0x4C or b[:4]!=b'L\0\0\0':return None
  f,=struct.unpack_from('<I',b,0x14);at=0x4C;out=dict(target='',arguments='',working='',icon='')
  if f&1:at+=2+struct.unpack_from('<H',b,at)[0]
  if f&2:
   size,head,flags=struct.unpack_from('<III',b,at)
   if flags&1:
    if head>=0x24:
     lo,su=struct.unpack_from('<II',b,at+0x1C);out['target']=_z(b,at+lo,True)+_z(b,at+su,True)
    else:
     lo,=struct.unpack_from('<I',b,at+0x10);su,=struct.unpack_from('<I',b,at+0x18);out['target']=_z(b,at+lo)+_z(b,at+su)
   at+=size
  wide=bool(f&0x80)
  for bit,key in ((4,None),(8,None),(16,'working'),(32,'arguments'),(64,'icon')):
   if f&bit:
    n,=struct.unpack_from('<H',b,at);at+=2;n*=2 if wide else 1;s=b[at:at+n];at+=n
    if key:out[key]=s.decode('utf-16le' if wide else 'mbcs' if os.name=='nt' else 'cp1251','replace')
  while at+8<=len(b):
   n,sig=struct.unpack_from('<II',b,at)
   if n<8:break
   if sig==0xA0000001 and not out['target']:out['target']=_z(b,at+8+260,True)
   at+=n
  for k in ('target','working','icon'):out[k]=os.path.expandvars(out[k])
  return out
 except (OSError,struct.error,ValueError):return None
def write(path,target,icon=None,arguments='',about=''):
 """Создаёт или заменяет один ярлык. Проводник или антивирус могут на миг занять папку, поэтому есть повтор."""
 for n in range(4):
  try:return _write(path,target,icon,arguments,about)
  except OSError:
   if n==3 or os.name!='nt':raise
   time.sleep(.3)
def _write(path,target,icon,arguments,about):
 # файл появляется целиком: сначала соседний, затем замена
 if os.name!='nt':raise OSError('Ярлыки создаются только в Windows')
 import ctypes,uuid
 from ctypes import wintypes as w
 ole=ctypes.windll.ole32;ole.CoInitializeEx.argtypes=[ctypes.c_void_p,w.DWORD];init=ole.CoInitializeEx(None,2)
 G=lambda s:(ctypes.c_ubyte*16).from_buffer_copy(uuid.UUID(s).bytes_le)
 ole.CoCreateInstance.argtypes=[ctypes.c_void_p,ctypes.c_void_p,w.DWORD,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)];ole.CoCreateInstance.restype=ctypes.c_long
 link=ctypes.c_void_p();file=ctypes.c_void_p()
 def call(o,i,*args,types=()):
  table=ctypes.cast(o,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
  r=ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p,*types)(table[i])(o,*args)
  if r<0:raise OSError('Windows не создала ярлык (%08X)'%(r&0xFFFFFFFF))
 S=ctypes.c_wchar_p;path=Path(path);tmp=path.with_name(uuid.uuid4().hex+'.lnk')
 try:
  if ole.CoCreateInstance(G('00021401-0000-0000-C000-000000000046'),None,1,G('000214F9-0000-0000-C000-000000000046'),ctypes.byref(link))<0:raise OSError('Windows не создала ярлык')
  call(link,20,str(target),types=(S,));call(link,9,str(Path(target).parent),types=(S,))
  if arguments:call(link,11,arguments,types=(S,))
  if about:call(link,7,about[:250],types=(S,))
  if icon:call(link,17,str(icon),0,types=(S,ctypes.c_int))
  call(link,0,G('0000010B-0000-0000-C000-000000000046'),ctypes.byref(file),types=(ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)))
  call(file,6,str(tmp),True,types=(S,w.BOOL));os.replace(tmp,path)
 finally:
  tmp.unlink(missing_ok=True)
  for o in (file,link):
   if o:call(o,2)
  if init>=0:ole.CoUninitialize()
 return path
def key(p):
 """Один вид пути: Windows пишет в ярлык длинное имя, даже если дали короткое (RUNNER~1)."""
 p=os.path.abspath(str(p))
 if os.name=='nt' and not p.startswith('\\\\'):p=os.path.realpath(p)
 return os.path.normcase(p)
def same(a,b):return key(a)==key(b)
def inside(p,folder):
 a=key(p);b=key(folder)
 return a==b or a.startswith(b.rstrip('\\/')+os.sep)
def listing(folder):
 """Ярлыки одной папки, без вложенных."""
 try:files=sorted(p for p in Path(folder).glob('*.lnk') if p.is_file() and not p.is_symlink())[:500]
 except OSError:return []
 return [(p,r) for p in files if (r:=read(p))]
