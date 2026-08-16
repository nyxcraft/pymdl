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


def test_channel_shape_has_the_two_slots_below_one(tmp_path):
    # 11.2.8: a CHANNEL's visible elements are 1..19, but two more sit BELOW
    # them, reached through <TOP>: element 0 is device information and element
    # -1 is "a LIST of CHANNELs [on which] anything input or output on the
    # original CHANNEL is output".  MDL 55 (2026-08-16): <LENGTH .C> = 19,
    # <LENGTH <TOP .C>> = 21, <TYPE <NTH <TOP .C> 1>> = LIST, <NTH <TOP .C> 2>
    # = 0 -- so the CHANNEL is a VECTOR view at offset 2 of a 21-element store.
    ip = _ip(tmp_path)
    ev(ip, '<SET C <OPEN "PRINT" "SHAPE TXT">>')
    assert ev(ip, "<LENGTH .C>") == "19"
    assert ev(ip, "<LENGTH <TOP .C>>") == "21"
    assert ev(ip, "<TYPE <NTH <TOP .C> 1>>") == "LIST"
    assert ev(ip, "<NTH <TOP .C> 2>") == "0"
    ev(ip, "<CLOSE .C>")
    # the terminal channels have it too, and a real (nonzero) channel number
    # in slot 1 -- the 55 answers <1 ,OUTCHAN> = 1, "0 for internal or closed"
    assert ev(ip, "<TYPE <NTH <TOP ,OUTCHAN> 1>>") == "LIST"
    assert ev(ip, "<==? <1 ,OUTCHAN> 0>") == "#FALSE ()"
    assert ev(ip, "<==? <1 ,INCHAN> 0>") == "#FALSE ()"


def test_transcript_channels_mirror_the_output(tmp_path):
    # 11.2.8 element -1: "if this slot contains a LIST of CHANNELs, then
    # anything input or output on the original CHANNEL is output on these
    # CHANNELs" -- the era's transcript/script facility.
    ip = _ip(tmp_path)
    ev(ip, '<SET T <OPEN "PRINT" "TRANS TXT">>')
    ev(ip, '<SET C <OPEN "PRINT" "MAIN TXT">>')
    ev(ip, "<PUT <TOP .C> 1 (.T)>")
    ev(ip, '<PRINC "hello" .C>')
    ev(ip, "<CLOSE .C>")
    ev(ip, "<CLOSE .T>")
    assert (tmp_path / "main.txt").read_text() == "hello"
    assert (tmp_path / "trans.txt").read_text() == "hello"


def test_transcript_channels_mirror_the_input_too(tmp_path):
    # the same slot, the other direction: "anything INPUT or output on the
    # original CHANNEL is output on these CHANNELs" (11.2.8)
    (tmp_path / "src.txt").write_text("HELLO")
    ip = _ip(tmp_path)
    ev(ip, '<SET T <OPEN "PRINT" "TRANS TXT">>')
    ev(ip, '<SET C <OPEN "READ" "SRC TXT">>')
    ev(ip, "<PUT <TOP .C> 1 (.T)>")
    assert [ev(ip, "<READCHR .C>") for _ in range(3)] == ["!\\H", "!\\E", "!\\L"]
    ev(ip, "<CLOSE .C>")
    ev(ip, "<CLOSE .T>")
    assert (tmp_path / "trans.txt").read_text() == "HEL"


def test_get_decl_wants_a_value_slot_locative():
    # 14.7.3: GET-DECL/PUT-DECL examine "the current DECL (of either the global
    # or the local value) of an ATOM" -- named by a LOCD (from LLOC or GLOC), or
    # an OFFSET (14.8).  MDL 55 (2026-08-16): an ATOM, a FUNCTION, a FIX, a
    # STRING and a STRUCTURE locative <AT (1 2) 1> are all FIRST-ARG-WRONG-TYPE.
    ip = _ip()
    for bad in ("5", '"S"', "'V", "<AT '(1 2) 1>", "<DEFINE FF (X) .X>"):
        with pytest.raises(MDLError) as e:
            ev(ip, "<GET-DECL %s>" % bad)
        assert e.value.message == "FIRST-ARG-WRONG-TYPE"
    with pytest.raises(MDLError):
        ev(ip, "<PUT-DECL 'V FIX>")
    # and a PUT-DECL through an LLOC is remembered on that BINDING, even with
    # no enclosing #DECL to hold it: the 55 answers FIX at top level
    ev(ip, "<SET V 5>")
    assert ev(ip, "<PUT-DECL <LLOC V> FIX>") == "#LOCD 5"
    assert ev(ip, "<GET-DECL <LLOC V>>") == "FIX"


