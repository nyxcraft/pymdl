import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
from pymdl.subrs import oblist as OB
# trace ENTRY to see what it raises
import pymdl.pkgsys as PK
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for nm in ("DONT-CARE", "PRIM-CODE", "MESSAGE", "FUZZ"):
    hits = []
    for onm, ob in list(getattr(ip, "oblists", {}).items()):
        if nm in getattr(ob, "table", {}):
            hits.append(onm)
    print("%-11s %s" % (nm, hits))
