"""General-purpose SUBRs added from the MDL manual (Appendix 2): predicates,
CONS, SORT, ROT, STRCOMP, TYPEPRIM, OFFSET, FLATSIZE, MANIFEST family.

Semantics checked against docs/mdl/ (Appendix 2 + ch.7 SORT + ch.8 truth).
"""

import pytest

from pymdl import evaluate, new_interpreter, read_all, unparse


def s(src, interp=None):
    interp = interp or new_interpreter()
    r = None
    for o in read_all(src):
        r = evaluate(interp, o)
    return unparse(r)


@pytest.mark.parametrize(
    "src,want",
    [
        # predicates
        ('<STRUCTURED? "abc">', "T"),
        ("<STRUCTURED? (1 2)>", "T"),
        ("<STRUCTURED? 5>", "#FALSE ()"),
        ("<STRUCTURED? FOO>", "#FALSE ()"),
        ("<BOUND? FOO>", "#FALSE ()"),
        ("<PROG ((X 3)) <BOUND? X>>", "T"),
        ("<SET LV 7> <BOUND? LV>", "T"),
        # era UNASSIGN keeps the binding (bound-but-unassigned, eval.mcr111
        # UNASIT) -- confirmed by the MDL 55 oracle, 2026-08-12 report
        ("<SET LV 7> <UNASSIGN LV> <BOUND? LV>", "T"),
        ("<SET LV2 7> <UNASSIGN LV2> <ASSIGNED? LV2>", "#FALSE ()"),
        ("<SETG GG 9> <GBOUND? GG>", "T"),
        ("<GBOUND? NOPE>", "#FALSE ()"),
        ("<LEGAL? 5>", "T"),
        # CONS
        ("<CONS 0 (1 2 3)>", "(0 1 2 3)"),
        ("<CONS (1) ()>", "((1))"),
        # ROT (36-bit rotate) -- returns a WORD (ch18.6)
        ("<ROT 1 1>", "#WORD *000000000002*"),
        ("<ROT 1 -1>", "#WORD *400000000000*"),
        ("<ROT 4 -2>", "#WORD *000000000001*"),
        # STRCOMP -> -1 / 0 / 1
        ('<STRCOMP "abc" "abc">', "0"),
        ('<STRCOMP "abc" "abd">', "-1"),
        ('<STRCOMP "abd" "abc">', "1"),
        ("<STRCOMP ABC ABD>", "-1"),
        # TYPEPRIM
        ("<TYPEPRIM FORM>", "LIST"),
        ("<TYPEPRIM TUPLE>", "TUPLE"),
        ("<TYPEPRIM CHARACTER>", "WORD"),
        ("<TYPEPRIM STRING>", "STRING"),
        ("<TYPEPRIM FALSE>", "LIST"),
        # OFFSET
        ("<TYPE <OFFSET 3 ATOM>>", "OFFSET"),
        ("<3 [10 20 30 40]>", "30"),
        # FLATSIZE
        ("<FLATSIZE (1 2 3) 100>", "7"),
        ("<FLATSIZE (1 2 3) 3>", "#FALSE ()"),
        # MANIFEST family
        ("<MANIFEST MQ> <MANIFEST? MQ>", "T"),
        ("<MANIFEST? NEVER>", "#FALSE ()"),
        ("<MANIFEST MQ> <UNMANIFEST MQ> <MANIFEST? MQ>", "#FALSE ()"),
    ],
)
def test_spec_subr(src, want):
    assert s(src) == want


@pytest.mark.parametrize(
    "src,want",
    [
        # default ascending sort (PRED FALSE)
        ("<SORT <> [3 1 2]>", "[1 2 3]"),
        ('<SORT <> ["banana" "apple" "cherry"]>', '["apple" "banana" "cherry"]'),
        # PRED ,G? sorts ascending (ch.8: a G?-style pred = ascending SORT)
        ("<SORT ,G? [3 1 2]>", "[1 2 3]"),
        # records of length 2, key at offset 1 -- the manual's own example
        ("<SORT <> [1 MONEY 2 SHOW 3 READY 4 GO] 2 1>", "[4 GO 1 MONEY 3 READY 2 SHOW]"),
    ],
)
def test_sort(src, want):
    assert s(src) == want


