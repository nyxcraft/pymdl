"""Compile a CORPUS of shapes on MDL 55 itself, and diff ours against it.

The byte-level oracle for this project has been seven functions -- W1..W5, D0,
ZV3 -- each typed at an apsim console by hand.  Seven is not a sample; it is
seven anecdotes, chosen because they were interesting, and BOTH source defects
found on 2026-09-07 (newrep's CSTORED-SLOT, codgen's SETZ) were invisible until
somebody measured something new.  This makes the oracle a batch.

WHY THIS ORACLE AND NOT THE TAPE.  The tape binaries are NOT a codegen
reference: a pure block is the output of the compiler GENERATION BEFORE the one
it contains (era_tape_diff.py, GENERATIONS), so a byte difference against them
can mean version drift rather than a defect.  ecomp.55save is a compiler that
RAN -- byte-identical on both MDL 55 tapes -- and it compiles OUR source, which
holds the source fixed and leaves only the engine varying.  That is the only
arrangement here in which a disagreement means something.

    python tools/era_oracle.py collect      run MDL 55, write the answers
    python tools/era_oracle.py compare      diff ours against them (no apsim)
    python tools/era_oracle.py collect W1 ZO    just these

`collect` needs apsim and the era root; `compare` needs neither, because the
answers are checked in.  That split matters: the era run is slow, external and
occasionally flaky, and nobody should have to reproduce it to run the diff.

HOW IT DRIVES MDL 55, learned the hard way and kept here so it is not
re-learned:

  * forms are ACTIVATED with ESC, not newline
  * <RESTORE> FLUSHES read-ahead console input, so its sentinel would be eaten
    -- send it bare and wait for the compiler's own "NOW READY"
  * every other form gets a <PRINC "@@Kn@@"> sentinel after it so the reader
    knows where the answer stops
  * <RUNTIMER 30000> first: the default is "about 8 cpu minutes" and a corpus
    run is longer than that
  * <SET REDEFINE T> or the second DEFINE of a name errors
  * an error drops MDL to LISTENING-AT-LEVEL 2 and every later answer is
    suspect, so the level is checked after each case and unwound with <ERRET>

A CODE VECTOR PRINTS AS `#CODE ![n n n ...!]` in DECIMAL, which parses
directly -- 23851171840 is 0o261551000000, PUSH TP,0(AB).
"""

import os
import re
import select
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

R = "/tmp/pymdl-era-root"
APSIM = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")
ANSWERS = os.path.join(ROOT, "tools", "era_oracle.tsv")

