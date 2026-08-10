import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ev('<SET PEEP!-PEEPH!-PACKAGE <>>')
EC.compile_function(ip, ev, "ONE", EC.SAMPLES[0][1])
# where did the atom FINIS end up?
for onm, ob in list(getattr(ip, "oblists", {}).items()):
    if "FINIS" in getattr(ob, "table", {}):
        a = ob.table["FINIS"]
        print("FINIS on oblist %-22s atom.oblist=%s" % (onm, a.oblist))
