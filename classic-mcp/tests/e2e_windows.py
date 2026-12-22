"""Whole chain on real Windows with a synthetic project: install -> security test -> server -> session -> edit -> build in the
LPAC sandbox -> compiler error -> fix -> IPA -> cancel -> expiry -> report -> rollback. Uses only a new temporary folder.
Approvals are answered by this script because everything inside that folder is artificial."""
import json,os,shutil,sys,tempfile,time
from pathlib import Path
H=Path(__file__).absolute().parent;PKG=H.parent;sys.path[:0]=[str(PKG)]
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import classic_mcp as M,install
from classic_mcp import digest
def step(t):print("[%s] %s"%(time.strftime("%H:%M:%S"),t),flush=True)
def main():
    if os.name!="nt":sys.exit("Только Windows")
    zigs=[Path(x) for x in sys.argv[1:]];base=Path(tempfile.mkdtemp(prefix="ClassicStudioTest-")).resolve();ok=lambda _:None
    try:
        root=base/"v2"/"Projects";p=root/"photopost";p.mkdir(parents=True);studio=base/"Studio";studio.mkdir()
        good=(PKG/"testapp.c").read_bytes();(p/"app.c").write_bytes(good);(p/"project.json").write_text(json.dumps({"id":"kz.studio.selftest","name":"Самопроверка","type":"gallery"}),"utf8");(base/"v2"/"mcp-allowed.json").write_text('{"projects":{"photopost":"kz.studio.selftest"}}')
        old=(PKG/"previous"/"classic_mcp-0.5.10.py").read_bytes();(studio/"classic_mcp.py").write_bytes(old)
        if not zigs:
            t=PKG/"toolchain";real=lambda s,d,sources=None:(shutil.copytree(t,d),"копия")[1];install.toolchain_install=real if t.exists() else install.toolchain_install
        step(install.update(studio,root,ok,zigs or None));pkg=studio/M.PACKAGE
        # From here on the installed copy is used, exactly as on the owner's computer.
        for n in ("classic_mcp","install","preflight","lpac_native","builder","verify_ipa","server"):sys.modules.pop(n,None)
        sys.path[0]=str(pkg);import classic_mcp as C,preflight,server,install as I
        assert Path(C.__file__).parent==pkg
        win=Path(os.environ["SystemRoot"]);b=C.Bridge(root,ok)
        r=preflight.execute(b,pkg/"toolchain",win,ask=False);print(preflight.text(r));assert r["stage"]=="passed","проверка безопасности не пройдена";assert C.gate_status(root)["state"]=="passed"
        app=server.App(root,pkg/"toolchain",win,0,ok);app.start()
        try:
            import http.client
            def tool(tok,n,**a):
                c=http.client.HTTPConnection("127.0.0.1",app.http.server_address[1],timeout=60);c.request("POST","/mcp",json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":n,"arguments":{"project":"photopost",**a}}}),{"Authorization":"Bearer "+tok,"Content-Type":"application/json"});v=json.loads(c.getresponse().read());c.close();t=v["result"]["content"][0]["text"]
                if v["result"].get("isError"):raise PermissionError(t)
                return json.loads(t)
            def wait(j,*states,limit=180):
                until=time.time()+limit
                while time.time()<until:
                    v=tool(cl,"job_status",job=j)
                    if v["state"] in states or v["state"] in C.FINAL:return v
                    time.sleep(.3)
                raise TimeoutError(str(v))
            cl=app.clients.add("Claude")["token"];gpt=app.clients.add("ChatGPT")["token"]
            try:tool(cl,"build");raise AssertionError("сборка без сеанса")
            except PermissionError:step("без сеанса сборка запрещена")
            C.start_session(b);sha=tool(cl,"source")["sha256"];r=tool(cl,"edit_source",sha256=sha,code=good.decode("utf8")+"\nint broken(void){return missing_name;}\n")
            v=wait(tool(cl,"build")["job"]);assert v["state"]=="failed" and v["errors"][0]["line"]>100 and "missing_name" in v["errors"][0]["message"],v;step("ошибка компилятора получена: строка %d, %s"%(v["errors"][0]["line"],v["errors"][0]["message"]));assert str(base) not in json.dumps(v)
            r=tool(gpt,"rollback",sha256=r["sha256"],backup=r["backup"]);assert (p/"app.c").read_bytes()==good
            t=time.time();j=tool(gpt,"build")["job"];time.sleep(2);v=wait(j);assert v["state"]=="completed",v;ipa=(p/v["artifact"]).read_bytes();assert digest(ipa)==v["ipa_sha256"];step("IPA собран за %.1f с, SHA-256 %s"%(time.time()-t,v["ipa_sha256"]));print(v["log"])
            j=tool(cl,"build",retry="yes")["job"];wait(j,"testing");tool(cl,"cancel_job",job=j);assert wait(j)["state"]=="cancelled";step("отмена работает")
            j=tool(cl,"build",retry="yes")["job"];wait(j,"testing");l=C.active_lease(root);C.lease_write(root,{**l,"start":l["start"]-3600,"until":int(time.time()),"mono":l["mono"]-3600,"mono_until":l["mono"]});f=C.job_folder(b,"photopost",j)
            for _ in range(200):
                if C.job_read(f)[1]["state"] in C.FINAL:break
                time.sleep(.2)
            assert C.job_read(f)[1]["state"]=="expired";step("истечение часа останавливает сборку")
            try:tool(cl,"build");raise AssertionError("сборка после истечения")
            except PermissionError:pass
            time.sleep(1.5);rep=list((p/".mcp-safe-build"/"reports").glob("*.md"));assert len(rep)==1;step("итоговый отчёт создан")
            # Changing one byte of a program file must close the gate.
            f=pkg/"cc_flags.txt";x=f.read_bytes();f.write_bytes(x+b"\n");assert C.gate_status(root)["state"]=="stale";f.write_bytes(x);assert C.gate_status(root)["state"]=="passed";step("изменённый файл программы закрывает сборку")
            left=[q.name for q in (p/".mcp-safe-build").iterdir() if q.name.startswith(("run-","ledger-"))];assert not left,left
        finally:app.close()
        if zigs:(Path(tempfile.gettempdir())/"classic-selftest.ipa").write_bytes(ipa)
        step(I.rollback(studio,root,ok));assert (studio/"classic_mcp.py").read_bytes()==old;step("ВСЯ ЦЕПОЧКА ПРОЙДЕНА")
    finally:
        for _ in range(5):
            shutil.rmtree(base,ignore_errors=True)
            if not base.exists():break
            time.sleep(1)
if __name__=="__main__":main()
