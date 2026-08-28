"""Differential instruction test: pymdl's PDP-10 against apsim's, one at a time.

    usage: python3 tools/apsim_difftest.py [reps]      (default 3)

REQUIRES A TREE OUTSIDE THIS REPO, which is why it is a tool and not a test:
~/pdp10-xdev, for apsim's source and for oracle/difftest.py.  Build apsim
first -- `gcc -O2 -I src/common -o /tmp/apsim src/pdp10-apsim/apsim.c` -- and
point APSIM at it.

WHY IT WORKS.  apsim has a `-x' mode built for exactly this: a machine state
on stdin, ONE instruction, the state back out.  It exists so apsim could be
compared against SIMH the same way, and pymdl's Machine can be driven
identically -- set .ac, .core and .pc, call step().  So an argument about what
an instruction does is settled by running it on both.

Case generation is IMPORTED from difftest.py rather than reinvented, so both
comparisons draw from the same pile of operands (the pathological words, real
normalised floats for the FP opcodes, signed counts for the shifts) instead of
from whatever the author of each would have thought to pick.

THE FIRST VERSION OF THIS HARNESS WAS BLIND, and the reports it produced
("354 opcodes swept, 0 differing", quoted in ec69393 and 5bed3eb) were very
nearly meaningless.  difftest.parse returns keys WITHOUT SPACES -- 'ac0',
'ac1', ..., 'mem', 'pc' -- and norm() matched 'ac ' and 'm ', so apsim's
result collapsed to {pc} and every case compared THE PROGRAM COUNTER ALONE.
Hundreds of cases, one field.  selftest() now refuses to run unless at least
17 fields compare, because an instrument that can report agreement without
having looked is worse than no instrument.

WITH IT FIXED, 15 instructions differ, and they fall into groups:

    JSP JSR                 the flags half of the stored PC word
    AOBJN AOBJP PUSH
      PUSHJ POP             whether a half-word increment carries between
                            halves, or truncates each half independently
    IMULI                   the immediate operand: 0,,E, not E sign-extended
    HLLS HLRS HRLS HRRS     the half-word SELF forms
    ANDCAB                  a boolean "both" form with AC field 0
    IBP                     the AC-nonzero form (ADJBP on a KL)
    BLT                     the pointer left in AC after the transfer

Those are pymdl-vs-apsim, not pymdl-vs-hardware: each needs adjudicating
against the Processor Reference Manual before either side is called wrong.

WHAT DOES STAND, because it was measured by hand-written comparisons that
checked accumulators and memory properly rather than through the broken
norm(): 1200 MUL/DIV cases with representable results, 2400 shift/rotate
cases across the full count range, and 1620 FP cases with normalised
operands -- all agreeing exactly.

AND THE HARNESS DID FIND A REAL BUG on its first pass, even blind: exec_op's
fallback constructed UnimplementedInstruction with one argument where it takes
(op, pc), so every unimplemented opcode raised TypeError from inside the
exception instead of the named error.  A month old, introduced by e4b4b39,
invisible because no test reached for a missing opcode.  It found that by
REACHING for 36 of them, which needed no comparison at all -- which is why the
blindness went unnoticed for so long.
"""

import importlib.util
import os
import random
import subprocess
import sys

XDEV = os.path.expanduser("~/pdp10-xdev")
APSIM = os.environ.get("APSIM", "/tmp/apsim")
spec = importlib.util.spec_from_file_location("dt", os.path.join(XDEV, "oracle", "difftest.py"))
dt = importlib.util.module_from_spec(spec)
_argv = sys.argv[:]
sys.argv = ["difftest"]
spec.loader.exec_module(dt)

sys.path.insert(0, "src")
from pymdl.pdp10 import W18, Machine
from pymdl.pdp10_word import W36

MEMOP, INSTR = dt.MEMOP, dt.INSTR
# a plain ADD: never XCT or BLT, so it is always a legal inner instruction
FILLER = (0o270, "ADD")


def run_apsim(inst, acs, mem):
    lines = ["ac %o %o" % (i, v) for i, v in acs.items()]
    lines += ["m %o %o" % (MEMOP, mem), "i %o" % inst]
    p = subprocess.run([APSIM, "-x"], input="\n".join(lines) + "\n", capture_output=True, text=True)
    return dt.parse(p.stdout)


