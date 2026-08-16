"""Round 6 of the fix arc: reader/printer forms as the MDL 55 image has them
(witnessed 2026-08-15, reports/2026-08-15-round6-read-print.md)."""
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
    return prin1_text(ip, evaluate(ip, Reader(s, ip).read()))


def test_numeric_looking_pnames_read_and_print():
    ip = _ip()
    ev(ip, "<SET A 1.2.345>")
    assert ev(ip, "<TYPE .A>") == "ATOM"
    assert rep(ip, ".A") == "\\1.2.345"
    assert ev(ip, "<SPNAME .A>") == '"1.2.345"'
    assert ev(ip, "<TYPE \\123>") == "ATOM"
    for pn, printed in (("123456789", "\\123456789"), ("12A", "12A"), ("1.5", "\\1.5"),
                        ("-3", "\\-3"), ("*77*", "*77*"), ("1E3", "\\1E3"),
                        ("3.", "\\3."), ("A B", "A\\ B")):
        assert rep(ip, '<ATOM "%s">' % pn) == printed + "!-#FALSE ()"
    assert rep(ip, "DMX.MAKE") == "DMX.MAKE"


def test_tuple_offset_and_locatives_print():
    ip = _ip()
    ev(ip, '<DEFINE TT ("TUPLE" T) <PRIN1 .T> <TYPE .T>>')
    assert ev(ip, "<TT 42 43>") == "TUPLE"
    assert ip.out.getvalue() == "[42 43]"                     # bare, while live
    assert rep(ip, "<OFFSET 1 '<CHANNEL FIX>>") == "%<OFFSET 1 '<CHANNEL FIX>>"
    assert ev(ip, "<TYPE %<OFFSET 1 '<CHANNEL FIX>>>") == "OFFSET"
    with pytest.raises(MDLError):
        ev(ip, "<OFFSET 2>")                                  # both arguments
    ev(ip, "<SET V [1 2 3]>")
    assert rep(ip, "<AT .V 2>") == "#LOCV 2"
    ev(ip, "<SET L (1 2)>")
    assert rep(ip, "<AT .L 1>") == "#LOCL 1"
    ev(ip, "<SET X 10>")
    assert rep(ip, "<LLOC X>") == "#LOCD 10"
    ev(ip, "<SETG G 4>")
    assert rep(ip, "<GLOC G>") == "%<GLOC G T>"
    assert rep(ip, '<AT "ABC" 2>') == "#LOCS !\\B"
    assert rep(ip, "<AT ![1 2!] 1>") == "#LOCU 1"
    ev(ip, "<PUTPROP L NUMB 5>")
    assert rep(ip, "<GETPL L NUMB>") == "#LOCAS 5"


def test_channel_radix_slot_and_fload_inchan(tmp_path):
    ip = _ip()
    ip._file_root = str(tmp_path)
    (tmp_path / "radix.mud").write_text(
        "<SETG A 10>\n<PUT .INCHAN 18 8>\n<SETG B 10>\n<SETG C <TYPE .INCHAN>>\n")
    assert ev(ip, '<FLOAD "RADIX MUD">') == '"DONE"'
    assert ev(ip, ",A") == "10"
    assert ev(ip, ",B") == "8"
    assert ev(ip, ",C") == "CHANNEL"
    (tmp_path / "nums.mud").write_text("10 \n")
    ev(ip, '<SET C <OPEN "READ" "NUMS MUD">>')
    ev(ip, "<PUT .C 18 8>")
    assert ev(ip, "<READ .C>") == "8"


def test_bang_character_read_table_entries():
    ip = _ip()
    ev(ip, "<SET READ-TABLE <IVECTOR 256 0>>")
    ev(ip, "<PUT .READ-TABLE <+ 129 <ASCII !\\Z>> <FUNCTION (C) (BANG .C)>>")
    assert ev(ip, "[!Z]") == "[(BANG !\\Z)]"
    assert ev(ip, "![1 2!]") == "![1 2!]"                     # ![ untouched


def test_trailers_print_through_the_name_atom():
    ip = _ip()
    assert rep(ip, "A!-B!-C") == "A!-B!-C"
    ev(ip, '<PACKAGE "ZOP" "IZOP"> <ENTRY QQQ> <SETG QQQ 42> <ENDPACKAGE>')
    # an atom on a NEW oblist named by INITIAL's ZOP prints !-ZOP (the name
    # atom is on the path), not the registry key
    assert rep(ip, "<OBLIST? QQQ!-ZOP>").startswith("#OBLIST")
    assert rep(ip, "QQQ!-ZOP") == "QQQ!-ZOP"
