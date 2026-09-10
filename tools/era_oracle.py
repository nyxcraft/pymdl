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
  * apsim simply GOES AWAY partway through a big corpus -- measured at
    case 216 of 369 (2026-09-08), a BrokenPipeError on the next write.
    collect() restarts a session on whatever is left, which is why a
    369-case run still completes in under a minute.  A case the era
    REFUSES at compile time is kept as a NOCODE row: that refusal is data
    about MDL 55, and `compare` reports it as 'no era answer' rather than
    as a divergence.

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

# The apsim root: a WRITABLE copy of the 9006255 tape (37 MB), because
# MDL 55 writes into it.  NOT under /tmp -- that gets reset without
# warning and took the root with it mid-session (2026-09-08).  Rebuild with
#   cp -r ~/mdl-1971-1987/mdl/9006255 ~/scratch/pymdl/era-root
#   chmod -R u+w ~/scratch/pymdl/era-root
R = os.environ.get("PYMDL_ERA_ROOT", os.path.expanduser("~/scratch/pymdl/era-root"))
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

# FOURTH BATCH.  Aimed at generators nothing has exercised, and picked partly
# from tools/era_source_outliers.py: comcod's SEGMENT:LIST and SEGMENT:STACK
# and symana's STACKFORM-ANA are all minority variants here AND had no case at
# all, which is the worst combination -- a lead nobody could promote because
# nothing measured it.  A SEGMENT in ARGUMENT position (<+ !.L>) is what
# reaches them.
CASES += [
    # --- SEGMENT in a call's argument position: the stack-form generators ---
    ("SE1", "<DEFINE SE1 (L) #DECL ((L) LIST) <+ !.L>>", "<SE1 (1 2 3)>"),
    ("SE2", "<DEFINE SE2 (L) #DECL ((L) LIST) <LIST !.L>>", "<SE2 (1 2)>"),
    ("SE3", "<DEFINE SE3 (L) #DECL ((L) LIST) <+ 1 !.L>>", "<SE3 (2 3)>"),
    ("SE4", "<DEFINE SE4 (L) #DECL ((L) LIST) <VECTOR !.L>>", "<SE4 (1 2)>"),
    ("SE5", "<DEFINE SE5 (L) #DECL ((L) VECTOR) <+ !.L>>", "<SE5 [1 2]>"),
    ("SE6", "<DEFINE SE6 (L) #DECL ((L) LIST) <MAX !.L>>", "<SE6 (1 5 2)>"),
    ("SE7", "<DEFINE SE7 (L) #DECL ((L) LIST) <+ !<REST .L>>>", "<SE7 (1 2 3)>"),
    # --- the MAP family's other exits ---
    (
        "MR1",
        "<DEFINE MR1 (L) #DECL ((L) LIST) <MAPF ,LIST <FUNCTION (X) <MAPRET .X .X>> .L>>",
        "<MR1 (1 2)>",
    ),
    (
        "MR2",
        "<DEFINE MR2 (L) #DECL ((L) LIST) <MAPF ,LIST <FUNCTION (X) "
        "<COND (<==? .X 2> <MAPSTOP>) (T .X)>> .L>>",
        "<MR2 (1 2 3)>",
    ),
    (
        "MR3",
        "<DEFINE MR3 (L) #DECL ((L) LIST) <MAPR ,LIST <FUNCTION (X) <1 .X>> .L>>",
        "<MR3 (1 2)>",
    ),
    ("MR4", "<DEFINE MR4 (L) #DECL ((L) LIST) <MAPF <> <FUNCTION (X) .X> .L>>", "<MR4 (1 2)>"),
    # --- searching and sorting ---
    ("MB1", "<DEFINE MB1 (L) #DECL ((L) LIST) <MEMQ 2 .L>>", "<MB1 (1 2 3)>"),
    ("MB2", "<DEFINE MB2 (L) #DECL ((L) LIST) <MEMBER 2 .L>>", "<MB2 (1 2 3)>"),
    ("MB3", "<DEFINE MB3 (V) #DECL ((V) UVECTOR) <SORT <> .V>>", "<MB3 ![3 1 2!]>"),
    ("MB4", "<DEFINE MB4 (L) #DECL ((L) LIST) <MEMQ 9 .L>>", "<MB4 (1 2)>"),
    # --- FALSE, which is a whole TYPE in MDL and barely touched ---
    ("FA1", "<DEFINE FA1 () <COND (<> 1) (T 2)>>", "<FA1>"),
    ("FA2", "<DEFINE FA2 () <NOT <>>>", "<FA2>"),
    ("FA3", "<DEFINE FA3 (A) <OR .A <>>>", "<FA3 <>>"),
    ("FA4", "<DEFINE FA4 (A) #DECL ((A) <OR FIX FALSE>) <COND (.A .A) (T 0)>>", "<FA4 <>>"),
    # FA5 and FA6 are a BUG IN MDL 55 ITSELF, kept here because the oracle is
    # only honest if it records what the era actually does.  symana's BOOL-AN
    # handles an empty argument list with <SET FTYP ...> and then returns .FTY
    # -- one letter off, in EVERY source copy in every corpus: 15 files, from
    # the earliest (100159/symana.mud.1) through the MDL 55 tapes and the
    # 2100099/muddle era-comp tree to the MIM compiler's symana.mud, the last
    # lineage there is.  Nobody ever fixed it; do not go looking.  The era's COMPILED
    # symana reads the unassigned slot as garbage and it lands in the RSUBR's
    # DECL: MDL 55 compiles both to 12 words and then CALLING either dies
    # "BAD-TYPE-SPECIFICATION DECL-ELEMENT-NOT-FORM-OR-ATOM #LOSE *0*"
    # (measured on ecomp.55save, 2026-09-08).  Our interpreted symana refused
    # to compile them instead ("LVAL of unassigned atom: FTY").  FIXED HERE
    # 2026-09-10 (compil/CHANGES.md, symana's fourth change): the rule is
    # now to fix era bugs and record them, so ours compile and run -- <AND>
    # answers T, <OR> #FALSE -- and these two rows DIFFER from MDL 55 by
    # design: the era's 12 words are the garbage-DECL build.
    ("FA5", "<DEFINE FA5 () <AND>>", "<FA5>"),
    ("FA6", "<DEFINE FA6 () <OR>>", "<FA6>"),
    # --- nested and empty literals ---
    ("LT1", "<DEFINE LT1 () ((1) (2))>", "<LT1>"),
    ("LT2", "<DEFINE LT2 () [[1] [2]]>", "<LT2>"),
    ("LT3", "<DEFINE LT3 () ()>", "<LT3>"),
    ("LT4", "<DEFINE LT4 () []>", "<LT4>"),
    ("LT5", "<DEFINE LT5 () ![!]>", "<LT5>"),
    ("LT6", '<DEFINE LT6 () "">', "<LT6>"),
    ("LT7", "<DEFINE LT7 (A) #DECL ((A) LIST) (.A (.A))>", "<LT7 (1)>"),
    # --- many arguments, and deep argument expressions ---
    (
        "XA1",
        "<DEFINE XA1 (A B C D E) #DECL ((A B C D E) FIX) <+ .A .B .C .D .E>>",
        "<XA1 1 2 3 4 5>",
    ),
    (
        "XA2",
        "<DEFINE XA2 (A B C D E F G) #DECL ((A B C D E F G) FIX) <+ .A .G>>",
        "<XA2 1 2 3 4 5 6 7>",
    ),
    ("XA3", "<DEFINE XA3 (N) #DECL ((N) FIX) <+ <+ <+ <+ .N 1> 2> 3> 4>>", "<XA3 1>"),
    ("XA4", "<DEFINE XA4 (N) #DECL ((N) FIX) <+ .N <* .N <- .N </ .N 1>>>>>", "<XA4 3>"),
    # --- string and character work beyond the basics ---
    ("SG6", "<DEFINE SG6 (S) #DECL ((S) STRING) <SUBSTRUC .S 1 2>>", '<SG6 "ABCD">'),
    ("SG7", "<DEFINE SG7 (S) #DECL ((S) STRING) <REST .S 2>>", '<SG7 "ABCD">'),
    ("SG8", "<DEFINE SG8 (S) #DECL ((S) STRING) <EMPTY? .S>>", '<SG8 "">'),
    ("SG9", "<DEFINE SG9 (C) #DECL ((C) CHARACTER) <==? .C !\\A>>", "<SG9 !\\A>"),
    ("SG10", '<DEFINE SG10 (S) #DECL ((S) STRING) <=? .S "AB">>', '<SG10 "AB">'),
    # --- activations used the way ch9.8 describes, across a PROG boundary ---
    ("AC1", "<DEFINE AC1 ACT (N) #DECL ((N) FIX) <PROG () <RETURN 9 .ACT>>>", "<AC1 1>"),
    ("AC2", "<DEFINE AC2 (N) #DECL ((N) FIX) <PROG A1 () <PROG () <RETURN 9 .A1>> 5>>", "<AC2 1>"),
    ("AC3", "<DEFINE AC3 (N) #DECL ((N) FIX) <REPEAT R1 () <RETURN 9 .R1>>>", "<AC3 1>"),
    ("AC4", "<DEFINE AC4 (N) #DECL ((N) FIX) <PROG () <BIND () <RETURN 9>> 5>>", "<AC4 1>"),
    # --- assorted SUBRs with their own generators ---
    ("GN1", "<DEFINE GN1 (A) #DECL ((A) LIST) <ALLTYPES>>", "<GN1 (1)>"),
    ("GN2", "<DEFINE GN2 (A) #DECL ((A) LIST) <ILIST <LENGTH .A> 0>>", "<GN2 (1 2)>"),
    ("GN3", "<DEFINE GN3 (A) #DECL ((A) LIST) <COPY-INTO-SB .A>>", None),
    ("GN4", "<DEFINE GN4 (N) #DECL ((N) FIX) <VALID-TYPE? .N>>", None),
]


