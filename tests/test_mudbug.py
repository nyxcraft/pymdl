"""Restored MUDBUG development tools (docs/mdl-environment ch3).

These load the authentic ITS tool sources (vendored under src/pymdl/mdl/mudbug/)
over the package system and exercise them.
"""
import io

import pymdl
from pymdl.mudbug import load_tool
from pymdl.reader import Reader
from pymdl import eval as _ev
from pymdl.printer import unparse


def _ip():
    ip = pymdl.new_interpreter()
    rep = load_tool(ip, "TRACE")
    assert rep["first_err"] is None, rep            # loads clean
    assert rep["ok"] == rep["total"]
    return ip


def test_trace_loads_and_is_usable():
    ip = _ip()
    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    ev('<USE "TRACE">')
    assert ev("<APPLICABLE? ,TRACE>") == "T"
    assert ev("<APPLICABLE? ,UNTRACE>") == "T"


def test_trace_function_end_to_end():
    # docs/mdl-environment 3.6: TRACE wraps a function (CHTYPE to TFUNCTION +
    # APPLYTYPE dispatch to TRACER) so calls print Entering/Leaving lines.
    ip = _ip()
    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    ev('<USE "TRACE">')
    ev("<DEFINE FACT (N) <COND (<0? .N> 1) (T <* .N <FACT <- .N 1>>>)>>")
    ev("<TRACE FACT>")
    assert ev("<TYPE ,FACT>") == "TFUNCTION"
    buf = io.StringIO(); ip.out = buf
    res = ev("<FACT 3>")
    ip.out = None
    out = buf.getvalue()
    assert res == "6"
    assert out.count("Entering FACT") == 4          # 3,2,1,0
    assert out.count("Leaving FACT") == 4
    assert "Leaving FACT with 6" in out
    # UNTRACE restores the original FUNCTION
    ev("<UNTRACE FACT>")
    assert ev("<TYPE ,FACT>") == "FUNCTION"
    assert ev("<FACT 4>") == "24"
