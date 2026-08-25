"""Appendix-4 error routing: interpreter-raised (internal) errors offer
themselves to the "ERROR" interrupt with canonical error-naming ATOMs, the
way an explicit <ERROR ...> does -- so <ON "ERROR"> handlers catch them and
dispatch on the documented names (era handler convention: the ERROR's
arguments spread, collected by a ("TUPLE" JUNK) parameter)."""

import io

import pytest

import pymdl
from pymdl.env import MDLError
from pymdl.printer import unparse


def _ip():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(pymdl.evaluate_str(s, ip))


def test_internal_error_fires_error_interrupt():
    ip = _ip()
    ev(
        ip,
        """<ON "ERROR" <FUNCTION (FRM "TUPLE" JUNK)
        <COND (<==? <1 .JUNK> ARG-WRONG-TYPE!-ERRORS>
               <INT-LEVEL 0>
               <ERRET 42 .FRM>)>> 100>""",
    )
    # the handler supplies the failing subexpression's value
    assert ev(ip, '<+ 1 "a">') == "42"
    assert ev(ip, '<* 10 <+ 1 "a">>') == "420"
    # an error the handler declines still raises
    with pytest.raises(MDLError):
        ev(ip, "<1 ()>")


def test_unbound_variable_era_irritant_shapes():
    # the era shapes npck's L-HANDLER dispatches on: (UNASSIGNED-VARIABLE atom
    # GVAL) for ,X, (UNBOUND-VARIABLE atom VALUE) for applying an unbound
    # atom (the 55 image's word; later releases say CALLER, and npck takes
    # both), (UNBOUND-VARIABLE atom LVAL) for .X
    ip = _ip()
    ev(
        ip,
        """<ON "ERROR" <FUNCTION (FRM "TUPLE" JUNK)
        <COND (<==? <LENGTH .JUNK> 3>
               <INT-LEVEL 0>
               <ERRET (<1 .JUNK> <SPNAME <2 .JUNK>> <3 .JUNK>) .FRM>)>> 100>""",
    )
    assert ev(ip, ",NOSUCHG") == '(UNASSIGNED-VARIABLE!-ERRORS "NOSUCHG" GVAL)'
    assert ev(ip, ".NOSUCHL") == '(UNBOUND-VARIABLE!-ERRORS "NOSUCHL" LVAL)'
    assert ev(ip, "<NOSUCHF 1>") == '(UNBOUND-VARIABLE!-ERRORS "NOSUCHF" VALUE)'


def test_unhandled_internal_errors_unchanged():
    # no handler (beyond the boot L-HANDLER, which declines non-variable
    # errors on an empty search path): internal errors raise as before
    ip = _ip()
    with pytest.raises(MDLError):
        ev(ip, '<+ 1 "a">')
    with pytest.raises(MDLError):
        ev(ip, ",NOSUCHG")


def test_explicit_error_not_double_offered():
    # <ERROR ...> fires the interrupt itself; the eval-boundary routing must
    # not offer the same error a second time on the way out
    ip = _ip()
    ev(ip, "<SETG COUNT 0>")
    ev(
        ip,
        """<ON "ERROR" <FUNCTION (FRM "TUPLE" JUNK)
        <SETG COUNT <+ ,COUNT 1>>> 100>""",
    )
    with pytest.raises(MDLError):
        ev(ip, "<ERROR MY-ERROR!-ERRORS 1>")
    assert ev(ip, ",COUNT") == "1"