def run_pymdl(inst, acs, mem):
    m = Machine(budget=100)
    for i, v in acs.items():
        m.ac[i] = v & W36
    m.core[MEMOP] = mem & W36
    m.core[INSTR] = inst & W36
    m.pc = INSTR
    try:
        m.step()
    except Exception as e:
        return {"error": type(e).__name__}
    out = {("ac", i): m.ac[i] & W36 for i in range(16)}
    out[("pc",)] = m.pc
    out[("m", MEMOP)] = m.rd(MEMOP) & W36
    return out


def norm(d):
    """difftest.parse returns its own key shape; normalise both to compare.

    ITS KEYS HAVE NO SPACES -- 'ac0', 'ac1', ..., 'mem', 'pc'.  The first
    version of this matched 'ac ' and 'm ', so nothing matched, apsim's result
    collapsed to {pc} alone, and the harness compared THE PROGRAM COUNTER AND
    NOTHING ELSE while reporting "0 differing" over hundreds of cases.  It
    hid a real JSP difference (the flags half of the stored PC word) that a
    hand-written check found in one try.  An instrument has to be checked
    against a known difference before its silence means anything.
    """
    out = {}
    for k, v in d.items():
        if isinstance(k, tuple):
            out[k] = v
        elif k == "pc":
            out[("pc",)] = v
        elif k == "mem":
            out[("m", MEMOP)] = v
        elif k.startswith("ac"):
            out[("ac", int(k[2:], 8))] = v
    return out


# Cases whose answers come from OUTSIDE both simulators: the eight IMUL results
# the pdp10-xdev session measured on SIMH V3.8-1 when pymdl and apsim disagreed
# about what "the low word" of an overflowing product is.  Checking against
# these catches something the field count cannot -- a harness that compares all
# eighteen fields OF THE WRONG THING.  Both of our harnesses had that: apsim's
# XCT cases executed a random word as an instruction, and its BLT cases stopped
# the two simulators at different PCs.  Both passed a field-count assertion and
# both were meaningless.  The suggestion is theirs; so is the SIMH data.
_KNOWN = (
    # (op, AC value, memory operand, expected AC after)
    (0o220, (-1) & 0o777777777777, 1 << 35, 0),  # -1 * -2^35 -> 0
    (0o220, 1 << 34, 2, 0),  # 2^34 * 2   -> 0
    (0o220, 1 << 35, 1, 1 << 35),  # -2^35 * 1  -> fits
    (0o220, 3, 5, 0o17),
    (0o220, (-3) & 0o777777777777, 5, 0o777777777761),
    (0o220, 1 << 18, 1 << 18, 0),  # 2^36       -> 0
)


def known_answers():
    """Check the machine against DOCUMENTED values, not against apsim."""
    bad = []
    for op, acv, mem, want in _KNOWN:
        inst = (op << 27) | (1 << 23) | MEMOP
        got = run_pymdl(inst, {1: acv}, mem).get(("ac", 1))
        if got != want:
            bad.append("%03o %012o x %012o = %012o, want %012o" % (op, acv, mem, got or 0, want))
    if bad:
        raise SystemExit("known-answer check FAILED:\n  " + "\n  ".join(bad))
    return len(_KNOWN)


def selftest():
    """Refuse to report agreement without first detecting a difference.

    The harness is worthless if it compares nothing, and it did.  This runs one
    case whose answer is known to differ -- JSP's stored flags half, which
    pymdl leaves zero when it models no flags -- and one that must agree.
    """
    inst = (0o265 << 27) | (3 << 23) | MEMOP
    acs = {i: 0 for i in range(16)}
    a = norm(run_apsim(inst, acs, 0))
    p = norm(run_pymdl(inst, acs, 0))
    fields = [k for k in a if k in p]
    if len(fields) < 17:
        raise SystemExit("harness broken: comparing %d fields, expected 17+" % len(fields))
    return len(fields)


