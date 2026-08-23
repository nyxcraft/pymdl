"""Round 7 of the fix arc: the MACRO shape and its expansion environment
(ch17.2), as the MDL 55 image has them (witnessed 2026-08-15,
reports/2026-08-15-round7-macros.md)."""
import io
import pytest

from pymdl import new_interpreter, unparse
from pymdl.eval import evaluate
from pymdl.reader import Reader
from pymdl.repl import prin1_text


def _ip():
    ip = new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return prin1_text(ip, evaluate(ip, Reader(s, ip).read()))


def test_a_macro_is_a_list_of_one_function():
    ip = _ip()
    ev(ip, "<SET Z 100>")
    ev(ip, "<DEFMAC MZ () <FORM QUOTE .Z>>")
    assert ev(ip, "<LENGTH ,MZ>") == "1"
    assert ev(ip, "<TYPE <1 ,MZ>>") == "FUNCTION"
    assert ev(ip, ",MZ") == "#MACRO (#FUNCTION (() <FORM QUOTE .Z>))"
    assert ev(ip, "<TYPE ,MZ>") == "MACRO"
    assert ev(ip, "<APPLICABLE? ,MZ>") == "T"
    # a hand-built one is applicable too
    assert ev(ip, "<TYPE <CHTYPE '((X) .X) MACRO>>") == "MACRO"
    assert ev(ip, "<APPLICABLE? <CHTYPE '(#FUNCTION ((X) .X)) MACRO>>") == "T"


def test_the_first_eval_is_in_a_top_level_environment():
    ip = _ip()
    ev(ip, "<SET Z 100>")
    ev(ip, "<DEFMAC MZ () <FORM QUOTE .Z>>")
    ev(ip, "<DEFINE FZ (Z) <MZ>>")
    assert ev(ip, "<FZ 5>") == "100"                 # not the caller's 5
    ev(ip, "<SETG YY 200>")
    ev(ip, "<DEFMAC MG () <FORM QUOTE ,YY>>")
    ev(ip, "<DEFINE FG (YY) <MG>>")
    assert ev(ip, "<FG 5>") == "200"
    # the manual's TRIPLE: the top-level Y, not the application's
    ev(ip, "<DEFMAC TRIPLE (A) <FORM + .A <FORM + .A .A>>>")
    ev(ip, "<SET Y 5>")
    ev(ip, "<DEFINE TF (Y) <TRIPLE .Y>>")
    assert ev(ip, "<TF 7>") == "15"


def test_unquoted_macro_parameters_are_evaluated():
    ip = _ip()
    ev(ip, "<DEFMAC MT (V) <FORM QUOTE <TYPE .V>>>")
    assert ev(ip, "<MT <+ 1 2>>") == "FIX"           # .V is the FIX 3


def test_expand_at_top_level_sees_top_level_bindings():
    ip = _ip()
    ev(ip, "<SET Z 100>")
    ev(ip, "<DEFMAC MZ () <FORM QUOTE .Z>>")
    assert ev(ip, "<EXPAND '<MZ>>") == "'100"


@pytest.mark.no_pycompile
def test_the_manual_inc_and_double_examples():
    """17.2.2's own example, and it is about WHEN a macro expands.

    The second half REDEFINES DOUBLE and expects the already-defined
    INC-AND-DOUBLE to follow -- which it does interpreted, because a macro
    expands at every call.  A COMPILED INC-AND-DOUBLE cannot: pycomp expands
    macros at compile time, as the era compiler does, so it holds the
    expansion it was built with.  Same shape as the open-coded arithmetic
    divergence (a redefined + is not seen by compiled code).

    So this test runs interpreted.  Compiling it would measure the decision,
    not the interpreter.
    """
    ip = _ip()
    ev(ip, """<DEFMAC INC ('ATM "OPTIONAL" (N 1)) <FORM SET .ATM <FORM + <FORM LVAL .ATM> .N>>>""")
    ev(ip, "<SET X 10>")
    assert ev(ip, "<INC X>") == "11"
    assert ev(ip, "<INC X 5>") == "16"
    assert ev(ip, "<EXPAND '<INC X>>") == "<SET X <+ .X 1>>"
    # 17.2.2: a QUOTEd argument with a side effect is evaluated twice (5),
    # the PROG-bound version once (4)
    ev(ip, "<DEFMAC DOUBLE ('X) <FORM + .X .X>>")
    ev(ip, "<DEFINE INC-AND-DOUBLE (Y) <DOUBLE <SET Y <+ 1 .Y>>>>")
    assert ev(ip, "<INC-AND-DOUBLE 1>") == "5"
    ev(ip, "<SET REDEFINE T>")
    ev(ip, "<DEFMAC DOUBLE ('ANY) <FORM PROG ((X .ANY)) '<+ .X .X>>>")
    assert ev(ip, "<INC-AND-DOUBLE 1>") == "4"
