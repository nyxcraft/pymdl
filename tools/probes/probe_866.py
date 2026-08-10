import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
import pymdl.pdp10 as P
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
orig_step = P.Machine.step
def step(self):
    r = getattr(self, "_ring", None)
    if r is None:
        r = self._ring = []
    pc = self.pc & P.W18
    r.append((pc, self.rd(pc)))
    if len(r) > 30: r.pop(0)
    return orig_step(self)
P.Machine.step = step
orig = P._unmarshal
cap = []
def unm(m2, tw, vw):
    if ((tw >> 18) & 0o17777) == 866 and not cap:
        cap.append(1)
        print("  866 pair: tw=%012o vw=%012o" % (tw, vw))
        for a, w in getattr(m2, "_ring", [])[-26:]:
            print("    %06o %012o" % (a, w))
        for fr in inspect.stack()[1:10]:
            if fr.function in ("execute_rsubr",):
                rs = fr.frame.f_locals.get("rsubr")
                try:
                    for el in rs.items:
                        if getattr(el, "type_name", None) == "ATOM":
                            print("    in RSUBR:", el.name); break
                except Exception: pass
            elif fr.function not in ("unm", "_unmarshal"):
                print("    py:", fr.function)
    return orig(m2, tw, vw)
P._unmarshal = unm
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
atom = _ev.evaluate(ip, Reader(EC.SAMPLES[0][1], ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(600); _ev.apply_evaluated(ip, comp, [atom])
    print("->", getattr(ip.gval(atom.name, atom.oblist), "type_name", "?"))
except Exception as e:
    print("ERR:", str(e)[:60])
finally:
    signal.alarm(0)
