"""A compiled loop that SETs a free variable must answer what it answers
interpreted.

The era compiler stores a variable back to its stack slot at each point a
loop can leave an AC, and it decides where by replaying saved control states
(newrep.mud: LOOP-REPEAT / LOOP-RETURN / MERGE-RETURNS).  Get that wrong by
one store and the code still assembles, still runs, and QUIETLY RETURNS THE
WRONG LIST -- which is how W5 below went a whole arc being described as "one
extra word" instead of a miscompilation.

So the assertion here is the ANSWER, not the word count.  It is much cheaper
to reason about than a byte diff against an era transcript, and it is the
thing that actually matters.  The word counts are recorded in the comments
because MDL 55's own ecomp was measured on the same five functions
(tools/era_selfhost.py) and agreeing with it word for word is the stronger
statement when it holds.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

#   name  DEFINE                                          call        era words
CASES = [
    ("W1", "<DEFINE W1 (A) #DECL ((A) LIST) <PROG () <SET A (1 !.A)> .A>>", "<W1 (9)>", 19),
    (
        "W2",
        "<DEFINE W2 (FRM A) #DECL ((FRM A) LIST) <MAPF <> <FUNCTION (X) .X> .FRM> .A>",
        "<W2 (1 2 3) (9)>",
        32,
    ),
    (
        "W3",
        "<DEFINE W3 (FRM A) #DECL ((FRM A) LIST) "
        '<MAPF <> <FUNCTION (X "AUX" (Y ())) #DECL ((Y) LIST) '
        "<SET Y (.X !.Y)>> .FRM> .A>",
        "<W3 (1 2 3) (9)>",
        43,
    ),
    (
        "W4",
        "<DEFINE W4 (A) #DECL ((A) LIST) <REPEAT () <SET A (1 !.A)> <RETURN .A>>>",
        "<W4 (9)>",
        24,
    ),
    # The one that USED to be wrong, and the reason this file exists.  MAPF
    # plus a free SET of an OUTER variable: the AGAIN state carries
    # SAVED-RET-FLAG, LOOP-REPEAT republishes it onto RETURN-ST after
    # LOOP-RESTORE has already stored it, and MERGE-SINGLE-RETURN stored it a
    # second time -- one instruction after the AC it names had been reloaded
    # with the loop pointer -- so A's slot ended each iteration holding the
    # list and <W5 (1 2 3) ()> answered (3) in 43 words.  The cause was OUR
    # SOURCE REVISION, not the engine: STORE-SAVED-ACS was missing the
    # <PUT .PTR ,CSTORED-SLOT T> every other archived revision has, and
    # era_compiler.stage() now repairs it.  42 words and (3 2 1), as MDL 55.
    (
        "W5",
        "<DEFINE W5 (FRM A) #DECL ((FRM A) LIST) "
        "<MAPF <> <FUNCTION (X) <SET A (.X !.A)>> .FRM> .A>",
        "<W5 (1 2 3) ()>",
        42,
    ),
    # PRE-ALLOC-VAR's shape, which for most of this project's life would not
    # compile at all: TOO-FEW-ARGUMENTS-SUPPLIED out of cacs SAVE-STATE, from a
    # SYMTAB orphaned in an AC's residue after its DATUM's type half collapsed
    # to a static type.  MERGE-SINGLE-RETURN's ELSE arm adds the symbol to the
    # residues its new datum names and never drops it from the ones it does
    # not; era_compiler.stage() supplies the complement.
    #
    # D0 is the minimal case -- SIX conditions, each with a compiling
    # counterexample (see tools/era_selfhost.py).  Note the DECL is one of
    # them: with ANY, or with S undeclared, this compiles either way, so the
    # DECL here is load-bearing and not decoration.
    (
        "D0",
        "<DEFINE D0 (F S) #DECL ((F S) LIST) <SET S (!.S)> "
        "<COND (T <MAPF <> <FUNCTION (X) <SET S (.X !.S)>> .F> .S)>>",
        "<D0 (1 2 3) (9)>",
        43,
    ),
    (
        "ZV3",
        '<DEFINE ZV3 (FRM SLOTS "OPTIONAL" (FIRST? <>)) '
        "#DECL ((FRM) LIST (SLOTS) LIST) "
        "<COND (<NOT .FIRST?> .SLOTS) (<SET SLOTS (!.SLOTS)> "
        "<MAPF <> <FUNCTION (X) <SET SLOTS (.X !.SLOTS)>> .FRM> .SLOTS)>>",
        "<ZV3 (1 2 3) (9) T>",
        58,
    ),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    """One staged era compiler for the whole module -- the load costs far more
    than the compiles, and each case installs its own FUNCTION."""
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ev = EC.load(root, verbose=False)
    return ip


@pytest.mark.parametrize("name,defn,call,era_words", CASES)
def test_compiled_loop_answers_what_the_interpreter_answers(era_image, name, defn, call, era_words):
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
        signal.alarm(900)
        _ev.apply_evaluated(ip, compile_fn, [atom])
    finally:
        signal.alarm(0)
    rsubr = ip.gvals.get((name, atom.oblist))
    assert getattr(rsubr, "type_name", None) == "RSUBR", "%s did not compile: %s" % (
        name,
        getattr(rsubr, "type_name", None),
    )

    assert run(call) == want, "%s: compiled answer differs from interpreted" % name
    # ...and when it is right, it is right the era's way, word for word
    words = list(list(rsubr.items)[0].items)
    assert len(words) == era_words, "%s: %d code words, MDL 55 emits %d" % (
        name,
        len(words),
        era_words,
    )
    # ZV3 is the only case here with "OPTIONAL", so it also carries the entry
    # vector whose SETZ was the last byte-level divergence from MDL 55
    # (tests/test_optional_entry_vector.py has the shape-by-shape battery).
    if "OPTIONAL" in defn:
        got = [w.value & ((1 << 36) - 1) for w in words[10:12]]
        assert got == [0o400015000016, 0o400015000014], (
            "%s: entry vector is %s, MDL 55 emits 400015000016 400015000014"
            % (name, " ".join("%012o" % w for w in got))
        )
