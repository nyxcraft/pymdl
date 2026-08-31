"""Correctness audit: run the MDL manual's own worked examples (the `<form>$`
=> result pairs in docs/mdl/) verbatim and check we match.

These caught real bugs in the association system (PUT/GET did not fall back to
PUTPROP/GETPROP when the indicator was not a FIX/OFFSET, and PUTPROP returned
the value instead of the item).
"""

import pytest

from pymdl import evaluate, new_interpreter, read, read_all, unparse
from pymdl.env import MDLError


def _seq(pairs):
    """Run forms in order against ONE interpreter (examples thread state)."""
    ip = new_interpreter()
    for src, exp in pairs:
        got = unparse(evaluate(ip, read(src)))
        assert got == exp, f"{src} => {got!r}, manual says {exp!r}"


def test_ch7_structured_objects():
    # docs/mdl/07-structured-objects.md section 7.4 -- shared storage, REST,
    # SUBSTRUC, PUT-aliasing, SET-rebinding.
    _seq(
        [
            ("(1 2 <+ 3 4>)", "(1 2 7)"),
            ('<SET FOO [5 <- 3> <TYPE "ABC">]>', "[5 -3 STRING]"),
            ("<2 .FOO>", "-3"),
            ("<TYPE <3 .FOO>>", "ATOM"),
            ('<SET BAR ![("meow") (.FOO)]>', '![("meow") ([5 -3 STRING])!]'),
            ("<LENGTH .BAR>", "2"),
            ("<REST <1 <2 .BAR>>>", "[-3 STRING]"),
            ("[<SUBSTRUC <1 <2 .BAR>> 0 2>]", "[[5 -3]]"),
            ("<PUT .FOO 1 SNEAKY>", "[SNEAKY -3 STRING]"),
            (".BAR", '![("meow") ([SNEAKY -3 STRING])!]'),
            ("<SET FOO <REST <1 <1 .BAR>> 2>>", '"ow"'),
            (".BAR", '![("meow") ([SNEAKY -3 STRING])!]'),
        ]
    )


def test_ch4_atom_values():
    # docs/mdl/04-values-of-atoms.md -- GVAL/LVAL/SETG, nested ,,BAR
    _seq(
        [
            ("<SETG FOO <SETG BAR 500>>", "500"),
            ("<SETG BAR FOO>", "FOO"),
            (",FOO", "500"),
            ("<GVAL FOO>", "500"),
            (",BAR", "FOO"),
            (",,BAR", "500"),
        ]
    )


def test_ch8_truth_identity():
    # docs/mdl/08-truth.md -- ==? identity vs =? structural equality
    _seq(
        [
            ("<>", "#FALSE ()"),
            ('<==? <SET X "RANDOM STRING"> <TOP <REST .X 6>>>', "T"),
            ('<==? .X "RANDOM STRING">', "#FALSE ()"),
            ("<SET A '(1 2 3)>", "(1 2 3)"),
            ("<==? .A <SET B <LIST !.A>>>", "#FALSE ()"),
            ("<=? .A .B>", "T"),
        ]
    )


def test_ch13_associations():
    # docs/mdl/13-association-properties.md -- PUT/GET overload PUTPROP/GETPROP
    # when the indicator is not a structure index; PUTPROP returns the item.
    _seq(
        [
            ("<SET L '(1 2 3 4)>", "(1 2 3 4)"),
            ('<PUT .L FOO "L is a list.">', "(1 2 3 4)"),
            ("<GET .L FOO>", '"L is a list."'),
            ("<PUTPROP .L 3 '![4]>", "(1 2 3 4)"),
            ("<GETPROP .L 3>", "![4!]"),
            ("<GET .L 3>", "3"),
            ("<PUTPROP .L FOO>", '"L is a list."'),  # remove -> old value
            ("<GET .L FOO>", "#FALSE ()"),
        ]
    )


def test_ch13_associations_match_by_eqeq():
    # 13.2.1: item/indicator match by ==?, not Python identity -- so an association
    # keyed on a structure VIEW (a REST) is found via any ==?-equal view, and the
    # cascaded-association idiom (a LOCAS indicator) works.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    run("<SET L '(1 2 3 4)>")
    run("<PUT <REST .L 2> PERCENT 0.3>")
    assert run("<GET <REST .L 2> PERCENT>") != "#FALSE ()"  # fresh ==? view hits
    assert run("<GET <REST .L 1> PERCENT>") == "#FALSE ()"  # different offset misses
    # cascaded association via a LOCAS indicator (two GETPLs are ==?)
    run("<PUTPROP IND1 IND2 T>")
    run("<PUTPROP ITM <GETPL IND1 IND2> 42>")
    assert run("<GET ITM <GETPL IND1 IND2>>") == "42"
    # an ASOC prints as #ASOC (item indicator value) (13.4)
    run("<PUTPROP APPLE COLOR GREEN>")
    assert run("<ASSOCIATIONS>") == "#ASOC (APPLE COLOR GREEN)"


def test_ch5_read_remembers_comments():
    # docs/mdl 5.5 / 13 -- a ;comment is ignored by EVAL but "remembered and
    # associated by READ with the place ... where it appeared": a comment
    # following the P-th element is <PUT <REST struct P-1> COMMENT comment>.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def run(s):
        r = None
        for o in Reader(s, ip).read_all():  # read WITH interp: comments assoc at READ
            r = evaluate(ip, o)
        return unparse(r)

    # the manual's UVECTOR example, verbatim
    assert run('<SET N \'![A B C ;"third element" D E]>') == "![A B C D E!]"
    assert run("<GET <REST .N 2> COMMENT>") == '"third element"'
    assert run("<GET <REST .N 3> COMMENT>") == "#FALSE ()"  # no comment there
    # a LIST: comment after the 1st element -> the whole (REST 0) structure
    assert run('<SET L \'(A ;"after A" B C)>') == "(A B C)"
    assert run("<GET .L COMMENT>") == '"after A"'
    # a comment after the last element attaches to that position's REST-view
    run('<SET E \'(A B ;"trailing")>')
    assert run("<GET <REST .E 1> COMMENT>") == '"trailing"'
    # a comment inside a nested structure stays there -- it does not leak outward
    run('<SET M \'(X (P ;"inner" Q) Z)>')
    assert run("<GET .M COMMENT>") == "#FALSE ()"
    assert run("<GET <REST .M 1> COMMENT>") == "#FALSE ()"
    assert run("<GET <2 .M> COMMENT>") == '"inner"'  # on the inner list (REST 0)


def test_ch5_top_level_comment_on_channel(tmp_path):
    # docs/mdl 13 -- a top-level comment (no structure position) that FOLLOWS the
    # object is PUT on the CHANNEL; if none follows, READ removes it.  So a reader
    # looks for it via <GET channel COMMENT> after each READ.
    (tmp_path / "f.mud").write_text('<+ 1 2> ;"trailing" <+ 3 4>\n')
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev('<SET C <OPEN "READ" "f.mud">>')
    assert ev("<READ .C>") == "<+ 1 2>"
    assert ev("<GET .C COMMENT>") == '"trailing"'  # the following comment
    assert ev("<READ .C>") == "<+ 3 4>"
    assert ev("<GET .C COMMENT>") == "#FALSE ()"  # none follows -> removed


def test_ch5_function_application_and_scope():
    # docs/mdl/05-simple-functions.md -- applying a #FUNCTION literal; arg ATOMs
    # are rebound (restored after), non-arg SETs persist.
    _seq(
        [
            ("<#FUNCTION ((X) <* .X .X>) 5>", "25"),
            ("<SET X 0>", "0"),
            ("<#FUNCTION ((X) <SET X <* .X .X>>) 5>", "25"),
            (".X", "0"),
            ("<SET Y 0>", "0"),
            ("<#FUNCTION ((X) <SET Y <* .X .X>>) 5>", "25"),
            (".Y", "25"),
        ]
    )


def test_ch9_quoted_params_and_aux():
    # docs/mdl/09-functions.md -- 'B binds the UNevaluated arg; "AUX" defaults
    # may reference just-bound params.
    _seq(
        [
            ("<DEFINE Q2 (A 'B) (.A .B)>", "Q2"),
            ("<Q2 <+ 1 2> <+ 1 2>>", "(3 <+ 1 2>)"),
            ('<DEFINE AUXEX ("TUPLE" T "AUX" (A <LENGTH .T>) (B <* 2 .A>)) ![.A .B]>', "AUXEX"),
            ('<AUXEX 1 2 "FOO">', "![3 6!]"),
        ]
    )


def test_segment_arg_quote_vs_splice():
    # A !<...> SEGMENT argument is SPLICED into the args of a value param, but a
    # QUOTE param binds the raw SEGMENT itself, unspliced (regression: docs/reports
    # segment-arg-to-quoted-param-reduced-to-element).
    _seq(
        [
            ("<DEFINE DP (PA 'DCL) <CHTYPE (.DCL X) LIST>>", "DP"),
            ("<DP FOO !<LIST ZSTR>>", "(!<LIST ZSTR!> X)"),  # SEGMENT kept as one element
            ("<DP FOO <LIST ZSTR>>", "(<LIST ZSTR> X)"),  # a plain FORM, likewise
            ("<DEFINE F3 (A B C) (.A .B .C)>", "F3"),
            ("<F3 !<LIST 1 2 3>>", "(1 2 3)"),  # spliced across value params
            # (a returned "TUPLE" is dead stack -- PRIN1 refuses, per the era;
            # segment-copy it into a LIST to witness the splice, ch9.2.1)
            ('<DEFINE FT ("TUPLE" T) (!.T)>', "FT"),
            ("<FT 1 !<LIST 2 3> 4>", "(1 2 3 4)"),  # spliced into the TUPLE
        ]
    )


def test_ch10_mapf_with_function_literals():
    # docs/mdl/10-looping.md -- MAPF/MAPR over #FUNCTION literals (these bind
    # their params correctly now).
    _seq(
        [
            ("<MAPF ,LIST ,+ '(1 2 3 4) '(10 11 12 13)>", "(11 13 15 17)"),
            ("<SET UV '![5 6 7 8 9]>", "![5 6 7 8 9!]"),
            ("<MAPR <> #FUNCTION ((L) <PUT .L 1 <* <1 .L> 2>>) .UV>", "![18!]"),
            (".UV", "![10 12 14 16 18!]"),
            ('<MAPF ,STRING 1 \'["MODELING" "DEVELOPMENT" "LIBRARY"]>', '"MDL"'),
            ("<MAPF ,+ #FUNCTION ((N) <* .N .N>) '![3 4]>", "25"),
        ]
    )


def test_ch21_dismiss_exits_the_handler():
    # docs/mdl/21-interrupts.md 21.7.3 -- <DISMISS val> inside a handler ends the
    # handler application right there: code after it must NOT run.  (DEBUGR's
    # CHAR-INTERRUPT relies on this -- its COND arms end in <DISMISS T> and the
    # function body continues with a <SETG> that must not clobber the result.)
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG AFTER 0>")
    ev("<DEFINE H (X) <COND (<==? .X 1> <DISMISS T>)> <SETG AFTER <+ ,AFTER 1>>>")
    ev('<ON "ZAP" ,H 5>')
    ev('<INTERRUPT "ZAP" 1>')
    assert ev(",AFTER") == "0"  # DISMISS skipped the SETG
    ev('<INTERRUPT "ZAP" 2>')
    assert ev(",AFTER") == "1"  # no DISMISS: body completes


def test_reader_hash_type_literal_does_not_mutate_the_atom():
    # ch6/appendix: #TYPE obj has CHTYPE semantics -- a NEW object; reading
    # #DISMISS T (as DEBUGR's source does) must not retype the interned atom T
    # for every later reference.
    ip = new_interpreter()
    d = evaluate(ip, read("'#DISMISS T"))
    assert d.type_name == "DISMISS"
    t = evaluate(ip, read("T"))
    assert t.type_name == "ATOM" and unparse(t) == "T"
    # and <DISMISS atom> (the SUBR path) must not retype its argument either
    assert evaluate(ip, read("<DISMISS OK>")).type_name == "DISMISS"
    assert evaluate(ip, read("<TYPE OK>")).name == "ATOM"


def test_ch21_user_defined_interrupts():
    # docs/mdl/21-interrupts.md 21.9 -- program-defined interrupts work fully:
    # ON/EVENT/HANDLER register, INTERRUPT fires the enabled handlers, a DISMISS
    # stops the rest, DISABLE/ENABLE gate, and INT-LEVEL queues low-priority ones.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG LOG ()>")
    ev("<DEFINE H (X) <SETG LOG (.X !,LOG)>>")
    assert ev('<TYPE <SETG IH <EVENT "FOO" 5>>>') == "IHEADER"
    assert ev("<TYPE <HANDLER ,IH ,H>>") == "HANDLER"
    assert ev('<INTERRUPT "FOO" 42>') == "T"
    assert ev(",LOG") == "(42)"  # handler ran
    # a DISMISS-returning handler stops the remaining actions (handlers run LIFO)
    ev("<DEFINE H2 (X) <SETG LOG (SECOND !,LOG)> <DISMISS T>>")
    ev("<DEFINE H3 (X) <SETG LOG (THIRD !,LOG)>>")
    ev('<ON "BAR" ,H2 5>')
    ev('<ON "BAR" ,H3 5>')
    ev("<SETG LOG ()>")
    ev('<INTERRUPT "BAR" 0>')
    assert ev(",LOG") == "(SECOND THIRD)"  # H3 (front) ran, H2 dismissed
    # DISABLE gates firing; ENABLE restores
    ev("<DISABLE ,IH>")
    ev("<SETG LOG ()>")
    assert ev('<INTERRUPT "FOO" 9>') == "#FALSE ()"
    assert ev(",LOG") == "()"
    ev("<ENABLE ,IH>")
    # INT-LEVEL queues an interrupt of priority <= level; lowering runs it
    ev("<SETG LOG ()>")
    assert ev("<INT-LEVEL 100>") == "0"
    assert ev('<INTERRUPT "FOO" 7>') == "T"  # priority 5 <= 100 -> queued
    assert ev(",LOG") == "()"
    ev("<INT-LEVEL 0>")
    assert ev(",LOG") == "(7)"  # drained when level dropped
    # OFF removes a single handler
    ev("<SETG HH <HANDLER ,IH ,H>>")
    assert ev("<TYPE <OFF ,HH>>") == "HANDLER"
    # re-adding the still-installed FRONT handler (<HANDLER ih handler>, as DEBUGR
    # does on every <DEBUG>) must be idempotent -- it must not make the handler its
    # own successor, which would turn the handler list circular and hang firing.
    ev("<SETG F1 <HANDLER ,IH ,H>>")  # F1 is now the front
    assert ev("<==? ,F1 <HANDLER ,IH ,F1>>") == "T"  # re-add returns F1, no cycle
    ev("<SETG LOG ()>")
    assert ev('<INTERRUPT "FOO" 55>') == "T"  # firing terminates (no self-loop)
    assert ev("<MEMBER 55 ,LOG>") != "#FALSE ()"


def test_ch21_emulated_timers():
    # docs/mdl/21-interrupts.md 21.8.6/21.8.14 -- emulated event sources: CLOCK,
    # REALTIMER->REALT, RUNTIMER->RUNT.  MDL delivers interrupts at safe poll
    # points (ch21.7.1); pymdl polls during SLEEP/HANG and (throttled) at EVAL.
    from pymdl.reader import Reader

    ip = new_interpreter()
    # the boot loads EDIT, which arms an interrupt of its own, so this test's
    # question is whether ON/OFF returns to the BOOT baseline -- not to zero
    armed_at_boot = ip._int_armed

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG TICKS 0>")
    ev("<DEFINE TICK () <SETG TICKS <+ ,TICKS 1>>>")
    # REALT every 0.05s; HANG until >=3 ticks -> fires during the wait
    ev('<ON "REALT" ,TICK 1>')
    ev("<REALTIMER 0.05>")
    ev("<DEFINE DONE () <G? ,TICKS 2>>")
    assert ev("<HANG ,DONE>") == "T"
    assert int(ev(",TICKS")) >= 3
    ev('<OFF "REALT">')
    # RUNTIMER one-shot: exactly one RUNT over a SLEEP longer than the interval
    ev("<SETG TICKS 0>")
    ev('<ON "RUNT" ,TICK 1>')
    ev("<RUNTIMER 0.05>")
    ev("<SLEEP 0.2>")
    assert ev(",TICKS") == "1"
    ev('<OFF "RUNT">')
    # disarming leaves nothing of OURS armed -> no added poll overhead
    assert ip._int_armed == armed_at_boot


def test_ch21_error_interrupt():
    # docs/mdl/21-interrupts.md 21.8.11 -- an <ERROR> first offers itself to the
    # "ERROR" interrupt; a handler may recover via <ERRET> (or <DISMISS val frame>).
    from pymdl.env import MDLError
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # handler recovers, returning a value from the error frame
    ev("<DEFINE EH (FRM TUP) <INT-LEVEL 0> <ERRET 42 .FRM>>")
    ev('<ON "ERROR" ,EH 8>')
    assert ev('<+ 1 <ERROR "boom">>') == "43"  # ERROR -> 42, then +1
    # recover via DISMISS value+frame instead (ch21.7.3)
    ev('<OFF "ERROR">')
    ev("<DEFINE EH2 (FRM TUP) <DISMISS 77 .FRM 0>>")
    ev('<ON "ERROR" ,EH2 8>')
    assert ev('<ERROR "x">') == "77"
    # a handler that does not recover -> falls into the normal (raising) ERROR,
    # but it still observed the ERROR's argument TUPLE
    ev('<OFF "ERROR">')
    ev("<SETG SAW <>>")
    # (copy the TUPLE in extent -- a stored dead one refuses PRIN1, ch9.2.1)
    ev('<DEFINE EH3 (FRM "TUPLE" TUP) <SETG SAW (!.TUP)>>')  # args SPREAD (21.8.11)
    ev('<ON "ERROR" ,EH3 8>')
    with pytest.raises(MDLError):
        ev('<ERROR "oops">')
    assert unparse(ip.gval("SAW")) == '("oops")'  # the args, copied


def test_ch21_global_monitors():
    # docs/mdl/21-interrupts.md 21.8.9 -- READ/WRITE monitors on an ATOM's GVAL
    # slot, set via a GLOC locative.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG WATCHED 1>")
    ev("<SETG LOG ()>")
    ev("<DEFINE WH (OBJ VAL FRM) <SETG LOG (.VAL !,LOG)>>")
    ev('<ON "WRITE" ,WH 4 0 <GLOC WATCHED>>')
    ev("<SETG WATCHED 7>")
    assert ev(",LOG") == "(7)"  # write fired
    ev("<SETG OTHER 9>")  # not monitored
    assert ev(",LOG") == "(7)"
    ev("<SETG RLOG ()>")
    ev("<DEFINE RH (OBJ FRM) <SETG RLOG (R !,RLOG)>>")
    ev('<ON "READ" ,RH 4 0 <GLOC WATCHED>>')
    ev(",WATCHED")
    assert ev(",RLOG") == "(R)"  # read fired


def test_ch21_read_write_monitors():
    # docs/mdl/21-interrupts.md 21.8.9 -- monitoring an object via a locative: a
    # WRITE/READ to the monitored slot fires the handler.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG LOG ()>")
    ev("<SET A (1 2 3)>")
    ev("<SET B <AT .A 2>>")
    ev("<DEFINE WH (OBJ VAL FRM) <SETG LOG (.VAL !,LOG)>>")
    ev('<ON "WRITE" ,WH 4 0 .B>')
    ev("<2 .A 20>")  # monitored -> fires
    assert ev(",LOG") == "(20)"
    ev("<1 .A 10>")  # not monitored -> silent
    assert ev(",LOG") == "(20)"
    ev('<OFF "WRITE" .B>')
    ev("<2 .A 99>")  # monitor removed
    assert ev(",LOG") == "(20)"
    # READ monitor
    ev("<SETG RLOG ()>")
    ev("<DEFINE RH (OBJ FRM) <SETG RLOG (READ !,RLOG)>>")
    ev('<ON "READ" ,RH 4 0 <AT .A 3>>')
    ev("<3 .A>")
    assert ev(",RLOG") == "(READ)"


def test_ch21_gc_interrupt():
    # docs/mdl/21-interrupts.md 21.8.4 -- the "GC" interrupt, surfaced from
    # Python's own garbage collector and delivered at a poll point.
    import gc

    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG N 0>")
    ev("<DEFINE GH (S C I) <SETG N <+ ,N 1>>>")
    ev('<ON "GC" ,GH 11>')
    gc.collect()
    ev("<SLEEP 0>")  # poll delivers it
    assert int(ev(",N")) >= 1
    ev('<OFF "GC">')


def test_ch21_gc_interrupt_does_not_pin_its_interpreter():
    # Not a manual example -- a regression guard for the plumbing behind one.
    # `gc.callbacks` is a GLOBAL list that outlives any one Interpreter, so a
    # callback closing over `interp` kept its whole interpreter alive for the
    # life of the process.  Three test files left ten of them installed, each
    # pinning an interpreter and appending to a _gc_pending list nothing would
    # ever drain.  The callback holds a weakref now; this checks that it does.
    import gc
    import weakref

    from pymdl.reader import Reader

    ip = new_interpreter()
    # no `ev` closure here: it would hold the interpreter itself, which is the
    # very thing being tested for, and deleting it out from under a closure is
    # something ruff is right to refuse.
    for src in ("<DEFINE GH (S C I) <>>", '<ON "GC" ,GH 11>'):
        evaluate(ip, Reader(src, ip).read())
    ref = weakref.ref(ip)
    del ip
    gc.collect()
    gc.collect()
    assert ref() is None, "an armed GC interrupt still pins its interpreter"


def test_ch21_blocked_interrupt():
    # docs/mdl/21-interrupts.md 21.8.7 -- "BLOCKED" fires when a real terminal
    # read would wait.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG BL 0>")
    ev("<DEFINE BH (P) <SETG BL <+ ,BL 1>>>")
    ev('<ON "BLOCKED" ,BH 5>')
    ip.input_reader = lambda: "x"
    ip._read_line()
    assert ev(",BL") == "1"


def test_ch15_package_system_use():
    # The authentic MDL package system (loaded from libmud/npck.26): a package's
    # <ENTRY> symbols become visible elsewhere via <USE>, while package-internal
    # symbols stay hidden -- the internal/external OBLIST split.
    from pymdl.env import MDLError, Unbound
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev('<PACKAGE "MATHX">')
    ev("<ENTRY SQUARE USES-HIDDEN>")  # entries declared first (ch2.3.1)
    ev("<DEFINE SQUARE (N) <* .N .N>>")
    ev("<SETG HIDDEN 99>")  # internal, not an ENTRY
    ev("<DEFINE USES-HIDDEN () <+ ,HIDDEN 1>>")  # entry reading its internal
    ev("<ENDPACKAGE>")
    ev('<USE "MATHX">')
    assert ev("<SQUARE 6>") == "36"  # entry resolves after USE
    assert ev("<USES-HIDDEN>") == "100"  # entry can read its internal
    with pytest.raises(Unbound):
        ev(",HIDDEN")  # internal hidden outside
    # USE of an absent package signals PACKAGE name NOT-FOUND (faithful, §2.3.2)
    with pytest.raises(MDLError):
        ev('<USE "NOSUCHPKG">')


def test_ch23_names_and_exits():
    # docs/mdl/23-mdl-as-a-system-process.md 23.1-23.3
    _seq(
        [
            ("<TYPE <TIME>>", "FLOAT"),  # CPU seconds
            # "___0", not "player": ITS gives a job that has not logged in
            # the uname `___nnn`, and `.CALL LOGIN` replaces it (see
            # test_its_call's test_login_changes_uname_and_xuname, which
            # quotes the ITS doc).  Under apsim the era answers "APSIM"
            # because that job IS logged in, so the faithful answer is
            # environmental and this is the pre-login form.  It read "player"
            # until 2026-08-25 -- a ZORK notion of a user that the engine had
            # adopted, along with the game's own <GXUNAME> hardcoded to the
            # same string; both live in the game's pymac now.
            ("<UNAME>", '"___0"'),
            ("<XUNAME>", '"___0"'),  # == UNAME until LOGIN separates them
            ("<JNAME>", '"MDL"'),  # 23.2: SIXBIT -- uppercase (the 55: "MAIN")
            ("<XJNAME>", '"MDL"'),
            ("<LOGOUT>", "#FALSE ()"),  # not top-level
            ('<VALRET "x">', "#FALSE ()"),  # no superior
            ('<DEMSIG "d">', "#FALSE ()"),  # no daemon
        ]
    )


