"""Round 8 of the fix arc: the DECL subset and the ch11 channel semantics as
the MDL 55 image has them (witnessed 2026-08-15/16, reports/2026-08-15-
round8-decl-channels.md)."""
import io
import os

import pytest

from pymdl import new_interpreter, unparse
from pymdl.env import MDLError
from pymdl.eval import evaluate
from pymdl.reader import Reader
from pymdl.repl import prin1_text


def _ip(root=None):
    ip = new_interpreter()
    ip.out = io.StringIO()
    if root is not None:
        ip._file_root = str(root)
    return ip


def ev(ip, s):
    return prin1_text(ip, evaluate(ip, Reader(s, ip).read()))


def test_quoted_object_patterns_use_equal_not_identical():
    ip = _ip()
    assert ev(ip, "<DECL? '(1 2) ''(1 2)>") == "T"          # 14.1: "=?, not ==?"
    assert ev(ip, "<DECL? '(1 2) ''(1 3)>") == "#FALSE ()"
    assert ev(ip, "<DECL? T ''T>") == "T"


def test_bracketed_repetition_is_a_group_count():
    ip = _ip()
    assert ev(ip, "<DECL? [1 2 3] '<VECTOR [3 FIX]>>") == "T"
    assert ev(ip, "<DECL? [1 2] '<VECTOR [3 FIX]>>") == "#FALSE ()"
    assert ev(ip, '<DECL? [1 "A" 2 "B"] \'<VECTOR [2 FIX STRING]>>') == "T"
    assert ev(ip, '<DECL? [1 "A" 2] \'<VECTOR [2 FIX STRING]>>') == "#FALSE ()"
    # a positional pattern stays a MINIMUM length (14.2)
    assert ev(ip, "<DECL? [1 2 3] '<VECTOR FIX FIX>>") == "T"
    assert ev(ip, "<DECL? (1 2 3 4 5 6) '<LIST [3 FIX] [REST FIX]>>") == "T"


def test_get_and_put_decl_on_slots_and_offsets():
    ip = _ip()
    ev(ip, "<SETG MV 7>")
    ev(ip, "<MANIFEST MV>")
    assert ev(ip, "<GET-DECL <GLOC MV>>") == "MANIFEST"      # 14.7.3
    ev(ip, "<SETG GV 5>")
    ev(ip, "<GDECL (GV) FIX>")
    assert ev(ip, "<GBOUND? GV>") == "T"
    assert ev(ip, "<GET-DECL <GLOC GV>>") == "FIX"
    # 14.8: PUT-DECL of an OFFSET returns a NEW one; the argument is unchanged
    ev(ip, "<SET O <OFFSET 3 FIX>>")
    assert ev(ip, "<PUT-DECL .O 'STRING>") == "%<OFFSET 3 STRING>"
    assert ev(ip, "<GET-DECL .O>") == "FIX"


def test_decl_violations_are_type_mismatch_with_the_era_arguments():
    ip = _ip()
    with pytest.raises(MDLError) as ei:
        ev(ip, '<PROG (X) #DECL ((X) FIX) <SET X "A">>')
    assert ei.value.message == "TYPE-MISMATCH"
    assert [unparse(a) for a in ei.value._era_args] == \
        ["TYPE-MISMATCH!-ERRORS", "X", "FIX", '"A"', "SET"]


def test_boot_channels_and_sname():
    ip = _ip()
    assert ev(ip, "<==? .OUTCHAN ,OUTCHAN>") == "T"          # appendix 5
    assert ev(ip, "<==? .INCHAN ,INCHAN>") == "T"
    assert ev(ip, '<SNAME "SUB">') == '"SUB"'                # 11.1.1: SETGs SNM
    assert ev(ip, ",SNM") == '"SUB"'
    assert ev(ip, "<SNAME>") == '"SUB"'