def test_sort_drags_parallel_structure():
    ip = new_interpreter()
    s("<SET KK [3 1 2]> <SET TT ![30 10 20!]> <SORT <> .KK 1 0 .TT 1>", ip)
    assert s(".KK", ip) == "[1 2 3]"
    assert s(".TT", ip) == "![10 20 30!]"


@pytest.mark.parametrize(
    "src,want",
    [
        # MONAD? (ch7): unstructured or empty structure
        ("<MONAD? 5>", "T"),
        ("<MONAD? FOO>", "T"),
        ('<MONAD? "">', "T"),
        ("<MONAD? ()>", "T"),
        ('<MONAD? "ab">', "#FALSE ()"),
        ("<MONAD? (1 2)>", "#FALSE ()"),
        # UTYPE (ch7): element type of a uniform vector
        ("<UTYPE ![1 2 3]>", "FIX"),
        ('<UTYPE !["a" "b"]>', "STRING"),
        # INDEX (ch12): integral part of an OFFSET
        ("<INDEX <OFFSET 3 FIX>>", "3"),
        # DECL? (ch14): does an object match a (quoted) decl pattern
        ("<DECL? 5 FIX>", "T"),
        ("<DECL? 5 FLOAT>", "#FALSE ()"),
        ("<DECL? 5 '<OR FIX FLOAT>>", "T"),
        ('<DECL? "x" \'<OR FIX STRING>>', "T"),
        ("<DECL? (1 2) '<LIST [REST FIX]>>", "T"),
        ("<DECL? (1 2) '<VECTOR [REST FIX]>>", "#FALSE ()"),
    ],
)
def test_manual_fidelity_subrs(src, want):
    assert s(src) == want


def test_remove_from_oblist():
    ip = new_interpreter()
    s("<SETG OB <MOBLIST FOO-OBL>>", ip)
    assert s('<SPNAME <INSERT "BAR" ,OB>>', ip) == '"BAR"'
    # REMOVE returns the very atom LOOKUP finds, then it's gone
    assert s('<==? <LOOKUP "BAR" ,OB> <REMOVE "BAR" ,OB>>', ip) == "T"
    assert s('<LOOKUP "BAR" ,OB>', ip) == "#FALSE ()"
    assert s('<REMOVE "BAR" ,OB>', ip) == "#FALSE ()"  # already gone


def test_association_chain():
    """ASSOCIATIONS/NEXT/ITEM/INDICATOR/AVALUE (ch13)."""
    ip = new_interpreter()
    s("<PUTPROP MY-ITEM MY-IND 42>", ip)
    # walk the global chain to find our association
    s(
        """<DEFINE FA (IT "AUX" (A <ASSOCIATIONS>))
            <REPEAT () <COND (<NOT .A> <RETURN <>>)
                             (<==? <ITEM .A> .IT> <RETURN .A>)
                             (T <SET A <NEXT .A>>)>>>""",
        ip,
    )
    assert s("<TYPE <FA MY-ITEM>>", ip) == "ASOC"
    assert s("<AVALUE <FA MY-ITEM>>", ip) == "42"
    assert s("<SPNAME <ITEM <FA MY-ITEM>>>", ip) == '"MY-ITEM"'
    assert s("<SPNAME <INDICATOR <FA MY-ITEM>>>", ip) == '"MY-IND"'
    # update keeps the same association (value changes)
    s("<PUTPROP MY-ITEM MY-IND 99>", ip)
    assert s("<AVALUE <FA MY-ITEM>>", ip) == "99"
    # 2-arg PUTPROP removes it (returns old value); then it's gone from the chain
    assert s("<PUTPROP MY-ITEM MY-IND>", ip) == "99"
    assert s("<FA MY-ITEM>", ip) == "#FALSE ()"