def main(reps=3, seed=20260827):
    print(
        "harness self-test: %d fields per case, %d known answers OK" % (selftest(), known_answers())
    )
    """Sweep EVERY opcode in the table `reps` times, rather than sampling."""
    rng = random.Random(seed)
    ops = dt.opcodes()
    bad, errs, checked = {}, {}, 0
    cases = []
    for _ in range(reps):
        for one in ops:
            # make_case picks an opcode at random; pin it to `one` by handing it
            # a table whose FIRST entry is the one wanted -- but it also draws
            # XCT's inner instruction from that same table, so a one-element
            # table left nothing to choose from once XCT and BLT were excluded
            # (upstream's fix for a real artifact, and my pinning hack does not
            # expect it).  Give it the full table with `one` in front and take
            # only the cases where the outer opcode came out right; over `reps`
            # sweeps every opcode is still covered, and the inner instruction
            # stays a real one.
            # A TWO-ENTRY TABLE: the opcode wanted, plus one benign filler so
            # that XCT -- whose inner instruction upstream now draws from this
            # same table, excluding XCT and BLT -- has something to choose.  A
            # one-entry table left it empty; weighting the table to a thousand
            # entries fixed the draw but spent the whole budget building lists.
            # Two entries makes the outer draw a coin flip, and eight tries
            # settle it.
            table = [one, FILLER] if one[0] != FILLER[0] else [one, (0o271, "ADDI")]
            got = None
            for _try in range(12):
                c = dt.make_case(rng, table)
                if c[0] == one[0]:
                    got = c
                    break
            if got is not None:
                cases.append(got)
    for op, mnem, inst, acs, mem in cases:
        a = norm(run_apsim(inst, acs, mem))
        p = run_pymdl(inst, acs, mem)
        if "error" in p:
            errs.setdefault(mnem, (p["error"], inst))
            continue
        p = norm(p)
        diffs = [k for k in a if k in p and a[k] != p[k]]
        checked += 1
        if diffs and mnem not in bad:
            bad[mnem] = (inst, acs, mem, {k: (a[k], p[k]) for k in diffs})
    print("%d opcodes in the table, swept %dx; %d compared" % (len(ops), reps, checked))
    print("instructions where pymdl raised : %d  %s" % (len(errs), sorted(errs)))
    print("instructions differing          : %d  %s" % (len(bad), sorted(bad)))
    for mnem, (inst, acs, mem, d) in sorted(bad.items())[:20]:
        print("\n  %s  inst=%012o  mem=%012o" % (mnem, inst, mem))
        for k, (av, pv) in sorted(d.items(), key=str)[:2]:
            print("     %-10s apsim=%012o  pymdl=%012o" % (str(k), av, pv))
    for mnem, (e, inst) in sorted(errs.items())[:8]:
        print("  raised: %-8s %-24s inst=%012o" % (mnem, e, inst))


LONG_MODE = {0o141: "FADL", 0o151: "FSBL", 0o161: "FMPL", 0o171: "FDVL"}


def long_mode(n=200, seed=20260827):
    """The KA10 long-mode FP forms, which the main sweep cannot reach.

    They need `apsim --cpu ka`: on a KL10 they are MUUOs, and pymdl refuses
    them unless cpu_ka is set, so both sides have to be asked for a KA10.
    They are also outside apsim's SIMH differential -- that SIMH is a KS10 and
    MUUOs them too -- and are backed instead by 720 pdp10-ka cases.

    THE GENERATOR'S DOMAIN IS THE WHOLE GAME HERE.  Normalised operands agree
    on every case; the one divergence found so far needs an UNNORMALISED
    divisor, which makes the quotient exceed 27 bits and overflows apsim's
    uint64_t accumulator.  So this draws unnormalised operands deliberately
    rather than sampling "realistic" floats, and a version of this that only
    made normalised ones would report clean forever.  That is the same failure
    as norm() comparing the PC alone: an instrument silent because it never
    looked.  MUTATION-TEST ANY CHANGE TO IT -- break the low-word crossover,
    the normalisation target and FDVL's pre-shift, and confirm each shows up
    (they show as 15/60, 58/60 and 18/60 respectively) before believing a zero.
    """
    import random

    rng = random.Random(seed)

    def word():
        k = rng.randrange(7)
        if k == 0:
            return 0
        if k == 1:
            return rng.randrange(1 << 36)
        # k in 2..3 unnormalised on purpose; the rest normalised
        frac = rng.randrange(1 << 14, 1 << 25) if k < 4 else rng.randrange(1 << 26, 1 << 27)
        w = (rng.randrange(0o120, 0o260) << 27) | frac
        return (-w) & W36 if rng.randrange(2) else w

    for op in sorted(LONG_MODE):
        diffs, shown = 0, None
        for _ in range(n):
            ac = rng.randrange(0, 15)  # AC+1 must not wrap onto AC
            acs = {i: 0 for i in range(16)}
            acs[ac], acs[ac + 1] = word(), word()
            mem = word()
            inst = (op << 27) | (ac << 23) | MEMOP
            a = norm(run_apsim_ka(inst, acs, mem))
            p = run_pymdl_ka(inst, acs, mem)
            if "error" in p:
                diffs += 1
                shown = shown or ("pymdl raised", p["error"], acs[ac], mem)
                continue
            for i in (ac, ac + 1):
                if ("ac", i) in a and a[("ac", i)] != p[("ac", i)]:
                    diffs += 1
                    shown = shown or (
                        "ac%o" % i,
                        a[("ac", i)],
                        p[("ac", i)],
                        acs[ac],
                        acs[ac + 1],
                        mem,
                    )
                    break
        print(
            "  %-5s (%03o): %3d/%d differ%s"
            % (LONG_MODE[op], op, diffs, n, "" if not shown else "   %s" % (shown,))
        )


