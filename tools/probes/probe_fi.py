import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
for nm in ("FUNCTION:INITIAL", "INT:INITIAL", "SUB:INITIAL", "MESSAGE",
           "FCN:INT:INITIAL", "CODE-GEN", "ZONE:CODE"):
    print("%-18s %s | type %s" % (nm, EC.assigned(ip, nm),
                                  ev("<TYPE ,%s>" % nm)[:40]))
# is FUNCTION:INITIAL's gval the SAME OBJECT as MESSAGE's?
def gv(nm):
    for onm, ob in list(ip.oblists.items()):
        a = getattr(ob, "table", {}).get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return ip.gval(a.name, a.oblist)
print("same object:", gv("FUNCTION:INITIAL") is gv("MESSAGE"))
