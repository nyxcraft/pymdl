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
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
saved = ip.lvals["OBLIST"][-1]
ip.set_lval("OBLIST", T.List([obl[n] for n in ("ICACS", "CACS", "ROOT")]))
ev('<FLOAD "COMPIL;ERACACS FBIN">', 300)
ip.set_lval("OBLIST", saved)
hit = []
orig_step = P.Machine.step
def step(self):
    pc = self.pc & P.W18
    w = self.rd(pc)
    if ((w >> 27) & 0o777) == 0o135 and not hit:      # first LDB
        hit.append(1)
        bp = self.rd(w & 0o777777)                     # the byte pointer
        idx = (bp >> 18) & 0o17
        ea = (self.ac[idx] + (bp & 0o777777)) & P.W18 if idx else bp & 0o777777
        tp = self.ac[P.AC_TP] & P.W18
        print("  LDB at %06o  bp=%012o  EA=%06o  TP=%06o (EA = TP%+d)"
              % (pc, bp, ea, tp, ea - tp))
        print("  TP stack (low..top):")
        for a in range(0o6000, tp + 1):
            mark = " <-- EA" if a == ea else ""
            print("    %06o: %012o  type=%3d%s"
                  % (a, self.rd(a), (self.rd(a) >> 18) & 0o777, mark))
    return orig_step(self)
P.Machine.step = step
a = obl["CACS"].table["RET-TMP-AC"]
e = ip.gval(a.name, a.oblist)
aa = obl["COMPDEC"].table["ALLACS"]
ac = list(ip.gval(aa.name, aa.oblist).items)[2]
try:
    signal.alarm(120)
    r = _ev.apply_evaluated(ip, e, [ac])
    print("->", pymdl.unparse(r)[:40])
except Exception as ex:
    print("ERR:", str(ex)[:50])
finally:
    signal.alarm(0)