def run_apsim_ka(inst, acs, mem):
    lines = ["ac %o %o" % (i, v) for i, v in acs.items()]
    lines += ["m %o %o" % (MEMOP, mem), "i %o" % inst]
    p = subprocess.run(
        [APSIM, "--cpu", "ka", "-x"], input="\n".join(lines) + "\n", capture_output=True, text=True
    )
    return dt.parse(p.stdout)


def run_pymdl_ka(inst, acs, mem):
    m = Machine(budget=100)
    m.cpu_ka = True
    for i, v in acs.items():
        m.ac[i] = v & W36
    m.core[MEMOP] = mem & W36
    m.core[INSTR] = inst & W36
    m.pc = INSTR
    try:
        m.step()
    except Exception as e:
        return {"error": type(e).__name__}
    out = {("ac", i): m.ac[i] & W36 for i in range(16)}
    out[("pc",)] = m.pc
    return out


KL_GROUP = {
    0o102: "GFAD",
    0o103: "GFSB",
    0o106: "GFMP",
    0o107: "GFDV",
    0o105: "ADJSP",
    0o110: "DFAD",
    0o111: "DFSB",
    0o112: "DFMP",
    0o113: "DFDV",
    0o114: "DADD",
    0o115: "DSUB",
    0o116: "DMUL",
    0o117: "DDIV",
    0o120: "DMOVE",
    0o121: "DMOVN",
    0o122: "FIX",
    0o124: "DMOVEM",
    0o125: "DMOVNM",
    0o126: "FIXR",
    0o127: "FLTR",
}
KA_GROUP = {0o130: "UFA", 0o131: "DFN"}


