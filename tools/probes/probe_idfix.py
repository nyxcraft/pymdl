import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for nm, src, call, want in EC.SAMPLES[:2]:
    EC.compile_function(ip, ev, nm, src, verbose=False)
def gv(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return ip.gval(a.name, a.oblist)
for nm in ("ONE", "IDFIX"):
    r = gv(nm)
    print("=== %s : %s" % (nm, r.type_name))
    code = r.items[0] if hasattr(r, "items") else None
    print("   rsubr vector len", r.length())
    for i, el in enumerate(list(r.items)[:4]):
        print("   [%d] %s %s" % (i, el.type_name, pymdl.unparse(el)[:70]))