def test_gc_dump_refuses_the_control_stack(tmp_path):
    # 11.5.1: a GC-DUMP is read back by a LATER MDL, so what only means
    # something inside THIS one cannot go out.  MDL 55 (2026-08-16), dumping to
    # a real "PRINTB" channel: <FRAME>, an ACTIVATION (<PROG AC () .AC>), a
    # "TUPLE" argument and an <LLOC> are each *ERROR*
    # STRUCTURE-CONTAINS-UNDUMPABLE-TYPE (naming FRAME / FRAME / TUPLE / LOCD),
    # and so is a LIST that merely CONTAINS one.
    ip = _ip(tmp_path)
    ev(ip, '<SET C <OPEN "PRINTB" "GCD TEST">>')
    assert ev(ip, "<GC-DUMP '(1 2 3) .C>") == "(1 2 3)"       # ordinary data: fine
    ev(ip, "<SET Q 5>")
    for bad in ("<FRAME>", "<LLOC Q>", "(1 <FRAME> 3)", "<PROG AC () .AC>"):
        with pytest.raises(MDLError) as e:
            ev(ip, "<GC-DUMP %s .C>" % bad)
        assert e.value.message == "STRUCTURE-CONTAINS-UNDUMPABLE-TYPE"
    ev(ip, '<DEFINE TT ("TUPLE" TU) <GC-DUMP .TU .C>>')
    with pytest.raises(MDLError) as e:
        ev(ip, "<TT 1 2>")
    assert e.value.message == "STRUCTURE-CONTAINS-UNDUMPABLE-TYPE"
    assert prin1_text(ip, e.value.irritants[0]) == '"TUPLE"'  # the era names it
    ev(ip, "<CLOSE .C>")


def test_channel_contents_match_the_era(tmp_path):
    # 11.2.8's own table, against the 55 (2026-08-16).  ,OUTCHAN there is
    #   [1 "PRINT" "INPUT" ">" "TTY" " " "INPUT" ">" "TTY" " " 65 <instr>
    #    80 3 24 17 967 10 ""]
    # -- 19 elements: the file-name arguments and their resolved copies in
    # 3-10, characters-per-line 80, lines-per-page 24, radix 10, and a STRING
    # buffer in 19.  (Slots 11 and 12 are ITS status bits and "the PDP-10
    # instruction used to do one I/O operation" -- substrate, left 0.)
    ip = _ip(tmp_path)
    assert ev(ip, "<LENGTH ,OUTCHAN>") == "19"
    assert ev(ip, "<LENGTH ,INCHAN>") == "19"
    for i, part in ((3, '"INPUT"'), (4, '">"'), (5, '"TTY"'), (6, '" "')):
        assert ev(ip, "<%d ,OUTCHAN>" % i) == part
        assert ev(ip, "<%d ,OUTCHAN>" % (i + 4)) == part       # the real names
    assert ev(ip, "<13 ,OUTCHAN>") == "80"                     # chars per line
    assert ev(ip, "<15 ,OUTCHAN>") == "24"                     # lines per page
    assert ev(ip, "<18 ,OUTCHAN>") == "10"                     # radix
    assert ev(ip, "<19 ,OUTCHAN>") == '""'
    assert ev(ip, "<18 <OPEN \"PRINT\" \"F TXT\">>") == "10"   # a file channel too


def test_channel_numbers_are_handed_out_by_open(tmp_path):
    # 11.2.8 slot 1: "channel number (ITS) or JFN, 0 for internal or closed".
    # The 55's terminal channels are 1 and 2 and its first disk channel is 4 --
    # a fresh number per OPEN, while an unopened <CHANNEL ...> (11.7.7), a
    # CLOSEd one and an internal one are 0.
    ip = _ip(tmp_path)
    a = ev(ip, '<1 <OPEN "PRINT" "A TXT">>')
    b = ev(ip, '<1 <OPEN "PRINT" "B TXT">>')
    assert a != "0" and b != "0" and a != b
    assert ev(ip, '<1 <CHANNEL "READ" "C" "IN">>') == "0"      # never opened
    assert ev(ip, '<1 <OPEN "READ" "INT:" ,ASCII>>') == "0"    # internal
    ev(ip, '<SET C <OPEN "PRINT" "D TXT">>')
    assert ev(ip, "<1 <CLOSE .C>>") == "0"                     # closed
    assert ev(ip, "<1 ,OUTCHAN>") == "1" and ev(ip, "<1 ,INCHAN>") == "2"