def test_read_objects_from_channel(tmp_path):
    """READ parses successive MDL objects from a file channel (ch11)."""
    ip = new_interpreter()
    ip._file_root = str(tmp_path)
    s('<SETG CH <OPEN "PRINT" "DATA" "MUD">>', ip)
    s('<PRIN1 FOO ,CH> <PRINC " " ,CH> <PRIN1 42 ,CH> <PRINC " " ,CH> <PRIN1 (1 2 3) ,CH>', ip)
    s("<CLOSE ,CH>", ip)
    s('<SETG IN <OPEN "READ" "DATA" "MUD">>', ip)
    assert s("<READ ,IN>", ip) == "FOO"
    assert s("<READ ,IN>", ip) == "42"
    assert s("<READ ,IN>", ip) == "(1 2 3)"
    # 11.3: at end of file with no eof-routine the CHANNEL's slot 13 runs --
    # "the value used by default is a call to ERROR" (the 55)
    import pytest as _pt

    from pymdl.env import MDLError as _ME

    with _pt.raises(_ME):
        s("<READ ,IN>", ip)
    assert s("<READ ,IN '<QUOTE DONE>>", ip) == "DONE"  # EOF routine


def test_gdecl_get_put_decl():
    """GDECL records a global value's DECL; GET-DECL/PUT-DECL retrieve/set it
    (ch14).  Advisory only -- not enforced."""
    import pytest as _pt

    from pymdl.env import MDLError as _ME

    ip = new_interpreter()
    # GDECL is an FSUBR: atoms and pattern are literal (no quoting).  The
    # value slot is named by a LOCATIVE -- GLOC for a global (14.7.3); MDL 55
    # (2026-08-16) answers FIRST-ARG-WRONG-TYPE for a bare ATOM, and GLOC's
    # second argument makes it work on an unassigned one
    s("<GDECL (X Y) <OR FIX FLOAT>>", ip)
    assert s("<GET-DECL <GLOC X T>>", ip) == "<OR FIX FLOAT>"
    assert s("<GET-DECL <GLOC Y T>>", ip) == "<OR FIX FLOAT>"
    assert s("<GET-DECL <GLOC UNDECLARED T>>", ip) == "#FALSE ()"
    with _pt.raises(_ME):
        s("<GET-DECL 'X>", ip)
    # also reachable through a GLOC locative
    s("<SETG X 5>", ip)
    assert s("<GET-DECL <GLOC X>>", ip) == "<OR FIX FLOAT>"
    # PUT-DECL sets an atom's global DECL (pattern is evaluated -> quote it)
    s("<PUT-DECL <GLOC Z T> '<LIST [REST FIX]>>", ip)
    assert s("<GET-DECL <GLOC Z T>>", ip) == "<LIST [REST FIX]>"
    # OFFSET DECLs
    assert s("<GET-DECL <OFFSET 3 FIX>>", ip) == "FIX"
    # 14.8: PUT-DECL of an OFFSET "returns a NEW OFFSET ... with a new
    # Pattern" -- the argument keeps its own (the 55)
    assert s("<GET-DECL <PUT-DECL <OFFSET 5 ANY> 'STRING>>", ip) == "STRING"
    assert s("<SET O <OFFSET 5 ANY>> <PUT-DECL .O 'STRING> <GET-DECL .O>", ip) == "ANY"
    # a recorded DECL drives DECL?
    assert s("<DECL? 3 <GET-DECL <GLOC X>>>", ip) == "T"
    assert s('<DECL? "hi" <GET-DECL <GLOC X>>>', ip) == "#FALSE ()"


def test_get_put_decl_of_a_local():
    """GET-DECL/PUT-DECL reach a LOCAL value slot via an LLOC locative, using the
    in-scope #DECL of the FUNCTION or PROG that bound it (ch14.7.3)."""
    ip = new_interpreter()
    # the manual's own 14.7.3 example: a PROG local
    assert s("<PROG (X) #DECL ((X) <OR FIX FLOAT>) <GET-DECL <LLOC X>>>", ip) == "<OR FIX FLOAT>"
    # a FUNCTION argument's #DECL
    s("<DEFINE FOO (A) #DECL ((A) LIST) <GET-DECL <LLOC A>>>", ip)
    assert s("<FOO (1 2)>", ip) == "LIST"
    # an undeclared local -> #FALSE
    assert s("<PROG (Y) <GET-DECL <LLOC Y>>>", ip) == "#FALSE ()"
    # PUT-DECL changes a local's DECL (the value must satisfy it) and GET-DECL sees it
    assert (
        s(
            "<PROG (Z) #DECL ((Z) FIX) <SET Z 5> "
            "<PUT-DECL <LLOC Z> '<OR FIX FLOAT>> <GET-DECL <LLOC Z>>>",
            ip,
        )
        == "<OR FIX FLOAT>"
    )


