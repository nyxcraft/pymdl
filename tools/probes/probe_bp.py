import sys, os
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl import types as T
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
blk = P._pure_block(ip, "3CACS")
ws = [w.value if hasattr(w, "value") else 0 for w in blk.items]
for off in range(0o3475, 0o3506):
    w = ws[off]
    p, s = (w >> 30) & 0o77, (w >> 24) & 0o77
    print("  %04o: %012o   P=%02o S=%02o idx=%o addr=%06o"
          % (off, w, p, s, (w >> 18) & 0o17, w & 0o777777))
