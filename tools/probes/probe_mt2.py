import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
import pymdl.pdp10 as P
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = P._unmarshal
seen = []
def traced(mach, tw, vw):
    try:
        return orig(mach, tw, vw)
    except Exception:
        if len(seen) < 2:
            seen.append(1)
            tp = mach.ac[P.AC_TP] & P.W18; p = mach.ac[P.AC_P] & P.W18
            print("  FAIL tw=%012o vw=%012o  TP=%o P=%o  -1(P)=%012o"
                  % (tw, vw, tp, p, mach.rd((p-1) & P.W18)))
            print("  TP-7..TP:", " ".join("%012o" % mach.rd((tp-k) & P.W18)
                                          for k in range(7, -1, -1)))
            import traceback
            for ln in traceback.format_stack()[-9:-1]:
                print("   ", ln.strip().splitlines()[0])
        raise
P._unmarshal = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
cands = [(nm, obl, v) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
for nm, obl, v in cands[:40]:
    if seen: break
    ip.out = io.StringIO()
    try:
        signal.alarm(120); _ev.apply_evaluated(ip, pymdl.types.Atom(nm, obl) and comp,
                                               [pymdl.types.Atom(nm, obl)])
    except Exception as e:
        if "type code 0" in str(e):
            print("  first offender:", nm, "|", pymdl.unparse(v)[:90])
            break
    finally:
        signal.alarm(0)