# The corpus.  Each entry is (name, definition, call-or-None).  The call is
# used by `compare` to check the ANSWER as well as the words -- W5 spent a
# whole arc being described as "one extra word" when it was a miscompilation,
# and the answer is the cheaper and sharper test.
#
# Deliberately systematic rather than interesting: argument forms, control
# shapes, structure building, and the DECL, one axis at a time, so a
# divergence lands on a named feature instead of a puzzle.
CASES = [
    # --- the seven that were already the oracle, so the batch subsumes it ---
    ("W1", "<DEFINE W1 (A) #DECL ((A) LIST) <PROG () <SET A (1 !.A)> .A>>", "<W1 (9)>"),
    (
        "W2",
        "<DEFINE W2 (FRM A) #DECL ((FRM A) LIST) <MAPF <> <FUNCTION (X) .X> .FRM> .A>",
        "<W2 (1 2 3) (9)>",
    ),
    (
        "W3",
        '<DEFINE W3 (FRM A) #DECL ((FRM A) LIST) <MAPF <> <FUNCTION (X "AUX" (Y ())) '
        "#DECL ((Y) LIST) <SET Y (.X !.Y)>> .FRM> .A>",
        "<W3 (1 2 3) (9)>",
    ),
    ("W4", "<DEFINE W4 (A) #DECL ((A) LIST) <REPEAT () <SET A (1 !.A)> <RETURN .A>>>", "<W4 (9)>"),
    (
        "W5",
        "<DEFINE W5 (FRM A) #DECL ((FRM A) LIST) <MAPF <> <FUNCTION (X) <SET A (.X !.A)>> "
        ".FRM> .A>",
        "<W5 (1 2 3) ()>",
    ),
    (
        "D0",
        "<DEFINE D0 (F S) #DECL ((F S) LIST) <SET S (!.S)> <COND (T <MAPF <> "
        "<FUNCTION (X) <SET S (.X !.S)>> .F> .S)>>",
        "<D0 (1 2 3) (9)>",
    ),
    (
        "ZV3",
        '<DEFINE ZV3 (FRM SLOTS "OPTIONAL" (FIRST? <>)) #DECL ((FRM) LIST (SLOTS) LIST) '
        "<COND (<NOT .FIRST?> .SLOTS) (<SET SLOTS (!.SLOTS)> <MAPF <> "
        "<FUNCTION (X) <SET SLOTS (.X !.SLOTS)>> .FRM> .SLOTS)>>",
        "<ZV3 (1 2 3) (9) T>",
    ),
    # --- argument forms ---
    ("AR1", "<DEFINE AR1 (A) #DECL ((A) LIST) .A>", "<AR1 (1 2)>"),
    ("AR2", "<DEFINE AR2 (A B) #DECL ((A B) LIST) .B>", "<AR2 (1) (2)>"),
    ("AR3", '<DEFINE AR3 (A "OPTIONAL" (B <>)) #DECL ((A) LIST) .A>', "<AR3 (1 2)>"),
    ("AR4", '<DEFINE AR4 (A "OPTIONAL" (B 1)) #DECL ((A) LIST) .B>', "<AR4 (1 2)>"),
    (
        "AR5",
        '<DEFINE AR5 (A "OPTIONAL" (B <>)) #DECL ((A) LIST) <COND (.B .A) (T .B)>>',
        "<AR5 (1 2)>",
    ),
    ("AR6", '<DEFINE AR6 (A "TUPLE" TU) #DECL ((A) LIST) .A>', "<AR6 (1 2)>"),
    ("AR7", '<DEFINE AR7 ("TUPLE" TU) <LENGTH .TU>>', "<AR7 1 2 3>"),
    ("AR8", '<DEFINE AR8 (A "AUX" (B 5)) #DECL ((A) LIST (B) FIX) .B>', "<AR8 (1)>"),
    ("AR9", '<DEFINE AR9 (A "AUX" (B ())) #DECL ((A B) LIST) <SET B (!.A)> .B>', "<AR9 (1 2)>"),
    ("AR10", "<DEFINE AR10 ACT (A) #DECL ((A) LIST) <RETURN .A .ACT>>", "<AR10 (1 2)>"),
    ("AR11", '<DEFINE AR11 (A "NAME" ACT) #DECL ((A) LIST) <RETURN .A .ACT>>', "<AR11 (1 2)>"),
    # --- control shapes ---
    ("CT1", "<DEFINE CT1 (N) #DECL ((N) FIX) <COND (<0? .N> 1) (T .N)>>", "<CT1 3>"),
    ("CT2", "<DEFINE CT2 (N) #DECL ((N) FIX) <COND (<0? .N> 1) (<1? .N> 2) (T 3)>>", "<CT2 5>"),
    ("CT3", "<DEFINE CT3 (N) #DECL ((N) FIX) <AND <0? .N> T>>", "<CT3 0>"),
    ("CT4", "<DEFINE CT4 (N) #DECL ((N) FIX) <OR <0? .N> T>>", "<CT4 1>"),
    ("CT5", "<DEFINE CT5 (N) #DECL ((N) FIX) <PROG () <COND (<0? .N> <RETURN 1>)> 2>>", "<CT5 0>"),
    (
        "CT6",
        "<DEFINE CT6 (N) #DECL ((N) FIX) <REPEAT () <COND (<0? .N> <RETURN .N>)> "
        "<SET N <- .N 1>>>>",
        "<CT6 3>",
    ),
    ("CT7", "<DEFINE CT7 (N) #DECL ((N) FIX) <BIND ((M 1)) #DECL ((M) FIX) <+ .N .M>>>", "<CT7 4>"),
    (
        "CT8",
        "<DEFINE CT8 (N) #DECL ((N) FIX) <PROG ((M 0)) #DECL ((M) FIX) "
        "<REPEAT () <AND <==? .M .N> <RETURN .M>> <SET M <+ .M 1>>>>>",
        "<CT8 3>",
    ),
    # --- structure building ---
    ("ST1", "<DEFINE ST1 () (1)>", "<ST1>"),
    ("ST2", "<DEFINE ST2 () [1]>", "<ST2>"),
    ("ST3", "<DEFINE ST3 () ![1!]>", "<ST3>"),
    ("ST4", '<DEFINE ST4 () "AB">', "<ST4>"),
    ("ST5", "<DEFINE ST5 (A) #DECL ((A) LIST) (1 !.A)>", "<ST5 (2)>"),
    ("ST6", "<DEFINE ST6 (A) #DECL ((A) LIST) [!.A]>", "<ST6 (1 2)>"),
    ("ST7", "<DEFINE ST7 (A) #DECL ((A) LIST) <CONS 1 .A>>", "<ST7 (2)>"),
    ("ST8", "<DEFINE ST8 (A) #DECL ((A) LIST) <REST .A>>", "<ST8 (1 2)>"),
    ("ST9", "<DEFINE ST9 (A) #DECL ((A) LIST) <LENGTH .A>>", "<ST9 (1 2)>"),
    ("ST10", "<DEFINE ST10 (A) #DECL ((A) LIST) <1 .A>>", "<ST10 (7 8)>"),
    # --- arithmetic, and the DECL as an axis ---
    ("AH1", "<DEFINE AH1 (N) #DECL ((N) FIX) <+ .N 1>>", "<AH1 4>"),
    ("AH2", "<DEFINE AH2 (N) #DECL ((N) FIX) <* <+ .N 1> 2>>", "<AH2 4>"),
    ("AH3", "<DEFINE AH3 (N) <+ .N 1>>", "<AH3 4>"),
    ("AH4", "<DEFINE AH4 (N) #DECL ((N) ANY) <+ .N 1>>", "<AH4 4>"),
    ("DC1", "<DEFINE DC1 (A) #DECL ((A) <LIST FIX>) <SET A (!.A)> .A>", "<DC1 (1 2)>"),
    ("DC2", "<DEFINE DC2 (A) #DECL ((A) ANY) <SET A (!.A)> .A>", "<DC2 (1 2)>"),
    ("DC3", "<DEFINE DC3 (A) #DECL ((A) <LIST [REST FIX]>) <SET A (!.A)> .A>", "<DC3 (1 2)>"),
    # --- mapping ---
    ("MP1", "<DEFINE MP1 (F) #DECL ((F) LIST) <MAPF ,LIST <FUNCTION (X) .X> .F>>", "<MP1 (1 2)>"),
    ("MP2", "<DEFINE MP2 (F) #DECL ((F) LIST) <MAPF ,+ <FUNCTION (X) .X> .F>>", "<MP2 (1 2)>"),
    ("MP3", "<DEFINE MP3 (F) #DECL ((F) LIST) <MAPR <> <FUNCTION (X) .X> .F>>", "<MP3 (1 2)>"),
    (
        "MP4",
        "<DEFINE MP4 (F) #DECL ((F) LIST) <MAPF <> <FUNCTION (X) <AND <==? .X 2> "
        "<MAPLEAVE .X>>> .F>>",
        "<MP4 (1 2 3)>",
    ),
]

