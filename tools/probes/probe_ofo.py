import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for onm, ob in list(getattr(ip, "oblists", {}).items()):
    a = getattr(ob, "table", {}).get("ONLY-FAST-OUTPUT")
    if a is not None:
        print("ONLY-FAST-OUTPUT on %-18s atom.oblist=%-12s assigned=%s"
              % (onm, a.oblist, ip.gassigned(a.name, a.oblist)))
