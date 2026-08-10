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
offs = {}
for f in ("ACRESIDUE", "ACLINK", "ACPROT", "ACPREF", "ACNUM", "ACAGE"):
    offs[f] = find(f)[1]
_, allacs = find("ALLACS")
def slot(ac, f):
    try:
        return _ev.apply_evaluated(ip, offs[f], [ac])
    except Exception as e:
        return "err"
def brief(x):
    if x is None: return "-"
    tn = getattr(x, "type_name", type(x).__name__)
    if tn == "FALSE": return "."
    if tn == "FIX": return str(x.value)
    if tn == "LIST": return "list%d" % x.length()
    if tn == "ATOM": return x.name[:8]
    return tn[:6]
log = []
a, fn = find("PUSH-STRUCS")
def hooked(interp, args, _f=fn):
    if not log:
        log.append(1)
        nono = args[4] if len(args) > 4 else None
        print("  NONO =", getattr(nono, "type_name", "-"),
              "   ACS(GMF) =", pymdl.unparse(args[2])[:10] if len(args) > 2 else "-")
        print("  AC table at PUSH-STRUCS:")
        print("    %-4s %-9s %-7s %-6s %-6s %s" % ("num","RESIDUE","LINK","PROT","PREF","AGE"))
        for ac in list(allacs.items):
            print("    %-4s %-9s %-7s %-6s %-6s %s"
                  % (brief(slot(ac,"ACNUM")), brief(slot(ac,"ACRESIDUE")),
                     brief(slot(ac,"ACLINK")), brief(slot(ac,"ACPROT")),
                     brief(slot(ac,"ACPREF")), brief(slot(ac,"ACAGE"))))
    return _ev.apply_evaluated(interp, _f, list(args))
ip.setg(a.name, T.Subr("PUSH-STRUCS", hooked), a.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
from pymdl.reader import Reader
SRC = {"T1 (,LIST collector, works)":
         '<DEFINE T1 (L) #DECL ((L) LIST) <MAPF ,LIST <FUNCTION (X) .X> .L>>',
       "T2 (<> no collector, fails)":
         '<DEFINE T2 (L) #DECL ((L) LIST) <MAPF <> <FUNCTION (X) .X> .L>>'}
for label, src in SRC.items():
    print("==", label)
    log.clear()
    atom = _ev.evaluate(ip, Reader(src, ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(180); _ev.apply_evaluated(ip, comp, [atom])
        print("   ->", getattr(ip.gval(atom.name, atom.oblist), "type_name", "?"))
    except Exception as e:
        print("   -> ERR", str(e)[:40])
    finally:
        signal.alarm(0)
if False:
  for (nm, obl), v in list(ip.gvals.items()):
    if nm == "FIND-NOD" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(180); _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            print("  ERR:", str(e)[:44])
        finally:
            signal.alarm(0)
        break
