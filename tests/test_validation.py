"""Round 5 of the fix arc: argument validation and identity semantics as the
MDL 55 image has them (witnessed 2026-08-15, reports/2026-08-15-round5-
validation.md)."""
import io

import pytest

from pymdl import new_interpreter, unparse
from pymdl.env import MDLError
from pymdl.eval import evaluate
from pymdl.reader import Reader


def _ip():
    ip = new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(evaluate(ip, Reader(s, ip).read()))


def err(ip, s):
    with pytest.raises(MDLError) as ei:
        ev(ip, s)
    return ei.value.message


def test_arithmetic_and_structure_argument_checks():
    ip = _ip()
    assert err(ip, "<MOD 5.0 2>") == "FIRST-ARG-WRONG-TYPE"
    assert ev(ip, "<NTH (A B)>") == "A"                     # fix defaults to 1
    assert ev(ip, "<GROW [1 2 3] -1 0>") == "[1 2 3]"       # -1 rounds to 0
    assert ev(ip, "<LENGTH <GROW [1 2 3] 0 -1>>") == "3"
    assert err(ip, "<ISTRING 3 1>") == "SECOND-ARG-WRONG-TYPE"
    assert err(ip, "<NTH (1 2) 9>") == "OUT-OF-BOUNDS"      # the 55's name
    ev(ip, '<DEFINE ST ("TUPLE" T) <SUBSTRUC .T>>')
    assert ev(ip, "<TYPE <ST 1 2>>") == "VECTOR"
    ev(ip, "<SET A 0>")
    assert ev(ip, "<IBYTES 3 9 '<SET A <+ .A 1>>>") == "#3 {1 2 3 4 5 6 7 0 1}"
    assert ev(ip, ".A") == "9"


def test_uniform_vector_types_at_read_and_eval():
    ip = _ip()
    assert err(ip, "![1 .A!]") == "TYPES-DIFFER-IN-UNIFORM-VECTOR"
    ev(ip, "<SET A 1.0>")
    ev(ip, "<SET B 2>")
    assert ev(ip, "![.A .A!]") == "![1.0 1.0!]"
    assert err(ip, "![.A .B!]") == "TYPES-DIFFER-IN-UNIFORM-VECTOR"
    assert err(ip, "<UVECTOR 1 2.0>") == "TYPES-DIFFER-IN-UNIFORM-VECTOR"


def test_bare_segment_is_illegal():
    ip = _ip()
    ev(ip, "<SET X (1 2)>")
    assert err(ip, "!.X") == "ILLEGAL-SEGMENT"
    assert ev(ip, "(0 !.X)") == "(0 1 2)"


def test_or_returns_the_last_false():
    ip = _ip()
    assert ev(ip, "<OR <> #FALSE (A)>") == "#FALSE (A)"
    assert ev(ip, "<OR? <> #FALSE (B)>") == "#FALSE (B)"


def test_args_shares_the_callers_spine():
    ip = _ip()
    ev(ip, '<DEFINE INC1 ("ARGS" A) <PUT .A 1 99> 0>')
    ev(ip, '<DEFINE ASH (X "AUX" BBB) <SET BBB 5> <INC1 BBB> .BBB>')
    ev(ip, "<ASH 1>")
    assert "<INC1 99>" in ev(ip, ",ASH")


def test_apply_of_fsubr_and_quoted_parameters():
    ip = _ip()
    assert err(ip, "<APPLY ,QUOTE 1>") == "APPLY-OR-STACKFORM-OF-FSUBR"
    assert err(ip, "<APPLY <FUNCTION ('X) .X> 1>") == "MEANINGLESS-PARAMETER-DECLARATION"
    assert err(ip, "<MAPF ,LIST <FUNCTION ('X) .X> (1)>") == "MEANINGLESS-PARAMETER-DECLARATION"
    assert err(ip, '<APPLY <FUNCTION ("ARGS" A) .A> 1 2>') == "MEANINGLESS-PARAMETER-DECLARATION"


def test_atoms_pnames_types_and_words():
    ip = _ip()
    assert ev(ip, "<UTYPE <ROOT>>") == "LIST"
    assert err(ip, "<PUT <SPNAME FOO2> 1 !\\X>") == "ATTEMPT-TO-MUNG-ATOMS-PNAME"
    assert ev(ip, '<PUT <PNAME FOO2> 1 !\\X>') == '"XOO2"'
    assert ev(ip, "<PNAME FOO2>") == '"FOO2"'
    assert ev(ip, "<ANDB 1.0 3>") == "#WORD *000000000000*"
    assert err(ip, "<BITS 7.0>") == "FIRST-ARG-WRONG-TYPE"
    assert err(ip, "<TYPE-C NEWFANGLED>") == "TYPE-UNDEFINED"
    assert ev(ip, "<TYPE-C FIX>") == "%<TYPE-C FIX WORD>"
    assert err(ip, "<SUBSTITUTE FIX FLOAT>") == "SUBSTITUTE-TYPE-FOR-TYPE"
    assert err(ip, "<CHTYPE 1 ILLEGAL>") == "CANT-CHTYPE-INTO"
    ev(ip, '<DEFINE TT ("TUPLE" T) <TYPE <AT .T 1>>>')
    assert ev(ip, "<TT 1 2>") == "LOCA"
    assert ev(ip, "<JNAME>") == '"MDL"'


def test_chutype_storage_checks_and_atom_identity():
    ip = _ip()
    assert ev(ip, "<TYPE <1 <CHUTYPE ![1 2!] FLOAT>>>") == "FLOAT"
    assert err(ip, "<CHUTYPE ![A B!] FIX>") == "STORAGE-TYPES-DIFFER"
    assert err(ip, "<CHUTYPE ![A B!] LINK>") == "CANT-CHTYPE-INTO"
    assert ev(ip, "<TYPE A>") == "ATOM"                    # the interned atom untouched


def test_define_redefinition_error_and_erret_continuation():
    ip = _ip()
    ip.interactive_errors = True
    ev(ip, "<DEFINE F (X) .X>")
    ip.input_lines = ["<ERRET 0>"]                        # non-FALSE: redefine
    assert ev(ip, "<DEFINE F (Y) 7>") == "F"
    assert ev(ip, "<F 1>") == "7"
    assert "\n*ERROR*\nF\nALREADY-DEFINED-ERRET-NON-FALSE-TO-REDEFINE\n" in ip.out.getvalue()
    ip.input_lines = ["<ERRET <>>"]                       # FALSE: give up
    assert ev(ip, "<DEFINE F (Y) 8>") == "#FALSE ()"
    assert ev(ip, "<F 1>") == "7"