# GENERATED GRIDS.  Four hand-written batches found eleven divergences, but
# three of the hand cases were themselves wrong and MDL 55 had to reject them.
# Past ~200 cases the right instrument is a GRID: pick two or three axes, take
# the cross product, and let the era say which cells it refuses.  Coverage is
# then a property of the axes, not of anyone's attention.  Deterministic, so
# era_oracle.tsv is stable across runs.
#
# Prefixes GA..GJ (GL and GN are taken by hand cases).


def _generated():
    out = []

    # GA: structure operation x structured TYPE
    types = [
        ("L", "LIST", "(1 2 3)"),
        ("V", "VECTOR", "[1 2 3]"),
        ("U", "UVECTOR", "![1 2 3!]"),
        ("S", "STRING", '"ABC"'),
    ]
    ops = [
        "<LENGTH .A>",
        "<1 .A>",
        "<2 .A>",
        "<REST .A>",
        "<REST .A 2>",
        "<EMPTY? .A>",
        "<NTH .A 2>",
        "<3 .A>",
    ]
    for tl, tn, lit in types:
        for i, op in enumerate(ops, 1):
            out.append(
                (
                    "GA%s%d" % (tl, i),
                    "<DEFINE GA%s%d (A) #DECL ((A) %s) %s>" % (tl, i, tn, op),
                    "<GA%s%d %s>" % (tl, i, lit),
                )
            )

    # GB: binary arithmetic x DECL (including a "VALUE" declaration)
    decls = [
        ("F", "#DECL ((A B) FIX)"),
        ("N", ""),
        ("A", "#DECL ((A B) ANY)"),
        ("R", "#DECL ((A B) FIX (VALUE) FIX)"),
    ]
    for dl, decl in decls:
        for i, op in enumerate(["+", "-", "*", "/", "MIN", "MAX", "MOD"], 1):
            out.append(
                (
                    "GB%s%d" % (dl, i),
                    "<DEFINE GB%s%d (A B) %s <%s .A .B>>" % (dl, i, decl, op),
                    "<GB%s%d 7 2>" % (dl, i),
                )
            )
    for i, op in enumerate(["+", "-", "*", "/"], 1):
        out.append(
            (
                "GBX%d" % i,
                "<DEFINE GBX%d (A B) #DECL ((A B) FLOAT) <%s .A .B>>" % (i, op),
                "<GBX%d 7.0 2.0>" % i,
            )
        )

    # GC: predicate x DECL, on FIXes
    for dl, decl in [("F", "#DECL ((A B) FIX)"), ("N", "")]:
        for i, pr in enumerate(
            [
                "<0? .A>",
                "<1? .A>",
                "<L? .A .B>",
                "<G? .A .B>",
                "<L=? .A .B>",
                "<G=? .A .B>",
                "<==? .A .B>",
                "<N==? .A .B>",
            ],
            1,
        ):
            out.append(
                (
                    "GC%s%d" % (dl, i),
                    "<DEFINE GC%s%d (A B) %s %s>" % (dl, i, decl, pr),
                    "<GC%s%d 1 2>" % (dl, i),
                )
            )

    # GD: COND with N arms x predicate kind x trailing ELSE
    preds = [("Z", "<0? .N>"), ("E", "<==? .N 2>"), ("T", "<TYPE? .N FIX>")]
    for arms in (1, 2, 3):
        for pl, pr in preds:
            for el, els in [("", ""), ("E", " (T 9)")]:
                body = " ".join(
                    "(%s %d)" % (pr if k == 0 else "<G? .N %d>" % k, k + 1) for k in range(arms)
                )
                nm = "GD%d%s%s" % (arms, pl, el)
                out.append(
                    (
                        nm,
                        "<DEFINE %s (N) #DECL ((N) FIX) <COND %s%s>>" % (nm, body, els),
                        "<%s 2>" % nm,
                    )
                )

    # GE: loop x exit shape
    loops = [
        ("PR", "<PROG () <COND (<0? .N> <RETURN 1>)> 2>"),
        ("PC", "<PROG () <RETURN <COND (<0? .N> 1) (T 2)>>>"),
        ("RC", "<REPEAT () <COND (<0? .N> <RETURN 1>)> <SET N <- .N 1>>>"),
        ("RA", "<REPEAT () <COND (<G? .N 3> <RETURN .N>)> <SET N <+ .N 1>>>"),
        ("PA", "<PROG () <COND (<G? .N 3> <RETURN .N>)> <SET N <+ .N 1>> <AGAIN>>"),
        ("PN", "<PROG () <PROG () <COND (<0? .N> <RETURN 1>)>> 2>"),
        # MDL 55 REFUSES this one -- "NOT IN PROG/REPEAT RETURN": BIND binds
        # no activation (10.1.2) and there is no PROG outside it to return
        # from.  Kept as an era-refused row; AC4 has the legal shape.
        ("BR", "<BIND () <COND (<0? .N> <RETURN 1>)> 2>"),
        ("PP", "<PROG P1 () <PROG () <COND (<0? .N> <RETURN 1 .P1>)>> 2>"),
    ]
    for ll, body in loops:
        out.append(
            ("GE%s" % ll, "<DEFINE GE%s (N) #DECL ((N) FIX) %s>" % (ll, body), "<GE%s 0>" % ll)
        )

    # GF: MAP kind x applicator x body
    for ml, mk, bodies in [
        ("F", "MAPF", [".X", "<+ .X 1>"]),
        ("R", "MAPR", ["<1 .X>", "<LENGTH .X>"]),
    ]:
        for al, ap in [("N", "<>"), ("L", ",LIST"), ("V", ",VECTOR"), ("P", ",+")]:
            for bi, body in enumerate(bodies, 1):
                nm = "GF%s%s%d" % (ml, al, bi)
                out.append(
                    (
                        nm,
                        "<DEFINE %s (L) #DECL ((L) LIST) <%s %s <FUNCTION (X) %s> .L>>"
                        % (nm, mk, ap, body),
                        "<%s (1 2 3)>" % nm,
                    )
                )

    # GG: SET x scope x DECL x value kind
    for dl, dn, lit, vals in [
        ("F", "FIX", "5", ["9", "<+ .A 1>"]),
        ("L", "LIST", "(1 2)", ["(9)", "(9 !.A)"]),
    ]:
        for vi, val in enumerate(vals, 1):
            nm = "GGP%s%d" % (dl, vi)
            out.append(
                (
                    nm,
                    "<DEFINE %s (A) #DECL ((A) %s) <SET A %s> .A>" % (nm, dn, val),
                    "<%s %s>" % (nm, lit),
                )
            )
            nm = "GGX%s%d" % (dl, vi)
            out.append(
                (
                    nm,
                    '<DEFINE %s (A "AUX" B) #DECL ((A B) %s) <SET B %s> .B>' % (nm, dn, val),
                    "<%s %s>" % (nm, lit),
                )
            )
            nm = "GGG%s%d" % (dl, vi)
            out.append(
                (
                    nm,
                    "<DEFINE %s (A) #DECL ((A) %s) <PROG ((B .A)) #DECL ((B) %s) "
                    "<SET B %s> .B>>" % (nm, dn, dn, val),
                    "<%s %s>" % (nm, lit),
                )
            )

    # GH: argument-list shapes x two bodies
    shapes = [
        ("1", "(A)", "<GH%s%s 1>"),
        ("2", "(A B)", "<GH%s%s 1 2>"),
        ("3", "(A B C)", "<GH%s%s 1 2 3>"),
        ("O", '("OPTIONAL" A)', "<GH%s%s 1>"),
        ("AO", '(A "OPTIONAL" B)', "<GH%s%s 1>"),
        ("AOB", '(A "OPTIONAL" B C)', "<GH%s%s 1 2>"),
        ("AOD", '(A "OPTIONAL" (B 7))', "<GH%s%s 1>"),
        ("T", '("TUPLE" T)', "<GH%s%s 1 2>"),
        ("AT", '(A "TUPLE" T)', "<GH%s%s 1 2>"),
        ("AX", '(A "AUX" B)', "<GH%s%s 1>"),
        ("AOX", '(A "OPTIONAL" (B 1) "AUX" C)', "<GH%s%s 1>"),
    ]
    for sl, args, call in shapes:
        for bl, body in [("A", ".A"), ("K", "5")]:
            if sl == "T" and bl == "A":
                body = ".T"
            nm = "GH%s%s" % (sl, bl)
            out.append((nm, "<DEFINE %s %s %s>" % (nm, args, body), call % (sl, bl)))

    # GI: structure builders from arguments
    builders = [
        ("1", "(A) #DECL ((A) LIST)", "(0 !.A)", "(1 2)"),
        ("2", "(A) #DECL ((A) LIST)", "[0 !.A]", "(1 2)"),
        ("3", "(A) #DECL ((A) LIST)", "(.A .A)", "(1)"),
        ("4", "(A B) #DECL ((A B) FIX)", "[.A .B]", "1 2"),
        ("5", "(A) #DECL ((A) FIX)", "<LIST .A 1>", "7"),
        ("6", "(A) #DECL ((A) FIX)", "<VECTOR .A 1>", "7"),
        ("7", "(A B) #DECL ((A) FIX (B) LIST)", "<CONS .A .B>", "7 (8)"),
        ("8", "(S) #DECL ((S) STRING)", '<STRING .S "X">', '"AB"'),
        ("9", "(A) #DECL ((A) FIX)", "<ILIST 2 .A>", "7"),
        ("10", "(A) #DECL ((A) FIX)", "<IVECTOR 2 .A>", "7"),
        ("11", "(A) #DECL ((A) FIX)", "![.A .A!]", "7"),
        ("12", "(A) #DECL ((A) LIST)", "(!.A !.A)", "(1 2)"),
    ]
    for bl, args, body, call in builders:
        nm = "GI%s" % bl
        out.append((nm, "<DEFINE %s %s %s>" % (nm, args, body), "<%s %s>" % (nm, call)))

    # GJ: nesting depth of three constructs
    for d in (1, 2, 3, 4):
        e = ".N"
        for _ in range(d):
            e = "<+ %s 1>" % e
        out.append(("GJA%d" % d, "<DEFINE GJA%d (N) #DECL ((N) FIX) %s>" % (d, e), "<GJA%d 1>" % d))
        e = "1"
        for _ in range(d):
            e = "<COND (<0? .N> %s) (T 2)>" % e
        out.append(("GJC%d" % d, "<DEFINE GJC%d (N) #DECL ((N) FIX) %s>" % (d, e), "<GJC%d 0>" % d))
        e = ".N"
        for _ in range(d):
            e = "<PROG () %s>" % e
        out.append(("GJP%d" % d, "<DEFINE GJP%d (N) #DECL ((N) FIX) %s>" % (d, e), "<GJP%d 3>" % d))
    return out


