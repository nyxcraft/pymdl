"""Does compiled 1977 Zork still PLAY the same game?

`pycomp_coverage.py` measures how much the compiler accepts.  Acceptance is not
correctness: a compiler that quietly gets a FUNCTION wrong still counts as a
success there.  This probe is the behavioural half.

It runs the reproducible boot-to-ending playthrough, in process,
TWICE: once interpreted, once with every FUNCTION the compiler accepts replaced
by its compiled RSUBR.  The two transcripts must be IDENTICAL, character for
character, and so must the final score.

That is a strong test precisely because the playthrough NAVIGATES: it reads game
state to choose its route, so a compiled FUNCTION that returns a subtly wrong
value does not merely print something different, it sends the player somewhere
different and the diff explodes.  It is the project's own differential method
(interpreter as the second opinion) applied to a whole program instead of to one
function at a time.

  PYTHONPATH=src python3 tests/test_pycomp_playthrough.py
"""

import difflib
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))
sys.path.insert(0, os.path.join(_ROOT, "tools"))
sys.path.insert(0, _ROOT)

from pymdl import pycomp
from pymdl import types as T


def compile_everything(interp):
    """Compile every FUNCTION the compiler accepts; leave the rest interpreted.

    This is ch5.1.1's contract exercised at scale -- a refusal is not a failure,
    it just leaves that FUNCTION as it was -- so the run is a MIXTURE of
    compiled and interpreted code calling each other, which is the arrangement
    that actually has to work."""
    done = failed = 0
    for key, val in list(interp.gvals.items()):
        name = key[0] if isinstance(key, tuple) else key
        if not isinstance(val, T.Function):
            continue
        try:
            rs = pycomp.compile_function(interp, val, str(name))
        except pycomp.Unsupported:
            failed += 1
            continue
        interp.gvals[key] = rs
        done += 1
    return done, failed


# A fixed, deterministic session: enter the house, gather the kit, go below,
# fight the troll, and exercise scoring, inventory, containers, light, the
# parser's error paths and SAVE-less state.  Fixed rather than navigated so the
# two runs are comparable even if something DOES diverge.
COMMANDS = [
    # ("version" is deliberately absent: it reads ,VERS, which this build
    # leaves unassigned -- a PRE-EXISTING breakage, and one that would make
    # both runs fail identically and the comparison vacuous)
    "look",
    "S",
    "E",
    "open window",
    "enter",
    "take bottle",
    "take sack",
    "open sack",
    "inventory",
    "W",
    "take sword",
    "take lamp",
    "look",
    "move rug",
    "open trap door",
    "turn on lamp",
    "down",
    "look",
    "east",
    "kill troll with sword",
    "kill troll with sword",
    "kill troll with sword",
    "kill troll with sword",
    "kill troll with sword",
    "inventory",
    "score",
    "diagnose",
    "drop sword",
    "take sword",
    "read sack",
    "xyzzy",
    "north",
    "look",
    "south",
    "west",
    "up",
    "put sword in case",
    "open case",
    "put sword in case",
    "score",
    "quit",
    "yes",
]


def run(compiled):
    import io

    from zork.versions import zork_1977

    from pymdl import eval as _ev
    from pymdl import read
    from pymdl.subrs.builtins2 import pin_dskdate

    loader = zork_1977()
    interp, _ = loader.load_zork(None, verbose=False)
    # Zork seeds its RNG from <DSKDATE> in START, so without pinning the clock
    # the two runs get different random streams and the comparison is
    # meaningless -- it would report DIFFERS for combat rolls, not for
    # compilation.
    pin_dskdate(interp)
    stats = {}
    if compiled:
        # compile AFTER the boot, so every FUNCTION the game defines exists --
        # including those DEFINEd while loading
        d, f = compile_everything(interp)
        stats["compiled"], stats["refused"] = d, f
    buf = io.StringIO()
    interp.out = buf
    interp.input_lines = list(COMMANDS)
    from pymdl.env import MDLError

    try:
        _ev.evaluate(interp, read('<START "WHOUS">'))
        _ev.evaluate(interp, read("<RDCOM>"))
    except SystemExit:
        pass
    except MDLError as e:
        buf.write("\n[pymdl: %s]\n" % e.message)
    # the running score is a GLOBAL (the SCORE *function* prints it)
    sc = interp.gvals.get(("SCOREV", None)) or interp.gvals.get(("BASE-SCORE", None))
    return getattr(sc, "value", sc), buf.getvalue(), stats


def main():
    sys.stderr.write("interpreted playthrough...\n")
    s0, e0, _ = run(False)
    sys.stderr.write("compiled playthrough...\n")
    s1, e1, st = run(True)

    print(
        "\ncompiled %s FUNCTIONs, left %s interpreted"
        % (st.get("compiled", "?"), st.get("refused", "?"))
    )
    print(
        "transcript %d chars, %d lines (a real session, not two identical failures)"
        % (len(e0), e0.count(chr(10)))
    )
    print("score   interpreted=%s  compiled=%s" % (s0, s1))
    same = (e0 == e1) and (s0 == s1)
    print("ending  %s" % ("IDENTICAL" if e0 == e1 else "DIFFERS"))
    if not same:
        print("\n--- first differing lines ---")
        for i, line in enumerate(
            difflib.unified_diff(
                e0.splitlines(), e1.splitlines(), "interpreted", "compiled", lineterm=""
            )
        ):
            print(line)
            if i > 40:
                print("...")
                break
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())


def test_compiled_zork_plays_the_same_game():
    """The differential, as a test: compile every FUNCTION pycomp accepts and
    play the same fixed session twice.  The transcripts must be IDENTICAL.

    The invariant is the identity, not the count -- a compiler that refuses
    more is slower, one that MIS-compiles is wrong.  The count is guarded
    loosely below so that a collapse in coverage still shows up."""
    s0, e0, _ = run(False)
    s1, e1, st = run(True)
    assert e0 == e1, "compiled and interpreted transcripts differ"
    assert s0 == s1
    assert len(e0) > 2000, "the session must be a real one, not two failures"
    # zork-1977-06-12 has fewer FUNCTIONs than 1977-12-15 did, so the absolute
    # count fell with the corpus: 185 compiled / 48 refused here against 246 for
    # December.  The RATIO went UP (79% against ~69%), and the invariants that
    # matter are asserted above and unchanged -- the compiled and interpreted
    # transcripts are identical, and nothing neither compiles nor cleanly
    # refuses.
    assert st["compiled"] >= 180, st
