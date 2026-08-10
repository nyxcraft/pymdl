import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def find(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return onm, a
    return None, None
for nm in ("ALLACS", "COPIERS", "PLACEH"):
    onm, a = find(nm)
    if a is None:
        print("  %-8s unassigned everywhere" % nm); continue
    v = ip.gval(a.name, a.oblist)
    ip.out = io.StringIO()
    try:
        d = pymdl.unparse(_ev.evaluate(ip, Reader(
            "<GET-DECL <LOOKUP \"%s\" <MOBLIST %s>>>" % (nm, onm), ip).read()))
    except Exception as e:
        d = "!! %s" % str(e)[:40]
    print("  %-8s on %-10s TYPE=%-9s len=%-4s  GET-DECL=%s"
          % (nm, onm, getattr(v, "type_name", "?"),
             getattr(v, "length", lambda: "-")(), d[:60]))