def test_decl_check_enforcement():
    """DECL-CHECK toggles enforcement of GDECL (on SETG) and #DECL (on args)."""
    ip = new_interpreter()
    s("<GDECL (N) FIX>", ip)
    # default: ON (MDL initial state) -> a violating SETG is caught
    assert s("<SETG N 5>", ip) == "5"  # matches FIX
    with pytest.raises(Exception):
        s('<SETG N "x">', ip)  # violates FIX
    assert s('<SETG UNDECLARED "anything">', ip) == '"anything"'  # no GDECL -> ok
    assert s("<DECL-CHECK <>>", ip) == "T"  # was on -> turn off
    assert s('<SETG N "x">', ip) == '"x"'  # off: violation allowed
    assert s("<DECL-CHECK T>", ip) == "#FALSE ()"  # was off -> back on
    # function-arg #DECL is gated by the same switch
    s("<DEFINE F (A) #DECL ((A) FIX) .A>", ip)
    s("<DECL-CHECK T>", ip)
    assert s("<F 5>", ip) == "5"
    with pytest.raises(Exception):
        s('<F "x">', ip)


def test_time():
    """TIME returns elapsed execution time as a FLOAT; args are ignored (ch23)."""
    ip = new_interpreter()
    assert s("<TYPE <TIME>>", ip) == "FLOAT"
    assert s("<G=? <TIME> 0.0>", ip) == "T"
    # monotonic non-decreasing, and extra args are accepted + ignored
    assert s('<SET T1 <TIME>> <G=? <TIME 1 2 "x"> .T1>', ip) == "T"


def test_local_set_decl_enforcement():
    """With DECL-CHECK on, mid-body <SET> honors the active FUNCTION's #DECL."""
    ip = new_interpreter()
    s("<DECL-CHECK T>", ip)
    # SET a declared FIX local to a FIX: ok
    s("<DEFINE F (A) #DECL ((A) FIX (X) FIX) <PROG ((X 0)) <SET X .A> .X>>", ip)
    assert s("<F 5>", ip) == "5"
    # SET a declared FIX local to a STRING: error
    s('<DEFINE G () #DECL ((Y) FIX) <PROG ((Y 1)) <SET Y "bad"> .Y>>', ip)
    with pytest.raises(Exception):
        s("<G>", ip)
    # undeclared local: never constrained
    s('<DEFINE H () <PROG ((Z 1)) <SET Z "any"> .Z>>', ip)
    assert s("<H>", ip) == '"any"'
    # checking off -> the violating SET is allowed again
    s("<DECL-CHECK <>>", ip)
    assert s("<G>", ip) == '"bad"'


def test_decl_does_not_leak_across_call_frames():
    """A caller's #DECL must not constrain a callee's own same-named local: the
    SET decl check consults only the CURRENT function's #DECL, not ancestors."""
    ip = new_interpreter()
    s("<DECL-CHECK T>", ip)
    # G has its own AUX L (no #DECL) -- may hold anything
    s('<DEFINE G ("AUX" (L ())) <SET L (<FORM GVAL FOO> !.L)>>', ip)
    # H declares a local L as <LIST [REST FIX]>, then calls G with H's frame active
    s("<DEFINE H () #DECL ((L) <LIST [REST FIX]>) <SET L (1 2 3)> <G>>", ip)
    assert s("<G>", ip) == "(,FOO)"
    assert s("<H>", ip) == "(,FOO)"  # no spurious DECL violation in G
    # H's OWN declared L is still enforced
    s('<DEFINE HBAD () #DECL ((L) FIX) <SET L "x">>', ip)
    with pytest.raises(Exception):
        s("<HBAD>", ip)


def test_expand_macro():
    """EXPAND performs only a MACRO's first EVAL (the expansion) — ch17.2.1."""
    ip = new_interpreter()
    s("<DEFMAC INC ('A) <FORM SET .A <FORM + <FORM LVAL .A> 1>>>", ip)
    s("<SET N 5>", ip)
    # EXPAND returns the expansion FORM and does NOT run it (no 2nd EVAL)
    assert s("<EXPAND '<INC N>>", ip) == "<SET N <+ .N 1>>"
    assert s(".N", ip) == "5"  # unchanged; top-level env restored
    # applying the macro normally does both EVALs
    assert s("<INC N>", ip) == "6"
    assert s(".N", ip) == "6"
    # EXPAND of a non-macro form just evaluates it
    assert s("<EXPAND '<+ 2 3>>", ip) == "5"


