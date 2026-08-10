import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for nm in ("ATOSQ", "SQUOZE", "SQUOTA"):
    hits = []
    for onm, ob in list(getattr(ip, "oblists", {}).items()):
        a = getattr(ob, "table", {}).get(nm)
        if a is not None:
            hits.append((onm, ip.gassigned(a.name, a.oblist)))
    print("%-8s %s" % (nm, hits))
print("re-FLOAD atosq:", ev('<FLOAD "COMPIL;ATOSQ NBIN">', 120))
for nm in ("ATOSQ",):
    hits = [(onm, ip.gassigned(ob.table[nm].name, ob.table[nm].oblist))
            for onm, ob in list(ip.oblists.items()) if nm in getattr(ob, "table", {})]
    print("%-8s %s" % (nm, hits))