# SECOND BATCH.  The first found seven divergences of which only two were
# engine defects, which is the argument for BREADTH over depth: the cheapest
# way to find the next real bug is to compile something nobody has compiled
# yet.  Collecting costs two seconds.
CASES += [
    # --- structure mutation and access, where the DECL drives the code ---
    ("SB1", "<DEFINE SB1 (A) #DECL ((A) LIST) <NTH .A 2>>", "<SB1 (7 8 9)>"),
    ("SB2", "<DEFINE SB2 (A) #DECL ((A) VECTOR) <PUT .A 1 5> .A>", "<SB2 [1 2]>"),
    ("SB3", "<DEFINE SB3 (A) #DECL ((A) LIST) <PUTREST .A ()> .A>", "<SB3 (1 2)>"),
    ("SB4", "<DEFINE SB4 (A) #DECL ((A) VECTOR) <SUBSTRUC .A 0 1>>", "<SB4 [1 2 3]>"),
    ("SB5", "<DEFINE SB5 (A) #DECL ((A) LIST) <EMPTY? .A>>", "<SB5 ()>"),
    ("SB6", "<DEFINE SB6 (A) #DECL ((A) LIST) <REST .A 2>>", "<SB6 (1 2 3)>"),
    # BACK and TOP need a vector: a LIST is singly linked and MDL 55 itself
    # refuses them ("BAD 1ST ARG TO BACK"), which is how these two were caught
    ("SB7", "<DEFINE SB7 (A) #DECL ((A) VECTOR) <BACK <REST .A 2> 1>>", "<SB7 [1 2 3]>"),
    ("SB8", "<DEFINE SB8 (A) #DECL ((A) VECTOR) <TOP <REST .A 2>>>", "<SB8 [1 2 3]>"),
    # --- type operations ---
    ("TY1", "<DEFINE TY1 (A) <TYPE .A>>", "<TY1 (1)>"),
    ("TY2", "<DEFINE TY2 (A) <TYPE? .A LIST>>", "<TY2 (1)>"),
    ("TY3", "<DEFINE TY3 (A) <PRIMTYPE .A>>", "<TY3 (1)>"),
    ("TY4", "<DEFINE TY4 (N) #DECL ((N) FIX) <CHTYPE .N WORD>>", "<TY4 5>"),
    ("TY5", "<DEFINE TY5 (A) <==? .A .A>>", "<TY5 (1)>"),
    ("TY6", "<DEFINE TY6 (A B) <N==? .A .B>>", "<TY6 (1) (1)>"),
    # --- numbers, including the FLOAT path and negative literals ---
    ("NU1", "<DEFINE NU1 (N) #DECL ((N) FIX) <- .N>>", "<NU1 5>"),
    ("NU2", "<DEFINE NU2 (N) #DECL ((N) FIX) </ .N 2>>", "<NU2 9>"),
    ("NU3", "<DEFINE NU3 (N) #DECL ((N) FIX) <MOD .N 3>>", "<NU3 7>"),
    ("NU4", "<DEFINE NU4 (N) #DECL ((N) FIX) <MIN .N 3>>", "<NU4 7>"),
    ("NU5", "<DEFINE NU5 (N) #DECL ((N) FLOAT) <+ .N 1.0>>", "<NU5 2.0>"),
    ("NU6", "<DEFINE NU6 (N) #DECL ((N) FIX) <FLOAT .N>>", "<NU6 2>"),
    ("NU7", "<DEFINE NU7 (N) #DECL ((N) FIX) <G? .N 3>>", "<NU7 7>"),
    ("NU8", "<DEFINE NU8 (N) #DECL ((N) FIX) <ABS .N>>", "<NU8 -7>"),
    ("NU9", "<DEFINE NU9 (N) #DECL ((N) FIX) <+ .N -1>>", "<NU9 7>"),
    # --- strings and characters ---
    ("SG1", "<DEFINE SG1 (S) #DECL ((S) STRING) <LENGTH .S>>", '<SG1 "ABC">'),
    ("SG2", "<DEFINE SG2 (S) #DECL ((S) STRING) <1 .S>>", '<SG2 "ABC">'),
    ("SG3", '<DEFINE SG3 (S) #DECL ((S) STRING) <STRING .S "D">>', '<SG3 "ABC">'),
    ("SG4", "<DEFINE SG4 (N) #DECL ((N) FIX) <ASCII .N>>", "<SG4 65>"),
    ("SG5", "<DEFINE SG5 (C) #DECL ((C) CHARACTER) <ASCII .C>>", "<SG5 !\\A>"),
    # --- vectors and uvectors ---
    ("VE1", "<DEFINE VE1 (V) #DECL ((V) VECTOR) <LENGTH .V>>", "<VE1 [1 2 3]>"),
    ("VE2", "<DEFINE VE2 (V) #DECL ((V) UVECTOR) <LENGTH .V>>", "<VE2 ![1 2 3!]>"),
    ("VE3", "<DEFINE VE3 (N) #DECL ((N) FIX) <IVECTOR .N 0>>", "<VE3 3>"),
    ("VE4", "<DEFINE VE4 (N) #DECL ((N) FIX) <ILIST .N 0>>", "<VE4 3>"),
    ("VE5", "<DEFINE VE5 (N) #DECL ((N) FIX) <IUVECTOR .N 0>>", "<VE5 3>"),
    # --- globals, recursion, and the reference vector ---
    ("GL1", "<DEFINE GL1 () <SETG GLX 7> ,GLX>", "<GL1>"),
    ("GL2", "<DEFINE GL2 () ,GLX>", "<GL2>"),
    ("RE1", "<DEFINE RE1 (N) #DECL ((N) FIX) <COND (<0? .N> 0) (T <RE1 <- .N 1>>)>>", "<RE1 3>"),
    (
        "RE2",
        "<DEFINE RE2 (N) #DECL ((N) FIX) <COND (<L? .N 2> 1) (T <* .N <RE2 <- .N 1>>>)>>",
        "<RE2 4>",
    ),
    # --- argument forms the first batch did not reach ---
    ("QU1", "<DEFINE QU1 ('A) <TYPE .A>>", "<QU1 <+ 1 2>>"),
    ("QU2", '<DEFINE QU2 ("ARGS" A) <LENGTH .A>>', "<QU2 1 2 3>"),
    ("QU3", '<DEFINE QU3 (A "OPTIONAL" (B 1) (C 2)) #DECL ((A) LIST) <+ .B .C>>', "<QU3 (1)>"),
    ("QU4", '<DEFINE QU4 (A "AUX" B) #DECL ((A) LIST) <SET B .A> .B>', "<QU4 (1 2)>"),
    # --- SPECIAL, which is the whole ch5 scoping question in one case ---
    ("SP1", "<DEFINE SP1 (A) #DECL ((A) <SPECIAL LIST>) .A>", "<SP1 (1 2)>"),
    ("SP2", "<DEFINE SP2 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> .A>", "<SP2 (1 2)>"),
    # --- nested and anonymous FUNCTIONs ---
    ("NE1", "<DEFINE NE1 (A) #DECL ((A) LIST) <<FUNCTION (X) .X> .A>>", "<NE1 (1 2)>"),
    ("NE2", "<DEFINE NE2 (A) #DECL ((A) LIST) <APPLY <FUNCTION (X) .X> .A>>", "<NE2 (1 2)>"),
    # --- multi-list mapping and AGAIN ---
    ("MP5", "<DEFINE MP5 (F G) #DECL ((F G) LIST) <MAPF ,LIST ,+ .F .G>>", "<MP5 (1 2) (3 4)>"),
    (
        "MP6",
        "<DEFINE MP6 (N) #DECL ((N) FIX) <PROG () <COND (<0? .N> <RETURN 9>)> "
        "<SET N <- .N 1>> <AGAIN>>>",
        "<MP6 3>",
    ),
    # --- UNWIND, whose compiled protocol has its own gate test ---
    ("UW1", "<DEFINE UW1 (N) #DECL ((N) FIX) <UNWIND <+ .N 1> <SETG UWX 1>>>", "<UW1 4>"),
]

