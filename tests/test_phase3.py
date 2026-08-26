"""Phase 3 — shared substructures, associations, oblists, macros, NEWSTRUC."""

import os

import pytest

from pymdl import evaluate, new_interpreter, read_all, unparse
from pymdl import types as T
from pymdl.env import MDLError


def ev(src, interp):
    r = None
    for o in read_all(src):
        r = evaluate(interp, o)
    return r


def s(src, interp):
    return unparse(ev(src, interp))


@pytest.fixture
def ip():
    return new_interpreter()


# --- shared substructures --------------------------------------------------
def test_rest_shares_storage(ip):
    s("<SET V [10 20 30 40]>", ip)
    s("<SET R <REST .V 2>>", ip)  # view onto [30 40]
    s("<PUT .R 1 99>", ip)  # mutate through the view
    assert s(".V", ip) == "[10 20 99 40]"  # visible in the original
    assert s(".R", ip) == "[99 40]"


def test_top_back(ip):
    # VECTOR/UVECTOR/STRING are blocks, so a REST keeps the earlier elements reachable
    s("<SET V [1 2 3 4]>", ip)
    s("<SET R <REST .V 3>>", ip)
    assert s(".R", ip) == "[4]"
    assert s("<TOP .R>", ip) == "[1 2 3 4]"
    assert s("<BACK .R 1>", ip) == "[3 4]"  # offset 3 -> 2


def test_top_back_list_errors(ip):
    # a LIST is singly-linked, so RESTed-off elements are unreachable: BACK/TOP error
    # (appendix 1, "a list cannot be BACKed or TOPped")
    s("<SET L (1 2 3 4)>", ip)
    s("<SET R <REST .L 3>>", ip)
    with pytest.raises(MDLError):
        s("<TOP .R>", ip)
    with pytest.raises(MDLError):
        s("<BACK .R 1>", ip)


def test_putrest(ip):
    s("<SET V (1 2 3)>", ip)
    s("<PUTREST .V (9 8)>", ip)
    assert s(".V", ip) == "(1 9 8)"


def test_putrest_tail_pointer_stays_valid_under_splice(ip):
    # cons semantics (ch7.6.1): a tail pointer (a REST) must remain valid when the
    # spine is spliced elsewhere -- PUTREST relinks a cdr, it doesn't mutate a shared
    # array.  (This is the ZILCH EMIT instruction-list bug.)
    s("<SET H (a b c)>", ip)
    s("<SET ZL <REST .H 2>>", ip)  # ZL = (c), the true tail
    s("<PUTREST <REST .H 1> (X Y Z W)>", ip)
    assert s(".H", ip) == "(a b X Y Z W)"  # head sees the splice
    assert s(".ZL", ip) == "(c)"  # the old tail pointer is unaffected
    # the EMIT idiom accumulates correctly through a shared tail pointer
    s('<DEFINE EM ("TUPLE" T) <MAPF <> <FUNCTION (I) <SETG ZL <REST <PUTREST ,ZL (.I)>>>> .T>>', ip)
    s("<SET HEAD (A)>", ip)
    s("<SETG ZL .HEAD>", ip)
    s("<EM PUSH 0>", ip)
    s("<EM RSTACK>", ip)
    assert s(".HEAD", ip) == "(A PUSH 0 RSTACK)"
    # the classic splice-out example (ch7.6.1.1)
    s("<SET NUMS (1 2 3 4 5 6 7 8 9)>", ip)
    s("<PUTREST <REST .NUMS 3> <REST .NUMS 7>>", ip)
    assert s(".NUMS", ip) == "(1 2 3 4 8 9)"


def test_memq_returns_shared_tail(ip):
    s("<SET V [1 2 3 4]>", ip)
    s("<PUT <MEMQ 3 .V> 1 77>", ip)
    assert s(".V", ip) == "[1 2 77 4]"


def test_member_string_substring_search(ip):
    # docs/mdl/8.2.2: with PRIMTYPE STRING args, MEMBER/MEMQ do a SUBSTRING search,
    # returning the REST of the 2nd arg at the match (used by FINDATOM wildcards).
    assert s('<MEMBER "PART" "SUM OF PARTS">', ip) == '"PARTS"'  # manual example
    assert s('<MEMQ "PART" "SUM OF PARTS">', ip) == '"PARTS"'
    assert s('<MEMBER "VAR" "MYVAR1">', ip) == '"VAR1"'
    assert s('<MEMBER "XYZ" "MYVAR1">', ip) == "#FALSE ()"


