"""A SET of a SPECIAL argument stores a STATICALLY typed value, as MDL 55 does.

codgen's SET-GEN takes the DECL's type only for a non-SPECIAL symbol or one
whose SPEC-SYM is BIND-CODE's marker FUDGE ("SPECIAL, bound at entry with the
DECL in the binding, so the type can be trusted").  BIND-CODE's general loop
set the marker; its fast loop -- the one that binds a plain function's
arguments -- did not, so every SET of a SPECIAL argument went into the ACs as
a DYNAMIC datum: the type word loaded as well as the value, and an EXCH to put
a datum that was already static back the right way round.  Two words on
<SET A (!.A)> -- tools/era_oracle.py case SP2, the last case that differed
from MDL 55 by words alone -- and one or two on every other SET of a SPECIAL
argument to a value of known type.  compil/CHANGES.md has the diff and the
eighteen-case table.

No archived source marks the fast loop's symbols; MDL 55's binary behaves as
if it does, on ten shapes, so this pins the binary's behaviour.  The word
counts are MDL 55's own; the answers are the interpreter's.  The control
cases are the ones that must NOT move: a SPECIAL AUX (general loop), a value
that comes back dynamic from a call, and a plain non-SPECIAL argument.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

#   name   DEFINE                                                       call            era words
CASES = [
    ("SP2", "<DEFINE SP2 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> .A>", "<SP2 (1 2)>", 25),
    ("SP12", "<DEFINE SP12 (A) #DECL ((A) <SPECIAL LIST>) <SET A .A> .A>", "<SP12 (1 2)>", 25),
    (
        "SP13",
        "<DEFINE SP13 (A B) #DECL ((A B) <SPECIAL LIST>) <SET A .B> .A>",
        "<SP13 (1) (2)>",
        34,
    ),
    (
        "SP15",
        "<DEFINE SP15 (A) #DECL ((A) <SPECIAL LIST>) <SET A <REST .A>> .A>",
        "<SP15 (1 2)>",
        28,
    ),
    ("SP16", "<DEFINE SP16 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)>>", "<SP16 (1 2)>", 25),
    # controls: must not move
    (
        "SP5",
        '<DEFINE SP5 ("AUX" (A (1 2))) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> .A>',
        "<SP5>",
        31,
    ),
    ("SP6", "<DEFINE SP6 (A) #DECL ((A) <SPECIAL LIST>) <SET A (1 !.A)> .A>", "<SP6 (2)>", 28),
    ("SP11", "<DEFINE SP11 (A) #DECL ((A) LIST) <SET A (!.A)> .A>", "<SP11 (1 2)>", 16),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ev = EC.load(root, verbose=False)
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


@pytest.mark.parametrize("name,defn,call,era_words", CASES)
def test_set_of_a_special_argument_matches_mdl55_word_count(era_image, name, defn, call, era_words):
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
    r = ip.gvals.get((name, atom.oblist))
    assert getattr(r, "type_name", None) == "RSUBR", "%s did not compile" % name
    assert _run(ip, call) == want, "%s compiled answers differently" % name
    words = list(list(r.items)[0].items)
    assert len(words) == era_words, "%s: %d words, MDL 55 has %d" % (name, len(words), era_words)
