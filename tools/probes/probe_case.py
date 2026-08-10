import sys, os, io, traceback
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC
import pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")

def probe(s):
    ip.out = io.StringIO()
    try:
        return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e:
        return "!! %s: %s" % (type(e).__name__, str(e)[:120])

# where does CASE come from in this environment?
for onm, ob in list(getattr(ip, "oblists", {}).items()):
    a = getattr(ob, "table", {}).get("CASE")
    if a is not None:
        v = ip.gval(a.name, a.oblist) if ip.gassigned(a.name, a.oblist) else None
        print("CASE on %-14s type=%s" % (onm, getattr(v, "type_name", "unassigned")))

for s in ['<EXPAND <QUOTE <CASE ==? 2 (1 "one") (2 "two")>>>',
          '<CASE ==? 2 (1 "one") (2 "two")>']:
    print(s, "==>", probe(s))