CASES += _generated()


# EVERY TYPED SUBR.  subrty.mud's SUBR-DATA is the compiler's own list of the
# SUBRs it knows how to call -- name, arity, result type -- so "hit every valid
# target" means one compiled call per entry.  These are COMPILE-ONLY (no call):
# many are IO or process control, and the point is the emitted words, not the
# effect.  Embedded as a literal rather than parsed at import so the corpus is
# stable even if subrty.mud is ever swapped.  Arity: n exact, lo of a range,
# -1 for ANY (given two).  Names GK1..GKn; the SUBR is in the definition.
_SUBR_DATA = [
    ("*", -1),
    ("+", -1),
    ("-", -1),
    ("/", -1),
    ("0?", 1),
    ("1?", 1),
    ("1STEP", 1),
    ("==?", 2),
    ("=?", 2),
    ("ABS", 1),
    ("ACCESS", 2),
    ("ALLTYPES", 0),
    ("ANDB", -1),
    ("APPLY", -1),
    ("APPLYTYPE", 1),
    ("ARGS", 1),
    ("ASCII", 1),
    ("ASSIGNED?", 1),
    ("ASSOCIATIONS", 0),
    ("AT", 1),
    ("ATAN", 1),
    ("ATOM", 1),
    ("AVALUE", 1),
    ("BACK", 1),
    ("BITS", 1),
    ("BLOAT", 0),
    ("BLOCK", 1),
    ("BOUND?", 1),
    ("BREAK-SEQ", 2),
    ("CHANLIST", 0),
    ("CHANNEL", 0),
    ("CHTYPE", 2),
    ("CHUTYPE", 2),
    ("CLOSE", 1),
    ("CONS", 2),
    ("COS", 1),
    ("DISABLE", 1),
    ("DISPLAY", 2),
    ("ECHOPAIR", 2),
    ("EMPTY?", 1),
    ("ENABLE", 1),
    ("ENDBLOCK", 0),
    ("EQVB", -1),
    ("ERASE", 1),
    ("ERRET", 0),
    ("ERRORS", 0),
    ("EVAL", 1),
    ("EVALTYPE", 1),
    ("EVENT", 1),
    ("EXP", 1),
    ("FIX", 1),
    ("FLATSIZE", 3),
    ("FLOAD", 0),
    ("FLOAT", 1),
    ("FORM", -1),
    ("FRAME", 0),
    ("FREE", 1),
    ("FREE-RUN", 1),
    ("FUNCT", 1),
    ("G=?", 2),
    ("G?", 2),
    ("GASSIGNED?", 1),
    ("GC", 0),
    ("GET", 2),
    ("GETBITS", 2),
    ("GETL", 2),
    ("GETPROP", 2),
    ("GLOC", 1),
    ("GO", 1),
    ("GROW", 3),
    ("GUNASSIGN", 1),
    ("GVAL", 1),
    ("HANDLER", 2),
    ("IFORM", 1),
    ("ILIST", 1),
    ("IMAGE", 1),
    ("IN", 1),
    ("INDICATOR", 1),
    ("INSERT", 2),
    ("INT-LEVEL", 0),
    ("INTERRUPT", -1),
    ("INTERRUPTS", 0),
    ("ISTRING", 1),
    ("ITEM", 1),
    ("ITUPLE", 1),
    ("IUVECTOR", 1),
    ("IVECTOR", 1),
    ("L=?", 2),
    ("L?", 2),
    ("LEGAL?", 1),
    ("LENGTH", 1),
    ("LINK", 2),
    ("LIST", -1),
    ("LISTEN", -1),
    ("LLOC", 1),
    ("LOAD", 1),
    ("LOG", 1),
    ("LOGOUT", 0),
    ("LOOKUP", 2),
    ("LVAL", 1),
    ("MAIN", 0),
    ("MAPF", -1),
    ("MAPR", -1),
    ("MAX", -1),
    ("ME", 0),
    ("MEMBER", 2),
    ("MEMQ", 2),
    ("MIN", -1),
    ("MOBLIST", 0),
    ("MOD", 2),
    ("MONAD?", 1),
    ("N==?", 2),
    ("N=?", 2),
    ("NETACC", 1),
    ("NETS", 1),
    ("NETSTATE", 1),
    ("NEWTYPE", 2),
    ("NEXT", 1),
    ("NEXTCHR", 1),
    ("NOT", 1),
    ("NTH", 1),
    ("OBLIST?", 1),
    ("OFF", 1),
    ("ON", 3),
    ("OPEN", 0),
    ("ORB", -1),
    ("PARSE", 0),
    ("PNAME", 1),
    ("PRIMTYPE", 1),
    ("PRIN1", 1),
    ("PRINC", 1),
    ("PRINT", 1),
    ("PRINTB", 2),
    ("PRINTTYPE", 1),
    ("PROCESS", 1),
    ("PUT", 2),
    ("PUTBITS", 2),
    ("PUTPROP", 2),
    ("PUTREST", 2),
    ("QUIT", 0),
    ("QUITTER", 2),
    ("RANDOM", 0),
    ("READ", 0),
    ("READB", 2),
    ("READCHR", 1),
    ("REMOVE", 1),
    ("RENAME", 1),
    ("RESET", 1),
    ("REST", 1),
    ("RESTORE", 1),
    ("RESUME", 1),
    ("RESUMER", 0),
    ("RETRY", 0),
    ("RETURN", 1),
    ("ROOT", 0),
    ("RSUBR", 1),
    ("SAVE", 0),
    ("SET", 2),
    ("SETG", 2),
    ("SETLOC", 2),
    ("SIN", 1),
    ("SNAME", 0),
    ("SORT", -1),
    ("SQRT", 1),
    ("STATE", 1),
    ("STORE", 1),
    ("STRCOMP", 2),
    ("STRING", -1),
    ("STRUCTURED?", 1),
    ("SUBSTRUC", -1),
    ("SUICIDE", 1),
    ("TAG", 1),
    ("TERPRI", 1),
    ("TIME", -1),
    ("TOP", 1),
    ("TTYECHO", 2),
    ("TUPLE", -1),
    ("TYI", 0),
    ("TYPE", 1),
    ("TYPE?", -1),
    ("TYPEPRIM", 1),
    ("UNASSIGN", 1),
    ("UNPARSE", 2),
    ("UTYPE", 1),
    ("UVECTOR", -1),
    ("VALRET", 1),
    ("VALUE", 1),
    ("VECTOR", -1),
    ("XORB", -1),
]


