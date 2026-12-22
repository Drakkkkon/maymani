from common import *
from classic_mcp import active_lease,lease_path,lease_write,response,start_session,stop_session
class Editing(Case):
    def test_edit_and_restore_bytes(self):
        r=self.b.call("edit_source",self.a);self.assertEqual((self.p/"app.c").read_text(),self.a["code"])
        rr=self.call("rollback",project="photopost",sha256=r["sha256"],backup=r["backup"]);self.assertEqual((self.p/"app.c").read_bytes(),OLD);self.assertNotEqual(rr["backup"],r["backup"]);self.assertTrue(rr["backup_verified"])
    def test_find_replace(self):
        self.call("edit_source",project="photopost",sha256=digest(OLD),find="return 0",replacement="return 7");self.assertIn(b"return 7",(self.p/"app.c").read_bytes())
        with self.assertRaises(Conflict):self.call("edit_source",project="photopost",sha256=digest((self.p/"app.c").read_bytes()),find="i",replacement="x")
    def test_stale_hash(self):
        self.a["sha256"]="0"*64
        with self.assertRaises(Conflict):self.b.call("edit_source",self.a)
    def test_damaged_backup(self):
        r=self.b.call("edit_source",self.a);(self.p/".mcp-history"/(r["backup"]+".c")).write_bytes(b"int evil;")
        with self.assertRaises(Denied):self.call("rollback",project="photopost",sha256=r["sha256"],backup=r["backup"])
        self.assertEqual((self.p/"app.c").read_text(),self.a["code"])
    def test_backup_from_0510_without_hash(self):
        h=self.p/".mcp-history";h.mkdir();(h/("c"*32+".c")).write_bytes(b"int old;\n")
        r=self.call("rollback",project="photopost",sha256=digest(OLD),backup="c"*32);self.assertFalse(r["backup_verified"]);self.assertEqual((self.p/"app.c").read_bytes(),b"int old;\n")
    def test_bad_backup_ids(self):
        for b in ("../fixture","..\\x","z"*32,"a"*32):
            with self.assertRaises(Denied):
                (self.p/".mcp-history").mkdir(exist_ok=True);self.call("rollback",project="photopost",sha256=digest(OLD),backup=b)
    def test_denied_and_timeout_change_nothing(self):
        for e in (Denied,TimeoutError):
            def no(_):raise e("no")
            self.b.approve=no
            with self.assertRaises(e):self.b.call("edit_source",self.a)
            self.assertEqual((self.p/"app.c").read_bytes(),OLD);self.assertFalse((self.p/".mcp-history").exists())
    def test_change_during_dialog(self):
        self.b.approve=lambda _:(self.p/"app.c").write_bytes(b"changed")
        with self.assertRaises(Conflict):self.b.call("edit_source",self.a)
        self.assertEqual((self.p/"app.c").read_bytes(),b"changed")
    def test_two_editors(self):
        with M.file_lock(self.p/".mcp-edit-0511.lock"):
            with self.assertRaises(Conflict):self.b.call("edit_source",self.a)
        self.assertTrue(self.b.call("edit_source",self.a)["changed"]) # the OS lock is free again
        with self.assertRaises(Conflict):Bridge(self.root,lambda _:None,"другой ИИ").call("edit_source",self.a) # second AI has a stale hash
    def test_lock_left_by_0510(self):
        l=self.p/".mcp-edit.lock";l.write_bytes(b"locked")
        with self.assertRaises(Conflict):self.b.call("edit_source",self.a)
        os.utime(l,(time.time()-700,)*2);self.assertTrue(self.b.call("edit_source",self.a)["changed"])
    def test_size_and_text(self):
        for c in ("","\0x","a"*(M.LIMIT+1)):
            with self.assertRaises(ValueError):self.b.call("edit_source",{**self.a,"code":c})
