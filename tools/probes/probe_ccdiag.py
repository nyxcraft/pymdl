"""CC-mode diagnostics: full bad list, COMPILE residency, cdrive health."""
import sys, os, io, signal, re
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

# widen the bad-list print
src = open(EC.__file__).read()
EC_LOAD = EC.load

EC.stage("/tmp/pymdl-era-fbin")
n = EC.stage_fbins("/tmp/pymdl-era-fbin")
print("wrapped:", n)

# stage sanity: peek at two stripped source modules
for mod in ("cdrive", "compdec"):
    p = "/tmp/pymdl-era-fbin/compil/%s.mud" % mod
    if os.path.isfile(p):
        head = open(p, encoding="latin-1").read()[:200].replace("\n", " | ")
        print("%s head: %s" % (mod, head))

import builtins
_print = print
def cap_print(*a, **k):
    _print(*a, **k)
builtins.print = cap_print

ip, ev = EC.load("/tmp/pymdl-era-fbin")
builtins.print = _print

# where is COMPILE?
hits = []
for onm, ob in list(ip.oblists.items()):
    a = getattr(ob, "table", {}).get("COMPILE")
    if a is not None:
        hits.append((onm, a.oblist, ip.gassigned(a.name, a.oblist)))
print("COMPILE atoms:", hits)
for q in ("COMPILE", "COMPILE-GROUP", "CDRIVE", "PCOMP", "FCOMP"):
    print("  %-14s %s" % (q, EC.assigned(ip, q)))
# what does a straight eval of ,COMPILE say under ambient path?
print("ambient ,COMPILE:", ev(",COMPILE")[:80])

print("=== direct refload of cdrive ===")
r = ev('<FLOAD "COMPIL;CDRIVE MUD">', 300)
print("cdrive fload:", r[:200])
print("after: COMPILE:", EC.assigned(ip, "COMPILE"))
r2 = ev('<FLOAD "COMPIL;COMPDEC MUD">', 300)
print("compdec fload:", r2[:200])