# WHAT MDL 55 DOES WITH THE DEGENERATE ONES (2026-09-08).  A two-argument call
# to a SUBR whose arity is ANY is the minimum shape, and for a few it is
# degenerate enough to break the ERA'S OWN COMPILER rather than be refused:
#
#   GK102 <MAPF .A0 .A1>   *ERROR* NTH-REST-PUT-OUT-OF-RANGE inside MAPFR-GEN
#   GK103 <MAPR .A0 .A1>   the same -- a MAPF with no structure at all
#   GK180 <TYPE? .A0 .A1>  *ERROR* OUT-OF-BOUNDS PUTREST -- a non-constant TYPE
#
# Those are internal errors in ecomp.55save, not diagnostics: MDL 55 drops
# to a listener mid-compile.  Kept as ERROR rows; they say something true
# about the era.  Cleanly REFUSED, by contrast, and also kept:
#
#   GK69  <GO .A0>      BAD ARG TO GO (needs a literal tag)
#   GK154 <RETURN .A0>  NOT IN PROG/REPEAT
#   GK172 <TAG .A0>     NOT IN PROG/REPEAT
#
# and GX1, a legal GO/TAG inside a PROG, gets "WARNING GO/TAG NOT REALLY
# SUPPORTED" then "UNDEFINED LABEL" -- the MDL 55 compiler does not do GO.


