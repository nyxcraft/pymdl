"""Generate INTERACTION probes -- two features composing.

`errforms.py` asks what one SUBR rejects; `valforms.py` asks what one SUBR
answers.  Both generate from appendix 2's signatures, so both are blind to
the same thing: an answer that depends on TWO mechanisms meeting.  That is
the boundary `reports/2026-08-16-how-the-84-were-closed.md` names as
unprobed, and this is the first pass at it.

Feed the output to `errsweep.py` as with the other two, in batches -- one
form that drops a listener into level 2 answers that level to everything
after it in its batch, so a small batch bounds the damage:

    python3 tools/oracle/intforms.py > forms.txt
    split -l 8 -d forms.txt b && for f in b*; do python3 errsweep.py $f; done
    python3 tools/oracle/intforms.py DECL SEGMENT      # named topics

Each case is SELF-CONTAINED -- a single form, usually a PROG, that binds
what it needs and answers a value.  Nothing here may depend on a previous
form, because a batch that half-runs would otherwise poison the rest, and
because the two listeners must be comparable in any order.

Every case is UPPERCASE: the apsim terminal upcases its input, so a
lowercase literal never reaches the 55 as typed.
"""
import sys

# (topic, form) -- the topic is only for command-line filtering
CASES = [
    # --- SEGMENT: splicing meets each context that can hold one -----------
    ("SEGMENT", "<PROG ((L '(1 2))) (0 !.L 3)>"),
    ("SEGMENT", "<PROG ((L '(1 2))) [0 !.L 3]>"),
    ("SEGMENT", "<PROG ((L '(1 2))) <+ 10 !.L>>"),
    ("SEGMENT", "<PROG ((L '(1 2))) <LENGTH (!.L !.L)>>"),
    ("SEGMENT", '<PROG ((S "AB")) <STRING !.S "C">>'),
    ("SEGMENT", "<PROG ((L '())) (0 !.L 3)>"),
    # --- DECL: the declaration meets binding, SET and the checker ---------
    ("DECL", "<PROG ((N 1)) #DECL ((N) FIX) <SET N 2> .N>"),
    ("DECL", "<PROG () #DECL ((X) FIX) <SET X 1> .X>"),
    ("DECL", "<DECL? '(1 2) '<LIST FIX FIX>>"),
    ("DECL", "<DECL? '(1 2 3) '<LIST FIX FIX>>"),
    ("DECL", "<DECL? '[1 \"A\"] '<VECTOR FIX STRING>>"),
    # DECL-CHECK is global, so this case must put it back before it answers
    # -- otherwise every later form in the batch runs unchecked.
    ("DECL", "<PROG ((R <>)) <DECL-CHECK <>> "
             "<SET R <PROG ((N 1)) #DECL ((N) FIX) <SET N \"A\"> <TYPE .N>>> "
             "<DECL-CHECK T> .R>"),
    # --- LOCATIVE: a locative meets mutation of what it points at ---------
    ("LOCATIVE", "<PROG ((L '(1 2))) <PUT .L 1 9> <1 .L>>"),
    ("LOCATIVE", "<PROG ((L '(1 2)) (P <>)) <SET P <AT .L 2>> <IN .P>>"),
    ("LOCATIVE", "<PROG ((L '(1 2)) (P <>)) <SET P <AT .L 2>> <SETLOC .P 9> "
                 "<2 .L>>"),
    ("LOCATIVE", "<PROG ((N 1)) <SETLOC <LLOC N> 7> .N>"),
    ("LOCATIVE", "<PROG ((L '(1 2))) <LEGAL? <AT .L 1>>>"),
    # --- CLOSURE and ENVIRONMENT ------------------------------------------
    ("CLOSURE", "<PROG ((A 1)) <PROG ((A 2)) <<CLOSURE <FUNCTION () .A> A> >>>"),
    ("CLOSURE", '<PROG ((A 1)) <SET F <CLOSURE <FUNCTION () .A> A>> '
                "<SET A 9> <.F>>"),
    # "BIND" meets LVAL-in-an-environment: the inner Q must not be the one seen
    ("CLOSURE", '<PROG ((Q 3)) <<FUNCTION ("BIND" E) '
                "<PROG ((Q 9)) <LVAL Q .E>>>>>"),
    ("CLOSURE", "<PROG ((A 1)) <TYPE <FRAME <FRAME>>>>"),
    # --- MAPF: the mapper meets RETURN, MAPLEAVE, MAPSTOP and a finalizer -
    ("MAPF", "<MAPF ,LIST <FUNCTION (X) <COND (<==? .X 2> <MAPLEAVE 99>) "
             "(T .X)>> '(1 2 3)>"),
    ("MAPF", "<MAPF ,LIST <FUNCTION (X) <COND (<==? .X 2> <MAPSTOP>) "
             "(T .X)>> '(1 2 3)>"),
    ("MAPF", "<MAPF ,LIST <FUNCTION (X) <MAPRET .X .X>> '(1 2)>"),
    ("MAPF", "<MAPF <> <FUNCTION (X) .X> '(1 2 3)>"),
    ("MAPF", "<MAPR ,LIST <FUNCTION (X) <LENGTH .X>> '(1 2 3)>"),
    ("MAPF", "<MAPF ,LIST ,+ '(1 2) '(10 20)>"),
    # --- TYPE dispatch: EVALTYPE / APPLYTYPE / PRINTTYPE meet EVAL --------
    ("TYPEDISP", "<PROG () <NEWTYPE GX LIST> <TYPE <CHTYPE '(1) GX>>>"),
    ("TYPEDISP", "<PROG () <NEWTYPE GY LIST> <EVALTYPE GY LIST> "
                 "<EVAL <CHTYPE '(1) GY>>>"),
    ("TYPEDISP", "<PROG () <NEWTYPE GZ LIST> <PRINTTYPE GZ ,PRINC> "
                 "<UNPARSE <CHTYPE '(1) GZ>>>"),
    ("TYPEDISP", "<PROG () <NEWTYPE GW VECTOR> <TYPEPRIM GW>>"),
    # --- OBLIST path: BLOCK/ENDBLOCK meet READ and the trailer rule -------
    # BLOCK/ENDBLOCK must nest and must restore -- a form that read input
    # instead would not be stable across the two listeners (see the
    # error-banner reference), so this asks what the OBLIST *is* either side.
    ("OBLIST", "<PROG ((R <>)) <BLOCK (<MOBLIST ZQ 13> <ROOT>)> "
               "<SET R <LENGTH .OBLIST>> <ENDBLOCK> "
               "(.R <LENGTH .OBLIST>)>"),
    ("OBLIST", "<LENGTH <MOBLIST ZR 17>>"),
    ("OBLIST", "<PROG () <SET A2 <INSERT <ATOM \"ZS\"> <MOBLIST ZT 13>>> "
               "<==? <OBLIST? .A2> <GET ZT OBLIST>>>"),
    ("OBLIST", "<PROG () <SET A3 <ATOM \"ZU\">> <SPNAME .A3>>"),
    # --- association: PUTPROP meets GET, the chain and removal ------------
    ("ASSOC", "<PROG () <PUTPROP ZV ZW 7> <GETPROP ZV ZW>>"),
    ("ASSOC", "<PROG () <PUTPROP ZX ZY 7> <PUTPROP ZX ZY> <GETPROP ZX ZY>>"),
    ("ASSOC", "<PROG () <PUTPROP ZZ1 ZZ2 7> <TYPE <ASSOCIATIONS>>>"),
    # the DEFAULT argument, present and absent
    ("ASSOC", "<PROG () <PUTPROP ZZ3 ZZ4 7> <GETPROP ZZ3 ZZ4 5>>"),
    ("ASSOC", "<GETPROP ZZ6 ZZ7 5>"),
    ("ASSOC", "<PROG () <PUT ZZ8 ZZ9 7> <GET ZZ8 ZZ9>>"),
    # --- control transfer: RETURN/AGAIN meet the enclosing activation -----
    # Nothing here may enter a level-2 listener: a batch that errors into one
    # answers that level to every form after it.
    ("CONTROL", "<PROG AC () <RETURN 5 .AC> 9>"),
    ("CONTROL", "<PROG () <REPEAT () <RETURN 7>> 9>"),
    ("CONTROL", "<PROG AC () <REPEAT () <RETURN 7 .AC>> 9>"),
    ("CONTROL", "<PROG ((N 0)) <REPEAT () <SET N <+ .N 1>> "
                "<COND (<==? .N 3> <RETURN .N>)>>>"),
    ("CONTROL", "<PROG AC () <MAPF ,LIST <FUNCTION (X) <RETURN .X .AC>> "
                "'(4 5)>>"),
    ("CONTROL", "<PROG ((N 0)) <PROG () <SET N <+ .N 1>> "
                "<COND (<L? .N 3> <AGAIN>)>> .N>"),
    ("CONTROL", "<PROG () <BIND ((A 1)) .A>>"),
    ("CONTROL", "<PROG () <UNWIND 1 2>>"),
    ("CONTROL", "<PROG ((N 0)) <PROG AC () <UNWIND <RETURN 1 .AC> <SET N 2>>> "
                ".N>"),
    # --- TUPLE / ARGS: the binder meets the applied FUNCTION --------------
    ("TUPLE", '<<FUNCTION ("TUPLE" T) <LENGTH .T>> 1 2 3>'),
    ("TUPLE", '<<FUNCTION ("TUPLE" T) <TYPE .T>> 1 2>'),
    ("TUPLE", '<<FUNCTION ("OPTIONAL" (A 5)) .A>>'),
    ("TUPLE", '<<FUNCTION ("OPTIONAL" (A 5)) .A> 9>'),
    ("TUPLE", '<<FUNCTION ("AUX" (A 5)) .A>>'),
    ("TUPLE", '<<FUNCTION (A "ARGS" R) <LENGTH .R>> 1 2 3>'),
    # --- structure sharing: REST/PUT meet the shared backing --------------
    ("SHARING", "<PROG ((V '[1 2 3])) <PUT <REST .V> 1 9> <2 .V>>"),
    ("SHARING", "<PROG ((L '(1 2 3))) <==? <REST .L> <REST .L>>>"),
    ("SHARING", "<PROG ((L '(1 2 3))) <=? <REST .L> <REST .L>>>"),
    ("SHARING", "<PROG ((S \"ABC\")) <PUT .S 1 !\\Z> .S>"),
    ("SHARING", "<PROG ((V '[1 2 3])) <==? <TOP <REST .V>> .V>>"),

    # ==== wave 2: the topics wave 1 did not reach =========================

    # --- MACRO: expansion meets EVAL, and the expansion's own environment -
    ("MACRO", "<PROG () <DEFMAC ZM1 (X) <FORM + .X 1>> <ZM1 5>>"),
    ("MACRO", "<PROG () <DEFMAC ZM2 (X) <FORM + .X 1>> <TYPE <EXPAND '<ZM2 5>>>>"),
    ("MACRO", "<PROG () <DEFMAC ZM3 (X) <FORM + .X 1>> <TYPE ,ZM3>>"),
    ("MACRO", "<PROG () <DEFMAC ZM4 ('X) <FORM * .X .X>> <ZM4 <+ 1 2>>>"),
    ("MACRO", "<PROG ((A 2)) <DEFMAC ZM5 () '<+ .A 1>> <ZM5>>"),
    # --- GDECL / MANIFEST: the global declaration meets SETG --------------
    ("GDECL", "<PROG () <GDECL (ZG1) FIX> <SETG ZG1 5> ,ZG1>"),
    ("GDECL", "<PROG () <GDECL (ZG2) FIX> <GET-DECL <GLOC ZG2>>>"),
    ("GDECL", "<PROG () <SETG ZG3 7> <MANIFEST ZG3> <MANIFEST? ZG3>>"),
    ("GDECL", "<MANIFEST? ZG4>"),
    ("GDECL", "<PROG () <SETG ZG5 7> <UNMANIFEST ZG5> <MANIFEST? ZG5>>"),
    # --- LOCATIVE on a GLOBAL, and the DECL of a local --------------------
    ("LOCG", "<PROG () <SETG ZL1 1> <SETLOC <GLOC ZL1> 9> ,ZL1>"),
    ("LOCG", "<PROG () <SETG ZL2 1> <TYPE <GLOC ZL2>>>"),
    ("LOCG", "<PROG ((N 1)) #DECL ((N) FIX) <GET-DECL <LLOC N>>>"),
    ("LOCG", "<PROG ((N 1)) <PUT-DECL <LLOC N> '<OR FIX FLOAT>> "
             "<GET-DECL <LLOC N>>>"),
    # --- PROCESS: a second process meets RESUME and the resumer ----------
    ("PROCESS", "<TYPE <MAIN>>"),
    ("PROCESS", "<STATE <MAIN>>"),
    ("PROCESS", "<PROG () <SET P <PROCESS <FUNCTION () 5>>> <STATE .P>>"),
    ("PROCESS", "<PROG () <SET P <PROCESS <FUNCTION () 5>>> <RESUME 0 .P>>"),
    ("PROCESS", "<PROG () <SET P <PROCESS <FUNCTION () <RESUMER>>>> "
                "<==? <RESUME 0 .P> <MAIN>>>"),
    ("PROCESS", "<PROG () <SET P <PROCESS <FUNCTION () <RESUME 1>>>> "
                "<RESUME 0 .P> <STATE .P>>"),
    # --- EVENT / HANDLER shapes (nothing armed -- an armed interrupt is
    #     not comparable across two listeners) ------------------------------
    ("EVENT", '<TYPE <EVENT "ZE1" 1>>'),
    ("EVENT", '<PROG () <SET E <EVENT "ZE2" 1>> <==? .E <EVENT "ZE2" 1>>>'),
    ("EVENT", '<TYPE <HANDLER <EVENT "ZE3" 1> ,+>>'),
    ("EVENT", "<TYPE ,INTERRUPTS>"),
    # --- OFFSET / PATTERN: a type-checked accessor -------------------------
    ("OFFSET", "<PROG () <SET O <OFFSET 1 '<LIST FIX>>> <TYPE .O>>"),
    ("OFFSET", "<PROG () <SET O <OFFSET 1 '<LIST FIX>>> <INDEX .O>>"),
    ("OFFSET", "<PROG () <SET O <OFFSET 2 '<VECTOR FIX FIX>>> <.O '[7 8]>>"),
    ("OFFSET", "<PROG () <SET O <OFFSET 1 '<LIST FIX>>> <GET-DECL .O>>"),
    # --- NEWTYPE with a DECL, and CHTYPE through it -----------------------
    ("NEWTYPE", "<PROG () <NEWTYPE ZN1 LIST '<LIST FIX>> "
                "<TYPE <CHTYPE '(1) ZN1>>>"),
    ("NEWTYPE", "<PROG () <NEWTYPE ZN2 LIST '<LIST FIX>> <GET-DECL ZN2>>"),
    ("NEWTYPE", "<PROG () <NEWTYPE ZN3 VECTOR> <CHTYPE <CHTYPE '[1] ZN3> "
                "VECTOR>>"),
    ("NEWTYPE", "<CHTYPE <CHTYPE 1 WORD> FIX>"),
    ("NEWTYPE", "<PROG () <NEWTYPE ZN4 LIST> <VALID-TYPE? ZN4>>"),
    # --- BYTES / UVECTOR: the sized store meets PUT and CHTYPE ------------
    ("BYTES", "<PROG ((B <BYTES 7 1 2>)) <PUT .B 1 5> <1 .B>>"),
    ("BYTES", "<PROG ((B <BYTES 7 1 2>)) <BYTE-SIZE .B>>"),
    ("BYTES", "<PROG ((B <BYTES 7 1 2>)) <LENGTH .B>>"),
    ("BYTES", "<PROG ((U <IUVECTOR 3 0>)) <PUT .U 2 9> <2 .U>>"),
    ("BYTES", "<PROG ((U '![1 2 3!])) <TYPE <REST .U>>>"),
    # --- PARSE / UNPARSE round trip meets EVAL ---------------------------
    ("PARSE", '<EVAL <PARSE "<+ 1 2>">>'),
    ("PARSE", '<LENGTH <LPARSE "1 2 3">>'),
    ("PARSE", '<PARSE <UNPARSE 255>>'),
    ("PARSE", "<UNPARSE 255 16>"),
    ("PARSE", '<PARSE "377" 8>'),
    ("PARSE", "<FLATSIZE '(1 2) 100>"),
    # --- equality: structure, string and the empty cases -------------------
    ("EQUAL", "<=? '[1 2] '[1 2]>"),
    ("EQUAL", "<==? '[1 2] '[1 2]>"),
    ("EQUAL", '<=? "" "">'),
    ("EQUAL", '<==? "" "">'),
    ("EQUAL", "<=? '() '()>"),
    ("EQUAL", "<LENGTH? '(1 2 3) 2>"),
    ("EQUAL", "<TYPE <REST '() 0>>"),
]


if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for topic, form in CASES:
        if want and topic not in want:
            continue
        print(form)
