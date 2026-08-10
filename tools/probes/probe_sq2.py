import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def p(s):
    ip.out = io.StringIO()
    try: return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e: return "!! %s: %s" % (type(e).__name__, str(e)[:80])
for onm, ob in list(getattr(ip, "oblists", {}).items()):
    for nm in ("SQUOZE", "SQUOTA"):
        a = ob.table.get(nm)
        if a is not None:
            print("%-8s on %-16s assigned=%s" % (nm, onm, ip.gassigned(a.name, a.oblist)))
print()
for s in ['<SQUOZE!- "FINIS" 0 T>', '<SQUOTA!- <SQUOZE!- "FINIS" 0 T>>']:
    print("%-40s ==> %s" % (s, p(s)))