# THIRD BATCH.  Batches one and two turned up eleven divergences between them;
# grinding on the two that remain produced three rejected hypotheses in a row.
# Breadth keeps paying and depth has stopped, so: associations, bit operations,
# atom operations, the remaining predicates, conversions, FORM/EVAL/APPLY,
# deeper nesting, TUPLE access, and the DECL shapes the first two never wrote.
CASES += [
    # --- associations (ch13), which nothing has compiled yet ---
    ("AS1", "<DEFINE AS1 (A) #DECL ((A) LIST) <PUT .A FOO 1> <GET .A FOO>>", "<AS1 (1 2)>"),
    ("AS2", "<DEFINE AS2 (A) #DECL ((A) LIST) <GET .A FOO>>", "<AS2 (1 2)>"),
    ("AS3", "<DEFINE AS3 (A) #DECL ((A) LIST) <PUTPROP .A FOO 1> <GETPROP .A FOO>>", "<AS3 (1 2)>"),
    # --- bit operations ---
    ("BI1", "<DEFINE BI1 (N) #DECL ((N) FIX) <ANDB .N 1>>", "<BI1 7>"),
    ("BI2", "<DEFINE BI2 (N) #DECL ((N) FIX) <ORB .N 8>>", "<BI2 7>"),
    ("BI3", "<DEFINE BI3 (N) #DECL ((N) FIX) <XORB .N 1>>", "<BI3 7>"),
    ("BI4", "<DEFINE BI4 (N) #DECL ((N) FIX) <LSH .N 1>>", "<BI4 7>"),
    ("BI5", "<DEFINE BI5 (N) #DECL ((N) FIX) <ROT .N 1>>", "<BI5 7>"),
    ("BI6", "<DEFINE BI6 (N) #DECL ((N) FIX) <LSH .N -1>>", "<BI6 8>"),
    # --- atom and oblist operations ---
    ("AT1", "<DEFINE AT1 (A) #DECL ((A) ATOM) <SPNAME .A>>", "<AT1 FOO>"),
    ("AT2", "<DEFINE AT2 (A) #DECL ((A) ATOM) <PNAME .A>>", "<AT2 FOO>"),
    ("AT3", "<DEFINE AT3 (A) #DECL ((A) ATOM) <OBLIST? .A>>", "<AT3 FOO>"),
    ("AT4", "<DEFINE AT4 (A) #DECL ((A) ATOM) <GBOUND? .A>>", "<AT4 FOO>"),
    # --- the remaining predicates ---
    ("PD1", "<DEFINE PD1 (A) <STRUCTURED? .A>>", "<PD1 (1)>"),
    ("PD2", "<DEFINE PD2 (A) <MONAD? .A>>", "<PD2 1>"),
    ("PD3", "<DEFINE PD3 (A) #DECL ((A) LIST) <LEGAL? .A>>", "<PD3 (1)>"),
    ("PD4", "<DEFINE PD4 (A) <APPLICABLE? .A>>", "<PD4 1>"),
    ("PD5", "<DEFINE PD5 (A) #DECL ((A) FIX) <L? .A 3>>", "<PD5 1>"),
    ("PD6", "<DEFINE PD6 (A) #DECL ((A) FIX) <G=? .A 3>>", "<PD6 1>"),
    ("PD7", "<DEFINE PD7 (A) #DECL ((A) FIX) <1? .A>>", "<PD7 1>"),
    # --- conversions ---
    ("CV1", "<DEFINE CV1 (N) #DECL ((N) FLOAT) <FIX .N>>", "<CV1 2.7>"),
    ("CV2", "<DEFINE CV2 (S) #DECL ((S) STRING) <UNPARSE .S>>", '<CV2 "AB">'),
    ("CV3", "<DEFINE CV3 (A) #DECL ((A) LIST) <CHTYPE .A FORM>>", "<CV3 (1)>"),
    # not VECTOR->TUPLE: their PRIMTYPEs differ and MDL 55 refuses it
    # ("PRIMTYPES DIFFER CHTYPE VECTOR TUPLE"), which is how this was caught.
    # FORM->LIST is the legal direction, both PRIMTYPE LIST.
    ("CV4", "<DEFINE CV4 (A) #DECL ((A) FORM) <CHTYPE .A LIST>>", "<CV4 '<+ 1 2>>"),
    # --- FORM, EVAL and APPLY ---
    ("FO1", "<DEFINE FO1 (N) #DECL ((N) FIX) <FORM + .N 1>>", "<FO1 4>"),
    ("FO2", "<DEFINE FO2 (N) #DECL ((N) FIX) <EVAL <FORM + .N 1>>>", "<FO2 4>"),
    ("FO3", "<DEFINE FO3 (N) #DECL ((N) FIX) <APPLY ,+ .N 1>>", "<FO3 4>"),
    ("FO4", "<DEFINE FO4 (N) #DECL ((N) FIX) <QUOTE .N>>", "<FO4 4>"),
    # --- deeper nesting, where a generator has to recurse ---
    (
        "NS1",
        "<DEFINE NS1 (F) #DECL ((F) LIST) <MAPF ,LIST <FUNCTION (X) "
        "<MAPF ,LIST <FUNCTION (Y) .Y> .F>> .F>>",
        "<NS1 (1 2)>",
    ),
    (
        "NS2",
        "<DEFINE NS2 (N) #DECL ((N) FIX) <COND (<AND <G? .N 1> <L? .N 9>> 1) "
        "(<OR <0? .N> <1? .N>> 2) (T 3)>>",
        "<NS2 5>",
    ),
    (
        "NS3",
        "<DEFINE NS3 (N) #DECL ((N) FIX) <PROG () <REPEAT () <COND (<0? .N> "
        "<RETURN 1>)> <SET N <- .N 1>>> 9>>",
        "<NS3 2>",
    ),
    ("NS4", "<DEFINE NS4 (N) #DECL ((N) FIX) <+ <* .N 2> <- .N 1> </ .N 1>>>", "<NS4 6>"),
    (
        "NS5",
        "<DEFINE NS5 (A) #DECL ((A) LIST) <COND (<EMPTY? .A> ()) "
        "(T <CONS <1 .A> <NS5 <REST .A>>>)>>",
        "<NS5 (1 2)>",
    ),
    # --- TUPLE access, the shape AR7 only counted ---
    ("TP1", '<DEFINE TP1 ("TUPLE" TU) <NTH .TU 1>>', "<TP1 7 8>"),
    ("TP2", '<DEFINE TP2 ("TUPLE" TU) <REST .TU>>', "<TP2 7 8>"),
    ("TP3", '<DEFINE TP3 (A "TUPLE" TU) #DECL ((A) FIX) <+ .A <LENGTH .TU>>>', "<TP3 1 7 8>"),
    ("TP4", '<DEFINE TP4 ("TUPLE" TU) <EMPTY? .TU>>', "<TP4>"),
    # --- DECL shapes the earlier batches never wrote ---
    ("DL1", "<DEFINE DL1 (A) #DECL ((A) <OR LIST FALSE>) .A>", "<DL1 (1)>"),
    ("DL2", "<DEFINE DL2 (A) #DECL ((A) <PRIMTYPE LIST>) <LENGTH .A>>", "<DL2 (1 2)>"),
    ("DL3", "<DEFINE DL3 (A) #DECL ((A) <VECTOR FIX FIX>) <1 .A>>", "<DL3 [1 2]>"),
    ("DL4", "<DEFINE DL4 (A) #DECL ((A) <LIST [2 FIX]>) <1 .A>>", "<DL4 (1 2)>"),
    ("DL5", "<DEFINE DL5 (A) #DECL ((A) <UVECTOR [REST FIX]>) <LENGTH .A>>", "<DL5 ![1 2!]>"),
    ("DL6", "<DEFINE DL6 (A) #DECL ((A) <SPECIAL FIX>) <+ .A 1>>", "<DL6 4>"),
    ("DL7", "<DEFINE DL7 (A) #DECL ((A) FORM) <LENGTH .A>>", "<DL7 '<+ 1 2>>"),
    ("DL8", "<DEFINE DL8 (A) #DECL ((A) <LIST [REST <OR FIX FALSE>]>) <1 .A>>", "<DL8 (1 2)>"),
    ("DL9", "<DEFINE DL9 (A) #DECL ((A) ATOM (VALUE) ATOM) .A>", "<DL9 FOO>"),
    # --- structure equality, the predicate just corrected ---
    ("EQ1", "<DEFINE EQ1 (A B) <=? .A .B>>", "<EQ1 (1) (1)>"),
    ("EQ2", "<DEFINE EQ2 (A B) <==? .A .B>>", "<EQ2 (1) (1)>"),
    ("EQ3", "<DEFINE EQ3 () <=? ,EQX ,EQX>>", "<EQ3>"),
]

