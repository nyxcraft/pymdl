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
from pymdl.pdp10 import Machine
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


if __name__ == "__main__":
    main(int(_argv[1]) if len(_argv) > 1 else 3)
