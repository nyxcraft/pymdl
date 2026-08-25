"""Phase 2 — evaluator and core SUBR/FSUBRs."""

import io

import pytest

from pymdl import evaluate, new_interpreter, read, read_all, unparse
from pymdl import types as T
from pymdl.env import MDLError
from pymdl.subrs.arith import wrap_fix


def ev(src, interp=None):
    interp = interp or new_interpreter()
    r = None
    for o in read_all(src):
        r = evaluate(interp, o)
    return r


def s(src, interp=None):
    return unparse(ev(src, interp))


# --- arithmetic ------------------------------------------------------------
@pytest.mark.parametrize(
    "src,want",
    [
        ("<+ 1 2 3>", "6"),
        ("<* 4 5>", "20"),
        ("<- 10 3 2>", "5"),
        ("</ 17 5>", "3"),
        ("<MOD 17 5>", "2"),
        ("<MOD -17 5>", "3"),  # number-theoretic residue
        ("</ 2>", "0"),
        ("</ 2.0>", "0.5"),  # 1-arg / acts as </ 1 N> (3.5)
        ("<MIN 3 1 2>", "1"),
        ("<MAX 3 1 2>", "3"),
        ("<ABS -4>", "4"),
        ("<+ 1.0 2>", "3.0"),
        ("<+>", "0"),
        ("<* 2 3.0>", "6.0"),
    ],
)
def test_arith(src, want):
    assert s(src) == want


def test_fix_wraparound():
    assert wrap_fix(2**35) == -(2**35)
    assert wrap_fix(2**36) == 0
    # OVERFLOW is enabled by default (ch16.9): an out-of-range + signals an error
    with pytest.raises(MDLError):
        s(f"<+ {2**35 - 1} 1>")
    # with OVERFLOW disabled, (2^35 - 1) + 1 wraps to -2^35 -- which PRINTS
    # as its octal WORD, because a decimal -34359738368 could not be READ
    # back (READ takes the digits as a magnitude, and 2^35 is past the
    # largest FIX).  MDL 55, 2026-08-16: that PROG answers *400000000000*.
    assert s(f"<PROG () <OVERFLOW <>> <+ {2**35 - 1} 1>>") == "*400000000000*"


def test_fix_float_coerce():
    assert isinstance(ev("<FIX 3.9>"), T.Fix)
    assert ev("<FIX 3.9>").value == 3
    assert isinstance(ev("<FLOAT 3>"), T.Float)


# --- comparisons / equality -----------------------------------------------
def test_compare():
    assert s("<G? 5 3>") == "T"
    assert T.is_false(ev("<G? 3 5>"))
    assert s("<0? 0>") == "T"
    assert s("<1? 1>") == "T"


def test_eqeq_vs_eq():
    assert s("<=? (1 2) (1 2)>") == "T"  # structural
    assert T.is_false(ev("<==? (1 2) (1 2)>"))  # identity
    assert s("<==? 5 5>") == "T"  # scalars by value


# --- COND / AND / OR / NOT -------------------------------------------------
def test_cond():
    assert s("<COND (<G? 1 2> A) (T B)>") == "B"
    assert s("<COND (5 FOO)>") == "FOO"  # truthy test returns body
    assert T.is_false(ev("<COND (<>)>"))


def test_and_or_not():
    assert s("<AND 1 2 3>") == "3"
    assert T.is_false(ev("<AND 1 <> 3>"))
    assert s("<OR <> <> 7>") == "7"
    assert s("<NOT <>>") == "T"
    assert T.is_false(ev("<NOT 1>"))


# --- DEFINE / FUNCTION / recursion / params --------------------------------
def test_define_and_call():
    ip = new_interpreter()
    s("<DEFINE SQ (N) <* .N .N>>", ip)
    assert s("<SQ 9>", ip) == "81"


def test_recursion():
    ip = new_interpreter()
    s("<DEFINE FACT (N) <COND (<L? .N 2> 1) (T <* .N <FACT <- .N 1>>>)>>", ip)
    assert s("<FACT 6>", ip) == "720"


def test_optional_and_aux():
    ip = new_interpreter()
    s('<DEFINE F (A "OPTIONAL" (B 10) "AUX" (C 0)) <SET C <+ .A .B>> .C>', ip)
    assert s("<F 5>", ip) == "15"
    assert s("<F 5 100>", ip) == "105"


def test_define_redefine_guarded():
    # manual 5.4: DEFINE errors if EVAL of its first arg already has a GVAL,
    # unless .REDEFINE is non-FALSE (initially <UNASSIGN REDEFINE>).
    ip = new_interpreter()
    s("<DEFINE G () 1>", ip)
    with pytest.raises(MDLError):  # second DEFINE of G -> error
        s("<DEFINE G () 2>", ip)
    assert s("<G>", ip) == "1"  # original definition intact
    # the REDEFINE switch lets it through, then can be restored
    s("<SET REDEFINE T>", ip)
    s("<DEFINE G () 2>", ip)
    assert s("<G>", ip) == "2"
    s("<SET REDEFINE <>>", ip)
    with pytest.raises(MDLError):
        s("<DEFINE G () 3>", ip)


