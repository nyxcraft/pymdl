import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
D = '#DECL ((L) LIST)'
CASES = (
 ("collect",  '<DEFINE T1 (L) %s <MAPF ,LIST <FUNCTION (X) .X> .L>>' % D),
 ("no-coll",  '<DEFINE T2 (L) %s <MAPF <> <FUNCTION (X) .X> .L>>' % D),
 ("mapleave", '<DEFINE T3 (L) %s <MAPF <> <FUNCTION (X) <MAPLEAVE .X>> .L>>' % D),
 ("cond+ml",  '<DEFINE T4 (L) %s <MAPF <> <FUNCTION (X) <COND (<==? .X 1> <MAPLEAVE .X>)>> .L>>' % D),
 ("val-drop", '<DEFINE T5 (L) %s <MAPF <> <FUNCTION (X) .X> .L> 5>' % D),
 ("2 args",   '<DEFINE T6 (L A) #DECL ((L) LIST (A) ATOM) '
              '<MAPF <> <FUNCTION (X) <COND (<==? .X .A> <MAPLEAVE .X>)>> .L>>'),
)
for label, src in CASES:
    atom = _ev.evaluate(ip, Reader(src, ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(180)
        _ev.apply_evaluated(ip, comp, [atom])
        r = ip.gval(atom.name, atom.oblist)
        tn = getattr(r, "type_name", "?")
        st = "%s %d words" % (tn, len(list(r.items[0].items))) if tn == "RSUBR" else tn
    except Exception as e:
        st = "ERR " + str(e)[:34]
    finally:
        signal.alarm(0)
    print("  %-9s %s" % (label, st))