def test_ch23_ipc_remote_eval():
    # docs/mdl/23.4.2 -- the built-in IPC-HANDLER: a type-1 STRING message is
    # PARSEd and EVALuated by the receiver (the ITS daemon-command pattern).
    import io
    import time

    from pymdl.reader import Reader

    A = new_interpreter()
    B = new_interpreter()
    B.out = io.StringIO()

    def evA(s):
        return unparse(evaluate(A, Reader(s, A).read()))

    def evB(s):
        return unparse(evaluate(B, Reader(s, B).read()))

    try:
        evB('<IPC-ON "w" "1">')  # installs default IPC-HANDLER
        assert evA('<SEND "w" "1" "<SETG REMOTE 42>" 1 "a" "1">') == "T"
        time.sleep(0.15)
        evB("<SLEEP 0>")  # poll delivers + handler runs
        assert evB(",REMOTE") == "42"  # remote command executed
    finally:
        evB("<IPC-OFF>")


def test_ch23_ipc_handler_prints_from_type_and_to():
    # docs/mdl/23.4.2 -- the built-in IPC-HANDLER prints body, whom-from, the type
    # (if not 0), and whom-TO (the 6-arg form, when the addressee differs from
    # this process's UNAME/JNAME).
    import io

    ip = new_interpreter()
    ip.out = io.StringIO()

    def fire(s):
        ip.out = io.StringIO()
        evaluate(ip, read(s))
        return ip.out.getvalue().strip()

    assert fire('<IPC-HANDLER "hi" 0 "boss" "1">') == "[IPC from boss 1] hi"
    assert fire('<IPC-HANDLER "hi" 5 "boss" "1">') == "[IPC from boss 1 type 5] hi"
    # 6-arg: the addressee is included (was dropped before)
    assert (
        fire('<IPC-HANDLER "hi" 0 "boss" "1" "other" "job">') == "[IPC from boss 1 to other job] hi"
    )


def test_ch21_char_interrupt():
    # docs/mdl/21-interrupts.md 21.8.1 -- "CHAR": an "interesting" input character
    # fires the handler (char, channel) and is omitted from the input stream.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG LOG ()>")
    ev("<DEFINE CH (CHAR CHAN) <SETG LOG (.CHAR !,LOG)>>")
    ev('<ON "CHAR" ,CH 8 0 ,INCHAN>')
    # ^G (\x07) is active by default; it fires and is stripped from the line
    ip.input_lines = ["ab\x07cd"]
    assert ip._read_line() == "abcd"
    assert ev("<LENGTH ,LOG>") == "1"  # one CHAR fired
    assert ev("<TYPE <1 ,LOG>>") == "CHARACTER"
    # The active set is ^G^S^O here, but ACTIVATE-CHARS is NOT how an ITS
    # v55 asks: appendix 2 marks that SUBR "Tenex and Tops-20 versions
    # only", so this default (ITS) interpreter has no such GVAL -- see
    # tests/test_os_personality.py, which pins both halves.  What IS
    # observable on either system is the BEHAVIOUR, which the lines around
    # this one check: ^G fires and is stripped, a plain line passes whole.
    ev("<SETG LOG ()>")
    ip.input_lines = ["plain"]
    assert ip._read_line() == "plain"
    assert ev(",LOG") == "()"  # nothing fired


def test_demsig_daemon_registry():
    # docs/mdl/23.4.5 -- DEMSIG signals a named system daemon: T if it exists,
    # else #FALSE.  pymdl has none by default (-> #FALSE, the RJS/COMBAT "not
    # available" path); a host registers one via interp.daemons (Python callback
    # or MDL applicable), which DEMSIG then fires, returning T.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev('<DEMSIG "GUNNER">') == "#FALSE ()"  # unregistered
    log = []
    ip.daemons["GUNNER"] = lambda interp, name: log.append(name)
    assert ev('<DEMSIG "GUNNER">') == "T" and log == ["GUNNER"]
    # the real RJS idiom <OR <DEMSIG name> fallback> degrades gracefully
    assert ev('<OR <DEMSIG "NOPE"> "sorry">') == '"sorry"'
    # registered at construction, and an MDL applicable works as a daemon
    jp = new_interpreter(daemons={"COMSYS": None})
    jp.daemons["COMSYS"] = evaluate(jp, read("<FUNCTION () <SETG RAN T>>"))
    assert unparse(evaluate(jp, read('<DEMSIG "COMSYS">'))) == "T"
    assert unparse(evaluate(jp, read(",RAN"))) == "T"
    # dev knob: strict mode makes an unregistered daemon a loud error (not silent
    # #FALSE), so missing host wiring is caught; a registered one is unaffected
    sp = new_interpreter(demsig_strict=True)
    with pytest.raises(MDLError):
        evaluate(sp, read('<DEMSIG "GUNNER">'))
    sp.daemons["GUNNER"] = lambda interp, name: None
    assert unparse(evaluate(sp, read('<DEMSIG "GUNNER">'))) == "T"


def test_send_wait_timeout_knob():
    # ch23.4.1 -- SEND-WAIT is faithfully unbounded (blocks until accepted); the
    # host safety knob (constructor arg or interp.send_wait_timeout) bounds it.
    import os
    import tempfile
    import time

    os.environ["PYMDL_IPC_DIR"] = tempfile.mkdtemp()
    ip = new_interpreter(send_wait_timeout=0.2)  # set at construction
    assert ip.send_wait_timeout == 0.2
    t0 = time.monotonic()
    assert unparse(evaluate(ip, read('<SEND-WAIT "ghost" "x" "hi">'))) == "#FALSE ()"
    assert 0.15 < time.monotonic() - t0 < 2.0  # gave up ~0.2s, didn't hang
    assert new_interpreter().send_wait_timeout is None  # default faithful


def test_ch21_ipc_domain_sockets():
    # docs/mdl/23.4 / 21.8.12 -- IPC over a Unix domain socket between two
    # interpreters; an incoming message fires the "IPC" interrupt.
    import time

    from pymdl.reader import Reader

    A = new_interpreter()
    B = new_interpreter()

    def evA(s):
        return unparse(evaluate(A, Reader(s, A).read()))

    def evB(s):
        return unparse(evaluate(B, Reader(s, B).read()))

    try:
        evB("<SETG GOT ()>")
        # ch23.4.2: a message addressed to the IPC-ON alias (not <UNAME>
        # <JNAME>) arrives with SIX arguments; era arity is exact, so the
        # handler absorbs the addressee pair with "OPTIONAL"
        evB('<DEFINE IPCH (BODY TYP F1 F2 "OPTIONAL" T1 T2) <SETG GOT (.BODY !,GOT)>>')
        evB('<IPC-ON "worker" "1">')
        evB('<ON "IPC" ,IPCH 1>')
        assert evA('<SEND "worker" "1" "hello" 0 "boss" "1">') == "T"
        assert evA('<SEND "ghost" "x" "hi">') == "#FALSE ()"  # no listener
        # SEND-WAIT blocks until accepted (23.4.1); a listener is present -> T
        assert evA('<SEND-WAIT "worker" "1" "hi2" 0 "boss" "1">') == "T"
        time.sleep(0.15)
        evB("<SLEEP 0>")  # poll delivers the messages
        assert evB(",GOT") == '("hi2" "hello")'
        # no timeout by default (would hang); the host safety knob bounds it
        A.send_wait_timeout = 0.2
        assert evA('<SEND-WAIT "ghost" "x" "hi">') == "#FALSE ()"
    finally:
        evB("<IPC-OFF>")


def test_ch21_sleep_and_hang():
    # docs/mdl/21-interrupts.md 21.10 -- SLEEP returns T; HANG evaluates its pred
    # (no async interrupt source, so a non-FALSE pred returns, else it errors
    # rather than hang forever).
    from pymdl.env import MDLError
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<SLEEP 0>") == "T"
    ev("<DEFINE READY () T>")
    assert ev("<HANG ,READY>") == "T"  # pred non-FALSE -> returns it
    ev("<DEFINE NEVER () <>>")
    with pytest.raises(MDLError):
        ev("<HANG ,NEVER>")  # nothing to wake from


def test_ch22_storage_management():
    # docs/mdl/22-storage-management.md -- the storage SUBRs act on the live
    # storage manager (units are heap objects/blocks, not PDP-10 words).

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # 22.5 GC: a real collection runs; returns the amount reclaimed (a FIX >= 0)
    assert evaluate(ip, read("<GC>")).value >= 0
    # 22.6 BLOAT: returns the free storage now guaranteed available
    assert ev("<BLOAT 100000>") == "100000"
    assert ev("<BLOAT>") == "8192"  # the default min parameter
    # 22.7 BLOAT-STAT: a 27-slot UVECTOR of live measurements
    assert ev("<TYPE <BLOAT-STAT>>") == "UVECTOR"
    assert ev("<LENGTH <BLOAT-STAT>>") == "27"
    assert evaluate(ip, read("<9 <BLOAT-STAT>>")).value > 0  # movable storage
    assert evaluate(ip, read("<18 <BLOAT-STAT>>")).value > 0  # GVALs existing
    # 22.9.1 SUBSTITUTE: returns old, after repointing every reference to it
    ev("<SET V [FOO FOO BAR]>")
    ev("<SET L (FOO (FOO))>")
    ev("<SETG G FOO>")
    assert ev("<SUBSTITUTE BAZ FOO>") == "FOO"
    assert ev(".V") == "[BAZ BAZ BAR]"  # vector elements repointed
    assert ev(".L") == "(BAZ (BAZ))"  # nested list too
    assert ev(",G") == "BAZ"  # and the GVAL
    # FIXes are WORD immediates, not pointers: nothing to repoint (as on real MDL)
    ev("<SET W [1 2 1]>")
    assert ev("<SUBSTITUTE 2 1>") == "1"
    assert ev(".W") == "[1 2 1]"
    # 22.9.2 PURIFY: arguments become pure (sharable, GC-exempt); in the
    # CREATING session the storage stays writable -- the era witness is
    # SUBRFY, which PURIFYs its RSUBRs then rewrites their code in pass 2.
    # The MUNG fault belongs to pure pages mapped in from an FBIN.
    ev("<SET P [10 20]>")
    assert ev('<PURIFY .P "x">') == '"x"'  # returns its last argument
    assert ev("<PURE? .P>") == "T"
    ev("<PUT .P 1 99>")
    assert ev("<1 .P>") == "99"
    # 22.2.1 FREEZE: a fresh copy CHTYPEd to its PRIMTYPE (not ==? the argument)
    ev("<SET F [1 2]>")
    assert ev("<==? <FREEZE .F> .F>") == "#FALSE ()"
    assert ev("<=? <FREEZE .F> .F>") == "T"
    # 22.8 GC-MON: returns the previous state; hooked to real collections
    assert ev("<GC-MON T>") == "#FALSE ()"  # initial state is false
    assert ev("<GC-MON <>>") == "T"


def test_ch22_gc_mon_prints_the_era_lines():
    # ch22.8, era-exact strings (agc.mbt104 / amsgc.mbtb98): an explicit
    # <GC> is the "copying" collection -- GIN with the cause USER CALLED-
    # and the caller GC, from the era's own message tables -- while an
    # automatic collection (the runtime collector, which IS a mark-sweep)
    # prints MSGIN with the pressure cause.  GOUT/MSGOUT carry seconds
    # (the later lineage's nicety; release 55 printed them bare).
    import gc as _pygc
    import io as _io

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<GC-MON T>")
    ip.out = buf = _io.StringIO()
    ev("<GC>")
    out = buf.getvalue()
    assert "GIN USER CALLED- GC \n" in out
    assert "GOUT " in out
    assert "MSGIN" not in out  # explicit = copying, not mark-sweep
    ip.out = buf = _io.StringIO()
    _pygc.collect()  # an automatic-path collection
    out = buf.getvalue()
    assert "MSGIN FREE STORAGE- \n" in out  # the era mark-sweep line
    assert "MSGOUT " in out
    ev("<GC-MON <>>")


def test_ch22_bloat_stat_release55_layout():
    # ch22.7 in release 55's own layout (stbuil.mcr003, oracle-verified on
    # the live MDL 55 under apsim): slots 1-8 count PRESSURE causes only
    # (the era's copy starts at GCNO+1, excluding USER CALLED), and slots
    # 9-27 are the BSTAT area in address order.  The quantities are live:
    # free+delta arithmetic holds, capacity slots exceed existing counts,
    # and slot 12 (used since start) is genuinely cumulative.
    ip = new_interpreter()

    def slot(n):
        return evaluate(ip, read("<%d <BLOAT-STAT>>" % n)).value

    # Slot 1 is (Python collections - explicit <GC> calls), so an AUTOMATIC
    # Python collection landing between the two reads moves it and has nothing
    # to do with what is being tested.  That made this assertion order
    # dependent: it passed in the full suite's ordering and failed under a
    # `-k` subset, which is latent flakiness rather than a stable pass.
    # Disabling automatic collection for the two reads makes the only possible
    # collection the explicit one.
    import gc as _pygc

    _was = _pygc.isenabled()
    _pygc.disable()
    try:
        before_user = slot(1)
        evaluate(ip, read("<GC>"))  # a USER CALLED collection...
        assert slot(1) == before_user  # ...does NOT bump the cause count
    finally:
        if _was:
            _pygc.enable()
    assert slot(16) > slot(17) >= 0  # LVAL slots > existing (headroom)
    assert slot(18) > slot(19) > 0  # GVAL slots > existing
    assert slot(20) > slot(21) > 0  # TYPE slots > existing
    # immovable storage is 0 without a Machine, and truthfully so: pymdl has
    # no immovable region, every object being a Python object on one heap.
    # It answered the era's initial 1024 until 2026-08-25, which reported
    # storage that does not exist.
    assert slot(22) == slot(23) == 0
    # the era's internal stack is the PDP-10 pushdown stack; pymdl's analog is
    # Python's own, so these are live -- capacity is the recursion limit and
    # CURP is the frame depth at the call, not the era's initial 512 and 0
    assert slot(25) > 0 and slot(26) > 0 and slot(25) > slot(26)
    assert slot(27) >= slot(26)  # CPMX is a high-water mark
    # slot 12 is cumulative: monotone nondecreasing across a collection
    c1 = slot(12)
    evaluate(ip, read("<GC>"))
    assert slot(12) >= c1
    assert slot(12) >= slot(9)  # cumulative >= current extent


def test_ch7_rest_chtypes_to_primtype():
    # docs/mdl/07-structured-objects.md §7.1.3: REST returns the structure CHTYPEd
    # to its PRIMTYPE -- REST of a FORM is a LIST; <REST x 0> does only that change.
    # Uses the MDL PRIMTYPE, so a TUPLE (PRIMTYPE TUPLE, appendix-3) stays a TUPLE.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<REST '<A B C>>") == "(B C)"  # FORM -> LIST
    assert ev("<TYPE <REST '<A B C>>>") == "LIST"
    assert ev("<TYPE <REST '<A B C> 0>>") == "LIST"  # <REST x 0>: type change only
    assert ev("<TYPE <REST '(A B C)>>") == "LIST"
    assert ev("<TYPE <REST '[A B C]>>") == "VECTOR"
    # TUPLE's PRIMTYPE is TUPLE -- built in AUX, where the era allows it (9.2.2)
    assert ev('<<FUNCTION ("AUX" (T <TUPLE 1 2 3>)) <TYPE <REST .T>>>>') == "TUPLE"
    assert ev('<REST "abcd" 2>') == '"cd"'


def test_ch9_environment():
    # §9.7/§9.7.1: "BIND" captures the call-time ENVIRONMENT; <EVAL form env> and the
    # env-arg on LVAL/SET/VALUE/BOUND?/ASSIGNED?/UNASSIGN resolve in it.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET A 0>")
    ev('<DEFINE WRONG (\'B "AUX" (A 1)) <EVAL .B>>')
    assert ev("<WRONG .A>") == "1"  # current env: sees AUX A
    ev('<DEFINE RIGHT ("BIND" E \'B "AUX" (A 1)) <EVAL .B .E>>')
    assert ev("<RIGHT .A>") == "0"  # call-time env: sees outer A
    # the correct INC (§9.7.1)
    ev("<SET CTR 5>")
    ev('<DEFINE INC ("BIND" O ATM) <SET .ATM <+ 1 <LVAL .ATM .O>> .O>>')
    assert ev("<INC CTR>") == "6" and ev(".CTR") == "6"
    # ENVIRONMENT is its own TYPE (PRIMTYPE FRAME)
    ev('<DEFINE TE ("BIND" E) <VECTOR <TYPE .E> <PRIMTYPE .E>>>')
    assert ev("<TE>") == "[ENVIRONMENT FRAME]"
    # nested call inside EVAL-in-env still sees its own bindings; E's world otherwise
    ev("<SET V 100>")
    ev("<DEFINE DBL (V) <* .V 2>>")
    ev('<DEFINE O2 ("BIND" E \'F "AUX" (V 7)) <EVAL .F .E>>')
    assert ev("<O2 <+ .V <DBL 3>>>") == "106"  # E-world V=100 + DBL(3)=6
    # env-arg on the other accessors
    ev('<DEFINE Q ("BIND" E) <VECTOR <BOUND? A .E> <ASSIGNED? A .E> <VALUE A .E>>>')
    assert ev("<Q>") == "[T T 0]"


@pytest.mark.no_pycompile
# reads a caller's local through its ACTIVATION, which a compiled frame does
# not publish.
def test_ch9_activation_type_and_tuple_legality():
    # §9.8: an ACTIVATION is its own TYPE (PRIMTYPE FRAME), not an ATOM.
    # §9.2.1: a TUPLE returned from its generating FUNCTION goes "illegal" (LEGAL? #FALSE).
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<DEFINE F A () <VECTOR <TYPE .A> <PRIMTYPE .A> <TYPE? .A ACTIVATION>>>")
    assert ev("<F>") == "[ACTIVATION FRAME ACTIVATION]"
    ev("<DEFINE P A () .A>")
    assert ev("<P>") == "#ACTIVATION P"  # prints the function it activates
    ev('<DEFINE MT ("TUPLE" T) .T>')
    ev("<PROG () <SET SV <MT 1 2 3>> T>")  # (don't print the dead TUPLE)
    assert ev("<LEGAL? .SV>") == "#FALSE ()"  # its frame has returned
    # PRIN1 of the dead TUPLE refuses, exactly the era's row (MDL 55 oracle)
    import pytest as _pytest

    from pymdl.env import MDLError as _MErr

    with _pytest.raises(_MErr, match="ILLEGAL-ARGUMENT-BLOCK"):
        ev(".SV")
    ev('<DEFINE LT ("TUPLE" T) <LEGAL? .T>>')
    assert ev("<LT 1 2>") == "T"  # still legal inside the frame


def test_ch6_evaltype_printtype_honored():
    # docs/mdl/06-data-types.md §6.4.4: EVALTYPE/PRINTTYPE register a custom `how`
    # for a TYPE; the 1-arg form queries it (the how, or #FALSE for none).
    import io as _io

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    def out(s):
        buf = _io.StringIO()
        ip.out = buf
        evaluate(ip, read(s))
        return buf.getvalue()

    # queries default to #FALSE for EVALTYPE; PRINTTYPE of a built-in TYPE
    # answers the type itself (the 55: FIX -> FIX, LIST -> LIST, 2026-08-15)
    assert ev("<EVALTYPE FIX>") == "#FALSE ()"
    assert ev("<PRINTTYPE FIX>") == "FIX"
    # EVALTYPE: a custom `how` is applied when an object of that TYPE is EVALed
    ev("<NEWTYPE GRITCH LIST>")
    ev("<DEFINE GE (X) 42>")
    ev("<EVALTYPE GRITCH ,GE>")
    assert ev("<EVAL #GRITCH (A B)>") == "42"
    assert ev("<==? <EVALTYPE GRITCH> ,GE>") == "T"  # query returns the how
    # PRINTTYPE: a custom `how` PRINCs the object; PRINT honors it (also nested)
    ev("<NEWTYPE GT VECTOR>")
    ev('<DEFINE GP (X) <PRINC "#GT!">>')
    ev("<PRINTTYPE GT ,GP>")
    ev("<SET V <CHTYPE [1 2] GT>>")
    assert out("<PRINC .V>") == "#GT!"
    assert out("<PRINC [.V .V]>") == "[#GT! #GT!]"  # honored when nested too
    ev("<PRINTTYPE GT ,PRINT>")  # ,PRINT resets to no-op
    assert ev("<PRINTTYPE GT>") == "#FALSE ()"
    assert out("<PRINC .V>") == "#GT [1 2]"  # structural again


def test_ch3_min_max_zero_arg_and_float_fix_chtype():
    # manual 3.5 / arith.mbd092: <MIN>/<MAX> (0 args) return the greatest/least
    # FLOAT (words 0377777777777 / 0400000000001).  CHTYPE FLOAT<->FIX reinterprets
    # the 36-bit PDP-10 word, so Zork's BIGFIX idiom works: <CHTYPE <MIN> FIX> = 2^35-1.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<TYPE <MIN>>") == "FLOAT" and ev("<MIN>") == "1.7014118E+38"
    assert ev("<TYPE <MAX>>") == "FLOAT" and ev("<MAX>") == "-1.7014118E+38"
    assert ev("<CHTYPE <MIN> FIX>") == "34359738367"  # 2^35-1
    assert ev("</ <CHTYPE <MIN> FIX> 2>") == "17179869183"  # BIGFIX = (2^35-1)/2
    assert ev("<CHTYPE 65 CHARACTER>") == "!\\A"  # WORD reinterpret (unchanged)
    assert ev("<TYPE <CHTYPE 5 FLOAT>>") == "FLOAT"  # FIX->FLOAT decodes the word


def test_ch7_circular_structures_loop():
    # docs/mdl/07-structured-objects.md §7.8.1: <PUTREST <REST .WALTZ 2> .WALTZ>
    # makes WALTZ circular -- "(3 1 2 3 1 2 3 1 2 3 ..." reads out forever.
    # NTH/REST walk the cycle transparently, LENGTH? (the bounded form) answers
    # FALSE, and an unbounded traversal (LENGTH, PRINT) "begins and never
    # terminates" -- real MDL loops until ^S saves you; so does pymdl.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<LENGTH (1 2 3 4 5)>") == "5"
    assert ev("<LENGTH <ILIST 100000>>") == "100000"  # no false cycle cap
    ev("<SET WALTZ (1 2 3)>")
    evaluate(ip, read("<PUTREST <REST .WALTZ 2> .WALTZ>"))
    # the cycle reads out: 1 2 3 1 2 3 1 ...
    assert ev("<NTH .WALTZ 7>") == "1"
    assert ev("<NTH .WALTZ 8>") == "2"
    assert ev("<1 <REST .WALTZ 5>>") == "3"
    assert ev("<LENGTH? .WALTZ 100>") == "#FALSE ()"  # the bounded escape (8.2.4)
    # MEMQ of a PRESENT element terminates even on a circular LIST (only an
    # absent one searches forever)
    assert ev("<1 <MEMQ 2 .WALTZ>>") == "2"
    # LENGTH and PRINT never terminate (constant memory) -- checked in a
    # killable subprocess so the eternal loop doesn't outlive the test
    import os
    import subprocess
    import sys

    import pymdl as _p

    src = os.path.dirname(os.path.dirname(_p.__file__))
    for expr in ("<LENGTH .WALTZ>", ".WALTZ"):
        script = (
            f"import sys; sys.path.insert(0, {src!r})\n"
            "import io, pymdl\n"
            "from pymdl.reader import Reader\n"
            "ip = pymdl.new_interpreter(); ip.out = io.StringIO()\n"
            "def ev(s):\n"
            "    return pymdl.unparse(pymdl.evaluate(ip, Reader(s, ip).read()))\n"
            "ev('<SET WALTZ (1 2 3)>')\n"
            "pymdl.evaluate(ip, Reader('<PUTREST <REST .WALTZ 2> .WALTZ>', ip).read())\n"
            f"ev({expr!r})\n"
            "print('TERMINATED')\n"
        )
        try:
            r = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=3)
            raise AssertionError(f"{expr} terminated ({r.stdout!r}); ch7.8 says it must not")
        except subprocess.TimeoutExpired:
            pass  # still looping: the spec's way


