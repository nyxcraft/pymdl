"""Who interns COMPILE on ROOT during the deep-always fbin load."""
import sys, os, traceback
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import pymdl.subrs.oblist as OB
_orig = OB.Oblist.__setitem__ if hasattr(OB.Oblist, "__setitem__") else None
HITS = []
_find = OB.get_oblist
# hook table insertion at the dict level: wrap Oblist so that writes of
# "COMPILE" into a ROOT-named oblist record a stack
class _Watch(dict):
    def __init__(self, name):
        super().__init__()
        self._obname = name
    def __setitem__(self, k, v):
        if k == "COMPILE" and self._obname in ("ROOT", "INITIAL") \
                and len(HITS) < 6:
            info = {"ob": self._obname}
            f = sys._getframe(1)
            while f is not None:
                sf = f.f_locals.get("self")
                if sf is not None and type(sf).__name__ == "Reader":
                    info["head"] = sf.s[:100].replace("\n", "|")
                    info["pos"] = sf.i
                    info["around"] = sf.s[max(0, sf.i-70):sf.i+20].replace("\n", "|")
                    ip2 = sf.interp
                    if ip2 is not None:
                        try:
                            path = ip2.lval("OBLIST")
                            info["path"] = [getattr(o, "name", "?")
                                            for o in getattr(path, "items", [])][:6]
                        except Exception as e2:
                            info["path"] = "err:%s" % str(e2)[:30]
                    break
                f = f.f_back
            HITS.append(info)
        super().__setitem__(k, v)
_ObInit = OB.Oblist.__init__
def obinit(self, name, buckets=13):
    _ObInit(self, name, buckets)
    w = _Watch(name)
    w.update(self.table)
    self.table = w
OB.Oblist.__init__ = obinit

import pymdl.pkgsys as PK
LOADS = []
_tl = PK._try_load
def tl(*a, **k):
    LOADS.append(tuple(str(x)[:40] for x in a[1:3]))
    return _tl(*a, **k)
PK._try_load = tl
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
print("last _try_load attempts:", LOADS[-6:])
print("COMPILE intern events on ROOT/INITIAL:")
for info in HITS:
    for k2 in ("ob", "head", "pos", "around", "path"):
        print("  %s: %s" % (k2, info.get(k2)))