def test_anonymous_function_apply():
    assert s("<APPLY <FUNCTION (X Y) <+ .X .Y>> 3 4>") == "7"


# --- SET / SETG / LVAL / GVAL / VALUE --------------------------------------
def test_binding():
    ip = new_interpreter()
    s("<SET X 5>", ip)
    s("<SETG Y 9>", ip)
    assert s("<+ .X ,Y>", ip) == "14"
    assert s("<VALUE X>", ip) == "5"
    assert s("<GASSIGNED? Y>", ip) == "T"
    assert T.is_false(ev("<ASSIGNED? NOPE>", ip))


# --- structures ------------------------------------------------------------
def test_structure_ops():
    assert s("<LENGTH (A B C)>") == "3"
    assert s("<EMPTY? ()>") == "T"
    assert s("<NTH [10 20 30] 2>") == "20"
    assert s("<REST (1 2 3 4)>") == "(2 3 4)"
    assert s("<REST (1 2 3 4) 2>") == "(3 4)"
    assert s("<SUBSTRUC (A B C D E) 1 2>") == "(B C)"
    assert s('<STRING "ab" !\\c "de">') == '"abcde"'


def test_put_mutates():
    ip = new_interpreter()
    s("<SET V [1 2 3]>", ip)
    s("<PUT .V 2 99>", ip)
    assert s(".V", ip) == "[1 99 3]"


def test_memq_member():
    assert s("<MEMQ 3 (1 2 3 4)>") == "(3 4)"
    assert T.is_false(ev("<MEMQ 9 (1 2 3)>"))
    assert s("<MEMBER (1) ((0) (1) (2))>") == "((1) (2))"


def test_eqeq_atom_respects_type():
    # appendix-1/8.2.2: ==? compares the whole pair (TYPE + value), so an atom
    # CHTYPEd to a different TYPE is NOT ==? to the original or a differently-typed
    # copy -- ZILCH's PEEPH relies on this (MEMQ of a #LABEL vs an #INS).
    ip = new_interpreter()
    s("<NEWTYPE INS ATOM>", ip)
    s("<NEWTYPE LABEL ATOM>", ip)
    assert s("<==? <CHTYPE FOO INS> <CHTYPE FOO LABEL>>", ip) == "#FALSE ()"
    assert s("<==? FOO <CHTYPE FOO INS>>", ip) == "#FALSE ()"
    assert s("<==? <CHTYPE FOO INS> <CHTYPE FOO INS>>", ip) == "T"  # same atom+type
    assert s("<==? FOO FOO>", ip) == "T"
    assert T.is_false(ev("<MEMQ <CHTYPE FOO LABEL> (<CHTYPE FOO INS>)>", ip))


def test_member_bytes_substring():
    # 8.2.2: MEMBER/MEMQ of two PRIMTYPE BYTES does a sub-BYTES search (like the
    # STRING substring case), returning the REST at the first match.
    assert s("<MEMBER <BYTES 8 2 3> <BYTES 8 1 2 3 4>>") == "#8 {2 3 4}"
    assert s("<MEMQ <BYTES 8 2 3> <BYTES 8 1 2 3 4>>") == "#8 {2 3 4}"
    assert T.is_false(ev("<MEMBER <BYTES 8 9> <BYTES 8 1 2 3>>"))
    assert s("<MEMBER 3 <BYTES 8 1 2 3 4>>") == "#8 {3 4}"  # FIX element search


def test_constructors():
    assert s("<LIST 1 2 3>") == "(1 2 3)"
    assert s("<VECTOR 1 2>") == "[1 2]"
    assert s("<IVECTOR 3 0>") == "[0 0 0]"


# --- MAP family ------------------------------------------------------------
def test_mapf():
    assert s("<MAPF ,LIST <FUNCTION (X) <* .X .X>> (1 2 3 4)>") == "(1 4 9 16)"
    # parallel iteration over two structures
    assert s("<MAPF ,VECTOR <FUNCTION (A B) <+ .A .B>> (1 2 3) [10 20 30]>") == "[11 22 33]"
    # FALSE finalizer returns last value
    assert s("<MAPF <> <FUNCTION (X) .X> (1 2 9)>") == "9"


def test_mapleave():
    assert (
        s("<MAPF ,LIST <FUNCTION (X) <COND (<G? .X 3> <MAPLEAVE STOP>) (T .X)>> (1 2 3 4 5)>")
        == "STOP"
    )


# --- PROG / REPEAT / RETURN / AGAIN ----------------------------------------
def test_prog_repeat():
    src = (
        "<PROG ((I 0) (S 0)) <REPEAT ()"
        " <COND (<G? .I 5> <RETURN .S>)>"
        " <SET S <+ .S .I>> <SET I <+ .I 1>>>>"
    )
    assert s(src) == "15"


def test_named_activation_return():
    src = (
        "<PROG OUT ((I 0)) <REPEAT ((J 0))"
        " <COND (<==? .J 3> <RETURN .I .OUT>)>"
        " <SET I <+ .I .J>> <SET J <+ .J 1>>>>"
    )
    assert s(src) == "3"


