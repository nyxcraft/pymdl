import sys, os, io, traceback
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ip.out = io.StringIO()
print("re-FLOAD SUBRTY:", ev('<FLOAD "COMPIL;SUBRTY MUD">', 300))
print("out:", " ".join(ip.out.getvalue().split())[:300])
for nm in ("SUBRS", "SUBR-DATA"):
    hits = [(onm, ip.gassigned(ob.table[nm].name, ob.table[nm].oblist))
            for onm, ob in list(ip.oblists.items()) if nm in getattr(ob, "table", {})]
    print("%-11s %s" % (nm, hits))
