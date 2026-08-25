"""Round 9 of the fix arc: the environment manual's own packages, served
from authentic era sources, and the two ch4 library rules (witnessed
2026-08-16)."""

import io

import pytest

import pymdl
from pymdl import unparse
from pymdl.env import MDLError
from pymdl.mudbug import load_tool
from tests.test_mudbug import _string_channel


def _ip():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(pymdl.evaluate_str(s, ip))


def _edit(ip, script, obj=",L"):
    """Run an EDIT session over a string channel; return its output."""
    tty = ip.gval("INCHAN")
    ch = _string_channel(script)
    ip.setg("INCHAN", ch)
    ip.set_lval("INCHAN", ch)
    buf = io.StringIO()
    ip.out = buf
    try:
        r = ev(ip, "<EDIT %s>" % obj)
    finally:
        ip.setg("INCHAN", tty)
        ip.set_lval("INCHAN", tty)
    return r, buf.getvalue()


def test_the_three_era_packages_load_clean():
    for tool, total in (("MONITOR", 39), ("CURSOR", 15), ("EMONIT", 8)):
        ip = _ip()
        rep = load_tool(ip, tool)
        assert rep["first_err"] is None and rep["ok"] == rep["total"] == total


def test_edit_uc_and_um_find_their_packages():
    ip = _ip()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")
    ev(ip, '<USE "EDIT">')
    ev(ip, "<SETG L (1 2 3)>")
    r, out = _edit(ip, "UC Q\n")
    assert r == "T" and "NOT-FOUND" not in out
    r, out = _edit(ip, "UM Q\n")
    assert r == "T" and "NOT-FOUND" not in out


def test_edit_help_summaries_are_served():
    ip = _ip()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")
    ev(ip, '<USE "EDIT">')
    ev(ip, "<SETG L (1 2 3)>")
    _, out = _edit(ip, "? Q\n")
    assert "long summary" in out and "Movement commands" in out
    _, out = _edit(ip, "?? Q\n")
    assert out.strip()  # the long summary is there too


@pytest.mark.no_pycompile
# EDIT again: the monitor is installed into the FUNCTION's body structure,
# and a compiled function does not have one.
def test_edit_rw_monitor_command_installs_a_monitor():
    # env manual 3.2.2.9: UM loads MONITOR+EMONIT and makes RW/R/W available;
    # RW installs a read-write monitor on the named LVAL
    ip = _ip()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")
    ev(ip, '<USE "EDIT">')
    ev(ip, "<DEFINE FM (X) <SET X 1> <+ .X 1>>")
    r, _ = _edit(ip, "UM R 1 RW X T \x1b Q\n", obj="FM")
    assert r == "T"
    assert '#BREAK (EMONITOR!-EMONIT <SET X 1> "RW" X T)' in ev(ip, ",FM")


def test_the_monitor_package_monitors():
    # env manual 3.7: <MONITOR "WRITE" var LVAL> returns a MONITOR, ,MONITORS
    # lists them, KILL-MONITOR removes one
    ip = _ip()
    load_tool(ip, "MONITOR")
    ev(ip, '<USE "MONITOR">')
    ev(ip, "<SET MV 10>")
    assert ev(ip, '<MONITOR "WRITE" MV LVAL>').startswith("#MONITOR ")
    assert ev(ip, "<LENGTH ,MONITORS>") == "1"
    ev(ip, "<SET MV 20>")
    assert ev(ip, "<KILL-MONITOR <1 ,MONITORS>>").startswith("#MONITOR ")
    assert ev(ip, ",MONITORS") == "()"


def test_use_defer_wants_a_library_package():
    ip = _ip()
    with pytest.raises(MDLError) as ei:  # 4.1.3 (the 55's own error)
        ev(ip, '<USE-DEFER "NOSUCHPKG">')
    assert ei.value.message == "NOT-FOUND"
    assert [unparse(a) for a in ei.value._era_args] == [
        "PACKAGE",
        '"NOSUCHPKG"',
        "NOT-FOUND!-ERRORS",
        "USE-DEFER",
    ]
    # a package the library knows defers and then works
    assert ev(ip, '<USE-DEFER "TRACE">') == "T"
    assert ev(ip, "<APPLICABLE? ,TRACE>") == "T"


def test_translate_to_false_loads_without_package_oblists(tmp_path):
    ip = _ip()
    ip._file_root = str(tmp_path)
    (tmp_path / "flpkg.mud").write_text(
        '<PACKAGE "FLPKG">\n<ENTRY FLE>\n<DEFINE FLE () <FLI>>\n<DEFINE FLI () 42>\n<ENDPACKAGE>\n'
    )
    ev(ip, '<TRANSLATE "FLPKG" <>>')
    ev(ip, '<USE "FLPKG">')
    assert ev(ip, "<FLE>") == "42"  # 4.1.5: the body IS loaded
    assert ev(ip, "<GASSIGNED? FLI>") == "T"  # ... in the ambient environment
