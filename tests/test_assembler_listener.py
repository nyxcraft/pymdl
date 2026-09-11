"""The assembler, the unassembler and the type vector, from a bare listener --
what chapter 35 of the book says a session sees.  Measured 2026-09-10; the
three defects this pins were found writing the chapter:

  * CODING's MESSAGE-CHANNEL came up as the STRING "TTY:", which ASSEMBLE's
    own DECL refuses when the assembler runs interpreted, so a plain
    <FILE-ASSEMBLE "x.mud"> died TYPE-MISMATCH.  The era's assem.info says
    the initial value is "what .OUTCHAN was when loaded"; it is now.
  * the SQUOZE package was a pymac shell over a ROOT builtin, and coding.mud
    MOVES the atom SQUOZE onto the OP oblist and redefines it as its own
    pseudo-op -- after which UNASSM's <USE "SQUOZE"> found nothing, its
    $TLOSE stayed unbound, and UNASSEMBLE of anything with a type word died.
    The package is the era's MDL now (mprog/squoze.undr04).
  * MUDOBJ answered #FALSE for every address and the MUDREF printer compared
    the word against an empty table, so every interpreter reference printed
    as octal; and ALLTYPES was not in code order, so TYPE-CODE names came out
    one type off (FIX printed as FLOAT).  MDL 55's ALLTYPES was measured
    (LOSE first, INTERNAL in the unnamed codes) and is the lead here.
"""

import io

import pymdl
from pymdl import unparse

ADD1 = """<TITLE ADD1>
<DECLARE ("VALUE" FIX FIX)>
<MOVE B* 1 (AB)>
<ADDI B* 1>
<MOVSI A* <TYPE-CODE FIX>>
<JRST FINIS>
<END>
"""


def _ip(root):
    ip = pymdl.new_interpreter()
    ip._file_root = str(root)
    ip.out = io.StringIO()
    return ip


def _ev(ip, text):
    ip.out = io.StringIO()
    return unparse(pymdl.evaluate_str(text, ip), ip)


def test_file_assemble_from_a_bare_listener_with_the_default_message_channel(tmp_path):
    (tmp_path / "add1.mud").write_text(ADD1)
    ip = _ip(tmp_path)
    _ev(ip, '<USE "CODING">')
    assert _ev(ip, "<TYPE .MESSAGE-CHANNEL>") == "CHANNEL"  # assem.info line 26
    assert _ev(ip, '<FILE-ASSEMBLE "add1.mud" "add1.nbin" T>') == "(ADD1)"
    out = ip.out.getvalue()
    assert "TITLE:  ADD1" in out and "DONE IN" in out  # printed on the messages channel
    assert _ev(ip, "<TYPE ,ADD1>") == "RSUBR"
    assert _ev(ip, "<ADD1 41>") == "42"
    assert _ev(ip, "<TYPE <1 ,ADD1>>") == "CODE"
    fresh = _ip(tmp_path)
    assert _ev(fresh, '<FLOAD "add1.nbin">') == '"DONE"'
    assert _ev(fresh, "<ADD1 1>") == "2"


def test_the_squoze_package_survives_coding_and_is_the_eras_function(tmp_path):
    ip = _ip(tmp_path)
    builtin = _ev(ip, '<CHTYPE <SQUOZE "FOO"> FIX>')  # the interpreter's own
    assert builtin == str(0o14544175000)
    _ev(ip, '<USE "CODING">')
    _ev(ip, '<USE "SQUOZE">')
    assert _ev(ip, "<TYPE ,SQUOZE>") == "FUNCTION"  # mprog/squoze.undr04's DEFINE
    assert _ev(ip, '<SQUOZE "FOO">') == "#WORD *014544175000*"
    assert _ev(ip, '<CHTYPE <SQUOZE "FOO"> FIX>') == builtin
    assert _ev(ip, '<SQUOZE "FOO" *17*>') == "#WORD *754544175000*"


def test_unassemble_names_type_codes_and_interpreter_symbols(tmp_path):
    (tmp_path / "add1.mud").write_text(ADD1)
    ip = _ip(tmp_path)
    _ev(ip, '<USE "CODING">')
    _ev(ip, '<FILE-ASSEMBLE "add1.mud" "add1.nbin" T>')
    _ev(ip, '<USE "UNASSM">')
    assert _ev(ip, "<UNASSEMBLE ,ADD1 ,OUTCHAN <>>") == "T"
    out = ip.out.getvalue()
    assert "<TITLE ADD1>" in out
    assert '<DECLARE ("VALUE" FIX FIX)>' in out
    assert "<MOVSI\tA* <TYPE-CODE FIX>>" in out  # not FLOAT: ALLTYPES is in code order
    assert "<JRST\t|FINIS >" in out  # MUDOBJ + the era's OUTPUT-MUDREF shape
    # MUDOBJ is ATOSQ's address-to-squoze, and SQUOTA takes it back
    assert _ev(ip, "<SQUOTA <MUDOBJ 230992>>") == "230992"
    assert _ev(ip, "<MUDOBJ 262143>") == "#FALSE ()"  # no symbol at 777777


def test_alltypes_is_mdl55s_vector_in_code_order():
    ip = pymdl.new_interpreter()
    assert _ev(ip, "<1 <ALLTYPES>>") == "LOSE"
    assert _ev(ip, "<2 <ALLTYPES>>") == "FIX"
    assert _ev(ip, "<5 <ALLTYPES>>") == "INTERNAL"  # code 4 has no TYPE
    assert _ev(ip, "<57 <ALLTYPES>>") == "WORD"
    assert _ev(ip, "<83 <ALLTYPES>>") == "OFFSET"  # code 82 = NUMPRI, the last built-in
    # element k+1 is the TYPE whose code is k, for every named built-in
    vec = _ev(ip, "<ALLTYPES>").strip("[]").split()
    for k, name in enumerate(vec[:83]):
        if name != "INTERNAL":
            assert _ev(ip, "<CHTYPE <TYPE-C %s> FIX>" % name) == str(k), name