def _generated_subrs():
    out = []
    for i, (nm, ar) in enumerate(_SUBR_DATA, 1):
        n = 2 if ar < 0 else ar
        args = " ".join("A%d" % k for k in range(n))
        call = " ".join(".A%d" % k for k in range(n))
        out.append(
            (
                "GK%d" % i,
                "<DEFINE GK%d (%s) <%s%s>>" % (i, args, nm, (" " + call) if call else ""),
                None,
            )
        )
    return out


CASES += _generated_subrs()

# THE CONTEXT-ONLY CONSTRUCTS a SUBR list cannot reach: things that need a
# PROG around them, a FRAME, a BITS object, or an explicit form of something
# usually written as .X / ,X.  These get real calls, so the answer is checked.
CASES += [
    (
        "GX1",
        "<DEFINE GX1 (N) #DECL ((N) FIX) <PROG () <COND (<0? .N> <GO L1>)> <SET N 5> <TAG L1> .N>>",
        "<GX1 0>",
    ),
    (
        "GX2",
        "<DEFINE GX2 (N) #DECL ((N) FIX) <REPEAT () <COND (<G? .N 3> <RETURN .N>)> "
        "<SET N <+ .N 1>> <AGAIN>>>",
        "<GX2 0>",
    ),
    ("GX3", "<DEFINE GX3 (A) #DECL ((A) LIST) <LENGTH? .A 2>>", "<GX3 (1 2 3)>"),
    ("GX4", "<DEFINE GX4 (A) #DECL ((A) LIST) <LENGTH? .A 5>>", "<GX4 (1 2 3)>"),
    ("GX5", "<DEFINE GX5 (A) <ASSIGNED? A>>", "<GX5 1>"),
    ("GX6", "<DEFINE GX6 () <GVAL GLX>>", "<GX6>"),
    ("GX7", "<DEFINE GX7 (A) <LVAL A>>", "<GX7 4>"),
    ("GX8", "<DEFINE GX8 (W) #DECL ((W) FIX) <GETBITS .W <BITS 3 0>>>", "<GX8 13>"),
    ("GX9", "<DEFINE GX9 (W) #DECL ((W) FIX) <PUTBITS .W <BITS 3 0> 1>>", "<GX9 8>"),
    ("GX10", "<DEFINE GX10 () <BITS 3 2>>", "<GX10>"),
    ("GX11", "<DEFINE GX11 (A B) #DECL ((A B) FIX) <EQVB .A .B>>", "<GX11 5 3>"),
    ("GX12", "<DEFINE GX12 (A) #DECL ((A) LIST) <FLATSIZE .A 100>>", "<GX12 (1 2)>"),
    ("GX13", "<DEFINE GX13 (A B) <N=? .A .B>>", "<GX13 (1) (2)>"),
    # 10.3.5: <STACKFORM function arg pred>, three arguments -- the era said
    # "TOO MANY ARGS" to four, and "STACKFORM IS HAZARDOUS TO YOUR CODE"
    ("GX14", "<DEFINE GX14 (A) #DECL ((A) LIST) <STACKFORM + <1 .A> <NOT <EMPTY? .A>>>>", None),
    # NEXT walks ASSOCIATIONS (13.4), not lists: the era said "BAD ARGUMENT TO
    # NEXT" for a LIST.  Compile-only, so an empty association chain is fine.
    ("GX15", "<DEFINE GX15 () <NEXT <ASSOCIATIONS>>>", None),
    ("GX16", "<DEFINE GX16 (A) #DECL ((A) FIX) <TUPLE .A 2>>", None),
    ("GX17", "<DEFINE GX17 (A) #DECL ((A) FIX) <ITUPLE .A 0>>", None),
    ("GX18", "<DEFINE GX18 (A) <TYPEPRIM <TYPE .A>>>", "<GX18 (1)>"),
    ("GX19", "<DEFINE GX19 (S) #DECL ((S) STRING) <PARSE .S>>", '<GX19 "7">'),
    ("GX20", "<DEFINE GX20 (A) <GASSIGNED? A>>", "<GX20 1>"),
    ("GX21", "<DEFINE GX21 (A) #DECL ((A) FIX) <RANDOM .A>>", None),
    ("GX22", "<DEFINE GX22 (A) #DECL ((A) FLOAT) <SQRT .A>>", "<GX22 4.0>"),
    ("GX23", '<DEFINE GX23 (A) #DECL ((A) STRING) <STRCOMP .A "B">>', '<GX23 "A">'),
    ("GX24", "<DEFINE GX24 (A) #DECL ((A) LIST) <PRINC .A>>", None),
    ("GX25", "<DEFINE GX25 (A) #DECL ((A) LIST) <PRIN1 .A> <TERPRI>>", None),
]


def _unbalanced(src):
    """<> depth of a definition, ignoring strings and !\\c character literals.

    A definition one ">" short does not error -- MDL 55 simply WAITS for the
    rest of the form, swallows the sentinel that follows, and the session is
    lost from there on.  XA4 cost a whole collect run that way, and the log
    blamed apsim.  Cheaper to refuse to send it.
    """
    d = i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == '"':
            i += 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == "\\" else 1
        elif c == "!" and i + 1 < n and src[i + 1] == "\\":
            i += 2
        elif c == "<":
            d += 1
        elif c == ">":
            d -= 1
        i += 1
    return d


# PUTBITS through every branch of bitsgen's ZERQ.  GK137 (<PUTBITS .A0 .A1>,
# no third argument) is where ours and MDL 55 part: the era emits MOVEI C,0,
# ours reads the ATOM T out of the reference vector, because ZERQ's
# predicate-only COND clause returns T for two kids and our bitsgen revision
# (7005458/xcompi/bitsge.ucr002) references THAT, where the revision before it
# (bitsge.ucr001) referenced a literal 0 whenever ZERQ was true.  The two
# revisions differ in exactly that one line, so these cases decide which one
# the 55 binary embodies -- PB8 and PB11 in particular, where a non-zero
# constant tells the two apart at run time.
#
# MEASURED 2026-09-08: NEITHER.  MDL 55 compiles PB1-PB4 (ours RAISED on the
# T: "comparison on non-number", ARG-WRONG-TYPE) and emits MOVEI C,0 for PB5
# and GK137, yet MOVEI C,7 for PB8 -- so its ZERQ answers a numeric 0 for two
# kids AND the ELSE arm references the real constant.  bitsgen.mud's ZERQ now
# returns 0 there (compil/CHANGES.md); all fourteen are IDENTICAL, and the
# era's own compiled <PB5 -1 <BITS 3 0>> answers -8, as ours does.
CASES += [
    ("PB1", "<DEFINE PB1 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 18 0>>>", "<PB1 -1>"),
    ("PB2", "<DEFINE PB2 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 18 18>>>", "<PB2 -1>"),
    ("PB3", "<DEFINE PB3 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0>>>", "<PB3 -1>"),
    ("PB4", "<DEFINE PB4 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 20>>>", "<PB4 -1>"),
    ("PB5", "<DEFINE PB5 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B>>", "<PB5 -1 <BITS 3 0>>"),
    ("PB6", "<DEFINE PB6 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0> 0>>", "<PB6 -1>"),
    ("PB7", "<DEFINE PB7 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 18 0> 0>>", "<PB7 -1>"),
    ("PB8", "<DEFINE PB8 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B 7>>", "<PB8 0 <BITS 3 0>>"),
    ("PB9", "<DEFINE PB9 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B 0>>", "<PB9 -1 <BITS 3 0>>"),
    ("PB10", "<DEFINE PB10 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0> 7>>", "<PB10 0>"),
    (
        "PB11",
        "<DEFINE PB11 (A B) #DECL ((A) FIX (B) BITS) <PUTBITS .A .B 5>>",
        "<PB11 0 <BITS 3 0>>",
    ),
    ("PB12", "<DEFINE PB12 (A) #DECL ((A) FIX) <PUTBITS .A <BITS 3 0> 5>>", "<PB12 0>"),
]