class Borders(Case):
    def test_foreign_projects(self):
        for k in ("../other","C:\\Windows","second","photopost:stream","","PHOTOPOST"):
            for n in ("source","build","jobs","report","analyze_ipa","cancel_job"):
                with self.assertRaises(Denied):self.b.call(n,{"project":k,"file":"a.ipa","job":"a"*32})
    def test_project_link(self):
        t=self.base/"real";self.p.rename(t);dirlink(self.p,t)
        with self.assertRaises(Denied):self.call("source",project="photopost")
        if os.name=="nt":os.rmdir(self.p)
    def test_hardlink(self):
        o=self.base/"f";o.write_bytes(OLD);(self.p/"app.c").unlink();os.link(o,self.p/"app.c")
        with self.assertRaises(Denied):self.call("source",project="photopost")
    def test_file_symlink(self):
        o=self.base/"f";o.write_bytes(OLD);(self.p/"app.c").unlink()
        try:(self.p/"app.c").symlink_to(o)
        except OSError:self.skipTest("Windows не разрешает создать символьную ссылку без прав администратора")
        with self.assertRaises(Denied):self.call("source",project="photopost")
    def test_changed_project_id(self):
        (self.p/"project.json").write_text('{"id":"other"}')
        with self.assertRaises(Denied):self.call("source",project="photopost")
    def test_damaged_access_list(self):
        for b in (b"{}",b"[]",b"x",b'{"projects":{"../x":"a"}}',b'{"projects":{"photopost":"a/b"}}'):
            self.config.write_bytes(b)
            with self.assertRaises((Denied,ValueError)):self.call("projects")
    def test_remote_actions_closed(self):
        self.ready()
        for n in ("install","screenshot","devices"):
            with self.assertRaises(Denied):self.b.call(n,{"project":"photopost"})
    def test_no_command_tools(self):
        for t in M.TOOLS:self.assertNotRegex(t["name"],"shell|exec|command|run|path|powershell")
    def test_ipa_names(self):
        (self.p/"IPA-Inbox").mkdir()
        for f in ("../x.ipa","a\\b.ipa","C:x.ipa","x.txt",".ipa"):
            with self.assertRaises(Denied):self.call("analyze_ipa",project="photopost",file=f)
class Session(Case):
    def test_needs_confirmation(self):
        self.b.approve=deny
        with self.assertRaises(Denied):start_session(self.b)
        self.assertIsNone(active_lease(self.root))
    def test_one_question_only(self):
        l=start_session(self.b);self.assertEqual(l["until"]-l["start"],3600);self.call("source",project="photopost");r=self.b.call("edit_source",self.a);self.call("backups",project="photopost");self.call("test",project="photopost");self.call("rollback",project="photopost",sha256=r["sha256"],backup=r["backup"])
        self.assertEqual(len(self.asked),1);self.assertEqual(len(M.audit_records(self.b,"photopost",l["id"])),7)
    def test_expiry_by_both_clocks(self):
        l=start_session(self.b);self.assertIsNone(active_lease(self.root,lambda:l["until"],lambda:l["mono"]));self.assertIsNone(active_lease(self.root,lambda:l["start"],lambda:l["mono_until"]));self.assertIsNone(active_lease(self.root,lambda:l["start"]-10,lambda:l["mono"]))
    def test_forged_lease(self):
        l=start_session(self.b)
        for ch in ({"until":l["until"]+99999},{"ops":["install"]},{"ops":[]},{"project":"../x"},{"id":"x"}):
            lease_write(self.root,{**l,**ch});self.assertIsNone(active_lease(self.root))
    def test_no_renewal_no_escalation(self):
        start_session(self.b)
        with self.assertRaises(Conflict):start_session(self.b)
        for n in ("start_session","session_start","allow"):self.assertTrue(response(self.b,{"id":1,"method":"tools/call","params":{"name":n,"arguments":{}}})["result"]["isError"])
    def test_other_project_not_covered(self):
        self.config.write_bytes(b'{"projects":{"photopost":"kz.classic.photopost","second":"kz.studio.second"}}');start_session(self.b,"second");self.b.approve=deny
        with self.assertRaises(Denied):self.call("source",project="photopost")
        self.assertIn("code",self.call("source",project="second"))
    def test_revoked_before_commit(self):
        l=start_session(self.b);stop_session(self.b)
        with self.assertRaises(Denied):self.b.commit("photopost",OLD,b"new","edit_source",l["id"])
        self.assertEqual((self.p/"app.c").read_bytes(),OLD)
    def test_session_without_build(self):
        self.gate();self.worker();start_session(self.b,build=False)
        with self.assertRaises(Denied):self.call("build",project="photopost")
class Gate(Case):
    def blocked(self):
        with self.assertRaises(Denied):self.call("build",project="photopost")
        self.assertFalse(self.call("diagnostics")["remote_build"])
    def test_no_report(self):self.worker();start_session(self.b);self.blocked()
    def test_every_flag_is_required(self):
        self.ready();self.assertTrue(self.call("diagnostics")["remote_build"])
        for k in M.FLAGS:
            for bad in (False,None,"true",1):self.gate(**{k:bad});self.blocked()
    def test_every_status_blocks(self):
        self.ready()
        for s in ("FAIL","ERROR","NOT_RUN","UNKNOWN",None):self.gate(tests=[{"name":"a","status":"PASS"}]*40+[{"name":"b","status":s}]);self.blocked()
    def test_old_foreign_short_and_broken(self):
        self.ready()
        for kw in ({"time":time.time()-90000},{"time":time.time()+500},{"version":"0.5.10"},{"config":"0"*64},{"tests":[]},{"stage":"checks_failed"},{"tests":None}):self.gate(**kw);self.blocked()
        M.gate_path(self.root).write_bytes(b"{");self.blocked()
    def test_access_list_change_closes_gate(self):
        self.ready();self.config.write_bytes(b'{"projects":{"photopost":"kz.classic.photopost","second":"kz.studio.second"}}');self.assertEqual(self.call("diagnostics")["lpac_preflight"]["state"],"stale");self.blocked()
    def test_no_session_no_worker(self):
        self.gate();self.worker();self.blocked();start_session(self.b);self.worker(60);self.blocked()
