"""Generate SURPLUS-ARGUMENT probes -- a legal call, plus one argument.

Round 26 found `<LENGTH '(1) 2>` answering 1 in pymdl where MDL 55 answers
TOO-MANY-ARGUMENTS-SUPPLIED LENGTH.  Neither existing battery could have
found it: `errforms` generates ILLEGAL calls at the DOCUMENTED arity (a
wrong-typed argument in each position), and `valforms` generates LEGAL ones.
A call that is legal except for having one argument too many is in neither
set.

The generator takes `valforms.CASES` -- calls already swept and already
agreeing on both sides -- and appends one argument to each.  That matters
for a reason the sweeps kept proving: a
generated probe varies one thing from a baseline, and when the baseline is
wrong the answer is about the baseline.  Here the baseline is known good, so
any difference is about the surplus and nothing else.

One probe per distinct HEAD, which is what "does this SUBR notice a surplus
argument at all" needs; widen to every case if a run finds many.

    python3 tests/era_battery/surplus.py > forms.txt
    split -l 8 -d forms.txt b && for f in b*; do python3 errsweep.py $f; done

Expect legitimate agreement from the variadic SUBRs -- `<+ 1 2 0>` is 3 on
both sides and `<STRING "A" "B" 0>` is a type error on both.  Those rows are
evidence, not noise: they say the surplus was rejected or absorbed the same
way.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import errforms
import valforms

EXTRA = "0"  # a FIX: never a legal trailing argument by TYPE alone,
# so a difference is about the COUNT, not the shape

# Round 28: baselines for SUBRs `valforms` does not call, so the sweep reaches
# past the 37 heads round 27 measured.  Each must be callable AT TOP LEVEL
# (the surplus goes on the outermost head) with a COMPACT deterministic
# printout -- which is why ROOT, OBLIST?, CHANLIST and ALLTYPES are absent:
# their answers print an entire oblist or channel list, and the 55 wraps
# output at 80 columns mid-token.
#
# These are emitted WITH their surplus form, adjacent, so a run says whether
# the baseline itself agreed.  A baseline that differs makes its surplus row
# uninformative -- the trap being that when the baseline is wrong, the
# answer is about the baseline.
BASELINES = [
    # transcendental: deterministic, and the FLOAT printer is round 23's
    "<SIN 0>",
    "<COS 0>",
    "<ATAN 0>",
    "<EXP 0>",
    "<LOG 1>",
    "<SQRT 4>",
    # types
    "<UTYPE '![1 2!]>",
    "<CHUTYPE '![1 2!] FIX>",
    "<TYPE-C FIX>",
    "<PRIMTYPE-C WORD>",
    "<TYPE-W FIX>",
    # constructors and structure accessors
    "<LIST 1 2>",
    "<VECTOR 1 2>",
    "<UVECTOR 1 2>",
    "<FORM + 1 2>",
    "<ITUPLE 2 0>",
    "<BYTES 7 1 2>",
    "<BYTE-SIZE <BYTES 7 1>>",
    "<INDEX <REST '(1 2 3) 1>>",
    "<OFFSET 1 '<LIST FIX>>",
    "<AT '(1 2) 1>",
    "<IN <AT '(1 2) 1>>",
    "<SETLOC <AT '(1 2) 1> 9>",
    "<GETL '(1 2) 1>",
    "<GETPL '(1 2) 5>",
    "<GET-DECL <OFFSET 1 '<LIST FIX>>>",
    # bits
    "<BITS 3 0>",
    "<GETBITS 255 <BITS 3 0>>",
    "<PUTBITS 255 <BITS 3 0> 1>",
    # atoms
    "<SPNAME FOO>",
    "<PNAME FOO>",
    '<ATOM "ZQA">',
    '<LOOKUP "REST" <ROOT>>',
    '<SQUOZE "ABC">',
    '<HASHER "ABC" 13>',
    # comparisons and predicates
    "<N==? 1 1>",
    "<N=? 1 1>",
    "<G=? 2 1>",
    "<L? 1 2>",
    "<AND? 1 2>",
    "<OR? <> 2>",
    "<ZERO 5>",
    "<GASSIGNED? ZQB>",
    "<GBOUND? ZQC>",
    "<ASSIGNED? ZQD>",
    "<BOUND? ZQE>",
    "<MANIFEST? ZQF>",
    "<ASSOCIATED? ZQG>",
    "<LOCATIVE? 1>",
    "<LEGAL? 1>",
    "<PURE? 1>",
    # associations, read-only
    "<GETPROP ZQH ZQI>",
    "<GET ZQJ ZQK>",
    # --- round 30: heads the first wave did not reach.  Side effects are fine
    #     where they land on FRESH atoms or on a literal built in the form
    #     itself -- what a value sweep cannot have is a dependence on what ran
    #     BEFORE it, and none of these has one.
    "<PUT '(1 2) 1 9>",
    "<PUTREST '(1 2) '(9)>",
    "<EVALTYPE LIST>",
    "<APPLYTYPE FIX>",
    "<PRINTTYPE FIX>",
    "<IMAGE 65>",
    "<TUPLE 1 2>",
    "<CLOSURE <FUNCTION () 1>>",
    "<STATE <MAIN>>",
    "<MAIN>",
    "<ME>",
    "<NEWTYPE ZNT1 LIST>",
    "<DEFINE ZDF1 () 1>",
    "<DEFMAC ZDM1 () 1>",
    '<INSERT "ZIN1" <MOBLIST ZOB1 7>>',
    '<REMOVE "ZIN2" <MOBLIST ZOB2 7>>',
    "<GLOC ZQG1 T>",
    "<SETG ZSG1 5>",
    "<GUNASSIGN ZGU1>",
    "<MANIFEST ZMN1>",
    "<UNMANIFEST ZMN2>",
    "<SPECIAL ZSP1>",
    "<UNSPECIAL ZSP2>",
    "<ISTORAGE 2 1>",
    "<IBYTES 7 2 1>",
    "<IFORM 2 1>",
    "<ITUPLE 2 1>",
    "<SUBUV '![1 2 3!] 1 2>",
    "<TYPE? 1 FIX>",
    "<PRIMTYPE-C FIX>",
    # --- round 33.  Of the 166 heads still unswept, most are unusable in a
    #     VALUE battery for reasons valforms' docstring already gives: I/O
    #     (READ PRINT PRINC OPEN CLOSE TYI READB PRINTB TERPRI CRLF BUFOUT --
    #     and round 30's <IMAGE 65 0>, which wrote to the terminal and made
    #     the rest of its batch unreadable), the clock and the job (TIME
    #     RUNTIMER REALTIMER UNAME JNAME DSKDATE RANDOM), control transfers
    #     that never return (AGAIN GO RETURN ERRET RETRY MAPLEAVE UNWIND
    #     LISTEN REP), FSUBRs whose arguments are not evaluated (QUOTE
    #     FUNCTION GDECL BIND BLOCK), answers that PRINT an oblist or a live
    #     object (ROOT ERRORS INTERRUPTS OBLIST? CHANLIST ALLTYPES CHANNEL),
    #     and pymdl's own hooks.  These are what is left that a value sweep
    #     can actually ask.
    "<SET ZR1 5>",
    "<LVAL ZR1>",
    "<VALUE ZR1>",
    "<GVAL MUDDLE>",
    "<UNASSIGN ZR1>",
    "<LLOC ZR1>",
    "<ILOC ZR1>",
    "<PUTPROP ZP1 ZP2 7>",
    '<LPARSE "1 2">',
    "<IUVECTOR 2 1>",
    "<MOBLIST ZOB9 1>",
    '<EVENT "ZE9" 1>',
    "<INT-LEVEL>",
    "<ARGS <FRAME>>",
    "<FUNCT <FRAME>>",
]


def _head(form):
    return form[1:].split()[0].split(">")[0].upper()


def surplus(form):
    """The same call with one more argument.  Every case is a single balanced
    FORM ending in '>', so the surplus goes before that final bracket."""
    assert form.startswith("<") and form.endswith(">"), form
    return form[:-1] + " " + EXTRA + ">"


def cases(one_per_head=True):
    seen = set()
    for form in valforms.CASES:
        head = _head(form)
        if head in errforms.SKIP:
            continue
        if one_per_head:
            if head in seen:
                continue
            seen.add(head)
        yield surplus(form)


def paired():
    """Each BASELINES entry followed by its surplus, so a run reports whether
    the baseline agreed before its surplus row is believed."""
    for form in BASELINES:
        if _head(form) in errforms.SKIP:
            continue
        yield form
        yield surplus(form)


if __name__ == "__main__":
    args = [a.upper() for a in sys.argv[1:]]
    every = "--ALL" in args
    gen = paired() if "--NEW" in args else cases(one_per_head=not every)
    want = {a for a in args if not a.startswith("--")}
    for form in gen:
        if want and _head(form) not in want:
            continue
        print(form)