# SET of a SPECIAL variable, around SP2 -- the one case left that differs from
# MDL 55 by words alone (25 against our 27).  Ours loads the datum's TYPE word
# too (MOVE B,-3(TP) / MOVE D,-2(TP) / EXCH B,D where the era has MOVE
# B,-2(TP)): codgen's SET-GEN takes the DECL's type only for a non-SPECIAL
# symbol, and symana's SET-ANA derives none for it because BIND-AN leaves a
# plain argument's CURRENT-TYPE unset.  These map WHEN the era's SET on a
# SPECIAL is static.
#
# MEASURED 2026-09-08: ALWAYS, when the value's type is known -- SP2, SP4 and
# SP12-SP18 all differed, by the type-word load; SP5 (AUX), SP6/SP9 (value
# dynamic from a call), SP7 (FIX), SP8 (ANY), SP10, SP11 (not SPECIAL) never
# did.  The DECL fallback in SET-GEN admits a SPECIAL whose SPEC-SYM is the
# marker FUDGE, which BIND-CODE's general loop sets and its fast argument loop
# did not; codgen.mud's fast loop now sets it too (compil/CHANGES.md), and all
# eighteen are IDENTICAL.  No archived codgen has the marking; MDL 55 does.
CASES += [
    ("SP4", "<DEFINE SP4 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> 1>", "<SP4 (1 2)>"),
    (
        "SP5",
        '<DEFINE SP5 ("AUX" (A (1 2))) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> .A>',
        "<SP5>",
    ),
    ("SP6", "<DEFINE SP6 (A) #DECL ((A) <SPECIAL LIST>) <SET A (1 !.A)> .A>", "<SP6 (2)>"),
    ("SP7", "<DEFINE SP7 (A) #DECL ((A) <SPECIAL FIX>) <SET A <+ .A 1>> .A>", "<SP7 2>"),
    ("SP8", "<DEFINE SP8 (A) #DECL ((A) <SPECIAL ANY>) <SET A (!.A)> .A>", "<SP8 (1 2)>"),
    ("SP9", "<DEFINE SP9 (A) #DECL ((A) <SPECIAL LIST>) <SET A (1 2)> .A>", "<SP9 (3)>"),
    (
        "SP10",
        '<DEFINE SP10 (A "AUX" B) #DECL ((A B) <SPECIAL LIST>) <SET B (!.A)> .B>',
        "<SP10 (1 2)>",
    ),
    ("SP11", "<DEFINE SP11 (A) #DECL ((A) LIST) <SET A (!.A)> .A>", "<SP11 (1 2)>"),
    ("SP12", "<DEFINE SP12 (A) #DECL ((A) <SPECIAL LIST>) <SET A .A> .A>", "<SP12 (1 2)>"),
    ("SP13", "<DEFINE SP13 (A B) #DECL ((A B) <SPECIAL LIST>) <SET A .B> .A>", "<SP13 (1) (2)>"),
    (
        "SP14",
        "<DEFINE SP14 (A B) #DECL ((A) <SPECIAL LIST> (B) LIST) <SET A .B> .A>",
        "<SP14 (1) (2)>",
    ),
    ("SP15", "<DEFINE SP15 (A) #DECL ((A) <SPECIAL LIST>) <SET A <REST .A>> .A>", "<SP15 (1 2)>"),
    ("SP16", "<DEFINE SP16 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)>>", "<SP16 (1 2)>"),
    (
        "SP17",
        "<DEFINE SP17 (A) #DECL ((A) <SPECIAL LIST>) <SET A (!.A)> <SET A (!.A)> .A>",
        "<SP17 (1 2)>",
    ),
    ("SP18", "<DEFINE SP18 (A) #DECL ((A) <SPECIAL <LIST FIX>>) <SET A (!.A)> .A>", "<SP18 (1 2)>"),
]

# A call to a name MDL 55 does not have.  DSKDATE is TAA's (TELL's), not MDL's:
# unassigned in a bare MDL 55, and mdllib's datime.mud calls it anyway.  The
# era compiles the call as an external MCALL by name (11 instructions; the
# RSUBR then dies UNBOUND-VARIABLE DSKDATE when run).  Ours died COMPILING it:
# the compiler image had DSKDATE assigned as a pymdl SUBR, so coding.mud took
# the SUBR path and ATOSQ had no era label to give -- STORAGE-TYPES-DIFFER on
# <CHTYPE #FALSE MUDREF>.  No call: the answer would be an error either way.
CASES += [
    ("DT1", "<DEFINE DT1 () <CHTYPE <DSKDATE> WORD>>", None),
    ("DT2", "<DEFINE DT2 (X) #DECL ((X) FIX) <NOSUCHSUBR .X 1>>", None),
    # ...but NOT inside a PROG binding's init: MDL 55 evaluates that at
    # compile time and dies UNBOUND-VARIABLE DSKDATE (measured 2026-09-08 on
    # this and on mdllib's DATE verbatim).  Ours does the same, so datime's
    # DATE not compiling in a bare compiler image is the era's behaviour.
    ("DT3", "<DEFINE DT3 () <PROG ((W <CHTYPE <DSKDATE> WORD>)) .W>>", None),
    # mdllib's DATE verbatim, renamed
    (
        "DT4",
        '<DEFINE DT4 ("OPTIONAL" (D <>)) #DECL (("VALUE") <LIST FIX FIX FIX>) '
        "<COND (<AND .D <TYPE? .D LIST>> .D) (T <PROG ((W <CHTYPE <DSKDATE> WORD>)) "
        "(<+ 1900 <CHTYPE <GETBITS .W <BITS 7 27>> FIX>> <CHTYPE <GETBITS .W <BITS 4 23>> FIX> "
        "<CHTYPE <GETBITS .W <BITS 5 18>> FIX>)>)>>",
        None,
    ),
]

