"""A two-argument PUTBITS must compile, and must deposit a ZERO.

bitsgen's ZERQ says what constant a <PUTBITS w bp [v]> deposits: 0 when v is
absent, v when it is a quoted 0 or an all-ones mask, false otherwise.  Its
first clause was the predicate-only `(<==? <LENGTH .L> 2>)`, whose value is
the ATOM T -- and every caller treats that as a number.  With a constant bit
pointer the compiler DIED on it (`<L=? T 0>`: comparison on non-number); with
a variable one it did something quieter and worse, `<REFERENCE T>`, so the
DPB deposited T's value word where a 0 belongs.  MDL 55 does neither; the
archive's two revisions of the file each get a different half of this right,
and ZERQ now answers 0 for two kids (compil/CHANGES.md).

The assertion is the ANSWER, as in test_compiled_loop_stores.py: the compiled
function must say what the interpreter says.  The word counts are MDL 55's
(tools/era_oracle.py PB1..PB12), where all of these are word-for-word its.
The last test looks at the reference vector itself, because the DPB case
answered wrong without the compiler ever raising -- the failure mode that a
count or an exception cannot see.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

#   name  DEFINE                                          call              era words
CASES = [
    # constant bit pointer: the 18-bit and mask arms, where the compiler RAISED
    ("PB1", "<DEFINE PB1 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 18 0>>>", "<PB1 -1>", 17),
    ("PB2", "<DEFINE PB2 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 18 18>>>", "<PB2 -1>", 17),
    ("PB3", "<DEFINE PB3 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0>>>", "<PB3 -1>", 17),
    ("PB4", "<DEFINE PB4 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 20>>>", "<PB4 -1>", 17),
    # variable bit pointer: the arm that deposited T
    (
        "PB5",
        "<DEFINE PB5 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B>>",
        "<PB5 -1 <BITS 3 0>>",
        22,
    ),
    # a non-zero constant must still be deposited as ITSELF (the older
    # archived revision deposited 0 here)
    (
        "PB8",
        "<DEFINE PB8 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B 7>>",
        "<PB8 0 <BITS 3 0>>",
        22,
    ),
    ("PB10", "<DEFINE PB10 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0> 7>>", "<PB10 0>", 19),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ev = EC.load(root, verbose=False)
    return ip


def _compile(ip, name, defn):
    """Define and compile; returns (atom, interpreted-answer function)."""
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    _ev.evaluate(ip, Reader(defn, ip).read())
    atom = next(
        (
            a
            for ob in getattr(ip, "oblists", {}).values()
            for a in [getattr(ob, "table", {}).get(name)]
            if a is not None and (name, a.oblist) in ip.gvals
        ),
        None,
    )
    assert atom is not None, "%s did not get defined" % name
    return atom


def _run(ip, src, budget=300):
    from pymdl import eval as _ev
    from pymdl import unparse
    from pymdl.reader import Reader

    ip.out = io.StringIO()
    try:
        signal.alarm(budget)
        return unparse(_ev.evaluate(ip, Reader(src, ip).read()), ip)
    finally:
        signal.alarm(0)


@pytest.mark.parametrize("name,defn,call,era_words", CASES)
def test_two_argument_putbits_compiles_and_deposits_zero(era_image, name, defn, call, era_words):
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    ip = era_image
    atom = _compile(ip, name, defn)
    want = _run(ip, call)
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])  # used to RAISE for PB1..PB4
    finally:
        signal.alarm(0)
    r = ip.gvals.get((name, atom.oblist))
    assert getattr(r, "type_name", None) == "RSUBR", "%s did not compile: %s" % (name, r)
    assert _run(ip, call) == want, "%s compiled answers differently" % name
    words = list(list(r.items)[0].items)
    assert len(words) == era_words, "%s: %d words, MDL 55 has %d" % (name, len(words), era_words)


def test_no_atom_t_in_the_reference_vector(era_image):
    """PB5's reference vector held the ATOM T -- the value the DPB deposited."""
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    ip = era_image
    # its own name: the parametrized test above has already compiled PB5,
    # and the image compiles with REDEFINE off
    name = "PB5R"
    atom = _compile(ip, name, CASES[4][1].replace("PB5", name))
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])
    finally:
        signal.alarm(0)
    r = ip.gvals[(name, atom.oblist)]
    refs = [x for x in list(r.items)[1:] if getattr(x, "type_name", None) == "ATOM"]
    names = [getattr(x, "name", None) or str(x) for x in refs]
    assert "T" not in names, "the reference vector still carries T: %s" % names
