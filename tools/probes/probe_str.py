"""Name the FUNCTION that dies needing STR: apply-stack trace + IF-NOT check."""
import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

STACK = []
_orig = _ev._apply_function
def apf(interp, fn, args, raw=False, call_form=None):
    STACK.append((fn, list(args), call_form))
    try:
        return _orig(interp, fn, args, raw=raw, call_form=call_form)
    except Exception as e:
        if not getattr(e, "_logged", False) and ("too few" in str(e) or "GFRMID" in str(e)):
            e._logged = True
            print("=== apply stack at failure (innermost last) ===")
            for fn2, a2, cf2 in STACK[-5:]:
                try:
                    spec = pymdl.unparse(fn2.arglist)[:70]
                except Exception:
                    spec = "?"
                head = ""
                if cf2 is not None and getattr(cf2, "items", None):
                    head = getattr(cf2.items[0], "name", "?")
                print("  fn(head=%s) arglist=%s  got %d args: %s" %
                      (head, spec, len(a2),
                       "; ".join(pymdl.unparse(x)[:30] for x in a2[:4])))
        raise
    finally:
        STACK.pop()
_ev._apply_function = apf

EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000
print("IF-NOT :", ev("<TYPE ,IF-NOT>")[:60], "|", ev(",IF-NOT")[:40])
print("IF     :", ev("<TYPE ,IF>")[:60])

comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(900)
    _ev.apply_evaluated(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:120])
finally:
    signal.alarm(0)
