import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
import pymdl.pdp10 as P
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
# pymdl side: the ANALYZERS global after the fbin load
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("ANALYZERS")
    if a is not None and ip.gassigned(a.name, a.oblist):
        v = ip.gval(a.name, a.oblist)
        print("ANALYZERS on %-9s TYPE=%s len=%s" % (onm, v.type_name,
              getattr(v, "length", lambda: "?")()))
        try:
            items = list(v.items)[:6]
            for k, el in enumerate(items):
                print("   [%d] %s %s" % (k + 1, getattr(el, "type_name", "?"),
                                         pymdl.unparse(el)[:44]))
        except Exception as e:
            print("   items failed:", str(e)[:60])
        break
# machine side: watch the failing MOVE D,1(B) region during the compile
orig = P._unmarshal
cap = []
def unm(m2, tw, vw):
    if ((tw >> 18) & 0o17777) == 866 and not cap:
        cap.append(1)
        # B held the cell addr; D its value word: recover via the ring's state
        d = m2.ac[0o04]
        addr = d & 0o777777
        cnt = ((1 << 18) - ((d >> 18) & 0o777777)) & 0o777777
        print("  machine: D=%012o  (count=%d addr=%06o); region:" % (d, cnt, addr))
        for k in range(min(10, cnt)):
            print("    +%d: %012o" % (k, m2.rd(addr + k)))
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
except Exception as e:
    print("ERR:", str(e)[:50])
finally:
    signal.alarm(0)
