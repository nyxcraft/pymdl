import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def find(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return a, ip.gval(a.name, a.oblist)
    return None, None
_, acnum = find("ACNUM")
def brief(x):
    tn = getattr(x, "type_name", type(x).__name__)
    if tn == "ATOM": return x.name
    if tn == "AC":
        try: return "AC%s" % pymdl.unparse(_ev.apply_evaluated(ip, acnum, [x]))
        except Exception: return "AC?"
    if tn == "DATUM":
        try: return "DATUM(%s,%s)" % tuple(brief(e) for e in list(x.items)[:2])
        except Exception: return "DATUM"
    if tn == "NODE": return "NODE"
    return tn
log = []
inside = [False]
ps_a, ps_fn = find("PUSH-STRUCS")
def ps_hook(interp, args, _f=ps_fn):
    inside[0] = True
    nono = args[4] if len(args) > 4 else None
    log.append("  PUSH-STRUCS NONO=%s" % brief(nono))
    try:
        return _ev.apply_evaluated(interp, _f, list(args))
    finally:
        inside[0] = False
ip.setg(ps_a.name, T.Subr("PUSH-STRUCS", ps_hook), ps_a.oblist)
g_a, g_fn = find("GEN")
def g_hook(interp, args, _f=g_fn):
    r = _ev.apply_evaluated(interp, _f, list(args))
    if inside[0] and len(log) < 10:
        log.append("    GEN dest=%s  ->  %s"
                   % (brief(args[1]) if len(args) > 1 else "-", brief(r)))
    return r
ip.setg(g_a.name, T.Subr("GEN", g_hook), g_a.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
atom = _ev.evaluate(ip, Reader('<DEFINE T2 (L) #DECL ((L) LIST) <MAPF <> <FUNCTION (X) .X> .L>>', ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(180); _ev.apply_evaluated(ip, comp, [atom])
    print("  ->", getattr(ip.gval(atom.name, atom.oblist), "type_name", "?"))
except Exception as e:
    print("  ERR:", str(e)[:44])
finally:
    signal.alarm(0)
for l in log: print(l)
