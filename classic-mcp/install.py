"""Local installer, rollback and session control. No network. Every version lives in its own folder; nothing old is deleted."""
import argparse,json,os,shutil,sys,uuid,zipfile
from pathlib import Path
HERE=Path(__file__).absolute().parent
sys.path.insert(0,str(HERE))
import classic_mcp as M
from classic_mcp import Bridge,PACKAGE,PACKAGE_FILES,VERSION,active_lease,chain,consent,digest,plain,put,read,response,start_session,stop_session
from preflight import file_sha,toolchain_check,tree_sha
KNOWN=("0.5.10","0.5.9") # exact bytes of these versions are shipped in previous/ and may be updated
EXTRA=("install.py","README-RU.md","CHANGELOG.md","SECURITY.md","TEST-REPORT.md","CONNECT-RU.md","SHA256SUMS.txt")
WHEEL="ziglang-0.13.0-py3-none-win_amd64.whl"

def manifest(folder):
    """SHA256SUMS.txt covers every file of the release."""
    out={}
    for line in read(folder/"SHA256SUMS.txt").decode("ascii").splitlines():
        h,_,n=line.partition("  ")
        if not M.HASH.fullmatch(h) or n.startswith("/") or ".." in n.split("/") or "\\" in n or ":" in n:raise ValueError("Некорректный SHA256SUMS.txt")
        out[n]=h
    return out
def verify(folder,names):
    m=manifest(folder)
    for n in names:
        if n=="SHA256SUMS.txt":continue
        if n not in m or file_sha(folder/n)!=m[n]:raise ValueError("Файл "+n+" повреждён или изменён. Распакуйте архив заново.")
def replace(p,b):
    t=p.parent/(".classic-mcp-"+uuid.uuid4().hex+".tmp")
    try:put(t,b);M.swap(t,p)
    finally:
        if t.exists():t.unlink()

def zig_sources(studio):
    """Only places that belong to Classic Studio or to this package. The rest of the disk is not searched."""
    for r in (HERE/"SDK",studio/"runtime",studio/"ziglang"):
        if r.is_dir():
            for sub in ("","ziglang","Lib/site-packages/ziglang","lib/site-packages/ziglang","site-packages/ziglang"):
                if (r/sub/"zig.exe").is_file() and (r/sub/"lib"/"include").is_dir():yield r/sub
def toolchain_install(studio,dest,sources=None):
    """Copy only zig.exe, its C headers and licence; accept only the pinned bytes."""
    if dest.exists():toolchain_check(dest);return "компилятор уже на месте"
    tmp=dest.with_name("toolchain-"+uuid.uuid4().hex);tmp.mkdir();seen=[]
    try:
        for z in (zig_sources(studio) if sources is None else sources):
            h=file_sha(z/"zig.exe");seen.append(h[:12])
            if h!=M.ZIG_SHA:continue
            shutil.copyfile(z/"zig.exe",tmp/"zig.exe");shutil.copytree(z/"lib"/"include",tmp/"include")
            if (z/"LICENSE").exists():shutil.copyfile(z/"LICENSE",tmp/"LICENSE")
            toolchain_check(tmp);M.swap(tmp,dest);return "компилятор Zig 0.13.0 взят из Classic Studio"
        w=HERE/WHEEL
        if w.exists():
            with zipfile.ZipFile(plain(w)) as f:
                for i in f.infolist():
                    n=i.filename;t=tmp/"zig.exe" if n=="ziglang/zig.exe" else tmp/"LICENSE" if n=="ziglang/LICENSE" else tmp/"include"/n[len("ziglang/lib/include/"):] if n.startswith("ziglang/lib/include/") and not n.endswith("/") else None
                    if t is None:continue
                    if ".." in n.split("/") or "\\" in n or ":" in n:raise ValueError("Недопустимый путь в архиве Zig")
                    t.parent.mkdir(parents=True,exist_ok=True)
                    with f.open(i) as a,t.open("xb") as b:shutil.copyfileobj(a,b,1<<20)
            toolchain_check(tmp);M.swap(tmp,dest);return "компилятор Zig 0.13.0 взят из "+WHEEL
    finally:
        if tmp.exists():shutil.rmtree(tmp)
    raise ValueError("Не найден Zig 0.13.0"+(" (найдены другие версии: "+", ".join(seen)+")" if seen else "")+". Скачайте "+WHEEL+" со страницы https://pypi.org/project/ziglang/0.13.0/#files, положите рядом с 01-install.cmd и повторите.")

def baseline(data):
    for v in KNOWN:
        if data==read(HERE/"previous"/("classic_mcp-"+v+".py")):return v
