"""EVALTYPE / APPLYTYPE / PRINTTYPE with a TYPE as *how* (ch6.4.4), as the
MDL 55 image has them (witnessed 2026-08-15): "treat type just like the
TYPE given as how"."""
import io

import pytest

from pymdl import new_interpreter, unparse
from pymdl.env import MDLError
from pymdl.eval import evaluate
from pymdl.reader import Reader
from pymdl.repl import prin1_text


def _ip():
    ip = new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(evaluate(ip, Reader(s, ip).read()))


def rep(ip, s):
    """What the listener would echo (PRIN1 through PRINTTYPE)."""
    return prin1_text(ip, evaluate(ip, Reader(s, ip).read()))


def test_evaltype_as_list_keeps_the_type():
    # manual 6.4.4 / the 55: #GRITCH (A <+ 1 2 3> !<SET A "ABC">) ->
    # #GRITCH (A 6 !\A !\B !\C)
    ip = _ip()
    ev(ip, "<NEWTYPE GRITCH LIST>")
    assert ev(ip, "<EVALTYPE GRITCH>") == "#FALSE ()"
    assert ev(ip, "<EVALTYPE GRITCH LIST>") == "GRITCH"
    assert ev(ip, "<EVALTYPE GRITCH>") == "LIST"
    assert ev(ip, '#GRITCH (A <+ 1 2 3> !<SET A "ABC">)') == "#GRITCH (A 6 !\\A !\\B !\\C)"
    assert ev(ip, "<TYPE <EVAL #GRITCH (1 2)>>") == "GRITCH"
    ev(ip, "<NEWTYPE HARRY VECTOR>")
    ev(ip, "<EVALTYPE HARRY VECTOR>")
    assert ev(ip, "#HARRY [A <+ 1 5>]") == "#HARRY [A 6]"


def test_evaltype_as_form_and_the_lisp_example():
    ip = _ip()
    ev(ip, "<NEWTYPE ZB FORM>")
    ev(ip, "<EVALTYPE ZB FORM>")
    assert ev(ip, "<EVAL <CHTYPE '<+ 1 2> ZB>>") == "3"
    ev(ip, "<NEWTYPE GF LIST>")
    ev(ip, "<EVALTYPE GF FORM>")
    assert ev(ip, "#GF (+ 1 2)") == "3"
    # the manual's Lisp: <EVALTYPE LIST FORM> <EVALTYPE ATOM ,LVAL>
    assert ev(ip, "<EVALTYPE LIST FORM>") == "LIST"
    assert ev(ip, "<EVALTYPE ATOM ,LVAL>") == "ATOM"
    assert ev(ip, "(+ 1 2)") == "3"
    assert ev(ip, "(SET 'A 5)") == "5"
    assert ev(ip, "A") == "5"
    with pytest.raises(MDLError):               # the 55: UNBOUND-VARIABLE Q LVAL
        ev(ip, "<SET Q 7>")
    # ... and the undo, with ,EVAL bare (the LVAL/GVAL atom fast path)
    assert ev(ip, "<EVALTYPE 'ATOM ,EVAL>") == "ATOM"
    assert ev(ip, "<EVALTYPE LIST ,EVAL>") == "LIST"
    assert ev(ip, "(+ 1 2)") == "(+ 1 2)"
    assert ev(ip, "<SET Q 7>") == "7"


def test_evaltype_applicable_how_and_undo():
    ip = _ip()
    ev(ip, "<NEWTYPE HARRY VECTOR>")
    ev(ip, "<EVALTYPE HARRY #FUNCTION ((X) <1 .X>)>")
    assert ev(ip, "#HARRY [1 2 3 4]") == "1"
    assert ev(ip, "<EVALTYPE HARRY ,EVAL>") == "HARRY"
    assert ev(ip, "<EVALTYPE HARRY>") == "#FALSE ()"
    assert ev(ip, "#HARRY [1 2 3 4]") == "#HARRY [1 2 3 4]"


