"""Boot-time state the SOURCE never assigns, because the era assigned it while
BUILDING the saved image.

Loading the source and playing it is not the same as running a SAVEd image, and
the difference is real state: 1977-12-15 sets `,VERS` only inside SAVE-IT, the
function that built the image.  Nobody in the era played a build that had not
been through it.
"""
import io

import pytest

from pymdl import read
from pymdl import eval as _ev
from pymdl import types as T
from pymdl.printer import unparse


@pytest.fixture
def live_clock(monkeypatch):
    """Undo conftest's process-wide pin: these tests are ABOUT the real clock."""
    monkeypatch.delenv("PYMDL_DSKDATE", raising=False)


def _boot():
    from zork.versions import zork_1977
    interp, _ = zork_1977().load_zork(None, verbose=False)
    interp.out = io.StringIO()
    return interp


def test_dskdate_decodes_to_a_real_month_and_day(live_clock):
    """<DSKDATE> was a stub returning 0.  `Fix(0)` typechecks and satisfies
    <PRIMTYPE WORD>, so it flowed through GETBITS without complaint and failed
    several layers away as an out-of-bounds NTH inside a GAME function -- a stub
    with a plausible return value being worse than a missing one.

    Checked through the game's own accessor rather than by re-deriving the bit
    layout here, which would just restate the implementation."""
    import time
    interp = _boot()
    word = _ev.evaluate(interp, read("<DSKDATE>"))
    assert isinstance(word, T.Fix)
    month = _ev.evaluate(interp, read("<CHTYPE <GETBITS <DSKDATE> <BITS 4 23>> FIX>"))
    day = _ev.evaluate(interp, read("<CHTYPE <GETBITS <DSKDATE> <BITS 5 18>> FIX>"))
    now = time.localtime()
    assert month.value == now.tm_mon
    assert day.value == now.tm_mday
    assert 1 <= month.value <= 12          # the range MONTHS can be NTH'd with


def test_vers_is_assigned_after_a_boot():
    """rooms.99 GDECLs VERS as a STRING and assigns it only in SAVE-IT, so a
    source boot left it bound-but-unassigned and `,VERS` faulted."""
    interp = _boot()
    assert interp.gassigned("VERS")
    v = interp.gval("VERS")
    assert isinstance(v, T.String) and v.value        # the GDECL says STRING
    # and it is the game's own value, from the game's own FUNCTION
    assert v.value == _ev.evaluate(
        interp, read("<REMARKABLY-DISGUSTING-CODE>")).value


def test_the_version_command_prints_instead_of_faulting():
    """The observable: <DEFINE VERSION () <TELL ,VERS>>.  Before, this printed
    the game's generic 'you seem to have encountered an error' apology and ended
    the session."""
    from zork.versions import zork_1977
    buf = io.StringIO()
    try:
        zork_1977().play(commands=["version", "quit", "yes"], out=buf)
    except SystemExit:
        pass
    out = buf.getvalue()
    assert "This version created" in out
    assert "encountered an error" not in out


def test_the_ending_banner_carries_a_real_date():
    """A second observable of the same stub, which nothing pointed at from here:
    the quit banner printed 'unknown' and 'Played for 0 seconds'."""
    from zork.versions import zork_1977
    buf = io.StringIO()
    try:
        zork_1977().play(commands=["quit", "yes"], out=buf)
    except SystemExit:
        pass
    out = buf.getvalue()
    assert "unknown" not in out
    assert " at " in out                   # "<month> <day> at <h>:<mm> <AM/PM>"


def test_the_rng_is_clock_seeded_and_can_be_pinned(live_clock):
    """1977 Zork's START does `<RANDOM <CHTYPE <DSKDATE> FIX>>`, so play varies
    run to run -- as it did in 1977.  pymdl's old reproducibility was an
    ARTIFACT of DSKDATE being stubbed to 0, i.e. a constant seed.

    So determinism is now something a harness ASKS for.  This pins the two
    halves of that: an unpinned interpreter's DSKDATE moves, a pinned one's does
    not, and pinning gives the same value every time (it must not be
    time.time())."""
    from pymdl.subrs.builtins2 import pin_dskdate
    live = _boot()
    a = _ev.evaluate(live, read("<DSKDATE>")).value
    pinned = pin_dskdate(_boot())
    b = _ev.evaluate(pinned, read("<DSKDATE>")).value
    c = _ev.evaluate(pinned, read("<DSKDATE>")).value
    assert b == c                                  # stable within a session
    assert _ev.evaluate(pin_dskdate(_boot()), read("<DSKDATE>")).value == b
    assert a != b                                  # and not the live clock
