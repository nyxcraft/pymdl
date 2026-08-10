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
            for unm in re.findall(r'"([A-Z0-9-]+)"', muse.group(1)):
                if unm in obl: path.append(obl[unm])
    except Exception: pass
    path.append(obl["ROOT"])
    ip.set_lval("OBLIST", T.List(path))
    ev('<FLOAD "COMPIL;ERA%s FBIN">' % mod.upper(), 240)
    ip.set_lval("OBLIST", saved)
ring = []
orig_step = P.Machine.step
def step(self):
    pc = self.pc & P.W18
    w = self.rd(pc)
    ring.append((pc, w))
    if len(ring) > 8: ring.pop(0)
    return orig_step(self)
P.Machine.step = step
orig = P._unmarshal
cap = []
def unm(m2, tw, vw):
    if ((tw >> 18) & 0o17777) == 866 and not cap:
        cap.append(1)
        print("  code-866 unmarshal: tw=%012o vw=%012o; ring:" % (tw, vw))
        for pc, w in ring:
            print("    %06o %012o" % (pc, w))
        import inspect
        for fr in inspect.stack()[1:8]:
            if fr.function == "unm" and "tw" in fr.frame.f_locals:
                otw = fr.frame.f_locals["tw"]; ovw = fr.frame.f_locals["vw"]
                if otw or ovw:
                    print("    outer pair: tw=%012o vw=%012o (code=%d)"
                          % (otw, ovw, (otw >> 18) & 0o17777))
            if fr.function == "specbn":
                mach = fr.frame.f_locals.get("mach")
                if mach is not None:
                    abv = mach.ac[0o11]
                    n2 = ((1 << 18) - ((abv >> 18) & 0o777777)) & 0o777777
                    ab_addr = abv & 0o777777
                    print("    AB=%012o (%d words at %06o):" % (abv, n2, ab_addr))
                    for k in range(min(n2, 6)):
                        print("      AB+%d: %012o" % (k, mach.rd(ab_addr + k)))
                    print("    M=%06o  (entry offset %d)"
                          % (mach.ac[0o15] & 0o777777,
                             (mach.ac[0o15] & 0o777777) - 0o10000))
            if fr.function == "execute_rsubr":
                rs = fr.frame.f_locals.get("rsubr")
                ent = fr.frame.f_locals.get("entry")
                nm = None
                try:
                    for el in rs.items:
                        if getattr(el, "type_name", None) == "ATOM":
                            nm = el.name; break
                except Exception:
                    pass
                print("    running RSUBR: %s  entry=%s" % (nm, ent))
            if False and fr.function == "specbn2":
                b = fr.frame.f_locals.get("b")
                if b is not None:
                    print("    triplet at %06o:" % b)
                    for k in range(6):
                        print("      +%d: %012o" % (k, m2.rd(b + k)))
                    aw = m2.rd(b + 1) & 0o777777
                    ao = getattr(m2, "_objects", {}).get(aw)
                    print("    atom:", getattr(ao, "name", ao))
    return orig(m2, tw, vw)
P._unmarshal = unm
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
    print("ERR:", str(e)[:60])
finally:
    signal.alarm(0)
