"""The association plumbing era code reaches through PUTPROP/GET (ch15.2.2,
15.3, 21.5.1, appendix 5), as the MDL 55 image has it (witnessed
2026-08-15, reports/2026-08-15-round3-associations.md)."""
import io

from pymdl import new_interpreter, unparse
from pymdl.eval import evaluate
from pymdl.reader import Reader


def _ip():
    ip = new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(evaluate(ip, Reader(s, ip).read()))


def test_the_system_oblists_are_named_both_ways():
    ip = _ip()
    assert ev(ip, "<==? <GET INITIAL OBLIST> <1 .OBLIST>>") == "T"
    assert ev(ip, "<==? <GET ROOT OBLIST> <ROOT>>") == "T"
    assert ev(ip, "<==? <GET ERRORS OBLIST> <ERRORS>>") == "T"
    assert ev(ip, "<==? <GET INTERRUPTS OBLIST> <INTERRUPTS>>") == "T"
    assert ev(ip, "<TYPE <GET MUDDLE OBLIST>>") == "OBLIST"
    assert ev(ip, "<GET <ERRORS> OBLIST>") == "ERRORS"
    assert ev(ip, "<GET <ROOT> OBLIST>") == "ROOT"
    assert ev(ip, "<GET <1 .OBLIST> OBLIST>") == "INITIAL"


def test_read_created_oblists_are_named_and_the_name_lands_in_the_default():
    # the 55: QQ!-NEWOB -> <GET NEWOB OBLIST> the 13-bucket oblist, <GET <it>
    # OBLIST> the atom NEWOB, which READ inserted into <1 .OBLIST>
    ip = _ip()
    ev(ip, "QQ!-NEWOB")
    assert ev(ip, "<TYPE <GET NEWOB OBLIST>>") == "OBLIST"
    assert ev(ip, "<LENGTH <GET NEWOB OBLIST>>") == "13"
    assert ev(ip, "<GET <GET NEWOB OBLIST> OBLIST>") == "NEWOB"
    assert ev(ip, "<==? <OBLIST? NEWOB> <1 .OBLIST>>") == "T"
    assert ev(ip, "<==? <OBLIST? QQ!-NEWOB> <GET NEWOB OBLIST>>") == "T"
    # recursive trailers: A!-B!-C names C's oblist by C, B's by B!-C
    ev(ip, "A!-B!-C")
    assert ev(ip, "<TYPE <GET C OBLIST>>") == "OBLIST"
    assert ev(ip, "<==? <GET B!-C OBLIST> <OBLIST? A!-B!-C>>") == "T"


def test_the_empty_trailer_is_root_whatever_the_path():
    ip = _ip()
    ev(ip, "<SET ZZ <MOBLIST ZZ 5>>")
    ev(ip, "<BLOCK (.ZZ)>")
    assert ev(ip, "<TYPE!- 1>") == "FIX"
    ev(ip, "<ENDBLOCK!->")
    assert ev(ip, "<TYPE 1>") == "FIX"


def test_a_trailer_name_not_on_the_path_names_a_new_oblist():
    # the 55: after <PACKAGE "ZOP" "IZOP"> ... <ENDPACKAGE>, QQQ!-ZOP typed at
    # top level is a NEW atom on a NEW oblist -- ZOP is not on the path
    ip = _ip()
    ev(ip, '<PACKAGE "ZOP" "IZOP"> <ENTRY QQQ> <SETG QQQ 42> <ENDPACKAGE>')
    assert ev(ip, "<==? <OBLIST? QQQ!-ZOP> <GET ZOP!-PACKAGE OBLIST>>") == "#FALSE ()"
    assert ev(ip, "<GASSIGNED? QQQ!-ZOP>") == "#FALSE ()"


def test_monitor_iheaders_hang_under_read_and_write_interrupts():
    ip = _ip()
    ev(ip, "<SET OB (1 2)>")
    assert ev(ip, "<GET <LLOC OB> READ!-INTERRUPTS>") == "#FALSE ()"
    ev(ip, '<SET E1 <EVENT "READ" 1 <LLOC OB>>>')
    assert ev(ip, "<==? <GET <LLOC OB> READ!-INTERRUPTS> .E1>") == "T"
    assert ev(ip, '<==? <EVENT "READ" 5 <LLOC OB>> .E1>') == "T"
    ev(ip, "<OFF .E1>")
    assert ev(ip, "<GET <LLOC OB> READ!-INTERRUPTS>") == "#FALSE ()"
    ev(ip, '<SET E2 <EVENT "WRITE" 1 <LLOC OB>>>')
    assert ev(ip, "<==? <GET <LLOC OB> WRITE!-INTERRUPTS> .E2>") == "T"
    assert ev(ip, "<TYPE <GET ,INCHAN INTERRUPT>>") == "IHEADER"


def test_null_is_the_rubout_atom_and_initial_has_151_buckets():
    ip = _ip()
    assert ev(ip, "<TYPE ,NULL>") == "ATOM"
    assert ev(ip, "<ASCII <1 <SPNAME ,NULL>>>") == "127"
    assert ev(ip, "<LENGTH <SPNAME ,NULL>>") == "1"
    assert ev(ip, "<LENGTH <1 .OBLIST>>") == "151"
    assert ev(ip, "<LENGTH <ROOT>>") == "151"
