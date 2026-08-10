import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl import pdp10 as P
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000
LOG = []
_b, _u = ip.bind, ip.unbind
def bind(n, v):
    LOG.append(("bind", n)); return _b(n, v)
def unbind(n):
    LOG.append(("unbind", n)); return _u(n)
ip.bind, ip.unbind = bind, unbind
OPEN = []
_pc = P.execute_pcode
def pc(interp, rsubr, args, pcode, entry=None):
    fr = [getattr(pcode, "_pcode_name", "?"), entry, None]
    OPEN.append(fr)
    try:
        return _pc(interp, rsubr, args, pcode, entry=entry)
    finally:
        OPEN.pop()
P.execute_pcode = pc
_lval = ip.lval
def lval(name, *a, **k):
    try:
        return _lval(name, *a, **k)
    except Exception:
        if name == "GFRMID":
            print("open executes:", OPEN)
            m = getattr(P, "_LAST_MACHINE", None)
            gf = [(i, x) for i, x in enumerate(LOG) if x[1] == "GFRMID"]
            print("GFRMID events:", gf, "of", len(LOG))
        raise
ip.lval = lval
# capture machine + pc at cilval time via step? cheaper: record last machine
_ex = P.execute_rsubr
def ex(interp, rsubr, args, code=None, entry=0, m_base=None):
    r = _ex.__wrapped__ if hasattr(_ex, "__wrapped__") else _ex
    return r(interp, rsubr, args, code=code, entry=entry, m_base=m_base)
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
