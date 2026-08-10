import sys, os, io, signal, shutil, glob
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
src = os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi")
for f in glob.glob(src + "/*.fbin"):
    shutil.copy(f, "/tmp/pymdl-era-compiler/compil/era" + os.path.basename(f))
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
# module -> its package/internal oblist names in this load
MODPKG = {"cacs":"CACS","carana":"CARANA","cargen":"CARGEN","case":"CASE",
          "cback":"CBACK","chkdcl":"CHKDCL","codgen":"CODGEN","comcod":"COMCOD",
          "comsub":"COMSUB","comtem":"COMTEM","confor":"CONFOR","cprint":"CPRINT",
          "cup":"CUP","infcmp":"INFCMP","istruc":"ISTRUC","lnqgen":"LNQGEN",
          "mapana":"MAPANA","mapgen":"MAPGEN","mapps1":"MAPPS1","mmqgen":"MMQGEN",
          "newrep":"NEWREP","notana":"NOTANA","notgen":"NOTGEN","nprint":"NPRINT",
          "pass1":"PASS1","peeph":"PEEPH","spcgen":"SPCGEN","strana":"STRANA",
          "strgen":"STRGEN","symana":"SYMANA","varana":"VARANA","allr":"ALLR",
          "bittst":"BITTST","buildl":"BUILDL"}
saved = ip.lvals["OBLIST"][-1]
ok, fail = [], []
for mod in ([k for k in sorted(MODPKG) if k not in ('codgen','symana')] + ['codgen','symana']):
    pkg = MODPKG[mod]
    ipk = "I" + pkg
    if ipk not in obl or pkg not in obl:
        fail.append((mod, "no oblists")); continue
    import re
    path = [obl[ipk], obl[pkg]]
    try:
        hdr = open("/tmp/pymdl-era-compiler/compil/%s.mud" % mod,
                   encoding="latin-1").read(1200)
        muse = re.search(r'<USE\s+((?:"[A-Z0-9-]+"\s*)+)>', hdr)
        if muse:
            for unm in re.findall(r'"([A-Z0-9-]+)"', muse.group(1)):
                if unm in obl:
                    path.append(obl[unm])
    except Exception:
        pass
    path.append(obl["ROOT"])
    ip.set_lval("OBLIST", T.List(path))
    r = ev('<FLOAD "COMPIL;ERA%s FBIN">' % mod.upper(), 240)
    ip.set_lval("OBLIST", saved)
    (ok if r == '"DONE"' else fail).append((mod, r[:40]))
print("fbins loaded clean: %d   failed: %d" % (len(ok), len(fail)))
for m, r in fail[:10]:
    print("   %-8s %s" % (m, r))
ip._pdp10_budget = 100_000_000
import time
# now the fourteen samples, with the compiler largely era machine code
good = 0
for name, src2, call, want in EC.SAMPLES[:2]:
    from pymdl.reader import Reader
    atom = _ev.evaluate(ip, Reader(src2, ip).read())
    comp = None
    for onm, ob in list(ip.oblists.items()):
        x = ob.table.get("COMPILE")
        if x is not None and ip.gassigned(x.name, x.oblist):
            comp = ip.gval(x.name, x.oblist)
    ip.out = io.StringIO()
    t0 = time.time()
    try:
        signal.alarm(1800)
        _ev.apply_evaluated(ip, comp, [atom])
        r = ip.gval(atom.name, atom.oblist)
        st = getattr(r, "type_name", "?")
    except Exception as e:
        st = "ERR %s" % str(e)[:90]
    finally:
        signal.alarm(0)
    print("   sample %-7s -> %-40s %.0fs" % (name, st, time.time() - t0))
    if st == "RSUBR": good += 1
print("samples compiling under fbin-heavy config: %d/%d" % (good, len(EC.SAMPLES)))