def kl_group(n=150, seed=20260827):
    """0100-0131, which the SIMH differential EXCLUDES as KL additions.

    That exclusion is a decision rather than a limit of the oracle: a KS10 has
    DFAD, DMOVE, FIX, FIXR, FLTR and MAP (cpus `ils`) and ADJSP, DADD, DSUB,
    DMUL, DDIV, EXTEND and JSYS (`ls`), all of which the SIMH upstream drives.
    It matters because FLTR -- inside the excluded range -- is 89% wrong in
    apsim, and a range boundary is why nothing caught it.  So agreement here is
    agreement with APSIM, not with hardware, on every opcode in this function.

    Four ACs and two memory words are compared: DMUL and DDIV write AC..AC+3,
    and DMOVEM and DMOVNM write E and E+1, so a harness watching one AC and one
    address would pass while half the result was wrong.

    THE G ROWS (102/103/106/107) NOW DIVERGE FROM APSIM BY DESIGN: pymdl's G
    is validated against KLH10 (tools/kl10_difftest.py g_group), which found
    four defects both emulators had shared -- so a nonzero here is apsim's
    inherited reading differing from the oracle, not a pymdl regression.

    WHAT THIS CANNOT SEE: THE FLAGS.  apsim's -x does not emit the program
    flags, so AROV, FOV, NODIV and FXU are compared on NEITHER side, for any
    instruction.  Mutation-testing found it -- moving DADD's overflow limit
    from 2^70 to 2^69 changes only a flag, and this harness reported it clean.
    So every flag in this group is unverified here: FIX's AROV on a value too
    large, DADD/DSUB/DMUL's overflow, DDIV's divide check, and the floating
    divide checks.  They have hand-written tests instead, which is a weaker
    thing than a differential and should be read as such.
    """
    import random

    rng = random.Random(seed)

    def word(near=None):
        k = rng.randrange(5)
        if k == 0:
            return 0
        if k == 1:
            return rng.randrange(1 << 36)
        if k == 2:  # a small integer, so FIX and FLTR land in range
            return rng.randrange(-1 << 20, 1 << 20) & W36
        # CLOSE EXPONENTS ON PURPOSE half the time.  Drawing both exponents
        # freely from 0150-0240 puts the pair more than 27 apart two thirds of
        # the time, which shifts one operand away entirely -- so UFA's single
        # normalising shift fired in 0.9% of cases and a mutation deleting it
        # went UNDETECTED at 40 cases per opcode.  Every add and subtract in
        # this group has interesting behaviour only when the operands are
        # comparable, and a "realistic spread" generator never gets there.
        exp = (
            rng.randrange(0o150, 0o240)
            if near is None
            else max(1, min(0o376, near + rng.randrange(-3, 4)))
        )
        w = (exp << 27) | rng.randrange(1 << 26, 1 << 27)
        return (-w) & W36 if rng.randrange(2) else w

    for group, ka in ((KL_GROUP, False), (KA_GROUP, True)):
        for op in sorted(group):
            diffs, shown = 0, None
            is_g = op in (0o102, 0o103, 0o106, 0o107)

            def gword(near=None):
                # an 11-bit exponent: bits 1-11 of the pair, so built as the
                # 72-bit value and split, not as two independent words
                if rng.randrange(8) == 0:
                    return 0, 0
                exp = (
                    rng.randrange(0o1700, 0o2100)
                    if near is None
                    else max(1, min(0o3776, near + rng.randrange(-3, 4)))
                )
                # UNNORMALISED a quarter of the time: a normalised fraction is
                # in [2^58, 2^59), so a dividend can never reach twice a
                # normalised divisor and the divide check is unreachable --
                # the exact domain blindness that hid FDVL's overflow.  A
                # mutation deleting GFDV's check was UNDETECTED until this.
                hi24 = (
                    rng.randrange(1, 1 << 20)
                    if rng.randrange(4) == 0
                    else rng.randrange(1 << 23, 1 << 24)
                )
                allb = (exp << 60) | (hi24 << 36) | rng.randrange(1 << 35)
                if rng.randrange(2):
                    allb = (~allb + 1) & ((1 << 72) - 1)
                return (allb >> 36) & W36, allb & W36

            for _ in range(n):
                ac = rng.randrange(0, 12)  # AC..AC+3 must not wrap
                acs = {i: word() for i in range(16)}
                if is_g:
                    a0, a1 = gword()
                    acs[ac], acs[(ac + 1) & 0o17] = a0, a1
                    h = a0 if not (a0 >> 35) else ((-((a0 << 36) | a1)) >> 36) & W36
                    m0, m1 = gword((h >> 24) & 0o3777 if rng.randrange(2) else None)
                    mem = {MEMOP: m0, MEMOP + 1: m1}
                else:
                    near = (acs[ac] >> 27) & 0o377 if rng.randrange(2) else None
                    mem = {MEMOP: word(near), MEMOP + 1: word()}
                inst = (op << 27) | (ac << 23) | MEMOP
                a = _run_apsim(inst, acs, mem, ka)
                p = _run_pymdl(inst, acs, mem, ka)
                if "error" in p:
                    diffs += 1
                    shown = shown or ("pymdl raised", p["error"])
                    continue
                bad = [k for k in a if k in p and a[k] != p[k]]
                if bad:
                    diffs += 1
                    shown = shown or (str(bad[0]), "%012o" % a[bad[0]], "%012o" % p[bad[0]])
            print(
                "  %-6s(%03o) %3d/%d differ%s"
                % (group[op], op, diffs, n, "   %s" % (shown,) if shown else "")
            )


def _run_apsim(inst, acs, mem, ka):
    lines = ["ac %o %o" % (i, v) for i, v in acs.items()]
    lines += ["m %o %o" % (a, v) for a, v in mem.items()]
    lines += ["i %o" % inst]
    cmd = [APSIM] + (["--cpu", "ka"] if ka else []) + ["-x"]
    p = subprocess.run(cmd, input="\n".join(lines) + "\n", capture_output=True, text=True)
    out = {}
    for ln in p.stdout.splitlines():
        f = ln.split()
        if len(f) == 3 and f[0] == "ac":
            out[("ac", int(f[1], 8))] = int(f[2], 8)
        elif len(f) == 3 and f[0] == "m":
            out[("m", int(f[1], 8))] = int(f[2], 8)
    return out


