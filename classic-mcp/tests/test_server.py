from common import *
import http.client,threading
import builder,server
from classic_mcp import active_lease,start_session
class Http(Case):
    """Real HTTP over loopback. The sandbox itself is replaced here; the real one is tested by preflight and e2e_windows."""
    def setUp(self):
        super().setUp();self.go=threading.Event();self.go.set();self.stopped=[]
        def fake(b,key,source,meta,stop,say,log):
            say("compiling","compiling",45)
            while not self.go.is_set():
                if stop():self.stopped.append(stop());raise builder.BuildError("cancelled")
                time.sleep(.02)
            if b"error" in source:raise builder.BuildError("compiler_error",[{"kind":"error","file":"app.c","line":3,"column":1,"message":"unknown"}])
            ipa=builder.pack(bytes.fromhex("00009de5")+source.ljust(64,b"\0"),meta);from verify_ipa import verify_ipa;return {"ipa":ipa,"sha256":verify_ipa(ipa,meta["bundle_id"]),"warnings":[]}
        self.app=server.App(self.root,None,None,0,lambda m:self.asked.append(m),fake);self.app.start();self.addCleanup(self.app.close);self.tok=self.app.clients.add("Claude")["token"];self.gate();time.sleep(.3)
    def raw(self,port,path,body,h,method="POST"):
        c=http.client.HTTPConnection("127.0.0.1",port,timeout=20);c.request(method,path,body,h);r=c.getresponse();d=r.read();c.close();return r.status,d
    def rpc(self,m,p=None,tok=None,h=None,modern=False,**top):
        p=dict(p or {});hh={"Content-Type":"application/json","Accept":"application/json, text/event-stream","Authorization":"Bearer "+(tok or self.tok)}
        if modern:
            p["_meta"]={M.META+"protocolVersion":M.MODERN,M.META+"clientInfo":{"name":"modern-test"},M.META+"clientCapabilities":{}};hh.update({"MCP-Protocol-Version":M.MODERN,"Mcp-Method":m})
            if m=="tools/call":hh["Mcp-Name"]=p["name"]
        hh.update(h or {});s,d=self.raw(self.app.http.server_address[1],"/mcp",json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p,**top}),hh);return s,json.loads(d) if d else None
    def tool(self,n,tok=None,**a):
        s,r=self.rpc("tools/call",{"name":n,"arguments":a},tok);self.assertEqual(s,200);t=r["result"]["content"][0]["text"]
        if r["result"].get("isError"):raise Denied(t)
        return json.loads(t)
    def wait(self,job,*states):
        for _ in range(400):
            v=self.tool("job_status",project="photopost",job=job)
            if v["state"] in states:return v
            time.sleep(.03)
        self.fail(v)
    def test_authorization(self):
        for h in ({"Authorization":""},{"Authorization":"Bearer x"},{"Authorization":"Basic "+self.tok}):self.assertEqual(self.rpc("ping",h=h)[0],401)
        self.assertEqual(self.rpc("ping")[0],200);cid=self.app.clients.view()[0]["id"];self.app.clients.revoke(cid);self.assertEqual(self.rpc("ping")[0],401);self.assertNotIn(self.tok,(self.root.parent/".mcp-clients.json").read_text())
    def test_rebinding_and_transport(self):
        self.assertEqual(self.rpc("ping",h={"Origin":"https://evil.example"})[0],403);self.assertEqual(self.rpc("ping",h={"Host":"evil.example"})[0],403);self.assertEqual(self.rpc("ping",h={"Content-Type":"text/plain"})[0],415)
        p=self.app.http.server_address[1];self.assertEqual(self.raw(p,"/mcp",None,{},"GET")[0],405);self.assertEqual(self.raw(p,"/api/status",b"{}",{})[0],404);h={"Authorization":"Bearer "+self.tok,"Content-Type":"application/json"}
        self.assertEqual(self.raw(p,"/mcp",b"{",h)[0],400);self.assertEqual(self.raw(p,"/mcp",b"[]",h)[0],400);self.assertEqual(self.raw(p,"/mcp",b"",{**h,"Content-Length":str(1<<30)})[0],413)
        self.assertEqual(self.raw(p,"/mcp",b'{"jsonrpc":"2.0","method":"notifications/initialized"}',h)[0],202)
    def test_both_protocol_eras(self):
        self.assertEqual(self.rpc("initialize",{"protocolVersion":"2025-11-25","clientInfo":{"name":"c"}})[1]["result"]["protocolVersion"],"2025-11-25");s,r=self.rpc("server/discover",modern=True);self.assertEqual((s,r["result"]["resultType"]),(200,"complete"));self.assertEqual(self.rpc("tools/call",{"name":"projects","arguments":{}},modern=True)[0],200)
        for h in ({"Mcp-Method":"x"},{"Mcp-Name":"x"},{"MCP-Protocol-Version":"2025-11-25"}):s,r=self.rpc("tools/call",{"name":"projects","arguments":{}},modern=True,h=h);self.assertEqual((s,r["error"]["code"]),(400,-32020))
        self.assertEqual(self.rpc("nope",modern=True)[0],404)
    def test_repair_cycle_with_two_clients(self):
        start_session(self.app.bridge());gpt=self.app.clients.add("ChatGPT")["token"];src=self.tool("source",project="photopost")
        r=self.tool("edit_source",project="photopost",sha256=src["sha256"],code="error\n");v=self.wait(self.tool("build",project="photopost")["job"],"failed");self.assertEqual(v["errors"][0]["line"],3);self.assertEqual(self.tool("session")["phase"],"fixing")
        with self.assertRaises(Denied):self.tool("edit_source",tok=gpt,project="photopost",sha256=src["sha256"],code="int b;\n") # stale hash of the second AI
        self.tool("edit_source",tok=gpt,project="photopost",sha256=r["sha256"],code="int good;\n");v=self.wait(self.tool("build",tok=gpt,project="photopost")["job"],"completed");self.assertEqual(v["initiator"],"ChatGPT")
        f=self.p/v["artifact"];self.assertEqual(digest(f.read_bytes()),v["ipa_sha256"]);self.assertIn("ChatGPT",self.tool("report",project="photopost")["report"])
        M.stop_session(self.app.bridge());time.sleep(1.6);self.assertEqual(len(list((self.p/".mcp-safe-build"/"reports").glob("*.md"))),1)
    def test_job_survives_disconnect_and_is_cancelled(self):
        start_session(self.app.bridge());self.go.clear();j=self.tool("build",project="photopost")["job"];time.sleep(1.2);self.assertIn(self.wait(j,"compiling")["state"],"compiling");self.go.set();self.wait(j,"completed")
        self.go.clear();j=self.tool("build",project="photopost",retry="yes")["job"];self.wait(j,"compiling");self.tool("cancel_job",project="photopost",job=j);self.wait(j,"cancelled")
    def test_expiry_stops_running_job(self):
        l=start_session(self.app.bridge());self.go.clear();j=self.tool("build",project="photopost")["job"];self.wait(j,"compiling");M.lease_write(self.root,{**l,"start":l["start"]-3600,"until":int(time.time()),"mono":l["mono"]-3600,"mono_until":l["mono"]});f=M.job_folder(self.b,"photopost",j)
        for _ in range(200):
            if M.job_read(f)[1]["state"]=="expired":break
            time.sleep(.03)
        self.assertEqual(M.job_read(f)[1]["state"],"expired")
        with self.assertRaises(Denied):self.tool("build",project="photopost")
    def test_restart_marks_interrupted(self):
        start_session(self.app.bridge());self.go.clear();j=self.tool("build",project="photopost")["job"];self.wait(j,"compiling");f=M.job_folder(self.b,"photopost",j);self.app.close();self.assertEqual(M.job_read(f)[1]["state"],"interrupted")
        M.job_update(f,state="compiling");w=server.Worker(self.root,None,None);w.start();time.sleep(.5);w.halt.set();w.join(5);self.assertEqual(M.job_read(f)[1]["state"],"interrupted")
    def test_panel(self):
        p=self.app.panel.server_address[1];h={"X-Panel-Key":self.app.panel_key,"Content-Type":"application/json"};call=lambda a,b={},hh=h:self.raw(p,"/api/"+a,json.dumps(b),hh)
        self.assertEqual(call("status",hh={})[0],401);self.assertEqual(call("status",hh={"X-Panel-Key":self.tok})[0],401);self.assertEqual(call("status",hh={**h,"Origin":"https://evil.example"})[0],403);self.assertEqual(self.raw(p,"/",None,{"Host":"evil"},"GET")[0],403)
        s,d=self.raw(p,"/",None,{},"GET");self.assertEqual(s,200);self.assertNotIn(self.app.panel_key.encode(),d);st=json.loads(call("status")[1])["data"];self.assertEqual(st["gate"]["state"],"passed");self.assertNotIn(self.tok,json.dumps(st))
        self.assertTrue(json.loads(call("session/start",{"project":"photopost","build":True})[1])["ok"]);self.go.clear();j=self.tool("build",project="photopost")["job"];self.wait(j,"compiling");self.assertEqual(json.loads(call("stop-all")[1])["data"]["cancelled"],1);self.assertIsNone(active_lease(self.root))
        for _ in range(200):
            s=M.job_read(M.job_folder(self.b,"photopost",j))[1]["state"]
            if s in M.FINAL:break
            time.sleep(.03)
        self.assertEqual(s,"cancelled")
if __name__=="__main__":unittest.main()