def test_getpl_getl():
    """GETPL/GETL return locatives to associations (and GETL to elements) — ch13."""
    ip = new_interpreter()
    s('<PUTPROP FOO COLOR "red">', ip)
    assert s("<TYPE <GETPL FOO COLOR>>", ip) == "LOCAS"
    assert s("<IN <GETPL FOO COLOR>>", ip) == '"red"'  # read through it
    s('<SETLOC <GETPL FOO COLOR> "blue">', ip)  # write through it
    assert s("<GETPROP FOO COLOR>", ip) == '"blue"'
    assert s("<GETPL FOO MISSING>", ip) == "#FALSE ()"  # no association
    assert s("<GETPL FOO MISSING 42>", ip) == "42"  # if-none
    # GETL dispatches to AT for a structure element
    s("<SET V [10 20 30]>", ip)
    assert s("<IN <GETL .V 2>>", ip) == "20"
    s("<SETLOC <GETL .V 2> 99>", ip)
    assert s(".V", ip) == "[10 99 30]"
    # GETL on an association behaves like GETPL
    assert s("<IN <GETL FOO COLOR>>", ip) == '"blue"'


def test_type_codes():
    """TYPE-C / TYPE-W / PRIMTYPE-C — internal type codes, all PRIMTYPE WORD
    (ch6.4.2 / ch19.5)."""
    ip = new_interpreter()
    assert s("<TYPE <TYPE-C FIX>>", ip) == "TYPE-C"
    assert s("<PRIMTYPE <TYPE-C FIX>>", ip) == "WORD"
    assert s("<==? <TYPE-C FIX> <TYPE-C FIX>>", ip) == "T"  # stable in a run
    assert s("<==? <TYPE-C FIX> <TYPE-C LIST>>", ip) == "#FALSE ()"
    assert s("<TYPE <TYPE-W FIX>>", ip) == "TYPE-W"
    assert s("<PRIMTYPE <TYPE-W FIX>>", ip) == "WORD"
    assert s("<TYPE <PRIMTYPE-C FIX>>", ip) == "PRIMTYPE-C"
    # PRIMTYPE-C is keyed by primtype (agrees with TYPEPRIM)
    assert s("<==? <PRIMTYPE-C FIX> <PRIMTYPE-C CHARACTER>>", ip) == "T"
    assert s("<==? <PRIMTYPE-C LIST> <PRIMTYPE-C FIX>>", ip) == "#FALSE ()"
    # an unknown type is auto-NEWTYPE'd from the optional primtype
    s("<TYPE-C MYTYPE VECTOR>", ip)
    assert s("<TYPEPRIM MYTYPE>", ip) == "VECTOR"
    # §19.5: TYPE-C/TYPE-W PRINT the round-trippable %<TYPE-C type primtype> form
    assert s("<TYPE-C LIST LIST>", ip) == "%<TYPE-C LIST LIST>"
    assert s("<TYPE-C FIX>", ip) == "%<TYPE-C FIX WORD>"
    assert s("<TYPE-W FIX>", ip) == "%<TYPE-W FIX WORD>"
    assert s("%<TYPE-C LIST LIST>", ip) == "%<TYPE-C LIST LIST>"  # round-trips
    assert s("<==? <TYPE-C FIX> %<TYPE-C FIX WORD>>", ip) == "T"
    # TYPE-W packs an optional right-half into the low 18 bits (ANDB -> WORD).
    # Round 29: this passed <> as the primtype placeholder, which was pymdl's
    # own invention -- MDL 55 (2026-08-17) answers <TYPE-W FIX <> 5> with
    # SECOND-ARG-WRONG-TYPE, the primtype being an ATOM or nothing.  The
    # right half is spelled with the real primtype, and it PRINTS.
    assert s("<CHTYPE <ANDB <TYPE-W FIX WORD 5> *777777*> FIX>", ip) == "5"
    assert s("<TYPE-W FIX WORD 5>", ip) == "%<TYPE-W FIX WORD 5>"
    assert s("%<TYPE-W FIX WORD 5>", ip) == "%<TYPE-W FIX WORD 5>"  # round-trips