CASE_BY_NAME = {c[0]: c for c in CASES}


# ----------------------------------------------------------------- collect --


def _session(cases, out_rows, log):
    """One apsim session; returns the names it managed to answer."""
    sys.path.append(os.path.expanduser("~/mdl/tools"))
    import ask

    p = subprocess.Popen(
        [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", R + "/mudsav/ts.mud55"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=open(os.devnull, "wb"),
        preexec_fn=ask._memcap,
        env=dict(
            os.environ,
            APSIM_ITS_ROOT=R,
            APSIM_ITS_SNAME="mudsys",
            APSIM_ITS_PACK="u36",
            APSIM_TTY_ECHO="off",
        ),
    )
    fd = p.stdout.fileno()
    seq = [0]
    done = []

    def rd(needles, budget):
        got = b""
        end = time.time() + budget
        bn = [n.encode() for n in needles]
        while time.time() < end:
            if p.poll() is not None:
                break
            r, _, _ = select.select([fd], [], [], 2.0)
            if r:
                ch = os.read(fd, 4096)
                if not ch:
                    break
                got += ch
                if any(n in got for n in bn):
                    break
        return got.decode("ascii", "replace")

    def step(form, budget=300):
        seq[0] += 1
        mark = "@@K%d@@" % seq[0]
        p.stdin.write((form + "\x1b").encode())
        p.stdin.flush()
        p.stdin.write(('<PRINC "%s">' % mark + "\x1b").encode())
        p.stdin.flush()
        return rd([mark], budget)

    try:
        rd(["LISTENING-AT-LEVEL 1"], 90)
        p.stdin.write(('<RESTORE "ECOMP" "55SAVE" "DSK" "MUDSAV">' + "\x1b").encode())
        p.stdin.flush()
        if "NOW READY" not in rd(["NOW READY", "UNAVAILABLE"], 300):
            log("  restore FAILED")
            return done
        step("<RUNTIMER 30000>")
        step("<SET REDEFINE T>")
        for name, defn, _call in cases:
            if p.poll() is not None:
                log("  apsim exited before %s" % name)
                break
            step(defn, 120)
            got = step("<COMPILE %s>" % name, 900)
            if "LISTENING-AT-LEVEL 2" in got or "*ERROR*" in got:
                log("  %-5s COMPILE ERRORED: %s" % (name, " ".join(got.split())[:70]))
                step("<ERRET>", 60)
                out_rows[name] = ("ERROR", " ".join(got.split())[:90])
                done.append(name)
                continue
            txt = step("<PRIN1 <1 ,%s>>" % name, 300)
            # the printer WRAPS, and it will wrap between the closing "!" and "]" --
            # MP1 (48 words) came back ending "262146! ]" and a regex wanting
            # them adjacent rejected a perfectly good vector as NO CODE VECTOR
            m = re.search(r"#CODE\s*!\s*\[([-0-9\s]+)!\s*\]", txt)
            if not m:
                # report what the COMPILE said too -- a bare "no code vector"
                # hides whether the compile failed or the print did
                log(
                    "  %-5s NO CODE VECTOR\n      compile: %s\n      print:   %s"
                    % (name, " ".join(got.split())[-160:], " ".join(txt.split())[:160])
                )
                out_rows[name] = ("NOCODE", " ".join(got.split())[-90:])
                open("/tmp/oracle-%s.txt" % name, "w").write(txt)
                log("      (raw print saved to /tmp/oracle-%s.txt)" % name)
                done.append(name)
                continue
            # MDL prints a FIX SIGNED, so any word with bit 0 set comes
            # back negative; mask it back to the 36-bit unsigned form.
            words = [int(w) & ((1 << 36) - 1) for w in m.group(1).split()]
            out_rows[name] = ("OK", words)
            done.append(name)
            log("  %-5s %d words" % (name, len(words)))
    finally:
        try:
            p.stdin.close()
            p.wait(timeout=15)
        except Exception:
            p.kill()
    return done


def collect(names):
    t0 = time.time()

    def log(m):
        print("[%5.0fs] %s" % (time.time() - t0, m), flush=True)

    want = [CASE_BY_NAME[n] for n in names] if names else CASES
    rows = {}
    # MDL 55 has a CPU-time budget per job; a long corpus outruns it, so keep
    # restarting on whatever is left rather than losing the run.
    remaining = list(want)
    for attempt in range(1, 7):
        if not remaining:
            break
        log("=== session %d, %d case(s) to go" % (attempt, len(remaining)))
        got = _session(remaining, rows, log)
        if not got:
            log("  session produced nothing; giving up")
            break
        remaining = [c for c in remaining if c[0] not in rows]
    with open(ANSWERS, "a" if names else "w", encoding="utf-8") as fh:
        if not names:
            fh.write("# MDL 55 (ecomp.55save on apsim) compiling tools/era_oracle.py's corpus.\n")
            fh.write("# name\tstatus\twords (decimal, space separated) or the error\n")
        for name, (status, val) in sorted(rows.items()):
            fh.write(
                "%s\t%s\t%s\n"
                % (name, status, " ".join(str(w) for w in val) if status == "OK" else val)
            )
    ok = sum(1 for s, _ in rows.values() if s == "OK")
    log(
        "wrote %d row(s) to %s -- %d compiled, %d did not"
        % (len(rows), ANSWERS, ok, len(rows) - ok)
    )
    if remaining:
        log("STILL MISSING: %s" % " ".join(c[0] for c in remaining))


# ----------------------------------------------------------------- compare --


def load_answers():
    out = {}
    if not os.path.isfile(ANSWERS):
        return out
    for line in open(ANSWERS, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3:
            continue
        name, status, val = parts
        out[name] = (status, [int(w) for w in val.split()] if status == "OK" else val)
    return out


def compare(names):
    import io
    import signal

    # THE ORACLE HAS THE PEEPHOLE ON.  pcomp.load asks the operator "Peep Hole
    # optimizer enabled?" through a bare <ERROR>, so there is no recorded
    # default and era_compiler answers NO -- but ecomp.55save prints
    # "Peephole 0% 14/14" on every compile, so the image these answers came
    # from has it ENABLED.  Comparing word for word against it with the pass
    # off is not a like-for-like comparison, and it costs four cases:
    #
    #     peephole off   40 of 47 identical    AR11 CT4 CT6 CT8 all short
    #     peephole on    45 of 47 identical    all four close exactly
    #
    # It is NOT made the global default, because EC_RAW dies with it on --
    # 0 of 14 samples, the hazard era_compiler's own comment predicted.  Set
    # EC_PEEP=0 here to measure the other way.
    os.environ.setdefault("EC_PEEP", "1")
    if os.environ.get("EC_PEEP") in ("0", ""):
        os.environ.pop("EC_PEEP", None)

    import era_compiler as EC

    from pymdl import eval as _ev
    from pymdl import unparse
    from pymdl.reader import Reader

    answers = load_answers()
    if not answers:
        sys.exit("no answers yet -- run `python tools/era_oracle.py collect` first")
    want = [CASE_BY_NAME[n] for n in names] if names else CASES
    signal.signal(signal.SIGALRM, EC._alarm)
    root = "/tmp/pymdl-era-oracle"
    EC.stage(root)
    ip, _e = EC.load(root, verbose=False)
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())

    same = diff = skipped = 0
    print("%-6s %6s %6s  %-9s %s" % ("case", "MDL55", "ours", "words", "answer"))
    for name, defn, call in want:
        got = answers.get(name)
        if not got or got[0] != "OK":
            print("%-6s %s" % (name, "-- no era answer (%s)" % (got[0] if got else "missing")))
            skipped += 1
            continue
        era = got[1]
        _ev.evaluate(ip, Reader(defn, ip).read())
        atom = next(
            (
                a
                for ob in getattr(ip, "oblists", {}).values()
                for a in [getattr(ob, "table", {}).get(name)]
                if a is not None and (name, a.oblist) in ip.gvals
            ),
            None,
        )
        if atom is None:
            print("%-6s -- did not define" % name)
            skipped += 1
            continue
        want_ans = None
        if call:
            try:
                signal.alarm(60)
                want_ans = unparse(_ev.evaluate(ip, Reader(call, ip).read()), ip)
            except Exception as exc:
                want_ans = "raised " + str(exc)[:30]
            finally:
                signal.alarm(0)
        ip.out = io.StringIO()
        try:
            signal.alarm(600)
            _ev.apply_evaluated(ip, comp, [atom])
        except Exception as exc:
            signal.alarm(0)
            print("%-6s %6d %6s  COMPILE RAISED %s" % (name, len(era), "--", str(exc)[:36]))
            diff += 1
            continue
        finally:
            signal.alarm(0)
        r = ip.gvals.get((name, atom.oblist))
        if getattr(r, "type_name", None) != "RSUBR":
            print("%-6s %6d %6s  did not compile" % (name, len(era), "--"))
            diff += 1
            continue
        ours = [x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)]
        ans = ""
        if call:
            try:
                signal.alarm(60)
                got_ans = unparse(_ev.evaluate(ip, Reader(call, ip).read()), ip)
            except Exception as exc:
                got_ans = "raised " + str(exc)[:30]
            finally:
                signal.alarm(0)
            ans = "OK" if got_ans == want_ans else "*** %s vs %s ***" % (got_ans, want_ans)
        identical = ours == era
        if identical:
            same += 1
        else:
            diff += 1
        print(
            "%-6s %6d %6d  %-9s %s"
            % (name, len(era), len(ours), "IDENTICAL" if identical else "DIFFER", ans)
        )
    print(
        "\n%d of %d IDENTICAL to MDL 55 word for word (%d differ, %d without an era answer)"
        % (same, same + diff, diff, skipped)
    )


