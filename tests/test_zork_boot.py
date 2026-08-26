"""Boot-time state the SOURCE never assigns, because the era assigned it while
BUILDING the saved image.

Loading the source and playing it is not the same as running a SAVEd image, and
the difference is real state: 1977-12-15 sets `,VERS` only inside SAVE-IT, the
function that built the image.  Nobody in the era played a build that had not
been through it.
"""

import io

import pytest

from pymdl import eval as _ev
from pymdl import read
from pymdl import types as T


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
    assert 1 <= month.value <= 12  # the range MONTHS can be NTH'd with


def test_vers_is_assigned_after_a_boot():
    """rooms.99 GDECLs VERS as a STRING and assigns it only in SAVE-IT, so a
    source boot left it bound-but-unassigned and `,VERS` faulted."""
    interp = _boot()
    assert interp.gassigned("VERS")
    v = interp.gval("VERS")
    assert isinstance(v, T.String) and v.value  # the GDECL says STRING
    # and it is the game's own value, from the game's own FUNCTION
    assert v.value == _ev.evaluate(interp, read("<REMARKABLY-DISGUSTING-CODE>")).value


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
    assert " at " in out  # "<month> <day> at <h>:<mm> <AM/PM>"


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
    assert b == c  # stable within a session
    assert _ev.evaluate(pin_dskdate(_boot()), read("<DSKDATE>")).value == b
    assert a != b  # and not the live clock


def test_tell_treats_bare_t_and_false_as_crlf_flags_not_text():
    """A bare T or <> in TELL's flag position used to be PRINC'd, so play read

        > turn on lamp
        The Tlamp is now on.

    and a <>-flagged TELL put "#FALSE ()" in the middle of the prose.  Reported
    from live play by the zork-player session (7 <>-flag sites in the June 1977
    tree, 3 bare-T sites in July); it survived TELL moving out of the engine in
    143209c, because that relocated the code and not the defect.

    They are dropped and change nothing else -- in particular <> does NOT
    suppress the trailing CRLF, which an earlier version of this fix had it
    do and which would have dropped a newline the June/July assembler emits
    unconditionally.

    TELL is generational, and the conventions are disjoint, which is why one
    routine serves both.  A census of all 1033 bracket-matched <TELL> forms
    under tests/zork: 294 carry a FIX in argument 2 (201 ones, 87 zeros, 6
    twos), almost all in ERA files, so the mask this pymac implements is this
    corpus's real convention -- not an unreachable leftover.  T and <> appear
    in argument 2 exactly twice each and both are in the pymac itself; no
    source here passes either.  June and July do, declaring argument 2
    <OR ATOM FALSE> and never reading it, so dropping the value is right for
    them and free here.

    <TELL "a" T "c" "d"> -> 'acd' is worth pinning because it is where the
    two readings coincide: the 1977 routine skips argument 2 by POSITION, and
    since its DECL makes that slot <OR ATOM FALSE> -- never a STRING -- every
    call it permits is one where "skip position 2" and "drop T or <>" agree.
    """
    interp = _boot()
    for src, want in (
        ('<TELL "a" "b">', "ab\n"),  # default is POST-CRLF
        ('<TELL "a" T "b">', "ab\n"),  # T: dropped, CRLF untouched
        ('<TELL "a" <> "b">', "ab\n"),  # <>: dropped, and the newline SURVIVES
        ('<TELL "a" T "c" "d">', "acd\n"),  # same as skipping position 2
        ('<TELL "x" 0>', "x"),  # the FIX bits still work
        ('<TELL "x" 1>', "x\n"),
        ('<TELL "x" 2>', "\nx"),
    ):
        interp.out = io.StringIO()
        _ev.evaluate(interp, read(src))
        assert interp.out.getvalue() == want, src
