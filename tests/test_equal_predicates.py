"""`==?` implies `=?`, and `=?` is still the weaker of the two.

Chapter 8.2 defines `=?` as "same TYPE and structurally equal -- that is, they
'look the same', their printed representations are the same", and `==?` as the
faster, stricter test.  Being the SAME object trivially satisfies the weaker
one, so `==?` must imply `=?`; nothing may be identical and not equal.

pymdl broke that for every type whose Python class defines no `__eq__`: `=?`
was plain `args[0] == args[1]`, which falls back to IDENTITY, while `==?` had
type-aware logic.  Two `%<RGLOC GLX>` objects for one global therefore compared
`==?` T and `=?` #FALSE.

It was not academic.  coding.mud's QUOTER coalesces reference-vector entries
with `<=? .GOODIE <1 .L>>`, so the assembler stopped coalescing: every
compiled function mentioning one global twice grew a DUPLICATE entry.  MDL 55
compiles `<DEFINE GL1 () <SETG GLX 7> ,GLX>` reading reference slot 7 both
times; we read 7 and then 11, with a five-element RSUBR where the era has four
(tools/era_oracle.py case GL1, which is byte-identical now).

The second test is the one that keeps a fix from going too far: `=?` must stay
WEAKER.  Returning `==?` for everything would satisfy the implication and be
just as wrong.
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pymdl
from pymdl import eval as _ev
from pymdl import unparse
from pymdl.reader import Reader


@pytest.fixture(scope="module")
def ip():
    interp = pymdl.new_interpreter()
    _ev.evaluate(interp, Reader("<SETG GLX 7>", interp).read())
    return interp


def _ans(interp, src):
    return unparse(_ev.evaluate(interp, Reader(src, interp).read()), interp)


# pairs written as MDL source; each is evaluated twice, so a form like
# <RGLOC GLX> yields two SEPARATE objects denoting one MDL thing -- which is
# exactly the case that was broken
PAIRS = [
    "<RGLOC GLX>",
    "<GLOC GLX>",
    "1",
    "1.0",
    "GLX",
    '"A"',
    "(1 2)",
    "[1 2]",
    "![1 2!]",
    "()",
    "<>",
    "!\\A",
]


@pytest.mark.parametrize("expr", PAIRS)
def test_identical_implies_equal(ip, expr):
    """Nothing may be ==? without also being =?."""
    same = _ans(ip, "<==? %s %s>" % (expr, expr))
    equal = _ans(ip, "<=? %s %s>" % (expr, expr))
    if same == "T":
        assert equal == "T", (
            "%s is ==? but not =? -- the stricter test held and the weaker did not" % expr
        )


def test_equal_is_still_weaker_than_identical(ip):
    """Two separately built structures are =? and NOT ==?.

    Without this a "fix" that answered ==? for everything would pass the
    implication above and be exactly as wrong in the other direction.
    """
    for expr in ("(1 2)", '"A"', "[1 2]"):
        assert _ans(ip, "<=? %s %s>" % (expr, expr)) == "T", expr
        assert _ans(ip, "<==? %s %s>" % (expr, expr)) == "#FALSE ()", expr


def test_n_equal_tracks_equal(ip):
    """N=? is the negation of =?, not of Python identity."""
    assert _ans(ip, "<N=? <RGLOC GLX> <RGLOC GLX>>") == "#FALSE ()"
    assert _ans(ip, "<N=? (1) (2)>") == "T"