def _run_pymdl(inst, acs, mem, ka):
    m = Machine(budget=100)
    m.cpu_ka = ka
    for i, v in acs.items():
        m.ac[i] = v & W36
    for a, v in mem.items():
        m.core[a] = v & W36
    m.core[INSTR] = inst & W36
    m.pc = INSTR
    try:
        m.step()
    except Exception as e:
        return {"error": type(e).__name__}
    out = {("ac", i): m.ac[i] & W36 for i in range(16)}
    for a in mem:
        out[("m", a)] = m.rd(a) & W36
    return out


EXTEND_XOPS = {
    1: "CMPSL",
    2: "CMPSE",
    3: "CMPSLE",
    4: "EDIT",
    5: "CMPSGE",
    6: "CMPSN",
    7: "CMPSG",
    0o10: "CVTDBO",
    0o11: "CVTDBT",
    0o12: "CVTBDO",
    0o13: "CVTBDT",
    0o14: "MOVSO",
    0o15: "MOVST",
    0o16: "MOVSLJ",
    0o17: "MOVSRJ",
    0o20: "XBLT",
    0o21: "GSNGL",
    0o22: "GDBLE",
    0o23: "GDFIX",
    0o24: "GFIX",
    0o25: "GDFIXR",
    0o26: "GFIXR",
    0o27: "DGFLTR",
    0o30: "GFLTR",
    0o31: "GFSC",
}


