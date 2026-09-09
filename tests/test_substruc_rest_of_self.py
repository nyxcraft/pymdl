"""<SUBSTRUC s a n <REST s k>> on a VECTOR copies TWO words per element, and the
zero-slot MAPF prologue does not allocate -1 slots.

Two compiler-source restorations found by compiling mat.mud (compil/CHANGES.md,
comsub.mud and mapgen.mud).  TI1 is the VECTOR SUBSTRUC that answered WRONG
with the old comsub ([1 3 4] for [1 2 4]) once it could be compiled at all;
TI2 is the UVECTOR twin that was always right.  MF8 is the MAPF shape whose
prologue died NEGATIVE-ARGUMENT; with the guard it compiles to MDL 55's
instructions and a pool one dead literal shorter, which the count records.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

CASES = [
    (
        "TI1",
        "<DEFINE TI1 (V N F) #DECL ((V) VECTOR (N F) FIX) <SUBSTRUC .V 0 .N <REST .V .F>>>",
        "<TI1 [1 2 3 4] 2 1>",
        (49,),
    ),
    (
        "TI2",
        "<DEFINE TI2 (V N F) #DECL ((V) UVECTOR (N F) FIX) <SUBSTRUC .V 0 .N <REST .V .F>>>",
        "<TI2 ![1 2 3 4!] 2 1>",
        (46,),
    ),
    (
        "MF8",
        '<DEFINE MF8 (BUF) #DECL ((BUF) VECTOR) <MAPF ,LIST <FUNCTION ("AUX" (SC "AB")) '
        "#DECL ((SC) STRING) <COND (<EMPTY? .SC> <MAPSTOP>) (<MAPF ,STRING <FUNCTION (CH) "
        "#DECL ((CH) CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> "
        "<REST <3 .BUF> <- <1 .BUF> 1>>>)>>>>",
        None,
        (107, 108),  # MDL 55 is 108; ours is 108 less the dead [3,,3] literal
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


@pytest.mark.parametrize("name,defn,call,ok_words", CASES)
def test_compiles_and_answers_as_interpreted(era_image, name, defn, call, ok_words):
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
    want = _run(ip, call) if call else None
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])  # TI1/TI2 died unassigned, MF8 NEGATIVE-ARGUMENT
    finally:
        signal.alarm(0)
    r = ip.gvals.get((name, atom.oblist))
    assert getattr(r, "type_name", None) == "RSUBR", "%s did not compile" % name
    if call:
        assert _run(ip, call) == want, "%s compiled answers differently" % name
    words = list(list(r.items)[0].items)
    assert len(words) in ok_words, "%s: %d words, expected %s" % (name, len(words), ok_words)
