import sys, os, io, signal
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
for want, era in (("NFIND-LAB", 67), ("FIND-NOD", 45), ("INSTYPE", 144),
                  ("INSFIX", 112), ("SKIPPABLE", 61), ("HACK-PRINT", 26)):
    tgt = None
    for (nm, obl), v in list(ip.gvals.items()):
        if nm == want and getattr(v, "type_name", None) == "FUNCTION":
            tgt = (nm, obl, v); break
    if tgt is None:
        print("  %-11s not loaded" % want); continue
    nm, obl, v = tgt
    ip.out = io.StringIO()
    try:
        signal.alarm(180)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        r = ip.gval(nm, obl)
        if getattr(r, "type_name", None) == "RSUBR":
            n = len(list(r.items[0].items))
            print("  %-11s pymdl %3d words   era %3d before peephole" % (want, n, era))
        else:
            out = " ".join(ip.out.getvalue().split())
            print("  %-11s declined: %s" % (want, out[:70]))
    except Exception as e:
        print("  %-11s ERROR %s" % (want, str(e)[:46]))
    finally:
        signal.alarm(0); ip.setg(nm, v, obl)
