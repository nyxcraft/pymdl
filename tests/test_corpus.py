"""Phase 1 — read + round-trip the real Zork sources (standard-syntax files).

These exercise the reader/printer against ~13k lines of genuine 1977 MDL.
Skipped automatically if the zork-1 clone is not present (see docs/REFERENCES.md).
The game-specific ``{ }`` read-macro (only in dung.56) is a Phase-4 extension and
is intentionally not covered here.
"""
import os
import pytest

from pymdl import read_all, unparse

ZORK = "/home/su-nkisseberth/zork-1/zork"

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
    # every top-level object must survive print -> read unchanged
    for o in objs:
        assert read_all(unparse(o))[0] == o


def test_dung_uses_deferred_macro():
    """dung.56 should parse up to the first '{' game read-macro, then stop."""
    from pymdl import Reader, ReadError
    text = open(os.path.join(ZORK, "dung.56"), encoding="latin-1").read()
    r = Reader(text)
    n = 0
    with pytest.raises(ReadError, match="Phase-4 game extension"):
        while not r.at_end():
            r.read()
            n += 1
    assert n > 0