def test_ch7_self_reference_print_limit():
    # docs/mdl/07-structured-objects.md §7.8: real MDL PRINT of a self-referencing
    # structure recurses until PDL overflow.  pymdl matches that by DEFAULT (raise);
    # set_print_limit(errors=False) is the safe alternative (truncate with "...").
    # Process-wide, so reset in finally.
    from pymdl import MDLError, set_print_limit

    ip = new_interpreter()

    def ev(s):
        return evaluate(ip, read(s))

    ev("<SET V [0 0]>")
    ev("<PUT .V 1 .V>")  # V[1] = V -- self-referencing
    try:
        with pytest.raises(MDLError):  # default: PDL overflow
            unparse(ev(".V"))
        set_print_limit(errors=False)  # safe: truncate
        assert "..." in unparse(ev(".V"))
        set_print_limit(max_depth=None)  # no cap: Python-limit backstop
        with pytest.raises(MDLError):
            unparse(ev(".V"))
        # a legitimate finite structure still prints in full under the default
        set_print_limit()
        assert unparse(ev("[1 [2 [3 4]]]")) == "[1 [2 [3 4]]]"
    finally:
        set_print_limit()  # restore the default


def test_ch7_chutype_lose_uvector():
    # docs/mdl/07-structured-objects.md §7.6.5.2: a UTYPE LOSE UVECTOR CHUTYPEs to
    # ANY type, its LOSE place-holders becoming "empty" objects of that type (as
    # for GROW), and CHUTYPE mutates in place ("all references reflect the change").
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<CHUTYPE <IUVECTOR 2> FORM>") == "![<> <>!]"
    assert ev("<CHUTYPE <IUVECTOR 2> LIST>") == "![() ()!]"
    ev("<SET LOST <IUVECTOR 2>>")
    assert ev("<CHUTYPE .LOST FORM>") == "![<> <>!]"
    assert ev(".LOST") == "![<> <>!]"  # mutated in place
    assert ev("<UTYPE .LOST>") == "FORM"


def test_ch6_primtype_word_octal_print():
    # docs/mdl/06-data-types.md §6.2: a PRIMTYPE WORD object other than FIX PRINTs
    # its 36-bit word in octal between asterisks -- "#GARGLE *000000000144*" (144
    # octal == 100 decimal).  FIX stays decimal; CHARACTER stays !\c.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<CHTYPE 0 LOSE>") == "#LOSE *000000000000*"
    ev("<NEWTYPE GARGLE FIX>")
    assert ev("#GARGLE 100") == "#GARGLE *000000000144*"
    assert ev("#GARGLE 1") == "#GARGLE *000000000001*"
    assert ev("<TYPE #GARGLE *000000000144*>") == "GARGLE"  # reader round-trips
    assert ev("42") == "42"  # FIX still decimal
    assert ev("!\\A") == "!\\A"  # CHARACTER unaffected


def test_env_ch5_compiler_directives():
    # MDL-environment manual ch5/ch7 + ch4.1.2: the corpus uses the *absence*
    # of the COMPILE atom in <ROOT> as its compile-mode flag, so the gate must
    # stay #FALSE.  A bare reference to a driver DYNAMICALLY LOADS the COMPILE
    # package from the system library (the /COMPILE announcement, §4.1.2) --
    # its entries live on the package OBLIST, never in ROOT -- and the loaded
    # COMPILE then fails on the undefined FUNCTION argument, not with a
    # missing-package error.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # the compile-mode gates the corpus reads stay false
    assert ev('<LOOKUP "COMPILE" <ROOT>>') == "#FALSE ()"
    assert ev('<LOOKUP "GROUP-GLUE" <GET INITIAL OBLIST>>') == "#FALSE ()"
    with pytest.raises(MDLError) as exc:
        evaluate(ip, read("<COMPILE FOO>"))  # dyn-loads, then FOO unbound
    assert "FOO" in str(exc.value)
    assert ev("<APPLICABLE? ,COMPILE>") == "T"  # the ch5.1.1 interface arrived
    assert ev('<LOOKUP "COMPILE" <ROOT>>') == "#FALSE ()"  # gate STILL false
    # the ASSEMBLER is the real thing too (CODING, mprog/assem.undr88,
    # dynamically loaded): a bare driver call loads the package and the era
    # FUNCTION rejects the bad argument itself
    with pytest.raises(MDLError) as exc:
        evaluate(ip, read("<FILE-ASSEMBLE FOO>"))
    # the era FUNCTION's own DECL rejects it: TYPE-MISMATCH names the
    # parameter, its Pattern, the value and the complainer (the 55's shape)
    assert exc.value.message == "TYPE-MISMATCH"
    assert "INFIL" in " ".join(unparse(a) for a in exc.value._era_args)
    assert ev("<APPLICABLE? ,ASSEMBLE>") == "T"
    # GROUP-GLUE is the REAL thing now (ELMER, dynamically loaded): a bare
    # call loads the package and the era FUNCTION demands its group argument.
    # Round 26: this asserted the PARAMETER name, from pymdl's own descriptive
    # "too few arguments to FUNCTION (need NAM)".  The 55 names neither the
    # function nor the parameter -- it names the APPLIER, and a FORM being
    # evaluated makes that EVAL (2026-08-16:
    # <PROG () <DEFINE F (NAM) 1> <F>> is TOO-FEW-ARGUMENTS-SUPPLIED EVAL).
    with pytest.raises(MDLError) as exc:
        evaluate(ip, read("<GROUP-GLUE>"))
    assert exc.value.message == "TOO-FEW-ARGUMENTS-SUPPLIED"
    assert [a.name for a in exc.value._era_args] == ["TOO-FEW-ARGUMENTS-SUPPLIED", "EVAL"]


def test_ch20_process_introspection():
    # docs/mdl/20-coroutines.md -- the side-effect-free parts work with pure
    # stdlib (no greenlet): the PROCESS type, <PROCESS>, STATE, ME, MAIN, RESUMER.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<==? <ME> <MAIN>>") == "T"  # MAIN is the running one
    assert ev("<TYPE <MAIN>>") == "PROCESS"
    assert ev("<TYPE? <MAIN> PROCESS>") == "PROCESS"
    assert ev("<STATE <PROCESS ,+>>") == "RUNABLE"  # new PROCESS not yet run
    assert ev("<RESUMER <MAIN>>") == "#FALSE ()"  # MAIN has no resumer


def test_ch20_coroutines_resume():
    # docs/mdl/20-coroutines.md 20.6 -- the SUM3/SUMUP symmetric-RESUME example,
    # plus DEAD-on-return, RESUMER, BREAK-SEQ, SUICIDE.  Needs greenlet (the
    # faithful cooperative stack-swap); skipped if the optional dep is absent.
    pytest.importorskip("greenlet")
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev(
        "<DEFINE SUM3 (A) <REPEAT ((S .A))"
        '   <SET S <+ .S <RESUME "GOT 1">>>'
        '   <SET S <+ .S <RESUME "GOT 2">>>'
        "   <SET S <RESUME .S>>>>"
    )
    ev("<SETG SUMUP <PROCESS ,SUM3>>")
    assert ev("<RESUME 5 ,SUMUP>") == '"GOT 1"'
    assert ev("<RESUME 1 ,SUMUP>") == '"GOT 2"'
    assert ev("<RESUME 2 ,SUMUP>") == "8"  # 5 + 1 + 2
    assert ev("<STATE ,SUMUP>") == "RESUMABLE"
    # starter returning -> DEAD, value back to the resumer (20.5.2)
    ev("<DEFINE DBL (X) <* .X 2>>")
    ev("<SETG D <PROCESS ,DBL>>")
    assert ev("<RESUME 21 ,D>") == "42"
    assert ev("<STATE ,D>") == "DEAD"
    # RESUMER inside the PROCESS (20.7.4)
    ev("<DEFINE WHO (X) <==? <RESUMER> <MAIN>>>")
    assert ev("<RESUME 0 <PROCESS ,WHO>>") == "T"
    # BREAK-SEQ runs a form before the next RESUME continues (20.7.1)
    ev("<DEFINE CO (X) <REPEAT () <RESUME .X>>>")
    ev("<SETG C <PROCESS ,CO>>")
    ev("<RESUME 7 ,C>")
    ev("<SETG MARK 0>")
    ev("<BREAK-SEQ '<SETG MARK 99> ,C>")
    ev("<RESUME 7 ,C>")
    assert ev(",MARK") == "99"
    # SUICIDE: like RESUME but the current PROCESS dies (20.7.5)
    ev("<DEFINE SU (X) <SUICIDE 55 <RESUMER>>>")
    ev("<SETG S <PROCESS ,SU>>")
    assert ev("<RESUME 0 ,S>") == "55"
    assert ev("<STATE ,S>") == "DEAD"


@pytest.mark.no_pycompile
# single-stepping walks the frame per evaluated form.  Compiled code pushes
# ONE opaque frame, which is round 50's documented divergence and why the
# era could not step compiled code either.
def test_ch20_single_step():
    # docs/mdl/20-coroutines.md 20.7.6-7 -- 1STEP makes a PROCESS stop before and
    # after every EVAL (handing the stepper an EVLIN/EVLOUT TUPLE); a DISMISS
    # retval skips the nested EVALs; FREE-RUN ends single-step mode.
    pytest.importorskip("greenlet")
    from pymdl import eval as E
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return E.evaluate(ip, Reader(s, ip).read())

    ev("<DEFINE WORK (X) <+ 1 2>>")
    ev("<SETG P <PROCESS ,WORK>>")
    assert unparse(ev("<1STEP ,P>")).startswith("#PROCESS")  # returns the PROCESS
    proc = ip.gval("P")
    resume = lambda v: E.apply_evaluated(ip, ip.gval("RESUME"), [v, proc])
    zero = ev("0")

    # full trace: each EVAL begins (EVLIN) and finishes (EVLOUT).  "the TUPLE
    # contains the ATOM EVLIN and the arguments to EVAL" -- the EVLIN payload
    # is EVAL's argument TUPLE (both era steppers unwrap it: DEBUGR takes
    # <1 .ARG> of a non-empty TUPLE payload, MEND reads <1 <2 tup>>); the
    # EVLOUT payload is the bare result.
    def payload(r):
        if r.items[0].name == "EVLIN":
            assert r.items[1].type_name == "TUPLE"
            return unparse(r.items[1].items[0])
        return unparse(r.items[1])

    seen = []
    r = resume(zero)
    guard = 0
    while proc.state != "DEAD" and guard < 50:
        guard += 1
        seen.append((r.items[0].name, payload(r)))
        r = resume(zero)
    assert seen == [
        ("EVLIN", "<+ 1 2>"),
        ("EVLIN", "1"),
        ("EVLOUT", "1"),
        ("EVLIN", "2"),
        ("EVLOUT", "2"),
        ("EVLOUT", "3"),
    ]
    assert unparse(r) == "3"  # WORK's return; PROCESS now DEAD

    # DISMISS at an EVLIN skips that call's nested EVALs (still breaks at EVLOUT)
    ip2 = new_interpreter()

    def ev2(s):
        return E.evaluate(ip2, Reader(s, ip2).read())

    ev2("<DEFINE WORK (X) <+ 1 2>>")
    ev2("<SETG P <PROCESS ,WORK>>")
    ev2("<1STEP ,P>")
    p2 = ip2.gval("P")
    res2 = lambda v: E.apply_evaluated(ip2, ip2.gval("RESUME"), [v, p2])
    dismiss = ev2("<CHTYPE DISM DISMISS>")
    first = res2(ev2("0"))
    assert (first.items[0].name, unparse(first.items[1].items[0])) == ("EVLIN", "<+ 1 2>")
    after = res2(dismiss)  # skip nested 1/2 evals
    assert (after.items[0].name, unparse(after.items[1])) == ("EVLOUT", "3")

    # FREE-RUN ends single-step mode -> the process runs to completion, no breaks
    ip3 = new_interpreter()

    def ev3(s):
        return E.evaluate(ip3, Reader(s, ip3).read())

    ev3("<DEFINE WORK (X) <+ 1 2>>")
    ev3("<SETG P <PROCESS ,WORK>>")
    ev3("<1STEP ,P>")
    p3 = ip3.gval("P")
    res3 = lambda v: E.apply_evaluated(ip3, ip3.gval("RESUME"), [v, p3])
    res3(ev3("0"))  # one break (first EVLIN)
    ev3("<FREE-RUN ,P>")
    assert p3.stepping_by is None
    assert unparse(res3(ev3("0"))) == "3"  # runs straight through to return


def test_ch17_read_time_eval_void():
    # docs/mdl/17-macro-operations.md -- %form substitutes its value, %%form
    # evaluates for side effect and substitutes NOTHING.
    _seq(
        [
            ("<DEFINE SETUP () <SET A 0>>", "SETUP"),
            ("<DEFINE NXT () <SET A <+ .A 1>>>", "NXT"),
            ("[%%<SETUP> %<NXT> %<NXT> (%%<SETUP>) %<NXT>]", "[1 2 () 1]"),
        ]
    )


def test_ch17_percent_splices_code_form():
    # docs/mdl/17.1.1 -- %E is evaluated at READ time and its result is used in
    # place of E.  The inline-macro idiom (zork-1979, ZAP): %%<SETG ERR '<form>>
    # defines a code FORM at read time; %,ERR then splices that FORM *as code*
    # into the body, so it runs when the guard fails.
    import pymdl
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG ERR '<+ 100 1>>")
    ev("<DEFINE F (X) <OR <0? .X> %,ERR>>")  # %,ERR spliced as <+ 100 1>
    assert ev("<F 5>") == "101"  # guard false -> spliced form runs
    assert ev("<F 0>") == "T"  # guard true -> short-circuits


def test_custom_type_structure_self_evaluates():
    # docs/mdl/7.5 -- a TYPE whose TYPEPRIM is VECTOR/LIST/UVECTOR but which has
    # no EVALTYPE is NOT evaluated element-wise; EVAL returns the object itself.
    # This must hold even for a *cyclic* structure (e.g. the maze's CEXIT exits),
    # else evaluation would recurse forever.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<NEWTYPE FOO VECTOR>")  # FOO has TYPEPRIM VECTOR
    ev("<SET V <CHTYPE [0] FOO>>")
    # make it self-referential (cyclic); don't PRINT the result -- PRINTing a cycle
    # raises "PDL overflow" by default (ch7.8), which is not what this test is about
    evaluate(ip, Reader("<PUT .V 1 .V>", ip).read())
    assert ev("<==? <EVAL .V> .V>") == "T"  # EVAL returns it unchanged, no recursion
    # a real VECTOR still evaluates element-wise (its elements are EVALed)
    assert ev("[1 <+ 2 3> 4]") == "[1 5 4]"


def test_ch17_link_substitution():
    # docs/mdl/17-macro-operations.md 17.1.2 -- a LINK's PNAME, when READ,
    # substitutes the LINK's value (quoted, so the FORM is preserved).
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev('<LINK \'<+ 2 3> "FUM" <1 .OBLIST>>') == "<+ 2 3>"
    assert ev("FUM") == "5"  # reading FUM yields <+ 2 3> -> 5
    assert ev("<+ FUM 100>") == "105"


def test_ch17_read_table_macro_chars():
    # docs/mdl/17-macro-operations.md 17.1.3.2 -- program-defined macro-chars.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SET READ-TABLE <IVECTOR 256 0>>")
    ev("<PUT .READ-TABLE <+ 1 <ASCII !\\a>> !\\A>")  # CHARACTER: a -> A
    assert ev("abc") == "Abc"
    # FIX entry: '%' borrows the treatment of <ASCII A> (a constituent), so it
    # stays PART of the atom -- and the ORIGINAL '%' is kept, not replaced by 'A'.
    ev("<PUT .READ-TABLE <+ 1 <ASCII !\\%>> <ASCII !\\A>>")
    assert ev("A%BC") == "A\\%BC"  # atom A%BC (% escaped on print)
    # <LIST FIX>: ',' non-breaking -> part of the atom, original ',' kept
    ev("<PUT .READ-TABLE <+ 1 <ASCII !\\,>> (<ASCII !\\,>)>")
    assert ev("A,B") == "A\\,B"  # atom A,B
    # APPLICABLE break character: ':' reads as (COLON <READ>)
    ev("<PUT .READ-TABLE <+ 1 <ASCII !\\:>> #FUNCTION ((X) <LIST COLON <READ>>)>")
    assert ev(":A") == "(COLON A)"
    assert ev(":::FOO") == "(COLON (COLON (COLON FOO)))"


def test_readchr_in_read_macro_drives_active_reader():
    # Regression (docs/reports readchr-nextchr-ignore-active-reader): inside a
    # read-macro, <READCHR>/<NEXTCHR> with no channel must read from the SAME
    # cursor <READ> uses, not an endless newline stub.  A '@' macro that scans
    # the input with READCHR (until '!', via a structure-less MAPF) collects it.
    import pymdl
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG RT <IVECTOR 128 0>>")
    ev("<PUT ,RT 65 <FUNCTION (C) <READCHR>>>")  # '@' -> read & return next char
    rt = evaluate(ip, Reader(",RT", ip).read())
    assert unparse(Reader("@X", ip, read_table=rt).read()) == "!\\X"  # CHARACTER X
    ev(
        "<PUT ,RT 65 <FUNCTION (C) <MAPF ,STRING <FUNCTION ()"
        "   <COND (<==? <SET C <READCHR>> !\\!> <MAPSTOP>) (T .C)>>>>>"
    )
    rt = evaluate(ip, Reader(",RT", ip).read())
    assert unparse(Reader("@hello!", ip, read_table=rt).read()) == '"hello"'


def test_read_uses_oblist_argument():
    # docs/mdl/11.3: <READ channel eof look-up read-table> -- atoms read are
    # interned along the 3rd-arg OBLIST (or LIST of OBLISTs), not the current
    # .OBLIST (regression: docs/reports read-ignores-oblist-argument).
    import pymdl
    from pymdl import types as T
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return evaluate(ip, Reader(s, ip).read())

    tgt = ev("<SETG TARGET <MOBLIST TARGET 1>>")
    ev("<SET OBLIST (<MOBLIST CURRENT 1> <ROOT>)>")  # current path: no TARGET
    ch = T.Vector([T.Fix(0) for _ in range(20)]).chtype("CHANNEL")
    ch._filedata = "FOO\n"
    ch._filepos = 0
    ip.setg("CH", ch)
    ev("<READ ,CH <> (,TARGET <ROOT>)>")
    assert "FOO" in tgt.table  # interned in the supplied oblist
    assert "FOO" not in ip.oblists.get("CURRENT").table


def test_read_table_significant_whitespace():
    # Regression (docs/reports skip-ws-skips-readtable-significant-whitespace):
    # a read-table can promote a whitespace char (e.g. LF) to a significant token;
    # _skip_ws must not skip it.  ZAP marks LF significant to delimit statements.
    import pymdl
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return evaluate(ip, Reader(s, ip).read())

    ev("<SETG RT <IVECTOR 128 0>>")
    ev("<PUT ,RT 11 <FUNCTION (C) .C>>")  # LF (ASCII 10) -> macro returns it
    rt = ev(",RT")
    r = Reader("A\nB", ip, read_table=rt)
    assert unparse(r.read()) == "A"
    assert unparse(r.read()) == "!\\\n"  # CHARACTER line-feed
    assert unparse(r.read()) == "B"
    # without a read-table, whitespace is still skipped
    assert unparse(Reader("  X  ", ip).read()) == "X"


def test_read_macro_repeat_and_splice():
    # Regression (docs/reports activation-below / readchr): a read-macro FUNCTION
    # may open an activation (REPEAT/PROG) and scan with READCHR; a literal
    # #SPLICE it RETURNS contributes its elements (empty => nothing), while a
    # literal #SPLICE read as data is kept.  Also: a read-table ';' overrides the
    # built-in comment.
    import pymdl
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return evaluate(ip, Reader(s, ip).read())

    ev("<SETG RT <IVECTOR 128 0>>")
    # a macro using REPEAT + READCHR (the _below crash case) reads the next char
    ev("<PUT ,RT 65 <FUNCTION (C) <REPEAT () <RETURN <READCHR>>>>>")
    assert unparse(Reader("@X", ip, read_table=ev(",RT")).read()) == "!\\X"
    # a macro returning a non-empty SPLICE splices its elements in
    ev("<PUT ,RT 65 <FUNCTION (C) #SPLICE (1 2 3)>>")
    assert unparse(Reader("[@ 9]", ip, read_table=ev(",RT")).read()) == "[1 2 3 9]"
    # ';' overridden as a comment macro (reads to CR, returns empty SPLICE)
    ev(
        "<PUT ,RT 60 <FUNCTION (C) <REPEAT () <AND <==? <READCHR> <ASCII 13>>"
        "                                          <RETURN>>> #SPLICE ()>>"
    )
    rt = ev(",RT")
    assert unparse(Reader("<+ 1 ;skip this\r 2>", ip, read_table=rt).read()) == "<+ 1 2>"
    # the built-in ';' comment still works when no read-table overrides it
    assert unparse(Reader("<+ 1 ;discard 2>", ip).read()) == "<+ 1 2>"


def test_read_table_fix_alias_keeps_original_char():
    # Regression: a read-table
    # built from FIX entries classifies characters but must keep each character's
    # identity.  A table of all <ASCII A> makes every char a constituent, so
    # ".INSERT" reads as the single ATOM .INSERT (not "AAAAAAA").
    import pymdl
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()
    rt = pymdl.evaluate_str("<IVECTOR 128 65>", ip)  # 65 = <ASCII A>, a constituent
    obj = Reader(".INSERT", ip, read_table=rt).read()
    assert obj.type_name == "ATOM"
    assert obj.name == ".INSERT"


def test_ch17_defmac_and_expand():
    # docs/mdl/17-macro-operations.md 17.2.1 -- a MACRO EVALs twice; EXPAND does
    # only the first EVAL (the expansion).
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip, eval_pct=True).read()))

    ev('<DEFMAC INC (ATM "OPTIONAL" (N 1))        <FORM SET .ATM <FORM + <FORM LVAL .ATM> .N>>>')
    assert ev("<SET X 1>") == "1"
    assert ev("<INC X>") == "2"
    assert ev(".X") == "2"
    assert ev("<EXPAND '<INC X>>") == "<SET X <+ .X 1>>"


def test_ch17_macro_via_parse_and_percent():
    # docs/mdl/17-macro-operations.md 17.2.1 -- the "clearer" PARSE + % form.
    # % is evaluated at PARSE time, in the macro's just-bound environment, so the
    # macro args appear in the expansion.  (The manual's terse "<+ %.ATM %.N>" is
    # illustrative; the runnable form needs .%.ATM so the expansion reads .X, not
    # the bare atom X -- bare atoms self-EVAL in MDL and aren't numbers.)
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip, eval_pct=True).read()))

    ev('<DEFMAC INC (ATM "OPTIONAL" (N 1))        <PARSE "<SET %.ATM <+ .%.ATM %.N>>">>')
    assert ev("<SET Y 5>") == "5"
    assert ev("<INC Y>") == "6"
    assert ev(".Y") == "6"
    assert ev("<EXPAND '<INC Y>>") == "<SET Y <+ .Y 1>>"


def test_ch6_type_system():
    # docs/mdl/06-data-types.md -- TYPE / PRIMTYPE / TYPEPRIM / CHTYPE.  A LIST
    # CHTYPEd to FORM must print as <...> (surface syntax follows TYPE, not the
    # underlying class).  CHTYPE (6.3.4) requires PRIMTYPE(any)==TYPEPRIM(type),
    # so FORM (a LIST primtype) takes a LIST, not a VECTOR.  VALID-TYPE? returns
    # the TYPE-C object <TYPE-C atom> returns, or #FALSE.
    _seq(
        [
            ("<TYPE 1>", "FIX"),
            ("<TYPE ,+>", "SUBR"),
            ("<TYPE +>", "ATOM"),
            ("<PRIMTYPE ,+>", "WORD"),
            ("<TYPEPRIM FORM>", "LIST"),
            ("<CHTYPE (+ 2 2) FORM>", "<+ 2 2>"),
            ("<TYPE <CHTYPE (1 2) FORM>>", "FORM"),
            ("<TYPE <VALID-TYPE? FIX>>", "TYPE-C"),  # success -> a TYPE-C
            ("<VALID-TYPE? NOTATYPE>", "#FALSE ()"),
            ("<TYPE? 5 FIX>", "FIX"),  # TYPE? returns the matched type atom
        ]
    )


