import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def find(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return a, ip.gval(a.name, a.oblist)
    return None, None
log = []
a, fn = find("PUSH-STRUCS")
namesym_a, namesym = find("NAME-SYM")
def hooked(interp, args, _f=fn):
    # args = (K SM ACS BST NONO)
    acs = args[2] if len(args) > 2 else None
    bst = args[3] if len(args) > 3 else None
    first = None
    try:
        if bst is not None and getattr(bst, "length", lambda: 0)() > 0:
            s = list(bst.items)[0]
            first = _ev.apply_evaluated(interp, namesym, [s])
    except Exception as e:
        first = "err:%s" % str(e)[:20]
    if len(log) < 6:
        log.append("  PUSH-STRUCS  ACS(=GMF)=%s   NAME-SYM<1 BST>=%s"
                   % (pymdl.unparse(acs)[:18] if acs is not None else "-",
                      pymdl.unparse(first)[:28] if hasattr(first, "type_name") else first))
    return _ev.apply_evaluated(interp, _f, list(args))
ip.setg(a.name, T.Subr("PUSH-STRUCS", hooked), a.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
src = '<DEFINE FF2 (X) #DECL ((X) STRUCTURED) <MAPF <> ,& .X> <CRLF>>'
from pymdl.reader import Reader
atom = _ev.evaluate(ip, Reader(src, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(180)
    _ev.apply_evaluated(ip, comp, [atom])
    print("  compiled ->", getattr(ip.gval(atom.name, atom.oblist), "type_name", "?"))
except Exception as e:
    print("  ERR:", str(e)[:50])
finally:
    signal.alarm(0)
for l in log: print(l)
