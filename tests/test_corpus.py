"""Phase 1 — read + round-trip the real Zork sources (standard-syntax files).

These exercise the reader/printer against ~13k lines of genuine 1977 MDL,
vendored under tests/zork -- so absence is a failure, not a skip (see below).
The ``{ }`` read-macro has its own test below, synthetically: the file that
used it (dung.56) belonged to 1977-12-15 and is no longer carried.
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
    # zork-1977-06-12's own four MDL units plus foo.  The tree is flat: this
    # generation has no lcf/ subdir and no version-numbered extensions, which
    # is why the December list (defs.63, lcf/act1.37, rooms.99 ...) is gone.
    "defs.mud",
    "rooms.mud",
    "mazer.mud",
    "aact.mud",
    "foo.mud",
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
    # Every top-level object must survive print -> read with STABLE text --
    # measured from the ERA'S OWN printed form, not from the source literal.
    #
    # The distinction is a FLOAT one and June's rooms.mud is where it bites.
    # The era's print algorithm truncates to 8 significant digits (print.mcr334
    # PFLOAT, oracle-verified against MDL 55), so a source `0.8` prints as
    # `0.79999999`, and the nearest 36-bit float to THAT text is one ulp below
    # 0.8 -- which prints `0.79999998`.  The real MDL 55 does the same thing:
    # truncating output is lossy, so the era did not round-trip floats either.
    # An arbitrary source literal is therefore not a fixed point, and asserting
    # that it is would be asserting something the era never did.  What IS a
    # fixed point is the era's printed form: print once to get there, and from
    # then on the text never moves again.  Structure, ATOMs and STRINGs are
    # exact from the first print, so this loses nothing for them.
    for o in objs:
        era_form = unparse(read_all(unparse(o))[0])
        assert unparse(read_all(era_form)[0]) == era_form


def test_the_brace_read_macro_still_reads():
    """``#TYPE{...}`` -> ``<TYPE ...>``, a reader extension the game used.

    This used to read dung.56, which was 1977-12-15's and is not in the tree
    any more -- 1977-06-12 uses the brace form nowhere (checked: no file has
    a `#TYPE{`).  The READER FEATURE is pymdl's either way, so it keeps a test;
    what it loses is the 500-object corpus file behind it, and pretending
    otherwise by pointing this at a June file would have tested nothing.
    """
    from pymdl import read_all, unparse

    objs = read_all('#ROOM{"WHOUS" "West of House" 5} #EXIT{"NORTH" "NHOUS"}')
    assert [unparse(o) for o in objs] == [
        '<ROOM "WHOUS" "West of House" 5>',
        '<EXIT "NORTH" "NHOUS">',
    ]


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