def test_ch3_arithmetic_and_math():
    # docs/mdl/03-built-in-functions.md -- arithmetic, contagious FLOAT, SQRT.
    _seq(
        [
            ("<+ 2 4 6>", "12"),
            ("<FIX 1.0>", "1"),
            ("<- 5 3 2>", "0"),
            ("<- 5>", "-5"),
            ("<MIN 1 2.0>", "1.0"),  # contagious float
            ("</ 11 7 2.0>", "0.5"),  # <11/7>=1 then 1/2.0
            ("<SQRT <+ <* 3 3> <* 4 4>>>", "5.0"),
        ]
    )


def test_appendix5_initial_settings():
    # docs/mdl/appendix-5 -- the initial switch/variable settings of a fresh MDL.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # appendix 5's ACTIVATE-CHARS line is marked "Tenex and Tops-20 versions
    # only", so it is checked in the TENEX personality -- this fresh
    # interpreter is an ITS v55, which has no such SUBR (the ordering of the
    # set, ^G ^S ^O, is pinned against MDL 105 itself in
    # tests/test_os_personality.py).
    ip105 = new_interpreter(os_name="TENEX")
    assert set(unparse(evaluate(ip105, Reader("<ACTIVATE-CHARS>", ip105).read()))) == set(
        '"\x07\x0f\x13"'
    )  # ^G ^O ^S
    assert ev("<DECL-CHECK>") == "T"
    assert ev("<OVERFLOW>") == "T"
    assert ev("<GC-MON>") == "#FALSE ()"
    assert ev("<SPECIAL-CHECK>") == "#FALSE ()"
    assert ev("<SPECIAL-MODE>") == "UNSPECIAL"
    assert ev("<RSUBR-LINK>") == "T"
    assert ev("<==? ,THIS-PROCESS <MAIN>>") == "T"  # #PROCESS 1
    assert ev("<==? .THIS-PROCESS <MAIN>>") == "T"  # SET as well as SETG
    assert ev("<TYPE ,INCHAN>") == "CHANNEL" and ev("<TYPE ,OUTCHAN>") == "CHANNEL"
    # .OBLIST and ,OBLIST are both the (INITIAL ROOT) path
    assert ev("<TYPE .OBLIST>") == "LIST" and ev("<TYPE ,OBLIST>") == "LIST"
    # SNM is globally assigned to a STRING (pymdl's working sub-name = the root)
    assert ev("<GASSIGNED? SNM>") == "T" and ev("<TYPE ,SNM>") == "STRING"
    # DEV / NM1 / NM2 / KEEP-FIXUPS / REDEFINE start unassigned
    for nm in ("DEV", "NM1", "NM2", "KEEP-FIXUPS", "REDEFINE"):
        assert ev("<GASSIGNED? %s>" % nm) == "#FALSE ()", nm
    # superset of ITS + Tenex/TOPS-20 init: the "CHAR" quit handler is pre-installed
    # on ,INCHAN, and the ITS "IPC" handler is pre-installed
    from pymdl import types as _T
    from pymdl.subrs.interrupts import _find_ih, _handlers

    ch = _find_ih(ip, _T.String("CHAR"), which=ip.gval("INCHAN"))
    assert ch.length() >= 3 and len(_handlers(ch)) == 1
    ipc = _find_ih(ip, _T.String("IPC"))
    assert ipc.length() >= 3 and len(_handlers(ipc)) == 1
    # ^G/^S/^O in input are handled (stripped) by that CHAR handler
    ip.input_lines = ["ab\x07cd"]
    assert ip._read_line() == "abcd"


def test_appendix8_name_index_aliases():
    # docs/mdl/appendix-8 -- name-index cross-check surfaced two documented SUBR
    # names absent from the registry, both aliases the manual names explicitly:
    #   FSAVE  -- "an alias for SAVE that may be seen in old programs" (11.6.1)
    #   SORTX  -- "the SUBR SORT calls the RSUBR SORTX" (7.6.3.2)
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<APPLICABLE? ,FSAVE>") == "T"
    assert ev('<FSAVE "X">') == '"SAVED"'  # FSAVE behaves as SAVE
    assert ev("<APPLICABLE? ,SORTX>") == "T"
    assert ev("<SORTX ,L? [3 1 2]>") == "[3 2 1]"  # SORTX behaves as SORT


def test_sort_examples_from_7632():
    # The three worked examples of section 7.6.3.2, run SEQUENTIALLY (each mutates
    # .V in place, as the manual prints them).  Argument parsing matches the
    # authentic SORTX (muddle/sort.3): REC-LEN, KEY-OFFSET, and each additional
    # structure's REC-LEN are independently optional FIXes -- a trailing structure
    # may omit its length (the third example's .V), defaulting to 1.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SET V [1 MONEY 2 SHOW 3 READY 4 GO]>")
    assert ev("<SORT <> .V 2 1>") == "[4 GO 1 MONEY 3 READY 2 SHOW]"  # by PNAME, recs of 2
    assert ev("<SORT ,L? .V 2>") == "[4 GO 3 READY 2 SHOW 1 MONEY]"  # by FIX, descending
    # parallel sort: main UVECTOR ascending, .V rearranged by the SAME permutation
    assert ev("<SORT <> ![2 1 4 3 6 5 8 7] 1 0 .V>") == "![1 2 3 4 5 6 7 8!]"
    assert ev(".V") == "[GO 4 READY 3 SHOW 2 MONEY 1]"  # the length-less trailing struc


def test_sortx_error_conditions():
    # The SLOSE* checks of the authentic SORTX (muddle/sort.3) signal canonical
    # ATOMs in the ERRORS oblist; pymdl reports the same names.
    import pytest

    from pymdl.env import MDLError
    from pymdl.reader import Reader
    from pymdl.subrs.oblist import get_oblist

    ip = new_interpreter()

    def err(s):
        with pytest.raises(MDLError) as e:
            evaluate(ip, Reader(s, ip).read())
        return e.value.message

    assert err("<SORT <> [<LIST 1>]>") == "KEYS-WRONG-TYPE"
    assert err('<SORT <> [1 "a"]>') == "KEY-TYPES-DIFFER"
    assert err("<SORT <> [1 2 3 4] 2 5>") == "KEY-OFFSET-OUTSIDE-RECORD"
    assert err("<SORT <> [1 2 3] 2>") == "NON-INTEGER-NO.-OF-RECORDS"
    assert err("<SORT <> [1 2 3 4] 1 0 [9 9]>") == "VECTOR-LENGTHS-DIFFER"
    assert err("<SORT <> (1 2 3)>") == "UNIFORM-VECTORS-TYPE-DIFFERS"
    # all six names are interned in the ERRORS oblist
    errs = get_oblist(ip, "ERRORS").table
    for nm in (
        "KEYS-WRONG-TYPE",
        "KEY-TYPES-DIFFER",
        "KEY-OFFSET-OUTSIDE-RECORD",
        "NON-INTEGER-NO.-OF-RECORDS",
        "VECTOR-LENGTHS-DIFFER",
        "UNIFORM-VECTORS-TYPE-DIFFERS",
    ):
        assert nm in errs, nm


def test_appendix4_error_names():
    # docs/mdl/appendix-4 -- the standard error-naming ATOMs are interned in the
    # ERRORS OBLIST, and structure-access errors signal those canonical names.
    from pymdl.env import MDLError
    from pymdl.reader import Reader
    from pymdl.subrs.oblist import get_oblist

    ip = new_interpreter()

    def ev(s):
        return evaluate(ip, Reader(s, ip).read())

    errs = get_oblist(ip, "ERRORS").table
    for nm in (
        "CANT-CHTYPE-INTO",
        "ARGUMENT-OUT-OF-RANGE",
        "ATOM-ALREADY-THERE",
        "OUT-OF-BOUNDS",
        "SECOND-ARG-WRONG-TYPE",
    ):
        assert nm in errs, nm
    # the condition signalled matches the canonical appendix-4 name
    cases = {
        "<MEMQ 1 2>": "SECOND-ARG-WRONG-TYPE",
        "<NTH (1 2) 9>": "OUT-OF-BOUNDS",
        "<3 (1 2)>": "OUT-OF-BOUNDS",
        # MDL 55 (2026-08-16): the atom names the argument POSITION here --
        # <REST 5> is FIRST-ARG-WRONG-TYPE REST, not the generic
        # NON-STRUCTURED-ARG-TO-INTERNAL-PUT-REST-NTH-TOP-OR-BACK
        "<REST 5>": "FIRST-ARG-WRONG-TYPE",
        # ... and round 27 measured this one instead of taking appendix 4's
        # word for it: a mapper STEPS a SEGMENT over each structure, so an
        # argument it cannot step is ILLEGAL-SEGMENT.  MDL 55 (2026-08-16)
        # answers that for <MAPF <> ,LENGTH 5>, <MAPF ,LIST ,LENGTH '(1) 0>
        # and MAPR alike -- whatever the position of the bad argument.
        "<MAPF <> ,LENGTH 5>": "ILLEGAL-SEGMENT",
    }
    for src, name in cases.items():
        with pytest.raises(MDLError) as ei:
            ev(src)
        assert str(ei.value) == name, src


def test_appendix3_typeprim_table():
    # docs/mdl/appendix-3 -- TYPEPRIM resolves for every predefined TYPE, and
    # agrees with the PRIMTYPE of an actual object of that TYPE.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # a sampling of appendix-3's TYPE -> TYPEPRIM rows (the ones with a TYPEPRIM
    # that differs from the type name)
    expect = {
        "ACTIVATION": "FRAME",
        "CHANNEL": "VECTOR",
        "CLOSURE": "LIST",
        "CODE": "UVECTOR",
        "DECL": "LIST",
        "DISMISS": "ATOM",
        "FALSE": "LIST",
        "FORM": "LIST",
        "HANDLER": "VECTOR",
        "IHEADER": "VECTOR",
        "LINK": "ATOM",
        "MACRO": "LIST",
        "OBLIST": "UVECTOR",
        "RSUBR": "VECTOR",
        "SPLICE": "LIST",
        "TAG": "VECTOR",
    }
    for ty, prim in expect.items():
        assert ev("<TYPEPRIM %s>" % ty) == prim, ty
    # appendix-3: TUPLE is its own PRIMTYPE ("vector on the control stack")
    assert ev("<TYPEPRIM TUPLE>") == "TUPLE"
    # the invariant: TYPEPRIM(T) == <PRIMTYPE obj-of-T>
    pairs = [
        ('<EVENT "Q" 1>', "IHEADER"),
        ("<CLOSURE <FUNCTION () 1>>", "CLOSURE"),
        ("<ROOT>", "OBLIST"),
        ("<BITS 3>", "BITS"),
    ]
    for expr, ty in pairs:
        assert ev("<PRIMTYPE %s>" % expr) == ev("<TYPEPRIM %s>" % ty)
    # ITUPLE only builds in an AUX initialiser (9.2.2) -- check the invariant there
    assert ev('<<FUNCTION ("AUX" (T <ITUPLE 2>)) <PRIMTYPE .T>>>') == ev("<TYPEPRIM TUPLE>")


def test_appendix2_added_primitives():
    # docs/mdl/appendix-2 completeness pass: the oblist accessors and the
    # interrupt-apply primitive that were missing now exist.
    _seq(
        [
            ("<TYPE <INTERRUPTS>>", "OBLIST"),  # ch21.1
            ("<TYPE <ERRORS>>", "OBLIST"),  # ch16 / appendix-4
            ("<RUNINT <FUNCTION (X) <* .X 3>> 4>", "12"),  # ch21.5.2 apply a handler
            ("<SQUOTA 0>", "#FALSE ()"),  # squoze 0 = no such symbol
            ("<ISTORAGE 3 7>", "#STORAGE ![7 7 7!]"),  # (VALUE) STORAGE, own PRIMTYPE
        ]
    )


def test_appendix1_eqeq_pair_semantics():
    # docs/mdl/08-truth.md 8.2.2 / appendix-1 -- ==? compares the underlying pair
    # (bit pattern): one-word values by value; structures by pointer.  Empty
    # objects are ==? (same TYPE) ONLY for PRIMTYPE LIST -- an empty LIST's pointer
    # is 0, but an empty array (VECTOR/STRING/...) has a distinct header.
    _seq(
        [
            ("<==? 5 5>", "T"),  # one-word, same bits
            ("<==? 5 6>", "#FALSE ()"),
            ("<==? () ()>", "T"),  # empty LIST, same TYPE
            ("<==? <VECTOR> <VECTOR>>", "#FALSE ()"),  # empty VECTORs: distinct headers
            ('<==? "" "">', "#FALSE ()"),  # empty STRINGs: distinct
            ("<==? () <VECTOR>>", "#FALSE ()"),  # different TYPE
            ("<==? (1) (1)>", "#FALSE ()"),  # non-empty distinct pairs
            ("<==? () (1)>", "#FALSE ()"),
            ("<=? (1) (1)>", "T"),  # =? is structural, not pair
        ]
    )


def test_ch24_efficient_idioms():
    # docs/mdl/24-efficiency-and-tastefulness.md is advisory (no new SUBRs); verify
    # its recommended idioms run: ILIST counter (24.1), forward-order LIST via
    # PUTREST and MAPF ,LIST (24.2), table search via MEMQ and OBLIST (24.6),
    # array offsets via SETG (24.5).
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SET X 0>")
    assert ev("<ILIST 4 '<SET X <+ .X 1>>>") == "(1 2 3 4)"
    assert (
        ev(
            "<REPEAT ((FIRST (T)) (LAST .FIRST) (I 0))"
            "  <COND (<G? <SET I <+ .I 1>> 3> <RETURN <REST .FIRST>>)>"
            "  <SET LAST <REST <PUTREST .LAST (.I)>>>>"
        )
        == "(1 2 3)"
    )
    assert ev("<MAPF ,LIST <FUNCTION (N) <* .N .N>> '(1 2 3 4)>") == "(1 4 9 16)"
    assert ev("<MEMQ B (A B C)>") == "(B C)"
    ev("<SETG TBL <MOBLIST TABLEOB 1>>")
    ev('<INSERT "K" ,TBL>')
    # 15.7.6: a 2nd INSERT of the same PNAME errors; the find-or-create idiom is
    # <OR <LOOKUP s ob> <INSERT s ob>>, which returns the one atom per name.
    import pytest as _pt

    with _pt.raises(Exception):
        ev('<INSERT "K" ,TBL>')
    assert ev('<==? <OR <LOOKUP "K" ,TBL> <INSERT "K" ,TBL>> <LOOKUP "K" ,TBL>>') == "T"
    ev("<SETG FOO-X 1>")
    ev("<MANIFEST FOO-X>")
    assert ev("<FOO-X [10 20 30]>") == "10"  # ATOM offset via GVAL


def test_ch24_plotvdsk_versions_agree():
    # docs/mdl/24-efficiency-and-tastefulness.md 24.1.1 -- the worked example: a
    # function "done wrong" (copy-the-LIST-each-step + index-down-the-LIST) and the
    # tasteful MAPF rewrite compute exactly the same output.
    import io

    from pymdl.reader import Reader

    ip = new_interpreter()
    for o in read_all(
        "<DEFINE TRANS (X Y) (<+ 64 .X> <+ 64 .Y>)>"
        '<DEFINE PLOTBAD (X Y "AUX" (L <LENGTH .X>) LST)'
        "   <SET LST (29)>"
        "   <REPEAT ((N 1))"
        "       <SET LST (!.LST !<TRANS <.N .X> <.N .Y>>)>"
        "       <COND (<G? <SET N <+ .N 1>> .L> <RETURN>)>>"
        "   <REPEAT ((N 1) (L1 <LENGTH .LST>))"
        "       <PRINC <ASCII <.N .LST>>>"
        '       <COND (<G? <SET N <+ .N 1>> .L1> <RETURN "DONE">)>>>'
        "<DEFINE PLOTGOOD (X Y)"
        "   <PRINC <ASCII 29>>"
        "   <MAPF <> <FUNCTION (XE YE)"
        "              <MAPF <> <FUNCTION (TT) <PRINC <ASCII .TT>>> <TRANS .XE .YE>>>"
        "          .X .Y>"
        '   "DONE">'
    ):
        evaluate(ip, o)

    def cap(call):
        ip.out = io.StringIO()
        evaluate(ip, Reader(call, ip).read())
        return ip.out.getvalue()

    bad = cap("<PLOTBAD (1 2) (3 4)>")
    good = cap("<PLOTGOOD (1 2) (3 4)>")
    # both agree (the efficiency example's point).  <PRINC <ASCII 29>> is PRINC of a
    # control CHARACTER -> non-display -> caret-noted on the terminal (^], ch11.8);
    # a real plotter would use <IMAGE 29> for the raw graphics code.
    assert bad == good == "^]ACBD"  # ^] (GS=29), then TRANS chars


def test_ch18_machine_words_octal():
    # docs/mdl/18-machine-words-and-bits.md -- a WORD always prints in octal
    # # format; the *...* reader notation is octal input.
    _seq(
        [
            ("#WORD 0", "#WORD *000000000000*"),
            ("#WORD *2000*", "#WORD *000000002000*"),
            ("#WORD *525252525252*", "#WORD *525252525252*"),
            ("<CHTYPE 1024 WORD>", "#WORD *000000002000*"),
            ("5", "5"),  # plain FIX stays decimal
        ]
    )


def test_ch18_getbits_putbits_shift():
    # docs/mdl/18-machine-words-and-bits.md 18.3-18.6 -- GETBITS/PUTBITS/LSH/ROT
    # take PRIMTYPE WORD and return a WORD (octal).
    _seq(
        [
            ("<GETBITS #WORD *777777777777* <BITS 3>>", "#WORD *000000000007*"),
            ("<GETBITS *012345670123* <BITS 6 18>>", "#WORD *000000000045*"),
            ("<PUTBITS #WORD *777777777777* <BITS 6 3>>", "#WORD *777777777007*"),
            ("<PUTBITS #WORD *666777000111* <BITS 5 15> #WORD *123*>", "#WORD *666776300111*"),
            ("<PUTBITS #WORD *765432107654* <BITS 18>>", "#WORD *765432000000*"),
            ("<LSH 8 6>", "#WORD *000000001000*"),
            ("<LSH 8 -6>", "#WORD *000000000000*"),
            ("<ROT 8 6>", "#WORD *000000001000*"),
            ("<ROT 8 -6>", "#WORD *100000000000*"),
        ]
    )


def test_ch19_rsubr_analogs():
    # docs/mdl/19-compiled-programs.md -- pymdl has no PDP-10 machine code, so an
    # RSUBR's code slot holds an applicable host/interpreted routine.  The TYPE
    # family + constructors still work: RSUBR/RSUBR-ENTRY are APPLICABLE and apply
    # via their code slot; ENTRY-LOC returns the offset.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SETG MYCODE <FUNCTION (X) <* .X .X>>>")
    ev("<SETG SQ <RSUBR [,MYCODE SQ <>]>>")
    assert ev("<TYPE? ,SQ RSUBR>") == "RSUBR"  # matched type is truthy
    assert ev("<APPLICABLE? ,SQ>") == "T"
    assert ev("<SQ 7>") == "49"  # applied via the code slot
    ev("<SETG E <RSUBR-ENTRY [,SQ E <>] 5>>")
    assert ev("<ENTRY-LOC ,E>") == "5"
    assert ev("<E 8>") == "64"
    # FREEZE / RSUBR-LINK are faithful no-ops (no moving GC, direct dispatch);
    # RSUBR-LINK tracks state, initially T (appendix-5), and returns the prior
    assert ev("<FREEZE [1 2 3]>") == "[1 2 3]"
    assert ev("<RSUBR-LINK <>>") == "T"


def test_ch19_pcode_pure_code_analog():
    # docs/mdl/19-compiled-programs.md 19.4 -- PCODE builds a pure-code pointer
    # (TYPE PCODE, PRIMTYPE WORD).  Data-level analog: it records name+offset,
    # PRINTs the round-trippable %<PCODE "name" offset> form, and can sit in an
    # RSUBR's first slot (the §19.8 BINARY-file shape).  Not executable.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev('<TYPE <PCODE "PARSER" 40>>') == "PCODE"
    assert ev('<PRIMTYPE <PCODE "PARSER" 40>>') == "WORD"
    assert ev('<PCODE "PARSER" 40>') == '%<PCODE "PARSER" 40>'
    assert ev('%<PCODE "PARSER" 40>') == '%<PCODE "PARSER" 40>'  # round-trips
    assert (
        ev('<RSUBR [<PCODE "PARSER" 40> FOO <QUOTE #DECL ()>]>')
        == '#RSUBR [%<PCODE "PARSER" 40> FOO #DECL ()]'
    )


def test_ch19_embed_python():
    # pymdl extension (ch19 analog): new MDL source can embed Python, yielding a
    # genuine RSUBR.  Additive -- no authentic game file uses PYCODE/PYDEFINE.
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev('<SETG SQUARE <PYCODE "lambda interp, args: T.Fix(args[0].value ** 2)">>')
    assert ev("<TYPE ,SQUARE>") == "RSUBR"
    assert ev("<APPLICABLE? ,SQUARE>") == "T"
    assert ev("<SQUARE 7>") == "49"
    assert ev('<PYDEFINE CUBE (N) "return T.Fix(args[0].value ** 3)">') == "CUBE"
    assert ev("<CUBE 3>") == "27"
    # embedded RSUBRs work through MAPF/APPLY like any applicable
    ev('<PYDEFINE ADD1 (N) "return T.Fix(args[0].value + 1)">')
    assert ev("<MAPF ,LIST ,ADD1 (10 20 30)>") == "(11 21 31)"
    # can be refused for untrusted source
    ip.allow_pycode = False
    with pytest.raises(MDLError):
        ev('<PYCODE "lambda i, a: 1">')


def test_ch19_python_sidecar(tmp_path):
    # pymdl extension: a <path>.py sidecar is autodetected when its MDL file is
    # loaded (per-file analog of the pymac side-load).  Additive -- authentic
    # game files have no sidecar.
    from mdlload import _load_source_file, _new_core_interpreter

    mdl = tmp_path / "mygame.mud"
    mdl.write_text("<DEFINE GREET () <DOUBLE 21>>\n")
    (tmp_path / "mygame.mud.py").write_text(
        '@subr("DOUBLE")\n'
        "def double(interp, args):\n"
        "    return T.Fix(args[0].value * 2)\n"
        "\n"
        "def install(interp):\n"
        '    interp.gvals[("SIDECAR-RAN", None)] = T.Fix(1)\n'
    )
    ip = _new_core_interpreter()
    _load_source_file(ip, str(mdl))
    assert ("DOUBLE", None) in ip.gvals  # native SUBR installed
    assert ("SIDECAR-RAN", None) in ip.gvals  # install(interp) ran
    assert unparse(evaluate(ip, read("<GREET>"))) == "42"  # MDL calls the Python
    # disabled when allow_pycode is false
    ip2 = _new_core_interpreter()
    ip2.allow_pycode = False
    _load_source_file(ip2, str(mdl))
    assert ("DOUBLE", None) not in ip2.gvals


def test_ch18_bitwise_boolean():
    # docs/mdl/18-machine-words-and-bits.md 18.5 -- ANDB/ORB/XORB/EQVB return WORD;
    # the game CHTYPEs back to FIX (and nested bit ops accept PRIMTYPE WORD).
    _seq(
        [
            ("<ANDB #WORD *777* #WORD *70*>", "#WORD *000000000070*"),
            ("<ORB #WORD *700* #WORD *7*>", "#WORD *000000000707*"),
            ("<CHTYPE <ANDB 12 10> FIX>", "8"),  # nested WORD -> FIX boundary
            ("<CHTYPE <XORB <XORB 5 3> 6> FIX>", "0"),  # WORD feeds WORD feeds CHTYPE
        ]
    )