def test_memq_member_nonstructure_is_mdl_error(ip):
    # MEMQ/MEMBER on a non-structured 2nd arg signal a catchable MDL TYPE error,
    # not a raw Python AttributeError (regression: docs/reports memq AttributeError).
    from pymdl.env import MDLError

    for src in ("<MEMQ 1 2>", "<MEMBER 1 2>", "<MEMQ !\\. 0>"):
        with pytest.raises(MDLError):
            ev(src, ip)
    # still works on every STRUCTURED type, including STRING
    assert s("<MEMQ 2 (1 2 3)>", ip) == "(2 3)"
    assert s('<MEMQ !\\b "abc">', ip) == '"bc"'
    assert s("<MEMBER 2 [1 2 3]>", ip) == "[2 3]"
    assert T.is_false(ev("<MEMQ 9 (1 2 3)>", ip))


def test_mapf_nonstructure_is_mdl_error(ip):
    # MAPF/MAPR over a non-structure signal a catchable MDL TYPE error, not a raw
    # AttributeError (regression: docs/reports mapf-slen-raw-attributeerror).
    from pymdl.env import MDLError

    for src in ("<MAPF <> ,LENGTH <QUOTE FOO>>", "<MAPR <> ,LENGTH 5>"):
        with pytest.raises(MDLError):
            ev(src, ip)
    assert s("<MAPF ,LIST <FUNCTION (N) <* .N .N>> '(1 2 3)>", ip) == "(1 4 9)"


def test_mapf_no_structures_is_function_driven(ip):
    # <MAPF fin fcn> with NO structures: apply fcn to no args until it MAPSTOPs /
    # MAPLEAVEs (regression: docs/reports mapf-structureless-form-rejected).
    ev("<SETG N 0>", ip)
    assert (
        s(
            "<MAPF ,LIST <FUNCTION () <COND (<G? <SETG N <+ ,N 1>> 3> <MAPSTOP>)"
            "                                (T ,N)>>>",
            ip,
        )
        == "(1 2 3)"
    )
    ev("<SETG N 0>", ip)
    assert (
        s(
            '<MAPF ,LIST <FUNCTION () <COND (<G? <SETG N <+ ,N 1>> 5> <MAPLEAVE "z">)'
            "                                (T ,N)>>>",
            ip,
        )
        == '"z"'
    )


# --- associations ----------------------------------------------------------
def test_putprop_getprop(ip):
    s("<PUTPROP FOO COLOR RED>", ip)
    assert s("<GETPROP FOO COLOR>", ip) == "RED"
    assert T.is_false(ev("<GETPROP FOO SIZE>", ip))


def test_put_get_on_atom(ip):
    s("<PUT BAR DECL '<OR ATOM FALSE>>", ip)  # QUOTE keeps the form literal
    assert s("<GET BAR DECL>", ip) == "<OR ATOM FALSE>"


def test_putprop_remove(ip):
    s("<PUTPROP A B C>", ip)
    s("<PUTPROP A B>", ip)  # 2-arg removes
    assert T.is_false(ev("<GETPROP A B>", ip))


# --- oblists ---------------------------------------------------------------
def test_oblist_intern(ip):
    s("<SET OB <MOBLIST MYOB>>", ip)
    a1 = ev('<INSERT "WORD" .OB>', ip)
    a2 = ev('<LOOKUP "WORD" .OB>', ip)
    assert isinstance(a1, T.Atom) and a1 is a2  # interned: same object
    assert T.is_false(ev('<LOOKUP "NOPE" .OB>', ip))


# --- macros (DEFMAC expand) ------------------------------------------------
def test_defmac_expand(ip):
    # INC builds <SET X <+ .X 1>> and the expansion is evaluated
    s("<DEFMAC INC ('A) <FORM SET .A <FORM + <FORM LVAL .A> 1>>>", ip)
    s("<SET N 5>", ip)
    s("<INC N>", ip)
    assert s(".N", ip) == "6"


