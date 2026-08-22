"""Where the vendored era artifacts live.

The suite used to reach into ~/mdl-1971-1987 (and ~/muddle, and ~/zsystem)
for the era binaries it loads: FBINs, NBINs, SAVEs, the release-55 symbol
table, the interpreter image.  That made most of these tests silently SKIP
on any machine without a copy of the archive -- the suite looked green while
testing a fraction of what it claims to.

tests/data/era holds those inputs now, mirroring the archive's own layout so
a path in a test still reads like the era pathname it stands for.  They are
era artifacts, not build products: MIT compiled them, nothing here can
regenerate them, and they are inputs to a test exactly as dfl.fbin always
was.  MANIFEST.tsv records where each one came from.

Nothing under tests/ reads outside the repo any more, and no test skips for
a missing corpus.  What keeps the copies honest is MANIFEST.tsv: a sha1 per
file, written when it was taken from the tape and content-matched against
it.  test_era_binaries checks every file against its row, both directions --
a changed file with a stale sha, and a file with no row at all.

The full tape comparison still exists as a tool, for anyone holding an
archive: tools/vendor_era_data.py --verify and tools/mdl_manifest.py
--check.  It runs when material is vendored, not on every test run.
"""
import os

ERA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "era")
ARCHIVE = os.path.join(ERA, "mdl")                  # ~/mdl-1971-1987/mdl
MUDDLE = os.path.join(ERA, "muddle", "<mdl.comp>")  # ~/muddle/<mdl.comp>
ZSYSTEM = os.path.join(ERA, "zsystem")              # zsystem/src/zsystem
