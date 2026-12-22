"""Rebuild both EXE files with Zig 0.13.0 (any host). Usage: python build_native.py [zig]"""
import subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent
if len(sys.argv)>1:zig=Path(sys.argv[1])
else:
    import ziglang;zig=Path(ziglang.__path__[0])/"zig"
inc=zig.parent/"lib"/"libc"/"include"/"any-windows-any"
for n,libs in (("native_probe",[]),("cs_probe",["-lkernel32","-ladvapi32","-lntdll"])):
    subprocess.run([str(zig),"cc","-target","x86_64-windows-gnu","-O1","-s","-g0","-fno-sanitize=undefined","-fno-stack-protector","-mno-stack-arg-probe","-nostdlib",
        "-isystem",str(inc),"-e","entry","-Wl,--subsystem,console","-w",str(H/(n+".c")),*libs,"-o",str(H.parent/(n+".exe"))],check=True)