def test_how_must_be_a_type_of_the_same_typeprim():
    ip = _ip()
    ev(ip, "<NEWTYPE GRITCH LIST>")
    with pytest.raises(MDLError) as ei:
        ev(ip, "<EVALTYPE GRITCH VECTOR>")
    assert ei.value.message == "STORAGE-TYPES-DIFFER"
    with pytest.raises(MDLError) as ei:
        ev(ip, "<PRINTTYPE GRITCH VECTOR>")
    assert ei.value.message == "STORAGE-TYPES-DIFFER"
    with pytest.raises(MDLError) as ei:
        ev(ip, "<EVALTYPE GRITCH EVAL>")        # bare EVAL is the ATOM, not a TYPE
    assert ei.value.message == "BAD-TYPE-NAME"


def test_applytype_as_a_type():
    ip = _ip()
    ev(ip, "<NEWTYPE MYFIX FIX>")
    assert ev(ip, "<APPLYTYPE MYFIX>") == "#FALSE ()"
    assert ev(ip, "<APPLYTYPE MYFIX FIX>") == "MYFIX"
    assert ev(ip, "<<CHTYPE 2 MYFIX> (A B C)>") == "B"
    assert ev(ip, "<APPLYTYPE MYFIX>") == "FIX"
    assert ev(ip, "<APPLYTYPE MYFIX ,APPLY>") == "MYFIX"
    assert ev(ip, "<APPLYTYPE MYFIX>") == "#FALSE ()"
    ev(ip, "<NEWTYPE MF LIST>")
    ev(ip, "<APPLYTYPE MF FUNCTION>")
    assert ev(ip, "<#MF ((X) <* .X 2>) 21>") == "42"
    # manual 6.4.4 WINNER (applicable how)
    ev(ip, "<NEWTYPE WINNER LIST>")
    ev(ip, '<APPLYTYPE WINNER <FUNCTION (W "TUPLE" T) (!.W !.T)>>')
    assert ev(ip, "<#WINNER (A B C) <+ 1 2> q>") == "(A B C 3 q)"


def test_a_list_chtyped_to_function_is_applicable():
    ip = _ip()
    ev(ip, "<SET F <CHTYPE '((X) <+ .X 1>) FUNCTION>>")
    assert ev(ip, "<APPLICABLE? .F>") == "T"
    assert ev(ip, "<.F 4>") == "5"
    assert ev(ip, "<APPLY .F 5>") == "6"


def test_printtype_as_a_type_and_the_listener_echo():
    # the 55: <PRINTTYPE TIME FIX> then <CHTYPE 5000 TIME> prints 5000; the
    # query answers FIX; UNPARSE agrees; ,PRINT undoes (#TIME *...*)
    ip = _ip()
    ev(ip, "<NEWTYPE TIME FIX>")
    assert ev(ip, "<PRINTTYPE TIME>") == "TIME"          # a WORD newtype answers itself
    assert ev(ip, "<PRINTTYPE TIME FIX>") == "TIME"
    assert rep(ip, "<CHTYPE 5000 TIME>") == "5000"
    assert ev(ip, "<PRINTTYPE TIME>") == "FIX"
    assert ev(ip, "<UNPARSE <CHTYPE 5000 TIME>>") == '"5000"'
    assert ev(ip, "<PRINTTYPE TIME ,PRINT>") == "TIME"
    assert rep(ip, "<CHTYPE 5 TIME>") == "#TIME *000000000005*"
    ev(ip, "<NEWTYPE GRITCH LIST>")
    assert ev(ip, "<PRINTTYPE GRITCH>") == "#FALSE ()"
    ev(ip, "<PRINTTYPE GRITCH LIST>")
    assert rep(ip, "#GRITCH (1 2)") == "(1 2)"
    ev(ip, "<NEWTYPE FF FORM>")
    ev(ip, "<PRINTTYPE FF FORM>")
    assert rep(ip, "<CHTYPE (+ 1 2) FF>") == "<+ 1 2>"
    assert ev(ip, "<PRINTTYPE FIX>") == "FIX"            # built-ins answer themselves


