"""`<PUT s n <+ x <n s>>>` clobbers in place with ADDB when the operand's AC may
be munged -- and an AC whose variables are all STORED may be.

spcgen's SPEC-GEN decides that.  The archive has two texts of it: the 1977
one refuses whenever the AC still names a variable, and the 55-era tape's
(7005401/compil/spcgen.7) also accepts an AC whose variables are all stored,
which the operand of a + always is.  MDL 55's binary does the latter.  Ours
carried the 1977 text, so mdllib's CUP+ came out ADDM where the era has ADDB
-- one word in 81 -- and, because that text never SET PUT-COMMON-DAT on the
path, the compile actually died reading it.  compil/CHANGES.md has the diff.

The counts are MDL 55's (tools/era_oracle.py CU3..CU9, word-for-word its).
CU4 is the one that was wrong; the rest are the arms around it that were
already right and must stay so.  A NEWTYPE with the editor's element DECL is
load-bearing: with a plain NEWTYPE (CU3) the path is different and the 1977
text was already identical.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

NT = "<NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>>"
CASES = [
    (
        "CU4",
        "<DEFINE CU4 (LOC POS AMT) #DECL ((LOC) LOCATIVE (POS AMT) FIX) "
        "<COND (<G? .AMT 0> <MAPF <> <FUNCTION (C) #DECL ((C) CURSR4) "
        "<COND (<G? <2 .C> .POS> <PUT .C 2 <+ .AMT <2 .C>>>)>> "
        "<REST <GET .LOC CURSR4 '(T)>>>)>>",
        81,
    ),
    ("CU5", "<DEFINE CU5 (C) #DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>>", 17),
    ("CU6", "<DEFINE CU6 (C) #DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>> 0>", 18),
    (
        "CU7",
        "<DEFINE CU7 (L) #DECL ((L) <LIST [REST CURSR4]>) <MAPF <> <FUNCTION (C) "
        "#DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>> <REST .L>>>",
        30,
    ),
    (
        "CU8",
        "<DEFINE CU8 (L) #DECL ((L) <LIST [REST CURSR4]>) <MAPF ,LIST <FUNCTION (C) "
        "#DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>> <REST .L>>>",
        53,
    ),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    from pymdl import eval as _ev
    from pymdl.reader import Reader

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ = EC.load(root, verbose=False)
    _ev.evaluate(ip, Reader(NT, ip).read())
    return ip


@pytest.mark.parametrize("name,defn,era_words", CASES)
def test_in_place_put_matches_mdl55_word_count(era_image, name, defn, era_words):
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
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])  # CU4 used to RAISE here
    finally:
        signal.alarm(0)
    r = ip.gvals.get((name, atom.oblist))
    assert getattr(r, "type_name", None) == "RSUBR", "%s did not compile" % name
    words = [x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)]
    assert len(words) == era_words, "%s: %d words, MDL 55 has %d" % (name, len(words), era_words)
    if name == "CU4":
        # the one word: ADDB D,3(E), opcode 273, not ADDM's 272
        assert any(w >> 27 == 0o273 for w in words), "no ADDB in CU4 -- the 1977 SPEC-GEN again"