def update(studio,root,approve=consent,sources=None):
    studio=chain(Path(studio).absolute());root=chain(Path(root).absolute());target=studio/"classic_mcp.py";dest=studio/PACKAGE
    verify(HERE,[*PACKAGE_FILES,"install.py",*("previous/classic_mcp-"+v+".py" for v in KNOWN)])
    old=read(target);new=read(HERE/"classic_mcp.py");b=Bridge(root,approve);access=read(root.parent/"mcp-allowed.json",8192)
    for key in b.allowed():b.project(key)
    was="0.5.11" if old==new else baseline(old)
    if not was:raise ValueError("Установлена неизвестная версия classic_mcp.py; обновление остановлено, ничего не изменено")
    if was=="0.5.11" and (dest/"toolchain").exists():verify(dest,PACKAGE_FILES);toolchain_check(dest/"toolchain");return "Версия 0.5.11 уже установлена."
    approve("Установить Classic Studio MCP "+VERSION+"?\nНовая папка: "+PACKAGE+". Версия "+was+" сохраняется для отката.\nПроекты, настройки и список доступа не меняются. Интернет не используется.")
    if read(target)!=old:raise ValueError("MCP изменился во время подтверждения")
    if dest.exists():verify(dest,PACKAGE_FILES)
    else:
        tmp=studio/(PACKAGE+"-"+uuid.uuid4().hex);tmp.mkdir()
        try:
            for n in (*PACKAGE_FILES,*EXTRA):
                if n in PACKAGE_FILES or (HERE/n).exists():put(tmp/n,read(HERE/n,4<<20))
            (tmp/"previous").mkdir()
            for v in KNOWN:n="previous/classic_mcp-"+v+".py";put(tmp/n,read(HERE/n))
            verify(tmp,PACKAGE_FILES);M.swap(tmp,dest)
        finally:
            if tmp.exists():shutil.rmtree(tmp)
    note=toolchain_install(studio,dest/"toolchain",sources)
    if was!="0.5.11":
        backup=studio/("classic_mcp."+was.replace(".","")+"-backup.py")
        if backup.exists() and read(backup)!=old:raise ValueError("Резервная копия "+was+" отличается от установленной; остановлено")
        if not backup.exists():put(backup,old)
        if read(backup)!=old:raise ValueError("Резервная копия не прошла проверку")
        stop_session(b);state=studio/".mcp-0511-previous.json"
        M.atomic_json(state,{"previous":was,"sha256":digest(old)})
        try:
            replace(target,new)
            if read(target)!=new:raise ValueError("Ошибка проверки записи")
            names={x["name"] for x in response(b,{"id":1,"method":"tools/list"})["result"]["tools"]}
            if not {"projects","source","status","edit_source","backups","rollback","test","diagnostics","build"}<=names:raise ValueError("Ошибка проверки инструментов")
            if read(root.parent/"mcp-allowed.json",8192)!=access:raise ValueError("Список доступа изменился")
        except Exception:
            if read(target)==new:replace(target,old)
            raise
    return "Установлено: "+VERSION+"; "+note+". Версия "+was+" сохранена. Теперь запустите 08-full-test.cmd: до успешной проверки сборка заблокирована."

def rollback(studio,root,approve=consent):
    studio=chain(Path(studio).absolute());target=studio/"classic_mcp.py";old=read(target)
    if old!=read(HERE/"classic_mcp.py"):raise ValueError("Сейчас установлена не 0.5.11")
    s=json.loads(read(studio/".mcp-0511-previous.json",4096));was=s.get("previous")
    if was not in KNOWN:raise ValueError("Неизвестная предыдущая версия")
    original=read(studio/("classic_mcp."+was.replace(".","")+"-backup.py"))
    if digest(original)!=s.get("sha256") or baseline(original)!=was:raise ValueError("Резервная копия "+was+" повреждена; откат остановлен")
    approve("Вернуть версию "+was+"?\nПапка "+PACKAGE+" и все проекты останутся на месте. Сеанс ИИ будет остановлен.")
    if read(target)!=old:raise ValueError("MCP изменился")
    M.emergency_stop(Bridge(root,approve));g=M.gate_path(Path(root))
    if g.exists():plain(g).unlink()
    replace(target,original)
    if read(target)!=original:raise ValueError("Ошибка проверки отката")
    return "Версия "+was+" восстановлена побайтно."

def control(root,mode,key="photopost",build=True,approve=consent):
    b=Bridge(root,approve,"владелец")
    if mode=="start":start_session(b,key,build);return "Сеанс проекта "+key+" активен 60 минут."
    if mode=="stop":return "Сеанс остановлен, отменено заданий: "+str(M.emergency_stop(b))
    l=active_lease(b.root);return "Сеанс активен: %s, осталось %d мин"%(l["project"],M.seconds_left(l)//60) if l else "Сеанс выключен"

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--studio-dir",type=Path);g=ap.add_mutually_exclusive_group()
    g.add_argument("--rollback",action="store_true");g.add_argument("--session",choices=("start","stop","status"));ap.add_argument("--project",default="photopost");a=ap.parse_args()
    if os.name!="nt":sys.exit("Установка и управление только на Windows")
    loc=os.environ.get("LOCALAPPDATA")
    if not loc:sys.exit("LOCALAPPDATA отсутствует")
    root=Path(loc)/"ClassicStudio"/"v2"/"Projects";studio=a.studio_dir or Path(loc)/"Programs"/"ClassicStudio"
    try:print(control(root,a.session,a.project) if a.session else rollback(studio,root) if a.rollback else update(studio,root))
    except Exception as e:sys.exit("Операция остановлена: "+str(e))
if __name__=="__main__":main()
