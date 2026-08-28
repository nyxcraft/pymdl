"""Differential pymdl's floating point against a pdp10-kl BUILD -- Cornwell's
KL10, driven one instruction at a time through its console (deposit ACs,
memory and PC; step; examine).

WHY A SECOND DIFFERENTIAL TOOL EXISTS beside apsim_difftest: the FDV family
and the D group (0110-0113) are REGISTER-LEVEL PORTS of the KL10 algorithm
out of kx10_cpu.c (MIT-licensed; see the notes in pdp10.py), and against
those apsim's exact-arithmetic answers are the known-divergent ones -- the
machine's divide develops a 29-bit quotient and rounds it through a specific
shift sequence, its double multiply never forms the low partial products,
its double add rounds off a 35-bit guard register.  So for floating point
the pdp10-kl build is the oracle of record, and apsim agreement is no longer
expected on the FDV family.

Build the oracle:  cd ~/its/tools/simh && make pdp10-kl
Run:               PYTHONPATH=src python3 tools/kl10_difftest.py [N]

VALUES ONLY, deliberately: the KL build's FLAGS register uses the internal
encoding, not the PC-word one the KS build reports (TRP2 is 000010 there and
000400 in a PC word), so comparing flags against it needs its own
calibration first -- found by the apsim session on a POPJ that answered
three different flag words on three simulators.  Timeouts are COUNTED AND
REPORTED, never scored as agreement or difference: a hang says the method
could not see the case (under load the console can miss its window), and
both misreadings have burned this project before.
"""

import os
import random
import subprocess
import sys

sys.path.insert(0, "src")
from pymdl.pdp10 import W36, Machine

KL = os.environ.get("PDP10_KL", os.path.expanduser("~/its/tools/simh/BIN/pdp10-kl"))
W18 = (1 << 18) - 1
_EXPFIELD = 0o377 << 27