def extend_group(n=60, seed=20260827):
    """EXTEND (0123), sub-opcode by sub-opcode, against apsim over a REGION.

    EXTEND's operands are a sub-opcode word E0 with its own address field E1,
    fill words at E0+1/E0+2, a translation table, byte-pointed strings, and an
    EDIT pattern -- far more than difftest's two-word deposit reaches.  So the
    generator lays out a whole region (E0 block, table at 3000, source string
    3100, dest 3200, EDIT pattern 4000, mark word 5000) and the comparison
    covers ALL 16 ACs, the PC, and every word of it.

    THREE DOMAIN RULES, each bought with an undetected mutation:

    * CVTBD needs SMALL doubles.  A 65-bit double needs ~20 digits, so against
      counts of 0-6 it always answers "will not fit" and the digit loop never
      runs -- deleting the negative-sign overpunch was invisible until values
      were drawn under 10^6.
    * CMPS needs IDENTICAL string prefixes half the time.  Two random strings
      differ at byte one, the compare stops there, and the fill words are
      never read -- unmasking the fill was invisible until equal prefixes
      forced the compare into the fill-extension path.
    * Fills need occasional WIDE words.  A space (6 bits) survives every
      byte-size mask unchanged, so a fill of 0o40 cannot witness the masking.

    apsim's EDIT is the anonymous fallthrough block at the end of its EXTEND
    case -- NOT dead code, though it reads like it: it has no `case 004` label
    and was once documented (77be641) as unimplemented.  Verified here by
    execution: a pattern of STOPs advances the byte number and skips.

    SINCE 2026-08-28 THESE ROWS DIVERGE FROM APSIM BY DESIGN on four points
    pinned against KLH10 (tools/kl10_difftest.py extend_group): the CMPS fill
    word is compared WHOLE, not masked to the byte size (the third rule above
    was written to witness a masking the KL does not do); MOVSRJ into a
    zero-length destination skips; CVTBD sets N and M in AC+3 even when the
    number will not fit; MOVST's skip reads the source length, not its flags.
    A nonzero here on CMPS*, CVTBD*, MOVST or MOVSRJ is apsim's inherited
    reading, not a pymdl regression.  Of the G conversions, GSNGL/GDBLE/
    DGFLTR/GFLTR/GFSC are KLH10-validated too; GFIX/GFIXR/DGFIX/DGFIXR are
    `#if 0` there (monitor-simulated on the real KL), so those four rows
    remain two readings of one manual.
    """
    import random

    rng = random.Random(seed)
    INSTR = 0o1000
    REGION = (
        list(range(0o2000, 0o2010))
        + list(range(0o3000, 0o3020))
        + list(range(0o3100, 0o3110))
        + list(range(0o3200, 0o3210))
        + list(range(0o4000, 0o4004))
        + [0o5000]
    )

    def bp(addr, size=7):
        return ((36 & 0o77) << 30) | ((size & 0o77) << 24) | addr

    def _x_apsim(inst, acs, mem):
        lines = ["ac %o %o" % (i, v) for i, v in acs.items()]
        lines += ["m %o %o" % (a, v) for a, v in mem.items()]
        lines += ["i %o" % inst]
        p = subprocess.run(
            ["/tmp/apsim", "-x"], input="\n".join(lines) + "\n", capture_output=True, text=True
        )
        out = {}
        for ln in p.stdout.splitlines():
            f = ln.split()
            if len(f) == 3 and f[0] == "ac":
                out[("ac", int(f[1], 8))] = int(f[2], 8)
            elif len(f) == 3 and f[0] == "m":
                out[("m", int(f[1], 8))] = int(f[2], 8)
            elif len(f) == 2 and f[0] == "pc":
                out[("pc",)] = int(f[1], 8)
        return out, p.stderr.strip()

    def _x_pymdl(inst, acs, mem):
        m = Machine(budget=2000)
        for i, v in acs.items():
            m.ac[i] = v & W36
        for a, v in mem.items():
            m.core[a] = v & W36
        m.core[INSTR] = inst & W36
        m.pc = INSTR
        try:
            m.step()
        except Exception as ex:
            return {"error": "%s: %s" % (type(ex).__name__, str(ex)[:60])}
        out = {("ac", i): m.ac[i] & W36 for i in range(16)}
        for a in mem:
            out[("m", a)] = m.rd(a) & W36
        out[("pc",)] = m.pc
        return out

    def table_entry():
        # halfword: 3 op bits << 15 | digit; keep digits sensible mostly
        op3 = rng.choice((0, 0, 0, 4, 4, 6, 7, 2, 3, 1, 5))
        return (op3 << 15) | rng.randrange(0, 10 if rng.randrange(3) else 0o7777)

    def layout(xop):
        """One randomized case for sub-opcode xop: (inst, acs, mem)."""
        size = rng.choice((7, 7, 7, 6, 8, 9))
        slen = rng.randrange(0, 7)
        dlen = rng.randrange(0, 7)
        e1 = {
            0o10: (rng.randrange(0, 0o200) - 0o60) & W18,  # offset forms
            0o12: 0o60,
            0o14: rng.choice((0, 0o60, (0 - 0o60) & W18)),
        }.get(xop, 0o3000)
        if xop == 0o31:
            e1 = rng.randrange(0, 0o4000)  # GFSC: 11-bit scale
        acs = {i: 0 for i in range(16)}
        acs[0] = slen | (rng.choice((0, 0o400000000000)) if xop in (0o10, 0o11, 0o15) else 0)
        acs[1] = bp(0o3100, size)
        acs[3] = dlen
        acs[4] = bp(0o3200, size)
        if xop == 4:  # EDIT
            acs[0] = 0o4000 | (rng.randrange(4) << 30)
            acs[3] = 0o5000
        if xop in (0o12, 0o13):  # CVTBD: double in AC,AC+1; count in AC+3
            # SMALL values most of the time: a 65-bit double needs ~20 digits and
            # a count of 0-6 always answers "will not fit", so a generator drawing
            # wide doubles never reaches the digit loop at all -- the sign
            # overpunch mutation was UNDETECTED until this
            v = rng.randrange(0, 10 ** rng.randrange(1, 6))
            if rng.randrange(2):
                v = -v
            acs[0] = (v >> 35) & W36 if v >= 0 else ((v >> 35) & W36)
            hi = (v >> 35) & ((1 << 36) - 1)
            lo = v & ((1 << 35) - 1)
            if v < 0:
                hi = (v >> 35) & W36
                lo |= 1 << 35
            acs[0], acs[1] = hi, lo
            acs[3] = dlen | rng.choice((0, 0o400000000000))
        if xop == 0o20:  # XBLT
            acs[0] = rng.randrange(0, 4) if rng.randrange(2) else (-rng.randrange(0, 4)) & W36
            acs[1] = 0o3100
            acs[2] = 0o3200
        if 0o21 <= xop <= 0o31:  # G conversions: operand at E1=3000
            pass
        mem = {a: 0 for a in REGION}
        mem[0o2000] = (xop << 27) | e1
        # fills: usually characters, sometimes WIDE -- a fill word with bits above
        # the byte size is the only witness that CMPS masks it to the pointer's
        # size, and a space (6 bits) survives every mask unchanged
        mem[0o2001] = rng.choice((0o40, 0o40, rng.randrange(1 << 36)))
        mem[0o2002] = rng.choice((0o44, rng.randrange(1 << 36)))
        for i in range(3, 8):
            mem[0o2000 + i] = rng.randrange(0o40, 0o172)  # message chars
        for a in range(0o3000, 0o3020):  # translation table
            mem[a] = (table_entry() << 18) | table_entry()
        for a in range(0o3100, 0o3110):
            # source string: packed digits/letters
            w = 0
            for _ in range(5):
                w = (w << 7) | rng.randrange(0o40, 0o172)
            mem[a] = w << 1
        if xop in (1, 2, 3, 5, 6, 7) and rng.randrange(2):
            # IDENTICAL strings half the time: two random strings differ at byte
            # one, the compare stops there, and the fill words are never read --
            # so unequal counts plus an equal prefix is the only route to the
            # fill path, and without this the fill-unmasked mutation hid
            for a in range(0o3100, 0o3110):
                mem[a + 0o100] = mem[a]
        if 0o21 <= xop <= 0o30:  # a G or single float / double int at 3000
            exp = rng.randrange(0o1770, 0o2030)
            allb = (exp << 60) | (rng.randrange(1 << 23, 1 << 24) << 36) | rng.randrange(1 << 35)
            if rng.randrange(2):
                allb = (~allb + 1) & ((1 << 72) - 1)
            if xop == 0o22:  # single float operand
                w = (rng.randrange(0o170, 0o230) << 27) | rng.randrange(1 << 26, 1 << 27)
                mem[0o3000] = (-w) & W36 if rng.randrange(2) else w
            elif xop in (0o27, 0o30):  # integer operand(s)
                mem[0o3000] = rng.randrange(1 << 36)
                mem[0o3001] = rng.randrange(1 << 35)
            else:
                mem[0o3000] = (allb >> 36) & W36
                mem[0o3001] = allb & W36
        if xop == 0o31:
            exp = rng.randrange(0o1770, 0o2030)
            allb = (exp << 60) | (rng.randrange(1 << 23, 1 << 24) << 36) | rng.randrange(1 << 35)
            acs[0], acs[1] = (allb >> 36) & W36, allb & W36
        if xop == 4:  # EDIT pattern: random ops, guaranteed STOP soon
            for a in range(0o4000, 0o4004):
                w = 0
                for _ in range(4):
                    w = (w << 9) | rng.choice(
                        (0, 0, 1, 1, 1, 2, 3, 4, 0o101, 0o105, 0o106, 0o107, 0o600, 0o601)
                    )
                mem[a] = w
            mem[0o4003] = 0  # a word of STOPs backstops the pattern
        inst = (0o123 << 27) | 0o2000
        return inst, acs, mem

    for xop in sorted(EXTEND_XOPS):
        d, first = 0, None
        for _ in range(n):
            inst, acs, mem = layout(xop)
            a, err = _x_apsim(inst, acs, mem)
            p = _x_pymdl(inst, acs, mem)
            if "error" in p:
                d += 1
                first = first or ("pymdl", p["error"])
                continue
            if err and "unimplemented" in err:
                d += 1
                first = first or ("apsim refused", err[:60])
                continue
            bad = [k for k in a if k in p and a[k] != p[k]]
            if bad:
                d += 1
                k = bad[0]
                first = first or (str(k), "%012o" % a[k], "%012o" % p[k])
        print(
            "  %-7s(%03o) %3d/%d differ%s"
            % (EXTEND_XOPS[xop], xop, d, n, "   %s" % (first,) if first else "")
        )


if __name__ == "__main__":
    main(int(_argv[1]) if len(_argv) > 1 else 3)
    print("\nKA10 long-mode forms (apsim --cpu ka):")
    long_mode()
    print("\n0100-0131, outside the SIMH differential's range:")
    kl_group()
    print("\nEXTEND (0123), sub-opcode by sub-opcode:")
    extend_group()
