"""The association plumbing era code reaches through PUTPROP/GET (ch15.2.2,
15.3, 21.5.1, appendix 5), as the MDL 55 image has it (witnessed
2026-08-15)."""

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


def test_null_is_the_rubout_atom_and_the_oblists_are_sized():
    # MDL 55 (2026-08-16): INITIAL has 151 buckets and ROOT has 317 -- the
    # in-code claim that both were 151 was wrong
    ip = _ip()
    assert ev(ip, "<TYPE ,NULL>") == "ATOM"
    assert ev(ip, "<ASCII <1 <SPNAME ,NULL>>>") == "127"
    assert ev(ip, "<LENGTH <SPNAME ,NULL>>") == "1"
    assert ev(ip, "<LENGTH <1 .OBLIST>>") == "151"
    assert ev(ip, "<LENGTH <ROOT>>") == "317"


def test_getpl_evaluates_its_if_none_expression_every_call():
    # 15.3: "GETPL ... a third argument [is] the value returned if there is no
    # association" -- it is an ARGUMENT, so it is EVALuated on every call, not
    # a constant computed once.  MDL 55 (2026-08-16): with
    # <SET N 0> and <GETPL X Y <SET N <+ .N 1>>> the answers count 1, 2, ...
    ip = _ip()
    ev(ip, "<SET N 0>")
    assert ev(ip, "<GETPL X Y <SET N <+ .N 1>>>") == "1"
    assert ev(ip, "<GETPL X Y <SET N <+ .N 1>>>") == "2"
    assert ev(ip, ".N") == "2"


def test_getl_range_checks_a_fix_indicator_but_getpl_does_not():
    # 15.3: GETL/PUTL are the "L" (structure-element) forms -- a FIX indicator
    # names an element, so an out-of-range one is an ERROR, while GETPL's
    # association lookup simply finds nothing.  MDL 55 (2026-08-16):
    # <GETL '(1 2) 5> -> *ERROR* OUT-OF-BOUNDS GETL, <GETPL '(1 2) 5> -> #FALSE
    ip = _ip()
    assert ev(ip, "<GETL '(1 2) 1>") == "#LOCL 1"  # the era prints this
    assert ev(ip, "<GETPL '(1 2) 5>") == "#FALSE ()"
    with pytest.raises(MDLError) as e:
        ev(ip, "<GETL '(1 2) 5>")
    assert e.value.message == "OUT-OF-BOUNDS"


def test_the_boot_oblists_are_the_eras():
    # ch15.2/19: walking <ROOT> on MDL 55 (2026-08-16) for every ATOM with an
    # OBLIST property, and taking <LENGTH> of each, gives exactly nine
    # OBLISTs -- ROOT 317, INITIAL 151, ERRORS 151, INTERRUPTS 151, PACKAGE
    # 29, RPACKAGE 7, USE-DATUM 17, RSUBRS 13, MUDDLE 13.  Nothing else: the
    # game's vocabulary OBLISTs are the GAME's (np.168 does
    # <SETG WORDS <OR <GET WORDS OBLIST> <MOBLIST WORDS 23>>>, mazer
    # <MOBLIST FLAG 17>), so a boot that pre-made them would win that <OR>
    # and silently change their bucket counts.
    import re

    ip = _ip()
    walk = (
        "<MAPF ,LIST <FUNCTION (B) <MAPF ,LIST <FUNCTION (A) "
        "<COND (<==? <TYPE <GETPROP .A OBLIST>> OBLIST> "
        "(.A <LENGTH <GETPROP .A OBLIST>>)) (T <MAPRET>)>> .B>> <ROOT>>"
    )
    got = dict(re.findall(r"\((\w[\w-]*) (\d+)\)", ev(ip, walk)))
    assert got == {
        "ROOT": "317",
        "INITIAL": "151",
        "ERRORS": "151",
        "INTERRUPTS": "151",
        "PACKAGE": "29",
        "RPACKAGE": "7",
        "USE-DATUM": "17",
        "RSUBRS": "13",
        "MUDDLE": "13",
    }
    assert ev(ip, "<GASSIGNED? WORDS>") == "#FALSE ()"  # the game's, not ours
    assert ev(ip, "<GASSIGNED? ROOM-OBL>") == "#FALSE ()"


