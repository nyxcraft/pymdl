"""Phase 5 -- the game actually runs: boot, parse, and play opening commands.

The corpus is zork-1977-06-12 now, and SIX tests were removed with the
generation rather than re-pointed: mailbox/leaflet, living room, trap door,
treasure scoring, the troll, and diagnose.  None of that content exists in
June -- "open mailbox" and "diagnose" both answer "I don't know that word."
or "I don't know how to do that." -- so there was nothing to re-point them AT.
Reverse-engineering a June walkthrough to replace them is ~/zork-mdl's job,
not this repo's; here the game is a frozen test CORPUS.

What they exercised of PYMDL -- the reader, the parser, movement, TELL's
output, scoring, and the FINISH/QUIT character read -- is still covered by
what remains, and the assembled-TELL test in test_zork_boot is stronger than
anything here was.  Recorded rather than quietly dropped so the coverage
change is visible.
"""

import io
import os

# the suite carries its own Zork: tests/zork/src.  This used to hunt for
# an external clone (~/zork-1-mdl), which made the tests depend on a
# directory outside the repo -- and skip, silently, when it moved.
ZORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zork", "src")
# no skipif: the corpus is in the repo now, so absence is a failure, not a
# reason to go quiet


def _run(cmds, pin=False):
    # capture the transcript up to end-of-input or the first unhandled error
    # (some post-turn demon/clock paths are still incomplete — Phase 5 tail)
    #
    # pin=True pins DSKDATE before START runs, which pins the seed START feeds
    # to RANDOM -- see test_zork_boot's test_the_rng_is_clock_seeded_and_can_be
    # _pinned.  Anything whose outcome the RNG decides needs it; the transcript
    # is then byte-identical run to run (measured over five runs).
    from zork.versions import zork_1977

    m = zork_1977()
    buf = io.StringIO()
    interp = None
    if pin:
        from pymdl.subrs.builtins2 import pin_dskdate

        interp, _ = m.load_zork(None, verbose=False)
        pin_dskdate(interp)
    try:
        m.play(commands=list(cmds), interp=interp, out=buf)
    except (SystemExit, Exception):
        pass
    return buf.getvalue()


def test_boots_and_describes_start():
    out = _run(["look"])
    # June greets with "adventure", not December's "Dungeon", and there is no
    # mailbox in the field
    assert "Welcome to adventure." in out
    assert "open field west of a big white house" in out
    assert "closed, locked" in out


def test_navigation_tracks_rooms():
    out = _run(["south", "east", "north", "west"])
    assert "south side of a white house" in out
    assert "behind the white house" in out.lower() or "Behind House" in out
    # returns to West of House (brief, since already visited)
    assert "West of House" in out


def test_reaches_end_of_game():
    # the 1977 game has no victory state; its terminal is FINISH/SCORE/QUIT,
    # reached by `quit`.  Verify we get the score, rank, and the leave prompt.
    out = _run(["quit", "y"])
    assert "total of 285 points" in out  # June's maximum; December's was 500
    assert "rank of" in out
    assert "Do you wish to leave the game?" in out
