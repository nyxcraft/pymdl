import sys, os, io, signal, shutil
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
shutil.copy(os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi/cacs.fbin"),
            "/tmp/pymdl-era-compiler/compil/eracacs.fbin")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
# keep MERGE-STATE's FUNCTION before the fbin replaces it
ms_atom = obl["ICACS"].table.get("MERGE-STATE") or obl["CACS"].table.get("MERGE-STATE")
ms_fn = None
for onm in ("ICACS", "CACS"):
    a = obl[onm].table.get("MERGE-STATE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        v = ip.gval(a.name, a.oblist)
        if getattr(v, "type_name", None) == "FUNCTION":
            ms_atom, ms_fn = a, v
print("MERGE-STATE FUNCTION found:", ms_fn is not None)
saved = ip.lvals["OBLIST"][-1]
ip.set_lval("OBLIST", T.List([obl[n] for n in ("ICACS", "CACS", "ROOT")]))
print("FLOAD era cacs.fbin:", ev('<FLOAD "COMPIL;ERACACS FBIN">', 300))
ip.set_lval("OBLIST", saved)
# restore MERGE-STATE the FUNCTION so the compiler has something to compile;
# every OTHER CACS function it calls during the compile is now era machine code
ip.setg(ms_atom.name, ms_fn, ms_atom.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
ip.out = io.StringIO()
try:
    signal.alarm(600)
    _ev.apply_evaluated(ip, comp, [ms_atom])
    r = ip.gval(ms_atom.name, ms_atom.oblist)
    out = " ".join(ip.out.getvalue().split())
    print("MERGE-STATE ->", getattr(r, "type_name", "?"), "|", out[:120])
except Exception as e:
    print("ERR:", type(e).__name__, str(e)[:80])
finally:
    signal.alarm(0)
