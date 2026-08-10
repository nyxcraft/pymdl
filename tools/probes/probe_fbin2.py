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
obl = dict(ip.oblists.items())
saved = ip.lvals["OBLIST"][-1]
ip.set_lval("OBLIST", T.List([obl[n] for n in ("ICACS", "CACS", "ROOT")]))
ev('<FLOAD "COMPIL;ERACACS FBIN">', 300)
ip.set_lval("OBLIST", saved)
a = obl["CACS"].table["RET-TMP-AC"]
e = ip.gval(a.name, a.oblist)
print("entry TYPE=%s  _entry_offset=%s" % (e.type_name, getattr(e, "_entry_offset", None)))
print("slot0:", pymdl.unparse(e.items[0])[:40])
# the parent RSUBR
pa = e.items[0]
parent = ip.gvals.get((pa.name, pa.oblist)) if isinstance(pa, T.Atom) else None
print("parent:", getattr(parent, "type_name", None),
      pymdl.unparse(parent.items[0])[:50] if parent is not None else "-")
pc = parent.items[0]
print("pcode name=%r offset=%s" % (getattr(pc, "_pcode_name", None),
                                   getattr(pc, "_pcode_offset", None)))
blk = P._pure_block(ip, getattr(pc, "_pcode_name", ""))
print("block:", "None" if blk is None else "%s %d words" % (blk.type_name, blk.length()))
if blk is not None:
    off = getattr(e, "_entry_offset", 0)
    ws = [w.value if hasattr(w, "value") else 0 for w in blk.items]
    print("words at entry %d: %s" % (off, ["%012o" % w for w in ws[off:off+4]]))
    print("words at 0      : %s" % ["%012o" % w for w in ws[0:4]])