# The 55's own answer to <CHTYPE <PRIM-CODE <TYPE-C x>> FIX> for every built-in
# TYPE (apsim, 2026-09-06).  A SAT is a property of the PRIMTYPE, so the TYPEs
# sharing one agree -- and it is NOT the type code: LIST is type 11, SAT 2.
ERA_SAT = {
    "ACTIVATION": 11,
    "ASOC": 17,
    "ATOM": 13,
    "BITS": 1,
    "BYTES": 12,
    "CHANNEL": 5,
    "CHARACTER": 1,
    "CLOSURE": 2,
    "CODE": 4,
    "DECL": 2,
    "DISMISS": 13,
    "ENVIRONMENT": 11,
    "FALSE": 2,
    "FIX": 1,
    "FLOAT": 1,
    "FORM": 2,
    "FRAME": 11,
    "FSUBR": 1,
    "FUNCTION": 2,
    "HANDLER": 5,
    "IHEADER": 5,
    "ILLEGAL": 1,
    "INTERNAL": 32,
    "LINK": 13,
    "LIST": 2,
    "LOCA": 20,
    "LOCAS": 26,
    "LOCB": 31,
    "LOCD": 14,
    "LOCL": 25,
    "LOCR": 28,
    "LOCS": 22,
    "LOCT": 29,
    "LOCU": 23,
    "LOCV": 24,
    "LOSE": 1,
    "MACRO": 2,
    "OBLIST": 4,
    "OFFSET": 33,
    "PCODE": 1,
    "PICTURE": 19,
    "PRIMTYPE-C": 1,
    "PROCESS": 15,
    "QUICK-ENTRY": 5,
    "QUICK-RSUBR": 5,
    "READA": 11,
    "RSUBR": 5,
    "RSUBR-ENTRY": 5,
    "SEGMENT": 2,
    "SPLICE": 2,
    "STORAGE": 19,
    "STRING": 16,
    "SUBR": 1,
    "TAG": 5,
    "TEMPLATE": 34,
    "TIME": 1,
    "TUPLE": 8,
    "TYPE-C": 1,
    "TYPE-W": 1,
    "UNBOUND": 1,
    "UVECTOR": 4,
    "VECTOR": 5,
    "WORD": 1,
}


def test_storage_allocation_types_match_the_55():
    """PRIMTYPE-C / PRIM-CODE — the SAT, measured against MDL 55 (ch19.5).

    pymdl used to synthesize these from a "PRIM:<primtype>" key allocated past
    the type census, so LIST reported 83 where the era reports 2.  CACS packs
    <+ <CHTYPE <PRIM-CODE <TYPE-C .TYP>> FIX> 8> into one of ,DATABITS' six
    6-bit fields (cacs.mud:751,774), so those wide numbers truncated (94 & 63
    = 30) and corrupted the live-AC descriptor CALL-INTERRUPT deposits -- one
    wrong word in every compiled function that calls out with a typed residue.
    """
    ip = new_interpreter()
    from pymdl.pymac import primhk

    primhk.register(ip)
    for ty, sat in sorted(ERA_SAT.items()):
        assert s("<CHTYPE <PRIMTYPE-C %s> FIX>" % ty, ip) == str(sat), ty
        # PRIMHK's PRIM-CODE is the same number by another route
        assert s("<==? <PRIM-CODE <TYPE-C %s>> <PRIMTYPE-C %s>>" % (ty, ty), ip) == "T", ty
        # it has to survive DEPOSIT-TYPE's 6-bit field
        assert sat + 8 < 64, ty
    # a NEWTYPE takes its PRIMTYPE's SAT, however deep the chain (ch6.4.4)
    s("<NEWTYPE PSAT-A LIST>", ip)
    s("<NEWTYPE PSAT-B PSAT-A>", ip)
    assert s("<CHTYPE <PRIMTYPE-C PSAT-B> FIX>", ip) == "2"
    # CONVERT-SAT: ICONV walks the type vector and takes the FIRST TYPE with
    # the SAT, so SAT 1 answers LOSE (census 0) and not WORD (56); TEMPLATE is
    # skipped, which leaves its SAT 34 running off the end into FALSE.
    era_conv = {"WORD": "LOSE", "TEMPLATE": "#FALSE ()"}
    for ty in sorted(
        {
            "LIST",
            "VECTOR",
            "UVECTOR",
            "STRING",
            "BYTES",
            "TUPLE",
            "ATOM",
            "ASOC",
            "FRAME",
            "PROCESS",
            "STORAGE",
            "OFFSET",
            "INTERNAL",
            "TEMPLATE",
            "WORD",
            "LOCA",
            "LOCAS",
            "LOCB",
            "LOCD",
            "LOCL",
            "LOCR",
            "LOCS",
            "LOCT",
            "LOCU",
            "LOCV",
        }
    ):
        assert s("<CONVERT-SAT <PRIM-CODE <TYPE-C %s>>>" % ty, ip) == era_conv.get(ty, ty), ty


