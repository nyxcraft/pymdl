"""Boot-time state the SOURCE never assigns, because the era assigned it while
BUILDING the saved image.

Loading the source and playing it is not the same as running a SAVEd image, and
the difference is real state: some generations set `,VERS` only inside SAVE-IT, the
function that built the image.  Nobody in the era played a build that had not
been through it.
"""

import io

import pytest

from pymdl import eval as _ev
from pymdl import read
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
    assert 1 <= month.value <= 12  # the range MONTHS can be NTH'd with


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


def test_tell_is_the_eras_own_assembled_routine():
    """TELL is not Python here, and not MDL either: it is 1977 MIDAS.

    py/load.py performs the version README's step 2 -- <FILE-ASSEMBLE "TELL 3"
    "TELL NBIN"> -- so the era's own MDL assembler (the interpreted CODING
    package) turns tell.3 into PDP-10 code that runs on the in-process machine,
    with its <*CALL SIOT> serviced through the ITS layer.  There is no stand-in
    in the path.  A pymac TELL used to be, and its flag handling was WRONG in a
    way nobody could settle by reading: four sessions argued a full afternoon
    over whether argument 2 was a CRLF flag or padding.

    Executing the era's routine answers it, which is why the fourth assertion
    is here: argument 2 is discarded BY POSITION, whatever its type.  A
    stand-in that skipped "a bare T or <>" agreed on every call June actually
    makes and disagreed here -- and that is exactly the shape a generational
    mismatch hides in.
    """
    interp = _boot()
    assert unparse(_ev.evaluate(interp, read("<TYPE ,TELL>"))) == "RSUBR"

    def tell(src):
        interp.out = io.StringIO()
        _ev.evaluate(interp, read(src))
        return interp.out.getvalue()

    assert tell('<TELL "hello">') == "hello\r\n"  # and CR LF, from the era code
    assert tell('<TELL "a" T "b">') == "ab\r\n"
    assert tell('<TELL "a" <> "b">') == "ab\r\n"
    assert tell('<TELL "a" "b" "c" "d">') == "acd\r\n"  # position 2 dropped
