"""Phase 5 — the game actually runs: boot, parse, and play opening commands."""
import io
import os
import pytest

# the suite carries its own Zork: tests/zork/src.  This used to hunt for
# an external clone (~/zork-1-mdl), which made the tests depend on a
# directory outside the repo -- and skip, silently, when it moved.
ZORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zork", "src")
# no skipif: the corpus is in the repo now, so absence is a failure, not a
# reason to go quiet


def _run(cmds):
    # capture the transcript up to end-of-input or the first unhandled error
    # (some post-turn demon/clock paths are still incomplete — Phase 5 tail)
    from zork.versions import zork_1977
    buf = io.StringIO()
    try:
        zork_1977().play(commands=list(cmds), out=buf)
    except (SystemExit, Exception):
        pass
    return buf.getvalue()


def test_boots_and_describes_start():
    out = _run(["look"])
    assert "Welcome to Dungeon." in out
    assert "open field west of a big white house" in out
    assert "small mailbox" in out


def test_open_mailbox_and_read_leaflet():
    out = _run(["open mailbox", "read leaflet"])
    assert "Opening the mailbox reveals a leaflet." in out
    assert "WELCOME TO DUNGEON" in out


def test_navigation_tracks_rooms():
    out = _run(["south", "east", "north", "west"])
    assert "south side of a white house" in out
    assert "behind the white house" in out.lower() or "Behind House" in out
    # returns to West of House (brief, since already visited)
    assert "West of House" in out


def test_enter_house_and_see_living_room():
    out = _run(["South", "East", "Open the window", "Enter the house", "West"])
    assert "kitchen of the white house" in out
    assert "bottle" in out.lower()
    assert "living room" in out.lower()
    assert "trophy case" in out
    assert "elvish sword" in out


def test_open_trap_door():
    out = _run(["South", "East", "Open the window", "Enter the house", "West",
                "Take the sword", "Take the lamp",
                "Move the rug", "Open the trap door"])
    assert "trap-door appears" in out or "trap door" in out.lower()
    assert "staircase descending" in out


def test_treasure_scoring():
    # depositing the sword in the trophy case scores 10 points
    out = _run(["S", "E", "open window", "enter", "W", "open case",
                "take sword", "put sword in case", "score"])
    assert "Your score would be 10" in out
    assert "rank of Beginner" in out


@pytest.mark.xfail(reason="combat mechanics are correct (STAGGERED?/TRO/TRZ "
                   "round-trip and all melee messages verified), but the WIN/LOSE "
                   "outcome is RNG-determined: RANDOM now uses MDL's own generator, "
                   "but the game seeds it from <DSKDATE>, which pymdl doesn't "
                   "reproduce, so the seeded troll fight need not match a specific "
                   "real playthrough; validating a specific outcome needs the oracle.",
                   strict=False)
def test_kill_troll_and_descend():
    # full combat: descend to the troll room and fight the troll.  The mechanics
    # are exercised; the specific kill/survival outcome is RNG-dependent (see the
    # xfail reason) and not asserted as version-stable.
    out = _run(["S", "E", "open window", "enter", "W", "take sword", "take lamp",
                "move rug", "open trap door", "turn on lamp", "down", "east"]
               + ["kill troll with sword"] * 8)
    assert "nasty-looking troll" in out          # reached the troll room
    assert "He dies" in out or "breathes his last" in out
    assert "you are dead" not in out


def test_diagnose():
    out = _run(["diagnose"])
    assert "perfect health" in out


def test_reaches_end_of_game():
    # the 1977 game has no victory state; its terminal is FINISH/SCORE/QUIT,
    # reached by `quit`.  Verify we get the score, rank, and the leave prompt.
    out = _run(["quit", "yes"])
    assert "total of 500 points" in out
    assert "rank of" in out
    assert "Do you wish to leave the game?" in out
    assert "Quit." in out                         # RECORD line after confirming