# -------------------------------------------------------------------- show --

_ACNAME = {
    0: "0",
    1: "A",
    2: "B",
    3: "C",
    4: "D",
    5: "E",
    0o11: "AB",
    0o12: "TB",
    0o13: "TP",
    0o15: "M",
    0o16: "R",
    0o17: "P",
}


def _optable():
    """PDP-10 mnemonics out of the era's own op.mud, so the names are MIT's."""
    p = os.path.join(ROOT, "src", "pymdl", "mdl", "mdllib", "op.mud")
    t = {}
    if not os.path.isfile(p):
        return t
    text = open(p, encoding="latin-1", errors="replace").read()
    for m in re.finditer(r"<SETG!?-?\s+([A-Z0-9?%.-]+)\s+#OPCODE\s+\*([0-7]+)\*>", text):
        v = int(m.group(2), 8)
        if v % 0o1000000000 == 0:  # a whole opcode, not a field mask
            t.setdefault(v >> 27, m.group(1))
    return t


def dis(w, ops):
    op, ac, i, x, y = w >> 27, (w >> 23) & 0o17, (w >> 22) & 1, (w >> 18) & 0o17, w & 0o777777
    a = ("@" if i else "") + ("%o" % y if y < 0o400000 else "-%o" % (0o1000000 - y))
    if x:
        a += "(%s)" % _ACNAME.get(x, "%o" % x)
    return "%-7s %-3s %s" % (ops.get(op, "%03o" % op), _ACNAME.get(ac, str(ac)), a)


