import sys, os, io, shutil, glob, re
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
srcd = os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi")
for f in glob.glob(srcd + "/*.fbin"):
    shutil.copy(f, "/tmp/pymdl-era-compiler/compil/era" + os.path.basename(f))
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
saved = ip.lvals["OBLIST"][-1]
for mod in ("codgen", "symana"):
    pkg = mod.upper(); ipk = "I" + pkg
    path = [obl[ipk], obl[pkg]]
    hdr = open("/tmp/pymdl-era-compiler/compil/%s.mud" % mod, encoding="latin-1").read(1200)
    muse = re.search(r'<USE\s+((?:"[A-Z0-9-]+"\s*)+)>', hdr)
    if muse:
        for u2 in re.findall(r'"([A-Z0-9-]+)"', muse.group(1)):
            if u2 in obl: path.append(obl[u2])
    path.append(obl["ROOT"])
    ip.set_lval("OBLIST", T.List(path))
    r = ev('<FLOAD "COMPIL;ERA%s FBIN">' % mod.upper(), 240)
    ip.set_lval("OBLIST", saved)
    print("%-8s %s" % (mod, r[:110]))
