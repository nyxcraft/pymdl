"""Phase 1 — read + round-trip the real Zork sources (standard-syntax files).

These exercise the reader/printer against ~13k lines of genuine 1977 MDL,
vendored under tests/zork -- so absence is a failure, not a skip (see below).
The game-specific ``{ }`` read-macro (only in dung.56) is a reader extension
and is intentionally not covered here.
"""
import os
import pytest

from pymdl import read_all, unparse

# the suite carries its own Zork: tests/zork/src.  This used to hunt for
# an external clone (~/zork-1-mdl), which made the tests depend on a
# directory outside the repo -- and skip, silently, when it moved.
ZORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zork", "src")

# files that use only standard MDL surface syntax (decrypted/plain only —
# the *z.* variants like act2z.27/dungz.56 are encrypted)
STD_FILES = [
    # paths as the SUITE's tree has them (tests/zork/src): the version's own
    # files at the top, the lcf/ ones below.  The external clone nested them
    # differently, which is one more thing that broke when it moved.
    "defs.63", "lcf/makstr.7", "lcf/act1.38", "lcf/act1.37",
    "lcf/act3.13", "lcf/act2.27",
    "lcf/rooms.98", "rooms.99", "lcf/np.92", "np.93",
]

# No skipif any more.  This used to skip when an external clone was absent,
# which meant the corpus went unparsed on any machine but one -- and said
# nothing when it did.  The files are in the repo; if they are missing the
# test should fail and say so.


@pytest.mark.parametrize("rel", STD_FILES)
def test_parse_and_roundtrip(rel):
    text = open(os.path.join(ZORK, rel), encoding="latin-1").read()
    objs = read_all(text)
    assert objs, f"{rel}: parsed nothing"
    # every top-level object must survive print -> read with STABLE text.
    # (Value identity is too strict for FLOATs since the era printer landed:
    # the era's own truncating print means read(".8") and read("0.79999998")
    # differ by an ulp, on the real MDL 55 too.  The era-meaningful
    # invariant is that the printed text is a fixed point.)
    for o in objs:
        t = unparse(o)
        assert unparse(read_all(t)[0]) == t


def test_dung_parses_with_brace_macro():
    """dung.56 fully parses now that #TYPE{...} -> <TYPE ...> is supported."""
    from pymdl import read_all, unparse
    text = open(os.path.join(ZORK, "dung.56"), encoding="latin-1").read()
    objs = read_all(text)
    assert len(objs) > 500
    # #ROOM {"WHOUS" ...} reads as the constructor call <ROOM "WHOUS" ...>
    assert any(unparse(o).startswith('<ROOM "WHOUS"') for o in objs)


def test_the_zork_slice_comes_from_the_repo_not_the_archive():
    """`zork` must bind to tests/zork, not to whatever sits beside the repo.

    tools/_zorkpath searched ~/zork-archive BEFORE the vendored slice, so the
    two tests that import it passed only when some earlier test had already
    bound `zork` -- and when they lost that race they exercised the external
    archive instead, or died on a version it happens not to carry
    (zork-1977-12-15 has no py/load.py).  Run either file alone and it failed;
    run the suite and it passed.  That is the worst kind of green.

    PYMDL_ZORK still overrides, which is how a tool asks for the full matrix
    that only the archive has.
    """
    import os
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, %r); import _zorkpath; import zork;"
         " print(zork.__file__)" % os.path.join(root, "tools")],
        capture_output=True, text=True,
        env=dict(os.environ, PYTHONPATH=os.path.join(root, "src")))
    assert r.returncode == 0, r.stderr
    where = r.stdout.strip()
    assert where.startswith(os.path.join(root, "tests", "zork")), where