class Jobs(Case):
    def test_queue_and_repeat(self):
        self.ready();r=self.call("build",project="photopost");self.assertEqual(r["state"],"queued");self.assertEqual(self.call("build",project="photopost")["job"],r["job"])
        f=M.job_folder(self.b,"photopost",r["job"]);self.assertEqual((f/"app.c").read_bytes(),OLD);data=b"fixture ipa";(f/"photopost.ipa").write_bytes(data);M.job_update(f,state="completed",ipa_sha256=digest(data))
        self.assertEqual(self.call("build",project="photopost")["job"],r["job"]);self.assertNotEqual(self.call("build",project="photopost",retry="yes")["job"],r["job"])
        (f/"photopost.ipa").write_bytes(b"changed")
        with self.assertRaises(Denied):self.call("job_status",project="photopost",job=r["job"])
    def test_cancel_and_emergency(self):
        self.ready();r=self.call("build",project="photopost");self.assertTrue(self.call("cancel_job",project="photopost",job=r["job"])["cancel_requested"]);self.assertEqual(M.emergency_stop(self.b),1);self.assertIsNone(active_lease(self.root))
    def test_job_ids(self):
        self.ready()
        for j in ("../x","a"*32,"..\\..\\x"*3):
            with self.assertRaises(Denied):self.call("job_status",project="photopost",job=j)
    def test_job_list_hidden_without_session(self):
        self.b.approve=deny
        with self.assertRaises(Denied):self.call("jobs",project="photopost")
    def test_report(self):
        self.ready();self.b.call("edit_source",self.a);self.call("build",project="photopost");t=self.call("report",project="photopost")["report"];self.assertIn("## Сборки",t);self.assertIn("edit_source",t);self.assertNotIn(str(self.base),t)
class Protocol(Case):
    def rpc(self,m,p=None,b=None):return response(b or self.b,{"jsonrpc":"2.0","id":1,"method":m,"params":p or {}})
    def test_all_tools_reject_bad_arguments(self):
        for t in M.TOOLS:
            for a in ({"path":"x"},[],{"project":5},{**{k:"x" for k in t["inputSchema"]["required"]},"extra":"1"}):
                r=self.rpc("tools/call",{"name":t["name"],"arguments":a})
                if a!=[] or t["inputSchema"]["required"]:self.assertTrue(r["result"]["isError"],t["name"])
            if t["inputSchema"]["required"]:self.assertTrue(self.rpc("tools/call",{"name":t["name"],"arguments":{}})["result"]["isError"])
    def test_legacy_handshake(self):
        for v in M.LEGACY:self.assertEqual(self.rpc("initialize",{"protocolVersion":v})["result"]["protocolVersion"],v)
        self.assertEqual(self.rpc("initialize",{"protocolVersion":"1999"})["result"]["protocolVersion"],"2025-11-25");self.assertNotIn("resultType",self.rpc("tools/list")["result"])
    def test_modern(self):
        meta={"_meta":{M.META+"protocolVersion":M.MODERN}};r=self.rpc("server/discover",meta)["result"];self.assertEqual((r["resultType"],r["supportedVersions"]),("complete",[M.MODERN]));r=self.rpc("tools/list",meta)["result"];self.assertIn("ttlMs",r);self.assertEqual(r["cacheScope"],"private")
        e=self.rpc("tools/list",{"_meta":{M.META+"protocolVersion":"2099-01-01"}})["error"];self.assertEqual(e["code"],-32022);self.assertEqual(e["data"]["supported"],[M.MODERN]);self.assertEqual(self.rpc("nope",meta)["error"]["code"],-32601)
    def test_no_paths_in_errors(self):
        (self.p/"app.c").unlink();t=json.dumps(self.rpc("tools/call",{"name":"source","arguments":{"project":"photopost"}}));self.assertNotIn(self.base.name,t)
    def test_garbage(self):
        for q in (None,[],5,{"id":1},{"id":1,"method":5},{"id":1,"method":"tools/call","params":[]}):r=response(self.b,q);self.assertTrue(r is None or "error" in r)
if __name__=="__main__":unittest.main()
