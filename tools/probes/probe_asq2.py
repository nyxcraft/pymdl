import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
syms = _symbol_addresses(ip)
seen = []
orig = P._Marshal.pair
def traced(self, obj):
    r = orig(self, obj)
    return r
# report which SUBRs ATOSQ is asked about
import pymdl.types as T
names = []
class Spy(dict):
    pass
# simplest: wrap the squoze fallback by monkeypatching s_squoze
from pymdl.subrs import system as S
osq = S.s_squoze
def tsq(interp, args):
    if args and isinstance(args[0], T.String) and args[0].value not in names:
        names.append(args[0].value)
    return osq(interp, args)
S.s_squoze = tsq
EC.compile_function(ip, ev, "READST",
                    '<DEFINE READST (BUF CHN) <READSTRING .BUF .CHN>>', verbose=False)
print("  SQUOZE asked for:", names[:12])
for n in names[:12]:
    print("     %-12s in symbol table: %s" % (n, n.upper()[:6] in syms or n.upper() in syms))
