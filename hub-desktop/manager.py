"""Verified downloads via Hub SDK; safe portable zip installation."""
import os, re, shutil, stat, tempfile, uuid, zipfile
from pathlib import Path
from hub_sdk import (MAX_DOWNLOAD, MAX_EXTRACT, MAX_FILES, HOSTS, RESERVED, safe_id,
 trusted, TrustedRedirect, release_supported, download, parts, version_key, available_update)
def unpack(home,aid,release,archive,progress=lambda n,t:None,cancel=lambda:False):
 aid=safe_id(aid);v=re.sub(r'[^0-9A-Za-z._-]','_',str(release.get('v','version')))[:90].strip('.') or 'version'
 root=Path(home)/'Installed'/aid;root.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.staging-',dir=root));dest=root/(v+'-'+release.get('sha256','')[:10]+'-'+uuid.uuid4().hex[:8])
 try:
  with zipfile.ZipFile(archive) as z:
   entries=z.infolist();total=sum(i.file_size for i in entries)
   if len(entries)>MAX_FILES or total>MAX_EXTRACT:raise ValueError('Архив превышает допустимый размер')
   seen={};done=0
   for i in entries:
    if cancel():raise InterruptedError('Установка отменена')
    pp=parts(i.filename);key='/'.join(pp).casefold()
    mode=i.external_attr>>16
    if (i.flag_bits&1) or stat.S_ISLNK(mode) or (stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR)):raise ValueError('Неподдерживаемая запись ZIP')
    if key in seen:raise ValueError('Повторяющийся путь ZIP')
    seen[key]=i.is_dir()
    out=stage.joinpath(*pp)
    if i.is_dir():out.mkdir(parents=True,exist_ok=True);continue
    out.parent.mkdir(parents=True,exist_ok=True)
    with z.open(i) as src,out.open('xb') as f:
     while True:
      if cancel():raise InterruptedError('Установка отменена')
      buf=src.read(256*1024)
      if not buf:break
      f.write(buf);done+=len(buf);progress(done,total)
   all_exe=sorted((p.relative_to(stage) for p in stage.rglob('*') if p.is_file() and p.suffix.lower()=='.exe' and not re.search(r'(?i)(unins|uninstall|crashpad|crashreport|vc_redist|dxsetup|updater|update-helper)',p.name)),key=lambda p:(len(p.parts),str(p).casefold()))
   if not all_exe:raise ValueError('В архиве нет исполняемых файлов Windows')
  stage.rename(dest)
  return dest,[dest/p for p in all_exe]
 except BaseException:
  shutil.rmtree(stage,ignore_errors=True);raise
