"""Phase 4 — load the full 1977 MDL Zork source into the interpreter."""

import os

from pymdl import evaluate, read_all, unparse

# the suite carries its own Zork: tests/zork/src.  This used to hunt for
# an external clone (~/zork-1-mdl), which made the tests depend on a
# directory outside the repo -- and skip, silently, when it moved.
ZORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zork", "src")
# no skipif: the corpus is in the repo now, so absence is a failure, not a
# reason to go quiet


def _load():
    from zork.versions import zork_1977

    return zork_1977().load_zork(verbose=False)


def test_all_files_load_fully():
    """Every high-level form in all loaded files must evaluate without error.

    Report rows are (name, ok|status, total, asm, first_err); rows whose 2nd
    field is a status string (prim->'shims', tell->'pymac') have no forms."""
    ip, report = _load()
    for name, ok, total, asm, err in report:
        if not isinstance(ok, int):
            continue
        assert ok == total, f"{name}: {ok}/{total} ({err})"


def test_world_is_populated():
    """zork-1977-06-12's world, which is SMALLER than 1977-12-15's was: 80
    rooms against >100, 114 object atoms against >200, 117 words against >200.
    June is the earlier game -- no mailbox, no sword, no diagnose -- so these
    bounds went down when the corpus changed generation, and that is the
    corpus being honest rather than the loader losing anything (every unit
    loads 100%: 90/90, 52/52, 22/22, 46/46, 485/485)."""
    ip, _ = _load()
    assert len(ip.oblists["ROOMS"].table) >= 80
    assert len(ip.oblists["OBJECTS"].table) >= 110
    assert len(ip.oblists["WORDS"].table) >= 110
    assert len(ip.oblists["FLAG"].table) >= 17


def _q(ip, src):
    return unparse(evaluate(ip, read_all(src)[0]))


def test_starting_room_and_objects():
    ip, _ = _load()
    # June writes the short name WITH a period; December's had none
    assert _q(ip, '<RDESC2 <FIND-ROOM "WHOUS">>') == '"West of House."'
    # West of House has its full set of exits
    assert _q(ip, '<LENGTH <REXITS <FIND-ROOM "WHOUS">>>') == "8"
    # the lamp is here; the mailbox and the sword are NOT -- June predates both
    # (<ODESC2 <FIND-OBJ "MAILB">> answers "", and "open mailbox" answers
    # "I don't know that word.")
    assert _q(ip, '<ODESC2 <FIND-OBJ "LAMP">>') == '"lamp"'
    assert _q(ip, '<ODESC2 <FIND-OBJ "MAILB">>') == '""'
    # and the adventurer is ,WINNER, set by <START>; June has no ,PLAYER
    _ev = evaluate
    _ev(ip, read_all('<START "WHOUS">')[0])
    assert _q(ip, "<TYPE ,WINNER>") == "ADV"
    assert _q(ip, "<RDESC2 <AROOM ,WINNER>>") == '"West of House."'
