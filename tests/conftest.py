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
from eradata import ARCHIVE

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
#   test_pycomp_coverage / test_pycomp_playthrough -- SELF-REFERENTIAL for the
#     same reason.  Coverage offers the compiler every FUNCTION Zork defines
#     and counts refusals; playthrough runs the game twice, interpreted and
#     compiled, and demands identical transcripts.  With the global hook on,
#     the "interpreted" side is compiled too and the differential compares
#     compiled with compiled -- it would pass while measuring nothing.
_NO_PYCOMPILE = ("test_pycomp.py", "test_embed.py", "test_mudbug.py",
                 "test_control_stack.py", "test_pycomp_coverage.py",
                 "test_pycomp_playthrough.py")


#   A single test can exempt itself with @pytest.mark.no_pycompile, for the
#   case where the file is otherwise a fair bar and one test is ABOUT a
#   property compiling legitimately changes.


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "no_pycompile: this test measures something PYMDL_PYCOMPILE_ALL "
        "legitimately changes; run it interpreted")


@pytest.fixture(autouse=True)
def _pycompile_exemptions(request, monkeypatch):
    if (request.node.path.name in _NO_PYCOMPILE
            or request.node.get_closest_marker("no_pycompile")):
        monkeypatch.delenv("PYMDL_PYCOMPILE_ALL", raising=False)


# The era helper binaries (CLR;BYTER NBIN, MUDDLE;RAND NBIN, ...) are PDP-10
# machine code.  src/ still holds Python and MDL only -- the package ships no
# binaries -- but these are test INPUTS, and nothing here can regenerate them,
# so they are vendored under tests/data/era (see tests/eradata.py) and this
# always resolves.  The tests that need them no longer skip.
_corpus = os.path.join(ARCHIVE, "9006255")
if os.path.isdir(_corpus):
    os.environ.setdefault("PYMDL_PDP10_DATA", _corpus)


# The shipped system library (PS:<MDLLIB> / LIBMUD;) is a BUILD OUTPUT, not a
# checked-in artifact: `tools/build_mdllib.py` runs the AUTHENTIC LUP over the
# package sources -- mudbug/ for the era debug tools, mprog/ for pymdl's own
# library packages -- and installs a copy of each beside a real .nlib/.dat
# pair, which is the ch4.1.10 workflow ("the PACKAGE's object file should be
# copied to the appropriate library directory ... and the library pointed at
# that copy").  Nothing in mdllib/ is original, so nothing there is tracked.
#
# pymdl RUNS without it -- USE falls through to the package sources -- but
# four tests want the real thing, because the library is what makes USE go
# through the era's own ENTRY-FIND (4.1.2) and DEFER-FIND (4.1.3) rather than
# pymdl's fallbacks.  So build it once when it is missing (~40s), which also
# gives LUP the only end-to-end exercise it gets.
@pytest.fixture(scope="session", autouse=True)
def _system_library():
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nlib = os.path.join(root, "src", "pymdl", "mdl", "mdllib", "libmud.nlib")
    if os.path.isfile(nlib):
        return
    env = dict(os.environ, PYTHONPATH=os.path.join(root, "src"))
    subprocess.run([sys.executable, os.path.join(root, "tools", "build_mdllib.py")],
                   cwd=root, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