def test_a_boot_global_has_its_root_atom():
    # MDL 55 (2026-08-16): <GET <OBLIST? INCHAN> OBLIST> is ROOT, and so for
    # OUTCHAN / NULL / NULL-OBLIST / SNM / THIS-PROCESS and the §4.1 loader
    # switches.  pymdl keys a GVAL by (pname, oblist), so a boot <SETG> could
    # leave a global assigned with its atom in NO oblist -- which MDL has no
    # way to express, and which npck's DO-ENTRY reads as "interned somewhere
    # else": <USE "PP"> stopped with ENTRY NULL ALREADY-USED-ELSEWHERE.
    ip = _ip()
    for name in (
        "INCHAN",
        "OUTCHAN",
        "NULL",
        "NULL-OBLIST",
        "SNM",
        "THIS-PROCESS",
        "L-NOISY",
        "L-SEARCH-PATH",
    ):
        assert ev(ip, "<GET <OBLIST? %s> OBLIST>" % name) == "ROOT", name


def test_root_null_names_no_oblist():
    # The 55 answers <TYPE <GETPROP NULL OBLIST>> FALSE: npck's
    # <SETG NULL-OBLIST <MOBLIST NULL 1>> runs inside its IPKG BLOCK before
    # anything has defined NULL, so the association lands on IPKG's NULL --
    # ROOT's NULL comes later from the PP package's ENTRY list, with none.
    # ,NULL is therefore assigned AFTER the package system loads.
    ip = _ip()
    assert ev(ip, "<TYPE <GETPROP NULL OBLIST>>") == "FALSE"
    assert ev(ip, "<==? ,NULL-OBLIST <GETPROP NULL OBLIST>>") == "#FALSE ()"
    # the PNAME is one rubout -- which a terminal transcript shows as ""
    assert ev(ip, "<SPNAME ,NULL>") == '"\x7f"'


def test_boot_does_not_assign_the_games_globals():
    # MDL 55 (2026-08-16): <GASSIGNED? INBUF> is #FALSE (), and so for
    # READER-STRING / TELL-FLAG / PARSE-WON / ALT-FLAG.  These are the GAME's
    # globals -- its own load sets them -- and a boot that assigns them
    # answers T to a program asking whether this is the first time through.
    # Same reasoning as the game-vocabulary OBLISTs above.
    ip = _ip()
    for name in ("INBUF", "READER-STRING", "TELL-FLAG", "PARSE-WON", "ALT-FLAG"):
        assert ev(ip, "<GASSIGNED? %s>" % name) == "#FALSE ()", name
    assert ev(ip, "<GASSIGNED? NULL>") == "T"  # this one the 55 has


def test_the_eras_root_atoms_are_interned():
    # Round 32: pymdl can hand back an ATOM without interning it, which MDL
    # cannot -- the same class as test_a_boot_global_has_its_root_atom, but
    # found by DIFFING the two ROOTs rather than by chasing a banner.  That
    # only became possible once PP and EDIT load on both sides (round 31).
    # MDL 55 (2026-08-17): <GET <OBLIST? RUNNING> OBLIST> is ROOT, and so for
    # all 45 -- the process states STATE answers, the DECL keywords, the
    # reader's tables, the loader/GLUE names, and COMMENT/TENEX?/Z.
    ip = _ip()
    for name in (
        "RUNNING",
        "RUNABLE",
        "RESUMABLE",
        "BLOCKED",
        "DEAD",
        "BOOLEAN",
        "OPT",
        "OPTIONAL",
        "TO",
        "ELSE",
        "READ-TABLE",
        "PARSE-TABLE",
        "PARSE-STRING",
        "COMMENT",
        "TENEX?",
        "Z",
        "GLUE",
        "FEATURES",
    ):
        assert ev(ip, "<GET <OBLIST? %s> OBLIST>" % name) == "ROOT", name
    # a name the era does NOT have there still interns where READ puts it
    assert ev(ip, "<GET <OBLIST? ZZNOSUCHATOM> OBLIST>") == "INITIAL"
