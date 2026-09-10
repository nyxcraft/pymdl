"""REST of a FORM shares the FORM's cons cells (ch7.1.3 with ch7.6.1).

MDL 55, measured 2026-09-09 on apsim:

    <SET F '<A B C>> <PUTREST <REST .F> (Z)> .F         -> <A B Z>
    <SET R <REST .F>> <PUTREST .R <REST .R 2>> .F       -> <A B>
    <SET R <REST .F>> <PUT .R 1 Q> .F                   -> <A Q C>

and CUP's constant folding (compil/cup.mud:573, verbatim in FOLD below),
which PUTRESTs through <REST .ELE> of an instruction FORM:

    <FOLD '<MOVSI 0 *400000*>>  -> <MOVSI 131072>
    <FOLD '<ADD A* 1 2>>        -> <ADD A* 3>
    <FOLD '<MOVE B* 3 (AB) 4>>  -> <MOVE B* (AB) 7>

pymdl's REST returned a fresh LIST over the same cells (REST answers the
PRIMTYPE), so a PUTREST through it relinked a node the FORM never walked:
the first case answered <A B C>, the folds changed nothing or lost the sum,
and the era compiler's strgen literal '<`MOVSI 0 *400000*> compiled to
MOVSI 0,0 the moment PUREQ answered honestly."""

import pymdl
from pymdl import eval as _ev
from pymdl import unparse
from pymdl.reader import Reader

_FOLD = """
<DEFINE FOLD (ELE)
     <PROG ((NUM 0))
           <REPEAT ((PTR .ELE) (RPTR <REST .ELE>) ELE)
               #DECL ((PTR RPTR) <PRIMTYPE LIST> (NUM) FIX)
               <COND (<EMPTY? .RPTR> <RETURN>)>
               <COND (<AND <TYPE? <SET ELE <1 .RPTR>> FORM>
                   <OR <==? <1 .ELE> -> <==? <1 .ELE> GVAL>>>
                  <SET ELE <EVAL .ELE>>)>
               <COND (<TYPE? .ELE FIX>
                  <SET NUM <+ .NUM .ELE>>
                  <PUTREST .PTR <SET RPTR <REST .RPTR>>>
                  <AGAIN>)>
               <SET PTR <REST .PTR>>
               <SET RPTR <REST .RPTR>>>
           <COND (<NOT <0? .NUM>>
              <PUTREST <REST .ELE <- <LENGTH .ELE> 1>> (.NUM)>)>>
     .ELE>
"""


def _ip():
    ip = pymdl.new_interpreter()
    _ev.evaluate(ip, Reader(_FOLD, ip).read())
    return ip


def _ev1(ip, s):
    return unparse(_ev.evaluate(ip, Reader(s, ip).read()), ip)


def test_putrest_through_rest_of_a_form_is_seen_by_the_form():
    ip = _ip()
    assert _ev1(ip, "<PROG () <SET F '<A B C>> <PUTREST <REST .F> (Z)> .F>") == "<A B Z>"
    assert (
        _ev1(ip, "<PROG () <SET F '<A B C>> <SET R <REST .F>> <PUTREST .R <REST .R 2>> .F>")
        == "<A B>"
    )
    assert _ev1(ip, "<PROG () <SET F '<A B C>> <SET R <REST .F>> <PUT .R 1 Q> .F>") == "<A Q C>"
    # and the REST is still a LIST, as 7.1.3 says
    assert _ev1(ip, "<TYPE <REST '<A B C>>>") == "LIST"


def test_cups_constant_folding_answers_as_the_era_does():
    ip = _ip()
    assert _ev1(ip, "<FOLD '<MOVSI 0 *400000*>>") == "<MOVSI 131072>"
    assert _ev1(ip, "<FOLD '<ADD A* 1 2>>") == "<ADD A* 3>"
    assert _ev1(ip, "<FOLD '<MOVE B* 3 (AB) 4>>") == "<MOVE B* (AB) 7>"
    assert _ev1(ip, "<FOLD '<JRST FOO>>") == "<JRST FOO>"
