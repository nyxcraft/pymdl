import sys, os, io, signal, shutil, glob, re
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
import pymdl.pdp10 as P
EC.stage("/tmp/pymdl-era-compiler")
srcd = os.path.expanduser("~/mdl-1971-1987/mdl/9006255/ncompi")
for f in glob.glob(srcd + "/*.fbin"):
    shutil.copy(f, "/tmp/pymdl-era-compiler/compil/era" + os.path.basename(f))
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ip.__dict__.setdefault("_type_codes", {}).update(
    {"AC": 103, "DATUM": 104, "TEMPV": 111, "OPCODE": 88})
obl = dict(ip.oblists.items())
MODS = "cacs carana cargen case cback chkdcl comcod comsub comtem confor cprint cup infcmp istruc lnqgen mapgen mapps1 mmqgen newrep notana notgen pass1 peeph spcgen varana allr bittst buildl mapana nprint strana strgen".split()
saved = ip.lvals["OBLIST"][-1]
for mod in MODS:
    pkg = mod.upper(); ipk = "I" + pkg
    if ipk not in obl or pkg not in obl: continue
    path = [obl[ipk], obl[pkg]]
    try:
        hdr = open("/tmp/pymdl-era-compiler/compil/%s.mud" % mod, encoding="latin-1").read(1200)
        muse = re.search(r'<USE\s+((?:"[A-Z0-9-]+"\s*)+)>', hdr)
        if muse:
            for u2 in re.findall(r'"([A-Z0-9-]+)"', muse.group(1)):
                if u2 in obl: path.append(obl[u2])
    except Exception: pass
    path.append(obl["ROOT"])
    ip.set_lval("OBLIST", T.List(path))
    ev('<FLOAD "COMPIL;ERA%s FBIN">' % mod.upper(), 240)
    ip.set_lval("OBLIST", saved)
log = []
orig_step = P.Machine.step
def step(self):
    if getattr(self, "_watch", False):
        pc = self.pc & P.W18
        pbefore = self.ac[0o17]
        r = orig_step(self)
        if self.ac[0o17] != pbefore and len(log) < 20:
            log.append("  %06o %012o  P %012o -> %012o"
                       % (pc, self.rd(pc), pbefore, self.ac[0o17]))
        return r
    return orig_step(self)
P.Machine.step = step
orig_ex = P.execute_rsubr
def tex(interp, rsubr, args, code=None, entry=0, m_base=None):
    nm0 = None
    try:
        for el in rsubr.items:
            if getattr(el, "type_name", None) == "ATOM":
                nm0 = el.name; break
    except Exception: pass
    if nm0 == "REACS" and not log:
        # watch this one
        old_init = P.Machine.__init__
        def wi(self2, *a, **k):
            old_init(self2, *a, **k)
            self2._watch = True
        P.Machine.__init__ = wi
        try:
            return orig_ex(interp, rsubr, args, code, entry, m_base)
        finally:
            P.Machine.__init__ = old_init
    return orig_ex(interp, rsubr, args, code, entry, m_base)
P.execute_rsubr = tex
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
from pymdl.reader import Reader
atom = _ev.evaluate(ip, Reader(EC.SAMPLES[0][1], ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(240); _ev.apply_evaluated(ip, comp, [atom])
    print("->", getattr(ip.gval(atom.name, atom.oblist), "type_name", "?"))
except Exception as e:
    print("ERR:", str(e)[:56])
finally:
    signal.alarm(0)
for l in log: print(l)
