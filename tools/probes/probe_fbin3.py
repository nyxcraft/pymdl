import sys, os, io, signal, shutil
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
import pymdl.pdp10 as P
EC.stage("/tmp/pymdl-era-compiler")
shutil.copy(os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi/cacs.fbin"),
            "/tmp/pymdl-era-compiler/compil/eracacs.fbin")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# seed the era session's NEWTYPE codes, measured from pcomp.55save
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
saved = ip.lvals["OBLIST"][-1]
ip.set_lval("OBLIST", T.List([obl[n] for n in ("ICACS", "CACS", "ROOT")]))
ev('<FLOAD "COMPIL;ERACACS FBIN">', 300)
ip.set_lval("OBLIST", saved)
trace = []
orig_step = P.Machine.step
def step(self):
    if True:
        pc = self.pc & P.W18
        w = self.rd(pc)
        trace.append("  %06o %012o  M=%06o P=%06o TP=%06o"
                     % (pc, w, self.ac[P.AC_M] & P.W18,
                        self.ac[P.AC_P] & P.W18, self.ac[P.AC_TP] & P.W18))
    return orig_step(self)
P.Machine.step = step
a = obl["CACS"].table["RET-TMP-AC"]
e = ip.gval(a.name, a.oblist)
aa = obl["COMPDEC"].table["ALLACS"]
ac = list(ip.gval(aa.name, aa.oblist).items)[2]
try:
    signal.alarm(120)
    r = _ev.apply_evaluated(ip, e, [ac])
    print("->", pymdl.unparse(r)[:50])
except Exception as ex:
    print("ERR:", str(ex)[:60])
finally:
    signal.alarm(0)
print('steps:', len(trace))
for t in trace[-10:]: print(t)
