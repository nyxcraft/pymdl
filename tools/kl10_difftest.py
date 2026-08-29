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

The pdp10-kl groups compare VALUES ONLY: that build's FLAGS register uses
the internal encoding, not the PC-word one (TRP2 is 000010 there and 000400
in a PC word), so comparing flags against it needs its own calibration --
found by the apsim session on a POPJ that answered three different flag
words on three simulators.  THE FLAGS ARE COMPARED AGAINST KLH10 INSTEAD
(flags_group below): its `view` prints the PC-word form directly, and that
differential found the sticky carries, the 9-bit shift count, the PUSH
order, the MOVN family's missing flags, TRAP2, and the FDV Note -- see the
notes at each site in pdp10.py.  Timeouts are COUNTED AND
REPORTED, never scored as agreement or difference: a hang says the method
could not see the case (under load the console can miss its window), and
both misreadings have burned this project before.
"""

import os
import random
import re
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
    # 0170-0177 (the FDV family) LEFT OUT SINCE 2026-08-28: pymdl now follows
    # the PRM 2-23 Note and KLX edit 37 -- a negative quotient with remainder
    # is the ONES' complement -- where kx10's KL arm negates first (the KA/KI
    # rule), so pdp10-kl is expected-divergent there and KLH10 is the FDV
    # oracle (flags_group covers it).
    rng = random.Random(seed)
    for op in [o for o in range(0o140, 0o170) if (o & 7) != 1]:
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


# ---------------------------------------------------------------------------
# G format against KLH10 -- a DIFFERENT oracle, because kx10's KL build MUUOs
# the G arithmetic.  KLH10 (Harrenstien; MIT-style licence) implements
# GFAD/GFSB/GFMP/GFDV for the KL series and emulates what its author calls
# the KL's "miserable lossage" on unnormalised G operands.  Driven through its
# console: deposit, `go` at a probe address followed by a HALT, examine.
#
# Build:  git clone https://github.com/DavidGriffith/klh10 && cd klh10/bld/lnx86
#         make base-kl "CONFFLAGS_AUX=-DKLH10_I_CIRC=1 -DKLH10_DEV_LITES=0" "LIBS="
#         (the lights driver needs libusb and a stub for lites_shutdown; see
#          the notes in the pymdl commit that introduced this sweep)
# Point KLH10_KL at the resulting kn10-kl.
#
# What this found on its first run, in order: the D-format gap-bit defect
# alive in the G copy (every negative result one bit off in the low word);
# a multiply that pre-shifted away 27 low bits before normalising; a divide
# missing the KL's chop/refuse/store-zero rules; and GF_DPOSSETUP's
# left-half-only carry test.  Both emulators had agreed with each other on
# all of it for months.
KLH = os.environ.get("KLH10_KL", os.path.expanduser("~/klh10/bld/lnx86/kn10-kl"))


def run_klh(inst, acs, mem):
    lines = []
    for k, v in {**acs, **mem}.items():
        lines.append("deposit %o %o" % (k, v))
    lines.append("deposit 1000 %o" % inst)
    lines.append("deposit 1001 254200001001")  # HALT .
    lines.append("go 1000")
    for k in sorted(acs) + sorted(mem):
        lines.append("examine %o" % k)
    lines.append("quit\n")
    p = subprocess.run(
        [KLH],
        input="\n".join(lines),
        capture_output=True,
        encoding="latin-1",
        text=True,
        timeout=15,
    )
    out = {}
    # examine lines arrive as "KLH10>  03/ 200240,,0<tab>MOVE 5,0" -- the
    # prompt is part of the line, which the first regex missed (every case
    # then "differed" against a parse default, the PC-only lesson again)
    for m in re.finditer(r"(\d+)/\s+([0-7]+),,([0-7]+)", p.stdout):
        out[int(m.group(1), 8)] = (int(m.group(2), 8) << 18) | int(m.group(3), 8)
    for m in re.finditer(r"(\d+)/\s+([0-7]+)\s*(?:$|\t)", p.stdout, re.M):
        out.setdefault(int(m.group(1), 8), int(m.group(2), 8))
    halted = "Program Halt, PC = 1001" in p.stdout
    return out, halted, p.stdout


def _gword(rng, near=None, tiny=False):
    k = rng.randrange(8)
    if k == 0:
        return 0, 0
    exp = (
        rng.randrange(0o1700, 0o2100)
        if near is None
        else max(1, min(0o3776, near + rng.randrange(-3, 4)))
    )
    hi24 = rng.randrange(1, 1 << 12) if tiny else rng.randrange(1 << 23, 1 << 24)
    allb = (exp << 60) | (hi24 << 36) | rng.randrange(1 << 35)
    if rng.randrange(2):
        allb = (~allb + 1) & ((1 << 72) - 1)
    return (allb >> 36) & W36, allb & W36


def g_group(n=25, seed=20260828):
    rng = random.Random(seed)
    for op, name in ((0o102, "GFAD"), (0o103, "GFSB"), (0o106, "GFMP"), (0o107, "GFDV")):
        d = hangs = noh = 0
        first = None
        for _ in range(n):
            tiny = rng.randrange(4) == 0
            ahi, alo = _gword(rng, tiny=tiny)
            h = ahi if not ahi >> 35 else ((-((ahi << 36) | alo)) >> 36) & W36
            near = (h >> 24) & 0o3777 if rng.randrange(2) else None
            mhi, mlo = _gword(rng, near, tiny=tiny)
            acs = {3: ahi, 4: alo}
            mem = {0o2000: mhi, 0o2001: mlo}
            inst = (op << 27) | (3 << 23) | 0o2000
            try:
                a, halted, _raw = run_klh(inst, acs, mem)
            except subprocess.TimeoutExpired:
                hangs += 1
                continue
            if not halted:
                noh += 1
                continue
            p = run_py(inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            bad = [k for k in (3, 4) if a.get(k) != p.get(k)]
            if bad:
                d += 1
                k = bad[0]
                first = first or ("ac%o" % k, "%012o" % a.get(k, -1), "%012o" % p[k])
        print(
            "  %-5s %2d/%d differ (%d trapped, %d hangs)%s"
            % (name, d, n - noh - hangs, noh, hangs, "   %s" % (first,) if first else ""),
            flush=True,
        )


# -- EXTEND string ops against KLH10 -----------------------------------------
#
# TWO ORACLES NOW.  KLH10 first (inexts.c carries DEC's own diagnostics'
# answers as comments); pdp10-kl JOINED 2026-08-29 when its "every EXTEND
# lands at PC 0" mystery resolved into TWO HARNESS BUGS, not a simulator
# limit: the probes put the operand block at AC0..4 while the instruction
# named AC 3 (kx10 then MUUOs BY DESIGN -- do_extend returns 1 for junk in
# the length ACs' high bits, a strictness the real microcode shares), and
# the convergence layout had no slot for the SKIP most string ops take on
# a source-exhausted exit, so the PC sailed into zeros.  A well-formed
# probe executes perfectly.  extend_group_kl below cross-checks the
# KLH10-pinned behaviours against kx10's independent implementation.
#
# THE LAYOUT AND ITS THREE DOMAIN RULES ARE apsim_difftest.extend_group's
# (small doubles for CVTBD, identical prefixes for CMPS, wide fills), copied
# rather than imported because that generator is a closure.  First sweep
# (2026-08-28) found FOUR behaviours pymdl and apsim had agreed on that the
# KL does otherwise -- the fill word compared whole, MOVSRJ into a zero-length
# destination skipping, CVTBD setting N and M when the number will not fit,
# MOVST's skip reading the length and not the flags -- all pinned in
# tests/test_pdp10.py.  Mutation-tested: a MOVS fill+1 lit up 6/12, 8/12,
# 3/12, 3/12 across the four MOVS forms.
#
# Skip detection without a PC variable: 1001 holds MOVEI 17,1 and 1002 the
# HALT, so a skipped 1001 leaves AC 17 zero; pymdl runs the same MOVEI when
# it did not skip.
#
# THE G CONVERSIONS (021-031) RIDE ALONG.  Five execute on KLH10 and are
# clean (GSNGL, GDBLE, DGFLTR, GFLTR, GFSC: 0/15 and 0/20 on two seeds); the
# fix family (023-026) is `#if 0` in KLH10's inflt.c -- "currently simulated
# in T10+T20 monitors", as on the real KL -- so every case there shows as a
# hang (no HALT reached), which is the trap being COUNTED, not scored.

_EXT_NAMES = {
    1: "CMPSL", 2: "CMPSE", 3: "CMPSLE", 4: "EDIT", 5: "CMPSGE", 6: "CMPSN", 7: "CMPSG",
    0o10: "CVTDBO", 0o11: "CVTDBT", 0o12: "CVTBDO", 0o13: "CVTBDT",
    0o14: "MOVSO", 0o15: "MOVST", 0o16: "MOVSLJ", 0o17: "MOVSRJ", 0o20: "XBLT",
    0o21: "GSNGL", 0o22: "GDBLE", 0o23: "DGFIX", 0o24: "GFIX", 0o25: "DGFIXR",
    0o26: "GFIXR", 0o27: "DGFLTR", 0o30: "GFLTR", 0o31: "GFSC",
}  # fmt: skip
_EXT_REGION = (
    list(range(0o2000, 0o2010))
    + list(range(0o3000, 0o3020))
    + list(range(0o3100, 0o3110))
    + list(range(0o3200, 0o3210))
    + list(range(0o4000, 0o4004))
    + [0o5000]
)
_EXT_INSTR = 0o1000
_EXT_MOVEI17 = (0o201 << 27) | (0o17 << 23) | 1
_EXT_HALT = 0o254200001002


def _ext_bp(addr, size=7):
    return (36 << 30) | (size << 24) | addr


def _ext_layout(rng, xop):
    """One randomised case for sub-opcode xop: (inst, acs, mem)."""

    def table_entry():
        op3 = rng.choice((0, 0, 0, 4, 4, 6, 7, 2, 3, 1, 5))
        return (op3 << 15) | rng.randrange(0, 10 if rng.randrange(3) else 0o7777)

    size = rng.choice((7, 7, 7, 6, 8, 9))
    slen, dlen = rng.randrange(0, 7), rng.randrange(0, 7)
    e1 = {
        0o10: (rng.randrange(0, 0o200) - 0o60) & W18,
        0o12: 0o60,
        0o14: rng.choice((0, 0o60, (0 - 0o60) & W18)),
    }.get(xop, 0o3000)
    acs = {i: 0 for i in range(16)}
    acs[0] = slen | (rng.choice((0, 0o400000000000)) if xop in (0o10, 0o11, 0o15) else 0)
    acs[1] = _ext_bp(0o3100, size)
    acs[3] = dlen
    acs[4] = _ext_bp(0o3200, size)
    if xop == 4:
        acs[0] = 0o4000 | (rng.randrange(4) << 30)
        acs[3] = 0o5000
    if xop in (0o12, 0o13):
        v = rng.randrange(0, 10 ** rng.randrange(1, 6))
        if rng.randrange(2):
            v = -v
        hi = (v >> 35) & W36
        lo = v & ((1 << 35) - 1)
        if v < 0:
            lo |= 1 << 35
        acs[0], acs[1] = hi, lo
        acs[3] = dlen | rng.choice((0, 0o400000000000))
    if xop == 0o20:
        acs[0] = rng.randrange(0, 4) if rng.randrange(2) else (-rng.randrange(0, 4)) & W36
        acs[1] = 0o3100
        acs[2] = 0o3200

    def gword():
        # exponents mostly around 1.0 (fractions AND integers, so the fix
        # forms round and the float forms carry), a quarter from the whole
        # range so GSNGL meets values F cannot hold and GFIX values that will
        # not fit; half negative
        exp = rng.randrange(0o1770, 0o2050) if rng.randrange(4) else rng.randrange(1, 0o3777)
        allb = (exp << 60) | (rng.randrange(1 << 23, 1 << 24) << 36) | rng.randrange(1 << 35)
        if rng.randrange(2):
            allb = (~allb + 1) & ((1 << 72) - 1)
        return (allb >> 36) & W36, allb & W36

    if xop == 0o31:
        e1 = rng.randrange(0, 0o4000)  # GFSC: 11-bit scale, sign in bit 7
        acs[0], acs[1] = gword()
    mem = {a: 0 for a in _EXT_REGION}
    mem[0o2000] = (xop << 27) | e1
    if 0o21 <= xop <= 0o30:  # a G, a single float or a fixed operand at E1
        if xop == 0o22:
            w = (rng.randrange(0o150, 0o250) << 27) | rng.randrange(1 << 26, 1 << 27)
            mem[0o3000] = (-w) & W36 if rng.randrange(2) else w
        elif xop in (0o27, 0o30):
            mem[0o3000] = rng.randrange(1 << 36)
            mem[0o3001] = rng.randrange(1 << 35)
            if xop == 0o30 and rng.randrange(2):
                mem[0o3000] = rng.randrange(1 << 20)  # small fixes float exactly
        else:
            mem[0o3000], mem[0o3001] = gword()
    mem[0o2001] = rng.choice((0o40, 0o40, rng.randrange(1 << 36)))
    mem[0o2002] = rng.choice((0o44, rng.randrange(1 << 36)))
    for i in range(3, 8):
        mem[0o2000 + i] = rng.randrange(0o40, 0o172)
    for a in range(0o3000, 0o3020):
        mem[a] = (table_entry() << 18) | table_entry()
    for a in range(0o3100, 0o3110):
        w = 0
        for _ in range(5):
            w = (w << 7) | rng.randrange(0o40, 0o172)
        mem[a] = w << 1
    if xop in (1, 2, 3, 5, 6, 7) and rng.randrange(2):
        for a in range(0o3100, 0o3110):
            mem[a + 0o100] = mem[a]
    if xop == 4:
        for a in range(0o4000, 0o4004):
            w = 0
            for _ in range(4):
                w = (w << 9) | rng.choice(
                    (0, 0, 1, 1, 1, 2, 3, 4, 0o101, 0o105, 0o106, 0o107, 0o600, 0o601)
                )
            mem[a] = w
        mem[0o4003] = 0
    return (0o123 << 27) | 0o2000, acs, mem


def run_klh_region(inst, acs, mem, timeout=20):
    """KLH10 over a whole region: all 16 ACs and every word of mem back."""
    words = {
        **acs,
        **mem,
        _EXT_INSTR: inst,
        _EXT_INSTR + 1: _EXT_MOVEI17,
        _EXT_INSTR + 2: _EXT_HALT,
    }
    lines = ["deposit %o %o" % kv for kv in words.items()] + ["go %o" % _EXT_INSTR]
    lines += ["examine %o" % k for k in list(range(16)) + list(mem)] + ["quit", ""]
    p = subprocess.run(
        [KLH], input="\n".join(lines), capture_output=True, encoding="latin-1", timeout=timeout
    )
    out = {}
    for m in re.finditer(r"(\d+)/\s+([0-7]+),,([0-7]+)", p.stdout):
        a = int(m.group(1), 8)
        out[("ac", a) if a < 16 else ("m", a)] = (int(m.group(2), 8) << 18) | int(m.group(3), 8)
    for m in re.finditer(r"^(?:KLH10>\s*)?(\d+)/\s+([0-7]+)\s*$", p.stdout, re.M):
        a = int(m.group(1), 8)
        out.setdefault(("ac", a) if a < 16 else ("m", a), int(m.group(2), 8))
    return out, "Program Halt" in p.stdout


def run_py_region(inst, acs, mem):
    m = Machine(budget=4000)
    for i, v in acs.items():
        m.ac[i] = v & W36
    for a, v in {
        **mem,
        _EXT_INSTR: inst,
        _EXT_INSTR + 1: _EXT_MOVEI17,
        _EXT_INSTR + 2: _EXT_HALT,
    }.items():
        m.core[a] = v & W36
    m.pc = _EXT_INSTR
    try:
        m.step()
        if m.pc == _EXT_INSTR + 1:  # not skipped: take the MOVEI like the oracle
            m.step()
    except Exception as ex:
        return {"error": "%s: %s" % (type(ex).__name__, str(ex)[:60])}
    out = {("ac", i): m.ac[i] & W36 for i in range(16)}
    for a in mem:
        out[("m", a)] = m.rd(a) & W36
    return out


def extend_group(n=20, seed=20260828):
    rng = random.Random(seed)
    for xop in sorted(_EXT_NAMES):
        d = hangs = 0
        first = None
        for _ in range(n):
            inst, acs, mem = _ext_layout(rng, xop)
            try:
                a, halted = run_klh_region(inst, acs, mem)
            except subprocess.TimeoutExpired:
                hangs += 1
                continue
            if not halted or len(a) < 16:
                hangs += 1
                continue
            p = run_py_region(inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            bad = [k for k in a if k in p and a[k] != p[k]]
            if bad:
                d += 1
                k = bad[0]
                first = first or (str(k), "%012o" % a[k], "%012o" % p[k])
        print(
            "  %-7s(%03o) %3d/%d differ (%d hangs)%s"
            % (_EXT_NAMES[xop], xop, d, n - hangs, hangs, "   %s" % (first,) if first else ""),
            flush=True,
        )


def _kl_prog_words(inst, acs, mem):
    """The pdp10-kl EXTEND program: 1001 MOVEI 17,1 (fell through), 1002 a
    spin; a skipping op lands on the spin directly with AC17 still 0."""
    words = {**acs, **mem}
    words[0o1000] = inst
    words[0o1001] = (0o201 << 27) | (0o17 << 23) | 1
    words[0o1002] = 0o254000001002
    return words


def run_kl_region(inst, acs, mem, timeout=8):
    words = _kl_prog_words(inst, acs, mem)
    lines = ["d %o %o" % kv for kv in words.items()]
    lines += ["d pc 1000", "step 20"]
    keys = list(range(16)) + list(mem)
    lines += ["e %o" % k for k in keys] + ["e pc", "q"]
    p = subprocess.run(
        [KL], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=timeout
    )
    out = {}
    for ln in p.stdout.splitlines():
        ln = ln.replace("sim> ", "").strip()
        k, _, v = ln.partition(":")
        k = k.strip().lower()
        try:
            v = int(v.strip().split()[0], 8)
        except (ValueError, IndexError):
            continue
        if k == "pc":
            out["pc"] = v
        else:
            try:
                out[int(k, 8)] = v
            except ValueError:
                pass
    if out.get("pc") != 0o1002:
        return None
    return out


def extend_group_kl(n=10, seed=20260829):
    """The EXTEND string ops against pdp10-kl -- the SECOND oracle, kx10's
    independent implementation, over the same layout as extend_group.

    FIRST SWEEP (2026-08-29): 12 of 16 rows corroborate the KLH10-validated
    behaviours independently -- every CMPS row clean, so the whole-word
    fill stands on two oracles now -- and the four divergent rows are
    kx10 DISAGREEING WITH KLH10, whose DEC-diagnostics provenance already
    validated pymdl there: EDIT's AC0 pattern bookkeeping, CVTDBT's AC0
    leftover, CVTBDT's translated digits, MOVST's flag bit.  XBLT hangs
    every draw (likely QKLB-gated in kx10's KL10A default).  Expected-
    divergent rows, not findings.
    """
    rng = random.Random(seed)
    for xop in sorted(k for k in _EXT_NAMES if k <= 0o20):
        d = hangs = 0
        first = None
        for _ in range(n):
            inst, acs, mem = _ext_layout(rng, xop)
            acs[0o17] = 0
            try:
                a = run_kl_region(inst, acs, mem)
            except subprocess.TimeoutExpired:
                hangs += 1
                continue
            if a is None:
                hangs += 1
                continue
            p = run_py_region(inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            pd = {k[1] if isinstance(k, tuple) else k: v for k, v in p.items() if k != ("pc",)}
            bad = [k for k in a if k != "pc" and a[k] != pd.get(k)]
            if bad:
                d += 1
                k = bad[0]
                first = first or (str(k), "%o" % a[k], "%o" % pd.get(k, -1))
        print(
            "  %-7s(%03o) %3d/%d differ (%d hangs)%s"
            % (_EXT_NAMES[xop], xop, d, n - hangs, hangs, "   %s" % (first,) if first else ""),
            flush=True,
        )


# -- Program flags against KLH10 ---------------------------------------------
#
# EVERY DIFFERENTIAL BEFORE THIS ONE COMPARED VALUES ONLY.  AROV, CRY0, CRY1,
# FOV, FXU and NODIV had never been checked against a real KL -- apsim's -x
# does not emit them, and pdp10-kl's FLAGS register uses an internal
# encoding -- yet MDL's OVERFLOW error is the AROV trap, and JFCL/JRSTF read
# them directly.  KLH10's `view` prints the flags word in PC-word form.
#
# Each case: 0777 holds <initial flags>,,1001 and 1000 is JRSTF @777, so the
# instruction under test at 1001 starts from a KNOWN flag state (a flag the
# instruction must leave alone is as much a test as one it must set); HALTs
# at 1002 (fell through), 1003 (skipped) and 1010 (the jump target), so the
# PC after says which.  Compared: the flags pymdl models (USER masked -- the
# console runs the KL in exec mode; pymdl is always a user), AC, AC+1, the
# operand word, and the PC.  TRAP1/TRAP2 are NOT modelled by pymdl and not
# compared; `view` does not show them either (the JSP-stored word does).
#
# Operands are edge-heavy on purpose: 0, +-1, the two extremes, powers of two
# and their neighbours, with shift counts straddling +-36/72/256 -- the KL's
# shift-count treatment is a model question, and the domain rule says a
# random full word never reaches the interesting path.
#
# EXPECTED-DIVERGENT ROWS: FAD, FSB, FDVR, DFMP, DFDV, UFA and the long
# forms FADL/FSBL/FMPL show a few cases per dozen whose operands are
# UNNORMALIZED floats (an edge word like
# 1 or 777777777776 read as a float is deeply unnormalized).  There the two
# KL oracles disagree with EACH OTHER -- pymdl's register-level ports follow
# kx10, KLH10 goes its own way, and no document has settled it (the G
# precedent says KLH10 emulates the KL's unnormalized lossage deliberately,
# which is evidence, not proof).  With normalized operands every FP row is
# clean.  Era MDL cannot construct an unnormalized float through the FP
# instructions; the conflict is recorded, not resolved.
#
# FDVL DIVERGES FROM KLH10 ON PURPOSE AND KLH10 IS WRONG THERE: its FDVL is
# a synthesis -- op10dfdv plus a double-to-KA conversion -- and the
# "remainder" that falls out is not even the mathematical remainder, where
# pymdl's 27-step register port answers dividend - q*divisor EXACTLY (checked
# with rational arithmetic, 20/20).  pdp10-kl remains the FDVL oracle;
# FADL/FSBL/FMPL are clean against KLH10 on normalized operands.

_FLAG_MASK = 0o760140  # view's flags: AROV CRY0 CRY1 FOV FPD FXU NODIV (no trap bits there)
_PCWORD_MASK = W36 & ~(0o010000 << 18)  # USER in a stored PC word (pymdl is always a user)
_FL_EDGE = (
    0,
    1,
    W36,
    0o400000000000,
    0o377777777777,
    2,
    W36 - 1,
    0o200000000000,
    0o177777777777,
    1 << 17,
    (1 << 18) - 1,
    1 << 18,
    0o777777000000,
    0o000000777777,
    0o400000000001,
    0o777777777776,
    1 << 34,
    1 << 27,
    0o201400000000,
    0o577400000000,
)
_SHIFT_EDGE = (
    0,
    1,
    35,
    36,
    37,
    71,
    72,
    73,
    255,
    256,
    257,
    0o777777,
    0o777700,
    0o777600,
    0o777400,
    0o377,
    0o400,
    0o400000,
)

# (name, opcode, kind): kind says what E and the operands mean
#   "mem"   memory operand at 2000 (2001 for doubles), AC in 3 (4)
#   "imm"   immediate E from the edge words' low 18 bits
#   "shift" E is a shift count (from _SHIFT_EDGE), AC 3 (4)
#   "none"  E unused except as a jump target (1010)
_FLAG_OPS = (
    ("MOVN", 0o210, "mem"), ("MOVNI", 0o211, "imm"), ("MOVM", 0o214, "mem"),
    ("IMUL", 0o220, "mem"), ("IMULI", 0o221, "imm"), ("MUL", 0o224, "mem"),
    ("MULI", 0o225, "imm"),
    ("IDIV", 0o230, "mem"), ("IDIVI", 0o231, "imm"), ("DIV", 0o234, "mem"), ("DIVI", 0o235, "imm"),
    ("ASH", 0o240, "shift"), ("ROT", 0o241, "shift"), ("LSH", 0o242, "shift"),
    ("JFFO", 0o243, "none"),
    ("ASHC", 0o244, "shift"), ("ROTC", 0o245, "shift"), ("LSHC", 0o246, "shift"),
    ("EXCH", 0o250, "mem"), ("AOBJP", 0o252, "none"), ("AOBJN", 0o253, "none"),
    ("JFCL", 0o255, "none"), ("PUSHJ", 0o260, "none"), ("PUSH", 0o261, "mem"),
    ("POP", 0o262, "mem"), ("JSR", 0o264, "none"), ("JRA", 0o267, "jra"),
    ("BLT", 0o251, "blt"),
    ("ADJBP", 0o133, "bp"), ("ILDB", 0o134, "bp"), ("LDB", 0o135, "bp"),
    ("IDPB", 0o136, "bp"), ("DPB", 0o137, "bp"),
    ("POPJ", 0o263, "popj"), ("JSP", 0o265, "none"), ("JSA", 0o266, "none"),
    ("ADD", 0o270, "mem"), ("ADDI", 0o271, "imm"), ("ADDM", 0o272, "mem"), ("ADDB", 0o273, "mem"),
    ("SUB", 0o274, "mem"), ("SUBI", 0o275, "imm"), ("SUBM", 0o276, "mem"), ("SUBB", 0o277, "mem"),
    ("AOJ", 0o340, "none"), ("AOJL", 0o341, "none"), ("AOJE", 0o342, "none"),
    ("AOJA", 0o344, "none"),
    ("AOS", 0o350, "mem"), ("AOSG", 0o357, "mem"), ("SOJ", 0o360, "none"), ("SOJA", 0o364, "none"),
    ("SOS", 0o370, "mem"), ("SOSE", 0o372, "mem"),
    ("DADD", 0o114, "mem"), ("DSUB", 0o115, "mem"), ("DMUL", 0o116, "mem"), ("DDIV", 0o117, "mem"),
    ("DMOVN", 0o121, "mem"), ("DMOVNM", 0o125, "mem"),
    ("FIX", 0o122, "mem"), ("FIXR", 0o126, "mem"), ("FLTR", 0o127, "mem"), ("FSC", 0o132, "shift"),
    ("FAD", 0o140, "mem"), ("FADR", 0o144, "mem"), ("FSB", 0o150, "mem"), ("FMP", 0o160, "mem"),
    ("FMPR", 0o164, "mem"), ("FDV", 0o170, "mem"), ("FDVR", 0o174, "mem"),
    ("DFAD", 0o110, "mem"), ("DFMP", 0o112, "mem"), ("DFDV", 0o113, "mem"), ("UFA", 0o130, "mem"),
    ("FADL", 0o141, "mem"), ("FSBL", 0o151, "mem"), ("FMPL", 0o161, "mem"), ("FDVL", 0o171, "mem"),
    ("DFN", 0o131, "mem"),
)  # fmt: skip


def _flag_case(rng, kind):
    """Initial flags, AC/AC+1, operand words, E for one case."""
    init = 0
    for bit in (0o400000, 0o200000, 0o100000, 0o040000, 0o000100, 0o000040):
        if rng.randrange(3) == 0:
            init |= bit

    def pick():
        return rng.choice(_FL_EDGE) if rng.randrange(4) else rng.randrange(1 << 36)

    acs = {3: pick(), 4: pick() & ((1 << 35) - 1) if rng.randrange(2) else pick()}
    mem = {0o2000: pick(), 0o2001: pick()}
    if kind == "mem":
        e = 0o2000
    elif kind == "imm":
        e = pick() & W18
    elif kind == "shift":
        e = rng.choice(_SHIFT_EDGE) if rng.randrange(4) else rng.randrange(1 << 18)
    else:
        e = 0o1010
    if kind == "popj":  # a stack of one whose top is the HALT at 1010
        acs[3] = ((rng.randrange(0o777770, 0o1000000) << 18) | 0o2000) & W36
        mem[0o2000] = 0o1010
        e = 0
    elif kind == "jra":  # left half of AC points at the saved AC word
        acs[3] = (0o2000 << 18) | rng.randrange(1 << 18)
        e = 0o1010
    elif kind == "blt":  # copy 2000-2001 over 2004-2005; E ends the block
        acs[3] = (0o2000 << 18) | 0o2004
        e = 0o2005
    elif kind == "bp":
        # P is kept <= 36: above that, the kn10-kl build (KL10-extend) reads
        # one-word GLOBAL byte pointer formats that a single-section era KL
        # never decodes, and most such cases never reach the HALT -- an
        # oracle answering a different question, not a stricter one.
        pos = rng.choice((0, 1, 6, 7, 17, 18, 34, 35, 36))
        size = rng.choice((0, 1, 6, 7, 8, 9, 17, 18, 35, 36))
        mem[0o2000] = (pos << 30) | (size << 24) | (rng.randrange(2) << 22) | 0o2001
        acs[3] = pick() & (0o77 if rng.randrange(2) else W36)
        e = 0o2000
    return init, acs, mem, e


def run_klh_flags(init, inst, acs, mem, timeout=15):
    words = {**acs, **mem}
    words[0o777] = (init << 18) | 0o1001
    words[0o1000] = 0o254120000777  # JRSTF @777
    words[0o1001] = inst
    words[0o1002] = 0o254200001002
    words[0o1003] = 0o254200001003
    words[0o1010] = 0o254200001010
    words[0o1011] = 0o254200001011  # JSA lands at E+1 after writing E
    lines = ["deposit %o %o" % kv for kv in words.items()] + ["go 1000", "view"]
    lines += ["examine %o" % k for k in list(acs) + list(mem)] + ["quit", ""]
    p = subprocess.run(
        [KLH], input="\n".join(lines), capture_output=True, encoding="latin-1", timeout=timeout
    )
    out = {}
    for m in re.finditer(r"(\d+)/\s+([0-7]+),,([0-7]+)", p.stdout):
        out[int(m.group(1), 8)] = (int(m.group(2), 8) << 18) | int(m.group(3), 8)
    for m in re.finditer(r"^(?:KLH10>\s*)?(\d+)/\s+([0-7]+)\s*$", p.stdout, re.M):
        out.setdefault(int(m.group(1), 8), int(m.group(2), 8))
    pc = re.search(r"Program Halt, PC = ([0-7]+)", p.stdout)
    fl = re.search(r"Flags:\s+([0-7]+)", p.stdout)
    if not pc or not fl:
        return None
    out["pc"] = int(pc.group(1), 8)
    out["flags"] = int(fl.group(1), 8) & _FLAG_MASK
    return out


def run_py_flags(init, inst, acs, mem):
    m = Machine(budget=10)
    m.flags_unpack(init)
    for i, v in acs.items():
        m.ac[i] = v & W36
    for a, v in mem.items():
        m.core[a] = v & W36
    m.core[0o1001] = inst
    m.pc = 0o1001
    try:
        m.step()
    except Exception as ex:
        return {"error": "%s: %s" % (type(ex).__name__, str(ex)[:50])}
    out = {i: m.ac[i] & W36 for i in acs}
    for a in mem:
        out[a] = m.rd(a) & W36
    out["pc"] = m.pc
    out["flags"] = m.flags_pack() & _FLAG_MASK
    return out


def flags_group(n=12, seed=20260828):
    rng = random.Random(seed)
    for name, op, kind in _FLAG_OPS:
        d = hangs = 0
        first = None
        for _ in range(n):
            init, acs, mem, e = _flag_case(rng, kind)
            inst = (op << 27) | (3 << 23) | e
            try:
                a = run_klh_flags(init, inst, acs, mem)
            except subprocess.TimeoutExpired:
                hangs += 1
                continue
            if a is None:
                hangs += 1
                continue
            p = run_py_flags(init, inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            if op in (0o260, 0o264, 0o265, 0o266):  # a PC word is stored somewhere
                for k in a:
                    if k not in ("pc", "flags"):
                        a[k] &= _PCWORD_MASK
                        if k in p:
                            p[k] &= _PCWORD_MASK
            bad = [k for k in a if a[k] != p.get(k)]
            if bad:
                d += 1
                k = bad[0]
                first = first or (
                    str(k),
                    "%o" % a[k],
                    "%o" % p.get(k, -1),
                    "init=%o ac3=%o ac4=%o m=%o,%o e=%o"
                    % (init, acs[3], acs[4], mem[0o2000], mem[0o2001], e),
                )
        print(
            "  %-6s(%03o) %3d/%d differ (%d hangs)%s"
            % (name, op, d, n - hangs, hangs, "   %s" % (first,) if first else ""),
            flush=True,
        )


# -- The same flags differential for the KA10 model --------------------------
#
# cpu_ka runs the 1971-77 fbins and had never seen a flags comparison either.
# kx10's KA build has no reliable console HALT, so each case converges on a
# SPIN (JRST .): 1000 JRSTF @777 preloads the flags, 1001 is the instruction,
# 1002 MOVEI 17,1 marks fall-through, 1003 JSP 5,1004 stores the flags
# ARCHITECTURALLY (no console flag calibration needed), 1004 spins; a jump
# lands at 1010 JSP 6,1011 / 1011 spin.  `step 8` then `e pc` reads where it
# converged.  The JSP words are compared with only USER masked: the KA has NO
# trap flags, so a TRP1/TRP2 bit leaking from the KL model shows up here.

# RESULTS (2026-08-28): 60 of 66 rows fully clean at 12 edge-heavy cases
# each; what the sweep found is written at each site in pdp10.py (JRSTF's
# address-chain flags -- a defect on BOTH models -- the KA multiply mill,
# the full-word stack step, BLT's untouched accumulator, IBP for every AC
# field, sign-plus-magnitude shifts, FDV toward zero, DFN's surgery, no
# trap bits in a KA PC word).  THE REMAINING ROWS ARE THE FP FAMILIES ON
# UNNORMALIZED OPERANDS -- FADL/FSBL/FMPL and the FDV family show a few per
# dozen there, where the software-format paths (apsim lineage) disagree
# with pdp10-ka and no document has spoken; with normalized operands every
# FP row is clean (0/168-shaped passes, same doctrine as the KL side).
# ORACLE CAVEATS, each bought: the sim seeds a time-flavoured value into
# AC0 at startup (deposit over it); its uint64 shifts wrap and the ASH
# overflow test breaks from count 28 (domain capped at 27); its ASH and
# ROT decode a negative count with a zero low byte differently from each
# other (excluded as self-inconsistent).

KA = os.environ.get("PDP10_KA", os.path.expanduser("~/its/tools/simh/BIN/pdp10-ka"))

_KA_FLAG_OPS = (
    ("MOVN", 0o210, "mem"), ("MOVNI", 0o211, "imm"), ("MOVM", 0o214, "mem"),
    ("MOVMI", 0o215, "imm"),
    ("IMUL", 0o220, "mem"), ("IMULI", 0o221, "imm"), ("MUL", 0o224, "mem"), ("MULI", 0o225, "imm"),
    ("IDIV", 0o230, "mem"), ("IDIVI", 0o231, "imm"), ("DIV", 0o234, "mem"), ("DIVI", 0o235, "imm"),
    ("ASH", 0o240, "shift"), ("ROT", 0o241, "shift"), ("LSH", 0o242, "shift"),
    ("ASHC", 0o244, "shift"), ("ROTC", 0o245, "shift"), ("LSHC", 0o246, "shift"),
    ("EXCH", 0o250, "mem"), ("BLT", 0o251, "blt"), ("AOBJP", 0o252, "none"),
    ("AOBJN", 0o253, "none"),
    ("JFCL", 0o255, "none"), ("PUSHJ", 0o260, "none"), ("PUSH", 0o261, "mem"),
    ("POP", 0o262, "popj"),
    ("POPJ", 0o263, "popj"), ("JSR", 0o264, "none"), ("JSP", 0o265, "none"), ("JSA", 0o266, "none"),
    ("JRA", 0o267, "jra"),
    ("ADD", 0o270, "mem"), ("ADDI", 0o271, "imm"), ("ADDM", 0o272, "mem"), ("ADDB", 0o273, "mem"),
    ("SUB", 0o274, "mem"), ("SUBI", 0o275, "imm"), ("SUBM", 0o276, "mem"), ("SUBB", 0o277, "mem"),
    ("AOJ", 0o340, "none"), ("AOJL", 0o341, "none"), ("AOJA", 0o344, "none"),
    ("AOS", 0o350, "mem"), ("AOSG", 0o357, "mem"), ("SOJ", 0o360, "none"), ("SOS", 0o370, "mem"),
    ("IBP", 0o133, "bp"), ("ILDB", 0o134, "bp"), ("LDB", 0o135, "bp"),
    ("IDPB", 0o136, "bp"), ("DPB", 0o137, "bp"),
    ("UFA", 0o130, "mem"), ("DFN", 0o131, "mem"), ("FSC", 0o132, "shift"),
    ("FAD", 0o140, "mem"), ("FADL", 0o141, "mem"), ("FADR", 0o144, "mem"),
    ("FSB", 0o150, "mem"), ("FSBL", 0o151, "mem"), ("FSBR", 0o154, "mem"),
    ("FMP", 0o160, "mem"), ("FMPL", 0o161, "mem"), ("FMPR", 0o164, "mem"),
    ("FDV", 0o170, "mem"), ("FDVL", 0o171, "mem"), ("FDVR", 0o174, "mem"),
)  # fmt: skip

_KA_PROG = {
    0o1000: 0o254120000777,  # JRSTF @777
    0o1002: (0o201 << 27) | (0o17 << 23) | 1,  # MOVEI 17,1
    0o1003: (0o265 << 27) | (5 << 23) | 0o1004,  # JSP 5,1004
    0o1004: 0o254000001004,  # spin
    0o1010: (0o265 << 27) | (6 << 23) | 0o1011,  # jump target: JSP 6,1011
    0o1011: 0o254000001011,  # spin
}
_KA_USER = 0o010000 << 18


def run_ka_flags(init, inst, acs, mem, timeout=8):
    words = {0: 0, **acs, **mem, **_KA_PROG}  # AC0 seeded: the sim's init
    # leaves a time-flavoured value there, but a console deposit survives
    words[0o777] = (init << 18) | 0o1001
    words[0o1001] = inst
    lines = ["d %o %o" % kv for kv in words.items()]
    lines += ["d pc 1000", "step 8"]
    lines += ["e %o" % k for k in list(range(16)) + list(mem)] + ["e pc", "q"]
    p = subprocess.run(
        [KA], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=timeout
    )
    out = {}
    for ln in p.stdout.splitlines():
        ln = ln.replace("sim> ", "").strip()
        k, _, v = ln.partition(":")
        k = k.strip().lower()
        try:
            v = int(v.strip().split()[0], 8)
        except (ValueError, IndexError):
            continue
        if k == "pc":
            out["pc"] = v
        else:
            try:
                out[int(k, 8)] = v
            except ValueError:
                pass
    if out.get("pc") not in (0o1004, 0o1011):
        return None  # never converged: count, do not score
    for a in (5, 6):
        if a in out:
            out[a] &= ~_KA_USER & W36
    return out


def run_py_ka_flags(init, inst, acs, mem):
    m = Machine(budget=40)
    m.cpu_ka = True
    m.flags_unpack(init)
    for i, v in acs.items():
        m.ac[i] = v & W36
    for a, v in {**mem, **_KA_PROG, 0o777: (init << 18) | 0o1001, 0o1001: inst}.items():
        m.core[a] = v & W36
    m.pc = 0o1000
    try:
        for _ in range(8):
            m.step()
    except Exception as ex:
        return {"error": "%s: %s" % (type(ex).__name__, str(ex)[:50])}
    out = {i: m.ac[i] & W36 for i in range(16)}
    for a in mem:
        out[a] = m.rd(a) & W36
    out["pc"] = m.pc
    for a in (5, 6):
        out[a] &= ~_KA_USER & W36
    return out


def ka_flags_group(n=12, seed=20260828):
    rng = random.Random(seed)
    for name, op, kind in _KA_FLAG_OPS:
        d = hangs = 0
        first = None
        for _ in range(n):
            init, acs, mem, e = _flag_case(rng, kind)
            init &= 0o740140  # KA flags only: no FPD to preload
            if kind == "shift":
                # pdp10-ka is only an oracle for |count| < 28: its uint64
                # shifts wrap (ASH by 65 answers a shift by 1) and its ASH
                # overflow TEST overflows from count 28; and a negative
                # count with a zero low byte is decoded 0 by its ASH and
                # 256 by its ROT -- self-inconsistent, so excluded.  KLH10
                # covers the KL over the whole range.
                low = e & 0o377
                mag = ((256 - low) & 0o377) if e & 0o400000 else low
                if mag >= 28 or (mag == 0 and e & 0o400000):
                    mag = (mag % 27) + 1
                    e = (0o400000 | ((256 - mag) & 0o377)) if e & 0o400000 else mag
            inst = (op << 27) | (3 << 23) | e
            try:
                a = run_ka_flags(init, inst, acs, mem)
            except subprocess.TimeoutExpired:
                hangs += 1
                continue
            if a is None:
                hangs += 1
                continue
            p = run_py_ka_flags(init, inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            if op in (0o260, 0o264, 0o265, 0o266):  # a PC word lands somewhere
                for k in a:
                    if k not in ("pc",):
                        a[k] &= _PCWORD_MASK
                        if k in p:
                            p[k] &= _PCWORD_MASK
            bad = [k for k in a if a[k] != p.get(k)]
            if bad:
                d += 1
                k = bad[0]
                first = first or (
                    str(k),
                    "%o" % a[k],
                    "%o" % p.get(k, -1),
                    "init=%o ac3=%o ac4=%o m=%o,%o e=%o"
                    % (init, acs[3], acs[4], mem[0o2000], mem[0o2001], e),
                )
        print(
            "  %-6s(%03o) %3d/%d differ (%d hangs)%s"
            % (name, op, d, n - hangs, hangs, "   %s" % (first,) if first else ""),
            flush=True,
        )


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    print("D group (0110-0113) against pdp10-kl:")
    d_group(n)
    print("single floating point (0140-0177, long forms excluded):")
    single_fp(n)
    print("long forms on the KL model:")
    long_forms(n)
    if os.path.exists(KLH):
        print("G format against KLH10:")
        g_group(n)
        print("EXTEND string ops against KLH10:")
        extend_group(n)
        print("program flags against KLH10:")
        flags_group(n)
    print("EXTEND string ops against pdp10-kl (the second oracle):")
    extend_group_kl(n)
    if os.path.exists(KA):
        print("KA10 program flags against pdp10-ka:")
        ka_flags_group(n)
    else:
        print("G format: KLH10 not built (set KLH10_KL); skipped")
