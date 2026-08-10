"""ALLACS state at the INCONSISTANCY failure: are the #AC vectors sane?

The BAD ADDRESS trail ends at TMPAC returning #FALSE -- a TEMP with no
allocated AC.  Dump the interp-level allocation state (,ALLACS and each
#AC's slots, shallowly) at the moment the compiled code reports the
inconsistency, plus NUMACS/LAST-AC.  Compare against a fresh post-load
snapshot printed first."""
import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000


def gv(nm):
    for onm, ob in list(ip.oblists.items()):
        a = getattr(ob, "table", {}).get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return ip.gval(a.name, a.oblist)


def shallow(x, depth=0):
    t = getattr(x, "type_name", type(x).__name__)
    if t in ("FIX", "STRING", "ATOM", "FALSE"):
        try:
            return pymdl.unparse(x)[:24]
        except Exception:
            return "<%s>" % t
    items = getattr(x, "items", None)
    if items is None or depth >= 1:
        return "#%s(len=%s)" % (t, len(items) if items is not None else "-")
    return "#%s[%s]" % (t, " ".join(shallow(i, depth + 1) for i in items[:10]))


def dump(tag):
    print("=== %s ===" % tag)
    for nm in ("ALLACS", "NUMACS", "LAST-AC", "TEMPSTRT"):
        v = gv(nm)
        if v is None:
            print("  %-8s <unassigned>" % nm)
            continue
        items = getattr(v, "items", None)
        if items is not None:
            print("  %-8s #%s of %d:" % (nm, v.type_name, len(items)))
            for k, ac in enumerate(items[:16]):
                print("    [%2d] %s" % (k, shallow(ac)))
        else:
            print("  %-8s %s" % (nm, shallow(v)))


dump("post-load")
_ap = _ev.apply_evaluated
def ap(interp, fn, args, **k):
    if args and getattr(args[0], "name", "") == "INCONSISTANCY" and not ap.done:
        ap.done = True
        dump("at INCONSISTANCY")
    return _ap(interp, fn, args, **k)
ap.done = False
_ev.apply_evaluated = ap

comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(1500)
    _ev.apply_evaluated(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