def test_ch12_locatives():
    # docs/mdl/12-locatives.md -- LLOC/GLOC/AT give locatives; IN reads,
    # SETLOC writes through them (direct replacement without re-copying).
    _seq(
        [
            ("<SET A 1>", "1"),
            ("<IN <LLOC A>>", "1"),
            ("<SET A (1 2 3)>", "(1 2 3)"),
            ("<SETLOC <AT .A 2> HI>", "HI"),
            (".A", "(1 HI 3)"),
            ("<SETG GV 5>", "5"),
            ("<IN <GLOC GV>>", "5"),
            ("<SETLOC <GLOC GV> 9>", "9"),
            (",GV", "9"),
            ("<LOCATIVE? <AT [10 20] 1>>", "T"),
            ("<LOCATIVE? 5>", "#FALSE ()"),
            ("<TYPE <AT [10 20] 1>>", "LOCV"),
        ]
    )


def test_ch12_locd_goes_illegal_after_frame_returns():
    # docs/mdl/12-locatives.md 12.1.1 -- a LOCD to an LVAL "breaks just like a
    # TUPLE": once its binding is unbound (the frame returned), LEGAL? is #FALSE
    # and IN/SETLOC error.  It stays illegal even if the ATOM is re-bound (the
    # locative is to *that* binding, not the stack slot).
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<DEFINE F (A) <LLOC A>>")
    ev("<SET L <F 5>>")
    assert ev("<LEGAL? .L>") == "#FALSE ()"  # binding popped -> illegal
    with pytest.raises(MDLError):
        ev("<IN .L>")
    ev("<F 6>")  # re-bind A at the same slot
    assert ev("<LEGAL? .L>") == "#FALSE ()"  # still the dead binding
    # while the binding is live, the locative is independent of re-binding (12.1.1)
    ev("<DEFINE K (X) <PROG ((LX <LLOC X>)) <PROG ((X 100)) <IN .LX>>>>")
    assert ev("<K 7>") == "7"  # the captured binding, not 100
    # a GLOC (global slot) does not go illegal
    ev("<SETG GG 1>")
    assert ev("<LEGAL? <GLOC GG>>") == "T"


def test_ch10_mapret_mapstop():
    # docs/mdl/10-looping.md 10.3 -- MAPRET contributes 0+ values per iteration
    # and continues; MAPSTOP adds its args then forces the finalizer.
    _seq(
        [
            (
                "<MAPF ,LIST <FUNCTION (X) <COND (<==? .X 2> <MAPRET>) (T .X)>> '(1 2 3)>",
                "(1 3)",
            ),  # 0 args = drop the element
            ("<MAPF ,LIST <FUNCTION (X) <MAPRET .X .X>> '(1 2)>", "(1 1 2 2)"),
            ("<MAPF ,LIST <FUNCTION (X) <COND (<G? .X 2> <MAPSTOP>) (T .X)>> '(1 2 3 4)>", "(1 2)"),
            (
                "<MAPF ,LIST <FUNCTION (X) <COND (<G? .X 2> <MAPSTOP .X>) (T .X)>> '(1 2 3 4)>",
                "(1 2 3)",
            ),  # MAPSTOP adds its arg
        ]
    )


def test_ch8_segment_direct_representation():
    ip = new_interpreter()
    evaluate(ip, read("<SET A '(1 2 3)>"))
    assert unparse(evaluate(ip, read("<==? .A (!.A)>"))) == "T"


def test_ch9_unbound_and_unassigned_are_different_errors():
    # 9.1 keeps the two states apart -- BOUND? "returns T if its argument is
    # currently bound via an argument LIST or has ever been SET", while
    # ASSIGNED? "will return #FALSE () if its argument is EITHER unassigned OR
    # unbound" -- and appendix 4 names UNASSIGNED-VARIABLE and UNBOUND-VARIABLE
    # separately.  An "AUX"/"OPTIONAL" variable with no default is BOUND and
    # UNASSIGNED, so reading it is the former, not the latter.  (MAPGEN's
    # PUSH-STRUCS reaches exactly that state when compiling.)
    ip = new_interpreter()

    def err(s):
        try:
            evaluate(ip, read(s))
        except Exception as e:
            return getattr(e, "era", (None,))[0]
        return None

    evaluate(ip, read('<DEFINE H ("AUX" X) .X>'))
    evaluate(ip, read('<DEFINE K ("OPTIONAL" Y) .Y>'))
    assert err("<H>") == "UNASSIGNED-VARIABLE"  # bound, no value
    assert err("<K>") == "UNASSIGNED-VARIABLE"
    assert err(".NEVER-BOUND-AT-ALL") == "UNBOUND-VARIABLE"
    # and the predicates still answer as the chapter says
    evaluate(ip, read('<DEFINE B2 ("AUX" X) (<BOUND? X> <ASSIGNED? X>)>'))
    assert unparse(evaluate(ip, read("<B2>"))) == "(T #FALSE ())"


def test_ch14_offset_pattern_check_honours_decl_check():
    # 14.8: an OFFSET's STRUCTURED argument "must match the Pattern contained
    # in the OFFSET, or an error will result" -- the chapter's own example.
    # That Pattern is a DECL, so DECL-CHECK governs it: "this entire complex
    # checking mechanism ... when DECL checking is off, none of these checks is
    # performed" (14.7.1).  The example still errors because "in an initial MDL
    # DECL checking is on".
    #
    # The era compiler needs the other half: it runs with checking OFF, and
    # CODGEN's AC-ARGS applies DATTYP (<OFFSET 1 DATUM>) to SUBRTY's raw
    # AC-assignment lists, saying so in its own #DECL ((W) <OR DATUM LIST>).
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SETG FOO <OFFSET 1 '<CHANNEL FIX>>>")
    # element 1 of a CHANNEL is its channel NUMBER (11.2.8), so the era answers
    # a FIX here -- MDL 55 (2026-08-16): <TYPE <FOO ,INCHAN>> = FIX, <FOO
    # ,INCHAN> = 2
    assert ev("<TYPE <FOO ,INCHAN>>") == "FIX"  # matches the Pattern
    with pytest.raises(MDLError):  # 14.8's own example
        ev("<FOO <ROOT>>")
    assert ev("<DECL-CHECK <>>") == "T"  # previous state
    assert ev("<TYPE <FOO <ROOT>>>") == "LIST"  # unchecked: a bucket
    assert ev("<DECL-CHECK T>") == "#FALSE ()"
    with pytest.raises(MDLError):
        ev("<FOO <ROOT>>")


def test_ch8_equal_exact_compares_the_type():
    # 8.2.2: <==? e1 e2> is T "only if e1 is the SAME OBJECT as e2", and "==?
    # and =? always return the same value for FIXes, FLOATs, ATOMs, etc." --
    # while =? wants "the same TYPE and structurally equal".  So a NEWTYPE of
    # PRIMTYPE WORD is not ==? to a bare FIX of the same value.
    #
    # The era witness is CUP's ADDIT, which walks each compiled instruction
    # replacing the frame's temporary markers:
    #     <COND (<==? <1 .X> .SC> <PUT .X 1 .NUM>)>
    # With a FIX matching an SCL of equal value, a literal 1 in an address
    # expression was rewritten as if it were the slot marker #SCL *1*, and the
    # instruction addressed a word one below its own -- the compiled <SET I <+
    # .I 1>> incremented the caller's VECTOR instead of I.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<NEWTYPE SCL WORD>")
    assert ev("<==? 1 <CHTYPE 1 SCL>>") == "#FALSE ()"
    assert ev("<=? 1 <CHTYPE 1 SCL>>") == "#FALSE ()"  # agrees with ==?
    assert ev("<==? <CHTYPE 1 SCL> <CHTYPE 1 SCL>>") == "T"  # same TYPE and value
    assert ev("<==? <CHTYPE 1 SCL> <CHTYPE 2 SCL>>") == "#FALSE ()"
    assert ev("<==? 1 <CHTYPE 1 WORD>>") == "#FALSE ()"
    # the chapter's own cases still hold
    assert ev("<==? 1 1>") == "T"
    assert ev("<==? 1 1.0>") == "#FALSE ()"
    assert ev("<==? !\\A 65>") == "#FALSE ()"
    assert ev('<==? <SET X "RANDOM STRING"> <TOP <REST .X 6>>>') == "T"
    assert ev('<==? .X "RANDOM STRING">') == "#FALSE ()"


def test_ch6_chtype_shares_the_data_part():
    # 6.3.4: CHTYPE "returns a new object that has TYPE type and the same 'data
    # part'".  Shared, not copied -- a PUT or PUTREST through the result is seen
    # through the original and vice versa.  (7.6.6 contrasts CHUTYPE, which
    # changes the object itself so ALL references see it; CHTYPE makes a new
    # reference over the same storage.)  MDLLIB's EXP-MAC depends on this: it
    # PUTRESTs through <CHTYPE <REST .ELE ...> LIST> to hang the remaining code
    # off a SPLICE's last cell, then splices .ELE in.  Copy, and every
    # instruction after that splice vanishes -- which is what silently truncated
    # the era compiler's output for any function with an argument.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<CHTYPE (+ 2 2) FORM>") == "<+ 2 2>"  # the chapter's example
    ev("<SET L (1 2 3)>")
    ev("<SET C <CHTYPE .L FORM>>")
    assert ev("<TYPE .L>") == "LIST"  # the original keeps its TYPE
    assert ev("<TYPE .C>") == "FORM"
    ev("<PUT .C 1 99>")  # PUT through the new header
    assert ev(".L") == "(99 2 3)"
    ev("<PUTREST <REST .C 2> (77)>")  # ... and PUTREST, deep
    assert ev(".L") == "(99 2 3 77)"
    assert ev("<LENGTH .L>") == "4"
    ev("<SET M (5 6)>")  # and the other direction
    ev("<SET D <CHTYPE .M FORM>>")
    ev("<PUTREST <REST .M> (7)>")
    assert ev(".D") == "<5 6 7>"
    # EXP-MAC's exact shape: PUTREST through a CHTYPEd SPLICE cell
    ev("<SET S <CHTYPE (7) SPLICE>>")
    ev("<PUTREST <CHTYPE .S LIST> (8 9)>")
    assert ev(".S") == "#SPLICE (7 8 9)"
    # 22.2.1 FREEZE still COPIES -- it is the operation that does not share
    ev("<SET F [1 2]>")
    assert ev("<==? <FREEZE .F> .F>") == "#FALSE ()"


def test_ch7_segment_abbreviations_are_chtypes_not_wrappers():
    # 7.7.1: "The pointed brackets can be implicit, as in the period and comma
    # notation for LVAL and GVAL" -- !.FOO IS !<LVAL FOO>, so the SEGMENT has
    # the FORM's two elements.  Wrapping the FORM instead gave length 1 and put
    # a FORM where <1 .SEG> should be an ATOM, which is what made MDLLIB's CASE
    # miss its <==? <1 .EXPR> QUOTE> branch on a quoted segment clause.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<TYPE <1 '(!.L)>>") == "SEGMENT"
    assert ev("<PRIMTYPE <1 '(!.L)>>") == "LIST"
    assert ev("<LENGTH <1 '(!.L)>>") == "2"
    assert ev("<1 <1 '(!.L)>>") == "LVAL"
    assert ev("<2 <1 '(!.L)>>") == "L"
    assert ev("<LENGTH <1 '(!,G)>>") == "2"
    assert ev("<1 <1 '(!,G)>>") == "GVAL"
    assert ev("<1 <1 '(!'(1 2 3))>>") == "QUOTE"  # !'X is !<QUOTE X>
    assert ev("<2 <1 '(!'(1 2 3))>>") == "(1 2 3)"
    assert ev("<LENGTH <1 '(!<FOO 1 2>)>>") == "3"  # the explicit form, unchanged
    # and PRINT gives the abbreviation back (7.7.1/15.4), not the long form
    assert ev("'(!.A)") == "(!.A)"
    assert ev("'(1 2 !.ARF)") == "(1 2 !.ARF)"
    # 7.7.3's own examples still evaluate as printed there
    ev("<SET ZOP '![2 3 4]>")
    ev("<SET ARF (B 3 4)>")
    assert ev("(.ARF !.ZOP)") == "((B 3 4) 2 3 4)"
    assert ev("![!.ZOP !<REST .ARF>!]") == "![2 3 4 3 4!]"
    ev("<SET A '(1 2)>")
    assert ev("<+ !.A 5>") == "8"


def test_ch15_default_is_a_root_atom():
    # 15.3: "It is possible to force READ to use a different element of the LIST
    # of OBLISTs for new insertions.  If the ATOM DEFAULT is in that LIST, the
    # OBLIST following that ATOM will be used."  DEFAULT names itself in an
    # OBLIST path, so it is a keyword of the reader and lives in ROOT -- one
    # atom for every package that writes it bare (CODING's ASSEMBLE1 binds such
    # a path; MDLLIB's CASE marks its default clause with it).
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<==? <OBLIST? DEFAULT> <ROOT>>") == "T"
    assert ev("DEFAULT") == "DEFAULT"  # no trailer: it is in ROOT
    # and the marker still works: a new ATOM lands in the OBLIST *after* DEFAULT,
    # not in the first one.  Build the path and inspect from outside, since
    # rebinding .OBLIST also changes how a probe's own atoms would read.
    import pymdl.types as _T
    from pymdl.subrs.oblist import get_oblist

    first, after = get_oblist(ip, "FIRST-OB"), get_oblist(ip, "AFTER-OB")
    saved = ip.lvals["OBLIST"][-1]
    ip.set_lval("OBLIST", _T.List([first, _T.Atom("DEFAULT"), after, get_oblist(ip, "ROOT")]))
    from pymdl.reader import Reader as _Rdr

    _Rdr("BRAND-NEW-ATOM", ip).read()
    ip.set_lval("OBLIST", saved)
    assert "BRAND-NEW-ATOM" in after.table
    assert "BRAND-NEW-ATOM" not in first.table


def test_ch15_oblists_and_atoms():
    # docs/mdl/15-lexical-blocking.md -- MOBLIST/OBLIST?/ATOM/LOOKUP/INSERT/REMOVE/
    # PNAME and the .OBLIST reader path, checked against the chapter's semantics.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # 15.2.2 MOBLIST: make-or-find, associate with the atom (<GET atom OBLIST>)
    assert ev("<TYPE <MOBLIST INCO 1>>") == "OBLIST"
    assert ev("<==? <GET INCO OBLIST> <MOBLIST INCO 1>>") == "T"  # find-or-create
    # 15.7.3/6/3 LOOKUP / INSERT / LOOKUP: interned, so same ATOM each time
    assert ev('<LOOKUP "FOO" <MOBLIST INCO 1>>') == "#FALSE ()"
    assert ev('<TYPE <INSERT "FOO" <MOBLIST INCO 1>>>') == "ATOM"
    assert ev('<==? <LOOKUP "FOO" <MOBLIST INCO 1>> <LOOKUP "FOO" <MOBLIST INCO 1>>>') == "T"
    # 15.2.3 OBLIST?: the home OBLIST of an interned atom, #FALSE for an uninterned
    assert ev('<TYPE <OBLIST? <LOOKUP "FOO" <MOBLIST INCO 1>>>>') == "OBLIST"
    # 15.7.4 ATOM: uninterned -> prints with !-#FALSE (), distinct from all others
    assert ev('<ATOM "BAR">') == "BAR!-#FALSE ()"
    assert ev('<OBLIST? <ATOM "BAR">>') == "#FALSE ()"
    assert ev('<==? <ATOM "BAZ"> <ATOM "BAZ">>') == "#FALSE ()"
    # 15.7.5 REMOVE: takes it out of the oblist; LOOKUP then fails
    assert ev('<TYPE <REMOVE "FOO" <MOBLIST INCO 1>>>') == "ATOM"
    assert ev('<LOOKUP "FOO" <MOBLIST INCO 1>>') == "#FALSE ()"
    # 15.7.7 PNAME: the print-name STRING
    assert ev('<PNAME <INSERT "QUUX" <MOBLIST INCO 1>>>') == '"QUUX"'
    # 15.4 the reader path is the LVAL of OBLIST (default (INITIAL ROOT))
    assert ev("<TYPE <1 .OBLIST>>") == "OBLIST"
    # 4, not 2: the boot loads PP and EDIT as the 55's own image has them, so
    # the path is (INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE) -- MDL 55
    # (2026-08-16) answers <LENGTH .OBLIST> 4 with bucket counts (151 317 19 19)
    assert ev("<LENGTH .OBLIST>") == "4"
    # 15.2 an OBLIST is PRIMTYPE UVECTOR of buckets (LISTs of ATOMs); it PRINTs as
    # such, not as a bare #OBLIST -- the atoms appear, with their !-OBLIST trailers
    ev("<SETG OB <MOBLIST PRTOB 13>>")
    ev('<INSERT "AA" ,OB>')
    ev('<INSERT "BB" ,OB>')
    out = ev(",OB")
    assert out.startswith("#OBLIST ![") and out.endswith("!]")
    assert "AA!-PRTOB" in out and "BB!-PRTOB" in out


def test_ch15_block_reader_interning():
    # docs/mdl/15-lexical-blocking.md 15.4-15.5 -- a bare PNAME read while a
    # <BLOCK> is in effect resolves along the path, and a never-seen PNAME is
    # interned into the path's FIRST oblist (read and eval interleave during load).
    from mdlload import read_resilient

    ip = new_interpreter()
    src = """
    <MOBLIST FOO 1>
    <SETG KNOWN 5>
    <BLOCK (<GET FOO OBLIST> <GET INITIAL OBLIST> <ROOT>)>
    <SETG LST [KNOWN BRANDNEW]>
    <ENDBLOCK>
    """
    for kind, val in read_resilient(src, ip):
        if kind == "form":
            evaluate(ip, val)
    foo = ip.oblists["FOO"]
    assert "BRANDNEW" in foo.table  # never seen -> interned into first oblist
    assert "KNOWN" not in foo.table  # already in INITIAL -> resolves there
    assert "UVECTOR" not in foo.table  # a builtin resolves via ROOT
    # the path was restored after <ENDBLOCK> (4 at boot: PP and EDIT are on it)
    assert unparse(evaluate(ip, read("<LENGTH .OBLIST>"))) == "4"


def _error_run(form, lines):
    """Run FORM with interactive error levels on, feeding LINES to the LISTEN
    loop; return (result, transcript)."""
    import io

    ip = new_interpreter()
    ip.interactive_errors = True
    ip.out = io.StringIO()
    ip.input_lines = list(lines)
    return unparse(evaluate(ip, read(form))), ip.out.getvalue()


def test_ch16_error_and_listen_levels():
    # docs/mdl/16-errors-frames-etc.md -- ERROR enters a resumable LISTEN level
    # (16.2); ERRET returns a value from it so the erroring application returns
    # that value (16.4); LISTEN is a REPL (16.1); ERRET defaults to innermost.
    got, log = _error_run('<+ <ERROR "ARG-WRONG-TYPE"> 10>', ["<ERRET 5>"])
    assert got == "15"  # the + returns ERRET's 5
    assert "*ERROR*" in log and "LISTENING-AT-LEVEL 2 PROCESS 1" in log
    got, _ = _error_run("<LISTEN>", ["<+ 1 2>", "<ERRET 99>"])
    assert got == "99"  # LISTEN evals, then ERRET out
    got, _ = _error_run('<* 2 <ERROR "X">>', ["<ERRET 7>"])
    assert got == "14"  # ERRET v -> innermost level


def test_ch16_listen_history_and_last_out():
    # docs/mdl/16-errors-frames-etc.md 16.1 -- the LISTEN loop keeps recent inputs
    # in .L-INS and outputs in .L-OUTS (most recent first, fixed length), and
    # always SETs LAST-OUT to the last value EVAL returned.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET L-INS (A B C)>")  # user picks how much to keep
    ev("<SET L-OUTS (X Y Z)>")
    ip.input_lines = ["<SET FOO 69>", "<+ 1 2>", "<ERRET DONE>"]
    assert ev("<LISTEN>") == "DONE"
    assert ev(".LAST-OUT") == "3"  # last EVAL before ERRET
    # most-recent-first, length preserved (oldest fell off)
    assert ev(".L-INS") == "(<ERRET DONE> <+ 1 2> <SET FOO 69>)"
    assert ev(".L-OUTS") == "(3 69 X)"


def test_ch16_listen_applies_rep_override():
    # 16.1 -- LISTEN runs its loop via <APPLY <VALUE REP>>, so binding REP to an
    # applicable value replaces the loop.
    import io

    ip = new_interpreter()
    ip.out = io.StringIO()
    ip.input_lines = []
    evaluate(ip, read("<SETG REP <FUNCTION () REPLACED>>"))
    assert unparse(evaluate(ip, read("<LISTEN>"))) == "REPLACED"


def test_ch16_retry_reruns_the_level():
    # docs/mdl/16-errors-frames-etc.md 16.5 -- RETRY re-runs the level
    import io

    ip = new_interpreter()
    ip.interactive_errors = True
    ip.out = io.StringIO()
    evaluate(ip, read("<SETG C 0>"))
    ip.input_lines = [
        "<SETG C <+ ,C 1>>",
        "<COND (<L? ,C 2> <RETRY>) (<ERRET ,C>)>",
        "<SETG C <+ ,C 1>>",
        "<COND (<L? ,C 2> <RETRY>) (<ERRET ,C>)>",
    ]
    assert unparse(evaluate(ip, read("<LISTEN>"))) == "2"


def test_ch16_error_default_raises():
    # without interp.interactive_errors, ERROR raises (batch behavior the game
    # and loaders rely on) rather than entering an interactive level.
    from pymdl.env import MDLError

    ip = new_interpreter()
    with pytest.raises(MDLError):
        evaluate(ip, read('<ERROR "boom">'))


@pytest.mark.no_pycompile
# a frame-aware LLOC reaches another invocation's LOCALS.  A compiled
# function's locals are Python locals, not entries on the binding stack.
def test_frame_aware_lloc_and_locative_equality():
    # ch12/ch16: <LLOC atom frame> gives the binding visible AT that frame; two
    # locatives to the same cell are ==? (used by FRLVAL to detect changes).
    import io

    ip = new_interpreter()
    ip.out = io.StringIO()
    # nested bindings of X, inspected AT each frame via explicit ACTIVATIONs.
    # (The old form used <FRAME>/<FRAME <FRAME>> as "my frame"/"caller" -- but
    # the era's no-argument <FRAME> is the REP's LISTEN level, not the current
    # call (manual 16.3.3; MDL 55 oracle 2026-08-12), where X is unbound.)
    evaluate(ip, read("<DEFINE OUTER OA (X) <INNER <* .X 10> .OA>>"))
    evaluate(
        ip,
        read(
            "<DEFINE INNER IA (X UP) "
            "  <LIST <IN <LLOC X .IA>>"  # X here (innermost)
            "        <IN <LLOC X .UP>>"  # X at the caller
            "        <==? <LLOC X .IA> <LLOC X .IA>>>>"
        ),
    )
    res = unparse(evaluate(ip, read("<OUTER 4>")))  # X: OUTER=4, INNER=40
    assert res == "(40 4 T)"  # innermost X=40, caller X=4, same-cell locatives ==?


@pytest.mark.no_pycompile
# the frame CHAIN is what this reads, and a compiled function contributes one
# opaque frame named for itself where the interpreter shows EVAL per form.
def test_ch16_frame_over_error_levels():
    # docs/mdl/16-errors-frames-etc.md 16.3.3/16.3.4 -- inside an ERROR's LISTEN
    # loop, <FRAME> is the ERROR level (== .LERR), <FUNCT <FRAME>> is ERROR, and
    # <FRAME <FRAME>> is the frame that called ERROR: the EVAL of the calling
    # form (a FUNCTION application has no frame of its own on the 55 --
    # ERROR [FOO] / EVAL [<ERROR FOO>] / EVAL [<F 1>], witnessed 2026-08-15).
    import io

    ip = new_interpreter()
    ip.interactive_errors = True
    ip.out = io.StringIO()
    evaluate(ip, read('<DEFINE F (A) <ERROR "OOPS" A>>'))
    ip.input_lines = [
        "<FUNCT <FRAME>>",
        "<FUNCT <FRAME <FRAME>>>",
        "<ARGS <FRAME <FRAME>>>",
        "<ARGS <FRAME <FRAME <FRAME>>>>",
        r"<==? <FRAME> .LERR\ !-INTERRUPTS>",
        "<ERRET 0>",
    ]
    evaluate(ip, read("<F 42>"))
    out = ip.out.getvalue().splitlines()
    res = out[out.index("LISTENING-AT-LEVEL 2 PROCESS 1") + 1 :]
    assert res[0] == "ERROR"  # <FUNCT <FRAME>>
    assert res[1] == "EVAL"  # <FUNCT <FRAME <FRAME>>> = the EVAL of <ERROR ...>
    assert res[2] == '[<ERROR "OOPS" A>]'  # its ARGS: the form
    assert res[3] == "[<F 42>]"  # one deeper: the EVAL of the call
    assert res[4] == "T"  # <FRAME> is .LERR