# mdllib's CUP+ shape: a MAPF whose FUNCTION PUTs into each element.  Ours died
# compiling it "LVAL of unassigned atom: PUT-COMMON-DAT!-STRGEN" -- a SPECIAL
# strgen SETs and nobody in this path binds.
CASES += [
    (
        "CU1",
        "<DEFINE CU1 (L P) #DECL ((L) <LIST [REST VECTOR]> (P) FIX) "
        "<MAPF <> <FUNCTION (C) #DECL ((C) VECTOR) "
        "<COND (<G? <2 .C> .P> <PUT .C 2 <+ <2 .C> 1>>)>> .L>>",
        "<CU1 ([1 5] [1 2]) 3>",
    ),
    (
        "CU2",
        "<DEFINE CU2 (C) #DECL ((C) VECTOR) <PUT .C 2 <+ <2 .C> 1>>>",
        "<CU2 [1 5]>",
    ),
    # CUP+ itself, with its NEWTYPE: the element is a CURSOR, not a VECTOR
    (
        "CU3",
        "<PROG () <NEWTYPE CURSR3 VECTOR> <DEFINE CU3 (LOC POS AMT) "
        "#DECL ((LOC) LOCATIVE (POS AMT) FIX) <COND (<G? .AMT 0> <MAPF <> "
        "<FUNCTION (C) #DECL ((C) CURSR3) <COND (<G? <2 .C> .POS> "
        "<PUT .C 2 <+ .AMT <2 .C>>>)>> <REST <GET .LOC CURSR3 '(T)>>>)>>>",
        None,
    ),
    # ...and with the NEWTYPE's own DECL, as edit.mud declares it: the element
    # type is then KNOWN, and that is the path that read PUT-COMMON-DAT
    (
        "CU4",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU4 (LOC POS AMT) "
        "#DECL ((LOC) LOCATIVE (POS AMT) FIX) <COND (<G? .AMT 0> <MAPF <> "
        "<FUNCTION (C) #DECL ((C) CURSR4) <COND (<G? <2 .C> .POS> "
        "<PUT .C 2 <+ .AMT <2 .C>>>)>> <REST <GET .LOC CURSR4 '(T)>>>)>>>",
        None,
    ),
]

# PUT into a DECLed NEWTYPE element, the arms around CU4: value used or
# flushed, with and without the MAPF and the REST
CASES += [
    (
        "CU5",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU5 (C) #DECL ((C) "
        "CURSR4) <PUT .C 2 <+ 1 <2 .C>>>>>",
        None,
    ),
    (
        "CU6",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU6 (C) #DECL ((C) "
        "CURSR4) <PUT .C 2 <+ 1 <2 .C>>> 0>>",
        None,
    ),
    (
        "CU7",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU7 (L) #DECL ((L) <LIST "
        "[REST CURSR4]>) <MAPF <> <FUNCTION (C) "
        "#DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>> <REST .L>>>>",
        None,
    ),
    (
        "CU8",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU8 (L) #DECL ((L) <LIST "
        "[REST CURSR4]>) <MAPF ,LIST <FUNCTION (C) "
        "#DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>> <REST .L>>>>",
        None,
    ),
    (
        "CU9",
        "<PROG () <NEWTYPE CURSR4 VECTOR '<VECTOR ANY FIX ATOM>> <DEFINE CU9 (L) #DECL ((L) <LIST "
        "[REST CURSR4]>) <MAPF <> <FUNCTION (C) "
        "#DECL ((C) CURSR4) <PUT .C 2 <+ 1 <2 .C>>>> .L>>>",
        None,
    ),
]