def test_printtype_type_how_uses_the_builtin_printer():
    # manual 6.4.4 ROMAN-PRINT: <PRINTTYPE TIME FIX> is "necessary" so that
    # TIME reaches the digits even while FIX itself has a PRINTTYPE
    ip = _ip()
    ev(ip, "<NEWTYPE TIME FIX>")
    ev(ip, '<DEFINE RP (N) <PRINC "ROMAN">>')
    ev(ip, "<PRINTTYPE FIX ,RP>")
    assert rep(ip, "<+ 2 2>") == "ROMAN"
    ev(ip, "<PRINTTYPE TIME FIX>")
    assert rep(ip, "<CHTYPE 7 TIME>") == "7"
    ev(ip, "<PRINTTYPE FIX ,PRINT>")
    assert rep(ip, "<+ 2 2>") == "4"


@pytest.mark.no_pycompile
# EDIT installs the breakpoint by rewriting the FUNCTION's BODY.  A compiled
# FF has no body to rewrite -- only a callable -- which is the same reason
# the era could not step compiled code with DEBUGR or MEND.
def test_edit_breakpoint_fires(monkeypatch):
    # env manual 3.2 BK: the breakpoint (a NEWTYPE BREAK of FORM with
    # <EVALTYPE BREAK FORM>, edit.mud) types **BREAK** and enters LISTEN;
    # ERRET lets the object be evaluated
    from tests.test_mudbug import load_tool, _string_channel
    ip = new_interpreter()
    load_tool(ip, "PP"); load_tool(ip, "EDIT")
    ev(ip, '<USE "EDIT">')
    ev(ip, "<DEFINE FF (X) <COND (<0? .X> 0) (T <+ .X 1>)>>")
    tty = ip.gval("INCHAN")
    ch = _string_channel("R 1 BK T \x1b\nQ\n")
    ip.setg("INCHAN", ch); ip.set_lval("INCHAN", ch)
    ip.out = io.StringIO()
    ev(ip, "<EDIT FF>")
    ip.setg("INCHAN", tty); ip.set_lval("INCHAN", tty)
    assert "#BREAK (BREAKR!-IEDIT" in ev(ip, ",FF")
    ip.interactive_errors = True
    ip.out = io.StringIO()
    ip.input_lines = ["<ERRET 77>"]
    assert ev(ip, "<FF 1>") == "2"
    assert "**BREAK**" in ip.out.getvalue()
    assert "LISTENING-AT-LEVEL 2 PROCESS 1" in ip.out.getvalue()


def test_picture_is_a_built_in_type():
    # <ALLTYPES> on MDL 55 (2026-08-16) lists PICTURE -- a release-55 built-in
    # neither manual documents -- and <TYPEPRIM PICTURE> there is STORAGE.
    #
    # It is a TYPE and nothing more.  PICTURE is the graphics type the
    # display SUBRs took (mudsys83/displa.mbd052: <DISPLAY channel picture>,
    # <ERASE channel picture>), but the era's own reference marks both
    # "******* This SUBR is obsolete as of MUD55 *******" and the 55 answers
    # #FALSE to <GASSIGNED? DISPLAY> and <GASSIGNED? ERASE> -- as it does to
    # <GASSIGNED? STORAGE>, so nothing in the interpreter makes one either.
    ip = _ip()
    assert ev(ip, "<TYPEPRIM PICTURE>") == "STORAGE"
    assert ev(ip, "<TYPE-C PICTURE>") == "%<TYPE-C PICTURE STORAGE>"
    assert ev(ip, "<TYPE-W PICTURE>") == "%<TYPE-W PICTURE STORAGE>"
    assert "PICTURE" in ev(ip, "<ALLTYPES>")
    for gone in ("DISPLAY", "ERASE", "STORAGE"):
        assert ev(ip, "<GASSIGNED? %s>" % gone) == "#FALSE ()"
    with pytest.raises(MDLError):                  # the 55: STORAGE-TYPES-DIFFER
        ev(ip, "<CHTYPE <IUVECTOR 3 0> PICTURE>")
