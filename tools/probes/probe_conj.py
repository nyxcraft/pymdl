import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
allacs = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("ALLACS")
    if a is not None and ip.gassigned(a.name, a.oblist):
        allacs = a; print("  ALLACS atom on", onm); break
def call(fn_name, args):
    ip.out = io.StringIO()
    try:
        return pymdl.unparse(_ev.apply_evaluated(ip, ip.gval(fn_name), args))
    except Exception as e:
        return "!! %s" % str(e)[:44]
print("  <MANIFEST? ALLACS>        ->", call("MANIFEST?", [allacs]))
print("  <GBOUND? ALLACS>          ->", call("GBOUND?", [allacs]))
gloc = _ev.apply_evaluated(ip, ip.gval("GLOC"), [allacs])
print("  <TYPE <GLOC ALLACS>>      ->", getattr(gloc, "type_name", "?"))
print("  <GET-DECL <GLOC ALLACS>>  ->", call("GET-DECL", [gloc]))
# and TYPE-OK? as the compiler calls it
tok = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("TYPE-OK?")
    if a is not None and ip.gassigned(a.name, a.oblist):
        tok = ip.gval(a.name, a.oblist); print("  TYPE-OK? on", onm); break
