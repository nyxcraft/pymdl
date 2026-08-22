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


def test_offsetting_subrs_check_their_count_argument():
    # MDL 55 (2026-08-16), banners read off its own listener: the count
    # argument is CHECKED, and the error names the argument POSITION with the
    # SUBR as its irritant --
    #   <REST (1 2) "A">        SECOND-ARG-WRONG-TYPE REST
    #   <BACK <REST (1 2)> "A"> SECOND-ARG-WRONG-TYPE BACK
    #   <SUBSTRUC "AB" "X" 1>   ARG-WRONG-TYPE SUBSTRUC
    # pymdl used to reach for .value and die of a Python TypeError instead.
    # A LIST has no back-pointer, and the 55 says so per operation:
    #   <TOP (1 2)>             FIRST-ARG-WRONG-TYPE TOP
    #   <BACK (1 2)>            SECOND-ARG-WRONG-TYPE BACK
    ip = _ip()
    for form, err in (('<REST \'(1 2) "A">', "SECOND-ARG-WRONG-TYPE"),
                      ('<BACK <REST \'(1 2)> "A">', "SECOND-ARG-WRONG-TYPE"),
                      ('<SUBSTRUC "AB" "X" 1>', "ARG-WRONG-TYPE"),
                      ("<TOP '(1 2)>", "FIRST-ARG-WRONG-TYPE"),
                      ("<BACK '(1 2)>", "SECOND-ARG-WRONG-TYPE"),
                      ("<BACK '(1 2) 1>", "SECOND-ARG-WRONG-TYPE")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == err, form
    # and the legal calls still work
    assert ev(ip, "<REST '(1 2 3) 2>") == "(3)"
    assert ev(ip, '<SUBSTRUC "ABC" 1 2>') == '"BC"'
    assert ev(ip, '<TOP <REST "AB">>') == '"AB"'


def test_the_checks_that_used_to_crash_or_be_skipped():
    # MDL 55 (2026-08-16), every banner read off its own listener and
    # re-verified against pymdl's with tools/oracle/errsweep.py (0/8 differ):
    #   <CHUTYPE 5 LIST>      FIRST-ARG-WRONG-TYPE CHUTYPE  (was AttributeError)
    #   <ILIST "A"> and kin   ARG-WRONG-TYPE <subr>         (was TypeError)
    #   <UNPARSE 1 "A">       SECOND-ARG-WRONG-TYPE UNPARSE (answered "1")
    #   <FLATSIZE (1) "A">    SECOND-ARG-WRONG-TYPE FLATSIZE(answered 3)
    #   <FLATSIZE (1) 5 "A">  ARG-WRONG-TYPE FLATSIZE       (answered 3)
    #   <GROW [1 2] "A" 0>    SECOND-ARG-WRONG-TYPE GROW    (grew nothing)
    #   <PRIN1 1 2> and kin   BAD-CHANNEL <subr>            (printed anyway)
    ip = _ip()
    cases = [("<CHUTYPE 5 LIST>", "FIRST-ARG-WRONG-TYPE"),
             ('<CHUTYPE "AB" LIST>', "FIRST-ARG-WRONG-TYPE"),
             ('<ILIST "A">', "ARG-WRONG-TYPE"),
             ('<IVECTOR "A">', "ARG-WRONG-TYPE"),
             ('<IUVECTOR "A">', "ARG-WRONG-TYPE"),
             ('<ISTRING "A">', "ARG-WRONG-TYPE"),
             ('<UNPARSE 1 "A">', "SECOND-ARG-WRONG-TYPE"),
             ('<FLATSIZE \'(1) "A">', "SECOND-ARG-WRONG-TYPE"),
             ('<FLATSIZE \'(1) 5 "A">', "ARG-WRONG-TYPE"),
             ('<GROW [1 2] "A" 0>', "SECOND-ARG-WRONG-TYPE"),
             ("<PRIN1 1 2>", "BAD-CHANNEL"), ("<PRINC 1 2>", "BAD-CHANNEL"),
             ("<PRINT 1 2>", "BAD-CHANNEL"), ("<TERPRI 5>", "BAD-CHANNEL"),
             ("<CRLF 5>", "BAD-CHANNEL")]
    for form, err in cases:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == err, form
    # the legal calls are untouched
    assert ev(ip, "<UNPARSE 9>") == '"9"'
    assert ev(ip, "<UNPARSE 9 8>") == '"11"'
    assert ev(ip, "<FLATSIZE '(1) 100>") == "3"
    assert ev(ip, "<ILIST 3 0>") == "(0 0 0)"
    assert ev(ip, '<ISTRING 2 !\\A>') == '"AA"'
    assert ev(ip, "<TYPE <CHUTYPE <IUVECTOR 2> FORM>>") == "UVECTOR"
    assert ev(ip, "<PRIN1 1>") == "1" and ev(ip, "<CRLF>") == "T"


def test_too_few_arguments_does_not_crash():
    # A SUBR indexes its arguments directly, so calling one short used to raise
    # a Python IndexError straight out of the listener -- the era never shows a
    # Python error.  MDL 55 (2026-08-16) names it, uniformly except for EVAL:
    #   <NTH> <REST> <TOP> <PUT (1 2) 1> <MEMQ 1> <CHTYPE 1> <ASCII>
    #   <PUTREST (1)> <SUBSTRUC> <PUTPROP 1>   TOO-FEW-ARGUMENTS-SUPPLIED <subr>
    #   <EVAL>                                 WRONG-NUMBER-OF-ARGUMENTS EVAL
    #   <GROW [1]> <GROW [1] 1>                TOO-FEW-ARGUMENTS-SUPPLIED GROW
    # GROW is the awkward one: it takes all THREE, so a missing amount is not
    # an IndexError the generic catch could see -- pymdl defaulted it to 0.
    ip = _ip()
    for form in ("<NTH>", "<REST>", "<TOP>", "<PUT '(1 2) 1>", "<MEMQ 1>",
                 "<CHTYPE 1>", "<ASCII>", "<PUTREST '(1)>", "<SUBSTRUC>",
                 "<PUTPROP 1>", "<GROW [1]>", "<GROW [1] 1>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-FEW-ARGUMENTS-SUPPLIED", form
    with pytest.raises(MDLError) as e:
        ev(ip, "<EVAL>")
    assert e.value.message == "WRONG-NUMBER-OF-ARGUMENTS"
    assert ev(ip, "<GROW [1] 1 0>").startswith("[1 #LOSE")   # grew by one


def test_the_error_atom_names_the_argument_position():
    # MDL 55 (2026-08-16), each banner read off its own listener and
    # re-verified against pymdl's with tools/oracle/errsweep.py (0/8 differ per
    # batch).  The atom is PER-SUBR: BACK is always SECOND, applying a FIX
    # blames NTH, SET differs from its own siblings, and the variadic
    # constructors stay unpositioned.
    ip = _ip()
    positional = [
        ("<REST 5>", "FIRST-ARG-WRONG-TYPE"), ("<NTH 5 1>", "FIRST-ARG-WRONG-TYPE"),
        ("<TOP 5>", "FIRST-ARG-WRONG-TYPE"), ("<BACK 5>", "SECOND-ARG-WRONG-TYPE"),
        ("<PUTREST 5 '(1)>", "FIRST-ARG-WRONG-TYPE"),
        ("<PUTREST '(1) 5>", "SECOND-ARG-WRONG-TYPE"),
        ("<1 5>", "FIRST-ARG-WRONG-TYPE"),          # ... naming NTH
        ("<LENGTH 5>", "FIRST-ARG-WRONG-TYPE"), ('<ABS "A">', "FIRST-ARG-WRONG-TYPE"),
        ("<SET 5 1>", "FIRST-ARG-WRONG-TYPE"),      # but SETG/LVAL/GVAL differ
        ("<SPNAME 5>", "FIRST-ARG-WRONG-TYPE"), ("<PNAME 5>", "FIRST-ARG-WRONG-TYPE"),
        ('<ASCII "AB">', "FIRST-ARG-WRONG-TYPE"), ("<ATOM 5>", "FIRST-ARG-WRONG-TYPE"),
        ("<INSERT 5 <ROOT>>", "FIRST-ARG-WRONG-TYPE"),
        ('<INSERT "A" 5>', "SECOND-ARG-WRONG-TYPE"),
        ("<EVAL 1 2>", "SECOND-ARG-WRONG-TYPE"),
        ("<SETG 5 1>", "NON-ATOMIC-ARGUMENT"), ("<LVAL 5>", "NON-ATOMIC-ARGUMENT"),
        ("<GVAL 5>", "NON-ATOMIC-ARGUMENT"), ("<VALUE 5>", "NON-ATOMIC-ARGUMENT"),
        ("<TYPEPRIM 5>", "NON-ATOMIC-ARGUMENT"),
        ("<CHTYPE 1 LIST>", "STORAGE-TYPES-DIFFER"),
        ("<CHTYPE 0 PROCESS>", "STORAGE-TYPES-DIFFER"),
        ('<LSH "A" 1>', "FIRST-ARG-WRONG-TYPE"),    # fixed arity: positional
        ('<ROT "A" 1>', "FIRST-ARG-WRONG-TYPE"),
        ("<STRING 5>", "ARG-WRONG-TYPE"),           # variadic: no position
        ("<CHTYPE 1 SUBR>", "CANT-CHTYPE-INTO"),    # primtypes AGREE: the other case
    ]
    for form, err in positional:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == err, form
    # <TYPEPRIM 5> banners the OBJECT too: "NON-ATOMIC-ARGUMENT / 5 / TYPEPRIM"
    with pytest.raises(MDLError) as e:
        ev(ip, "<TYPEPRIM 5>")
    assert [unparse(x) for x in e.value._era_args][1:] == ["5", "TYPEPRIM"]
    # and the legal calls are untouched
    assert ev(ip, "<REST '(1 2 3)>") == "(2 3)" and ev(ip, "<LENGTH '(1 2)>") == "2"
    assert ev(ip, "<ABS -3>") == "3" and ev(ip, "<1 '(7 8)>") == "7"
    assert ev(ip, '<STRING "A" !\\B>') == '"AB"' and ev(ip, "<EVAL 1>") == "1"
    assert ev(ip, "<LSH 1 1>") == "#WORD *000000000002*"
    assert ev(ip, "<ROT 1 1>") == "#WORD *000000000002*"


def test_the_measured_argument_table():
    # Round 20: `src/pymdl/subrs/argcheck.py` holds what the 55 answered to a
    # full sweep of the appendix-2 battery (2026-08-16: 33 batches, 260 forms,
    # 128 differing across 93 SUBRs -- tools/oracle/errsweep.py drives both
    # real listeners and diffs the banners).  A sample, including every
    # irregularity that made the table necessary rather than a rule.
    ip = _ip()
    cases = [
        # SUBRs that used to answer a value where the 55 errors
        ("<CLOSE>", "TOO-FEW-ARGUMENTS-SUPPLIED"),
        ("<CLOSE 5>", "FIRST-ARG-WRONG-TYPE"),
        ("<FILE-LENGTH 5>", "FIRST-ARG-WRONG-TYPE"),
        ("<SQUOTA>", "TOO-FEW-ARGUMENTS-SUPPLIED"),
        ("<TTYECHO ,OUTCHAN>", "TOO-FEW-ARGUMENTS-SUPPLIED"),
        ('<ACCESS ,OUTCHAN "A">', "SECOND-ARG-WRONG-TYPE"),
        ('<BYTES "A">', "FIRST-ARG-WRONG-TYPE"),
        ("<CONS 1 5>", "SECOND-ARG-WRONG-TYPE"),
        # the positional renames
        ("<AT 5>", "FIRST-ARG-WRONG-TYPE"),
        ("<EMPTY? 5>", "FIRST-ARG-WRONG-TYPE"),
        ('<ATAN "A">', "FIRST-ARG-WRONG-TYPE"),
        ('<SQRT "A">', "FIRST-ARG-WRONG-TYPE"),
        ("<BOUND? 5>", "NON-ATOMIC-ARGUMENT"),
        ("<GASSIGNED? 5>", "NON-ATOMIC-ARGUMENT"),
        ("<UNASSIGN 5>", "NON-ATOMIC-ARGUMENT"),
        # ... and the irregularities: these are NOT "too few"
        ("<BYTE-SIZE>", "WRONG-NUMBER-OF-ARGUMENTS"),
        ("<FLATSIZE 1>", "WRONG-NUMBER-OF-ARGUMENTS"),
        ("<LOAD>", "WRONG-NUMBER-OF-ARGUMENTS"),
        ("<EVENT>", "SECOND-ARG-WRONG-TYPE"),      # with NO arguments at all
        ("<ITUPLE>", "NOT-IN-ARG-LIST"),           # about WHERE it was called
    ]
    for form, err in cases:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == err, form
    # the legal calls the table must not touch
    assert ev(ip, "<+ 1 2>") == "3"
    assert ev(ip, "<EMPTY? '()>") == "T"
    assert ev(ip, "<COS 0.0>") == "1.0"
    assert ev(ip, "<SQRT 4.0>") == "2.0"
    assert ev(ip, "<CONS 1 '(2)>") == "(1 2)"
    assert ev(ip, "<BOUND? FOO>") == "#FALSE ()"
    assert ev(ip, "<COND (T 1)>") == "1"           # an FSUBR: forms, not values


def test_fsubrs_are_counted_but_not_typed():
    # An FSUBR's arguments arrive UNEVALUATED, so the table counts them and
    # stops there -- testing the TYPE of a raw FORM would reject working code.
    from pymdl.subrs.argcheck import CHECKS, check
    ip = _ip()
    assert ev(ip, "<PROG () 1>") == "1"
    assert ev(ip, "<REPEAT () <RETURN 7>>") == "7"
    # UNWIND is in the table for its arity, and shape checks are skipped
    check("UNWIND", [1, 2], shapes=False)          # must not raise
    assert "UNWIND" in CHECKS


def test_what_the_second_sweep_found():
    # Round 21: re-running the whole battery against the finished table left
    # 20 differing forms of 260 (from 128), and these are the real ones.
    # MDL 55, 2026-08-16.
    ip = _ip()
    # not naming -- BEHAVIOUR
    assert ev(ip, "<LENGTH <MOBLIST>>") == "13"    # no argument: a fresh OBLIST
    for form, err in (("<DECL? 1 5>", "BAD-TYPE-SPECIFICATION"),
                      ("<DECL? 1 '(1 2)>", "BAD-TYPE-SPECIFICATION"),
                      ("<OFFSET 1 5>", "SECOND-ARG-WRONG-TYPE"),
                      ("<TUPLE 1>", "NOT-IN-ARG-LIST"),
                      ("<ITUPLE 1>", "NOT-IN-ARG-LIST"),
                      ("<PCODE 5 0>", "FIRST-ARG-WRONG-TYPE"),
                      ('<PCODE "AB" "A">', "SECOND-ARG-WRONG-TYPE"),
                      ("<RSUBR-ENTRY 5 1>", "FIRST-ARG-WRONG-TYPE"),
                      # the atom follows the POSITION, and GROW proves it
                      ('<GROW [1] "A" 0>', "SECOND-ARG-WRONG-TYPE"),
                      ('<GROW [1] 1 "A">', "THIRD-ARG-WRONG-TYPE"),
                      # TAG's own oddity: one argument supplied, and the 55
                      # still says WRONG-NUMBER-OF-ARGUMENTS
                      ("<TAG 5>", "WRONG-NUMBER-OF-ARGUMENTS")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == err, form
    # <ON ...> banners the SUBR that REJECTED the argument, not the one called
    with pytest.raises(MDLError) as e:
        ev(ip, '<ON "AB" 1 "A">')
    assert e.value.message == "SECOND-ARG-WRONG-TYPE"
    assert unparse(e.value._era_args[-1]) == "EVENT"
    # and the legal calls
    assert ev(ip, "<DECL? 1 FIX>") == "T"
    assert ev(ip, "<DECL? 1 '<OR FIX FLOAT>>") == "T"
    assert ev(ip, "<GROW [1] 1 0>").startswith("[1 #LOSE")
    assert ev(ip, '<PCODE "AB" 0>') == '%<PCODE "AB" 0>'


def test_strcomp_kinds_must_match():
    # Round 22: STRCOMP takes two STRINGs *or* two ATOMs, and the KINDS must
    # MATCH.  MDL 55 (2026-08-16) answers BOTH <STRCOMP "A" FOO> and
    # <STRCOMP FOO "A"> with SECOND-ARG-WRONG-TYPE, while <STRCOMP FOO BAR>
    # is 1 and <STRCOMP "A" "B"> is -1.  No per-position shape rule can say
    # "these two agree", so argcheck grew a CROSS check for it.
    ip = _ip()
    for form in ('<STRCOMP "A" FOO>', '<STRCOMP FOO "A">'):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "SECOND-ARG-WRONG-TYPE", form
    assert ev(ip, "<STRCOMP FOO BAR>") == "1"
    assert ev(ip, '<STRCOMP "A" "B">') == "-1"
    # the per-position checks still answer first
    with pytest.raises(MDLError) as e:
        ev(ip, '<STRCOMP 5 "AB">')
    assert e.value.message == "FIRST-ARG-WRONG-TYPE"


def test_a_functions_arity_error_names_the_applier():
    # Round 26: a FUNCTION's own arity error names the APPLIER -- and only two
    # names ever appear.  MDL 55 (2026-08-16):
    #   <PROG () <DEFINE F () 1> <F 5>>          TOO-MANY-...-SUPPLIED EVAL
    #   <<FUNCTION () 1> 5>                      TOO-MANY-...-SUPPLIED EVAL
    #   <APPLY <FUNCTION () 1> 5>                TOO-MANY-...-SUPPLIED APPLY
    #   <MAPF ,LIST <FUNCTION (A B) 1> '(1 2)>   TOO-FEW-...-SUPPLIED  APPLY
    # EVAL when a FORM is being evaluated, APPLY for every path through the
    # era's APPLY (APPLY itself, the mappers, RESUME starting a PROCESS).
    ip = _ip()
    cases = [
        ("<PROG () <DEFINE ZF9 () 1> <ZF9 5>>", "TOO-MANY-ARGUMENTS-SUPPLIED",
         "EVAL"),
        ("<<FUNCTION () 1> 5>", "TOO-MANY-ARGUMENTS-SUPPLIED", "EVAL"),
        ("<PROG () <DEFINE ZF8 (A) 1> <ZF8>>", "TOO-FEW-ARGUMENTS-SUPPLIED",
         "EVAL"),
        ("<APPLY <FUNCTION () 1> 5>", "TOO-MANY-ARGUMENTS-SUPPLIED", "APPLY"),
        ("<APPLY <FUNCTION (A) 1>>", "TOO-FEW-ARGUMENTS-SUPPLIED", "APPLY"),
        ("<MAPF ,LIST <FUNCTION (A B) 1> '(1 2)>",
         "TOO-FEW-ARGUMENTS-SUPPLIED", "APPLY"),
        ("<PROG () <SET P <PROCESS <FUNCTION () 5>>> <RESUME 0 .P>>",
         "TOO-MANY-ARGUMENTS-SUPPLIED", "APPLY"),
    ]
    for form, name, who in cases:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == name, form
        args = getattr(e.value, "_era_args", [])
        assert [a.name for a in args] == [name, who], form


def test_gdecl_allocates_the_global_cell():
    # Round 26: <GDECL> DECLARES a global, and declaring it allocates its value
    # cell.  MDL 55 (2026-08-16), after a bare <GDECL (X) FIX>:
    #   <GASSIGNED? X>        #FALSE ()      <GBOUND? X>          T
    #   <TYPE <GLOC X>>       LOCD           <IN <GLOC X>>        #UNBOUND ...
    #   <GET-DECL <GLOC X>>   FIX
    # pymdl keyed "assigned" by dict presence, so GLOC answered NO-GVAL-SLOT.
    ip = _ip()
    assert ev(ip, "<PROG () <GDECL (ZQ1) FIX> <GASSIGNED? ZQ1>>") == "#FALSE ()"
    assert ev(ip, "<PROG () <GDECL (ZQ2) FIX> <GBOUND? ZQ2>>") == "T"
    assert ev(ip, "<PROG () <GDECL (ZQ3) FIX> <TYPE <GLOC ZQ3>>>") == "LOCD"
    assert (ev(ip, "<PROG () <GDECL (ZQ4) FIX> <IN <GLOC ZQ4>>>")
            == "#UNBOUND *777777777777*")
    assert ev(ip, "<PROG () <GDECL (ZQ5) FIX> <GET-DECL <GLOC ZQ5>>>") == "FIX"
    # ... and reading it is still UNASSIGNED, until a SETG
    with pytest.raises(MDLError):
        ev(ip, "<PROG () <GDECL (ZQ6) FIX> ,ZQ6>")
    assert ev(ip, "<PROG () <GDECL (ZQ7) FIX> <SETG ZQ7 5> ,ZQ7>") == "5"


def test_a_digit_above_nine_is_not_a_letter():
    # Round 26: UNPARSE's digits are '0'+d, with no letter table.  MDL 55
    # (2026-08-16): <UNPARSE 10 16> ":" , <UNPARSE 26 16> "1:" ,
    # <UNPARSE 255 16> "??" -- ASCII '0' is 0x30, so 10 lands on ':' and 15
    # on '?'.  Not an inverse of PARSE: the READER's digits stop at 9, so
    # <PARSE "1:" 16> is the ATOM `1:` on both sides.
    ip = _ip()
    assert ev(ip, "<UNPARSE 10 16>") == '":"'
    assert ev(ip, "<UNPARSE 26 16>") == '"1:"'
    assert ev(ip, "<UNPARSE 255 16>") == '"??"'
    assert ev(ip, "<UNPARSE 255 2>") == '"11111111"'      # below 10, unchanged
    assert ev(ip, "<UNPARSE 255>") == '"255"'
    assert ev(ip, '<TYPE <PARSE "1:" 16>>') == "ATOM"


def test_a_surplus_argument_is_an_error():
    # Round 27: `errforms` generates ILLEGAL calls at the documented arity and
    # `valforms` LEGAL ones, so a call that is legal except for ONE argument
    # too many was in neither -- and argcheck's own `most` field was never
    # populated (0 of 88 entries).  tools/oracle/surplus.py appends an argument
    # to valforms' already-agreeing calls: 41 of 66 differed.
    #
    # The ATOM does not follow from the arity.  MDL 55 (2026-08-16) answers
    # LSH and ROT with WRONG-NUMBER-OF-ARGUMENTS where their neighbours say
    # TOO-MANY-ARGUMENTS-SUPPLIED -- the same per-SUBR irregularity rounds
    # 13-22 found in the wrong-type atoms.
    ip = _ip()
    too_many = [
        "<MOD -7 2 0>", "<ABS -5 0>", "<FIX 2.7 0>", "<FLOAT 3 0>",
        "<0? 0 0>", "<1? 1 0>", "<G? 1 1.0 0>", "<L=? 1 1.0 0>",
        "<==? 1 1.0 0>", "<=? 1 1.0 0>", "<NOT <> 0>", '<LENGTH "" 0>',
        '<NTH "ABC" 2 0>', "<ASCII 65 0>", '<STRCOMP "A" "B" 0>',
        '<ISTRING 3 !\\X 0>', '<EMPTY? "" 0>', "<TOP <REST '[1 2 3] 2> 0>",
        "<PUTREST '(1 2) '(9) 0>", "<CONS 1 '(2) 0>", "<MEMBER 2 '(1 2 3) 0>",
        "<MEMQ 2 '(1 2 3) 0>", "<LENGTH? '(1 2 3) 5 0>", "<ILIST 3 0 0>",
        "<IVECTOR 2 1 0>", "<GROW '[1] 1 0 0>", "<TYPE 1 0>",
        "<PRIMTYPE '<+ 1 1> 0>", "<TYPEPRIM FORM 0>", "<CHTYPE 1 WORD 0>",
        "<STRUCTURED? '(1) 0>", "<APPLICABLE? ,+ 0>", "<MONAD? 1 0>",
        "<VALID-TYPE? FIX 0>", "<DECL? 1 FIX 0>",
    ]
    for form in too_many:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-MANY-ARGUMENTS-SUPPLIED", form
    for form in ("<LSH 1 35 0>", "<ROT 1 -1 0>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "WRONG-NUMBER-OF-ARGUMENTS", form
    # the legal counts still answer
    assert ev(ip, "<ABS -5>") == "5" and ev(ip, "<LSH 1 3>") == "#WORD *000000000010*"
    assert ev(ip, "<GROW '[1] 1 0>") != ""      # 3 is GROW's maximum, not 2


def test_the_mapper_says_illegal_segment():
    # Round 27: a mapper STEPS a SEGMENT over each structure, so an argument it
    # cannot step is ILLEGAL-SEGMENT, not ARG-WRONG-TYPE.  MDL 55 (2026-08-16):
    # <MAPF ,LIST ,LENGTH '(1) 0> is ILLEGAL-SEGMENT MAPF, MAPR likewise.
    ip = _ip()
    for form, who in (("<MAPF ,LIST ,LENGTH '(1) 0>", "MAPF"),
                      ("<MAPR ,LIST ,LENGTH '(1) 0>", "MAPR")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "ILLEGAL-SEGMENT", form
        assert [a.name for a in e.value._era_args] == ["ILLEGAL-SEGMENT", who]


def test_eqvb_folds_left():
    # Round 27: EQV folded LEFT, not "NOT of the XOR of all" -- the two agree
    # at two arguments and part company at three.  MDL 55 (2026-08-16):
    # <EQVB 5> is 5 (the identity), <EQVB 12 10 0> *...006*, <EQVB 5 3 1>
    # *...007*; pymdl answered *...772*, *...771* and *...770*.
    ip = _ip()
    assert ev(ip, "<EQVB 5>") == "#WORD *000000000005*"
    assert ev(ip, "<EQVB 12 10 0>") == "#WORD *000000000006*"
    assert ev(ip, "<EQVB 5 3 1>") == "#WORD *000000000007*"
    assert ev(ip, "<EQVB 12 10>") == "#WORD *777777777771*"   # unchanged
    assert ev(ip, "<EQVB>") == "#WORD *777777777777*"


def test_parse_takes_the_radix_literally():
    # Round 27: the era runs `val = val*radix + (ch - '0')` and checks NOTHING
    # -- not that a digit is below the radix, not that the radix is sane.
    # MDL 55 (2026-08-16): <PARSE "123" 3> is 18 ('3' is taken as a digit),
    # <PARSE "123" 1> is 6, <PARSE "123" 0> is 3 and <PARSE "123" -2> is 3.
    # pymdl clamped a radix below 2 up to 10 and rejected an out-of-range digit.
    ip = _ip()
    assert ev(ip, '<PARSE "123" 3>') == "18"
    assert ev(ip, '<PARSE "123" 1>') == "6"
    assert ev(ip, '<PARSE "123" 0>') == "3"
    assert ev(ip, '<PARSE "123" -2>') == "3"
    # a character outside 0-9 still ends the attempt -- the token is an ATOM
    assert ev(ip, '<PARSE "FF" 16>') == "FF"
    # and the ordinary radices are untouched
    assert ev(ip, '<PARSE "123">') == "123" and ev(ip, '<PARSE "10" 8>') == "8"


def test_the_surplus_sweep_widened():
    # Round 28: 53 more heads, from surplus.BASELINES -- SUBRs valforms never
    # calls -- each emitted WITH its baseline so a failing baseline marks its
    # surplus row uninformative.  MDL 55, 2026-08-16.
    ip = _ip()
    ones = ["<SIN 0 0>", "<COS 0 0>", "<ATAN 0 0>", "<EXP 0 0>", "<LOG 1 0>",
            "<SQRT 4 0>", "<UTYPE '![1 2!] 0>", "<PRIMTYPE-C WORD 0>",
            "<INDEX <OFFSET 1 '<LIST FIX>> 0>", "<IN <AT '(1 2) 1> 0>",
            "<GET-DECL <OFFSET 1 '<LIST FIX>> 0>", "<SPNAME FOO 0>",
            "<PNAME FOO 0>", '<ATOM "ZQA" 0>', "<GASSIGNED? ZQB 0>",
            "<GBOUND? ZQC 0>", "<MANIFEST? ZQF 0>", "<LOCATIVE? 1 0>",
            "<LEGAL? 1 0>"]
    twos = ["<CHUTYPE '![1 2!] FIX 0>", "<OFFSET 1 '<LIST FIX> 0>",
            "<AT '(1 2) 1 0>", "<SETLOC <AT '(1 2) 1> 9 0>", "<BITS 3 0 0>",
            "<GETBITS 255 <BITS 3 0> 0>", '<LOOKUP "REST" <ROOT> 0>',
            "<N==? 1 1 0>", "<N=? 1 1 0>", "<G=? 2 1 0>", "<L? 1 2 0>"]
    for form in ones + twos + ["<PUTBITS 255 <BITS 3 0> 1 0>"]:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-MANY-ARGUMENTS-SUPPLIED", form
    # BYTE-SIZE joins LSH and ROT in the other family
    with pytest.raises(MDLError) as e:
        ev(ip, "<BYTE-SIZE <BYTES 7 1> 0>")
    assert e.value.message == "WRONG-NUMBER-OF-ARGUMENTS"
    # and the ones that legitimately take the extra argument still do
    assert ev(ip, "<LIST 1 2 0>") == "(1 2 0)"          # variadic
    assert ev(ip, "<GET ZQJ ZQK 0>") == "0"             # the optional DEFAULT
    assert ev(ip, "<GETPROP ZQH ZQI 0>") == "0"


def test_primtype_c_prints_as_a_read_eval_form():
    # Round 28: the 55 answers <PRIMTYPE-C WORD> with %<PRIMTYPE-C WORD>, like
    # its TYPE-C/TYPE-W neighbours; pymdl printed the raw code as
    # #PRIMTYPE-C *000000000123*, which no reader could take back.
    ip = _ip()
    assert ev(ip, "<PRIMTYPE-C WORD>") == "%<PRIMTYPE-C WORD>"
    assert ev(ip, "<PRIMTYPE-C LIST>") == "%<PRIMTYPE-C LIST>"
    assert ev(ip, "<TYPE-C FIX>") == "%<TYPE-C FIX WORD>"      # unchanged


def test_index_names_the_position():
    # Round 28: MDL 55 (2026-08-16) answers <INDEX <REST '(1 2 3) 1>> with
    # FIRST-ARG-WRONG-TYPE INDEX; pymdl said the generic ARG-WRONG-TYPE.
    # Only the ATOM is asserted -- which values INDEX accepts is not measured.
    ip = _ip()
    with pytest.raises(MDLError) as e:
        ev(ip, "<INDEX <REST '(1 2 3) 1>>")
    assert e.value.message == "FIRST-ARG-WRONG-TYPE"
    assert [a.name for a in e.value._era_args] == ["FIRST-ARG-WRONG-TYPE",
                                                   "INDEX"]


def test_type_c_second_argument_is_a_three_way():
    # Round 29: what the 55 answers for TYPE-C/TYPE-W's optional PRIMTYPE is
    # three different atoms, where pymdl had one (BAD-PRIMTYPEC) and accepted
    # the third case outright.  MDL 55 (2026-08-17):
    #   <TYPE-C FIX "WORD">      SECOND-ARG-WRONG-TYPE   (not an ATOM)
    #   <TYPE-C FIX NOSUCHPRIM>  BAD-TYPE-NAME           (names no type)
    #   <TYPE-C FIX LIST>        STORAGE-TYPES-DIFFER    (primtype mismatch)
    ip = _ip()
    for who in ("TYPE-C", "TYPE-W"):
        for arg, name in (('"WORD"', "SECOND-ARG-WRONG-TYPE"),
                          ("NOSUCHPRIM", "BAD-TYPE-NAME"),
                          ("LIST", "STORAGE-TYPES-DIFFER")):
            form = "<%s FIX %s>" % (who, arg)
            with pytest.raises(MDLError) as e:
                ev(ip, form)
            assert e.value.message == name, form
            assert [a.name for a in e.value._era_args] == [name, who], form
    # ... and <> is not a placeholder for "no primtype" either, though pymdl's
    # own test suite had used it that way (2026-08-17)
    for form in ("<TYPE-W FIX <> 5>", "<TYPE-C FIX <>>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "SECOND-ARG-WRONG-TYPE", form
    # the legal call, and the auto-NEWTYPE of an unknown type, are untouched
    assert ev(ip, "<TYPE-C FIX WORD>") == "%<TYPE-C FIX WORD>"
    assert ev(ip, "<TYPE-W FIX WORD>") == "%<TYPE-W FIX WORD>"
    assert ev(ip, "<TYPE-C NOSUCHTYPE WORD>") == "%<TYPE-C NOSUCHTYPE WORD>"
    # a TYPE-W's right half PRINTs, so the form reads back to the same word:
    # the 55 answers <TYPE-W FIX WORD 5> with %<TYPE-W FIX WORD 5>, where
    # pymdl dropped the 5
    assert ev(ip, "<TYPE-W FIX WORD 5>") == "%<TYPE-W FIX WORD 5>"


def test_assigned_and_bound_reject_a_non_environment():
    # Round 29: the second argument IS an ENVIRONMENT (or a FRAME/ACTIVATION/
    # PROCESS standing for one).  pymdl ignored anything else and answered;
    # MDL 55 (2026-08-17) rejects it -- <PROG ((X 1)) <ASSIGNED? X 1.0>> is
    # SECOND-ARG-WRONG-TYPE ASSIGNED?, and <BOUND? X 0> likewise.
    ip = _ip()
    for form, who in (("<PROG ((X 1)) <ASSIGNED? X 1.0>>", "ASSIGNED?"),
                      ("<PROG ((X 1)) <ASSIGNED? X 0>>", "ASSIGNED?"),
                      ("<PROG ((X 1)) <BOUND? X 0>>", "BOUND?")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "SECOND-ARG-WRONG-TYPE", form
        assert [a.name for a in e.value._era_args] == ["SECOND-ARG-WRONG-TYPE",
                                                       who], form
    # the one-argument form and a real environment still answer
    assert ev(ip, "<PROG ((X 1)) <ASSIGNED? X>>") == "T"
    assert ev(ip, "<PROG ((X 1)) <BOUND? X>>") == "T"
    assert ev(ip, "<PROG ((X 1)) <ASSIGNED? X <FRAME>>>") == "#FALSE ()"
    assert ev(ip, "<ASSIGNED? ZQZ <MAIN>>") == "#FALSE ()"
    # ... and the ENVIRONMENT is HONOURED, not merely tolerated: ZQY is bound
    # in the inner PROG, which the captured outer environment cannot see
    assert ev(ip, '<<FUNCTION ("BIND" E) <PROG ((ZQY 2)) '
                  "<ASSIGNED? ZQY .E>>>>") == "#FALSE ()"


def test_surplus_sweep_wave_three():
    # Round 30: 30 more heads.  MDL 55, 2026-08-17.
    ip = _ip()
    cases = ["<PUT '(1 2) 1 9 0>", "<STATE <MAIN> 0>", "<ME 0>",
             '<INSERT "ZIN1" <MOBLIST ZOB1 7> 0>',
             '<REMOVE "ZIN2" <MOBLIST ZOB2 7> 0>',
             "<GLOC ZQG1 T 0>", "<SETG ZSG1 5 0>", "<GUNASSIGN ZGU1 0>",
             "<ISTORAGE 2 1 0>", "<IBYTES 7 2 1 0>", "<IFORM 2 1 0>"]
    for form in cases:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-MANY-ARGUMENTS-SUPPLIED", form
    assert ev(ip, "<PUT '(1 2) 1 9>") == "(9 2)"      # the legal count answers


def test_manifest_rejects_a_non_atom():
    # Round 30: MANIFEST/UNMANIFEST are variadic over ATOMs, and the 55
    # (2026-08-17) answers ARG-WRONG-TYPE to <MANIFEST X 0> -- pymdl silently
    # skipped the 0 and answered T.
    ip = _ip()
    for form, who in (("<MANIFEST ZMQ1 0>", "MANIFEST"),
                      ("<UNMANIFEST ZMQ2 0>", "UNMANIFEST")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "ARG-WRONG-TYPE", form
        assert [a.name for a in e.value._era_args] == ["ARG-WRONG-TYPE", who]
    assert ev(ip, "<PROG () <MANIFEST ZMQ3> <MANIFEST? ZMQ3>>") == "T"


def test_evaltype_stores_whatever_it_is_given():
    # Round 30, the OTHER direction: pymdl was OVER-strict.  The 55
    # (2026-08-17) takes any second argument and STORES it --
    # <EVALTYPE LIST 0> answers LIST, and on a fresh type the value reads
    # back, after which evaluating an object of that type dies on its own
    # (OUT-OF-BOUNDS NTH there, the era using the 0 as a type code).
    # pymdl raised SECOND-ARG-WRONG-TYPE, refusing a call the era takes.
    ip = _ip()
    assert ev(ip, "<EVALTYPE LIST 0>") == "LIST"
    assert ev(ip, "<APPLYTYPE FIX 0>") == "FIX"
    assert ev(ip, "<PRINTTYPE FIX 0>") == "FIX"
    assert ev(ip, "<PROG () <NEWTYPE ZNQ2 LIST> <EVALTYPE ZNQ2 0> "
                  "<EVALTYPE ZNQ2>>") == "0"
    # the ATOM cases keep the checks measured in round 5
    for form, name in (("<EVALTYPE LIST NOSUCHTYPE>", "BAD-TYPE-NAME"),
                       ("<EVALTYPE LIST FIX>", "STORAGE-TYPES-DIFFER")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == name, form


def test_closure_prints_its_function_and_captures():
    # Round 30: the 55 (2026-08-17) prints
    #   <CLOSURE <FUNCTION () 1>>                #CLOSURE (#FUNCTION (() 1) ())
    #   <PROG ((A 1)) <CLOSURE <FUNCTION () .A> A>>
    #                              #CLOSURE (#FUNCTION (() .A) ((A 1)))
    # pymdl printed a bare #CLOSURE -- neither the function nor the captures.
    ip = _ip()
    assert (ev(ip, "<CLOSURE <FUNCTION () 1>>")
            == "#CLOSURE (#FUNCTION (() 1) ())")
    assert (ev(ip, "<PROG ((A 1)) <CLOSURE <FUNCTION () .A> A>>")
            == "#CLOSURE (#FUNCTION (() .A) ((A 1)))")
    assert (ev(ip, "<PROG ((A 1) (B 2)) <CLOSURE <FUNCTION () .A> A B>>")
            == "#CLOSURE (#FUNCTION (() .A) ((A 1) (B 2)))")


def test_surplus_sweep_wave_four():
    # Round 33.  MDL 55, 2026-08-17, each measured in its OWN form so nothing
    # depends on batch order -- the wave's first pass shared one atom across
    # SET/LVAL/UNASSIGN/LLOC and a failing SET changed what the later rows saw,
    # differently on each side, which is the trap valforms' docstring warns of.
    ip = _ip()
    for form in ("<GVAL MUDDLE 0>", "<PUTPROP ZP1 ZP2 7 0>", "<IUVECTOR 2 1 0>",
                 "<MOBLIST ZOB9 1 0>", "<ARGS <FRAME> 0>", "<FUNCT <FRAME> 0>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-MANY-ARGUMENTS-SUPPLIED", form
    assert ev(ip, "<GVAL MUDDLE>") == "55"            # the legal count answers


def test_the_environment_argument_is_type_checked():
    # Round 33: SET/LVAL/VALUE/UNASSIGN/LLOC take an optional ENVIRONMENT
    # (9.7.1) and pymdl ignored anything else.  MDL 55 (2026-08-17) rejects
    # it -- and note SET's environment is its THIRD argument while the banner
    # still says SECOND, the per-SUBR irregularity rounds 13-22 found in the
    # wrong-type atoms.
    ip = _ip()
    for form, who in (("<PROG ((ZA 1)) <SET ZA 2 0>>", "SET"),
                      ("<PROG ((ZB 1)) <LVAL ZB 0>>", "LVAL"),
                      ("<PROG ((ZC 1)) <VALUE ZC 0>>", "VALUE"),
                      ("<PROG ((ZD 1)) <UNASSIGN ZD 0>>", "UNASSIGN"),
                      ("<PROG ((ZE 1)) <LLOC ZE 0>>", "LLOC")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "SECOND-ARG-WRONG-TYPE", form
        assert [a.name for a in e.value._era_args] == ["SECOND-ARG-WRONG-TYPE",
                                                       who], form
    # a real ENVIRONMENT still resolves -- the check must not reject a FRAME,
    # which _env_ref cannot turn into a threshold but which IS one (the
    # over-strictness that dropped the compiler bar in round 22)
    assert ev(ip, "<PROG ((ZF 1)) <SET ZF 2 <FRAME>>>") == "2"
    assert ev(ip, "<PROG ((ZK 1)) <UNASSIGN ZK <FRAME>>>") == "ZK"
    assert ev(ip, "<PROG ((ZH 1)) <SET ZH 2>>") == "2"      # and no env at all


def test_lloc_names_the_unbound_atom():
    # Round 33: the 55 answers <LLOC ZZUNBOUND1> with
    # "UNBOUND-VARIABLE ZZUNBOUND1 LLOC" -- pymdl left the ATOM out and
    # printed only the SUBR.  Both of LLOC's unbound paths, the plain one and
    # the one reached through a FRAME.
    ip = _ip()
    for form in ("<LLOC ZZUNBOUND1>", "<PROG ((ZL 1)) <LLOC ZL <FRAME>>>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "UNBOUND-VARIABLE", form
        names = [a.name for a in e.value._era_args]
        assert names[0] == "UNBOUND-VARIABLE" and names[-1] == "LLOC", form
        assert len(names) == 3, form              # the ATOM is in the middle


def test_value_ignores_its_environment_argument():
    # Round 34: <VALUE atom env> TYPE-checks the environment and then IGNORES
    # it -- the 55 answers the innermost CURRENT local, not the environment's.
    # Three discriminating forms (2026-08-17), pymdl's old answers in comments:
    ip = _ip()
    assert ev(ip, "<PROG () <SETG ZN1 2> <PROG ((ZN1 1)) "
                  "<VALUE ZN1 <FRAME>>>>") == "1"          # pymdl gave 2
    assert ev(ip, '<PROG ((ZN3 1)) <<FUNCTION ("BIND" E) '
                  "<PROG ((ZN3 9)) <VALUE ZN3 .E>>>>>") == "9"   # gave 1
    assert ev(ip, '<PROG () <SETG ZN4 2> <<FUNCTION ("BIND" E) '
                  "<PROG ((ZN4 9)) <VALUE ZN4 .E>>>>>") == "9"   # gave 2
    # plain VALUE is unchanged, and prefers the local over the global
    assert ev(ip, "<PROG () <SETG ZN2 2> <PROG ((ZN2 1)) <VALUE ZN2>>>") == "1"
    # ASSIGNED? / BOUND? / LVAL DO honour theirs -- this is VALUE's own rule
    assert ev(ip, '<<FUNCTION ("BIND" E) <PROG ((ZQY 2)) '
                  "<ASSIGNED? ZQY .E>>>>") == "#FALSE ()"


def test_surplus_arity_for_the_heads_a_value_battery_cannot_reach():
    # Round 36: these answer the clock, the job, an oblist or output, so the
    # paired baseline+surplus comparison does not apply.  Arity does not need
    # it -- the ERA alone was asked what each answers to one argument too many
    # (2026-08-17) and pymdl is held to that here.  An oblist-returning head
    # was wrapped (<TYPE <ROOT 0>>) so a legal surplus could not flood the
    # transcript.
    ip = _ip()
    for form in ("<UNAME 0>", "<JNAME 0>", "<XUNAME 0>", "<XJNAME 0>",
                 "<TERPRI ,OUTCHAN 0>", "<CRLF ,OUTCHAN 0>",
                 '<PRINC "A" ,OUTCHAN 0>', '<PRIN1 "A" ,OUTCHAN 0>',
                 '<PRINT "A" ,OUTCHAN 0>', "<CHANLIST 0>",
                 "<ASSOCIATIONS 0>", "<OVERFLOW <> 0>", "<DECL-CHECK T 0>",
                 "<RANDOM 1 2 0>", "<TYPE <ROOT 0>>", "<TYPE <ERRORS 0>>",
                 "<TYPE <INTERRUPTS 0>>", "<LENGTH <ALLTYPES 0>>",
                 "<TYPE <FRAME <FRAME> 0>>", "<TYPE <MAIN 0>>"):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == "TOO-MANY-ARGUMENTS-SUPPLIED", form
    # PRINTSTRING joins LSH/ROT/BYTE-SIZE in the other family
    with pytest.raises(MDLError) as e:
        ev(ip, '<PRINTSTRING "A" ,OUTCHAN 1 0>')
    assert e.value.message == "WRONG-NUMBER-OF-ARGUMENTS"
    # <TIME 0> is LEGAL -- TIME takes an optional argument, so no entry
    assert ev(ip, "<TYPE <TIME 0>>") == "FLOAT"
    assert ev(ip, "<TYPE <ROOT>>") == "OBLIST"


def test_a_banner_cannot_kill_the_listener():
    # Round 37, found by re-running the ERROR battery after rounds 24-36.
    # <DECL? 1> is TOO-FEW-ARGUMENTS-SUPPLIED DECL? on the 55 (2026-08-17).
    # pymdl reached DECL?'s body with no PATTERN, put the Python None into the
    # error's banner arguments, and PRINTING that raised AttributeError inside
    # the listener's error report -- which ended the session with a traceback.
    ip = _ip()
    with pytest.raises(MDLError) as e:
        ev(ip, "<DECL? 1>")
    assert e.value.message == "TOO-FEW-ARGUMENTS-SUPPLIED"
    assert [a.name for a in e.value._era_args] == ["TOO-FEW-ARGUMENTS-SUPPLIED",
                                                   "DECL?"]
    # round 24's measured answer for a malformed PATTERN is unchanged, and it
    # still names the offending object
    with pytest.raises(MDLError) as e:
        ev(ip, "<DECL? 1 (1 2)>")
    assert e.value.message == "BAD-TYPE-SPECIFICATION"
    names = [getattr(a, "name", None) for a in e.value._era_args]
    assert names[0] == "BAD-TYPE-SPECIFICATION" and names[-1] == "DECL?"
    # ... and the printer no longer dies on a non-MDL value, whatever leaks
    from pymdl.printer import unparse as _un
    with pytest.raises(MDLError):
        _un(None)
    assert ev(ip, "<DECL? 1 FIX>") == "T"        # the ordinary calls still work


def test_lsh_rot_and_grow_blame_the_era_position():
    # Round 37, from the ERROR battery re-run.  <LSH 1 "A"> reached
    # `args[1].value & 0o377` and raised TypeError THROUGH the listener,
    # ending the session; the 55 answers SECOND-ARG-WRONG-TYPE.  GROW blames
    # its SECOND argument for a bad FIRST one -- the quirk BACK also has --
    # and checks that before the third.  All measured 2026-08-17.
    ip = _ip()
    cases = [("<LSH \"A\" 1>", "FIRST-ARG-WRONG-TYPE"),
             ("<LSH 1 \"A\">", "SECOND-ARG-WRONG-TYPE"),
             ("<ROT \"A\" 1>", "FIRST-ARG-WRONG-TYPE"),
             ("<ROT 1 \"A\">", "SECOND-ARG-WRONG-TYPE"),
             ('<GROW "A" 1 1>', "SECOND-ARG-WRONG-TYPE"),
             ("<GROW '[1] \"A\" 1>", "SECOND-ARG-WRONG-TYPE"),
             ("<GROW '[1] 1 \"A\">", "THIRD-ARG-WRONG-TYPE"),
             ('<GROW 1 1 "A">', "SECOND-ARG-WRONG-TYPE")]
    for form, name in cases:
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == name, form
    # the legal calls are untouched, VECTOR and UVECTOR alike
    assert ev(ip, "<LSH 1 3>") == "#WORD *000000000010*"
    assert ev(ip, "<LENGTH <GROW '[1] 1 0>>") == "33"
    assert ev(ip, "<LENGTH <GROW '![1!] 1 0>>") == "65"


def test_arity_without_a_baseline_at_all():
    # Round 38, tools/oracle/surplus_all.py.  Round 28 measured that the 55
    # checks the COUNT before the TYPES, so an arity probe needs no
    # well-typed arguments -- a row of zeros one past the appendix's
    # documented maximum asks the question by itself.  41 heads fell out of
    # one era-only pass (2026-08-17), each then CONFIRMED with one fewer
    # argument: 8 of the 41 were STILL too high, because the signature parse
    # over-counts (it read SUBSTRUC's maximum as 9, not 4).  Encoding those
    # would have rejected legal calls.
    #
    # A FRESH interpreter per probe: <SPECIAL-CHECK 0> and <SPECIAL-MODE 0>
    # set a mode, and a shared one poisons every later probe.
    import pymdl as _P
    from pymdl.subrs.argcheck import MOST
    heads = ["ACCESS", "APPLYTYPE", "AVALUE", "BACK", "ENTRY-LOC", "EVALTYPE",
             "GET", "GETL", "GETPL", "GETPROP", "INDICATOR", "ITEM",
             "NEWTYPE", "NEXT", "OBLIST?", "PRINTTYPE", "PROCESS", "REST",
             "RGLOC", "RSUBR-ENTRY", "SET", "SUBSTRUC", "UNPARSE", "VALUE",
             "EVAL", "FLATSIZE"]
    arity = {"TOO-MANY-ARGUMENTS-SUPPLIED", "WRONG-NUMBER-OF-ARGUMENTS"}
    for h in heads:
        spec = MOST[h]
        mx = spec[0] if isinstance(spec, tuple) else spec
        for count, want_arity in ((mx, False), (mx + 1, True)):
            ip2 = _P.new_interpreter()
            form = "<%s%s>" % (h, (" " + " ".join(["0"] * count)) if count else "")
            try:
                _P.evaluate_str(form, ip2)
                got = None
            except MDLError as exc:
                got = exc.message
            assert (got in arity) is want_arity, (form, got)


def test_the_six_the_appendix_under_describes():
    # Round 39.  These answered a TYPE error at the appendix's maximum + 1,
    # so round 38's sweep could not read their arity -- and the reason is a
    # REFINEMENT of round 28's rule: count-before-type is NOT universal.
    # <INDEX 0 0> is TOO-MANY even with argument 0 wrong-typed, but EVENT /
    # HANDLER / TYPE-C / TYPE-W check their FIRST argument's TYPE first and
    # answer that at any count (<EVENT 0 0 0 0 0 0> is still
    # FIRST-ARG-WRONG-TYPE).  Given a valid first argument the count check
    # appears.  MDL 55, 2026-08-17.
    import pymdl as _P
    for form, want in (("<TYPE-C FIX WORD>", "%<TYPE-C FIX WORD>"),
                       ("<TYPE-W FIX WORD 5>", "%<TYPE-W FIX WORD 5>")):
        ip2 = _P.new_interpreter()
        assert unparse(_P.evaluate_str(form, ip2)) == want, form
    over = {"<TYPE-C FIX WORD 0>": "TOO-MANY-ARGUMENTS-SUPPLIED",
            "<TYPE-W FIX WORD 5 0>": "TOO-MANY-ARGUMENTS-SUPPLIED",
            '<EVENT "ZQ4" 1 ,INCHAN 0>': "TOO-MANY-ARGUMENTS-SUPPLIED",
            "<PCODE 0 0 0>": "TOO-MANY-ARGUMENTS-SUPPLIED",
            "<TAG 0 0 0>": "WRONG-NUMBER-OF-ARGUMENTS"}
    for form, want in over.items():
        ip2 = _P.new_interpreter()
        with pytest.raises(MDLError) as e:
            _P.evaluate_str(form, ip2)
        assert e.value.message == want, form
    # the appendix gives all six a LOWER maximum than the machine takes
    from pymdl.subrs.argcheck import MOST
    assert MOST["TYPE-C"] == 2 and MOST["TYPE-W"] == 3
    assert MOST["EVENT"] == 3 and MOST["HANDLER"] == 3 and MOST["PCODE"] == 2


def _banner(ip, s):
    """The error's ERA banner: the atoms the 55 prints under *ERROR*."""
    with pytest.raises(MDLError) as ei:
        ev(ip, s)
    era = getattr(ei.value, "_era_args", None)
    assert era is not None, "no era banner for %s (%s)" % (s, ei.value)
    return " ".join(unparse(a).replace("!-ERRORS", "") for a in era)


def test_applying_an_index_and_a_non_applicable():
    """Measured on MDL 55, 2026-08-18.  The batteries could not reach any of
    these: errforms and surplus generate <NAME 0 0> shapes with SUBR heads,
    never an index application or a non-applicable one.

    The rule the six rows show: an error the DISPATCHER raises before any
    SUBR runs blames EVAL or APPLY by the path taken, while an error raised
    by the SUBR the dispatch reaches blames that SUBR on either path --
    <APPLY 5 (1 2 3)> is OUT-OF-BOUNDS NTH, not APPLY.
    """
    ip = _ip()
    # <5> used to leak a Python IndexError out of _apply_index
    assert _banner(ip, "<5>") == "TOO-FEW-ARGUMENTS-SUPPLIED EVAL"
    assert _banner(ip, "<APPLY 5>") == "TOO-FEW-ARGUMENTS-SUPPLIED APPLY"
    # a non-applicable head named its type but not the blamed dispatcher
    assert _banner(ip, '<"AB">') == "NON-APPLICABLE-TYPE EVAL"
    assert _banner(ip, '<APPLY "AB">') == "NON-APPLICABLE-TYPE APPLY"
    # ONE argument is a read and NTH blames itself; TWO is the PUT hack, and
    # the 55 catches the bad structure in the dispatcher before PUT runs
    assert _banner(ip, "<1 5>") == "FIRST-ARG-WRONG-TYPE NTH"
    assert _banner(ip, "<5 1 2>") == "FIRST-ARG-WRONG-TYPE EVAL"
    assert _banner(ip, "<APPLY 5 1 2>") == "FIRST-ARG-WRONG-TYPE APPLY"
    # OUT-OF-BOUNDS blames the SUBR the dispatch would have reached
    assert _banner(ip, "<5 (1 2 3)>") == "OUT-OF-BOUNDS NTH"
    assert _banner(ip, "<5 (1 2 3) 9>") == "OUT-OF-BOUNDS PUT"
    assert _banner(ip, "<APPLY 5 (1 2 3)>") == "OUT-OF-BOUNDS NTH"
    # and the legal ones still answer
    assert ev(ip, "<2 (1 2 3)>") == "2"
    assert ev(ip, "<2 (1 2 3) 9>") == "(1 9 3)"