def test_ch16_lerr_interrupts_atom():
    # docs/mdl/16-errors-frames-etc.md 16.3.3 -- the level's FRAME is bound to
    # `LERR\ !-INTERRUPTS` ("last error"), and the atom's NAME ENDS IN A SPACE:
    # that is what the manual's `\ ` escapes, here and in appendix 2, where it
    # is the default argument of both ERRET and FRAME.
    #
    # MDL 55 itself, asked at a terminal (tools/mdl55_errhandler.py):
    #     <TYPE .LERR\ !-INTERRUPTS>  ->  FRAME
    #     <TYPE .LERR!-INTERRUPTS>    ->  *ERROR* UNBOUND-VARIABLE
    #     <TYPE .LERR>                ->  *ERROR* UNBOUND-VARIABLE
    #     <TYPE .LERR\ >              ->  *ERROR* UNBOUND-VARIABLE
    # This test asserted the SPACELESS name and passed, because pymdl bound the
    # spaceless one -- both wrong in the same direction, which is how a test
    # can hold a defect still.  Era code written to the manual could not reach
    # its own error frame.
    import io

    ip = new_interpreter()
    ip.interactive_errors = True
    ip.out = io.StringIO()
    ip.input_lines = [
        r"<==? .LERR\ !-INTERRUPTS <FRAME>>",
        r"<FUNCT .LERR\ !-INTERRUPTS>",
        r"<TYPE <OBLIST? LERR\ !-INTERRUPTS>>",
        "<ERRET 0>",
    ]
    evaluate(ip, read('<ERROR "X">'))
    res = ip.out.getvalue().splitlines()
    res = res[res.index("LISTENING-AT-LEVEL 2 PROCESS 1") + 1 :]
    assert res[0] == "T"  # .LERR\ !-INTERRUPTS is the current error FRAME
    assert res[1] == "ERROR"  # ...whose FUNCT is ERROR
    assert res[2] == "OBLIST"  # the atom is interned in the INTERRUPTS oblist


def test_ch16_lerr_spaceless_name_is_unbound():
    # The other half of the pair above: the names that are NOT the atom.  MDL 55
    # answers UNBOUND-VARIABLE for `.LERR` -- pymdl bound exactly that one until
    # 2026-08-30, so a program could read a frame the era would refuse.
    #
    # `.LERR\ ` (the right name on the DEFAULT oblist) is a known residual: the
    # era keys LVALs by atom IDENTITY and leaves it unbound, while pymdl keys by
    # NAME and resolves it.  Asserting the era's answer here would fail for a
    # reason that has nothing to do with this fix, so it is documented, not
    # tested -- see the RESIDUAL note in subrs/errctl.py.
    import io

    from pymdl.env import MDLError

    ip = new_interpreter()
    ip.out = io.StringIO()
    try:
        evaluate(ip, read("<TYPE .LERR>"))
        raise AssertionError("expected .LERR to be unbound")
    except MDLError as e:
        assert "UNBOUND" in str(e).upper() or "UNASSIGNED" in str(e).upper()


def test_ch7_iform_and_grow():
    # docs/mdl/07-structured-objects.md 7.5.5 (IFORM) and 7.6.3.1 (GROW)
    ip = new_interpreter()

    def run(s):
        r = None
        from pymdl import read_all

        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run("<IFORM 3 0>") == "<0 0 0>"
    assert run("<SET N 0> <IFORM 3 '<SET N <+ .N 1>>>") == "<1 2 3>"  # eval per elt
    # GROW: a count to ADD rounds UP to a multiple of 32 (VECTOR) / 64 (UVECTOR);
    # returns the whole TOPped object; vu keeps its original elements (7.6.3.1).
    assert run("<SET A ![1!]> <LENGTH <GROW .A 0 1>>") == "65"  # 1 + 64 (UVECTOR)
    assert run(".A") == "![1!]"  # the view is unchanged
    assert run("<SET D [9]> <LENGTH <GROW .D 1 2>>") == "65"  # 32 + 1 + 32 (VECTOR)
    assert run(".D") == "[9]" and run("<LENGTH .D>") == "1"
    # a negative count is rounded up like any other ("-1 produces 0"): the
    # 55 leaves <GROW [1 2 3] -1 0> as [1 2 3]; only a whole -X removes
    assert run("<SET C ![1 2 3 4!]> <GROW .C -1 -1>") == "![1 2 3 4!]"


def test_ch9_ituple_and_closure():
    # docs/mdl/09-functions.md 9.2.2 (ITUPLE) and 9.11 (CLOSURE)
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    # 9.2.1: a TUPLE lives on the tuple stack and its words are REUSED by
    # later frames once its own frame returns -- a dangling TUPLE first shows
    # its old words (untouched stack), then whatever the next frame put there
    # (the era's reused-stack shape; MDL 55 oracle, 2026-08-12).  PRIN1 of the
    # dead one refuses ILLEGAL-ARGUMENT-BLOCK; LEGAL? answers #FALSE.
    assert run('<PROG () <SET DT <<FUNCTION ("TUPLE" T) .T> 1 2 3>> "SET">') == '"SET"'
    assert run("<1 .DT>") == "1"  # dead, stack not yet reused
    assert run("<LEGAL? .DT>") == "#FALSE ()"
    assert run('<PROG () <<FUNCTION ("TUPLE" T2) <1 .T2>> 7 8 9> "RE">') == '"RE"'
    assert run("<1 .DT>") == "7"  # the reused stack words
    assert run("<3 .DT>") == "9"
    try:
        run(".DT")
        assert False, "PRIN1 of a dead TUPLE must refuse"
    except Exception as e:
        assert "ILLEGAL-ARGUMENT-BLOCK" in str(e)
    # 9.2.2: TUPLE/ITUPLE "can be used only at top level in an OPTIONAL list
    # or AUX list" -- the SUBRs themselves are the era's dummies
    # (eval.mcr111:1294).  The ATOM is NOT-IN-ARG-LIST: the 55 banners
    # <TUPLE 1> and <ITUPLE 1> that way (2026-08-16).  The 2026-08-12 row
    # here said NOT-IN-AUX-LIST, which is the assembly's LABEL rather than
    # the error the listener prints.
    assert run('<<FUNCTION ("AUX" (T <ITUPLE 3 5>)) <TYPE .T>>>') == "TUPLE"
    assert run('<<FUNCTION ("AUX" (T <ITUPLE 3 5>)) <LENGTH .T>>>') == "3"
    assert run('<<FUNCTION ("AUX" (T <ITUPLE 3 5>)) <1 .T>>>') == "5"
    # the manual's own OPTIONAL example shape, and segment splicing
    assert (
        run('<<FUNCTION ("OPTIONAL" (A <ITUPLE 2 7>) "AUX" (B <TUPLE !.A 1>)) <LENGTH .B>>>') == "3"
    )
    for bad in (
        "<TUPLE 1 2 3>",
        "<ITUPLE 3 5>",
        # 9.2.2: not at top level of the initialiser -> invalid
        '<<FUNCTION ("AUX" (C <REST <TUPLE 1 2>>)) .C>>',
    ):
        try:
            run(bad)
            assert False, bad
        except Exception as e:
            assert "NOT-IN-ARG-LIST" in str(e), bad
    # a CLOSURE rebinds captured ATOMs to their captured VALUEs, then applies fn;
    # state persists by mutating a captured structure (ch9.11 use case).
    assert run("<TYPE <CLOSURE <FUNCTION () 1>>>") == "CLOSURE"
    assert (
        run("""
        <DEFINE MKGEN () <SET S (0)>
           <CLOSURE <FUNCTION () <PUT .S 1 <+ <1 .S> 1>> <1 .S>> S>>
        <SET G <MKGEN>> (<G> <G> <G>)""")
        == "(1 2 3)"
    )
    # 9.10: a CLOSURE is also applicable via APPLY, not only as a FORM head
    assert run("<SET V 10> <SET C <CLOSURE <FUNCTION () .V> V>> <SET V 99> <APPLY .C>") == "10"


def test_ch9_arglist_aliases_and_bound():
    # 9.1/9.8: "OPT"=="OPTIONAL" and "ACT"=="NAME" aliases; BOUND? is weaker than
    # ASSIGNED? -- an unsupplied OPTIONAL atom (stands alone) is bound but unassigned.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run('<DEFINE OA (X "OPT" (N 1)) .N> <OA 5>') == "1"
    assert run("<OA 5 9>") == "9"
    assert run('<DEFINE AC (X "ACT" NM) <COND (<EMPTY? ()> <RETURN 7 .NM>)> 0> <AC 1>') == "7"
    assert run('<DEFINE BT (A "OPTIONAL" B) (<BOUND? B> <ASSIGNED? B>)> <BT 1>') == "(T #FALSE ())"
    assert run("<BT 1 2>") == "(T T)"
    assert run("<DEFINE Z (A) <BOUND? NEVERSEEN>> <Z 1>") == "#FALSE ()"


def test_ch9_call_binds_invoking_form():
    # 9.6: "CALL" binds its atom to the actual invoking FORM (not the activation),
    # so the function can inspect/rewrite its own call (ZILCH's SYNONYM idiom).
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run('<DEFINE F ("CALL" C) <TYPE .C>> <F A B>') == "FORM"
    assert run('<DEFINE G ("CALL" C) .C> <G A B>') == "<G A B>"
    assert run('<DEFINE H ("CALL" C) <1 .C>> <H A B>') == "H"
    # <PUT .FORM 1 head> rewrites the head and returns the FORM (SYNONYM)
    assert run('<DEFINE SYN ("CALL" FOO) <PUT .FOO 1 OSYN>> <SYN W1 W2>') == "<OSYN W1 W2>"


def test_ch10_go_tag_stackform():
    # docs/mdl/10-looping.md 10.4 (GO/TAG) and 10.3.5 (STACKFORM)
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    # GO to a label loops the PROG: sum 1..5
    assert (
        run(
            "<PROG ((I 0)(SUM 0)) TOP <SET I <+ .I 1>> <SET SUM <+ .SUM .I>> "
            "<COND (<L? .I 5> <GO TOP>)> .SUM>"
        )
        == "15"
    )
    # STACKFORM (archaic) == MAPF function <gen until pred false>
    assert run("<SET I 0> <STACKFORM ,LIST <SET I <+ .I 1>> <L? .I 4>>") == "(1 2 3 4)"
    # GO with a TAG jumps back into a PROG from a nested function
    assert (
        run("""
        <DEFINE OUTER () <PROG (R (N 0)) <SET R <TAG BACK>>
           BACK <SET N <+ .N 1>> <COND (<L? .N 3> <INNER .R>)> .N>>
        <DEFINE INNER (TG) <GO .TG>>
        <OUTER>""")
        == "3"
    )
    # a TAG is illegal once its PROG has returned (LEGAL?)
    assert run("<DEFINE GT () <PROG () HERE <TAG HERE>>> <LEGAL? <GT>>") == "#FALSE ()"


def test_ch14_special_declarations():
    # docs/mdl/14-data-type-declarations.md 14.7.2 -- SPECIAL-CHECK (initially
    # off), SPECIAL-MODE (initially UNSPECIAL), UNSPECIAL.  These are compiler
    # declarations with no run-time effect in the interpreter.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run("<SPECIAL-CHECK T>") == "#FALSE ()"  # was off; returns previous
    assert run("<SPECIAL-CHECK <>>") == "T"  # was on; returns previous
    assert run("<SPECIAL-MODE>") == "UNSPECIAL"  # initial default
    assert run("<SPECIAL-MODE SPECIAL>") == "UNSPECIAL" and run("<SPECIAL-MODE>") == "SPECIAL"
    assert run("<UNSPECIAL FOO>") == "FOO"


def test_ch14_offset_checks_structure_pattern():
    # docs/mdl/14-data-type-declarations.md 14.8 -- applying an OFFSET requires the
    # STRUCTURED argument to match the OFFSET's Pattern, else ARG-WRONG-TYPE.
    import pytest

    ip = new_interpreter()
    ev = lambda s: unparse(evaluate(ip, read(s)))

    def err(s):
        with pytest.raises(MDLError) as e:
            evaluate(ip, read(s))
        return e.value.message

    evaluate(ip, read("<SETG F <OFFSET 1 '<VECTOR FIX>>>"))
    assert ev("<F [3 4]>") == "3"  # matches <VECTOR FIX>
    assert err("<F (A B)>") == "ARG-WRONG-TYPE"  # a LIST, not a VECTOR
    assert err("<F [A B]>") == "ARG-WRONG-TYPE"  # VECTOR, but of ATOMs not FIX
    # a NEWSTRUC field OFFSET carries its NEWTYPE as the Pattern: it applies to that
    # structure but errors on a foreign primtype.
    evaluate(ip, read("<NEWSTRUC PT VECTOR PX FIX PY FIX>"))
    evaluate(ip, read("<SETG P <CHTYPE [3 4] PT>>"))
    assert ev("<PX ,P>") == "3"
    assert err("<PX (1 2)>") == "ARG-WRONG-TYPE"  # LIST is not a PT


def test_ch16_overflow_toggle():
    # docs/mdl/16-errors-frames-etc.md 16.9 -- OVERFLOW toggles over/underflow
    # errors (initially enabled) and returns the previous (or current) state.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run("<OVERFLOW <>>") == "T"  # was enabled; returns previous
    assert run("<OVERFLOW>") == "#FALSE ()"  # current state (now disabled)
    assert run("<OVERFLOW T>") == "#FALSE ()"  # was disabled; returns previous


def test_ch11_channels_and_chars(tmp_path):
    # docs/mdl/11-input-output.md -- file channels: OPEN/READCHR/NEXTCHR/READB/
    # LOAD/RESET/FILE-EXISTS?/CHANLIST/OPEN-NR (the TTY path is line-buffered).
    (tmp_path / "data.txt").write_text("<SETG GX 42> <+ ,GX 1>")
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev('<FILE-EXISTS? "DATA" "TXT">') == "T"
    assert ev('<FILE-EXISTS? "NOPE" "X">') == '#FALSE ("FILE NOT FOUND" 0)'
    ev('<SET C <OPEN "READ" "DATA" "TXT">>')
    # CHANLIST leads with .INCHAN/.OUTCHAN (11.2.6), then the file channel
    assert ev("<LENGTH <CHANLIST>>") == "3"
    assert ev("<==? <3 <CHANLIST>> .C>") == "T"
    assert ev("<NEXTCHR .C>") == "!\\<"  # peek, no consume
    assert ev("<READCHR .C>") == "!\\<"  # consume the <
    assert ev("<NEXTCHR .C>") == "!\\S"  # next char now
    ev("<RESET .C>")
    assert ev("<NEXTCHR .C>") == "!\\<"  # rewound
    assert ev("<LOAD .C>") == '"DONE"' and ev(",GX") == "42"
    ev("<CLOSE .C>")
    assert ev("<LENGTH <CHANLIST>>") == "2"
    # READB fills a uvector with byte codes ('<' == 60)
    ev('<SET C2 <OPEN-NR "READ" "DATA" "TXT">>')
    ev("<SET U <IUVECTOR 4 0>>")
    # buffer FIRST (11.4.1.1, and every era caller: newlf.mud <READB ,RCL
    # .CH>).  MDL 55 (2026-08-16) rejects the reverse: <READB .C .U> is
    # FIRST-ARG-WRONG-TYPE READB there, as <PRINTB .C .U> is for PRINTB.
    assert ev("<READB .U .C2>") == "4" and ev("<1 .U>") == "60"


def test_ch11_filesystem_and_dump(tmp_path):
    # docs/mdl/11-io.md -- RENAME (11.7.9), FILECOPY (11.7.6), GC-DUMP/GC-READ
    # (11.5), file-backed SAVE/RESTORE (11.6), INT channels (11.9).
    (tmp_path / "src.txt").write_text("copyme")
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # RENAME: rename then delete
    assert ev('<RENAME "SRC" "TXT" TO "DST" "TXT">') == "T"
    assert ev('<FILE-EXISTS? "DST" "TXT">') == "T"
    assert (
        ev('<RENAME "DST" "TXT">') == "T"
        and ev('<FILE-EXISTS? "DST" "TXT">') == '#FALSE ("FILE NOT FOUND" 0)'
    )
    # GC-DUMP / GC-READ round-trip
    ev('<SET D <OPEN "PRINT" "D" "GC">>')
    ev("<GC-DUMP (1 2 3) .D>")
    ev('<GC-DUMP "hi" .D>')
    ev("<CLOSE .D>")
    ev('<SET R <OPEN "READ" "D" "GC">>')
    assert ev("<GC-READ .R>") == "(1 2 3)" and ev("<GC-READ .R>") == '"hi"'
    # file-backed SAVE / RESTORE -- RESTORE replaces the entire state (11.6),
    # including the RANDOM generator position (3.5), so the sequence resumes.
    assert ev("<SETG SC 100>") == "100" and ev('<SAVE "G">') == '"SAVED"'
    after_save = [ev("<RANDOM>") for _ in range(3)]
    ev("<SETG SC 0>")
    ev("<RANDOM>")
    ev("<RANDOM>")  # mutate + advance RANDOM
    # RESTORE never returns (11.6.2): the running program is the discarded
    # world's, so nothing after it runs; the transfer unwinds to the driver,
    # which completes with "RESTORED" -- the saved <SAVE> returning again
    import pytest

    from pymdl.env import RestoreTransfer

    with pytest.raises(RestoreTransfer):
        ev('<PROG () <RESTORE "G"> <SETG NEVER T>>')
    assert ev("<GASSIGNED? NEVER>") == "#FALSE ()"
    assert ev(",SC") == "100"  # the restored world
    assert [ev("<RANDOM>") for _ in range(3)] == after_save  # RANDOM resumed
    # through a top-level driver the transfer's value is "RESTORED"
    import pymdl as _pymdl

    ev("<SETG SC 0>")
    assert unparse(_pymdl.evaluate_str('<RESTORE "G">', ip)) == '"RESTORED"'
    assert ev(",SC") == "100"
    # a missing SAVE file is the one way RESTORE returns: an error (11.6.2)
    with pytest.raises(Exception):
        ev('<RESTORE "NOSUCH">')


def test_ch11_display_mode_caret_notation():
    # ch11.8 / 11.4.2.3: terminal output in non-display mode shows ASCII control
    # chars as ^X (PRINC of a CHARACTER, PRIN1/PRINT); display mode (PRINC of a
    # STRING), PRINTSTRING and IMAGE stay raw.  unparse/serialization stay raw too,
    # so PRIN1-to-file and round-trip are unchanged.
    import io

    from pymdl import unparse

    ip = new_interpreter()

    def out(s):
        b = io.StringIO()
        ip.out = b
        evaluate(ip, read(s))
        return b.getvalue()

    assert out("<PRINC <ASCII 1>>") == "^A"  # ctrl CHARACTER -> caret
    assert out("<PRIN1 <ASCII 1>>") == "!\\^A"
    assert out("<PRINC <ASCII 27>>") == "^["  # ESC -> ^[
    assert out("<PRINC <ASCII 9>>") == "\t"  # TAB excepted -> raw
    assert out('<PRINC <STRING <ASCII 1> "x">>') == "\x01x"  # PRINC STRING: display/raw
    assert out('<PRINTSTRING <STRING <ASCII 1> "x">>') == "\x01x"
    assert out("<IMAGE 1>") == "\x01"  # IMAGE: raw
    # serialization stays raw -> round-trips (unlike caret, which can't be re-read)
    assert unparse(read("!\\" + chr(27))) == "!\\" + chr(27)


def test_ch11_sty_pseudo_terminal_readchr_minus1():
    # ch11.8: a "STY:" pseudo-terminal channel opened for READ returns FIX -1 (not
    # the eof-routine, not a block) when no input is queued -- the convention the
    # smms mail program's STYI-DRY poll relies on.  READSTRING stops there too.
    ip = new_interpreter()
    ev = lambda s: unparse(evaluate(ip, read(s)))
    ch = evaluate(ip, read('<SETG IC <OPEN "READ" "STY:">>'))
    ch._sty = list("ab")
    assert ev("<READCHR ,IC>") == "!\\a"
    assert ev("<NEXTCHR ,IC>") == "!\\b"  # peek, not consumed
    assert ev("<READCHR ,IC>") == "!\\b"
    assert ev("<READCHR ,IC>") == "-1"  # queue empty -> FIX -1
    assert ev("<NEXTCHR ,IC>") == "-1"  # peek at empty -> -1 too
    # the canonical STYI-DRY drain loop terminates on -1
    ch._sty = list("hello")
    evaluate(ip, read("<DEFINE STYI-DRY (C) <REPEAT () <AND <==? -1 <READCHR .C>> <RETURN>>>>"))
    assert ev("<STYI-DRY ,IC>") == "T" and ch._sty == []
    # READSTRING stops when the queue empties (where READCHR would return -1)
    ch._sty = list("abc")
    evaluate(ip, read("<SETG S <ISTRING 10>>"))
    assert ev("<READSTRING ,S ,IC 10>") == "3"  # asked 10, only 3 available
    # ...and at a break char, leaving it (and the rest) queued
    ch._sty = list("foo,bar")
    evaluate(ip, read("<SETG S <ISTRING 10>>"))
    assert ev('<READSTRING ,S ,IC ",">') == "3" and ch._sty == list(",bar")
    # a PRINT "STY:" channel accepts output (captured; there is no inferior here)
    oc = evaluate(ip, read('<SETG OC <OPEN "PRINT" "STY:">>'))
    ev('<PRINC "hi" ,OC>')
    assert "".join(oc._wbuf) == "hi"


def test_ch11_close_tty_channel_errors(tmp_path):
    # docs/mdl/11.7.4 / appendix-4: <CLOSE ,INCHAN> (or ,OUTCHAN) is
    # ATTEMPT-TO-CLOSE-TTY-CHANNEL; ordinary file channels CLOSE fine.
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    for tty in ("<CLOSE ,INCHAN>", "<CLOSE ,OUTCHAN>"):
        with pytest.raises(MDLError):
            ev(tty)
    # a file channel still closes
    (tmp_path / "f.mud").write_text("hi")
    assert ev('<TYPE <CLOSE <OPEN "READ" "f.mud">>>') == "CHANNEL"


def test_ch11_binary_gc_dump(tmp_path):
    # docs/mdl/11-io.md 11.2 -- OPEN "PRINTB" is a BINARY output channel; GC-DUMP
    # (or PRINTB) of a byte-size-8 BYTES writes its raw bytes, not the printed
    # "#8 {..}" text -- what ZAP relies on to emit a real Z-machine .ZIP (report
    # 2026-06-30 gc-dump-textual-not-binary).
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # the authentic v1 Zork I story-file header, as a BYTES image
    ev("<SET Z <BYTES 8 1 0 0 2 93 236 71 179>>")
    ev('<SET C <OPEN "PRINTB" "zork1.zip">>')
    ev("<GC-DUMP .Z .C>")
    ev("<CLOSE .C>")
    raw = (tmp_path / "zork1.zip").read_bytes()
    assert raw == bytes([1, 0, 0, 2, 93, 236, 71, 179])  # real binary, 8 bytes
    # reads back byte-for-byte with READB
    ev('<SET R <OPEN "READB" "zork1.zip">>')
    ev("<SET UV <IUVECTOR 8 0>>")
    assert ev("<READB .UV .R>") == "8"  # buffer first (11.4.1.1)
    assert ev(".UV") == "![1 0 0 2 93 236 71 179!]"
    # GC-READ is the symmetric inverse of binary GC-DUMP: on a READB channel it
    # reconstructs the byte-size-8 BYTES (what ZIP does to load the .ZIP image)
    assert ev('<GC-READ <OPEN "READB" "zork1.zip">>') == "#8 {1 0 0 2 93 236 71 179}"
    assert ev('<BYTE-SIZE <GC-READ <OPEN "READB" "zork1.zip">>>') == "8"
    # a STRUCTURE dumped to a PRINTB channel uses the graph format (11.5.1):
    # GC-READ reproduces it "exactly, including sharing"
    ev("<SET SH (1 2)>")
    ev('<SET S <OPEN "PRINTB" "save.dat">>')
    ev("<GC-DUMP (.SH .SH) .S>")
    ev("<CLOSE .S>")
    ev('<SET RB <OPEN "READB" "save.dat">>')
    ev("<SET RD <GC-READ .RB>>")
    ev("<CLOSE .RB>")
    assert ev(".RD") == "((1 2) (1 2))"
    assert ev("<==? <1 .RD> <2 .RD>>") == "T"  # sharing survives
    # and GC-DUMP with a FALSE returns the dump as a UVECTOR (of byte words)
    ev("<SET UV <GC-DUMP (1 2) <>>>")
    assert ev("<TYPE .UV>") == "UVECTOR" and ev("<UTYPE .UV>") == "FIX"
    # GC-DUMP of a BYTES to a TEXT channel is unchanged (textual)
    ev('<SET T <OPEN "PRINT" "b" "gc">>')
    ev("<GC-DUMP <BYTES 8 9> .T>")
    ev("<CLOSE .T>")
    assert (tmp_path / "b.gc").read_bytes() == b"#8 {9} "


