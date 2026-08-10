"""Which COMPILEs exist, which is assigned, what does each look like."""
import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
for nm in ("COMPILE", "COMPILE-GROUP", "FILE-COMPILE", "FCOMP"):
    print("==", nm)
    for onm, ob in list(ip.oblists.items()):
        a = getattr(ob, "table", {}).get(nm)
        if a is None:
            continue
        asg = ip.gassigned(a.name, a.oblist)
        desc = ""
        if asg:
            v = ip.gval(a.name, a.oblist)
            desc = "%s %s" % (getattr(v, "type_name", type(v).__name__),
                              str(getattr(v, "params", ""))[:60])
        print("   on %-10s tag=%-8s assigned=%s %s" % (onm, a.oblist, asg, desc))
