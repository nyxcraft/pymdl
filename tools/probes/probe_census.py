import sys, os, re, glob
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
syms = _symbol_addresses(ip)
rev = {v: k for k, v in syms.items()}
# every PCODE name the wrapped fbins reference
names = set()
for f in glob.glob("/tmp/pymdl-era-fbin/compil/*.mud"):
    txt = open(f, encoding="latin-1", errors="replace").read(400)
    for m in re.finditer(r'<PCODE!?-? *"([A-Z0-9]+)"', txt):
        names.add(m.group(1))
print("pure blocks referenced:", len(names))
# the bridged service set: what execute_rsubr registers (by symbol name)
src = open("src/pymdl/pdp10.py").read()
reg = set(re.findall(r'\("([A-Z0-9%\.:-]+)", ', src))
mcall_map = set(re.findall(r'"([A-Z0-9?=]+)": "', src))
pushj_targets, rcall_targets, mcall_targets, jsp_targets = {}, {}, {}, {}
for nm in sorted(names):
    blk = P._pure_block(ip, nm)
    if blk is None:
        print("  (no block: %s)" % nm); continue
    ws = [w.value if hasattr(w, "value") else 0 for w in blk.items]
    prev_movei0 = None
    for w in ws:
        op = (w >> 27) & 0o777
        ac = (w >> 23) & 0o17
        ind = (w >> 22) & 1
        idx = (w >> 18) & 0o17
        e = w & 0o777777
        if ind or idx:
            prev_movei0 = None
            continue
        if op == 0o201 and ac == 0:
            prev_movei0 = e
            continue
        if op == 0o260 and e >= 0o400000:
            pushj_targets.setdefault(e, set()).add(nm)
        if op == 0o260 and rev.get(e) == "RCALL" and prev_movei0:
            rcall_targets.setdefault(prev_movei0, set()).add(nm)
        if op == 0o265 and e >= 0o400000:
            jsp_targets.setdefault(e, set()).add(nm)
        if op == 0o002:
            mcall_targets.setdefault(e, set()).add(nm)
        if op != 0o201:
            prev_movei0 = None
def label(a):
    return rev.get(a, "%o?" % a)
missing_p = sorted(set(label(a) for a in pushj_targets) - reg)
missing_r = sorted(set(label(a) for a in rcall_targets) - reg)
missing_j = sorted(set(label(a) for a in jsp_targets) - reg)
from pymdl.pdp10 import _resolve_mcall
missing_m = sorted(set(label(a) for a in mcall_targets
                       if label(a) and not label(a).endswith("?")
                       and _resolve_mcall(ip, label(a)) is None))
print("distinct PUSHJ targets: %d   unbridged: %d" % (len(pushj_targets), len(missing_p)))
print("   ", " ".join(missing_p))
print("distinct RCALL targets: %d   unbridged: %d" % (len(rcall_targets), len(missing_r)))
print("   ", " ".join(missing_r))
print("distinct JSP targets  : %d   unbridged: %d" % (len(jsp_targets), len(missing_j)))
print("   ", " ".join(missing_j))
print("distinct MCALL targets: %d   unresolvable: %d" % (len(mcall_targets), len(missing_m)))
print("   ", " ".join(missing_m))