def show(names):
    """MDL 55's words beside ours for one case, disassembled and aligned."""
    import io
    import signal

    import era_compiler as EC
    import era_tape_diff as TD

    from pymdl import eval as _ev
    from pymdl.reader import Reader

    if not names:
        sys.exit("usage: era_oracle.py show CASE [CASE...]")
    answers = load_answers()
    ops = _optable()
    signal.signal(signal.SIGALRM, EC._alarm)
    root = "/tmp/pymdl-era-oracle-show"
    EC.stage(root)
    ip, _e = EC.load(root, verbose=False)
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    for name in names:
        case = CASE_BY_NAME.get(name)
        got = answers.get(name)
        if not case or not got or got[0] != "OK":
            print("%s: no era answer" % name)
            continue
        era = got[1]
        _ev.evaluate(ip, Reader(case[1], ip).read())
        atom = next(
            a
            for ob in getattr(ip, "oblists", {}).values()
            for a in [getattr(ob, "table", {}).get(name)]
            if a is not None and (name, a.oblist) in ip.gvals
        )
        ip.out = io.StringIO()
        try:
            signal.alarm(600)
            _ev.apply_evaluated(ip, comp, [atom])
        finally:
            signal.alarm(0)
        chatter = " ".join(ip.out.getvalue().split())
        r = ip.gvals.get((name, atom.oblist))
        ours = [x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)]
        print("\n=== %s   %s" % (name, case[1]))
        if chatter:
            print("    compiler said: %s" % chatter[:200])
        print("    MDL 55 %d words, ours %d" % (len(era), len(ours)))
        print("    %-34s | %s" % ("MDL 55", "OURS"))
        # align the two so one inserted word does not shift everything after it
        for tag, i1, i2, j1, j2 in TD.align(ours, era):
            n = max(i2 - i1, j2 - j1)
            for k in range(n):
                o = ours[i1 + k] if i1 + k < i2 else None
                e = era[j1 + k] if j1 + k < j2 else None
                mark = "  " if (o is not None and e is not None and o == e) else "!!"
                es = "%012o %-21s" % (e, dis(e, ops)) if e is not None else " " * 34
                os_ = "%012o %s" % (o, dis(o, ops)) if o is not None else ""
                print("%s%3d %s| %s" % (mark, (j1 + k) if e is not None else -1, es, os_))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("collect", "compare", "show"):
        sys.exit(
            __doc__.strip().splitlines()[0]
            + "\n\nusage: era_oracle.py collect|compare|show [name...]"
        )
    {"collect": collect, "compare": compare, "show": show}[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
