import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
getdecl = ip.gval("GET-DECL")
for nm in ("ALLACS", "COPIERS", "PLACEH", "TEMPLATES", "SUBRS"):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            ip.out = io.StringIO()
            try:
                d = pymdl.unparse(_ev.apply_evaluated(ip, getdecl, [a]))
            except Exception as e:
                d = "!! %s" % str(e)[:36]
            print("  %-10s on %-10s GET-DECL = %s" % (nm, onm, d[:64]))
            break