def test_byte_strings():
    """BYTES / IBYTES / BYTE-SIZE — byte-strings, PRIMTYPE BYTES (ch18)."""
    ip = new_interpreter()
    assert s("<TYPE <BYTES 8 65 66 67>>", ip) == "BYTES"
    assert s("<PRIMTYPE <BYTES 8 65 66 67>>", ip) == "BYTES"  # its own primtype
    assert s("<TYPEPRIM BYTES>", ip) == "BYTES"
    assert s("<STRUCTURED? <BYTES 8 1 2>>", ip) == "T"
    assert s("<LENGTH <BYTES 8 65 66 67>>", ip) == "3"
    assert s("<NTH <BYTES 8 65 66 67> 2>", ip) == "66"
    assert s("<BYTE-SIZE <BYTES 8 65 66 67>>", ip) == "8"
    # IBYTES
    assert s("<LENGTH <IBYTES 8 4>>", ip) == "4"
    assert s("<NTH <IBYTES 4 3 9> 2>", ip) == "9"
    assert s("<BYTE-SIZE <IBYTES 4 3 9>>", ip) == "4"
    # values are masked to the byte width, on construction and on PUT
    assert s("<NTH <BYTES 8 300> 1>", ip) == "44"  # 300 & 255
    assert s("<SET B <BYTES 8 10 20 30>> <PUT .B 2 257> <NTH .B 2>", ip) == "1"
    # REST view preserves the byte size; MAPF iterates the bytes
    assert s("<BYTE-SIZE <REST <BYTES 4 1 2 3> 1>>", ip) == "4"
    assert s("<MAPF ,+ <FUNCTION (X) .X> <BYTES 8 1 2 3 4>>", ip) == "10"


def test_frames():
    """FUNCT / FRAME / ARGS — frame & stack introspection (ch16)."""
    ip = new_interpreter()
    s("<SET REDEFINE T>", ip)  # this test deliberately re-DEFINEs BAR (5.4 switch)
    s("<DEFINE FOO (A B) <BAR <+ .A .B>>>", ip)
    # era 16.3.3: the no-argument <FRAME> is the topmost ERROR/LISTEN level
    # (LERR) -- the REP's LISTEN here -- NOT the current call (MDL 55 oracle,
    # 2026-08-12): FUNCT is LISTEN and its ARGS TUPLE is empty even though
    # BAR was called with an argument
    s("<DEFINE BAR (X) <LIST <FUNCT <FRAME>> <ARGS <FRAME>>>>", ip)
    assert s("<FOO 2 3>", ip) == "(LISTEN [])"
    # <FRAME <FRAME>> walks one level deeper -- below LISTEN sits TOPLEVEL
    s("<DEFINE BAR (X) <FUNCT <FRAME <FRAME>>>>", ip)
    assert s("<FOO 2 3>", ip) == "TOPLEVEL"
    # the CURRENT call is reachable through its own ACTIVATION (ch16/ch9.8)
    s(
        "<DEFINE BAR BACT (X) <LIST <FUNCT <CHTYPE <CHTYPE .BACT FRAME> FRAME>> <ARGS <CHTYPE .BACT FRAME>>>>",  # noqa: E501
        ip,
    )
    # a FRAME has TYPE FRAME and PRINTs after its function's name
    s("<DEFINE Q (X) <FRAME>>", ip)
    assert s("<TYPE <Q 5>>", ip) == "FRAME"
    assert s("<Q 5>", ip) == "#FRAME LISTEN"
