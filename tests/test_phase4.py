"""Phase 4 — load the full 1977 MDL Zork source into the interpreter."""
import os
import pytest

from pymdl import read_all, evaluate, unparse, types as T

ZORK = next((p for p in (
    "/home/su-nkisseberth/zork-1-mdl/zork",      # MIT zork MDL clone (renamed 2026-07:
    "/home/su-nkisseberth/zork-1/zork",          #  ~/zork-1 now holds Infocom Zork I)
) if __import__("os").path.isdir(p)), "/home/su-nkisseberth/zork-1-mdl/zork")
pytestmark = pytest.mark.skipif(not os.path.isdir(ZORK), reason="zork-1 clone not present")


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
    ip, _ = _load()
    assert len(ip.oblists["ROOMS"].table) > 100
    assert len(ip.oblists["OBJECTS"].table) > 200
    assert len(ip.oblists["WORDS"].table) > 200


def _q(ip, src):
    return unparse(evaluate(ip, read_all(src)[0]))


def test_starting_room_and_objects():
    ip, _ = _load()
    assert _q(ip, '<RDESC2 <FIND-ROOM "WHOUS">>') == '"West of House"'
    # West of House has its full set of exits
    assert _q(ip, '<LENGTH <REXITS <FIND-ROOM "WHOUS">>>') == "8"
    # the famous mailbox
    assert _q(ip, '<ODESC2 <FIND-OBJ "MAILB">>') == '"mailbox"'
    # the player/adventurer starts West of House
    assert _q(ip, '<TYPE ,PLAYER>') == "ADV"
    assert _q(ip, '<RDESC2 <AROOM ,PLAYER>>') == '"West of House"'
