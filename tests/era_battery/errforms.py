"""Generate the error-banner battery from appendix 2's own signatures.

`docs/mdl/appendix-2-predefined-subroutines.md` gives every SUBR's argument
list, e.g.

    NTH (STRUCTURED "OPTIONAL" N)
    PUT (ITEM INDICATOR "OPTIONAL" VAL)
    EVAL (ANY "OPTIONAL" ENV)

For each SUBR this emits, one per line:

  * an ARITY probe -- the call with one fewer than the required arguments
  * a TYPE probe per required position -- that argument replaced by something
    of a deliberately wrong TYPE, the others plausible

Feed the output to `errsweep.py`, which runs the battery through BOTH real
listeners and diffs the banners.  The point is that the era's atom is
PER-SUBR (`<REST 5>` is FIRST-ARG-WRONG-TYPE, `<SUBSTRUC "AB" "X">` is a
plain ARG-WRONG-TYPE, BACK is always SECOND), so the table must be measured
rather than derived -- this only produces the questions.

    python3 tests/era_battery/errforms.py > forms.txt          # everything
    python3 tests/era_battery/errforms.py NTH PUT REST         # named SUBRs

Batch it: a long chain can leave the image reporting
ATTEMPT-TO-DEFER-UNDEFERABLE-INTERRUPT for every later form, and a form that
crashes pymdl kills its listener for the rest of the batch.  Eight forms per
run is comfortable.
"""

import os
import re
import sys

DOC = os.path.join(
    os.path.dirname(__file__), "..", "..", "docs", "mdl", "appendix-2-predefined-subroutines.md"
)

# a value of each broad shape, to stand in the argument slots
GOOD = {
    "STRUCTURED": "'(1 2)",
    "STRING": '"AB"',
    "FIX": "1",
    "ATOM": "FOO",
    "CHANNEL": ",OUTCHAN",
    "OBLIST": "<ROOT>",
    "ANY": "1",
    "LIST": "'(1)",
}
# ... and one of the WRONG shape for each
BAD = {
    "STRUCTURED": "5",
    "STRING": "5",
    "FIX": '"A"',
    "ATOM": "5",
    "CHANNEL": "5",
    "OBLIST": "5",
    "ANY": None,
    "LIST": "5",
}

_SIG = re.compile(r"^([A-Z][A-Z0-9?!*/+=<>&-]*) \((.*)\)$", re.M)
# the #DECL that follows a signature carries the REAL types:
#     NTH (STRUCTURED "OPTIONAL" N)
#      #DECL ((VALUE) ANY
#             (N) <OR FIX OFFSET>)
_DECL = re.compile(r"\((\w[\w?!-]*)\)\s+(<[^>]*>|[A-Z][A-Z0-9?!-]*)")


def _decl_kinds(block):
    """{parameter: shape} from a signature's #DECL block."""
    out = {}
    for name, ty in _DECL.findall(block):
        t = ty.upper()
        for key in ("STRUCTURED", "STRING", "CHANNEL", "OBLIST", "ATOM", "LIST", "FIX"):
            if key in t:
                out[name.upper()] = key
                break
    return out


def _kind(name, decls=None):
    """An argument's broad shape: its #DECL when the appendix gives one, else
    a guess from the parameter NAME (the appendix names many arguments after
    their type -- STRUCTURED, STRING, CHANNEL ...)."""
    n = name.upper()
    if decls and n in decls:
        return decls[n]
    for key in ("STRUCTURED", "STRING", "CHANNEL", "OBLIST", "ATOM", "LIST"):
        if key in n:
            return key
    if n in ("N", "FIX", "MAX", "END", "BEG", "AMOUNT", "RADIX", "INDEX"):
        return "FIX"
    return "ANY"


def signatures(text):
    for m in _SIG.finditer(text):
        name, arglist = m.group(1), m.group(2)
        block = text[m.end() : text.find("```", m.end())]  # the #DECL, if any
        decls = _decl_kinds(block)
        req, seen_opt = [], False
        for tok in arglist.split():
            tok = tok.strip('()"')
            if tok in ("OPTIONAL", "TUPLE", "ARGS", "AUX", "EXTRA", "CALL", "BIND", "VALUE"):
                seen_opt = True
                continue
            if not seen_opt and tok:
                req.append(tok)
        yield name, req, decls


def forms(name, req, decls=None):
    """[(form, kind)] -- kind is "arity:N" (N = the arity the 55 must want) or
    "pos:I:SHAPE" (argument I should be SHAPE)."""
    out = []
    if req:  # arity: one argument short
        args = " ".join(GOOD[_kind(a, decls)] for a in req[:-1])
        out.append(("<%s%s>" % (name, (" " + args) if args else ""), "arity:%d" % len(req)))
    for i, a in enumerate(req):  # one wrong type per position
        shape = _kind(a, decls)
        if BAD[shape] is None:
            continue
        parts = [BAD[shape] if j == i else GOOD[_kind(b, decls)] for j, b in enumerate(req)]
        out.append(("<%s %s>" % (name, " ".join(parts)), "pos:%d:%s" % (i, shape)))
    return out


# SUBRs that would end the oracle session or the sweep: they log out, hang,
# collect, purify, touch the network, or step the interpreter.  A single one
# of these mid-battery costs the whole run, so the generator skips them and
# they must be probed by hand if they are ever wanted.
SKIP = {
    "QUIT",
    "LOGOUT",
    "SAVE",
    "RESTORE",
    "HANG",
    "SLEEP",
    "GC",
    "SUICIDE",
    "VALRET",
    "FREEZE",
    "PURIFY",
    "BLOAT",
    "BLOAT-STAT",
    "GC-DUMP",
    "GC-READ",
    "GC-MON",
    "GC-MOND",
    "NETACC",
    "NETS",
    "NETSTATE",
    "SEND",
    "SEND-WAIT",
    "IPC-ON",
    "IPC-OFF",
    "DEMSIG",
    "MAIN",
    "RESUME",
    "FSAVE",
    "DISMISS",
    "QUITTER",
    "1STEP",
    "BREAK-SEQ",
    "FREE-RUN",
    "UNPURIFY",
    "REPURE",
    "SET-PUR",
    "NOPURE",
    "IN-COLLECTION",
    "EXPAND",
    "MUDOBJ",
    "IDBINIT",
    "SAV-BLOCK",
    "RESUMER",
    # <SORT 1> leaves the 55 reporting ATTEMPT-TO-DEFER-UNDEFERABLE-
    # INTERRUPT for every form after it, which costs the rest of the batch
    "SORT",
}


if __name__ == "__main__":
    argv = [a for a in sys.argv[1:] if a != "--meta"]
    META = len(argv) != len(sys.argv[1:])  # --meta: also print subr and kind
    want = {a.upper() for a in argv}
    text = open(DOC, encoding="utf-8").read()
    for name, req, decls in signatures(text):
        if want and name not in want:
            continue
        if name in SKIP and not want:
            continue
        for f, kind in forms(name, req, decls):
            print("%s\t%s\t%s" % (f, name, kind) if META else f)
