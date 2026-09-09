"""A compiled MAPF over a STRING of UNKNOWN type walks every character.

When the compiler cannot see that the structure is a STRING (it came out of a
VECTOR element, or a REST of one), it emits the generic iteration protocol:
TYPSEG classifies the pair, the loop XCTs one template instruction per step,
and -- the part that matters here -- after each element it writes the
interpreter's DSTORE cell straight back over the pair's type word and
re-enters TYPSEG on it next time round.  eval.mcr111's TYPSGR saves the WHOLE
type word there (MDSTOR: MOVEM E,DSTORE; CHRDON and 1CHINC use its right
half).  pdp10's service stored the bare count, so the written-back type word
was 0, the next TYPSEG took it for a LIST, and STRING was handed a CHARACTER
and a LOSE: era_oracle.py MQ3, MQ6 and MF7 compiled word-for-word MDL 55's and
RAISED when run.  The known-type loop (MQ7, an inline ILDB) never noticed.

The assertion is the ANSWER against the interpreter's, on both kinds of loop.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

CASES = [
    # the generic protocol: the STRING comes out of a VECTOR
    (
        "MQ6",
        "<DEFINE MQ6 (BUF) #DECL ((BUF) VECTOR) <MAPF ,STRING <FUNCTION (CH) .CH> <3 .BUF>>>",
        '<MQ6 [1 2 "ABC"]>',
    ),
    (
        "MQ3",
        "<DEFINE MQ3 (BUF) #DECL ((BUF) VECTOR) <MAPF ,STRING <FUNCTION (CH) .CH> "
        "<REST <3 .BUF> <- <1 .BUF> 1>>>>",
        '<MQ3 [1 2 "ABC"]>',
    ),
    (
        "MF7",
        "<DEFINE MF7 (BUF SC) #DECL ((BUF) VECTOR (SC) STRING) <MAPF ,STRING <FUNCTION (CH) "
        "#DECL ((CH) CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> "
        "<REST <3 .BUF> <- <1 .BUF> 1>>>>",
        '<MF7 [1 2 "ABC"] "C">',
    ),
    # the known-type loop, the control that always worked
    (
        "MQ7",
        "<DEFINE MQ7 (S) #DECL ((S) STRING) <MAPF ,STRING <FUNCTION (CH) .CH> <REST .S 1>>>",
        '<MQ7 "ABC">',
    ),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ = EC.load(root, verbose=False)
    return ip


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


@pytest.mark.parametrize("name,defn,call", CASES)
def test_compiled_string_walk_answers_as_interpreted(era_image, name, defn, call):
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    ip = era_image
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
    want = _run(ip, call)
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])
    finally:
        signal.alarm(0)
    assert getattr(ip.gvals.get((name, atom.oblist)), "type_name", None) == "RSUBR"
    assert _run(ip, call) == want, "%s: compiled answers differently" % name
