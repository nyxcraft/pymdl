"""The v55/v105 personality switch (PYMDL_OS / new_interpreter(os_name=)).

The era's own OS test is the VERSION NUMBER: grload SETGs TENEX? to
<G? ,MUDDLE 100> and critic branches on it -- so these tests check the
switch the way era code observes it, through ,MUDDLE and GRLOAD's TENEX?.
Round 1 changes nothing in the default (ITS) personality; every existing
test doubles as proof of that.
"""

import io

import pymdl
from pymdl.printer import unparse


def _boot(os_name=None):
    ip = pymdl.new_interpreter(os_name=os_name)
    ip.out = io.StringIO()
    return ip, lambda s: unparse(pymdl.evaluate_str(s, ip))


def test_default_is_its_v55():
    ip, ev = _boot()
    assert ip.os_name == "ITS"
    assert ev(",MUDDLE") == "55"


def test_tenex_and_tops20_are_v105():
    for osn in ("TENEX", "tops20"):
        ip, ev = _boot(osn)
        assert ev(",MUDDLE") == "105"


def test_the_era_detects_the_os_through_grload():
    """<USE "GRLOAD"> then ,TENEX? -- the authentic detection path."""
    ip, ev = _boot()
    ev('<USE "GRLOAD">')
    assert ev(",TENEX?") == "#FALSE ()"
    ip, ev = _boot("TENEX")
    ev('<USE "GRLOAD">')
    assert ev(",TENEX?") == "T"


def test_ipc_is_armed_only_on_its():
    """The boot's <ON "IPC" ,IPC-HANDLER 1> is ITS-only (ch21.10, app 5):
    <OFF "IPC"> answers the armed IHEADER on ITS and NOT-HANDLED on Tenex."""
    ip, ev = _boot()
    assert ev('<OFF "IPC">') == "#IHEADER IPC!-INTERRUPTS"
    ip, ev = _boot("TENEX")
    import pytest

    from pymdl.env import MDLError

    with pytest.raises(MDLError):
        ev('<OFF "IPC">')


def test_bad_os_name_refused():
    import pytest

    with pytest.raises(ValueError):
        pymdl.new_interpreter(os_name="vms")


def test_xuname_is_uname_on_tenex():
    """ch23.2: "identical to <UNAME> in the Tenex and Tops-20 versions"."""
    ip, ev = _boot()
    ip._xuname = "REALME"
    assert ev("<XUNAME>") == '"REALME"'
    ip, ev = _boot("TENEX")
    ip._xuname = "REALME"
    assert ev("<XUNAME>") == ev("<UNAME>")


def test_activate_chars_is_tenex_only():
    """Appendix 2 marks ACTIVATE-CHARS "Tenex and Tops-20 versions only";
    the v55 has no such SUBR -- the atom exists, the GVAL does not."""
    ip, ev = _boot()
    assert ev("<GASSIGNED? ACTIVATE-CHARS>") == "#FALSE ()"
    ip, ev = _boot("TENEX")
    assert ev("<GASSIGNED? ACTIVATE-CHARS>") == "T"
    assert ev("<ACTIVATE-CHARS>") != ""


def test_default_second_name_is_mud_on_tenex(tmp_path):
    """ch11.2.1: the default FN2 is ">" on ITS and "MUD" on Tenex/TOPS-20:
    <OPEN "READ" "TPL"> reaches DSK:TPL.MUD there, and only there."""
    (tmp_path / "tpl.mud").write_text('"hello"')
    (tmp_path / "bare").write_text('"bare"')
    ip, ev = _boot()
    ip._file_root = str(tmp_path)
    assert ev('<OPEN "READ" "TPL">').startswith("#FALSE"), "ITS does not default to .MUD"
    assert ev('<OPEN "READ" "BARE">').startswith("#CHANNEL")
    ip, ev = _boot("TENEX")
    ip._file_root = str(tmp_path)
    assert ev('<OPEN "READ" "TPL">').startswith("#CHANNEL"), "Tenex defaults FN2 to MUD"
    assert ev('<OPEN "READ" "BARE">').startswith("#CHANNEL"), "the bare fallback survives"


def test_activate_chars_answers_in_given_order():
    """MDL 105 itself answers the set in the order given -- the initial set
    is appendix 5's <STRING <ASCII 7> <ASCII 19> <ASCII 15>>, ^G ^S ^O
    (mdl105-under-apsim differential, 2026-08-28; pymdl sorted it)."""
    ip, ev = _boot("TENEX")
    assert ev("<ACTIVATE-CHARS>") == '"\x07\x13\x0f"'
    ev("<ACTIVATE-CHARS <STRING <ASCII 15> <ASCII 7>>>")
    assert ev("<ACTIVATE-CHARS>") == '"\x0f\x07"'
