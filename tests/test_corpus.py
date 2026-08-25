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
    "defs.63",
    "lcf/makstr.7",
    "lcf/act1.38",
    "lcf/act1.37",
    "lcf/act3.13",
    "lcf/act2.27",
    "lcf/rooms.98",
    "rooms.99",
    "lcf/np.92",
    "np.93",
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
    """`zork` must be the vendored slice, never what sits beside the repo.

    This used to go through tools/_zorkpath, which searched ~/zork-archive
    BEFORE tests/zork -- so the tests that imported it passed only when some
    earlier test had already bound `zork`, and when they lost that race they
    exercised the external archive, or died on a version it happens not to
    carry.  Green by collection order.

    The shim is gone: `tests/zork` is a package and `tests/` is on sys.path
    under pytest and when a test is run as a script, so a plain `import zork`
    finds the slice.  What is worth asserting is that it does.
    """
    import os

    import zork

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    where = os.path.abspath(zork.__file__)
    assert where.startswith(os.path.join(root, "tests", "zork")), where
    # and the slice is complete enough to load a version
    from zork.versions import import_version_module
