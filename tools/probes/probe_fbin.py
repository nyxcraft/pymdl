import sys, os, io, signal, shutil
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
shutil.copy(os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi/cacs.fbin"),
            "/tmp/pymdl-era-compiler/compil/eracacs.fbin")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# path for the FLOAD: ICACS then CACS then ROOT, so its SETGs land on the atoms
# the interpreted CACS already uses
obl = {nm: ob for nm, ob in ip.oblists.items()}
path = T.List([obl[n] for n in ("ICACS", "CACS", "ROOT") if n in obl])
saved = ip.lvals["OBLIST"][-1]
ip.set_lval("OBLIST", path)
print("FLOAD era cacs.fbin:", ev('<FLOAD "COMPIL;ERACACS FBIN">', 300))
ip.set_lval("OBLIST", saved)
# what is RET-TMP-AC now, and does the one-arg call run?
for onm in ("CACS", "ICACS"):
    a = obl[onm].table.get("RET-TMP-AC")
    if a is not None and ip.gassigned(a.name, a.oblist):
        v = ip.gval(a.name, a.oblist)
        print("RET-TMP-AC on %-6s TYPE=%s" % (onm, v.type_name))
        if v.type_name in ("RSUBR", "RSUBR-ENTRY"):
            aa = obl["COMPDEC"].table["ALLACS"]
            ac = list(ip.gval(aa.name, aa.oblist).items)[2]   # a free AC
            ip.out = io.StringIO()
            try:
                signal.alarm(120)
                r = _ev.apply_evaluated(ip, v, [ac])
                print("  <RET-TMP-AC ac>  ->", pymdl.unparse(r)[:60])
            except Exception as e:
                print("  <RET-TMP-AC ac>  -> ERR %s: %s" % (type(e).__name__, str(e)[:60]))
            finally:
                signal.alarm(0)
        break
