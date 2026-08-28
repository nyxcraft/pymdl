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
