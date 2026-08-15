"""Phase 1 — read + round-trip the real Zork sources (standard-syntax files).

These exercise the reader/printer against ~13k lines of genuine 1977 MDL.
Skipped automatically if the zork-1 clone is not present (see docs/REFERENCES.md).
The game-specific ``{ }`` read-macro (only in dung.56) is a Phase-4 extension and
is intentionally not covered here.
"""
import os
import pytest

from pymdl import read_all, unparse

ZORK = next((p for p in (
    "/home/su-nkisseberth/zork-1-mdl/zork",      # MIT zork MDL clone (renamed 2026-07:
    "/home/su-nkisseberth/zork-1/zork",          #  ~/zork-1 now holds Infocom Zork I)
) if __import__("os").path.isdir(p)), "/home/su-nkisseberth/zork-1-mdl/zork")

# files that use only standard MDL surface syntax (decrypted/plain only —
# the *z.* variants like act2z.27/dungz.56 are encrypted)
STD_FILES = [
    "lcf/defs.63", "lcf/makstr.7", "lcf/act1.38", "lcf/act1.37",
    "lcf/act3.13", "act2.27",
    "lcf/rooms.98", "lcf/rooms.99", "lcf/np.92", "lcf/np.93",
]

pytestmark = pytest.mark.skipif(
    not os.path.isdir(ZORK), reason="zork-1 clone not present")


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