# MAPF with NO structure arguments -- it loops until MAPSTOP -- from mat.mud's
# GET-FILENAMES-FROM-FILE, where ours died NEGATIVE-ARGUMENT allocating -1
# frame slots (<ILIST -1 ...> under ALLOCATE:SLOTS).
#
# MEASURED 2026-09-08: MF2, MF3 and MF9 MDL 55 REFUSES (BAD-SYNTAX -- a
# MAPSTOP with an argument in a zero-structure MAPF), MF6 is IDENTICAL, and
# MF4/MF5/MF8 -- the FUNCTION with an "AUX" and an inner MAPF with MAPSTOP --
# were the failure: varana's -1 SSLOTS sentinel handed to SALLOC:SLOTS.  The
# 55-era tape's mapgen guards it (compil/CHANGES.md); with the guard every
# INSTRUCTION word is the era's and the pool is one dead [3,,3] literal
# short, so the three stay DIFFER by exactly that.
CASES += [
    ("MF2", "<DEFINE MF2 () <MAPF ,LIST <FUNCTION () <MAPSTOP 1>>>>", "<MF2>"),
    (
        "MF3",
        '<DEFINE MF3 () <MAPF ,LIST <FUNCTION ("AUX" (S "A")) #DECL ((S) STRING) <MAPSTOP .S>>>>',
        "<MF3>",
    ),
    (
        "MF4",
        '<PROG () <NEWTYPE FILE-BUFFER VECTOR> <DEFINE MF4 (FILENAME "AUX" FILE-LIST BUF) '
        "#DECL ((FILE-LIST) LIST (FILENAME) STRING (BUF) FILE-BUFFER) "
        "<COND (<FILE-EXISTS? .FILENAME> <SET BUF <MAKE-FILE-BUFFER <ISTRING 80 !\\@ > "
        '<OPEN "READ" .FILENAME>>>) (<ERROR "NOT FOUND" .FILENAME>)> <FILL-BUFFER .BUF> '
        '<SET FILE-LIST <MAPF ,LIST <FUNCTION ("AUX" (STOP-CHARS <STRING !\\, <ASCII 13>>)) '
        "#DECL ((STOP-CHARS) STRING) <SKIP-FILE-SEPARATORS .BUF> "
        "<COND (<AND <EOF? .BUF> <BUFFER-EMPTY? .BUF>> <MAPSTOP>) "
        "(<MAPF ,STRING <FUNCTION (CHAR) #DECL ((CHAR) CHARACTER) "
        "<AND <BUFFER-EMPTY? .BUF> <MAPSTOP>> <PUT .BUF 1 <+ <1 .BUF> 1>> "
        "<AND <MEMQ .CHAR .STOP-CHARS> <MAPSTOP>> .CHAR> <REST <3 .BUF> <- <1 .BUF> 1>>>)>>>> "
        "<COND (<EMPTY? ,FILE-LIST> <SETG FILE-LIST .FILE-LIST>) "
        "(<PUTREST <REST ,FILE-LIST <- <LENGTH ,FILE-LIST> 1>> .FILE-LIST>)>>>",
        None,
    ),
]
# ...narrowing MF4, and SUBSTRUC with a REST of its own structure as the
# fourth argument (mat.mud's TABLE-INSERT), which reached backan's SUB-CASE-1
# and its call to comsub's INTERNAL GET-SUB-DATA -- exported now, with strgen's
# RCHK that comsub itself needs.  Once TI1 could compile it was two words
# short and answered [1 3 4] for [1 2 4]: our xcompi comsub set the BLT up one
# word per element, and a VECTOR's are two.  The 2100099 revision doubles the
# count (compil/CHANGES.md); TI1 and TI2 are IDENTICAL with it.
CASES += [
    (
        "MF5",
        '<DEFINE MF5 (BUF) #DECL ((BUF) VECTOR) <MAPF ,LIST <FUNCTION ("AUX" (SC <STRING !\\, '
        "<ASCII 13>>)) "
        "#DECL ((SC) STRING) <COND (<EMPTY? .SC> <MAPSTOP>) (<MAPF ,STRING <FUNCTION (CH) "
        "#DECL ((CH) CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> <REST <3 .BUF> <- <1 .BUF> "
        "1>>>)>>>>",
        None,
    ),
    (
        "MF6",
        '<DEFINE MF6 () <MAPF ,LIST <FUNCTION ("AUX" (SC "AB")) #DECL ((SC) STRING) <COND (<EMPTY? '
        ".SC> <MAPSTOP>) (.SC)>>>>",
        None,
    ),
    (
        "MF7",
        "<DEFINE MF7 (BUF SC) #DECL ((BUF) VECTOR (SC) STRING) <MAPF ,STRING <FUNCTION (CH) "
        "#DECL ((CH) CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> <REST <3 .BUF> <- <1 .BUF> "
        "1>>>>",
        '<MF7 [1 2 "ABC"] "C">',
    ),
    (
        "TI1",
        "<DEFINE TI1 (V N F) #DECL ((V) VECTOR (N F) FIX) <SUBSTRUC .V 0 .N <REST .V .F>>>",
        "<TI1 [1 2 3 4] 2 1>",
    ),
    (
        "TI2",
        "<DEFINE TI2 (V N F) #DECL ((V) UVECTOR (N F) FIX) <SUBSTRUC .V 0 .N <REST .V .F>>>",
        "<TI2 ![1 2 3 4!] 2 1>",
    ),
]
CASES += [
    # bisecting MF5: the AUX init that CALLS, and the inner MAPF with MAPSTOP
    (
        "MF8",
        '<DEFINE MF8 (BUF) #DECL ((BUF) VECTOR) <MAPF ,LIST <FUNCTION ("AUX" (SC "AB")) '
        "#DECL ((SC) STRING) <COND (<EMPTY? .SC> <MAPSTOP>) (<MAPF ,STRING <FUNCTION (CH) "
        "#DECL ((CH) CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> <REST <3 .BUF> <- <1 .BUF> "
        "1>>>)>>>>",
        None,
    ),
    (
        "MF9",
        '<DEFINE MF9 () <MAPF ,LIST <FUNCTION ("AUX" (SC <STRING !\\, <ASCII 13>>)) '
        "#DECL ((SC) STRING) <COND (<EMPTY? .SC> <MAPSTOP>) (<MAPSTOP .SC>)>>>>",
        None,
    ),
    # MF7's code is MDL 55's word for word and RAISES when run.  Split by
    # MQ1-MQ7: MEMQ of a CHARACTER in a STRING is fine (MQ1, MQ4), REST of a
    # STRING held in a VECTOR is fine (MQ5), MAPF ,STRING over a STRING that
    # comes out of a VECTOR element is what raises ARG-WRONG-TYPE (MQ6, MQ3,
    # MF7) -- era-identical words, so the fault was in running them: pdp10's
    # TYPSEG stored the bare count in DSTORE where the era stores the whole
    # type word, and the generic loop writes DSTORE back over the pair's type
    # word every element.  FIXED 2026-09-09 (tests/test_compiled_string_walk.py).
    #
    # The seven older "answer" mismatches, taken the same day, all runtime:
    #   SB4   SUBSTRUC on a VECTOR RCALLs GIBLOK       -- bridged (= IBLOCK)
    #   AS3   PUTPROP/GETPROP: CIPUTP and CIGTPR        -- bridged
    #   GX22  SQRT: CSQRT, the AC-pair convention       -- bridged
    #   QU1   ('A): a QUOTEd RSUBR parameter was evaluated -- eval.py honours
    #         the compiled DECL's "QUOTE"/"ARGS"/"TUPLE"/"CALL" markers now
    #   QU2   ("ARGS" A): the forms go in as ONE LIST; the entry vector
    #         indexes on one argument (traced: three landed the PUSHJ @0(A)
    #         on itself)
    #   EQ3   compiled <=? ,EQX ,EQX> answers T on MDL 55 too (its compiled
    #         GVAL read does not check); the interpreted error is right.  DATA.
    #   GHTA  ("TUPLE" T) .T: MDL 55 dies ILLEGAL-ARGUMENT-BLOCK printing the
    #         dead TUPLE interpreted AND compiled; ours printed [1 2] compiled
    #         -- the bridge now marks a returned TUPLE above the live stack
    #         top dead, and both sides raise.
    (
        "MQ1",
        "<DEFINE MQ1 (CH S) #DECL ((CH) CHARACTER (S) STRING) <MEMQ .CH .S>>",
        '<MQ1 !\\B "ABC">',
    ),
    (
        "MQ2",
        "<DEFINE MQ2 (S) #DECL ((S) STRING) <MAPF ,STRING <FUNCTION (CH) <AND <==? .CH !\\C> "
        "<MAPSTOP>> .CH> .S>>",
        '<MQ2 "ABCD">',
    ),
]
CASES += [
    # MF7 at run time, split: the REST of a STRING inside a VECTOR, and the MEMQ+MAPSTOP
    (
        "MQ3",
        "<DEFINE MQ3 (BUF) #DECL ((BUF) VECTOR) <MAPF ,STRING <FUNCTION (CH) .CH> <REST <3 .BUF> "
        "<- <1 .BUF> 1>>>>",
        '<MQ3 [1 2 "ABC"]>',
    ),
    (
        "MQ4",
        "<DEFINE MQ4 (S SC) #DECL ((S SC) STRING) <MAPF ,STRING <FUNCTION (CH) #DECL ((CH) "
        "CHARACTER) <AND <MEMQ .CH .SC> <MAPSTOP>> .CH> .S>>",
        '<MQ4 "ABC" "C">',
    ),
]
CASES += [
    # MQ3 at run time, split further: REST of a STRING held in a VECTOR
    ("MQ5", "<DEFINE MQ5 (BUF) #DECL ((BUF) VECTOR) <REST <3 .BUF> 1>>", '<MQ5 [1 2 "ABC"]>'),
    (
        "MQ6",
        "<DEFINE MQ6 (BUF) #DECL ((BUF) VECTOR) <MAPF ,STRING <FUNCTION (CH) .CH> <3 .BUF>>>",
        '<MQ6 [1 2 "ABC"]>',
    ),
    (
        "MQ7",
        "<DEFINE MQ7 (S) #DECL ((S) STRING) <MAPF ,STRING <FUNCTION (CH) .CH> <REST .S 1>>>",
        '<MQ7 "ABC">',
    ),
]

_BAD = [(n, _unbalanced(d)) for n, d, _c in CASES if _unbalanced(d)]
if _BAD:
    raise SystemExit(
        "era_oracle: %d case(s) with unbalanced <>: %s"
        % (len(_BAD), ", ".join("%s (%+d)" % b for b in _BAD))
    )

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
            if "#CODE" not in txt or "!" not in txt.split("#CODE", 1)[-1]:
                # GAS3 compiled clean and its print came back as three bytes: a
                # transient short read.  One more sentinel round-trip gets the
                # rest; without it the row is lost for nothing.
                txt += step("<PRIN1 <1 ,%s>>" % name, 300)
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
    except Exception as exc:
        # MDL 55 has a per-job CPU budget and apsim simply goes away when it
        # runs out -- a corpus this size outlives one job.  The retry loop in
        # collect() exists for that, but an escaping BrokenPipeError defeated
        # it and lost the whole run.  End the session cleanly instead and let
        # the caller start another on whatever is left.
        log("  session ended early: %s: %s" % (type(exc).__name__, str(exc)[:50]))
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
