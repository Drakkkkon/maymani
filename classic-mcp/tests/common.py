import json,os,sys,tempfile,time,unittest
from pathlib import Path
HERE=Path(__file__).absolute().parent;PKG=HERE.parent
if str(PKG) not in sys.path:sys.path.insert(0,str(PKG))
import classic_mcp as M
from classic_mcp import Bridge,Conflict,Denied,digest
OLD=b"int main(void){return 0;}\n"
def dirlink(link,target):
    if os.name=="nt":
        import _winapi;_winapi.CreateJunction(str(target),str(link))
    else:link.symlink_to(target,target_is_directory=True)
class Case(unittest.TestCase):
    """Everything lives in a new temporary folder with synthetic projects."""
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.base=Path(self.t.name).resolve();v=self.base/"v2";v.mkdir();self.root=v/"Projects";self.root.mkdir()
        for k,i in (("photopost","kz.classic.photopost"),("second","kz.studio.second")):
            p=self.root/k;p.mkdir();(p/"app.c").write_bytes(OLD);(p/"project.json").write_text(json.dumps({"id":i,"name":"Тест","type":"gallery"}),"utf8")
        self.p=self.root/"photopost";self.config=v/"mcp-allowed.json";self.config.write_bytes(b'{"projects":{"photopost":"kz.classic.photopost"}}\n');self.asked=[]
        self.b=Bridge(self.root,self.asked.append);self.a={"project":"photopost","sha256":digest(OLD),"code":"int main(void){return 1;}\n"}
    def call(self,n,**a):return self.b.call(n,a)
    def gate(self,**kw):
        v={"version":M.VERSION,"stage":"passed","time":time.time(),"config":M.config_digest(self.root),"tests":[{"name":"t%d"%i,"status":"PASS"} for i in range(40)],**{k:True for k in M.FLAGS},**kw};M.atomic_json(M.gate_path(self.root),v);return v
    def worker(self,age=0):M.atomic_json(M.worker_path(self.root),{"worker":"a"*32,"beat":time.time()-age,"job":None})
    def ready(self):self.gate();self.worker();return M.start_session(self.b)
def deny(_):raise Denied("no")
