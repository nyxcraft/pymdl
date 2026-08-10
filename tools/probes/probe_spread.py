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
cands = [(nm, obl, v, len(pymdl.unparse(v))) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: t[3])
N = len(cands)
print("total FUNCTIONs: %d   sizes: min %d  median %d  max %d"
      % (N, cands[0][3], cands[N//2][3], cands[-1][3]))
# five bands across the size distribution, 12 functions each
bands = [("decile 1 (smallest)", 0), ("decile 3", 3), ("median", 5),
         ("decile 7", 7), ("decile 9 (largest)", 9)]
for label, d in bands:
    start = (N * d) // 10
    sample = cands[start:start + 12]
    ok = 0; errs = {}
    for nm, obl, v, ln in sample:
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            if getattr(ip.gval(nm, obl), "type_name", None) == "RSUBR":
                ok += 1
            else:
                errs["not an RSUBR"] = errs.get("not an RSUBR", 0) + 1
        except Exception as e:
            k = str(e)[:34]
            errs[k] = errs.get(k, 0) + 1
        finally:
            signal.alarm(0)
            ip.setg(nm, v, obl)
    top = sorted(errs.items(), key=lambda kv: -kv[1])[:2]
    print("  %-20s (median src %4d chars)  %2d/12   %s"
          % (label, sample[len(sample)//2][3], ok,
             "; ".join("%s x%d" % (k, c) for k, c in top)))