def test_ch11_channel_name_slots(tmp_path):
    # docs/mdl/11-io.md 11.2.8.1 -- OPEN records the file names in the CHANNEL's
    # slots, all of TYPE STRING on a successful open: 3/4/5/6 = the name/dev/dir
    # arguments, 7/8/9/10 = the resolved names.  The layout the authentic programs
    # expect: 7 = FN1, 8 = FN2 (bare), 9 = device, 10 = directory (NPCK, DFL, MAT).
    (tmp_path / "test.zil").write_text("<+ 1 2>")
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev('<SETG CH <OPEN "READ" "TEST.ZIL">>')
    assert ev("<TYPE ,CH>") == "CHANNEL"
    # a single filespec parses into FN1/FN2 across slots 3/4 and 7/8
    assert ev("<3 ,CH>") == '"TEST"'  # first file name arg (FN1)
    assert ev("<4 ,CH>") == '"ZIL"'  # second file name arg (FN2)
    assert ev("<7 ,CH>") == '"TEST"'  # real first file name
    assert ev("<8 ,CH>") == '"ZIL"'  # real second file name (bare)
    assert ev("<9 ,CH>") == '"DSK"'  # real device name
    assert ev("<10 ,CH>") == '""'  # real directory (file is in the root)
    # a filespec rebuilt from the resolved slots (as NPCK/MAT/MUDINQ do) is valid
    assert ev('<STRING <9 ,CH> ":<" <10 ,CH> ">" <7 ,CH> "." <8 ,CH>>') == '"DSK:<>TEST.ZIL"'


def test_ch11_int_channels():
    # docs/mdl/11-io.md 11.9 -- internal CHANNELs backed by a function.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    # PRINT INT: each character is handed to the function
    assert (
        run(
            '<SETG ACC ()> <SET W <OPEN "PRINT" "INT" '
            '<FUNCTION (C) <SETG ACC (!,ACC .C)>>>> <PRINC "Hi" .W> ,ACC'
        )
        == "(!\\H !\\i)"
    )
    # READ INT: the function yields a CHARACTER per READCHR; NEXTCHR peeks
    assert (
        run(
            '<SET SRC "AB"> <SET J 0> <SET RC <OPEN "READ" "INT" '
            "<FUNCTION () <SET J <+ .J 1>> <NTH .SRC .J>>>> "
            "(<NEXTCHR .RC> <READCHR .RC> <READCHR .RC>)"
        )
        == "(!\\A !\\A !\\B)"
    )
    # 11.9: the single-spec device form "INT:" (as in the manual's example) also
    # makes an internal CHANNEL, so the gobbler is invoked
    assert (
        run(
            '<SETG ACC ()> <SET W <OPEN "PRINT" "INT:" '
            '<FUNCTION (C) <SETG ACC (!,ACC .C)>>>> <PRINC "Hi" .W> ,ACC'
        )
        == "(!\\H !\\i)"
    )


def test_ch11_terpri_returns_false():
    # 11.1.2.4: TERPRI outputs CRLF and returns #FALSE () (CRLF returns T) -- the
    # emphasized return value behind the 10.4.1 "watch out for TERPRI in AND" caveat.
    from pymdl import read_all

    ip = new_interpreter()

    def run(s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    assert run("<TERPRI>") == "#FALSE ()"
    assert run("<CRLF>") == "T"
    assert run("<AND 1 <TERPRI> 3>") == "#FALSE ()"  # TERPRI short-circuits the AND


def test_ch11_net_tcp():
    # docs/mdl/11-io.md 11.10 -- NET as a modern TCP substitute, on by default.
    import socket
    import threading

    from pymdl import read_all

    def run(ip, s):
        r = None
        for o in read_all(s):
            r = evaluate(ip, o)
        return unparse(r)

    # opting out (allow_net False) -> #FALSE (device unavailable)
    ip = new_interpreter()
    ip.allow_net = False
    assert run(ip, '<OPEN "PRINT" "NET:127.0.0.1:65000">').startswith("#FALSE")

    # a one-shot localhost server we drive from pymdl
    def serve(handler):
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        srv.settimeout(5)
        port = srv.getsockname()[1]

        def go():
            try:
                c, _ = srv.accept()
                handler(c)
                c.close()
            finally:
                srv.close()

        threading.Thread(target=go, daemon=True).start()
        return port

    # PRINT: pymdl -> server
    got = []
    port = serve(lambda c: got.append(c.recv(100)))
    ip = new_interpreter()
    ip.allow_net = True
    run(ip, '<SET W <OPEN "PRINT" "NET:127.0.0.1:%d">> <PRINC "hello" .W> <NETS .W>' % port)
    import time

    time.sleep(0.3)
    assert got and got[0] == b"hello"
    # READ: server -> pymdl, plus NETSTATE reports connected
    port = serve(lambda c: c.sendall(b"world"))
    ip = new_interpreter()
    ip.allow_net = True
    assert (
        run(
            ip,
            '<SET R <OPEN "READ" "NET:127.0.0.1:%d">> '
            "(<READCHR .R> <READCHR .R> <READCHR .R>)" % port,
        )
        == "(!\\w !\\o !\\r)"
    )
    assert run(ip, "<1 <NETSTATE .R>>") == "1"


def test_ch18_octal_sign_extension_and_overflow():
    # docs/mdl/18-machine-words-and-bits.md -- octal *...* is a 36-bit word, so
    # the top bit makes it a negative FIX; flag-combining stays in range.  And
    # OVERFLOW (ch16.9, on by default) signals out-of-range +,-,*,/.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("*377*") == "255"
    # 2^35 -> -2^35 (sign bit), and it PRINTS as the word it was written as:
    # a decimal -34359738368 could not be READ back, so the 55 emits the
    # octal form (2026-08-16, and Zork's lcf/act1.38 writes it that way)
    assert ev("*400000000000*") == "*400000000000*"
    assert ev("*777777777777*") == "-1"  # all ones
    # LONG-TELL+1 pattern: <+ -2^35 1> is in range (no false overflow)
    assert ev("<+ *400000000000* 1>") == "-34359738367"
    # a genuine out-of-range result errors while OVERFLOW is on
    import pytest as _pt

    with _pt.raises(Exception):
        ev("<* 1000000 1000000>")  # 10^12 > 2^35-1


def test_ch11_reset_empties_the_peeked_character():
    # docs/mdl/11-input-output.md 11.7.7: for an input CHANNEL, resetting means
    # "emptying all input buffers".  pymdl keeps exactly one such buffer -- the
    # character <NEXTCHR> peeked and did not consume -- and it used to survive
    # a RESET, so <NEXTCHR> <RESET> <READCHR> replayed the peeked character
    # instead of reading the reset channel.  An INT channel was worse: RESET
    # returned before touching anything at all.
    #
    # The terminal half of that same sentence is NOT implemented and cannot be
    # tested here: the era queued whole typed-ahead lines in the channel's
    # EXBUFR for DRESET to discard, while pymdl reads on demand and never
    # holds a line it was not asked for.  See s_reset's docstring.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET CS (!\\A !\\B)>")
    ev("""<DEFINE FEED ()
            <COND (<EMPTY? .CS> <CHTYPE *777777000003* CHARACTER>)
                  (T <1 <PROG ((C .CS)) <SET CS <REST .CS>> .C>>)>>""")
    ev('<SET IC <OPEN "READ" "INT" ,FEED>>')
    assert ev("<NEXTCHR .IC>") == "!\\A"  # peeked, not consumed
    ev("<RESET .IC>")
    assert ev("<READCHR .IC>") == "!\\B"  # discarded, not replayed


def test_ch11_int_channels_binary_order_reset(tmp_path):
    # docs/mdl/11-io.md -- 11.9 INT channels (char-source/sink functions and the
    # -1||^C EOF signal), 11.4 buffer-first READB/PRINTB (Zork's sr.mud does
    # <PRINTB <TOP .V> .CH> / <READB .V .CH>), 11.7.7 RESET semantics, 11.2.1
    # OPEN failure shape, 11.5 dump of a cyclic structure.
    ip = new_interpreter()
    ip._file_root = str(tmp_path)

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    # INT read channel: chars come from a function; -1||^C ends the file
    ev("<SET SRC-CHARS (!\\4 !\\2 !\\  !\\X)>")
    ev("""<DEFINE SRC ()
            <COND (<EMPTY? .SRC-CHARS> <CHTYPE *777777000003* CHARACTER>)
                  (T <1 <PROG ((C .SRC-CHARS))
                         <SET SRC-CHARS <REST .SRC-CHARS>> .C>>)>>""")
    ev('<SET IC <OPEN "READ" "INT" ,SRC>>')
    assert ev("<9 .IC>") == '"INT"'  # real device slot
    assert ev("<READ .IC>") == "42"  # assembled from chars
    assert ev("<READ .IC>") == "X"  # runs to the EOF signal
    assert ev('<READ .IC \'"ATEOF">') == '"ATEOF"'  # eof routine fires
    assert ev("<READCHR .IC>") == "#FALSE ()"  # default eof value
    # INT print channel: each CHARACTER handed to the sink function
    ev('<SET GOT "">')
    ev("<DEFINE SNK (C) <SET GOT <STRING .GOT <STRING .C>>>>")
    ev('<SET OC <OPEN "PRINT" "INT:" ,SNK>>')
    ev('<PRINC "ab" .OC>')
    assert ev(".GOT") == '"ab"'
    # READB/PRINTB, buffer first; READB at EOF evaluates its eof routine
    ev("<SET V ![*101* *102*!]>")
    ev('<SET O <OPEN "PRINTB" "B" "BIN">>')
    ev("<PRINTB <TOP .V> .O>")
    ev("<CLOSE .O>")
    ev('<SET B <OPEN "READB" "B" "BIN">>')
    ev("<SET U <IUVECTOR 2 0>>")
    assert ev("<READB .U .B>") == "2" and ev(".U") == "![65 66!]"
    assert ev('<READB .U .B \'"BEOF">') == '"BEOF"'
    ev("<CLOSE .B>")
    # RESET an output channel: "destroying any output done to it so far"
    ev('<SET O <OPEN "PRINT" "R" "OUT">>')
    ev('<PRINC "XY" .O>')
    ev("<RESET .O>")
    ev('<PRINC "Z" .O>')
    ev("<CLOSE .O>")
    assert (tmp_path / "r.out").read_text() == "Z"
    # RESET opens a CHANNEL-SUBR channel "just as if it had once been open"
    (tmp_path / "c.in").write_text("ok")
    ev('<SET NC <CHANNEL "READ" "C" "IN">>')
    assert ev("<1 .NC>") == "0"  # unopened
    ev("<RESET .NC>")
    assert ev("<READCHR .NC>") == "!\\o"  # now open at the start
    ev("<CLOSE .NC>")
    # failed open: #FALSE (reason:string file-spec:string status:fix)
    assert (
        ev('<OPEN "READ" "NO" "SUCH">') == '#FALSE ("FILE NOT FOUND" "DSK:NO SUCH" 1048576)'
    )  # the ITS status code
    assert (
        ev('<RESET <CHANNEL "READ" "NO" "SUCH">>')
        == '#FALSE ("FILE NOT FOUND" "DSK:NO SUCH" 1048576)'
    )
    # GC-DUMP handles a self-referencing (cyclic) structure
    # (PRINT of a cyclic structure PDL-overflows, ch7.8 -- evaluate without unparse)
    ev("<SET CY [1 2]>")
    evaluate(ip, read("<PUT .CY 2 .CY>"))
    ev('<SET O <OPEN "PRINTB" "CY" "GC">>')
    evaluate(ip, read("<GC-DUMP .CY .O>"))
    ev("<CLOSE .O>")
    ev('<SET B <OPEN "READB" "CY" "GC">>')
    evaluate(ip, read("<SET RD <GC-READ .B>>"))
    ev("<CLOSE .B>")
    assert ev("<1 .RD>") == "1" and ev("<==? <2 .RD> .RD>") == "T"
    # PRINTSTRING returns the number of characters output (11.4.2.2)
    ev('<SET O <OPEN "PRINT" "P" "S">>')
    assert ev('<PRINTSTRING "abcdef" .O 3>') == "3"
    ev("<CLOSE .O>")
    # CHTYPE keeps the full word across WORD-primtype reinterpretation (ch6)
    assert ev("<CHTYPE <CHTYPE *777777000003* CHARACTER> FIX>") == unparse(
        evaluate(ip, read("*777777000003*"))
    )


def test_ch14_newtype_decl_value_check_and_depth():
    # docs/mdl/14-data-type-declarations.md -- 14.6 NEWTYPE DECL enforcement on
    # CHTYPE and #TYPE literals (the COMPLEX-NUMBER / BAR / OOPS examples),
    # 14.7.1 (VALUE) result checking, and era-deep [REST] checking.
    import pytest

    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # -- COMPLEX-NUMBER (14.6): the pattern rides the (type DECL) association
    ev("<NEWTYPE COMPLEX-NUMBER VECTOR '<<PRIMTYPE VECTOR> FLOAT FLOAT>>")
    assert ev("<GET COMPLEX-NUMBER DECL>") == "<<PRIMTYPE VECTOR> FLOAT FLOAT>"
    assert ev("<CHTYPE [1.0 2.0] COMPLEX-NUMBER>") == "#COMPLEX-NUMBER [1.0 2.0]"
    with pytest.raises(Exception):
        ev("<CHTYPE [1.0 2] COMPLEX-NUMBER>")  # manual: an error
    with pytest.raises(Exception):
        ev("#COMPLEX-NUMBER [1.0 2]")  # reader literal checked too
    # replacing the Pattern via the association takes effect
    ev("<PUT COMPLEX-NUMBER DECL '<<PRIMTYPE VECTOR> [REST FIX]>>")
    assert ev("<CHTYPE [1 2 3] COMPLEX-NUMBER>") == "#COMPLEX-NUMBER [1 2 3]"
    # -- the recursive BAR example (14.6)
    ev("<NEWTYPE BAR LIST>")
    ev("<SET A #BAR (#BAR () 1 1.2 GRITCH)>")  # pre-DECL: unchecked
    ev("<NEWTYPE BAR LIST '<<PRIMTYPE LIST> BAR [REST FIX FLOAT ATOM]>>")
    with pytest.raises(Exception):
        ev("<CHTYPE <1 .A> <TYPE <1 .A>>>")  # "even this" errors: empty
    # -- the OOPS example (14.6): a TYPE atom is an EXACT type test
    ev("<NEWTYPE OOPS LIST '<LIST ATOM FLOAT>>")
    ev("<SET A <CHTYPE (E 2.71828) OOPS>>")
    with pytest.raises(Exception):
        ev("<CHTYPE .A OOPS>")  # head LIST != TYPE OOPS
    # (2.71828 prints 2.7182799 -- the era's truncating float printer)
    assert ev("<CHTYPE <CHTYPE .A LIST> OOPS>") == "#OOPS (E 2.7182799)"  # workaround
    # -- DECL-CHECK <> disables all of it (14.7.1)
    ev("<DECL-CHECK <>>")
    assert ev("<CHTYPE (X) OOPS>") == "#OOPS (X)"
    ev("<DECL-CHECK T>")
    # -- (VALUE) result checking (14.7.1), FUNCTION and PROG
    ev("<DEFINE BADV (N) #DECL ((N) FIX (VALUE) FLOAT) .N>")
    with pytest.raises(Exception):
        ev("<BADV 5>")
    ev("<DEFINE GOODV (N) #DECL ((N) FIX (VALUE) FLOAT) 1.5>")
    assert ev("<GOODV 5>") == "1.5"
    with pytest.raises(Exception):
        ev("<PROG () #DECL ((VALUE) FIX) <RETURN GRR>>")
    # -- [REST ...] tails are checked in FULL, as the era interpreter's were
    # (14.2's advice to prefer [1 FIX] in a MAPR exists because of that cost)
    ev("<DEFINE TAKESL (L) #DECL ((L) <LIST [REST FIX]>) <LENGTH .L>>")
    assert ev("<TAKESL (1 2 3)>") == "3"
    with pytest.raises(Exception):
        ev("<TAKESL (1 X 3)>")  # deep: tail atom caught
    # -- the era interpreter-internals oblist: CLEAN's IGNOBL needs the
    # association to yield a real OBLIST
    assert ev("<TYPE <GET MUDDLE OBLIST>>") == "OBLIST"


def test_ch15_oblist_surgery_and_trailers():
    # docs/mdl/15-lexical-blocking.md -- 15.7 ATOM/INSERT/REMOVE/LOOKUP surgery,
    # 15.2.3 OBLIST?, 15.4 minimal-trailer PRINT.
    import io as _io

    import pytest

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # <ATOM string>: on NO oblist; prints with a !-#FALSE () trailer (15.7.4)
    ev('<SET NEW <ATOM "GRITCH-X">>')
    assert ev(".NEW") == "GRITCH-X!-#FALSE ()"
    assert ev("<OBLIST? .NEW>") == "#FALSE ()"
    # INSERT homes it: OBLIST? answers, and a trailer READ finds THE atom
    ev("<INSERT .NEW <MOBLIST FOO>>")
    assert ev("<==? <OBLIST? .NEW> <MOBLIST FOO>>") == "T"
    assert ev("<==? GRITCH-X!-FOO .NEW>") == "T"
    # an atom already on an OBLIST cannot be INSERTed (15.7.6)
    with pytest.raises(Exception):
        ev("<INSERT .NEW <ROOT>>")
    # a PNAME already present errors; the documented find-or-create idiom
    with pytest.raises(Exception):
        ev('<INSERT "GRITCH-X" <MOBLIST FOO>>')
    assert (
        ev('<==? <OR <LOOKUP "GRITCH-X" <MOBLIST FOO>> <INSERT "GRITCH-X" <MOBLIST FOO>>> .NEW>')
        == "T"
    )
    # one-arg REMOVE (15.7.5): off its own oblist; second REMOVE is FALSE;
    # a removed atom prints homeless
    assert ev("<==? <REMOVE .NEW> .NEW>") == "T"
    assert ev("<OBLIST? .NEW>") == "#FALSE ()"
    assert ev("<REMOVE .NEW>") == "#FALSE ()"
    assert ev(".NEW") == "GRITCH-X!-#FALSE ()"
    # the move idiom <INSERT <REMOVE a> ob> keeps identity
    ev("<INSERT .NEW <MOBLIST BAZ2>>")
    assert ev("<==? GRITCH-X!-BAZ2 .NEW>") == "T"
    # a default-oblist (ROOT) atom resolves its home by table identity, not a
    # guessed INITIAL -- its tag is the shared None
    ev('<SET RT <LOOKUP "TERPRI" <ROOT>>>')
    assert ev("<==? <REMOVE .RT> .RT>") == "T"
    ev("<INSERT .RT <ROOT>>")
    # 15.4: PRINT emits as little trailer as necessary -- none when the atom is
    # the first of its PNAME on the current .OBLIST path
    ip.out = buf = _io.StringIO()
    ev("<PRIN1 GRITCH-X!-BAZ2>")
    assert buf.getvalue() == "GRITCH-X!-BAZ2"  # not on the toplevel path
    ev("<BLOCK (<MOBLIST BAZ2> <ROOT>)>")
    # Inside this block the path is (BAZ2 ROOT) -- INITIAL is NOT on it, so the
    # NAME `NEW` read here is not the top-level NEW at all: it is interned fresh
    # in BAZ2 and has no LVAL.  MDL 55, asked for exactly this sequence
    # (2026-08-30), answers
    #     *ERROR* UNBOUND-VARIABLE NEW LVAL
    # and its OBLIST dump shows (NEW) sitting in BAZ2.  This test used to assert
    # that `<PRIN1 .NEW>` printed GRITCH-X, which pymdl managed only because it
    # keyed every local cell by bare PNAME and so had one NEW; the era has two.
    with pytest.raises(MDLError):
        ev("<PRIN1 .NEW>")
    ev("<ENDBLOCK>")


def test_ch19_rsubr_entry_atom_form_and_rgloc():
    # docs/mdl/19-compiled-programs.md -- 19.7: an RSUBR-ENTRY's first slot may
    # be the ATOM naming its RSUBR (forward reference), resolved through the
    # GVAL at apply time; 19.4: RGLOC returns TYPE LOCR (behaving as GLOC's
    # locative -- nothing is pure here); 19.5: TYPE-W includes a third
    # argument's right half in the type word.
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET RE <RSUBR-ENTRY [ADDTEN ATE <>] 1>>")  # rsubr not defined yet
    ev("<SETG ADDTEN <RSUBR [<FUNCTION (X) <+ .X 10>> ADDTEN <>]>>")
    assert ev("<.RE 7>") == "17"  # applies like the RSUBR
    assert ev("<ENTRY-LOC .RE>") == "1"
    assert ev("<TYPE <RGLOC ADDTEN>>") == "LOCR"
    assert ev("<TYPE <IN <RGLOC ADDTEN>>>") == "RSUBR"  # same slot as GLOC
    d = int(ev("<CHTYPE <TYPE-W LIST> FIX>"))
    w = int(ev("<CHTYPE <TYPE-W LIST LIST *777*> FIX>"))
    assert w - d == 0o777  # right half included


def test_ch20_process_local_bindings():
    # docs/mdl/20-coroutines.md 20.8/20.9 -- one PROCESS's LVALs are invisible
    # to another except via the env-arg SUBRs, and "a RESUMABLE PROCESS can be
    # used in place of an ENVIRONMENT": SET/LVAL/ASSIGNED?/EVAL with a PROCESS
    # argument use the environment current at its topmost frame.
    import pytest

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<DEFINE EF (V) <SET INNER .V> <RESUME OK>>")
    ev("<SET P <PROCESS ,EF>>")
    assert ev("<RESUME 11 .P>") == "OK"  # EF suspended at RESUME
    assert ev("<LVAL INNER .P>") == "11"
    assert ev("<SET INNER 22 .P>") == "22"
    # main SETting its own INNER must NOT touch P's binding, and vice versa
    ev("<SET INNER 33>")
    assert ev("<LVAL INNER .P>") == "22"
    assert ev(".INNER") == "33"
    # an atom bound only in main is unbound over in P
    ev("<SET ONLYMAIN 5>")
    assert ev("<ASSIGNED? ONLYMAIN .P>") == "#FALSE ()"
    with pytest.raises(Exception):
        ev("<LVAL ONLYMAIN .P>")
    # EVAL in main with P's environment (20.8: evaluated HERE, P's LVALs)
    assert ev("<EVAL <FORM + <FORM LVAL INNER> 1> .P>") == "23"
    assert ev("<RESUME DONE .P>") == "DONE"
    assert ev("<STATE .P>") == "DEAD"
    assert ev(".INNER") == "33"  # main's world intact


def test_ch22_storage_primtype():
    # docs/mdl/22-storage-management.md 22.2.2 -- a STORAGE is "really a frozen
    # UVECTOR" but of its own PRIMTYPE, and is never garbage-collectible (the
    # interpreter holds it).
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET ST <ISTORAGE 3 7>>")
    assert ev("<TYPE .ST>") == "STORAGE"
    assert ev("<PRIMTYPE .ST>") == "STORAGE"
    assert ev("<TYPEPRIM STORAGE>") == "STORAGE"
    assert ev("<PUT .ST 2 9>") == "#STORAGE ![7 9 7!]"
    assert ev("<2 .ST>") == "9" and ev("<LENGTH .ST>") == "3"
    assert ip._storages and ip._storages[0] is evaluate(ip, read(".ST"))


@pytest.mark.no_pycompile
# SPECIAL-CHECK exists to SIMULATE compiled-code binding access (14.7.2).
# Compiled, pymdl does the real thing: an UNSPECIAL local is a Python local
# and a callee's free .X cannot see it, checking on or off.  Compiling this
# would measure the simulation against the reality it simulates.
def test_ch14_special_check_enforcement():
    # docs/mdl/14-data-type-declarations.md 14.7.2 -- SPECIAL-CHECK simulates
    # compiled-code binding access: a dynamic reference (resolving to a binding
    # made by a different function invocation) requires the binding be SPECIAL,
    # by its binder's #DECL or the SPECIAL-MODE default (initially UNSPECIAL).
    import pytest

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<DEFINE INNER1 () .X>")
    ev("<DEFINE OUTER (X) #DECL ((X) <UNSPECIAL FIX>) <INNER1>>")
    ev("<DEFINE INNER2 () .Y>")
    ev("<DEFINE OUTER2 (Y) #DECL ((Y) <SPECIAL FIX>) <INNER2>>")
    ev("<DEFINE INNER3 () .Z>")
    ev("<DEFINE OUTER3 (Z) <INNER3>>")
    assert ev("<OUTER 5>") == "5"  # checking off: all fine
    ev("<SPECIAL-CHECK T>")
    try:
        with pytest.raises(Exception):
            ev("<OUTER 5>")  # UNSPECIAL crossed a call
        assert ev("<OUTER2 5>") == "5"  # SPECIAL: visible below
        with pytest.raises(Exception):
            ev("<OUTER3 5>")  # undeclared: default UNSPECIAL
        assert ev("<+ <OUTER2 1> 1>") == "2"
        ev("<SPECIAL-MODE SPECIAL>")
        assert ev("<OUTER3 5>") == "5"  # default flipped
        ev("<SPECIAL-MODE UNSPECIAL>")
    finally:
        ev("<SPECIAL-CHECK <>>")
    assert ev("<OUTER 5>") == "5"


def test_ch18_shift_counts_are_hardware_mod_256():
    # ch18.6 (a 1979-edition change-bar item): the shift/rotate count is the
    # low 8 bits of the amount, signed -- "(mod 256, says the hardware)"
    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    assert ev("<==? <ROT 1 257> <ROT 1 1>>") == "T"
    assert ev("<==? <ROT 1 -255> <ROT 1 1>>") == "T"
    assert ev("<LSH 1 300>") == "#WORD *000000000000*"  # count 44: all out
    assert ev("<LSH 8 -2>") == "#WORD *000000000002*"


def test_ch12_at_takes_offset():
    # ch12.1 (1979 change bars): <AT structured N> where N is a FIX *or an
    # OFFSET*; an OFFSET whose Pattern doesn't match the structure errors
    import pytest

    from pymdl.env import MDLError

    ip = new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, read(s)))

    ev("<SET O <OFFSET 2 VECTOR>>")
    assert ev("<IN <AT [7 8 9] .O>>") == "8"
    ev("<SETLOC <AT [7 8 9] .O> 42>")  # writes through
    with pytest.raises(MDLError):
        ev("<AT (1 2 3) .O>")  # LIST vs VECTOR Pattern


