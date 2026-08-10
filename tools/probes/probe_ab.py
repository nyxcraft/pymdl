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
            for unm2 in re.findall(r'"([A-Z0-9-]+)"', muse.group(1)):
                if unm2 in obl: path.append(obl[unm2])
    except Exception: pass
    path.append(obl["ROOT"])
    ip.set_lval("OBLIST", T.List(path))
    ev('<FLOAD "COMPIL;ERA%s FBIN">' % mod.upper(), 240)
    ip.set_lval("OBLIST", saved)
# trace: in the NODE1 machine, log initial AB + every AB change with pc
orig_ex = P.execute_rsubr
tracing = {"on": True, "log": []}
ring = []
orig_step = P.Machine.step
def step(self):
    pc = self.pc & P.W18
    ring.append((pc, self.rd(pc)))
    if len(ring) > 10: ring.pop(0)
    try:
        return orig_step(self)
    except P.UnimplementedInstruction:
        if len(tracing["log"]) < 24:
            tracing["log"].append("  crash ring:")
            for a, w in ring:
                tracing["log"].append("    %06o %012o" % (a, w))
            pp = self.ac[0o17] & P.W18
            tracing["log"].append("  P=%012o; stack:" % self.ac[0o17])
            for a in range(0o5000, min(pp + 1, 0o5020)):
                tracing["log"].append("    %06o: %012o%s"
                    % (a, self.rd(a), "  <- top" if a == pp else ""))
        raise
P.Machine.step = step
def traced_ex(interp, rsubr, args, code=None, entry=0, m_base=None):
    nm0 = None
    try:
        for el in rsubr.items:
            if getattr(el, "type_name", None) == "ATOM":
                nm0 = el.name; break
    except Exception: pass
    try:
        return orig_ex(interp, rsubr, args, code, entry, m_base)
    except P.UnimplementedInstruction:
        if not any("crashed in" in l for l in tracing["log"]):
            tracing["log"].append("  crashed in RSUBR %s entry=%s args=%d"
                                  % (nm0, entry, len(args)))
        raise
def _unused(interp, rsubr, args, code=None, entry=0, m_base=None):
    nm = None
    try:
        for el in rsubr.items:
            if getattr(el, "type_name", None) == "ATOM":
                nm = el.name; break
    except Exception: pass
    if False:
        tracing["on"] = True
        tracing["log"].append("  NODE1 entered: %d args" % len(args))
        for a in args:
            try:
                tracing["log"].append("    arg: %s" % pymdl.unparse(a)[:60])
            except Exception as ex:
                tracing["log"].append("    arg: <unprintable %s>" % type(a).__name__)
        import inspect
        forms = []
        for fr in inspect.stack()[1:60]:
            cf = fr.frame.f_locals.get("call_form")
            if cf is not None:
                try:
                    t2 = pymdl.unparse(cf)[:90]
                    if not forms or forms[-1] != t2: forms.append(t2)
                except Exception: pass
        for f2 in forms[:4]:
            tracing["log"].append("    at: %s" % f2)
        try:
            return orig_ex(interp, rsubr, args, code, entry, m_base)
        finally:
            tracing["on"] = False
    return orig_ex(interp, rsubr, args, code, entry, m_base)
P.execute_rsubr = traced_ex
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
for l in tracing["log"]:
    print(l)
