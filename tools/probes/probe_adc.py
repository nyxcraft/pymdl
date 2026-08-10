import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for nm in ("ADDRESS:C", "EMIT", "MOVE:ARG", "ASSEM?"):
    hits = []
    for onm, ob in list(getattr(ip, "oblists", {}).items()):
        a = getattr(ob, "table", {}).get(nm)
        if a is not None:
            hits.append((onm, a.oblist, ip.gassigned(a.name, a.oblist)))
    print("%-11s %s" % (nm, hits))