def test_ch15_recursive_trailers():
    # docs/mdl/15-lexical-blocking.md 15.3 -- "Trailers can be used
    # recursively: B!-A!-OB specifies the unique ATOM of PNAME B which is in
    # the OBLIST whose name is the unique ATOM of PNAME A which is in the
    # OBLIST whose name is OB."  A trailer-named OBLIST that doesn't exist is
    # created by READ, of length 13 buckets.
    import io as _io

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("'B!-A!-OB") == "B!-A!-OB"  # round trip
    assert ev("<==? 'B!-A!-OB 'B!-A!-OB>") == "T"  # one atom
    assert ev("<==? 'B!-A!-OB 'B!-A>") == "#FALSE ()"  # different oblists
    # the middle atom A!-OB names (via its OBLIST association) B's home
    assert ev("<==? <GET A!-OB OBLIST> <OBLIST? B!-A!-OB>>") == "T"
    assert ev("<GET <OBLIST? B!-A!-OB> OBLIST>") == "A!-OB"
    # READ-created trailer oblists are 13 buckets under the ITS personality;
    # the Tops-20 lineage ignores the count -- one bucket (atomhk.mid.150)
    ev("<SETG MUDDLE 55>")
    assert ev("<LENGTH <GET A!-OB OBLIST>>") == "13"
    ev("<SETG MUDDLE 105>")
    assert ev("<LENGTH <GET A!-OB OBLIST>>") == "1"
    # <MOBLIST atom fix> with a trailered name finds THE SAME oblist by its
    # association, keeping the standard find-or-create idiom safe
    ev("<SETG MUDDLE 55>")
    assert ev("<==? <MOBLIST A!-OB 13> <GET A!-OB OBLIST>>") == "T"


def test_ch15_boot_oblist_buckets():
    # The interpreter's own OBLISTs carry their era bucket counts, read off
    # the live 55 by walking <ROOT> for every ATOM with an OBLIST property
    # (2026-08-16): ROOT 317, INITIAL 151 -- shown under the ITS personality;
    # the Tops-20 lineage presents every oblist as ONE bucket.  <BLOCK <ROOT>>
    # -- .OBLIST as a single OBLIST (15.5) -- is how npck.mud pre-interns its
    # entry names.
    import io as _io

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<LENGTH <ROOT>>") == "317"  # boot default: 55 (ITS)
    ev("<SETG MUDDLE 55>")
    assert ev("<LENGTH <ROOT>>") == "317"
    # INITIAL: the live 55 image (ts.mud55 under apsim) answers 151 for
    # <LENGTH <1 .OBLIST>> (2026-08-15); newmud.save's 19 was that image's
    assert ev("<LENGTH <1 .OBLIST>>") == "151"  # INITIAL
    ev("<SETG MUDDLE 105>")
    assert ev("<LENGTH <ROOT>>") == "1"
    # a single-OBLIST BLOCK path: bare reads intern into that oblist -- ALL
    # of them, so ENDBLOCK itself needs the !-separator ROOT escape (15.5)
    ev("<BLOCK <MOBLIST TB55 7>>")
    ev("'FRESH-TB55-ATOM")
    ev("<ENDBLOCK!- >")
    assert ev('<==? FRESH-TB55-ATOM!-TB55 <LOOKUP "FRESH-TB55-ATOM" <MOBLIST TB55>>>') == "T"


def test_ch15_buckets_are_real_structure():
    # docs/mdl/15-lexical-blocking.md 15.1 -- "OBLISTs are of PRIMTYPE UVECTOR
    # ... containing LISTs of ATOMs".  The buckets are REAL, persistent LISTs:
    # the same object every access, PUT replaces a bucket for real, LOOKUP
    # walks the actual chain (atomhk ILOOK), interning conses onto the bucket
    # head leaving the old LIST as the REST, and REMOVE splices the chain.
    import io as _io

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<==? <1 <ROOT>> <1 <ROOT>>>") == "T"  # identity
    # a 1-bucket oblist: bucket 1 is THE chain under either personality
    ev("<SETG HB <MOBLIST HANDOB 1>>")
    ev("'PRESEED!-HANDOB")
    ev("<SET OLD <1 ,HB>>")
    ev("'SECOND!-HANDOB")  # cons onto the head:
    assert ev("<==? <1 <1 ,HB>> SECOND!-HANDOB>") == "T"  # new atom at front,
    assert ev("<==? <REST <1 ,HB>> .OLD>") == "T"  # old LIST is the REST
    # hand surgery sticks, and lookup follows the LINEAGE (ch15.2.1): the ITS
    # ILOOK walks the real chain -- LOOKUP and even a READ reference see the
    # spliced atom -- while Tops-20's goes through its global-index HASHTB
    # (the pname index here), blind to surgery both ways
    ev("<SETG MUDDLE 55>")
    ev('<SET FAKE <ATOM "HAND-SPLICED">>')
    ev("<PUT ,HB 1 (.FAKE !<1 ,HB>)>")
    assert ev("<==? <1 <1 ,HB>> .FAKE>") == "T"
    assert ev('<==? <LOOKUP "HAND-SPLICED" ,HB> .FAKE>') == "T"
    assert ev("<==? HAND-SPLICED!-HANDOB .FAKE>") == "T"  # READ walks too
    ev("<PUT ,HB 1 '()>")  # empty the bucket:
    assert ev('<LOOKUP "PRESEED" ,HB>') == "#FALSE ()"  # the chain is gone
    ev("<SETG MUDDLE 105>")  # HASHTB lineage:
    assert ev('<==? <LOOKUP "PRESEED" ,HB> PRESEED!-HANDOB>') == "T"  # index survives
    assert ev('<LOOKUP "HAND-SPLICED" ,HB>') == "#FALSE ()"  # surgery invisible
    # REMOVE splices the shared chain for real (era RPLACD)
    ev("<SETG OB2 <MOBLIST SPLOB 3>>")
    ev("'AA!-SPLOB")
    ev("'BB!-SPLOB")
    ev("'CC!-SPLOB")
    ev("<SET CHAIN <1 ,OB2>>")  # (CC BB AA)
    ev('<REMOVE "BB" ,OB2>')
    assert ev("<1 .CHAIN>") == "CC!-SPLOB"  # holder's chain
    assert ev("<2 .CHAIN>") == "AA!-SPLOB"  # shows the splice


def test_appendix4_canonical_error_atoms():
    # appendix 4: internal errors offer the canonical error-naming ATOM
    # (interned in the ERRORS oblist) first -- what an "ERROR" handler
    # dispatches on.  The clusters: the CHTYPE example from the appendix
    # itself, arithmetic/argument types (including the pervasive internal
    # "<what> need(s) <type>" shape), range, zero-divide, GO outside PROG,
    # COND clauses, PROG binding lists.
    ip = new_interpreter()

    def e(s):
        return unparse(evaluate(ip, read(s)))

    e("<SET CAUGHT NONE>")
    # <ERRET v <1 .A>> -- naming the error's own FRAME, which is the handler's
    # FIRST argument (21.8.11).  A BARE <ERRET v> does not recover: MDL 55
    # (2026-08-31) treats it as an ERRET to .LERR\ !-INTERRUPTS, which during a
    # handler is still the REP's own LISTEN -- so it strips to top level and
    # re-announces LISTENING-AT-LEVEL 1, swallowing the value.  Measured both
    # ways: the frame form answers 99 for <ERRET 99 <1 .A>>, the bare form
    # prints the level-1 banner and nothing else.
    e("""<ON "ERROR" <FUNCTION ("TUPLE" A)
          <SET CAUGHT <COND (<G? <LENGTH .A> 1> <2 .A>) (T SHORT)>>
          <INT-LEVEL 0>
          <ERRET RECOVERED <1 .A>>> 8>""")
    for src, want in (
        ("<CHTYPE 1 SUBR>", "CANT-CHTYPE-INTO!-ERRORS"),
        ("<+ 1 T>", "ARG-WRONG-TYPE!-ERRORS"),
        ("<NTH (1 2) 99>", "OUT-OF-BOUNDS!-ERRORS"),
        # the 55: FIRST-ARG-WRONG-TYPE SPNAME (2026-08-16)
        ("<SPNAME 3>", "FIRST-ARG-WRONG-TYPE!-ERRORS"),
        ("</ 1 0>", "OVERFLOW!-ERRORS"),
        ("<GO NOWHERE>", "NOT-IN-PROG!-ERRORS"),
        ("<COND 5>", "BAD-CLAUSE!-ERRORS"),
        # the 55 (2026-08-16): the OBLIST is the wrong argument here --
        # <REMOVE 1 2> and <REMOVE "A" 5> are SECOND-ARG-WRONG-TYPE, while
        # <REMOVE 5 <ROOT>> is FIRST and <REMOVE 5> is TOO-FEW
        ("<REMOVE 1 2>", "SECOND-ARG-WRONG-TYPE!-ERRORS"),
        ("<PROG 5 6>", "BAD-ARGUMENT-LIST!-ERRORS"),
    ):
        assert e(src) == "RECOVERED", src
        assert e(".CAUGHT") == want, "%s -> %s (want %s)" % (src, e(".CAUGHT"), want)


def test_appendix4_sweep_mappings():
    # the appendix-4 sweep: every remaining era-shaped internal message maps
    # to its canonical atom (unit-level, via canonical_args); what stays
    # English is pymdl-native machinery (the PDP-10 bridge, PYCODE, library
    # internals) with no era atom to claim.
    from pymdl.env import MDLError
    from pymdl.errnames import ERROR_NAMES, PYMDL_ERROR_NAMES
    from pymdl.subrs.builtins2 import _CANON_PREFIX, _PYMDL_CANON, canonical_args

    # invariants: appendix mappings only target appendix atoms; pymdl-native
    # mappings only target pymdl's own documented names
    assert not [cn for _, cn in _CANON_PREFIX if cn not in ERROR_NAMES]
    assert not [cn for _, cn in _PYMDL_CANON if cn not in PYMDL_ERROR_NAMES]
    ip = new_interpreter()
    for msg, want in (
        ("ARITHMETIC-OVERFLOW", "OVERFLOW"),
        ("RESUME: no resumer to default to", "NO-PROCESS-TO-RESUME"),
        ("no frame before TOPLEVEL", "TOP-LEVEL-FRAME"),
        ("LINK: already INSERTed", "ON-AN-OBLIST-ALREADY"),
        ("ALREADY-MANIFEST", "ATTEMPT-TO-CHANGE-MANIFEST-VARIABLE"),
        ("TYPE-C/TYPE-W: primtype does not match the type", "BAD-PRIMTYPEC"),
        (
            "SUBSTITUTE: STRING/BYTES/LOCD/stack argument ",
            "CANT-SUBSTITUTE-WITH-STRING-OR-TUPLE-AND-OTHER",
        ),
        ("MAPF finalizer must be applicable or FALSE", "NON-APPLICABLE-TYPE"),
        ("ON needs: name applicable", "ARG-WRONG-TYPE"),
        # pymdl-native conditions carry pymdl's own atoms (the superset:
        # new code adds new ERRORS names, ch16.6)
        ("RESUME of a DEAD process", "DEAD-PROCESS"),
        ("PDP-10 opcode 123 not implemented (PC=17)", "UNIMPLEMENTED-INSTRUCTION"),
        ("DB-ACCESS: channel not open", "CHANNEL-CLOSED"),
        ("PDP-10 division by zero (PC=5)", "OVERFLOW"),
    ):
        got = canonical_args(ip, MDLError(msg))[0]
        assert getattr(got, "name", None) == want, (msg, want)


def test_ch22_substitute_reaches_inflight_state():
    # ch22.9.1: SUBSTITUTE is a miniature garbage collection over the WHOLE
    # address space -- on the PDP-10 that included the interpreter's own
    # stacks, so even a suspended computation's held values were repointed.
    # pymdl sweeps the MDL-visible heap, then the host collector's referrer
    # enumeration (lists/dicts/cells/sets on any Python; live-frame locals
    # write through on 3.13+), and finally morphs old into a content-clone
    # of new for anything unreachable -- returning a preserved copy of old
    # (the manual's 'returns old as a favor').
    pytest.importorskip("greenlet")
    from pymdl.reader import Reader

    ip = new_interpreter()

    def ev(s):
        # interned reading: SUBSTITUTE repoints by object identity, so the
        # WRONG the coroutine holds must BE the WRONG we substitute away
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # a coroutine suspends AFTER evaluating .O into the in-flight argument
    # list of an unfinished <LIST ...>
    ev('<DEFINE HOLDER (O) <LIST .O <RESUME "HOLDING">>>')
    ev("<SETG PR <PROCESS ,HOLDER>>")
    assert ev("<RESUME WRONG ,PR>") == '"HOLDING"'
    assert ev("<SUBSTITUTE RIGHT WRONG>") == "WRONG"  # the favor: old back
    assert ev("<RESUME DONE ,PR>") == "(RIGHT DONE)"  # the stacks were swept
    # and the visible-heap semantics are unchanged
    ev("<SET X (P Q)>")
    assert ev("<SUBSTITUTE Q <1 .X>>") == "P"
    assert ev(".X") == "(Q Q)"


def test_define_names_its_entry():
    # The era library writes <DEFINE <ENTRY name> (args) body> -- ENTRY returns
    # the ATOM it declared, so DEFINE's name argument is a FORM to evaluate.
    # 14 files in the MIT corpus use it, CDRIVE's COMPILE among them.
    import io as _io

    import pymdl as _p

    ip = new_interpreter()
    ip.out = _io.StringIO()
    _p.evaluate_str(
        """<PACKAGE "TSTPKG">
        <DEFINE <ENTRY TWICE> (X) <* .X 2>>
        <DEFMAC <ENTRY THRICE> ("ARGS" B) <FORM * 3 !.B>>
        <ENDPACKAGE>
        <USE "TSTPKG">""",
        ip,
    )
    from pymdl.reader import Reader

    def ev(s):
        ip.out = _io.StringIO()
        return unparse(evaluate(ip, Reader(s, ip).read()))

    assert ev("<TWICE 21>") == "42"  # the FORM named the ENTRY atom
    assert ev("<THRICE 14>") == "42"


def test_newtype_decl_violation_names_the_element():
    # 14.6: a CHTYPE to a NEWTYPE carrying a Pattern must satisfy it.  When it
    # doesn't, say WHICH element and what it holds -- a NEWTYPE DECL like the
    # compiler's AC runs to nine element patterns, and "does not satisfy"
    # alone gives nothing to work from.
    import io as _io

    ip = new_interpreter()
    ip.out = _io.StringIO()
    from pymdl.reader import Reader

    def ev(s):
        ip.out = _io.StringIO()
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SET REDEFINE T>")
    ev("<NEWTYPE PAIR VECTOR '<<PRIMTYPE VECTOR> <PRIMTYPE WORD> FIX>>")
    assert ev("<TYPE <CHTYPE [1 2] PAIR>>") == "PAIR"  # satisfies it
    with pytest.raises(MDLError) as e:
        ev("<CHTYPE [FOO 2] PAIR>")  # element 1 is an ATOM
    assert "element 1" in str(e.value)
    assert "PRIMTYPE WORD" in str(e.value)


def test_decl_keywords_are_root_atoms():
    # 14.1's DECL keywords that are not TYPE names must be ROOT atoms, as the
    # TYPE names already are.  Era code compares them BY IDENTITY -- the
    # compiler's CHKDCL validates a pattern with
    # <MEMQ .X '![STRUCTURED LOCATIVE APPLICABLE ANY!]> -- so a package that
    # interned its own ANY would make <TYPE-AND ANY FIX> answer FALSE.
    import io as _io

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        ip.out = _io.StringIO()
        return unparse(evaluate(ip, Reader(s, ip).read()))

    # exactly the four VTS tests -- and no more: a name pre-interned in ROOT
    # cannot be claimed by <ENTRY>, and COMPDEC's 320-name list contains both
    # NAME and NO-RETURN, so interning those aborted its ENTRY partway and left
    # later entries (LVARTBL) unexported.
    for kw in ("ANY", "STRUCTURED", "LOCATIVE", "APPLICABLE"):
        assert ev('<LOOKUP "%s" <ROOT>>' % kw) == kw
    for kw in ("NAME", "NO-RETURN"):  # both are COMPDEC ENTRYs
        assert ev('<LOOKUP "%s" <ROOT>>' % kw) == "#FALSE ()", kw
    # a PACKAGE can still claim those as ENTRYs
    ev('<PACKAGE "TSTENT">')
    assert ev("<ENTRY NAME NO-RETURN>") != "#FALSE ()"
    ev("<ENDPACKAGE>")
    # and a PACKAGE's reads resolve to that same atom, not a local one
    ev('<PACKAGE "TSTKW">')
    assert ev('<==? ANY <LOOKUP "ANY" <ROOT>>>') == "T"
    ev("<ENDPACKAGE>")


def test_direct_list_representation_shares_its_tail():
    # 7.6: "if .L is a LIST, <LIST !.L> makes a copy of .L whereas (!.L)
    # doesn't."  Direct representation conses onto the spliced LIST, so the
    # old list IS the new one's tail; only the LIST SUBR copies.  CODGEN's
    # ADD:STACK grows its stack model with <SET STK (0 !.STK)> and STACK:L
    # then walks by REST until <==? .TO .FROM>, which only terminates on that.
    import io as _io

    from pymdl.reader import Reader

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        ip.out = _io.StringIO()
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<SET L (1 2)>")
    assert ev("(0 !.L)") == "(0 1 2)"  # same elements
    assert ev("<==? <REST (0 !.L)> .L>") == "T"  # ... sharing the tail
    assert ev("<==? (!.L) .L>") == "T"  # (!.L) does not copy
    assert ev("<==? <LIST !.L> .L>") == "#FALSE ()"  # the SUBR does
    assert ev("<==? <REST (9 8 !.L) 2> .L>") == "T"  # a longer prefix
    ev("<SET M (0 !.L)>")  # and the sharing is real
    ev("<PUT .M 2 99>")
    assert ev(".L") == "(99 2)"
    # the walk the compiler does: REST down to the shared tail, by identity
    assert (
        ev(
            "<PROG ((F (7 !.L)) (N 0)) <REPEAT () <AND <==? .F .L> <RETURN .N>>"
            " <SET F <REST .F>> <SET N <+ .N 1>>>>"
        )
        == "1"
    )


def test_ch15_trailer_resolution_is_path_dependent():
    # 15.3, and the manual's own INCO warning: "trailer notation ... will not
    # work within the current BLOCK".  The trailer's oblist NAME is itself an
    # ATOM read along the current .OBLIST path -- so inside a BLOCK that hides
    # the oblist where TESTOB's name atom lives, `ZZ!-TESTOB` names a DIFFERENT
    # variable (a fresh TESTOB atom in the first path oblist, naming a fresh
    # oblist).  MDL 55, measured 2026-08-31 with exactly this sequence:
    #
    #     <SETG OB <MOBLIST TESTOB>>  <INSERT "ZZ" ,OB>  <SET ZZ!-TESTOB 5>
    #     <BLOCK (,OB <ROOT>)>  .ZZ!-TESTOB  <ENDBLOCK>  .ZZ!-TESTOB
    #
    #     inside the block:  *ERROR* UNBOUND-VARIABLE ZZ!-TESTOB LVAL
    #     after ENDBLOCK:    5
    #
    # This was misfiled for a day as a pymdl reader bug ("the trailer applied
    # twice": the in-block atom's oblist tag reads 'TESTOB!-TESTOB').  The tag
    # is pymdl's spelling of the fresh oblist the ERA ALSO creates; the
    # behaviour is identical.  Only the error banner differs -- the era prints
    # the atom's minimal trailer, we print the full internal tag -- which is
    # the open trailer-print-depth question, not an identity one.
    import io as _io

    import pytest

    ip = new_interpreter()
    ip.out = _io.StringIO()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    from pymdl.reader import Reader

    ev("<SETG OB <MOBLIST TESTOB>>")
    ev('<INSERT "ZZ" ,OB>')
    assert ev("<SET ZZ!-TESTOB 5>") == "5"
    ev("<BLOCK (,OB <ROOT>)>")
    with pytest.raises(MDLError) as ei:  # a different variable in here
        ev(".ZZ!-TESTOB")
    # and the era's BANNER spells that atom with the 15.4 MINIMAL trailer
    # under the path in force -- `ZZ!-TESTOB`, one component, because the
    # fresh oblist's name atom is first-of-its-pname on the block path.
    # (The cell KEY is ZZ!-TESTOB!-TESTOB; str(e) keeps that, naming the
    # exact cell, but what the era's user SEES is the minimal spelling.)
    from pymdl.subrs.builtins2 import canonical_args
    from pymdl.subrs.io import _render

    irritant = canonical_args(ip, ei.value)[1]
    assert _render(ip, unparse, irritant) == "ZZ!-TESTOB"
    ev("<ENDBLOCK>")
    assert ev(".ZZ!-TESTOB") == "5"  # the top-level atom again
    # off the block path, the SAME fresh atom needs the chain: era PRIN1s
    # ZZ!-TESTOB!-TESTOB at top level (measured 2026-08-31, both spellings)
    assert _render(ip, unparse, irritant) == "ZZ!-TESTOB!-TESTOB"