def test_conversion_io_follows_the_lval_channels(tmp_path):
    ip = _ip(tmp_path)
    (tmp_path / "src.mud").write_text("(A B)\n42\n")
    assert ev(ip, '<PROG ((OUTCHAN <OPEN "PRINT" "OUT TXT">)) <PRINC "hello">'
                  " <CLOSE .OUTCHAN>>").startswith("#CHANNEL")
    assert (tmp_path / "out.txt").read_text() == "hello"
    assert ip.out.getvalue() == ""                           # not the terminal
    assert ev(ip, '<PROG ((INCHAN <OPEN "READ" "SRC MUD">)) <LIST <READ> <READ>>>') \
        == "((A B) 42)"
    assert ev(ip, '<PROG ((INCHAN <OPEN "READ" "SRC MUD">)) <READCHR>>') == "!\\("


def test_eof_default_is_a_call_to_error(tmp_path):
    ip = _ip(tmp_path)
    (tmp_path / "one.mud").write_text("1\n")
    ev(ip, '<SET C <OPEN "READ" "ONE MUD">>')
    assert ev(ip, "<13 .C>") == "<ERROR END-OF-FILE!-ERRORS>"    # 11.2.8 slot 13
    assert ev(ip, "<18 .C>") == "10"                             # 17.1 radix slot
    assert ev(ip, "<READ .C>") == "1"
    with pytest.raises(MDLError):                                # 11.3's default
        ev(ip, "<READ .C>")
    ev(ip, '<SET D <OPEN "READ" "ONE MUD">>')
    assert ev(ip, "<READ .D>") == "1"
    assert ev(ip, '<READ .D "DONE">') == '"DONE"'                # explicit routine


def test_file_length_rounds_to_a_multiple_of_five(tmp_path):
    ip = _ip(tmp_path)
    (tmp_path / "seven.txt").write_text("1234567")
    ev(ip, '<SET C <OPEN "READ" "SEVEN TXT">>')
    assert ev(ip, "<FILE-LENGTH .C>") == "10"                    # 11.7.5


def test_image_writes_to_its_channel_and_flatsize_bounds_itself(tmp_path):
    ip = _ip(tmp_path)
    ev(ip, '<PROG ((C <OPEN "PRINT" "IMG TXT">)) <IMAGE 65 .C> <IMAGE 10 .C> <CLOSE .C>>')
    assert (tmp_path / "img.txt").read_text() == "A\n"
    ev(ip, "<SET L (1 2)>")
    # circular -- PRINTing it would never terminate (ch7.8), so don't echo
    evaluate(ip, Reader("<PUTREST <REST .L> .L>", ip).read())
    assert ev(ip, "<FLATSIZE .L 100>") == "#FALSE ()"            # never loops
    assert ev(ip, "<FLATSIZE '(1 2) 100>") == "5"


def test_open_defaults_name1_to_input(tmp_path):
    ip = _ip(tmp_path)
    (tmp_path / "input").write_text("99\n")
    assert ev(ip, '<3 <OPEN "READ">>') == '"input"'              # 11.2.1
    assert ev(ip, "<READ <OPEN \"READ\">>") == "99"


def test_its_version_resolution(tmp_path):
    # the ITS QLOOK rule (reports/2026-08-15-its-semantics-from-the-sweep.md):
    # numbered files win in both directions; a digit-less FN2 is the answer
    # only when nothing numbered exists
    ip = _ip(tmp_path)
    (tmp_path / "unlink.plan").write_text("a\n")
    (tmp_path / "foo.12").write_text("b\n")
    (tmp_path / "foo.9").write_text("c\n")
    (tmp_path / "foo.plan").write_text("d\n")
    assert ev(ip, '<READ <OPEN "READ" "UNLINK" ">">>') == "a"
    assert ev(ip, '<READ <OPEN "READ" "FOO" ">">>') == "b"
    assert ev(ip, '<READ <OPEN "READ" "FOO" "<">>') == "c"
