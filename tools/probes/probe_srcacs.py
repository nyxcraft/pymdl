"""Differential oracle: in SOURCE mode, which COMPILE-FUNCTION branch does
ONE take (ARGS-TO-ACS vs INT:LOSER vs FCNSUB), and what does <ACS .FCN>
hold?  The fbin route traps indexing a 1-long (STACK) marker where a real
AC list belongs; source mode compiles ONE clean, so its branch is the
era-behavior reference."""
import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")

WATCH = ("ARGS-TO-ACS", "INT:LOSER:INITIAL", "FCNSUB:FINAL", "SUB:INITIAL",
         "FUNCTION:INITIAL", "FS:INT:FINAL", "INT:FINAL")
_af = _ev._apply_function
def af(interp, fn, args, raw=False, call_form=None):
    head = ""
    if call_form is not None and getattr(call_form, "items", None):
        head = getattr(call_form.items[0], "name", "")
    if head in WATCH:
        extra = ""
        if head == "ARGS-TO-ACS" and args:
            acs = None
            try:
                nod = args[0]
                for k, it in enumerate(getattr(nod, "items", [])):
                    pass
            except Exception:
                pass
        print("BRANCH:", head)
    return _af(interp, fn, args, raw=raw, call_form=call_form)
_ev._apply_function = af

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
    r = _ev.apply_evaluated(ip, comp, [atom])
    print("ONE:", pymdl.unparse(r)[:40])
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