def test_internal_channel_names_and_live_source_slot(tmp_path):
    # MDL 55 (2026-08-16): <OPEN "READ" "INT:EDIT;MACRO CHAN" ,RDR> -- the
    # spelling edit.mud's MACSET uses -- answers
    #   [0 "READ" "MACRO" "CHAN" "INT" "EDIT" "MACRO" "CHAN" "INT" "EDIT" -1
    #    <instr> 0 0 0 0 0 10 #SUBR ...]
    # so the spec fills the name slots and element 19 ("sink for an internal
    # CHANNEL") holds the function ITSELF -- and <PUT .C 19 ,ASCII> there
    # makes the very next READCHR call ASCII instead.
    ip = _ip(tmp_path)
    ev(ip, '<SET S "AB">')
    ev(ip, "<SET P 0>")
    ev(ip, "<DEFINE R1 () <SET P <+ .P 1>> <COND (<G? .P 2> "
           "<CHTYPE *777777000003* CHARACTER>) (<NTH .S .P>)>>")
    ev(ip, '<SET C <OPEN "READ" "INT:EDIT;MACRO CHAN" ,R1>>')
    assert ev(ip, "<3 .C>") == '"MACRO"' and ev(ip, "<7 .C>") == '"MACRO"'
    assert ev(ip, "<4 .C>") == '"CHAN"' and ev(ip, "<6 .C>") == '"EDIT"'
    assert ev(ip, "<13 .C>") == "0"                  # no line geometry
    assert ev(ip, "<==? <19 .C> ,R1>") == "T"        # the source function
    assert ev(ip, "<READCHR .C>") == "!\\A"
    ev(ip, "<PUT .C 19 ,ASCII>")                     # swap the source live
    assert ev(ip, "<==? <19 .C> ,ASCII>") == "T"


def test_output_position_is_tracked_on_the_channel(tmp_path):
    # 11.2.8.1 slots 14/16/17: the current column, the current line number on
    # the page (wrapping at slot 15's lines-per-page), and the access pointer.
    ip = _ip(tmp_path)
    ev(ip, '<PRINC "abc">')
    assert ev(ip, "<14 ,OUTCHAN>") == "3"
    ev(ip, "<CRLF>")
    assert ev(ip, "<14 ,OUTCHAN>") == "0"            # a newline resets the column
    assert ev(ip, "<16 ,OUTCHAN>") == "1"            # ... and advances the line
    assert ev(ip, "<G? <17 ,OUTCHAN> 0>") == "T"     # characters written so far


def test_the_terminal_input_channels_hidden_cells(tmp_path):
    # 11.2.8.2 on the 55 (2026-08-16): slot 16 of the TERMINAL input CHANNEL
    # is the "queue of buffers for input from a terminal" -- a LIST, empty at
    # rest (a disk READ channel has a FIX 0 there) -- and element 0, its
    # device-dependent information, is a 31-element UVECTOR of LOSE words
    # whose element 6 is #LOSE *33*: the 27 Zork's nrooms writes with
    # <PUT <1 <BACK ,INCHAN>> 6 #LOSE 27>.
    ip = _ip(tmp_path)
    assert ev(ip, "<TYPE <16 ,INCHAN>>") == "LIST"
    assert ev(ip, "<LENGTH <16 ,INCHAN>>") == "0"
    assert ev(ip, "<TYPE <NTH <TOP ,INCHAN> 2>>") == "UVECTOR"
    assert ev(ip, "<LENGTH <1 <BACK ,INCHAN>>>") == "31"
    assert ev(ip, "<6 <1 <BACK ,INCHAN>>>") == "#LOSE *000000000033*"
    assert ev(ip, "<NTH <TOP ,OUTCHAN> 2>") == "#LOSE *000000000000*"
    # and the game's own write into it still lands
    ev(ip, "<PUT <1 <BACK ,INCHAN>> 6 <CHTYPE 27 LOSE>>")
    assert ev(ip, "<6 <1 <BACK ,INCHAN>>>") == "#LOSE *000000000033*"
