"""A function with "OPTIONAL" arguments gets an entry vector, and its words
carry SETZ -- the last known byte-level divergence from MDL 55's own compiler.

codgen's ARGS-TO-ACS lays down one word per arity for a function that can be
called with different numbers of arguments, reached indirectly:

    ADDI   A,TG            ; A := argcount + the table's address
    PUSHJ  P,@RQRG(A)      ; dispatch THROUGH the table word

The hardware ignores bits 0-12 of an indirect word, so the dispatch works
whatever the opcode field holds -- which is exactly why this went unnoticed.
Our source lineage (7005458/xcompi) emitted the words with a bare tag; every
other archived revision but one writes `SETZ, and #OPCODE *400000000000* is
precisely the bit by which our code vectors differed from MDL 55's on every
OPTIONAL shape ever measured.  See compil/CHANGES.md.

The assertion is therefore a BYTE one, not an answer one: these words could be
anything and the function would still run, so nothing but the exact word
catches a regression.  The two non-OPTIONAL shapes are the control -- they must
have NO entry vector at all, so a fix that simply sprayed the bit would fail
here.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

# MDL 55's own word counts, from the six-shape battery in tools/era_selfhost.py.
# ENTRY is the entry-vector words the era emits, at those indices, exactly.
#   name  DEFINE                                   era words  entry vector
CASES = [
    ("ZN", "<DEFINE ZN (A) #DECL ((A) LIST) .A>", "<ZN (1 2 3)>", 16, {}),
    ("ZOT", '<DEFINE ZOT (A "TUPLE" TU) #DECL ((A) LIST) .A>', "<ZOT (1 2 3)>", 13, {}),
    (
        "ZO",
        '<DEFINE ZO (A "OPTIONAL" (B <>)) #DECL ((A) LIST) .A>',
        "<ZO (1 2 3)>",
        29,
        {10: 0o400015000016, 11: 0o400015000014},
    ),
    (
        "ZO2",
        '<DEFINE ZO2 (A "OPTIONAL" (B 1)) #DECL ((A) LIST) .A>',
        "<ZO2 (1 2 3) 9>",
        29,
        {10: 0o400015000016, 11: 0o400015000014},
    ),
]


def _is_entry_vector_word(w):
    """SETZ in the opcode field, M in the index field -- an entry-vector word."""
    return (w >> 27) == 0o400 and ((w >> 18) & 0o17) == 0o15


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era-opt"))
    EC.stage(root)
    ip, _ev = EC.load(root, verbose=False)
    return ip


@pytest.mark.parametrize("name,defn,call,era_words,entry", CASES)
def test_optional_entry_vector_matches_mdl_55(era_image, name, defn, call, era_words, entry):
    from pymdl import eval as _ev
    from pymdl import unparse
    from pymdl.reader import Reader

    ip = era_image

    def run(src, budget=300):
        ip.out = io.StringIO()
        try:
            signal.alarm(budget)
            return unparse(_ev.evaluate(ip, Reader(src, ip).read()), ip)
        finally:
            signal.alarm(0)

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
    want = run(call)

    compile_fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, compile_fn, [atom])
    finally:
        signal.alarm(0)
    rsubr = ip.gvals.get((name, atom.oblist))
    assert getattr(rsubr, "type_name", None) == "RSUBR", "%s did not compile" % name
    assert run(call) == want, "%s: compiled answer differs from interpreted" % name

    words = [x.value & ((1 << 36) - 1) for x in list(list(rsubr.items)[0].items)]
    assert len(words) == era_words, "%s: %d code words, MDL 55 emits %d" % (
        name,
        len(words),
        era_words,
    )

    for i, w in entry.items():
        assert words[i] == w, "%s: entry-vector word %d is %012o, MDL 55 emits %012o" % (
            name,
            i,
            words[i],
            w,
        )
    # the control: a shape with no OPTIONAL has no entry vector, so the bit
    # cannot have been sprayed on indiscriminately
    found = [i for i, w in enumerate(words) if _is_entry_vector_word(w)]
    assert found == sorted(entry), "%s: entry-vector words at %s, expected %s" % (
        name,
        found,
        sorted(entry),
    )