# --- NEWSTRUC / OFFSET / FLAGWORD ------------------------------------------
def test_newstruc_offset(ip):
    s("<NEWSTRUC PT VECTOR PX FIX PY FIX>", ip)
    assert isinstance(ev(",PX", ip), T.Offset)
    s("<SET P <CHTYPE [3 4] PT>>", ip)
    assert s("<PX .P>", ip) == "3"  # offset applied as accessor
    s("<PX .P 30>", ip)  # offset applied as setter
    assert s("<PX .P>", ip) == "30"
    assert s("<PUT .P ,PY 40>", ip) == "#PT [30 40]"  # offset as PUT index


def test_flagword(ip):
    s("<FLAGWORD AAA <> BBB <> CCC <>>", ip)
    assert s(",AAA", ip) == "1"
    assert s(",BBB", ip) == "2"
    assert s(",CCC", ip) == "4"


def test_bit_ops(ip):
    # ch18: bit ops return a WORD (printed in octal); the game CHTYPEs to FIX
    assert s("<ANDB 12 10>", ip) == "#WORD *000000000010*"  # 8
    assert s("<ORB 12 10>", ip) == "#WORD *000000000016*"  # 14
    assert s("<XORB 12 10>", ip) == "#WORD *000000000006*"  # 6
    assert s("<LSH 1 4>", ip) == "#WORD *000000000020*"  # 16
    assert s("<CHTYPE <ANDB 12 10> FIX>", ip) == "8"  # ...back to FIX


def test_and_p_or_p(ip):
    assert s("<AND? 1 2 3>", ip) == "3"
    assert T.is_false(ev("<AND? 1 <> 3>", ip))
    assert s("<OR? <> 7 8>", ip) == "7"


def test_psetg_msetg(ip):
    s("<PSETG GG '[A B]>", ip)
    assert s(",GG", ip) == "[A B]"


# --- corpus: the real Zork definition + constructor files load -------------
# the suite carries its own Zork: tests/zork/src.  This used to hunt for
# an external clone (~/zork-1-mdl), which made the tests depend on a
# directory outside the repo -- and skip, silently, when it moved.
ZORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zork", "src")


@pytest.mark.skipif(not os.path.isdir(ZORK), reason="zork-1 clone not present")
def test_load_defs_and_rooms():
    """zork-1977-06-12's own definition units evaluate, in the interpreter the
    game is actually loaded in.

    Was defs.63 + lcf/makstr.7 from 1977-12-15, in a full new_interpreter().
    June's three definition-bearing units are defs/rooms/mazer.
    Two things changed with the generation.  June's field offsets are plain
    FIXes where December's makstr made OFFSETs, and June has no makstr at all
    -- its structure macros are in defs.mud and its constructors come with
    rooms.mud.

    And it must be loaded CORE-ONLY, which is the interesting part: in a full
    interpreter June's units get 89/90 and 51/52 with the constructors left
    unassigned, because the Python prim shims collide with defs.mud's own
    definitions.  Core-only -- where the game supplies its own prims, as
    py/load.py does it -- both files evaluate whole.  A test that loaded them
    the December way would have been quietly measuring the collision.
    """
    from zork.versions import _load_source_file, _new_core_interpreter

    # via the loader's own file reader, not a hand-rolled eval loop: a system
    # load runs with .REDEFINE true (5.4), and rooms.mud legitimately redefines
    # DROP.  Evaluating the forms bare gets ALREADY-DEFINED-ERRET-NON-FALSE-TO-
    # REDEFINE on form 13 -- which is the era refusing a redefinition correctly,
    # not a defect in the file.
    ip = _new_core_interpreter()
    for rel in ("defs.mud", "rooms.mud", "mazer.mud"):
        ok, total, asm, first = _load_source_file(ip, os.path.join(ZORK, rel))
        assert first is None, "%s: %s" % (rel, first)
        assert ok == total, "%s: %d/%d forms evaluated" % (rel, ok, total)
    # the structure field offsets defs.mud defines, as FIXes
    assert ip.gval("OFLAGS").type_name == "FIX"
    assert ip.gval("RDESC1").type_name == "FIX"
    assert ip.gval("ODESC1").type_name == "FIX"
    # rooms.mud's own entry point, and mazer.mud's room lookup -- the unit
    # boundaries are real: FIND-ROOM is mazer's, not rooms'
    assert ip.gval("START").type_name == "FUNCTION"
    assert ip.gval("FIND-ROOM").type_name == "FUNCTION"
