"""Generate a SURPLUS probe for every SUBR appendix 2 gives a bounded arity.

`surplus.py` needs a hand-written LEGAL baseline per head, which is why it
reached 107 SUBRs and stopped.  This one needs none, because of what round 28
measured: **the 55 checks the argument COUNT before the argument TYPES**
(`<INDEX x 0>` is TOO-MANY-ARGUMENTS-SUPPLIED even though argument 0 is also
wrong-typed).  So an arity probe does not need well-typed arguments -- a row
of zeros one past the documented maximum asks the question on its own.

The maximum comes from the appendix signature: every named argument counts,
and a "TUPLE"/"ARGS"/"CALL" makes the SUBR variadic (no maximum, no probe).

    python3 tests/era_battery/surplus_all.py > forms.txt

The era answers alone are the measurement -- pymdl is held to them by test
(round 36's method).  Compare only the ERA column: a surplus call is illegal,
so pymdl's answer is what is being judged, not a baseline to agree with.

EXCLUDED beyond errforms.SKIP, because a probe that SUCCEEDS would wreck the
transcript rather than answer it:
  * input consumers -- a successful READ/TYI eats the next form;
  * writers of raw characters -- round 30's <IMAGE 65 0> pulled the image's
    own banner in;
  * control transfers -- a successful RETURN/AGAIN/ERRET leaves the listener
    somewhere else;
  * the session-enders errforms.SKIP already lists.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import errforms

# a successful call would consume input, transfer control, or garble the
# transcript -- the answer would be unreadable either way
UNSAFE = {
    "READ",
    "READB",
    "READCHR",
    "READSTRING",
    "TYI",
    "NEXTCHR",
    "PARSE-STRING",
    "IMAGE",
    "PRINTB",
    "BUFOUT",
    "RESET",
    "ECHOPAIR",
    "TTYECHO",
    "RETURN",
    "AGAIN",
    "GO",
    "ERRET",
    "RETRY",
    "UNWIND",
    "MAPLEAVE",
    "MAPSTOP",
    "MAPRET",
    "LISTEN",
    "REP",
    "ERROR",
    "QUIT",
    "LOGOUT",
    "OPEN",
    "OPEN-NR",
    "CLOSE",
    "RENAME",
    "FILECOPY",
    "FLOAD",
    "LOAD",
    "SUBSTITUTE",
    "LINK",
    "BLOCK",
    "ENDBLOCK",
    "PACKAGE",
    "ENDPACKAGE",
    "ON",
    "OFF",
    "ENABLE",
    "DISABLE",
    "RUNINT",
    "SLEEP",
    "HANG",
}

_VARIADIC = ("TUPLE", "ARGS", "CALL")


def max_arity(arglist_tokens):
    """The greatest legal count from an appendix signature, or None if the
    signature is variadic (a TUPLE/ARGS/CALL absorbs any number)."""
    n = 0
    for tok in arglist_tokens:
        tok = tok.strip('()"')
        if not tok:
            continue
        if tok in _VARIADIC:
            return None
        if tok in ("OPTIONAL", "AUX", "EXTRA", "BIND", "VALUE", "NAME"):
            continue
        n += 1
    return n


def cases(doc=None):
    text = open(doc or errforms.DOC, encoding="utf-8", errors="replace").read()
    seen = set()
    for m in errforms._SIG.finditer(text):
        name, arglist = m.group(1), m.group(2)
        if name in seen or name in errforms.SKIP or name in UNSAFE:
            continue
        seen.add(name)
        n = max_arity(arglist.split())
        if n is None:  # variadic: nothing to exceed
            continue
        yield "<%s%s>" % (name, "" * 0 + (" " + " ".join(["0"] * (n + 1))))


if __name__ == "__main__":
    for form in cases():
        print(form)
