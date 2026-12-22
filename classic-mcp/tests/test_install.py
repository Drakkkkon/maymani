from common import *
import install
from classic_mcp import active_lease,start_session
@unittest.skipUnless((PKG/"SHA256SUMS.txt").exists(),"нет SHA256SUMS.txt: это не готовый архив")
class Install(Case):
    def setUp(self):
        super().setUp();self.studio=self.base/"studio";self.studio.mkdir();self.old=(PKG/"previous"/"classic_mcp-0.5.10.py").read_bytes();self.target=self.studio/"classic_mcp.py";self.target.write_bytes(self.old);(self.studio/"settings.json").write_bytes(b"keep");(self.studio/"classic_mcp.059-backup.py").write_bytes(b"older backup")
        z=install.toolchain_check,install.toolchain_install
        def fake(studio,dest,sources=None):dest.mkdir(exist_ok=True);return "проверочный компилятор"
        install.toolchain_install=fake;install.toolchain_check=lambda p:"x"
        def back():install.toolchain_check,install.toolchain_install=z
        self.addCleanup(back)
    def tree(self):return {p.relative_to(self.base).as_posix():p.read_bytes() for p in self.base.rglob("*") if p.is_file()}
    def test_update_and_exact_rollback(self):
        before=self.tree();install.update(self.studio,self.root,self.asked.append);self.assertEqual(self.target.read_bytes(),(PKG/"classic_mcp.py").read_bytes());self.assertEqual((self.studio/"classic_mcp.0510-backup.py").read_bytes(),self.old);self.assertTrue((self.studio/M.PACKAGE/"preflight.py").exists())
        after=self.tree();self.assertEqual({k:v for k,v in after.items() if k in before and k!="studio/classic_mcp.py"},{k:v for k,v in before.items() if k!="studio/classic_mcp.py"})
        self.assertIn("уже установлена",install.update(self.studio,self.root,deny));start_session(self.b);self.gate();install.rollback(self.studio,self.root,lambda _:None);self.assertEqual(self.target.read_bytes(),self.old);self.assertIsNone(active_lease(self.root));self.assertFalse(M.gate_path(self.root).exists());self.assertTrue((self.studio/M.PACKAGE).exists())
        install.update(self.studio,self.root,lambda _:None);self.assertEqual(self.target.read_bytes(),(PKG/"classic_mcp.py").read_bytes())
    def test_from_059(self):
        o=(PKG/"previous"/"classic_mcp-0.5.9.py").read_bytes();(self.studio/"classic_mcp.059-backup.py").unlink();self.target.write_bytes(o);install.update(self.studio,self.root,lambda _:None);install.rollback(self.studio,self.root,lambda _:None);self.assertEqual(self.target.read_bytes(),o)
    def test_unknown_or_refused(self):
        with self.assertRaises(Denied):install.update(self.studio,self.root,deny)
        self.assertEqual(self.target.read_bytes(),self.old);self.assertFalse((self.studio/M.PACKAGE).exists());self.target.write_bytes(b"unknown")
        with self.assertRaises(ValueError):install.update(self.studio,self.root,lambda _:None)
        self.assertEqual(self.target.read_bytes(),b"unknown")
    def test_damaged_backup_blocks_rollback(self):
        install.update(self.studio,self.root,lambda _:None);(self.studio/"classic_mcp.0510-backup.py").write_bytes(b"x");now=self.target.read_bytes()
        with self.assertRaises(ValueError):install.rollback(self.studio,self.root,lambda _:None)
        self.assertEqual(self.target.read_bytes(),now)
    def test_archive_integrity(self):
        for n in install.manifest(PKG):install.verify(PKG,[n])
        known=set(install.manifest(PKG))
        extra={p.relative_to(PKG).as_posix() for p in PKG.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix!=".whl" and p.relative_to(PKG).parts[0] not in ("toolchain","SDK","mcp-reports")}-known-{"SHA256SUMS.txt"};self.assertEqual(extra,set())
if __name__=="__main__":unittest.main()