def run_kl(inst, acs, mem, timeout=6):
    lines = ["d %o %o" % kv for kv in {**acs, **mem, 0o1000: inst}.items()]
    lines += ["d pc 1000", "step"]
    lines += ["e %o" % k for k in list(acs) + list(mem)]
    lines.append("q")
    p = subprocess.run(
        [KL],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    out = {}
    for ln in p.stdout.splitlines():
        ln = ln.replace("sim> ", "").strip()
        k, _, v = ln.partition(":")
        try:
            out[int(k.strip(), 8)] = int(v.strip(), 8)
        except ValueError:
            pass
    return out


def run_py(inst, acs, mem):
    m = Machine(budget=10)
    for i, v in acs.items():
        m.ac[i] = v & W36
    for a, v in mem.items():
        m.core[a] = v & W36
    m.core[0o1000] = inst
    m.pc = 0o1000
    try:
        m.step()
    except Exception as e:
        return {"error": type(e).__name__}
    out = {i: m.ac[i] & W36 for i in acs}
    for a in mem:
        out[a] = m.rd(a) & W36
    return out


def _sweep(name, op, cases, compare):
    d, hangs, first = 0, 0, None
    for acs, mem in cases:
        inst = (op << 27) | (3 << 23) | 0o2000
        try:
            a = run_kl(inst, acs, mem)
        except subprocess.TimeoutExpired:
            hangs += 1
            continue
        p = run_py(inst, acs, mem)
        if "error" in p:
            d += 1
            first = first or ("pymdl", p["error"])
            continue
        bad = [k for k in compare if a.get(k) != p.get(k)]
        if bad:
            d += 1
            k = bad[0]
            first = first or (
                "%o" % k,
                "%012o" % a.get(k, -1),
                "%012o" % p[k],
                "in=%s" % {kk: "%012o" % vv for kk, vv in {**acs, **mem}.items()},
            )
    n = len(cases)
    print(
        "  %-5s(%03o) %2d/%d differ (%d hangs skipped)%s"
        % (name, op, d, n - hangs, hangs, "   %s" % (first,) if first else ""),
        flush=True,
    )


def _dword(rng, tiny=False):
    if rng.randrange(8) == 0:
        return 0, 0
    # DEEPLY UNNORMALISED when asked: DFMP's step-35 accumulator clear is
    # observable only through the fast-shift branch, which fires only when
    # the product's high bits are pure sign extension -- i.e. BOTH fractions
    # tiny.  Normalised draws left a mutation deleting the clear UNDETECTED
    # at n=25 (the generator-domain lesson, fourth appearance) -- and an
    # UNCORRELATED tiny-draw was the fifth: at one-in-five per operand, a
    # tiny PAIR is one case in twenty-five, so the caller decides per CASE
    # and both operands follow.
    frac = rng.randrange(1, 1 << 8) if tiny else rng.randrange(1 << 26, 1 << 27)
    hi = (rng.randrange(0o150, 0o260) << 27) | frac
    lo = rng.randrange(1 << 35)
    if rng.randrange(2):
        v = (~((hi << 36) | lo) + 1) & ((1 << 72) - 1)
        hi, lo = (v >> 36) & W36, v & ((1 << 35) - 1)
    return hi, lo


def _fword(rng):
    k = rng.randrange(8)
    if k == 0:
        return 0
    if k == 1:
        return 0o400000000000  # the sign-only operand, on purpose
    frac = (
        rng.randrange(1, 1 << 22)
        if rng.randrange(3) == 0  # unnormalised: it is what found FDVL's bug
        else rng.randrange(1 << 26, 1 << 27)
    )
    w = (rng.randrange(0o150, 0o260) << 27) | frac
    return (-w) & W36 if rng.randrange(2) else w


def d_group(n=25, seed=20260828):
    rng = random.Random(seed)
    for op, name in ((0o110, "DFAD"), (0o111, "DFSB"), (0o112, "DFMP"), (0o113, "DFDV")):
        cases = []
        for _ in range(n):
            tiny = rng.randrange(4) == 0
            ahi, alo = _dword(rng, tiny)
            mhi, mlo = _dword(rng, tiny)
            cases.append(({3: ahi, 4: alo}, {0o2000: mhi, 0o2001: mlo}))
        _sweep(name, op, cases, (3, 4))


def single_fp(n=25, seed=20260828):
    rng = random.Random(seed)
    for op in [o for o in range(0o140, 0o200) if (o & 7) != 1]:
        cases = []
        for _ in range(n):
            a0, mw = _fword(rng), _fword(rng)
            if rng.randrange(2) and a0 not in (0, 0o400000000000) and mw not in (0, 0o400000000000):
                # close exponents half the time: adds are only interesting there
                e = ((a0 if not a0 >> 35 else (-a0) & W36) >> 27) & 0o377
                body = mw if not mw >> 35 else (-mw) & W36
                body = (body & ~_EXPFIELD & W36) | (
                    max(1, min(0o376, e + rng.randrange(-3, 4))) << 27
                )
                mw = body if not mw >> 35 else (-body) & W36
            cases.append(({3: a0}, {0o2000: mw}))
        compare = (3, 0o2000) if (op & 7) in (2, 3, 6, 7) else (3,)
        _sweep("%03o" % op, op, cases, compare)


def long_forms(n=25, seed=20260828):
    """FADL/FSBL/FMPL/FDVL on the KL model against pdp10-kl.

    These need their own sweep twice over: the ordinary single-FP sweep
    excludes index 1, and the results occupy TWO accumulators.  They are also
    where a KA oracle actively misleads -- apsim's KA-fitted FDVL differs
    from a KL build in 4 of 12 (a different quotient/remainder split, the
    apsim session's measurement), which is why pymdl's KL model runs the
    register algorithms instead of the software-format path the KA model
    keeps."""
    rng = random.Random(seed)
    for op, name in ((0o141, "FADL"), (0o151, "FSBL"), (0o161, "FMPL"), (0o171, "FDVL")):
        cases = []
        for _ in range(n):
            a0, mw = _fword(rng), _fword(rng)
            a1 = rng.randrange(1 << 35) if op == 0o171 else 0
            cases.append(({3: a0, 4: a1}, {0o2000: mw}))
        _sweep(name, op, cases, (3, 4))


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    print("D group (0110-0113) against pdp10-kl:")
    d_group(n)
    print("single floating point (0140-0177, long forms excluded):")
    single_fp(n)
    print("long forms on the KL model:")
    long_forms(n)