# --- types -----------------------------------------------------------------
def test_type_ops():
    ip = new_interpreter()
    assert s("<TYPE 5>", ip) == "FIX"
    assert s("<PRIMTYPE [1 2]>", ip) == "VECTOR"
    # CHTYPE (6.3.4) needs the target to be a TYPE whose TYPEPRIM matches: NEWTYPE first
    s("<NEWTYPE ROOM VECTOR>", ip)
    s("<NEWTYPE FOO VECTOR>", ip)
    assert s("<CHTYPE [A B] ROOM>", ip) == "#ROOM [A B]"
    assert s("<TYPE <CHTYPE [1] FOO>>", ip) == "FOO"


def test_newtype():
    ip = new_interpreter()
    s("<NEWTYPE BUZZ STRING>", ip)
    assert "BUZZ" in ip.newtypes


def test_chtype_enforces_primtype_and_valid_type():
    # 6.3.4: target must name a TYPE and <PRIMTYPE any> == <TYPEPRIM type>.
    ip = new_interpreter()
    assert s("<CHTYPE (+ 2 2) FORM>", ip) == "<+ 2 2>"  # LIST -> FORM (both LIST)
    assert s("<CHTYPE 65 CHARACTER>", ip) == "!\\A"  # FIX<->CHAR reinterpret (WORD)
    with pytest.raises(MDLError):
        ev("<CHTYPE [1 2] FORM>", ip)  # VECTOR -> FORM: primtype clash
    with pytest.raises(MDLError):
        ev("<CHTYPE 1 NOTATYPE>", ip)  # unknown target type


def test_alltypes_is_full_set_plus_newtypes():
    # 6.4.1: every TYPE TYPE/PRIMTYPE can return, not just a handful.
    ip = new_interpreter()
    assert s("<MEMQ CHANNEL <ALLTYPES>>", ip) != "#FALSE ()"
    assert s("<MEMQ TEMPLATE <ALLTYPES>>", ip) != "#FALSE ()"
    s("<NEWTYPE GARGLE FIX>", ip)
    assert s("<MEMQ GARGLE <ALLTYPES>>", ip) != "#FALSE ()"  # NEWTYPEs included
    # 6.4.1 "the very TYPE vector": one persistent VECTOR -- stable identity, and a
    # PUT into it persists across calls (look, but don't touch).
    assert s("<==? <ALLTYPES> <ALLTYPES>>", ip) == "T"
    s("<PUT <ALLTYPES> 1 GARGLE>", ip)
    assert s("<1 <ALLTYPES>>", ip) == "GARGLE"


def test_valid_type_returns_type_c():
    # 6.4.2: #FALSE if not a type, else the object <TYPE-C atom> returns (a TYPE-C).
    ip = new_interpreter()
    assert s("<TYPE <VALID-TYPE? FIX>>", ip) == "TYPE-C"
    assert s("<VALID-TYPE? NOTATYPE>", ip) == "#FALSE ()"


# --- segments --------------------------------------------------------------
def test_segment_splice():
    ip = new_interpreter()
    s("<SET L (2 3 4)>", ip)
    assert s("<LIST 1 !.L 5>", ip) == "(1 2 3 4 5)"
    assert s("<+ 1 !.L>", ip) == "10"  # 1+2+3+4


def test_segment_splices_string_characters():
    # 7.7.3: a STRING spliced as a SEGMENT contributes its CHARACTERs.
    ip = new_interpreter()
    s('<SET S "STRUNG.">', ip)
    assert s("(!.S)", ip) == "(!\\S !\\T !\\R !\\U !\\N !\\G !\\.)"
    assert s("![!.S!]", ip) == "![!\\S !\\T !\\R !\\U !\\N !\\G !\\.!]"


def test_implicit_structures_fill_with_lose_and_nul():
    # 7.5.4: with no expression, ILIST/IVECTOR/IUVECTOR fill with TYPE LOSE
    # placeholders; ISTRING fills with ^@ (NUL), not spaces.
    ip = new_interpreter()
    assert s("<TYPE <1 <ILIST 2>>>", ip) == "LOSE"
    assert s("<TYPE <1 <IVECTOR 2>>>", ip) == "LOSE"
    assert s("<UTYPE <IUVECTOR 2>>", ip) == "LOSE"
    assert [ord(c) for c in ev("<ISTRING 3>", ip).value] == [0, 0, 0]


# --- QUOTE / EVAL ----------------------------------------------------------
def test_quote_eval():
    assert s("<QUOTE <+ 1 2>>") == "<+ 1 2>"
    assert s("<EVAL <QUOTE <+ 1 2>>>") == "3"


# --- I/O -------------------------------------------------------------------
def test_io():
    ip = new_interpreter()
    buf = io.StringIO()
    ip.out = buf
    evaluate(ip, read('<PRINC "hello">'))
    evaluate(ip, read("<CRLF>"))
    evaluate(ip, read('<PRIN1 "x">'))
    assert buf.getvalue() == 'hello\n"x"'


# --- errors ----------------------------------------------------------------
def test_unbound_error():
    with pytest.raises(MDLError):
        ev("<+ .UNDEF 1>")
