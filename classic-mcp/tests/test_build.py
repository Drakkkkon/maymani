from common import *
import io,plistlib,struct,subprocess,zipfile
import builder,ipa_analyze,preflight
from verify_ipa import verify_ipa
META={"bundle_id":"kz.studio.test","name":"Проба"}
RAW=bytes.fromhex("00009de5")+bytes(64)
class Pack(unittest.TestCase):
    def test_ipa_structure(self):
        d=builder.pack(RAW,META);self.assertEqual(len(verify_ipa(d,META["bundle_id"])),64);z=zipfile.ZipFile(io.BytesIO(d));self.assertEqual(set(z.namelist()),{"Payload/Button.app/Button","Payload/Button.app/Info.plist"});self.assertEqual(plistlib.loads(z.read("Payload/Button.app/Info.plist"))["MinimumOSVersion"],"5.1")
        self.assertEqual(struct.unpack("<4I",z.read("Payload/Button.app/Button")[:16]),(0xfeedface,12,9,2))
    def test_damage_is_found(self):
        d=bytearray(builder.pack(RAW,META))
        with self.assertRaises(Exception):verify_ipa(bytes(d[:-40]),META["bundle_id"])
        with self.assertRaises(ValueError):verify_ipa(bytes(d),"kz.other")
        d[len(d)//3]^=255
        with self.assertRaises(Exception):verify_ipa(bytes(d),META["bundle_id"])
    def test_bad_code(self):
        for raw in (b"",b"\0"*50,RAW+bytes(50000)):
            with self.assertRaises(builder.BuildError):builder.pack(raw,META)
    def test_static_array_size(self):
        t,data=builder.layout(".zerofill __DATA,__bss,_a,300,2       @ @a\n.section\t__DATA,__data\n_x:\n.long 5");self.assertIn(".comm _a,300,4",t);self.assertTrue(data)
    def test_errors_without_paths(self):
        d=builder.diagnostics(b"C:\\Users\\Someone\\x\\input\\app.c:3:7: error: cannot open 'C:\\Users\\Someone\\secret.h'\n/home/u/app.c:1:1: warning: w\n");self.assertEqual((d[0]["line"],d[0]["column"]),(3,7));self.assertNotIn("Someone",json.dumps(d));self.assertEqual(d[1]["kind"],"warning")
class Probe(unittest.TestCase):
    def test_strict_output(self):
        ok=b"nonce=0x5\r\na=0x1\ndone=0x1\n";self.assertEqual(preflight.parse(ok,5)["a"],1)
        for bad,n in ((ok,6),(b"nonce=0x5\na=0x1\n",5),(ok+b"a=0x2\n",5),(b'{"lpac":true}',5),(ok+b"b=1\n",5),(b"",5)):
            with self.assertRaises(ValueError):preflight.parse(bad,n)
    def test_network_verdicts(self):
        f=preflight.net_state
        self.assertEqual(f({"t_status":0xc0000022,"t_stage":3},True,0,"t"),"denied");self.assertEqual(f({"t_status":0xc0000022,"t_stage":1},True,0,"t"),"denied");self.assertEqual(f({"t_status":0,"t_stage":4},True,0,"t"),"allowed");self.assertEqual(f({"t_status":0xc0000022,"t_stage":3},True,1,"t"),"allowed")
        for v,c in (({"t_status":0xc0000022,"t_stage":3},False),({"t_status":0xc0000236,"t_stage":2},True),({"t_status":10107,"t_stage":0},True),({},True)):self.assertEqual(f(v,c,0,"t"),"not_tested")
    def test_flags_need_every_test(self):
        for flag,names in preflight.FLAG_TESTS.items():
            for miss in names:
                for st in ("FAIL","ERROR","NOT_RUN",None):
                    r=preflight.Report()
                    for n in names:
                        if n!=miss:r.add(n,"PASS","","")
                        elif st:r.add(n,st,"","")
                    self.assertFalse(preflight.summary(r)[flag]);self.assertEqual(preflight.summary(r)["stage"],"checks_failed")
    def test_lpac_needs_all_facts(self):
        from lpac_native import lpac_from
        good=dict.fromkeys(("appcontainer","noallapppkg","kernel_everyone_only_denied","kernel_all_packages_denied","kernel_restricted_packages_granted"),True);self.assertTrue(lpac_from(good));self.assertFalse(lpac_from({**good,"class46_says_no":True}))
        for k in good:self.assertFalse(lpac_from({**good,k:False}));self.assertFalse(lpac_from({x:y for x,y in good.items() if x!=k}))
    @unittest.skipIf(os.name=="nt","на Windows этот случай заменяет настоящая проверка")
    def test_not_windows_blocks(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);v=Path(t.name)/"v2";root=v/"Projects";p=root/"photopost";p.mkdir(parents=True);(p/"project.json").write_text('{"id":"a"}');(v/"mcp-allowed.json").write_text('{"projects":{"photopost":"a"}}')
        r=preflight.execute(Bridge(root,lambda _:None),v/"none",Path("/"),ask=False);self.assertEqual(r["stage"],"checks_failed");self.assertIn("NOT_RUN",preflight.text(r));self.assertNotEqual(M.gate_status(root)["state"],"passed")
class Analyze(unittest.TestCase):
    def ipa(self,data):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)/"a.ipa";p.write_bytes(data);return p
    def test_own_ipa(self):
        r=ipa_analyze.analyze(self.ipa(builder.pack(RAW,META)));self.assertTrue(r["looks_compatible"]);self.assertEqual(r["slices"][0]["cpu"],"armv7");self.assertEqual(r["slices"][0]["min_ios"],"5.1")
    def test_modern_app_is_rejected(self):
        d=builder.pack(RAW,META);z=zipfile.ZipFile(io.BytesIO(d));m=bytearray(z.read("Payload/Button.app/Button"));struct.pack_into("<2I",m,4,0x100000c,0);o=io.BytesIO()
        with zipfile.ZipFile(o,"w") as w:w.writestr("Payload/Button.app/Button",bytes(m));w.writestr("Payload/Button.app/Info.plist",plistlib.dumps({"CFBundleExecutable":"Button","MinimumOSVersion":"15.0"}))
        r=ipa_analyze.analyze(self.ipa(o.getvalue()));self.assertFalse(r["looks_compatible"]);self.assertEqual(len(r["blockers"]),2)
    def test_garbage(self):
        import random;d=builder.pack(RAW,META);z=zipfile.ZipFile(io.BytesIO(d));m=z.read("Payload/Button.app/Button");rnd=random.Random(5)
        with self.assertRaises(ValueError):ipa_analyze.analyze(self.ipa(b"no zip"))
        for _ in range(400):
            x=bytearray(m[:rnd.choice((40,900,len(m)))])
            for _ in range(12):x[rnd.randrange(min(len(x),1500))]=rnd.randrange(256)
            try:ipa_analyze.macho(bytes(x))
            except (ValueError,struct.error):pass
if __name__=="__main__":unittest.main()
