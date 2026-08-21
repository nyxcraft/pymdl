"""Suite-wide settings.

**Pin the clock.**  1977 Zork's START does `<RANDOM <CHTYPE <DSKDATE> FIX>>` --
it seeds its RNG from the clock -- so once `<DSKDATE>` became real (it had been
stubbed to 0, i.e. a constant seed) every test that PLAYS the game became
nondeterministic.  `test_phase5.py::test_navigation_tracks_rooms` caught it by
failing about one run in five.

Pinning here rather than in each test means a harness cannot forget, and it
covers every game version's `play()` at once.  Tests that want the live clock
(`test_zork_boot.py`'s date assertions) clear it explicitly.
"""
import os

# a fixed epoch, so the seed -- and therefore every combat roll, maze shuffle
# and thief move -- is the same on every run
os.environ.setdefault("PYMDL_DSKDATE", str(
    ((2017 - 1900) << 27) | (7 << 23) | (14 << 18) | 0))


import pytest

# Files that must NOT run under PYMDL_PYCOMPILE_ALL, and why.  Without this the
# compile-everything bar reports 118 failures that say nothing about the
# compiler:
#
#   test_pycomp / test_embed -- SELF-REFERENTIAL.  They compile a FUNCTION
#     themselves and compare it against an interpreted one; with the global hook
#     on, the "interpreted" side is compiled too, so the differential compares
#     compiled with compiled and the refusal tests are handed RSUBRs (88 of the
#     failures were literally `Unsupported: not a FUNCTION`).
#
#   test_mudbug, test_control_stack -- BY DESIGN.  Compiled code publishes ONE
#     opaque frame instead of a frame per evaluated form, so it is not steppable
#     by DEBUGR and the frame chain a walk reports is legitimately different
#     ('G [a]' where the interpreter shows 'EVAL [<+ .X 1>]').  That is round
#     50's documented divergence and the reason the era could not step compiled
#     code either -- these tests are about the INTERPRETER's control stack, so
#     compiling everything underneath them measures nothing.
_NO_PYCOMPILE = ("test_pycomp.py", "test_embed.py", "test_mudbug.py",
                 "test_control_stack.py")


@pytest.fixture(autouse=True)
def _pycompile_exemptions(request, monkeypatch):
    if request.node.path.name in _NO_PYCOMPILE:
        monkeypatch.delenv("PYMDL_PYCOMPILE_ALL", raising=False)


# The era helper binaries (CLR;BYTER NBIN, MUDDLE;RAND NBIN, ...) are PDP-10
# machine code and are vendored NOWHERE: this project is a Python MDL, so the
# tree holds Python and MDL only.  A run that wants them points
# PYMDL_PDP10_DATA at an archive; the tests that need era artifacts skip when
# there is none.
# era material is vendored NOWHERE; point at an archive if one is present
_corpus = os.path.expanduser("~/mdl-1971-1987/mdl/9006255")
if os.path.isdir(_corpus):
    os.environ.setdefault("PYMDL_PDP10_DATA", _corpus)
