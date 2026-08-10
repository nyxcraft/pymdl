import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
src = '<DEFINE PF2 (TYP) #DECL ((VALUE) FIX (TYP) FIX) <+ .TYP 1>>'
def head(words, n=3):
    out = []
    for w in words[:n]:
        out.append("op%03o ac=%o idx=%o y=%06o" % ((w>>27)&0o777, (w>>23)&0o17,
                                                   (w>>18)&0o17, w&0o777777))
    return " | ".join(out)
for k in range(4):
    atom = _ev.evaluate(ip, pymdl.read(src) if False else
                        __import__("pymdl").reader.Reader(src, ip).read())
    ip.out = io.StringIO()
    _ev.apply_evaluated(ip, comp, [atom])
    r = ip.gval(atom.name, atom.oblist)
    words = [w.value if hasattr(w, "value") else 0 for w in r.items[0].items]
    print("  compile #%d: %s" % (k + 1, head(words)))
    # restore the FUNCTION for the next round
    _ev.evaluate(ip, __import__("pymdl").reader.Reader(src, ip).read())
