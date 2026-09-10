#!/usr/bin/env python3
"""Can the era compiler still compile ITS OWN SOURCE, here?

The surviving fbins are proof by artifact that MIT's compiler compiled its own
56 modules.  This asks the same question of the compiler running on pymdl, and
the answer is a number that moves when the ENGINE gets better -- unlike
`era_refusals.py`, which asks about individual SHAPES.

    PYTHONPATH=src python3 tools/era_selfhost.py [MODULE ...]
    MODS="symana cacs" BUDGET=3600 PYTHONPATH=src python3 tools/era_selfhost.py
    TREE=mdllib VERBOSE=1 PYTHONPATH=src python3 tools/era_selfhost.py

THE OTHER TREES (2026-09-08).  TREE=mdllib | mudbug | mprog | . measures the
library, the debugger, the small programs and the loose files the same way.
compil's modules ARE the image; any other tree's file is FLOADed into a fresh
image first (REDEFINE on -- the image already holds some of those packages as
era binaries), its DEFINEs are taken, and then everything the image had under
those names is PUT BACK: the compiler must keep running on ITS OWN runtime.
datime.mud redefines the RTIME that formats "Job done in:", and with the
interpreted one installed every compile after the load died UNBOUND DSKDATE
inside the printout.  MDL 55 does exactly the same when DATE is redefined
under it (eraprobe, measured).  A file's FUNCTION is installed only while it
is being compiled; a name the image RUNS on (DATE, RTIME) is compiled under an
alias, NAME-SELFHOST, so the printout keeps its own -- same code, only the
RSUBR's name atom differs, and the count is what is kept.  _stage_tree puts
our mdllib SOURCES where <USE> looks (the staged mdllib holds era fbins only),
the tree's own sources, and the binaries those sources FLOAD by ITS name,
from the archive (PYMDL_ERA_CORPUS) since the vendored corpus holds only what
the compiler loads.  VERBOSE=1 names each function that did not compile.

    compil  891/894   the three are era binaries in the image, not FUNCTIONs
                      (atosq, popwr2, wofch); on DEFECTS 891/891
    mprog    20/20
    .        34/34    mat, matxgp, inquire
    mdllib  442/442
    mudbug  468/468
    (measured 2026-09-09 on ae30c12, SECONDS=600, the five trees in
    parallel: 159, 71 and 75 minutes for compil, mdllib and mudbug; no
    timeouts, every file loads, every FUNCTION compiles)

The run before that, 2026-09-09 on e4a688a, was compil 890/894, mprog 20/21,
. 34/34, mdllib 435/447, mudbug 421/472, and its shortfalls were: rdb did
not FLOAD (a top-level <TITLE>), newlf and nlib did not FLOAD on mudbug
(,ITS; TITLE), clean's four ;<DEFINE comments and lsrtns's quoted
ITS-GET-NAME counted as functions, one coding name not in the image, and
DO-ASSEMB timing out at 300s.  Each was run down separately -- the next
section and the file-by-file list after it say how -- then rdb 5/5, clean
13/13, lsrtns 6/6, coding 50/50, newlf 29/29, nlib 11/11 module by module,
and the tree runs above.

THE TWO TIMEOUTS, run to the end (2026-09-09).  glue's PASS-1 compiles in
247s: ~2.3M COND evaluations of interpreted compiler, nothing wrong, just
past a 150s or 300s budget.  coding's DO-ASSEMB compiled in 420s only after
two fixes, because under any budget it ended UNBOUND-VARIABLE NAMED from
inside the compiler's own assembler.  coding.mud, loaded into an image where
COMPILE is on ROOT, opens no package: it <REMOVE "TITLE" <ROOT>>s and
re-DEFINEs TITLE and friends at top level (the era's recipe for compiling
the assembler with itself), and the compiler's <TITLE ...> instructions kept
resolving to the redefinition, whose .NAMED is INITIAL's.  (1) Our compiler
image's top-level .OBLIST ended 13 deep at ISYMANA -- an FLOAD that errors
out of a file leaves that file's <PACKAGE> binding in place, on MDL 55 as
here (measured: a BLOCK-leaking file and an ERROR-inside-FLOAD file both go
4 -> 3 there and here), and the SYMANA/CODGEN re-FLOADs pile on top; the
era's image is at (INITIAL ROOT PP EDIT), length 4, and era_compiler.load
now ends there.  (2) pymdl's REMOVE left the removed atom findable by a
bare READ (INITIAL and ROOT share one cell namespace), where the era makes a
NEW atom (subrs/oblist._retag_removed, test_remove_makes_new_atom).  Give
these two SECONDS=600 or more; the default budget is for the other 1,800.

The way there, in order: DSKDATE (era_compiler assigned a SUBR the era never
had), spcgen (the 1977 SPEC-GEN), comsub (one word per VECTOR element) with
the GET-SUB-DATA and RCHK exports, the mapgen slot guard, then the nine files
below.  The first full runs, before any of it: mdllib 304/447, mudbug
290/472, with 128 and 168 functions in files that did not FLOAD.

THE FILES THAT DID NOT FLOAD, taken one cause at a time (2026-09-09):

    dfl, subrfy, unassm   wanted files by ITS name -- dfl.cruft, subrad.nbin,
                          ophack.gbin, mudref.nbin under btb, mudhak source
                          under muddle and clr, newvecs as BTB;NEW VECS, the
                          two ops tables at the top -- all staged now; and
                          subrad.nbin MCALLs UNASSIGN, which the pdp10 bridge
                          did not serve (pdp10._MCALL_SUBRS, UNASSI)
    mend                  %<FIXUP!-RSUBRS ...> literals: the era image has
                          RSUBRS' FIXUP (an RSUBR there); its source is the
                          tape's MUDDLE;FIXUP, preloaded by _tree_env
    unassm                calls SQUOZE bare; the era has it on INITIAL, ours
                          sat on OP -- supplied by _tree_env
    edit                  <RENTRY ... | ...>: our image read | as a MUDREF,
                          the era's as an ATOM.  era_compiler.load kept the `
                          and | read hacks after loading; pcomp.load's
                          DUMP-COMP GUNASSIGNs READ-TABLE before it saves.
                          Fixed there, not here.
    unlink                <ENTRY PURE?> against pymdl's native on ROOT: the
                          _ERA_UNASSIGNED_NATIVES class, withheld
    newlf                 reads ,ITS, which it sets ITSELF from ,MUDDLE --
                          except when COMPILE is on ROOT, a compiler image,
                          where it expects the batch environment to have.
                          _tree_env applies its own rule.  29/29.
    rdb, nlib             end in <TITLE ...> ASSEMBLY sections (ADR,
                          SYM-TO-DDT; DB-BUF-INIT, ATOM=?, HASH-NAME,
                          CRDATE): never FLOADed on the era, they went
                          through CODING's FILE-ASSEMBLE, which EVALs the
                          MDL statements and assembles the rest.  A
                          top-level <TITLE> under FLOAD dies UNBOUND-VARIABLE
                          NAMED there too (measured).  _load_tree_file sends
                          a file with a top-level <TITLE through CODING's
                          FILE-ASSEMBLE (the ROOT name is pymdl's stub).
                          rdb 5/5.  nlib's assembly reports two labels pymdl
                          already provides (IHASH, ICR) and one interpreter
                          symbol we lack (GTFDB); the MDL definitions load.

Every one of the nine loads now.  And newlf's GET-FILE was the last of the
STORAGE-TYPES-DIFFER class: it calls MAKE-STRING!-LIB, which pymdl's
mudbug.py wires to the native IMAKST -- on the era an RSUBR assembled from
nlib's own <TITLE> section.  mudbug.py presents every such substituted
entry AS an RSUBR now (the native in the code slot), so the compiler takes
the external-call path the era took.

The first two things it found were not the harness's: mdllib's DATE and
friends died STORAGE-TYPES-DIFFER because the compiler image assigned a
DSKDATE the era never had (era_compiler.load, fixed -- MDL 55 compiles the
call as an external MCALL, era_oracle DT1), and CUP+ would not compile because
spcgen.mud was the 1977 SPEC-GEN, not the 55-era tape's (compil/CHANGES.md).

THE MODEL MATTERS MORE THAN THE HARNESS, and getting it wrong is worth 44
points.  FILE-COMPILE reads an input file, compiles the FUNCTIONs it collects,
and WRITES THEM OUT (MDL-environment manual 5.1.1).  It does not install the
results into the compiler doing the work.  A harness that leaves each new
RSUBR SETGed is swapping the running compiler's own analysis routines out from
under it mid-job, and that is fatal rather than subtle: compiling symana's ANA
-- SUCCESSFULLY -- breaks nearly every function compiled after it in that
image.  Measured both ways on the same tree:

    403/892 = 45.2%   leaving each RSUBR installed
    776/892 = 87.0%   putting the interpreted FUNCTION back after each compile

RE-MEASURED 2026-09-08, all 56 modules, SECONDS=300, in a fresh image per
file: 890/894 = 99.6%, and the four that did not are the harness, not the
compiler -- three names that are not loaded as a FUNCTION and one 300-second
timeout (wofch), so on DEFECTS it is 890/890.  Identical module for module on
the tree before that day's two codegen fixes (bitsgen's ZERQ, codgen's FUDGE
marking), which is as it should be: those change the WORDS, not whether a
function compiles, and the instrument for words is era_tape_diff.py.

So each compile here is followed by restoring the FUNCTION, and the image is
fresh per FILE, which is the era's own unit of work.

*** PRE-ALLOC-VAR IS FIXED. ***  The last named failure of this arc.  The
repair is the complement of SMASH-ITEM-INTO-DATUM, staged into
MERGE-SINGLE-RETURN's ELSE arm (era_compiler.stage(), the RET-TMP-AC
precedent): that arm ADDS the symbol to the residues of the ACs its new datum
names, and never REMOVES it from the ACs the datum does NOT name.

  <MAPF <> <FUNCTION (ACX)
              <COND (<AND <N==? .ACX <DATTYP <CINACS-SLOT .CP>>>
                          <N==? .ACX <DATVAL <CINACS-SLOT .CP>>>>
                     <FLUSH-RESIDUE .ACX .SYMT>)>>
        ,ALLACS>

Flushing only the CURRENT .AC is NOT enough, and was tried first: the stale AC
is never revisited, so the orphan survives.

AND IT IS THE ERA'S BEHAVIOUR, not an invention.  Five functions now compile
to MDL 55's OWN WORD COUNT, exactly, each answering what the interpreter
answers:

                                        MDL 55   ours
    <SET S (!.S)> COND{MAPF} ... LIST      43      43
      ...with <LIST [REST FIX]>            36      36
      ...with ANY (never failed)           62      62
      ...with no DECL (never failed)       62      62
      ...with DECL on F only               50      50
    W5                                     42      42
    ZV3                                    58      58

-- and PRE-ALLOC-VAR itself compiles, 97 words.  Matching the era's count on
a function we could not compile at all an hour earlier is the evidence; the
argument is only how it was found.  tests/test_compiled_loop_stores.py pins
D0 and ZV3 by answer AND by era word count.

*** AND THE CLAUSE IS OURS, NOT THE ARCHIVE'S. ***  Measured, because the
distinction matters more than the fix: ALL ELEVEN archived MERGE-SINGLE-RETURNs
carry the identical three-form ELSE arm, ours included, with no flush in it.
So this repair is an INVENTION.  Contrast the STORE-SAVED-ACS repair, which is
a RESTORATION -- 10 of the 11 tapes have <PUT .PTR ,CSTORED-SLOT T> and only
our xcompi lineage omits it.  Two repairs of quite different standing, and
they should not be quoted as if they were the same kind of thing.

Matching MDL 55's word count on five functions is strong evidence the clause
produces era-correct OUTPUT.  It is NOT evidence that MIT's compiler contained
it.  THE LIVE RISK is that it masks a defect upstream: that the symbol should
never have been under two ACs here, or that our first encounter should have
taken ARM 1 where it takes ELSE.  Either would make this a correct-looking
patch over a wrong state.  Our MERGE-SINGLE-RETURN is not an outlier, so the
source is not where the two builds differ -- which is precisely why the
upstream question is still open, and why anyone who finds a way to instrument
the era's own compiler should spend it here first.

PRE-ALLOC-VAR, RE-MINIMISED AFTER THE W5 REPAIR, and every condition of it
is now necessary rather than incidental.  W5 compiles since the repair, so
the old five-line ZV3 was no longer minimal.  Bisecting the gap from W5 up:

  <DEFINE Q0 (F S) #DECL ((F S) LIST)
    <SET S (!.S)>
    <COND (T <MAPF <> <FUNCTION (X) <SET S (.X !.S)>> .F> .S)>>

  MDL 55        COMPILES, 43 words, <Q0 (1 2 3) (9)> -> (3 2 1 9)
  ours          TOO-FEW-ARGUMENTS-SUPPLIED

FIVE NECESSARY CONDITIONS, each with a COMPILING counterexample, so none of
them is decoration:

  1  a SELF-SPLICING <SET S (!.S)> first    <SET S (1 !.S)> compiles (N3),
                                            <SET S .F> compiles (N4),
                                            <SET S <REST .S>> compiles (P6)
  2  a COND around the loop                 PROG compiles (Q2), AND compiles
                                            (Q6), no wrapper compiles (P1)
  3  the loop is a MAPF                     REPEAT compiles (Q3)
  4  its FUNCTION SETs the SAME variable    a non-setting MAPF compiles (Q1)
  5  the COND arm CONTINUES after the loop  dropping the trailing .S compiles
                                            (Q5); no loop at all compiles (Q4)

  6  S DECLed to a SPECIFIC type              no #DECL compiles, #DECL on F
                                              alone compiles, ((F S) ANY)
                                              compiles; ((F S) LIST) and
                                              ((F S) <LIST [REST FIX]>) fail

And the "OPTIONAL" and the second COND arm that ZV3 carried are BOTH
irrelevant -- V3 and V4 compile.  Condition 5 is the informative one: the
arm's value has to be produced AFTER the loop, so the variable must be live
across the loop exit and into the merge, which is exactly the
MERGE-SINGLE-RETURN / SAVE-STATE region every earlier round landed in.

CONDITION 6 CONFIRMS THE MECHANISM FROM THE OUTSIDE, and it was found after
the trace rather than before, so it is a prediction that held.  A specific
DECL is what gives S a STATIC type; ANY or no DECL leaves the type in an AC.
And a static type is precisely what lets the datum collapse from (AC1 , AC2)
to (LIST , AC2) -- the collapse that strands AC1.  With ((F S) ANY) the type
half stays an AC, both residue entries keep matching the datum, and the whole
sequence is harmless.  So the fault needs a variable whose type the compiler
knows statically but whose value arrives in the two-AC pair a call returns.

AND INSTRUMENTED ON Q0, THE ORPHAN IS MADE BY ONE WRITE.  Logging every
SMASH-INACS, every PUT of ,INACS and every PUT of ,ACRESIDUE with the live
MDL frame stack, the whole history of S is eleven events and the fatal one is:

  PUT ,INACS S  was (AC1 , AC2) ACs[1,2]  ->  (LIST , AC2)  ACs[1,2]
       MERGE-SINGLE-RETURN > PROG > MAPF > REPEAT > COND > SMASH-INACS > PUT

then, later:

  SMASH-INACS S was (LIST , AC2) ACs[1,2] -> <>  ACs[1,2]   from LVAL-GEN
  PUT ACRESIDUE AC2 <- []                                    from LVAL-GEN
  ...leaving S in AC1's residue with INACS <> -- SAVE-STATE's corpse.

LVAL-GEN is INNOCENT, and the earlier round that said so (d24fc3a) was right.
Its death clause flushes BOTH halves --

    <AND .TAC <ACRESIDUE .TAC> <PUT .TAC ,ACRESIDUE <RES-FLS ... .SYM>>>
    <AND .VAC <ACRESIDUE .VAC> <PUT .VAC ,ACRESIDUE <RES-FLS ... .SYM>>>

-- but TAC is only SET when the datum's type half IS an AC, and by then it is
the static type LIST.  It flushes what it is told about.

MERGE-SINGLE-RETURN WALKS ,ALLACS, so it meets one SYMTAB ONCE PER AC IT
OCCUPIES, and its three arms are:

  arm 1   <SPEC-STOREV ...> <FLUSH-RESIDUE .AC .SYMT> <SET MS (.SYMT !.MS)>
  arm 2   (<MEMQ .SYMT .MS> <FLUSH-RESIDUE .AC .SYMT>)
  ELSE    <PUT .SYMT ,STORED ...> <SMASH-INACS ...> <SMASH-ITEM-INTO-DATUM ...>

Arm 2 exists FOR EXACTLY THIS CASE -- a symbol met under a second AC, flushed
from it.  But .MS is only ever extended by ARM 1.  The AC1 encounter fails arm
1's guard (arm 1 wants <==? .AC <DATVAL <CINACS-SLOT .CP>>>, and for the AC1
pass the datum's VALUE half is AC2), so it takes the ELSE arm, which adds
nothing to .MS.  The later encounter then overwrites INACS with a datum whose
type half is static, and no arm ever flushes AC1.

WHAT IS SHOWN AND WHAT IS NOT.  Shown: the write, its caller chain, the arm
that made it, and that .MS is unreachable from the ELSE arm.  NOT shown: that
the era takes the same arms -- its compiler cannot be instrumented, so whether
MDL 55 avoids this by never having S under two ACs here, or by having the AC1
entry satisfy arm 1, is not measured.  Two instrument notes: NODE-NAME is an
OFFSET and wrapping it as a SUBR silently logs nothing, and SMASH-INACS is NOT
the only writer of the slot -- allr, cargen and mapgen <PUT ... ,INACS>
directly, which is why a SMASH-INACS-only trace showed a datum changing with
no event to explain it.

THE SHARPEST REPRODUCER THIS ARC HAS FOUND, and it is not PRE-ALLOC-VAR.

Asked whether the fbin compiler compiles PRE-ALLOC-VAR -- which would make the
fault ours rather than the source's -- the answer is NO, and the way it fails
is worth more than the question.  Under EC_RAW (MIT's 35 ncompi binaries, all
present, executed on pdp10.py) ZV3 does not raise, but the RSUBR it produces
answers (#LOSE *000000000000*).  "It compiled" was never the test; running it
is.  The pattern across the W battery is exact:

    W2  MAPF, no SET                     EC_RAW ok
    W3  MAPF, SET of an INNER variable   EC_RAW ok
    W1  SET, no loop                     EC_RAW #LOSE
    W4  REPEAT + free SET                EC_RAW #LOSE
    W5  MAPF + free SET                  EC_RAW #LOSE
    ZV3 MAPF + free SET + OPTIONAL       EC_RAW #LOSE

-- every shape that must STORE a free variable to a stack slot, and only
those.  And W1 is <PROG () <SET A (1 !.A)> .A>, the simplest one there is.
Disassembled against the era's own 19 words, EC_RAW's 16 are not a subtle
miscompilation: THE BODY IS MISSING.

      era                          EC_RAW
  7   MOVE  5,0(13)   load A       MOVE  2,7(16)
  8   MOVE  3,-32767               SUB   13,11(15)   unwind
  9   MOVEI 4,1       the FIX 1    MOVE  1,-32757
  10  PUSHJ 17,-16209 build the    JRST  0,-6374     return
                      list

There is no PUSHJ anywhere in it, so nothing could have built (1 !.A); it
returns whatever 7(16) held.  MIT's compiler did not generate a bodyless
function -- ours ran MIT's compiler and got one.  So this IS an engine
defect, in nineteen words, on the simplest input the arc has, with a
known-correct reference.

AND NARROWED, THE SHAPE IS NOT WHAT IT LOOKED LIKE.  It is not the SET, not
the PROG and not the splice -- vary one feature at a time under EC_RAW and
judge by ANSWER:

    <SET A 5> .A                      FIX      ok
    <PROG () <SET A 5> .A>            FIX      ok
    <SET A (1 !.A)> .A                LIST     #LOSE
    <SET A (1)> .A                    LIST     #LOSE   (a CONSTANT list)
    (1 !.A)                           LIST     #LOSE   (no SET at all)

and widened, SUBR calls are all fine -- CONS, LENGTH, REST, STRING, arithmetic
all answer correctly.  What fails is BUILDING A STRUCTURE LITERAL:

    <DEFINE T1 () (1)>    12 words   -> (#LOSE *000000000000*)
    <DEFINE T2 () [1]>    16 words   -> [#WORD *000000000001*]

T2 is the tell: the structure is built and the VALUE survives, but the
element's TYPE WORD does not.

TWELVE WORDS, READ IN FULL.  Source mode builds the list at run time and is
right; EC_RAW loads a precomputed constant, which is a legitimate
optimisation for a constant list, and the reference dangles:

      source (15 words)              EC_RAW (12 words)
  5   MOVE  3,-32767                 MOVE  2,7(16)     <-- offset 7
  6   MOVEI 4,1      the FIX 1       MOVE  1,-32757
  7   MOVEI 5,0                      JRST  0,-6374     return
  8   PUSHJ 17,-16209  build it
  9   MOVE  1,-32757
  10  JRST  0,-6374    return

    source RSUBR vector: [CODE T1!-ISYMANA DECL]           3 elements
    EC_RAW RSUBR vector: [CODE T1 DECL LIST]               4 elements

The code asks for offset 7 of a vector with four slots.  The constant it
wants was never collected into the RSUBR, so the load reads whatever is
there -- type LOSE, value 0 -- which is exactly the answer.  So the defect
is not in code GENERATION at all: it is that the constant/reference table the
compiled compiler builds is not making it into the assembled RSUBR on our
side.  A 12-word reproducer, <DEFINE T1 () (1)>, and the smallest thing this
arc has ever had to explain.

AND THE ERA SETTLES WHAT THE RIGHT ANSWER IS.  Asked to compile the same
twelve-word function, MDL 55 does not constant-fold at all:

    <COMPILE T1>   15 words, Peephole 0% 14/14
    <LENGTH ,T1>   3
    <REST ,T1>     [T1 #DECL ("VALUE" <LIST FIX>)]
    <T1>           (1)

a THREE-element vector and the list built at run time -- which is exactly
what our SOURCE build does (15 words, [CODE T1!-ISYMANA DECL], answers (1)).
(The count here read "14 words" until 2026-09-07, taken off the PEEPHOLE line.
It is not the word count: peephole reports INSTRUCTIONS, and a vector carries
constants after them -- ZQ is 14/14 and 16 words, MP1 is 48/48 and 54.  The
batch oracle compiles this exact definition as case ST1 and MDL 55 gives 15,
which our default build matches BYTE FOR BYTE.)
So the constant reference EC_RAW emits is not era behaviour, and its vector
is self-inconsistent: the code reads reference slot 3 and slot 3 holds the
atom LIST.  Our default configuration is RIGHT here; only EC_RAW is wrong.

TWO CONSEQUENCES, and the second one matters more than the bug.

  It is not a defect in the compiler we actually run.  EC_RAW is a diagnostic
  configuration; the 885/894 bar is default mode, which matches the era on
  this function exactly.  So this is a real engine bug with a 12-word
  reproducer and a known-correct reference, but it is not on the critical
  path.

  IT DISQUALIFIES EC_RAW AS AN ORACLE FOR PRE-ALLOC-VAR.  ZV3 is full of
  constructed lists -- (!.SLOTS) and (.X !.SLOTS) -- so its #LOSE under
  EC_RAW is fully explained by THIS bug and says nothing whatever about
  PRE-ALLOC-VAR.  The configuration cannot arbitrate the question it was
  reached for.  (It also predates today's work: identical at aed0c4f, before
  the SAT fix touched the type-code lookups.)

*** THE BRIDGE IS EXONERATED (2026-09-07).  IT IS EMULATED COMPILER LOGIC. ***
The obvious suspect was our unmarshaller inventing the atom -- a LIST type
word read as a type NAME would give exactly this.  Measured instead, by
spying on pdp10._unmarshal across the whole compile of T1:

    34 calls returned the atom LIST, and every one arrived with
    typeword 000047000000 -- TYPE CODE 39, which is ATOM

So MIT's compiled code really did store an ATOM there; the bridge handed back
what the heap held.  The reference to LIST is even LEGITIMATE on its face --
building a list at run time needs the LIST subr in the reference vector.  What
is missing is the CALL: source mode sets up three argument registers and does
PUSHJ P,-37521, and raw mode emits a bare MOVE B,7(R) and returns, so the
reference is READ as if it were the answer.  Three words of the fifteen are
simply not emitted.

That relocates the bug from a 40-line Python bridge to MIT's own machine code
mis-executing on our emulator, which is a far harder target and needs
bisection to localise.

AND THE BISECTION INSTRUMENT IS ITSELF BROKEN, which is the finding that
actually matters.  EC_RAW_EXCEPT exists to hold named modules back as MDL
source inside an otherwise all-binary build -- exactly the tool for this --
and it does not work:

    EC_RAW_EXCEPT=comcod    LVAL of unbound atom: IND!-ICOMCOD
    EC_RAW_EXCEPT=strgen    LVAL of unbound atom: IND!-ISTRGEN
    EC_RAW_EXCEPT=codgen    LVAL of unbound atom: IND!-ICODGEN
    EC_RAW_EXCEPT=cargen    LVAL of unbound atom: VERBOSE
    EC_RAW_EXCEPT=cup       unassigned atom: ZTMPLST
    EC_RAW_EXCEPT=assem     no effect at all -- still 35 fbins wrapped,
                            so the name does not match what stage_fbins keys on

The cause is one line: raw mode sets `order = []` and never <USE>s anything
(era_compiler.load), so a held-back module's PACKAGE is never linked and its
<USE>s do not resolve -- its internal names intern fresh on its own oblist and
read unbound.

THE SAME GAP BLOCKS THE CEILING MEASUREMENT.  era_tape_diff --raw wants MIT's
compiler compiling MIT's source, and a module staged as a binary has no
FUNCTIONs to compile, so it too must be held back -- and hits the identical
wall ("not in image" for all 23 of peeph's functions).

So ONE defect in era_compiler.load -- raw mode cannot link a source module --
blocks BOTH the ceiling (is the tape diff worth pursuing at all?) and the
bisection (where is the constant-structure bug?).  That makes it the highest-
value single fix available, and it is a change to the load path, not a flag.

NOT SHOWN, and worth not assuming: that fixing it fixes PRE-ALLOC-VAR.  This
is the RAW path; PRE-ALLOC-VAR is the SOURCE path.  They are related only by
the region they fail in.

WHAT THE TWO PATHS SHARE, and it is the obvious place to look next: MIT's
assem.fbin.  It is staged in BOTH configurations (12550 bytes in the default
root too), so the assembler is machine code on our emulator either way, and
the STORE:VAR / KILL:STORE tokens the compiler emits are turned into MOVEMs
by it.  Source mode's defects are a DUPLICATED store (W5, since fixed) and
PRE-ALLOC-VAR; raw mode's is a DROPPED body on the same shapes.  Both live in
the store path, and the store path crosses the same assembler.  Not shown --
that they are one bug.

ONE THING THE FBIN ROUTE DOES SETTLE, though: PRE-ALLOC-VAR is not a source
revision.  Its body is BYTE-IDENTICAL in our cup.mud and in all four archived
cups (100159, 2100099, 9002216, 9004499) -- a single variant across the whole
corpus.  And a per-module bisection is not available: EC_RAW_EXCEPT=newrep
(hold one module back as source inside a binary build) dies "LVAL of unbound
atom: VERBOSE", EC_RAW_EXCEPT=cacs dies on IND!-ICACS, so the two staging
arrangements cannot be mixed a module at a time.

WHAT ACTUALLY MATCHES, asked plainly and answered by measurement (2026-09-07),
because "the compiler agrees" has been said loosely in this file and there are
three different claims hiding in it.

  INTERNAL.  The pycomp-compiled compiler against the INTERPRETED one, full
  words: identical on six functions.  That is two executions of the same logic
  agreeing.  It says nothing whatever about the era.

  AGAINST THE ERA ORACLE -- ecomp.55save, a tape file, byte-identical on both
  MDL 55 tapes, run on apsim.  Word for word, not word COUNT:

      W1 19   W2 32   W3 43   W4 24   W5 42   D0 43     IDENTICAL
      ZV3 58                                            IDENTICAL

  ZV3 was quoted in this file as "58 words, matching" -- that was COUNT-level,
  and when it was checked word for word on 2026-09-07 words 10 and 11 differed
  by 0o400000000000, the OPTIONAL divergence charted above (ZT, ZV4 and ZV3,
  the three shapes with an "OPTIONAL" argument).  CLOSED the same day: the bit
  is the opcode SETZ, which codgen's ARGS-TO-ACS writes on the optional entry
  vector in ten of the twelve archived revisions and not in ours.  Restored in
  codgen.mud; ZV3 is now identical word for word, and so are ZN, ZOT, ZO and
  ZO2.  See CLOSED, below, and compil/CHANGES.md.

  AGAINST THE TAPE FBINS -- NEVER DONE.  *** AND THE REASON THIS FILE USED TO
  GIVE FOR THAT WAS WRONG, corrected 2026-09-07. ***  It said the words "do
  not resolve in a bare image".  They resolve fine.  An FBIN keeps no code:
  its RSUBR's first slot is %<PCODE "2PEEPH" 0> and each RSUBR-ENTRY carries
  its own offset (PEEP 0, INSTYPE 2332, NFIND-LAB 2484, ...), all pointing
  into a pure-code block that lives in MUDSAV;SAV FILE.  That file SURVIVED --
  9006255/mudsav/sav.file, 1,949,690 words, 353 blocks -- and pymdl already
  reads it (subrs/nlibdb.py s_sav_block, pdp10.py _pure_block).  It is how
  EC_RAW runs 35 era fbins at all.  Every block the 9006255 fbins name is
  present, checked one by one: CODGEN, 3CACS, COMCOD, 2PEEPH, 2CHKDC,
  1CARGE, 11MAPG, 1NEWRE.

  So MIT's own compiled words are READABLE, and they are recognisably the
  same code we emit -- 2PEEPH+2332 opens PUSH TP,0(AB) / PUSH TP,1(AB) and
  reaches JRST 703120, the identical words our compiler puts in ZO.

  THE REAL OBSTACLES ARE TWO, and neither is "cannot read it":

    THE GLUE.  A pure block is a whole PACKAGE, GROUP-GLUEd (ch6): 2PEEPH is
    5120 words holding 71 entries.  Our compiler emits ONE code vector per
    FUNCTION.  M points at the block base there and at the function base
    here, so every M-relative field differs BY CONSTRUCTION -- the era's
    INSTYPE calls PUSHJ P,4440(M) and loads constants from 4650(M), where a
    per-function compile of the same source goes through its own reference
    vector.  A naive byte diff would report a difference on nearly every
    word and mean nothing by it.

    THE PROVENANCE CONFOUND, which is the one that actually matters.  We do
    not know which source revision built any tape fbin.  This project has now
    twice found our compil tree to be the archive's OUTLIER on the exact line
    that produced a byte difference (newrep's CSTORED-SLOT, codgen's SETZ).
    So a mismatch against an fbin cannot separate "our engine is wrong" from
    "that binary was built from a different revision", which is the only
    question worth asking.  ecomp-on-apsim does separate them: it compiles
    OUR source with THEIR compiler, holding the source fixed.

  WHAT THE FBINS *COULD* SETTLE, and nothing else can: SOURCE PROVENANCE.
  Compile a module's source with ecomp on apsim, glue it, and diff against
  the tape block -- a match would prove our source IS the source that built
  that binary, per module.  pymdl has the glue path already (the pure-mapping
  library: glue -> PDUMP -> demon -> SAV-BLOCK, round-trip tested).  That is
  a real and tractable piece of work; it is just not the engine test this
  section is about.

So the standing claim is: our compiler reproduces a REAL era compiler's output
word for word on the SEVEN functions above, with no known divergence left --
and separately agrees with the EC_RAW battery on its four OPTIONAL
minimisation shapes (ZN 16, ZOT 13, ZO 29, ZO2 29).  Two different oracles,
kept apart on purpose, because ecomp-on-apsim and MIT's fbins-on-our-emulator
are not the same witness.

That is seven functions, not the 891 the coverage number counts, and coverage
is not agreement -- the whole DOREG episode was a function that compiled fine
and computed the wrong thing.  THE HONEST NEXT MOVE is to widen the sample,
not to quote it more confidently: seven shapes hand-picked because they were
interesting is a biased sample, and BOTH source defects found so far were
invisible until something new was measured.

A REGRESSION THAT SAT HERE UNSEEN FOR A DAY, and how it was found, because
the shape will recur.  The OP-fork binding added in 97cd3f1 bound whatever it
found on an OP!- fork -- exactly three atoms, GETYP twice and INTGO once --
and INTGO's binding cost chkdcl 35 of its 54 functions to NON-APPLICABLE-TYPE.
codgen emits INTGO QUOTED, as a pseudo-op form for the assembler
(codgen.mud:952 <EMIT '<INTGO!-OP>>), so binding the atom to CODING's INTGO
FUNCTION makes that form APPLICABLE and the assembler takes the wrong branch.
It does not fail where it is bound; it fails in unrelated compiles.

  neither bound   53/54      GETYP only  53/54, TIME-STR1 still runs
  INTGO only      18/54      both        18/54

Found by A/B-ing ONE MODULE across exported commits (git archive into a
scratch tree, `python tools/era_selfhost.py chkdcl`, ~12 minutes each) and
bisecting: good at db2120b, bad at 97cd3f1.  Two lessons.  The bar is
expensive enough that nobody re-ran it, and the 14-sample gate does not reach
chkdcl -- so a 35-function loss was invisible to everything that runs
routinely.  And a post-hoc probe is NOT a substitute: unbinding the three
atoms after load() returns does not restore the failures, so the A/B has to
be done at load time, on a separate tree.

WHAT THE NUMBER HAS BEEN, so a change can be judged against it:

    2026-09-03   776/892 = 87.0%
    2026-09-04   795/892 = 89.1%   after CSPNAM, the GLOC cell, the 9006255
                                   load order, sound heap reclamation, and
                                   the SUBR_LABELS fix (which took
                                   STORAGE-TYPES-DIFFER from 17 to 1)
    2026-09-04   852/892 = 95.5%   after the GVAL-ANA staged repair (47 of
                                   the 61 declines), CHTYPE of a SUBR to a
                                   word type, and MCALL resolution by era
                                   assembly label
    2026-09-05   862/892 = 96.6%   after the machine-RETURN handler, the
                                   depth-0 guard fix (the era's aborts now
                                   land instead of raising), and the
                                   RET-TMP-AC staged repair (all ten
                                   D!-ICACS)
    2026-09-06   885/894 = 99.0%   after the PRE-ALLOC-VAR repair.  Same
                 DEFECTS ONLY      headline as the run before it, and a
                 885/885 = 100%    different thing underneath: the
                                   TOO-FEW-ARGUMENTS-SUPPLIED bucket is GONE.
                                   NOT ONE FUNCTION IN THE COMPILER FAILS TO
                                   COMPILE.  What is left is 6 timeouts at the
                                   150s budget and the 3 stand-ins that are not
                                   era source (atosq, popwr2, wofch), so every
                                   loss is a property of the harness or of our
                                   own files, none of the compiler.

                                   Per module: cacs 53/55, chkdcl 53/54,
                                   mapgen 29/30, newrep 36/37, peeph 22/23 --
                                   all timeouts.  pass1 75/75, symana 91/91,
                                   codgen 77/77, comcod 93/93, strgen 50/50,
                                   cargen 44/44, varana 20/20.

                                   The timeout count went 5 -> 6 across the
                                   two runs.  That is budget noise, not a
                                   regression: these are 150-second cutoffs on
                                   functions measured at 178s to 361s, so
                                   which ones land over the line moves with
                                   machine load.  Reading it as a defect would
                                   be reading the clock.

    2026-09-06   885/894 = 99.0%   after the OP-fork INTGO fix (chkdcl alone
                                   18/54 -> 53/54) and the STORE-SAVED-ACS
                                   staged repair.  Every large module clean:
                                   pass1 75/75, symana 91/91, codgen 77/77,
                                   comcod 93/93, strgen 50/50, cargen 44/44.

                                   AND THE NINE LOSSES ARE ONE DEFECT.
                                   5 timeouts, 3 "not loaded as a FUNCTION",
                                   1 TOO-FEW-ARGUMENTS-SUPPLIED.  The
                                   timeouts are the $SECONDS budget, not a
                                   failure to compile -- at 1200s all four
                                   named ones compile (SGETREG 178s/221
                                   words, GET1REG 185s/30, GET-ELE-TYPE
                                   273s/1589, HMAPFR 361s/2507), every one
                                   just over the 150s default.  The three
                                   non-FUNCTIONs are atosq, popwr2 and wofch,
                                   the stand-ins we wrote for binaries the
                                   tapes carry only as PCODE -- not era
                                   source, so not a verdict on the compiler.
                                   What is left is PRE-ALLOC-VAR, alone:
                                   DEFECTS ONLY 885/886 = 99.9%.  The bar
                                   now prints that second line itself.

    2026-09-05   (bar not re-run)  eight of the twelve NAMED failures closed
                                   by engine fixes, measured one at a time
                                   rather than by a sweep: HACK-NAME made an
                                   RSUBR as the era had it (SUBR-NAME), bare
                                   PROG/REPEAT variables bound UNASSIGNED per
                                   ch10.1 (FIND-COMMON), TYPE answering the
                                   registered NEWTYPE atom (SAVE-STATE,
                                   COND-GEN, BOOL-GEN), ATOSQ answering by
                                   assembly label (symana source-mode 88/91
                                   -> 91/91), and HMAPFR, which had been
                                   FRETOP, now compiling outright.  The TOTAL
                                   is deliberately not quoted: re-running it
                                   costs hours and every closure above is a
                                   named function measured directly.

THE MEASUREMENT IS EXPENSIVE AND THAT IS A DESIGN CHOICE, not an accident.
A fresh image per FILE is what makes the number honest (see the model note
above), and it is ~80 minutes of pure reloading across 50 modules before any
function is compiled.  Compiling one function runs the era's whole pipeline
-- pass1, symana, codgen, the assembler -- as INTERPRETED MDL on a Python
interpreter, so a few functions legitimately take minutes (HMAPFR: 330s).
Measured 2026-09-05, twelve named functions in ONE image took 9 minutes, of
which the load was 6 seconds: the cost is the compiles, not the staging.  For
a question about specific functions, compile them in ONE image and restore
each afterwards -- that is minutes, not hours.  Reserve the full sweep for
when the total itself is the deliverable.

PROFILED, because "the machine is 10,000x a KL10, something must be wrong"
is a reasonable suspicion and deserved an answer rather than a shrug.
cProfile over one SAVE-STATE compile (15s real, 36s under the profiler --
the profiler itself is 2.4x, so read the proportions, not the seconds):

    1.4M   MDL evaluations for that ONE function
    80.5M  Python calls        -- ~57 Python calls per MDL evaluation
    9.1s   _ConsList.items     25% of profiled time
    7.9s   _ConsList._flat     22%  (items' own callee)
    2.0s   argcheck            5.5%, every SUBR call
    11.5M  dict.get, 13.2M len, 5.3M getattr

THERE IS NO SINGLE DUMB THING.  The top entry is already cached and the
cache is healthy: 1.50M _flat calls, 67.5% hit, and the 32.5% misses walk
2.7 nodes on average -- they are COLD (fresh short lists), not invalidated.
The global _CONS_GEN, which a relink-PUTREST bumps and which would dump every
list's cache at once, fired 1,824 times in the whole compile.  So the cost is
call VOLUME in a faithful tree-walking interpreter, not a pathology: ~10us
per MDL evaluation, spread across frame push, binding ledger and DECL paths.

The one contained win available is memoizing `items`, which allocates a fresh
list on all 1.46M accesses.  It is NOT free to take: `set` writes straight
into the store with no generation bump, so a memo would go stale on <PUT>.
Doing it means adding a value-generation alongside _CONS_GEN and bumping it
on every mutation path (including the emulator's _mut_hook/_TRACK_STORES),
and then proving it with the full suite.  Worth ~25% if it works.  Costed
here so the next person can decide with numbers instead of a hunch.

At 96.6% the remainder is: 12 with nothing to compile (not in image / not a
FUNCTION -- bophac and prntyp are never FLOADed by this build), 5 timeouts
that are BUDGET artifacts (SECONDS=900 completes cacs's two, slow interpreted
compiles, not spins), 7 era-style declines (4 ARG TO TYPE?, 3 BAD AUX/OPT
INIT -- the latter measured era-genuine), and 6 singletons.  Against what
the compiler was actually asked and given time for, it is ~867/880 = 98.5%.

Of the 40 that remain, 12 are not failures at all -- 6 "not in image" and 6
"not loaded as a FUNCTION", where there was nothing to compile -- so against
what the compiler was actually asked, it is 852/880 = 96.8%.  Of the rest, the
ten D!-ICACS are the RET-TMP-AC "OPTIONAL" described below.

    THE "BAD AUX/OPT INIT" TRIO WAS CALLED ERA-GENUINE HERE AND WAS OURS.
    This paragraph used to read "measured ERA-GENUINE (a typed-literal AUX
    init compiles; adding its DECL makes both compilers decline)".  The
    measurement was real and the conclusion was wrong: BOTH compilers
    declined because pymdl's TYPE minted a FRESH BARE ATOM for a NEWTYPE
    instead of answering the atom the type was registered under, so
    chkdcl's DTMATCH -- which opens <=? .PAT1 .PAT2>, identity for ATOMs --
    failed SAVED-STATE against ITSELF.  Fixed in s_type; cacs SAVE-STATE
    and codgen COND-GEN and BOOL-GEN all compile.  The trap is worth naming
    because it is the one an exclusion list is built to fall into: a
    difference reproduced in two places looks like the era's own until you
    find the substrate both share.  "Both compilers agree" is not evidence
    of era-genuineness when both run on pymdl.

A failure here is NOT automatically ours: the compiler declining and saying so
is the largest bucket, and at least one such decline is a bug in the module
REVISION this stages rather than in pymdl (see era_refusals.py's GDECLNTH).
Read the buckets, not just the total.

THE "NOTHING TO COMPILE" ROWS, audited one at a time rather than excluded as
a class -- an exclusion list is only as honest as the instrument that fills
it, and this instrument was inventing members (see _defined_names/_atom_of):

  3   nprint NPRINT, pass1 PASS1, confor M*      instrument fault, fixed;
      the FUNCTION was shadowed by a PACKAGE registry LIST or an OPCODE
  3   cacs AC+1OK?, comsub BLTAC+NUM/+DAT        instrument fault, fixed;
      the name pattern lacked `+` and truncated them
  2   cdrive COMPILE, COMPILE-GROUP              never extracted at all --
      <DEFINE <ENTRY NAME> ...>; both compile
  3   prntyp SYMTAB-PRINT/AC-PRINT/DATUM-PRINT   our LOAD omission, fixed:
      the era FLOADs PRNTYP (9006255/ncompi/pcomp.load:239) and we did not
  2   popwr2 POPWR2, wofch WOFCH                 SHADOWED, not absent: the
      staged era BINARY holds the name, so COMPILE sees an RSUBR.  Their
      source compiles when defined under another name (measured, both
      RSUBR), and the era shipped popwr2.fbin and wofch.fbin -- so the era
      compiled them too.  Neither excludable nor currently reachable.
  1   atosq ATOSQ                                the only real candidate:
      the authentic source is PDP-10 ASSEMBLY (atosq.mud.1 is <TITLE ATOSQ>
      / <PUSHJ P* IATOSQ>), so there is no era MDL to compile; the .mud here
      is a stand-in this project wrote over native primitives.
  2   bophac BEGIN-HACK, END-HACK                a missing DIRECTORY, fixed:
      bophac.mud's first form is <FLOAD "BTB;NT NBIN">, a failure there
      aborts the file and takes both DEFINEs with it (this tool's own header
      says so), and nt.nbin was staged under compil/ only -- BTB; never
      resolved.  Staged under both, bophac is 0/2 -> 2/2.

So of the twelve, TEN were this harness or this staging, two are shadowed by
a staged era binary, and exactly ONE -- atosq's ATOSQ -- has a claim to
exclusion at all.  The lesson is the one the bucket was suspected of hiding:
every row that looked like "nothing to compile" was something we were not
doing, right up until the last one.

AND THE LAST ONE FELL TOO.  "Shipped as a binary" means the SOURCE IS LOST,
not that compiling is nonsensical -- so a reconstruction that will not
compile is a defect of ours, and none of these three belongs on an exclusion
list.  All three now compile when defined under a fresh name, and two were
diffed against the era's own pure code and answer identically (WOFCH on all
128 characters, POPWR2 on 29 of 30 -- the 30th understood, see popwr2.mud).
ATOSQ needed two fixes to get there: its DECL was malformed, and nothing
calling HACK-NAME could compile at all until HACK-NAME became an RSUBR as
SBRNAM made it on the era.  It now answers the era binary's own words on
6 of 6 SUBRs.  The exclusion list is empty, and was never needed.

WHAT IS ACTUALLY LEFT, measured 2026-09-05 in one image, all twelve named:

  PRED:BRANCH:GEN   FIXED (bb4a438).  It wanted ~77,400 words in a single
                    machine entry against an 81,408-word heap, so it compiled
                    from a fresh image and failed once earlier compiles had
                    left residue -- ninth function in an image, dead; second,
                    fine.  The cause was the ADDRESS-SPACE SPLIT, not waste,
                    and the heap now grows DOWN from _GCTOP while code grows
                    UP from _CODE_BASE, sharing one span.  It compiles as the
                    ninth now.  The measurement that found it is kept below,
                    because the shape recurs.

                    Measured rather than assumed (heapwho probe): of 77,438
                    words allocated, 82% is _pair_list rendering cons cells
                    -- 31,882 of them, two words each -- and only 351 objects
                    are rendered more than once (1,195 calls, ~6%).  The heap
                    is SPENT, not leaked, and the spending is the boundary
                    itself: the era's lists WERE the machine's memory, ours
                    are a second copy of interpreter structure.

                    THE TWO CONFIGURATIONS WANT OPPOSITE SPLITS of one 256K
                    address space, and the boundary is a constant:

                        default  code ~9,300 used     heap needs 77,438
                        EC_RAW   code 83,231+ used    heap peaks 37,657
                                 (to ~114K over a sweep)
                        layout   code 131,072 fixed | heap 81,408 fixed

                    So the split is sized for RAW -- correctly, raw needs the
                    code -- and that is exactly what starves default's heap
                    by the margin this function needs.  The earlier note that
                    the heap "keeps 81,408 against a 66,039 peak" is stale:
                    77,438 is the peak now.

                    Done that way, and the gap after four compiles is
                    204,411 words where the wall used to be 81,408.  Three
                    consumers of the ascending layout had to move with it --
                    _load_block's ceiling (now the heap's live floor), the
                    reclamation trigger (usage is _GCTOP - free, keeping its
                    ORIGINAL absolute point rather than 0.75 of a larger
                    span), and storage.py, which reports free space TO MDL
                    and would have gone negative.  One hazard the grep caught
                    that the five _DATA_BASE call sites did not: ILOC plants
                    LOC objects at 0o360000 growing UP, safe under a heap
                    that began higher and directly in the path of one that
                    descends, so alloc's floor respects the LOC high-water.
  TIME-STR1         a CODEGEN defect, and the compile SUCCEEDS: an RSUBR is
                    produced and installed, and then cdrive CALLS it -- it is
                    what formats the "Job done in:" line -- so the fault is at
                    FIRST CALL of freshly generated code, not a refusal.  Its
                    own block holds a data word inline at +5 (000013777777 =
                    TLIST,,-1, a marshalled type word) where execution
                    reaches it after PUSHJ lands on +4.  No era-compiled
                    cdrive exists on any tape, so there is no binary to diff
                    against; this one has to be read out of the generator.
  PRE-ALLOC-VAR     a SYMTAB left in AC0's residue with no INACS DATUM, so
                    cacs SAVE-STATE's <DATUM !<SINACS .X>> splices #FALSE
                    and DATUM gets zero arguments.  Traced to the exact
                    orphaning, and LVAL-GEN is INNOCENT: at its smash the
                    symbol's INACS names [ATOM, AC4] -- the type slot holds
                    an ATOM (DONT-CARE), not an AC -- so TAC never gets set
                    and pruning only VAC=AC4 is precisely what the era text
                    says to do.  AC0's entry is older than that datum.

                    The full log for the symbol:

                      ADDED to AC0 and AC4    SMASH-ITEM-INTO-DATUM, from
                                              newrep MERGE-SINGLE-RETURN
                      INACS := DATUM  x3      MERGE-SINGLE-RETURN again
                      INACS := FALSE          LVAL-GEN
                      removed from AC4 only   LVAL-GEN

                    so the symbol entered TWO residues as one two-word datum
                    and its INACS was then re-pointed three times with no
                    residue adjustment -- the invariant "a symbol sits in
                    exactly the residues of its INACS's ACs" is already
                    broken before LVAL-GEN runs.  MERGE-SINGLE-RETURN has
                    three branches and only the third, the ELSE, omits
                    <FLUSH-RESIDUE .AC .SYMT>; the other two call it.  The
                    era reaches that ELSE only for a symbol already in
                    MERGEDRETURN, whose residues are supposed to match the
                    saved datum already.

                    The atom in that type slot is LIST -- a TYPE atom, NOT
                    DONT-CARE.  (An earlier note here guessed DONT-CARE and
                    tied this to the D!-ICACS thread below as "probably one
                    bug".  Measured, that is wrong twice over: the atom is
                    LIST, and over PRE-ALLOC-VAR's whole compile GEN returns
                    a non-DATUM exactly ONCE -- FLUSHED for a WHERE of
                    FLUSHED, which is the normal contract.  No DONT-CARE
                    appears at all.  The two threads are NOT the same bug.)

                    LIST there is ordinary: GOODACS puts the TYPE ATOM in the
                    type slot when <ISTYPE-GOOD?> holds, because a statically
                    known type needs no register.  So the datum went from
                    [AC0, AC4] to [LIST, AC4] -- AC0 was released from the
                    datum and the residue entry outlived it.

                    MERG-IT IS INNOCENT, measured at all three of its calls:
                    MEMQ finds the partner, <==? on the DATVALs is T,
                    ISTYPE? of the AC-typed side is #FALSE and of the
                    LIST-typed side is LIST, the clause fires, and CURR goes
                    [AC0,AC4] -> [LIST,AC4].  But MERGE-RETURNS builds its
                    working state as <LIST !<NTH ...>>, a COPY of the spine,
                    and MERG-IT's two arms write in OPPOSITE directions --
                    the first PUTs into .SPTR (the saved state), the second
                    into .CURR-STATE (the copy).  Ours takes the second, so
                    the normalisation never reaches the state
                    MERGE-SINGLE-RETURN later reads.  All six archive
                    revisions of newrep carry that copy, so the asymmetry is
                    the era's own text, not ours to change.

                    TWO DEAD ENDS, recorded so they are not walked again:

                      * the orphan IS SLOTS (NAME-SYM checked, not assumed),
                        and its DECL-SYM stays (LIST) throughout -- the
                        recursive <SET SLOTS <PRE-ALLOC-VAR ...>> does NOT
                        widen it, so "the SET widened the type" is wrong.
                      * its COMPOSIT-TYPE reads T at the failure, which looks
                        like a predicate landing in a type slot and is not.
                        varana's DOREG ends its per-symbol arm with
                        <PUT .SYM ,COMPOSIT-TYPE T> and guards that arm with
                        <N==? <COMPOSIT-TYPE .SYM> T>: T is the era's own
                        "computed decl already folded into DECL-SYM" marker.
                        (DOREG is in varana.mud; a plain grep misses it
                        because the file reads as BINARY -- use grep -a, the
                        same trap that once hid codgen's <USE> line.)

                    So the question is upstream of the merge and narrow: why
                    does ONE return point box SLOTS's type into AC0 when its
                    DECL is LIST and the other knows it statically?  The era
                    shipped cup.fbin, so the era compiled this file.

                    ROUND 2, all measured, each step ruling something out:

                    * MERGE-RETURNS passes MERG-IT only points 1+; the SEED
                      (point 0) is copied into the working state and its
                      SAVED spine is never an argument, so NOTHING in the
                      era's code can normalise point 0 -- not a lost write,
                      a structural property.  Confirmed by a write-through
                      experiment that applied arm-1's repair wherever it
                      could reach: zero sites matched.  Therefore the era
                      never faced this pair with the dynamic state FIRST.
                    * RETINFO here is exactly two points, dynamic first:
                        point 0: AC0,AC1,AC4 all say SLOTS=[AC0,AC4]
                        point 1: AC4 says SLOTS=[LIST,AC4]
                    * SET-GEN is not mistyping the store.  Probed through
                      the GENERATORS vector (the GVAL wrapper never fires --
                      dispatch APPLYs the vector's captured FUNCTION, worth
                      remembering for every generator): TYPE-INFO[1] is
                      #FALSE, and the DECL fallback's conjuncts all pass --
                      SPEC-SYM #FALSE, ARG? T, ISTYPE-GOOD? of LIST = LIST
                      -- so TY=LIST and the requested WHERE is static.
                    * the dynamic datum is SET-GEN's own TAIL, era text:
                      it SMASH-INACSes with <DATUM !.TEM> -- GEN's RAW
                      answer, the call's (A,B) result pair -- BEFORE
                      <MOVE:ARG .TEM .WHERE>.  The corpse history's first
                      events (residue+ AC0, AC1 from SET-GEN) are exactly
                      that raw pair.

                    Everything on the path is now measured era-faithful in
                    isolation; what differs must be WHICH return points
                    exist and in what order -- i.e. how the MAPF loop's exit
                    states are generated and sequenced.

                    THE ERA ITSELF ANSWERED (2026-09-05).  MIT's own
                    compiled compiler -- mudsav/pcomp.55save RESTOREd into
                    MDL 55 under apsim -- FLOADed the pre-package cup.48
                    (7005401) and compiled PRE-ALLOC-VAR CLEAN:

                        COMPILING PRE-ALLOC-VAR
                        Peephole  1% 93/92
                        Job done in:  13 / 0
                        "DONE"

                    and the cross-check on the same revision closed the loop:
                    our engine FLOADs cup.48 the same way and still dies
                    TOO-FEW-ARGUMENTS-SUPPLIED.  Same source both sides, so
                    the revision is ruled out and THE DIVERGENCE IS THE
                    ENGINE'S -- an open pymdl bug in how the MAPF loop's
                    exit states are produced, not an era fact.  (One stated
                    caveat: pcomp.55save is an earlier compiler vintage than
                    the source tree we stage, so "a bug the era introduced
                    later" is not excluded by this alone -- but the era also
                    shipped cup.fbin out of the later world, which is the
                    artifact-level answer to that.)

                    AND THE ERA'S OWN ARTIFACT NAMES THE BUG.  Printing the
                    RSUBR the oracle compiled (,PRE-ALLOC-VAR, 96 words),
                    its DECL reads

                        #DECL ("VALUE" LIST PFRAME LIST "OPTIONAL" ANY)

                    -- a "VALUE" LIST the SOURCE DOES NOT HAVE.  The era's
                    analysis DERIVED the function's value type (both COND
                    branches return .SLOTS, decled LIST), so the recursive
                    self-call's RESULT-TYPE was LIST, SET-GEN's TY came from
                    TYPE-INFO good, the stored datum was STATIC, both exit
                    states agreed, and there was nothing to merge wrong.
                    Our engine's TYPE-INFO[1] at that same SET is #FALSE
                    (measured above), so OUR analysis never derives the
                    function's own value type for its self-call.  The
                    engine bug, finally named: whatever symana path derives
                    a compiled function's VALUE decl from its return points
                    -- and feeds it to RECURSIVE self-calls -- does not
                    happen here.  Our two exit states, for the record:
                    RETURN-UP from ISET with SLOTS=[LIST,AC4], and
                    AGAIN-UP RET=T from HMAPFR with SLOTS=[AC0,AC1] (the
                    raw call pair), which LOOP-REPEAT converts and PREPENDS
                    -- the dynamic seed nothing can normalise.

                    ROUND 3 NARROWED IT TO ONE DECISION, and killed two more
                    good stories on the way (all measured):

                    * "our pass1 misses the .FCNS self-call path" -- no:
                      RSUBR-CALL2 fires for PRE-ALLOC-VAR here too, and at
                      GEN time RSUBR-GEN's INTERNAL branch runs (STACK-CALL
                      wrapped and seen handling the self-call).  The
                      internal-PUSHJ convention is ours as well.
                    * "era's FUNCTION:VALUE reads the derived decl" -- no:
                      comcod's FUNCTION:VALUE is unconditionally
                      <DATUM ,AC-A ,AC-B>, the RAW pair, on the era too.
                      So the era's SET-GEN also smashes a dynamic datum.

                    What ACTUALLY differs is in the era's own 96 words: at
                    +113 the self-call is PUSHJ P,14(M) (internal entry) and
                    at +114 the result goes MOVEM E,777770(TP) -- STORED to
                    SLOTS's stack slot at once.  The era carried SLOTS as a
                    STACK TEMP through the inline-MAPF loop; our compile
                    keeps it IN ACS, which is what puts it into residues and
                    builds the corpse.  That choice is KEEP-IN-ACS (mapgen,
                    GMF arm) driven by DOREG's usage counts -- so the next
                    probe is USAGE-SYM for SLOTS and KEEP-IN-ACS's pick,
                    ours against what the era's store implies.

                    ROUND 4 -- A CORRECTION FIRST, and no convergence.

                    An earlier round asserted here that "every external call
                    is 1-2 args, so MUNG-AC's FLS is always T and the residue
                    always gets cleared".  THAT IS WRONG, and it was wrong
                    from a grep that only looked for literal third arguments.
                    cacs' VAR-STORE is <DEFINE VAR-STORE ("OPTIONAL" (FLS T))
                    ... <MUNG-AC .AC <> .FLS>> -- it PASSES FLS THROUGH -- and
                    newrep's PROG-START-AC opens every loop with <VAR-STORE
                    <>>.  case.mud and notgen.mud call it that way too.  So
                    MUNG-AC with FLS=#FALSE is a NORMAL, frequent path.

                    Read together with STOREV, that mode is coherent and is
                    not a bug at either end: STOREV stores the variable to its
                    home, and its tail is <COND (.FLS <SMASH-INACS .SYM <>>)
                    (<SMASH-INACS .SYM .DAT>)> -- with FLS false it RESTORES
                    the INACS it just cleared, while MUNG-AC skips its
                    <PUT .AC ,ACRESIDUE <>>.  That is "store through, KEEP in
                    ACs", exactly what a loop entry wants.  So a symbol
                    sitting in a residue with a live INACS at loop entry is
                    the era's own design, not our leak.

                    Also closed: ADDR-SYM := 2 for SLOTS looked like the
                    known DOREG bug at pdp10.py:5895 ("ADDR-SYM took the
                    last-ELSE's IOFF=2").  It is not.  SLOTS is argument 2,
                    and DOREG's COOL arm computes <* 2 <- <ARGNUM-SYM> 1>> =
                    2 for it.  Same number, right arm.

                    What the era's artifact still says, and we still do not
                    match: +113 PUSHJ P,14(M) then +114 MOVEM E,777770(TP) --
                    the self-call's value goes straight to SLOTS's TP home,
                    and +121 reads it back from there at the return.  Ours
                    reaches the loop exit with the value still in ACs.  Not
                    yet explained; four rounds in, the honest statement is
                    that the deciding difference is in WHEN each side stores
                    SLOTS across the inline-MAPF loop, and no probe so far
                    has caught the moment they diverge.

                    ROUND 5 -- THE EMIT-STREAM METHOD, and a first
                    divergence that is finally an INSTRUCTION, not an
                    attribute.  Wrapping EMIT/LABEL:TAG and interleaving
                    markers for PROG-START-AC/AGAIN-UP/RETURN-UP/STACK-CALL
                    yields our whole generated stream up to the crash (141
                    entries, scratchpad our-stream.txt), alignable against
                    the era's 96 words.  They agree far further than any
                    hypothesis predicted: same prologue, same GETYP/CAIE
                    TFALSE dispatch, same VAR-ALLOC MCALL staging, same
                    cons-build via the interpreter's allocator (the era's
                    PUSHJ 740267 pair), same self-call staging (push the
                    item pair, push SLOTS as TYPE-WORD-LIST + AC E -- the
                    era's PUSH 700013 is the $T cell for TLIST, same thing),
                    same internal PUSHJ.

                    THE FIRST DIVERGENCE: after the self-call the era emits
                    MOVEM E,777770(TP) -- a store -- where our stream goes
                    PUSHJ / DEALLOCATE / AGAIN-UP with no store ever emitted.

                    The chain that decides it, read end to end: the body's
                    WHERE under GMF is .OUTD (mapgen:1115); OUTD starts as
                    GOODACS(MNOD,WHERE) (940) and is overridden to
                    <INACS .FSYM> when GMF and NOT FLS (955); FSYM is the
                    FIRST binding-structure symbol -- the DUMMY-MAPF
                    structure pointer, RESTed off at 949-950, NOT the SET's
                    variable.  And FLS is <==? .WHERE FLUSHED> for the MAPF
                    node itself (896).  Our MAPF sits mid-COND-clause with
                    its value discarded, so FLS=T here, 955 cannot fire,
                    and the body generates with WHERE=FLUSHED -- whose
                    MOVE:ARG arm releases the registers and stores nothing.
                    That matches our stream exactly.  What it does NOT
                    explain is the era's store: same source puts the era's
                    MAPF in the same discarded position.  Either the era's
                    +114 slot is not SLOTS at all (the TP-offset map needs a
                    real table, not eyeballed octal -- entry 14 takes two
                    arg pairs where entry 16 takes three, so the frames
                    differ), or era FLS/OUTD came out differently for a
                    reason not yet visible.  Next: chart the era frame
                    layout properly, and wrap MOVE:ARG here to log every
                    (FROM, TO) around the self-call.

                    ROUND 6 -- the frame charted, and a METHOD ERROR of
                    mine corrected before it misled anyone.

                    Round 5 reported "zero MOVEM in our whole stream" as if
                    we emitted no stores.  Wrong comparison: STORE-VAR emits
                    a #TOKEN (cup: STORE:VAR is 4, STORE:TVAR is 8) which
                    EXP-MAC turns into instructions LATER, so our
                    pre-expansion stream was being held against the era's
                    post-assembly words.  We DO store -- #TOKEN [4 VAR23...]
                    and #TOKEN [8 VAR24...], both inside the PROG-START-AC
                    marker, which is <VAR-STORE <>> storing the loop
                    variables at loop entry, exactly as designed.

                    THE ERA FRAME, charted mechanically rather than
                    eyeballed (scratchpad frame_map.py simulates the pushes
                    from the entry and labels every TP reference):

                        TP-11 FRM.t   TP-10 FRM.v
                        TP-9  SLOTS.t TP-8  SLOTS.v
                        TP-7  FIRST?.t TP-6 FIRST?.v   then six temps

                    against which the era's stores read:

                        +72   MOVEM E,TP-8  -> SLOTS.v   (after branch 1)
                        +114  MOVEM E,TP-8  -> SLOTS.v   (after the self-call)
                        +121  MOVE  B,TP-8  -> SLOTS.v   (read at return)

                    and +113's PUSHJ P,14(M) is the TWO-ARGUMENT internal
                    entry (+12/+13 are the entry vector, +14 supplies the
                    missing FIRST? before falling into +16), i.e. exactly
                    <PRE-ALLOC-VAR .FRM .SLOTS>.  So the era stores SLOTS to
                    its own argument slot after the recursive call.

                    OURS: stores at loop entry, then after the STACK-CALL
                    marker emits DEALLOCATE and goes straight to AGAIN-UP --
                    no store token of either kind.  That is the divergence,
                    now stated in the same units on both sides.

                    Still unexplained is WHY the era stores there, since the
                    reading of mapgen 896/940/955/1115 says the body should
                    generate with WHERE=FLUSHED in both (our MAPF's value is
                    discarded mid-COND-clause, and the era's is too).  The
                    next probe is MOVE:ARG: log every (FROM, TO) pair around
                    the self-call here, since MOVE:ARG is what turns a datum
                    into either a store or a register release.

                    ROUND 7 -- MOVE:ARG cleared, and the earliest finding
                    re-promoted.

                    The MOVE:ARG log around the self-call reads:

                      MOVE:ARG DATUM[LIST,OFFPTR] -> DATUM[LIST,ANY-AC]
                                                   = DATUM[LIST,AC]
                      MOVE:ARG DATUM[AC0,AC1]     -> DATUM[LIST,ANY-AC]
                                                   = DATUM[AC0,AC1]

                    The second looked damning -- a static destination coming
                    back dynamic -- and it is NOT a bug.  comcod's MOVE:ARG
                    contains, in the era's own text,

                        <AND <TYPE? .TT ATOM>
                             <TYPE? <DATTYP .FROM> AC>
                             <PUT .TMP ,DATTYP <SET TT <DATTYP .FROM>>>>

                    -- when the destination's type is a static ATOM and the
                    SOURCE's type sits in an AC, the destination's type is
                    REPLACED by that AC.  So it returns TO, which its own
                    code just made dynamic; the difference between the two
                    calls is entirely the FROM type (LIST static vs AC0).
                    ACS? is innocent too: its <==? <DATVAL .DAT> ANY-AC> arm
                    fires, so the coercion clause is entered normally.

                    Which puts the weight back on WHY OUR FROM IS DYNAMIC at
                    a self-call whose value type the era knows.  That
                    re-promotes the finding round 3 demoted: the era's own
                    artifact carries #DECL ("VALUE" LIST PFRAME LIST
                    "OPTIONAL" ANY) -- a VALUE decl the SOURCE does not have,
                    derived by FUNC-AN1 from the return points -- while our
                    measured TYPE-INFO[1] at that SET is #FALSE.  Round 3
                    demoted it on the grounds that FUNCTION:VALUE is
                    unconditionally <DATUM ,AC-A ,AC-B> and nothing at the
                    call site reads the decl.  That reasoning is sound for
                    FUNCTION:VALUE and does NOT cover TYPE-INFO, which is
                    what SET-GEN reads to pick its WHERE and what the
                    analysis fills from the callee's RSUBR-DECLS.  The next
                    probe is therefore pass1's PRSUBR-C/RSUBR-CALL2 path:
                    what RESULT-TYPE our self-call NODE gets, against the
                    LIST the era's decl implies.

                    ROUND 8 -- the re-promoted lead closes too, and the
                    arc is parked here deliberately.

                    Measured at the self-call:

                      PRSUBR-C   DECLS-arg = ("VALUE" ANY PFRAME LIST
                                              "OPTIONAL" ANY)
                      RSUBR-CALL2 -> node RESULT-TYPE = ANY,
                                     TYPE-INFO = (PFRAME LIST)

                    The ANY is CORRECT on both sides and not our defect.
                    PRSUBR-C runs at PASS1 time and pass1 fills RSUBR-DECLS
                    from <FIND:DECL VALUE .DCL> -- the source's absent VALUE
                    decl.  FUNC-AN1 writes the DERIVED type into slot 2 only
                    after its AGAIN fixpoint finishes, so a RECURSIVE call is
                    necessarily constructed against the un-derived decl; the
                    era's pass1 does exactly the same.  And our derivation
                    itself works: TASTEFUL-DECL was measured running once,
                    with LIST, so our finished RSUBR-DECLS carries ("VALUE"
                    LIST ...) like the era's artifact.

                    WHERE THAT LEAVES IT.  Eight rounds have cleared every
                    routine on the path -- SET-GEN, MERG-IT, LVAL-GEN,
                    MUNG-AC, LOOP-RETURN, MOVE:ARG, ACS?, KEEP-IN-ACS, the
                    merge structure, the frame layout, the decl derivation --
                    each measured era-faithful, and three of those clearances
                    were retractions of claims made a round earlier.  The
                    divergence is real, reproducible, and confirmed OURS by
                    the era's own compiler; it is one emitted store; and it
                    is not in any component examined so far.

                    That pattern -- every part correct, the whole wrong -- is
                    the signature of an ORDERING or FIXPOINT difference
                    rather than a faulty routine, which is also why probes
                    aimed at components keep coming back clean.  The next
                    person should not resume by reading another routine.  Two
                    approaches not yet tried: (1) count FUNC-AN1's AGAIN
                    iterations here against the era's -- an analysis that
                    stops after one pass where the era loops would explain a
                    stale RESULT-TYPE everywhere at once; (2) run the era
                    oracle with <SET VERBOSE T>, whose VMESS prints
                    "Computed decl of variable:" lines from DOREG, and diff
                    its analysis narration against ours.  Both compare
                    PROCESS rather than parts.

                    ROUND 9 -- A CONFOUND IN MY OWN METHOD, found by
                    running the oracle VERBOSE.  This one matters more than
                    the round it came from.

                    <COMPILE PRE-ALLOC-VAR <> T T <> T T T T> on the era
                    narrates

                        ===== Variable:  FIRST? not DECLed.
                        ===== Variable:  FRM not DECLed.

                    and ours narrates NOTHING.  That is not our analysis
                    going quiet: the STRING "not DECLed" does not exist in
                    any era compiler SOURCE we stage -- not symana.ucr062,
                    not symana.40, not symana.mud.70, not anything in
                    compil/ -- and it DOES exist inside pcomp.55save.

                    So the oracle's compiler is a DIFFERENT, EARLIER VINTAGE
                    than the compiler sources this tree stages, and rounds
                    5-8 were diffing our 1980-vintage compiler's output
                    against a 1978-vintage compiler's output.  The era's
                    +114 store, the frame layout, "the era stores and we do
                    not" -- all of it may be a legitimate difference between
                    two MIT compilers rather than an engine defect.  I
                    flagged the vintage gap once as a caveat and then spent
                    four rounds reasoning as though it were not there.

                    WHAT STILL STANDS: the era CAN compile this function
                    (from cup.48, a vintage-matched pre-package source), and
                    our engine fails on that same cup.48.  What is NOT
                    established is that the failure is the engine's rather
                    than the compiler-revision's, because those two variables
                    were never separated.

                    ROUND 10 pins the confound to a MODULE, and it is the
                    worst possible one for rounds 7-8.  The save's string
                    table is plain ASCII in places, and reads

                        "BAD LIST IN ARGLIST"  "Variable:  "
                        " not DECLed."         "BAD DECL LIST"

                    adjacent -- one constant pool.  The first and last belong
                    to PASS1 (ours has "BAD LIST IN ARGLIST" at pass1.mud:340,
                    identical to 7005401's pass1.ucr033).  The middle two
                    belong to a VMESS that NO archived pass1 has: ucr033,
                    ucr038, ucr040, ucr041 and ucr042 all have zero VMESS and
                    zero "not DECLed".

                    So the oracle's world contains a PASS1 REVISION THAT IS
                    NOT IN THE ARCHIVE -- and pass1 is exactly where the call
                    node, RSUBR-DECLS and TYPE-INFO are built, which is the
                    region rounds 7 and 8 were probing and clearing.  The
                    confound is not hypothetical and not peripheral; it sits
                    on the module under investigation.

                    (The grep behind this deserved its own check: MDL saves
                    pack strings five 7-bit chars per word, where ASCII
                    normally does NOT survive a byte grep, so a match could
                    have been coincidence.  Dumped and read in context it is
                    real -- the save carries genuine plain-ASCII constants.)

                    ROUND 11 -- read the source, compared the revisions,
                    tried the other compiler.  Three results, the third of
                    which eats the first two.

                    * ALL SEVEN archive revisions of PRE-ALLOC-VAR are
                      BYTE-IDENTICAL (7005401 cup.48, 7005458 cup.ubtb55,
                      9002216 and 9004499 cup.mud.2, muddle and 2100099
                      cup.mud.57, 100159 cup.mud.1).  It is not a buggy
                      revision; there is only one revision.
                    * PYCOMP -- pymdl's OTHER compiler, to Python -- compiles
                      it, and PRE-ALLOC-VAR1, SAVE-STATE and FIND-COMMON too.
                      So the shape is compilable and our engine's semantics
                      for it are fine; the failure belongs to the
                      era-compiler path specifically.
                    * A byte-identical COPY under a fresh name COMPILES,
                      where the real one fails in the same image.  That looks
                      like proof the source is innocent and the atom is
                      guilty -- AND IT IS CONFOUNDED.  Measured: the real
                      body's recursion atom IS the real atom (ICUP, same
                      object), a genuine self-call; but a TOP-LEVEL READ of
                      the same text interns a DIFFERENT atom (ISYMANA), so
                      the copy's recursion, and its ACT-PF/TEMPS-PF/KIDS-PF
                      accessors, do not resolve to what the original's do.
                      The copy is not the same program.

                    THE LESSON, which cost several probes: in a
                    package-structured image, IDENTICAL SOURCE TEXT IS NOT
                    THE SAME PROGRAM.  Any "control" built by re-reading text
                    at top level silently swaps every atom it names.  A valid
                    control has to be interned on the ORIGINAL's oblist --
                    and note that <DEFINE ZC1!-ICUP ...> does NOT do it
                    either: the trailer forks ICUP!-ISYMANA, exactly the OP
                    fork behaviour documented above.  It must be read with
                    ICUP genuinely on the reader's path.

                    ROUND 12 -- A FIVE-LINE REPRODUCER.  Building the
                    control the way round 11 said it had to be built -- read
                    with the REAL ICUP oblist on the reader's path, so every
                    atom is the original's -- reproduces the failure exactly,
                    and it shrinks:

                      <DEFINE ZW (FRM SLOTS "OPTIONAL" (FIRST? <>))
                        #DECL ((FRM) PFRAME (SLOTS) LIST)
                        <COND (<NOT .FIRST?> .SLOTS)
                              (<SET SLOTS (!.SLOTS)>
                               <MAPF <>
                                     <FUNCTION (X) <SET SLOTS (.X !.SLOTS)>>
                                     <KIDS-PF .FRM>>
                               .SLOTS)>>

                    -> TOO-FEW-ARGUMENTS-SUPPLIED, the same death.

                    What the bisection says is needed, and what is NOT:

                      NEEDED   two COND exits (drop the COND and it compiles)
                      NEEDED   the MAPF (B compiled without it)
                      NEEDED   a free <SET SLOTS ...> inside the MAPF body
                      NEEDED   an outer SET whose value SPLICES .SLOTS ITSELF
                      not      recursion -- C fails with none
                      not      the FRM shadowing -- E fails without it
                      not      the PFRAME accessors -- (!.SLOTS) suffices
                      not      REST, and not a two-element splice

                    The distinguishing pair is one expression:
                      (!.SLOTS)              fails
                      (1 !.SLOTS)            compiles
                      (!<REST <TEMPS-PF .FRM>>)   compiles  [no self-splice]

                    So the trigger is A SET OF A VARIABLE TO A LIST THAT
                    SPLICES THAT VARIABLE'S OWN OLD VALUE, where the same
                    variable is also SET free inside an inline MAPF and the
                    function has two exits that must merge.  That is a shape
                    the AC/residue machinery has to handle by keeping the old
                    value live across its own replacement -- which is exactly
                    the datum the merge later finds orphaned.

                    This is where the next session should start: the
                    reproducer runs in seconds, needs no era oracle, and
                    every probe already written can be pointed at it.

                    ROUND 13 -- THE CONFOUND IS DEAD, AND IT IS THE ENGINE.
                    Round 12 left two variables tangled: our compiler
                    revision vs our engine.  Both are now pinned.

                    First the reproducer lost its last tie to the compiler.
                    PFRAME and KIDS-PF turn out NOT to be load-bearing -- the
                    shape alone is, so it is five lines of PLAIN MDL that
                    needs no compiler internals and no ICUP oblist games:

                      <DEFINE ZV3 (FRM SLOTS "OPTIONAL" (FIRST? <>))
                        #DECL ((FRM) LIST (SLOTS) LIST)
                        <COND (<NOT .FIRST?> .SLOTS)
                              (<SET SLOTS (!.SLOTS)>
                               <MAPF <>
                                     <FUNCTION (X) <SET SLOTS (.X !.SLOTS)>>
                                     .FRM>
                               .SLOTS)>>

                    Read at TOP LEVEL it still dies TOO-FEW-ARGUMENTS-
                    SUPPLIED, and the one-token control (1 !.SLOTS) still
                    compiles.  Round 11's "identical text is not the same
                    program" lesson no longer applies: there is nothing left
                    for the oblist to swap.

                    Then both experiments the round-12 note asked for were
                    run, in the cheaper direction:

                      ERA MACHINE, era compiler   COMPILES IT.  apsim + MDL
                        55 + RESTORE PCOMP, no FLOAD needed since ZV3 names
                        nothing from the compiler:
                            COMPILING ZV3
                            ===== Variable:  FIRST? not DECLed.
                            ===== Variable:  X not DECLed.
                            Peephole  3% 56/54
                            Job done in:  4 / 1
                            "DONE"
                      PYMDL, era compiler BINARIES (EC_RAW=1)   FAILS,
                        identically -- and ZV4 still compiles.  ZV3 is a new
                        function with no era binary of its own, so raw mode
                        compiles it with MIT's OWN fbins.

                    *** ROUND 13 CLAIMED THIS KILLED THE CONFOUND.  IT DOES
                    NOT, AND ROUND 14 RETRACTS IT. ***  EC_RAW's fbins are
                    the era binaries of THE SAME VINTAGE AS OUR SOURCES, so
                    what that pair establishes is TRANSCRIPTION FIDELITY --
                    our compil/*.mud behaves like MIT's own binaries of that
                    revision, under our engine.  It says nothing about the
                    era machine's run, which used pcomp.55save, a DIFFERENT
                    revision (round 10: it carries an unarchived pass1).
                    Engine and revision still vary together.  The honest
                    claim remains round 12's: our stack fails where MIT's
                    1978 stack succeeded.

                    WHERE IT BREAKS, end to end.  The death is not where it
                    looks.  SAVE-STATE (cacs.mud:382) does, for every X in
                    every AC's residue:

                        <DATUM !<SINACS .X>>

                    and DATUM (cacs.mud:297) is a TWO-ARGUMENT FUNCTION, so
                    the splice must deliver two elements.  That is an
                    invariant in disguise: EVERYTHING IN AN AC'S RESIDUE MUST
                    BE IN THAT AC.  When it is violated, SINACS answers
                    <>, the splice delivers nothing, and DATUM is applied
                    with zero arguments -- TOO-FEW-ARGUMENTS-SUPPLIED, at a
                    site that has nothing to do with the cause.

                    The violator is SLOTS, and the trail is:

                      1. The two RETURN points DISAGREE about where SLOTS's
                         type half lives.  CURRENT-AC-STATE (newrep.mud:590)
                         snapshots each return; for V3 they come out

                           snapshot A   AC2 only,  DATUM(LIST,AC2)
                           snapshot B   AC1+AC2,   DATUM(AC1,AC2)

                         while the passing V4's two snapshots AGREE (both
                         DATUM(AC1,AC2)).  Note what this kills: a TYPE AC
                         for a statically typed variable is NOT itself the
                         fault -- V4 has one throughout and compiles.  The
                         fault is the DISAGREEMENT.
                      2. LOOP-RETURN (newrep.mud:757) clears every AC
                         residue, then MERGE-RETURNS merges the branches.
                         MERG-IT reconciles the disagreement the only way it
                         can, by preferring the static type:
                            <AND <ISTYPE? <DATTYP .INAC2>>
                                 <PUT .CURR-STATE ,CINACS-SLOT .INAC2>>
                         -- but CURR-STATE is the ACKEEP COPY (MERGE-RETURNS
                         builds it with <LIST !...>), so snapshot B's OWN
                         chains still say DATUM(AC1,AC2).  The other arm,
                         <PUT .SPTR ,CINACS-SLOT .INAC1>, would have written
                         through to an original.  AC1 merges against an empty
                         chain, so AC1 is NOT in ACKEEP.
                      3. MERGE-SINGLE-RETURN (newrep.mud:851) walks each
                         return against ,ALLACS.  Its COND has three arms and
                         TWO of them call FLUSH-RESIDUE; both require
                         <NOT <MEMQ .SYMT .MERGEDRETURN>>.  SLOTS survived
                         the merge, so it IS in MERGEDRETURN, so the ELSE arm
                         runs -- and the ELSE arm only ever ADDS:
                            <SMASH-INACS .SYMT <CINACS-SLOT .CP>>
                            <SMASH-ITEM-INTO-DATUM .SYMT <CINACS-SLOT .CP>>
                         re-seeding AC1's residue from snapshot B's stale
                         DATUM(AC1,AC2).  Snapshot A then installs
                         DATUM(LIST,AC2), whose SMASH-ITEM-INTO-DATUM touches
                         only AC2.  FLUSH-RESIDUE is never called ONCE in the
                         whole compile.
                      4. AC1's residue keeps SLOTS forever; SLOTS's INACS
                         goes to <>; the next SAVE-STATE dies.

                    So the question left standing is UPSTREAM OF ALL OF THIS:
                    why do our two snapshots disagree when V4's agree?  It is
                    NOT the obvious candidates -- measured at all four
                    SET-GEN dispatches (V3's two and V4's two), every one has

                        SPEC-SYM=<>  ARG?=T  DECL-SYM=(LIST)
                        <ISTYPE-GOOD? <1 <DECL-SYM SLOTS>>> = LIST

                    so SET-GEN's TY is the static LIST in ALL FOUR, and every
                    one is called with WHERE=FLUSHED (not a DATUM), so TYAC
                    and VAC both start as ANY-AC.  The request built at
                    codgen.mud:1666 is therefore <DATUM LIST ANY-AC> every
                    time; what differs is what GEN does to it:

                      V3 <SET SLOTS (!.SLOTS)>      -> DATUM(LIST,AC2)  KEPT
                      V3 <SET SLOTS (.X !.SLOTS)>   -> DATUM(AC1,AC2)   replaced
                      V4 <SET SLOTS (1 !.SLOTS)>    -> DATUM(AC1,AC2)   replaced
                      V4 <SET SLOTS (.X !.SLOTS)>   -> DATUM(AC1,AC2)   replaced

                    A list with a leading fixed element takes a type AC; the
                    BARE SPLICE does not, because copying a LIST-DECLed
                    variable has a statically known type.  Each decision is
                    defensible on its own -- which is why V3 is the only one
                    whose two exits disagree.

                    AND THE FAILURE ALSO NEEDS AN UNLUCKY ORDER.  MERG-IT's
                    two arms are not symmetric:

                      <OR <AND <ISTYPE? <DATTYP .INAC1>>
                               <PUT .SPTR ,CINACS-SLOT .INAC1>>      ; writes
                          <AND <ISTYPE? <DATTYP .INAC2>>             ; THROUGH
                               <PUT .CURR-STATE ,CINACS-SLOT .INAC2>>> ; copy only

                    INAC1 comes from .RETINFO's FIRST entry and INAC2 from a
                    later one.  Had the STATIC-typed snapshot been first, the
                    first arm would have fired and written through to the
                    other return's ORIGINAL, leaving everything consistent.
                    Ours has the non-static snapshot first, so only the copy
                    is fixed.  So the next thing to measure is whether the
                    era agrees with us about either half: does its
                    (!.SLOTS) also keep the static type, and does its
                    RETINFO hold the two returns in the same order?

                    ROUND 14 -- THE FIRST CODE-LEVEL COMPARISON, AND A
                    RETRACTION.  Two single-exit isolations have no merge at
                    all, so they compile on BOTH sides and their code can be
                    diffed word for word:

                      ZQ  <SET SLOTS (!.SLOTS)>    then .SLOTS
                      ZR  <SET SLOTS (1 !.SLOTS)>  then .SLOTS

                    THREE STACKS, NOT TWO.  The same two programs compiled
                    under EC_RAW -- MIT's own 9006255/ncompi fbins, on our
                    engine -- come out BYTE-IDENTICAL to our source build:
                    ZQ 16 words and ZR 19, every word equal.  So our
                    compil/*.mud transcription is faithful to MIT's binaries
                    at the level of generated code, and THE COMPILER SOURCE IS
                    NOT THE VARIABLE.  (It does not separate engine from
                    revision -- both of those runs are on pymdl -- but it
                    removes one candidate.)  Against the era:

                    ZR IS BYTE-IDENTICAL, all 19 words.  ZQ is not: the era
                    emits 17 words to our 16, and the whole difference is one
                    instruction --

                      era  200053000000  MOVE 1,0(11)
                           200100000001  MOVE 2,1
                      ours 200113000000  MOVE 2,0(11)

                    -- everything after being the same words shifted by one
                    (the constant that looks different, 274555000014 vs
                    ...13, is only that relocation).  So the two stacks agree
                    completely on ZR and differ ONLY on the bare splice --
                    exactly the form whose two exits then disagree in ZV3.

                    WHY they differ is visible in the source.  Our compile
                    dispatches (!.SLOTS)'s value node to LVAL-GEN, not
                    LIST-BUILD: NODE-TYPE 10, RESULT-TYPE LIST, where ZR's is
                    NODE-TYPE 84 LIST-BUILD.  The rewrite is symana.mud:1436
                    -- a build node with exactly ONE kid, that kid a SEG-CODE
                    whose source STRUCTYP is LIST, is REPLACED IN ITS
                    PARENT'S KIDS by the segment's own source node.
                    (!.SLOTS) therefore becomes the plain .SLOTS LVAL node,
                    whose type stays static, while LIST-BUILD ends
                    <MOVE:ARG <FUNCTION:VALUE T> .W> and MDL's calling
                    convention returns the type in AC1, so its answer always
                    carries a type AC.  Both decisions are correct on their
                    own; ZV3 is just the shape where the two meet.

                    THE REWRITE IS THE PROXIMATE CAUSE, MEASURED.  COPY-AN
                    guards the whole thing with a FEATURE FLAG --
                    <AND <GASSIGNED? COPY-LIST-CODE> .LWIN> -- so it can be
                    switched off without touching the corpus.  Unassigning
                    COPY-LIST-CODE and putting it back flips the outcome
                    deterministically:

                      flag SET    ZV3 -> TOO-FEW-ARGUMENTS-SUPPLIED
                      flag CLEAR  ZV3 -> RSUBR
                      flag SET    ZV3 -> TOO-FEW-ARGUMENTS-SUPPLIED

                    That reduced the whole question to one checkable fact:
                    did MIT's 1978 image have the flag?  IT DID.  Compiling
                    ZQ with the flag CLEAR gives 23 words INCLUDING A COPY
                    CALL (PUSHJ 260740754776 -- the COPY-CODE path), where
                    the era's ZQ is 17 words with no copy call at all and
                    matches our flag-SET 16 except for that one MOVE.  So
                    "pcomp.55save simply lacks the rewrite" is RULED OUT: the
                    era had it, and still compiles ZV3.

                    Round 13's "confirmed engine bug" stays retracted -- the
                    vintages still differ -- but the surviving difference
                    looked very small and very specific: with the SAME rewrite
                    in force, pcomp routes the bare splice through AC1
                    (MOVE 1,0(11) / MOVE 2,1) and we do not (MOVE 2,0(11)).

                    *** AND THAT WHOLE AC1 STORY IS WRONG.  SEE "THREE MIT
                    IMAGES" BELOW: pcomp is the OUTLIER, ecomp and npcomp
                    emit OUR sixteen words exactly, and they compile ZV3
                    anyway. ***

                    AND OUR ANSWER IS THE ONE THIS SOURCE GIVES.  That one
                    MOVE is GETREG's choice, and GETREG is pure arithmetic
                    over MANIFEST constants (compdec.mud:1001-1017: NO-RESIDUE
                    10000000, NOT-PREF 10000, P-N-CLEAN 1000, ...), decided by
                    a STRICTLY-greater test so ties keep the earliest AC.
                    Measured at the single GETREG in ZQ, all eight ACs are
                    clean -- no ACLINK, no ACPROT, no ACRESIDUE, no ACPREF,
                    age 0 (ACPREF is only ever CLEARED in that compile;
                    PREFER-DATUM is never called) -- and the call comes in
                    with TYPE-AC false.  The scores are then

                      AC1        10000000 + 10000 +    0 + 1000 = 10011000
                      AC2..AC7   10000000 + 10000 + 1000 + 1000 = 10012000
                      AC8        10000000 + 10000 + 1000 +    0 = 10011000

                    -- AC1 loses only because RATE(PREV) is special-cased to 0
                    for AC-A, which has no predecessor.  AC2 wins outright, so
                    OUR choice is what the source demands, and the era's AC1
                    is reachable from this GETREG only if
                      (a) TYPE-AC was TRUE -- then every AC gets P-N-CLEAN
                          instead of RATE(PREV), AC1..AC7 tie at 10012000 and
                          the earliest, AC1, wins; or
                      (b) its AC state was not clean at that point; or
                      (c) pcomp.55save's GETREG/RATE simply differs.
                    (a) is the one worth chasing first -- it is the same
                    type-AC question this whole round keeps landing on -- and
                    none of the three is an engine defect.

                    TWO ENGINE SUSPECTS CHECKED AND CLEARED, both against a
                    bare MDL 55 (no compiler needed for either):

                    * STRUCTURE SHARING.  pymdl answers <==? (!.L) .L> with T
                      and shares the tail of (0 !.L) -- LIST splices share
                      where VECTOR splices copy -- and since the rewrite and
                      the whole node graph turn on structure identity this
                      looked like a candidate root.  The era gives the SAME
                      ten answers, <PUT .M 1 99> mutating .L included.
                    * GETREG'S SEED.  GETREG opens with
                      (OLDAGE <CHTYPE <MIN> FIX>) -- <MIN> of no arguments,
                      CHTYPEd BIT-FOR-BIT to FIX -- which decides which ACs
                      can win, and is exactly the sort of value a
                      double-precision host gets wrong.  Both stacks answer
                      1.7014118E+38 and 34359738367 (0o377777777777, the
                      PDP-10 largest-float pattern), MAX likewise.  Not it.

                    THE GUARD IS A VERSION TEST, AND THE ERA PASSES IT.
                    COPY-LIST-CODE is one of compdec.mud's node-type codes
                    (compdec.mud:826), sitting with PUT-SAME-CODE, ROT-CODE,
                    LSH-CODE, BIT-TEST-CODE and four SPARE?-CODEs at the END
                    of the list -- the region a growing code list adds to.
                    So <GASSIGNED? COPY-LIST-CODE> is symana's way of working
                    with an OLDER compdec that has not got the code yet, and
                    "pcomp.55save is that older compdec" would have been a
                    tidy answer.  It is not the answer: with the flag clear
                    the node becomes COPY-CODE and ZQ compiles to 23 words
                    WITH a copy call, and with COPY-LIST-CODE it would go to
                    LIST-BUILD and carry CONS calls -- the era's ZQ has
                    neither.  Its build passes the guard and takes the
                    rewrite, like ours.

                    WHAT WOULD ACTUALLY SETTLE IT, and what it costs.  FLOAD
                    THIS TREE's compil/*.mud into a bare MDL 55 under apsim
                    and compile ZV3 there -- same revision both sides, only
                    the engine differing.  If it compiles, the bug is ours;
                    if it fails the same way, the bug is MIT's and the right
                    answer is to KEEP it rather than patch it.  Reconnaissance
                    done for whoever runs it:

                    * a bare MDL 55 (no RESTORE) already has PACKAGE and USE
                      GASSIGNED, and FLOADs from a staged root fine --
                      <FLOAD "COMPIL;HELLO MUD"> and "COMPIL;CUP48 MUD" both
                      answer "DONE", with <SNAME> "MUDSYS".
                    * BUT ITS FILENAMES ARE SIX CHARACTERS PER COMPONENT.
                      compdec.mud is COMPDEC -- seven -- and every FLOAD of it
                      is FILE-SYSTEM-ERROR.  That is what ALIAS bitsgen ->
                      bitsge already encodes; the staged root needs the whole
                      BUILD list mapped to 6-character ITS names, and
                      pcomp.load.13 shows MIT's own spelling (COMPDE.FBIN).
                    * AND MIT NEVER LOADED THE COMPILER FROM SOURCE.
                      pcomp.load.13 has just 13 FLOADs, mostly GLUED BINARIES
                      (BIGANA.FBIN bundles the analysis modules, COMPDE.FBIN
                      the declarations).  Feeding MDL 55 all 48 interpreted
                      modules is a thing their build never did, so it may
                      simply not fit the era's address space.

                    SO DO IT THE WAY THEY DID -- ONE BINARY AT A TIME, AND
                    THE BINARIES ALREADY EXIST.  9006255/ncompi carries MIT's
                    own per-module fbins (cacs.fbin, codgen.fbin, symana.fbin
                    ...) -- the SAME files EC_RAW stages -- plus the load
                    files that build a compiler out of them.  1comp.load and
                    2comp.load each end with a MAPF that does

                      <OPEN "READ" .NM "FBIN" "DSK" "NCOMPI">  <LOAD .CH>

                    over a module-name vector: 1comp's 15 analysis modules
                    (PASS1 NCHKDCL MAPPS1 MAPANA VARANA CARANA SUBRTY ECDRIV
                    CPRINT NOTANA STRANA INFCMP BITS SYMANA ENPRIN) and
                    2comp's 22 generation ones (... CODGEN CACS COMCOD
                    ENPRIN).  Binaries load fast and cheap, which is the
                    whole point.

                    MEASURED, with 9006255/ncompi staged into an apsim root:
                      <OPEN "READ" "PASS1" "FBIN" "DSK" "NCOMPI">  -> #CHANNEL
                    so the era reads MIT's fbins through our root exactly as
                    the load files expect.  A bare <FLOAD "NCOMPI;CACS FBIN">
                    is DECL-VIOLATION CHTYPE, as it should be: the fbins want
                    the <PACKAGE "CC" "ICC" 13 157> prologue and the NEWTYPEs
                    first.  So the remaining work is the PROLOGUE, not the
                    modules.  Auxiliary files the load files FLOAD are mostly
                    in the SIBLING tree 9006260 -- clr/rhack.9, clr/mudhak.3,
                    btb/ophack.nbin, btb/primhk.nbin, clr/natosq.nbin, and
                    compil/newop.mud.2 from 7445 -- with two gaps: BTB;BOPHACK
                    (only OPHACK survives) and COMBAT;MASTER XPLAN (only
                    master.undr78).  1comp.load needs the fewest of them.

                    HOW FAR AN ERA-SIDE FBIN BUILD ACTUALLY GETS, measured,
                    so the next attempt starts here rather than at the top:

                    1. STAGING.  A root needs compil/ (6-char names -- only
                       compdec->compde and bitsgen->bitsge are too long),
                       ncompi/ (9006255's fbins and load files), and the
                       auxiliaries, which are in the SIBLING tree 9006260:
                       clr/rhack.9, clr/mudhak.3, clr/natosq.nbin,
                       btb/ophack.nbin, btb/primhk.nbin, plus 7445's
                       compil/newop.mud.2.  Stage each under BOTH its
                       versioned and bare name, since ITS resolves "NAME >"
                       to the highest version.
                    2. LIBRARIES.  <USE "DOW"> answers PACKAGE "DOW"
                       NOT-FOUND however the library is staged -- the era's
                       finder does not search our directories.  The way
                       through is to PRE-FLOAD them:
                         <FLOAD "LIBMUD;DOW FBIN">      -> "DONE"
                         <USE "DOW">                    -> USE
                       and USE is then satisfied.  9006255's own librm2/3/4
                       supply dow, datime, timfcn, macros, now and itime.
                    3. WITH THOSE THREE PRE-FLOADED, 1comp.load runs and
                       prints its own banner, " LOADING MUDDLE COMPILER ".
                    4. AND THEN THE FBINS THEMSELVES REFUSE TO READ:
                         <LOAD <OPEN "READ" "PASS1" "FBIN" "DSK" "NCOMPI">>
                         *ERROR* READER-SYNTAX-ERROR ... " INSTEAD-OF >"
                       The channel opens fine; the file is TEXT, opening
                       '<PCODE "2PASS1">.  The reason is that fbins are full
                       of READ-TIME EVALUATION -- 109 %<...> forms in pass1
                       alone:
                         %<RSUBR!- '[ %<PCODE!- "2PASS1" 0> ...
                         %<TYPE-W NODE VECTOR>   %<RGLOC LVARTBL T>
                       so READING one runs PCODE!-, RSUBR!-, TYPE-W and
                       RGLOC.  (CLR;RHACK is NOT the answer: it FLOADs "DONE"
                       and changes nothing, and pass1.fbin has no backquotes.)
                    5. AND THE PRIMITIVES ARE ALREADY THERE.  A first reading
                       of step 4 blamed a missing pure-mapping substrate; that
                       was wrong.  In a BARE MDL 55, before loading anything,
                         <LIST <GASSIGNED? PCODE> <GASSIGNED? RGLOC>
                               <GASSIGNED? TYPE-W> <GASSIGNED? RSUBR>>
                       answers (T T T T).  Only SNAME-SETTER and USE-RGLOC are
                       absent, and BTB;PRIMHK / CLR;NATOSQ both FLOAD "DONE"
                       without changing any of it.
                    6. THE REAL WALL IS THE PURE DATABASE, not the primitives.
                       Reading the fbin OBJECT BY OBJECT rather than <LOAD>ing
                       it gets 57 objects in and then says
                         *ERROR* BAD-VECTOR RSUBR-ENTRY        (,N = 58)
                       -- a DECL rejection, not a parse failure.  The cause is
                       visible directly: <PCODE "2PASS1" 0> answers
                       %<PCODE "2PASS1" 0>, a PLACEHOLDER rather than a mapped
                       block, so every RSUBR-ENTRY built from it is malformed.
                       MUDSAV;SAV FILE and FIXUP FILE are staged (9.7MB and
                       2.6MB from 9006255/mudsav) but nothing has MAPPED them.

                    7. AND THE PURE DATABASE WAS A RED HERRING TOO.
                       %<PCODE "2PASS1" 0> is simply how a PCODE PRINTS --
                       pymdl's own printer emits the same round-trippable
                       form -- so it was never a placeholder.  And the
                       "57 objects then BAD-VECTOR RSUBR-ENTRY" was an
                       artifact of the probe: plain <READ> does not EVALUATE,
                       so the earlier <SETG NODE1 %<RSUBR!- ...>> never ran
                       and NODE1 had no GVAL for RSUBR-ENTRY to use.
                       Reading AND evaluating, the way <LOAD> does, gets 198
                       objects in and stops at
                         <FLOAD "SBRNAM" "NBIN" "DSK" "COMPIL">
                       -- pass1.fbin pulls a helper in mid-file, and
                       era_compiler's RECONSTRUCTED 261-byte sbrnam stand-in
                       is not a loadable NBIN.  With MIT's real one staged
                       (7005458/xcompi/sbrnam.nbin, 265 bytes) PASS1.FBIN
                       READS TO EOF: 300 objects.

                    WHAT A WORKING ERA-SIDE BUILD NEEDS, as far as it now goes
                    (tools/era_build.py, removed 2026-09-10 -- tools/README.md):

                      prologue   pre-FLOAD DOW, DATIME, TIMFCN from LIBMUD;
                                 <SNAME "COMPIL">;
                                 <PACKAGE "CC" "ICC" 13 157>;
                                 the twelve NEWTYPEs (TRANS SAVED-STATE
                                 ADDRESS:C ADDRESS:PAIR TYPED:ADDRESS NODE
                                 SYMTAB IRSUBR AC DATUM OFFPTR TEMP);
                                 <SETG DEATH T>; AC-A..AC-E;
                                 then BTB;OPHACK, CLR;MUDHAK, COMPIL;NEWOP,
                                 NCOMPI;ASSEM, WOFCH, POPWR2, PEEPH.
                      helpers    compil/sbrnam.nbin and prcod.nbin (7005401's,
                                 per the LSB-bitrot note), clr/atosq.nbin, and
                                 clr/mudref.nbin (9004499's) -- MUDHAK FLOADs
                                 CLR;MUDREF and dies without it.
                      ORDER      ASSEM must precede CASE: assem.fbin is what
                                 SETGs NUMPRI, and case's PRCOD helper reads
                                 NUMPRI!-MUDDLE.

                    THE | READER MACRO, which CODGEN needs for
                      <SETG OTBSAV <PROG (TEM)
                        <COND (<AND <SET TEM <LOOKUP "OTBSAV"
                                              <GET MUDDLE OBLIST>>>
                                    <GASSIGNED? .TEM>> ,.TEM)
                              (ELSE <SQUOTA |OTBSAV >)>>>
                    -- bare MDL 55 has no OTBSAV in the MUDDLE oblist, so the
                    ELSE runs and |OTBSAV must read as a squoze literal.  Two
                    things about it:
                      * CLR;RHACK IS NOT THE ANSWER, despite the load file's
                        "` and | hacks enabled" message.  rhack is a COMBAT
                        batch-job scheduler (DEFINE COMBAT-HACKER) with no
                        reader code in it at all.
                      * MUDHAK is, and LOADING IT IS NOT ENOUGH.  It only
                        DEFINES the hook; <BEGIN-MHACK> is what runs
                          <PUT .READ-TABLE <+ <ASCII !"|> 1> ,MUDREFIN>
                        and must be called.  Before it, <TYPE |OTBSAV > is
                        ATOM; after it, MUDREF!-OP, and <SQUOTA |OTBSAV >
                        answers -6.
                      * MUDHAK itself needs CLR;MUDREF NBIN, and the copy has
                        to be 7005401's clr/mudref.nbin (1132 bytes).  The
                        seven 1127-byte compil/mudref.nbin.2 copies in other
                        tapes fail to read.
                    (The character syntax !"| is NOT a divergence -- both
                    stacks read it as CHARACTER, ASCII 124.)

                    THIRTY-THREE MODULES THEN LOAD, and GENERATORS IS BUILT --
                    PASS1 CHKDCL MAPPS1 MAPANA VARANA CARANA CPRINT NOTANA
                    STRANA INFCMP BITS SYMANA CUP MAPGEN CARGEN CONFOR COMTEM
                    NOTGEN STRGEN ALLR LNQGEN MMQGEN ISTRUC BUILDL SPCGEN CASE
                    CBACK COMSUB BITTST NEWREP CODGEN, with
                    <GASSIGNED? GENERATORS> answering T.  One more ordering
                    rule fell out: NEWREP MUST PRECEDE CODGEN, because
                    codgen.fbin builds the GENERATORS dispatch table and reads
                    PROG-REP-GEN, which newrep defines.

                    THE FRONTIER IS CACS, and it is the package/flat mismatch
                    this project already knows well.  cacs.fbin (and ncacs)
                    open with <FLOAD "COMPIL;SUBRTY">, and SUBRTY exists only
                    as SOURCE -- every archived revision, ours and
                    7005458/xcompi's subrty.ucr060 alike, opens
                      <PACKAGE "SUBRTY"> <ENTRY SUBRS TEMPLATES>
                      <USE "COMPDEC" "CHKDCL">
                    so FLOADing it into MIT's FLAT <PACKAGE "CC" "ICC"> world
                    starts pulling COMPDEC and NPRINT as PACKAGES (the load
                    prints /COMPDEC /NPRINT) and dies DECL-VIOLATION CHTYPE.
                    Isolated: <FLOAD "COMPIL;SUBRTY"> alone reproduces it, so
                    it is subrty's package header and not cacs.  FLATTENING IT
                    FIXES IT -- strip the PACKAGE/ENTRY/USE/ENDPACKAGE forms,
                    exactly the way stage_fbins does on this side ("one
                    namespace makes the visibility they declared moot"), and
                    <FLOAD "COMPIL;SUBRTY"> answers "DONE".

                    CACS STILL DIES DECL-VIOLATION CHTYPE after that, and it
                    is not the obvious suspects: not cacs-vs-ncacs (both fail
                    identically), and not a double load of subrty (dropping
                    the standalone FLOAD so cacs's own is the only one changes
                    nothing).  Stepping cacs.fbin object by object puts it at
                    OBJECT 21 and names the cause exactly.  cacs.fbin declares

                      <NEWTYPE AC VECTOR '<<PRIMTYPE VECTOR> <PRIMTYPE WORD>
                        <PRIMTYPE WORD> <OR <LIST [REST DATUM]> FALSE> FIX FIX
                        <OR FALSE ATOM> <PRIMTYPE WORD> <OR FALSE LIST>
                        <OR FALSE ATOM>>>

                    and then builds ALLACS out of BACKQUOTED ATOMS:

                      <SETG ALLACS <MAPF ,UVECTOR
                        <FUNCTION (N1 N2 N N+1 NAME)
                          <SETG .NAME <CHTYPE [.N1 .N2 <> 0 .N <> .N+1 <> <>]
                                              AC>>>
                        ![`A  `B  `C  `D  `E  `F  `TVP  `SP !] ...>>

                    Slots 1 and 2 are DECLed <PRIMTYPE WORD>, so `A has to
                    read as a SQUOZE WORD.  BEGIN-MHACK only installs | .  The
                    BACKQUOTE half is BOPHAC's, in BEGIN-HACK:
                      <PUT .READ-TABLE <+ <ASCII !"`> 1> ,OPCS>
                    which must be CALLED too, and MUST COME FIRST, because it
                    builds a FRESH read table (<SET READ-TABLE <SETG
                    READ-TABLE <IVECTOR 128 0>>>) and would otherwise wipe | .
                    MIT's own load files spell the pair exactly that way:
                      <BEGIN-HACK "BTB"><BEGIN-MHACK> <RSUBR-LINK <>>
                    (pcomp.load:197, xcomp.load:182).  BEGIN-HACK also FLOADs
                    BTB;NT NBIN and READBs two binary opcode tables,
                    "OPS VEC" and "OPS OVEC".

                    THE OPHACK AND ITS TABLES MUST BE ONE MATCHED SET.  With
                    9006260/btb/ophack.nbin driven from 7445's tables,
                    BEGIN-HACK answers T and <LENGTH ,OPT> is 836 -- the table
                    loads -- but EVERY lookup fails: `MOVEM, `AND and `HRLI
                    are all "OPCODE NON-EXISTANT".  A loaded-but-useless table
                    is the signature of a mismatched pair, not a missing one.
                    The corpus holds exactly TWO distinct tables: the
                    4190-byte OPS VEC/OVEC (twenty copies over ten tapes) and
                    9006260/btb/ops.bvec (5155, unique).  What works is taking
                    the OPHACK AND THE TABLES FROM THE SAME DIRECTORY --
                    7005401/btb has ophack.gbin, ops.vec and ops.ovec sitting
                    together, and with that triple

                      <TYPE `MOVEM >  ->  OPCODE!-OP!-PACKAGE

                    and THE WHOLE MODULE LIST LOADS: ... BITTST NEWREP CODGEN
                    NCACS COMCOD NPRINT ENPRIN ECDRIV GDRIVE COMFIL, with
                    <GASSIGNED? GENERATORS> and <GASSIGNED? COMPILE> both T.
                    MIT's compiler builds on the era machine out of MIT's own
                    per-module binaries.

                    ONE LAST THING STANDS BETWEEN THAT AND THE EXPERIMENT.
                    ECDRIV is what defines COMPILE, and it only loads once the
                    ITS-VERSIONED files are staged under names the OPEN chain
                    tries: ncompi carries ecdriv.8, enprin.2, encomf.4 and
                    jobass.5, and "ECDRIV 8" matches none of FBIN/NBIN/bare,
                    so each needs a bare and a .fbin copy.  But CALLING it
                    still fails:

                      <GASSIGNED? COMPILE>  ->  T
                      <TYPE ,COMPILE>       ->  UNASSIGNED-VARIABLE COMPILE GVAL
                      <COMPILE ZQ>          ->  UNBOUND-VARIABLE COMPILE VALUE

                    -- GASSIGNED? and GVAL disagreeing means they are reaching
                    DIFFERENT ATOMS, and walking the path says so outright:

                      <MAPF ,LIST <FUNCTION (O "AUX" A)
                        <COND (<SET A <LOOKUP "COMPILE" .O>>
                               (.A <GASSIGNED? .A>)) (ELSE <>)>> .OBLIST>
                      -> ((COMPILE #FALSE ()) (COMPILE!-CC!-PACKAGE T) #FALSE ())

                    The three-oblist path carries an UNASSIGNED COMPILE on
                    ICC, which is the one a bare read finds, and the REAL one
                    is COMPILE!-CC!-PACKAGE.  1comp.load's epilogue
                    <INSERT <REMOVE COMPILE> <ROOT>> moves the WRONG one
                    (it answers COMPILE!- and ,COMPILE is still unassigned
                    after <ENDPACKAGE>).  NAME THE ATOM AND IT RUNS:
                    <COMPILE!-CC!-PACKAGE ZQ> gets into the driver.

                    WHAT IS LEFT IS THE DRIVER'S SPECIAL ENVIRONMENT, and it
                    wants doing faithfully rather than by stubbing.  This
                    ECDRIV's COMPILE takes ONE argument (the 9-argument form
                    pcomp.55save accepts is TOO-MANY-ARGUMENTS here, which is
                    itself a revision difference worth noting) and reads a
                    chain of SPECIALs its caller is expected to bind:

                      VERBOSE     <SET VERBOSE <>> is enough
                      TIME-STR    a FUNCTION, not a string (NON-APPLICABLE-
                                  TYPE if bound to one), and it must return a
                                  STRING or the <STRING ...> around it fails
                      TIME-DIF    likewise
                      GC-CHN      AND HERE STUBBING STOPS WORKING.  Neither
                                  <SET GC-CHN <>> nor the !-CC!-PACKAGE
                                  spelling helps: the path shows GC-CHN only
                                  on ICC, the SET succeeds, and COMPILE still
                                  says UNASSIGNED-VARIABLE GC-CHN LVAL -- so
                                  COMPILE binds it as its OWN AUX with no
                                  value and shadows anything outside.

                    None of TIME-STR, TIME-DIF or GC-CHN is defined by any
                    fbin or nbin in ncompi, and none is a GVAL after the
                    libraries load, so they belong to a driver environment
                    (ECOMFI/COMFIL's batch path, or ECDRIV's own REP) that has
                    to be entered rather than simulated.

                    RUN THE COMPILER INTERPRETED INSTEAD -- IT IS THE BETTER
                    ROUTE, AND IT IS THE ACTUAL EXPERIMENT.  The fbin build
                    was only ever a proxy: what the question needs is OUR
                    compil/*.mud on both sides, so that the engine is the only
                    variable.  Loading the SOURCES on the era sidesteps every
                    wall above -- no PCODE, no RSUBR-ENTRY, no pure database,
                    no fbin-vintage question -- and it dissolves the
                    driver-SPECIAL problem outright, because OUR cdrive.mud
                    binds VERBOSE and friends as its own AUXes rather than
                    expecting a caller to supply them.  GC-CHN is an artifact
                    of MIT's compiled ECDRIV specifically.

                    Two things carry over and are NOT optional: the six-char
                    ITS names, and <BEGIN-HACK "BTB"> then <BEGIN-MHACK> --
                    the sources use both reader macros too (cacs.mud writes
                    <INSTRUCTION `MOVEM ...>).

                    AND THE ERA'S PACKAGE SYSTEM DEMAND-LOADS OUR TREE.  An
                    earlier <USE "NPRINT"> answering PACKAGE NOT-FOUND was a
                    false negative -- it failed only because <SNAME "COMPIL">
                    had not been set.  With the sname right, FLOADing one
                    module pulls its whole dependency cone by itself: CUP's
                    USE line prints
                      /COMCOD /CACS /CODGEN /STRGEN /SPCGEN /COMTEM /CARGEN
                      /CONFOR /MAPGEN /NEWREP /MMQGEN /BUILDL /BITSGEN ...
                    so the hand-computed topological order (from the modules'
                    own <USE> lists, era_build.py's sibling era_source.py,
                    both removed 2026-09-10 -- tools/README.md) is a
                    belt-and-braces measure rather than a requirement.

                    WHERE IT STOPS, AND WHY -- THE ERA SAYS SO ITSELF.
                    NPRINT, COMPDEC, ADVMES, ADVMSS and CHKDCL each load
                    "DONE", then the guest dies partway through the next
                    module's USE cascade.  apsim's STDERR, which this harness
                    had been sending to DEVNULL, carries the verdict:

                      apsim: the program exited asking its superior for:
                      FATAL ERROR AGC--NO CORE AVAILABLE TO SATISFY REQUESTS

                    AGC is MDL's garbage collector: the job ran out of CORE.
                    <BLOAT> with no arguments confirms how little there is --
                    free storage reads 2098, 3838, 2852, 1866, 1739 words
                    after each of those five modules.  COMCOD alone, in a
                    FRESH image with only the five prologue modules loaded,
                    kills it in three seconds after pulling fifteen packages
                    (/CACS /COMPDEC /NPRINT /CHKDCL /CODGEN /STRGEN /SPCGEN
                    /COMTEM /CARGEN /CONFOR /MAPGEN /CUP /NEWREP /MMQGEN
                    /BUILDL), so it is not cumulative across the whole list.

                    Raising the ITS ceiling does NOT help: APSIM_ITS_MEMT
                    (apsim's override for the .RMEMT/.SMEMT SUSET) at 262143
                    and at 0777777 both die identically.  The limit is inside
                    MDL, not ITS.  And <BLOAT 200000 10000 200 3000 200>
                    answers 193298 yet dies in the same place, so the failing
                    request is not simply "more total words".

                    THE HONEST READING: interpreted MDL is far bulkier than
                    compiled RSUBRs, and this image cannot hold the compiler
                    that way -- which is precisely why MIT shipped glued
                    binaries and never loaded it from source.  pcomp.55save
                    RESTOREs a whole compiler into the same machine happily.

                    AND <BLOAT> IS NOT HOW YOU GET ROOM.  Measured:
                      <BLOAT>                        8454
                      <BLOAT 200000 10000 200 3000 200>   193298
                      <BLOAT>                      193252   -- grew
                      <GC>                            107   -- ALL GIVEN BACK
                      <BLOAT>                        8948
                    The first garbage collection hands the growth straight
                    back, which is why adding BLOAT to the prologue moved the
                    failure by one module and no further.  <GC n> is the one
                    that sticks -- it sets the MINIMUM FREE every later GC
                    preserves:
                      <GC 100000>  then <BLOAT> -> 99700, and <GC> -> 99700
                    Worth knowing for any era harness, not just this one.

                    IT STILL DOES NOT FIT.  The ceiling is 206192 words --
                    <GC 230000> and <GC 250000> both settle there -- and with
                    <GC 205000> giving 205168 free, CUP's fifteen-module USE
                    cascade still ends in AGC--NO CORE.  So the source route
                    is closed on measurement, not on suspicion.

                    NOR CAN THE ERA'S OWN COMPILER BE INSTRUMENTED IN PLACE.
                    Its internals ARE reachable by name on ecomp --
                      <GASSIGNED? SPEC-STOREV!-ICC!-CC!-PACKAGE>   T
                    and the same for CURRENT-AC-STATE, STOREV, SET-GEN,
                    MERGE-SINGLE-RETURN, SAVE-STATE and EMIT -- but
                    REDEFINING them changes nothing: wrappers on SPEC-STOREV
                    and on STOREV as a control both installed cleanly, ZS
                    compiled 40/40, and NEITHER fired.  ecomp's RSUBRs are
                    linked directly, so a GVAL redefinition never reaches
                    them.  (Build the markers at RUN time -- <PRINC <STRING
                    "@" "@SS ">> -- or the SETG's own printed FUNCTION text
                    matches the grep and fakes a hit.)

                    THREE MIT IMAGES, NOT ONE -- AND TWO OF THEM ARE US.
                    9006255/mudsav carries THREE archived compilers, not just
                    the pcomp.55save this oracle had always restored:
                    pcomp.55save (482065), ecomp.55save (509598) and
                    npcomp.55save (509584).  Restoring each and compiling the
                    same two programs (tools/era_saves.py) costs seconds and
                    settles more than the whole fbin build attempted:

                      pcomp    ZQ 15/15    ZV3 56/54   "DONE"
                      ecomp    ZQ 14/14    ZV3 55/55   "DONE"
                      npcomp   ZQ 14/14    ZV3 55/55   "DONE"

                    ALL THREE COMPILE ZV3.  And ecomp's and npcomp's ZQ is
                    BYTE-IDENTICAL TO OURS -- the same sixteen words, the
                    200113000000 MOVE 2,0(11) included -- while pcomp is the
                    one carrying the extra MOVE 1,0(11) / MOVE 2,1.

                    So the AC1-vs-AC2 difference this file spent several
                    rounds on IS NOT THE CAUSE, and "the era routes the bare
                    splice through AC1" was a fact about ONE image out of
                    three.  ecomp makes exactly our register choice, emits
                    exactly our code for the isolation, and still takes ZV3.
                    RETRACTED.

                    What it leaves is much better than what it took away.
                    Our codegen matching two of MIT's three archived images
                    byte-for-byte is strong evidence the engine is faithful
                    where it can be checked -- and ecomp/npcomp are now the
                    RIGHT reference to diff ZV3's compile against, being the
                    ones that agree with us everywhere else.

                    A SIX-SHAPE BATTERY, ecomp against EC_RAW (MIT's ncompi
                    fbins on OUR engine), comparing CODE VECTORS word for
                    word -- tools/era_saves.py and the scratchpad's
                    pymdl_batt.py:

                      ZQ   <SET SLOTS (!.SLOTS)>        16 = 16  IDENTICAL
                      ZR   <SET SLOTS (1 !.SLOTS)>      19 = 19  IDENTICAL
                      ZS   MAPF + free SET              42 | 43  one word
                      ZT   two exits, "OPTIONAL"        38 = 38  TWO BITS
                      ZV4  the passing full shape       61 = 61  TWO BITS
                      ZV3  the failing full shape       58 | RAISED

                    The ZT/ZV4 difference is remarkable for how small it is:
                    the vectors are the same LENGTH and agree everywhere
                    except words 10 and 11, which differ by exactly one bit
                    each --

                      era   400015000016   400015000014
                      ours  000015000016   000015000014

                    -- bit 0o400000000000, in two DATA words sitting right
                    after the entry JRST.  And the three shapes that differ
                    that way (ZT, ZV4, ZV3) are exactly the ones with
                    "OPTIONAL" arguments, ZV3 being the failure.

                    It is NOT the type primitives.  Asked directly, both
                    stacks give identical TYPE-C codes (LIST 11, FIX 1, ATOM
                    39, FORM 12, VECTOR 21, TUPLE 34, STRING 38, SUBR 5,
                    FUNCTION 14, FALSE 17, CHARACTER 3) and identical TYPE-W
                    words (<TYPE-W LIST> is 0o13000000 on both).

                    AND IT MINIMISES TO FOUR LINES.  A four-shape pair pins
                    it to "OPTIONAL" alone:

                      ZN   (A)                        16 = 16  IDENTICAL
                      ZOT  (A "TUPLE" TU)             13 = 13  IDENTICAL
                      ZO   (A "OPTIONAL" (B <>))      29 = 29  words 10,11
                      ZO2  (A "OPTIONAL" (B 1))       29 = 29  words 10,11

                    -- and ZO and ZO2 differ in the SAME two words with the
                    SAME values whatever the default or the DECL:

                      era   400015000016   400015000014
                      ours  000015000016   000015000014

                    So it is the OPTIONAL binding's two-word descriptor, and
                    nothing about the argument's value or type.
                    comcod.mud:886 shows the shape it belongs to:

                      <DEFINE REFERENCE:UNBOUND ()
                        <DATUM UNBOUND
                          <ADDRESS:PAIR '<TYPE-WORD!-OP UNBOUND> '[-1]>>>

                    DISASSEMBLED, the two words are not obviously data:

                      era   400015000016   op=400 x=15 y=000016
                      ours  000015000016   op=000 x=15 y=000016

                    -- our OPCODE FIELD IS ZERO with the operands intact,
                    which LOOKS like the signature of an unresolved assembler
                    symbol (the same shape as the UNDEFINED SYMBOL holes
                    described below).  IT IS NOT; see CLOSED, below.  The
                    opcode was never resolved from anything, it was written
                    literally, and our source lineage is the one that stopped
                    writing it.  BUT THE COMPILED FUNCTION RUNS ANYWAY.  Called
                    on our engine, compiled ZO answers (1 2 3) for both
                    <ZO (1 2 3)> and <ZO (1 2 3) 9>, matching the interpreted
                    definition, so those words are data or unreached and the
                    missing bit is NOT fatal here.  Whether it bears on ZV3's
                    compile-time death is unproven -- do not assume it does.

                    WHAT THE TWO WORDS ARE.  Lining the emit stream up
                    against the code vector, words 10 and 11 come from emits
                    of the bare forms <ZO0!-TMP> and <ZO1!-TMP> -- the ENTRY
                    VECTOR for the optional dispatch, whose entries are
                    declared four emits later by
                      <INTERNAL-ENTRY!-OP ZO1!-TMP 1>
                      <INTERNAL-ENTRY!-OP ZO0!-TMP 2>
                    (the one- and two-argument entries).  So the missing bit
                    is a flag on an ENTRY-VECTOR word, which is consistent
                    with the function still running: our emulator dispatches
                    on those entries without needing it.

                    CLOSED 2026-09-07, AND IT WAS THE SOURCE AGAIN.  The bit
                    is the OPCODE SETZ -- <SETG!- SETZ #OPCODE *400000000000*>
                    at mdllib/op.mud:198 -- and codgen's ARGS-TO-ACS is
                    supposed to write it:

                      <REPEAT ()
                        <AND <EMPTY? <REST .INAME>> <LABEL:TAG .TG>>
                        <EMIT <INSTRUCTION `SETZ <1 .INAME>>>     <-- `SETZ
                        <AND <EMPTY? <SET INAME <REST .INAME>>> <RETURN>>>

                    Ours emitted the bare tag.  Over the 12 archived copies
                    (7 distinct revisions), TEN write `SETZ; the two that do
                    not are 9005201/compil/codgen.160 and our own
                    7005458/xcompi/codgen.1.  The ITS version numbers date it
                    -- codgen.160 lacks it, 7005401's codgen.178 has it -- so
                    it was added between the two and xcompi branched from
                    before.  2100099/mdl/comp/codgen.mud.8, the CLOSEST
                    revision to ours in the whole archive (43 differing
                    lines), has it.

                    CONFIRMED A SECOND TIME, INDEPENDENTLY (2026-09-07), by an
                    artifact the apsim oracle never touches: MIT's own ncompi
                    FBINS, executed on this emulator under EC_RAW, compile ZO
                    to an entry vector of 400015000016 / 400015000014.  Two era
                    compilers that never see each other -- ecomp.55save on
                    apsim, and the tape's compiled codgen on our PDP-10 -- both
                    write the bit.

                    AND WHAT LOOKS LIKE A CONTRADICTION IS NOT.  Scanning the
                    tape's own machine code finds the OPPOSITE: all 129
                    optional-entry sites, 332 words, identical on both MDL 55
                    tapes, have opcode ZERO.  Both hold, because A TAPE BLOCK
                    IS THE OUTPUT OF THE GENERATION BEFORE THE COMPILER IT
                    CONTAINS.  codgen's SOURCE writes `SETZ; the binary codgen
                    lives in was built by an earlier codgen that did not.
                    Anyone diffing generated code against a tape binary needs
                    this -- a difference there can mean the engine, the source
                    revision, OR a generation gap, and the third is invisible
                    unless you run the tape's own compiler against the tape's
                    own code.  tools/era_tape_diff.py folds it.

                    The vote is not what settles it.  The MDL 55 ECOMP binary
                    emits the bit, so restoring it is what makes us agree with
                    the compiler that actually ran.  Measured after:

                      ZN   (A)                        16 = 16  IDENTICAL
                      ZOT  (A "TUPLE" TU)             13 = 13  IDENTICAL
                      ZO   (A "OPTIONAL" (B <>))      29 = 29  IDENTICAL
                      ZO2  (A "OPTIONAL" (B 1))       29 = 29  IDENTICAL
                      ZV3  the failing full shape     58 = 58  IDENTICAL

                    -- ZO's body, which this record never wrote down, is `.A`;
                    that is what gives 29.  ZN and ZOT are the control: they
                    have NO entry vector, so a fix that merely sprayed the bit
                    would show up there.  Pinned by
                    tests/test_optional_entry_vector.py, and the change is IN
                    codgen.mud with its diff in compil/CHANGES.md.

                    THE STANDING LESSON, now twice running.  Every byte-level
                    divergence from MDL 55 chased to the end has been OUR
                    SOURCE REVISION, not the engine: W5's missing
                    <PUT .PTR ,CSTORED-SLOT T> (10 of 11 revisions have it),
                    and now this (10 of 12).  Both times the xcompi lineage
                    was the outlier, which is what the tape audit predicted
                    and what makes era_source_outliers.py worth running before
                    suspecting the interpreter.

                    AND WHAT ELSE THE DIFF TURNED UP, recorded as a LEAD and
                    deliberately NOT changed.  Our codgen differs from
                    2100099's -- the closest archived revision -- in four
                    places.  One was the SETZ.  Two are pure PPRINT layout and
                    a spelling (INCONSISTENCY / INCONSISTANCY, in a MESSAGE).
                    The fourth is real: LADDR's NNTSLTS tail, where 2100099
                    guards the <REST .NNTSLTS ...> arm

                      (<AND <TYPE? <ADDR-SYM .S> FIX>
                            <G=? <CODE-SYM .S> 6>
                            <L=? <CODE-SYM .S> 9>
                            <N=? <ACS <3 .FRMS>> '(STACK)>>
                       <REST .NNTSLTS <- <LENGTH .NNTSLTS> 1>>)
                      (ELSE '(0))

                    where ours takes that REST unconditionally.  Unlike SETZ
                    this is NOT a majority: of eight revisions surveyed, five
                    guard and three do not, and the split does not follow the
                    SETZ split (9004499 has SETZ and the bare arm).  No era
                    BINARY has been shown to disagree with us here, so there
                    is nothing to restore TO -- a vote alone is not evidence.
                    Whoever finds a shape where the guard changes the emitted
                    code should measure it against ecomp before touching it.

                    AND THE OTHER DIFFERENCE IS MORE INTERESTING THAN THE BIT.
                    ZS -- MAPF with a free SET, which is ZV3's inner shape
                    without the OPTIONAL or the second exit -- is where we
                    emit ONE WORD MORE than ecomp, and every later address
                    shifts by one.  Aligned, the vectors agree through word
                    27 and then:

                      era   26 202113777776  27 200113000000  28 550102000000
                      ours  26 202113777776  27 200113000000  28 202113777776
                                                              29 550102000000

                    WE EMIT 202113777776 -- MOVEM 2,-2(13) -- TWICE.  A
                    DUPLICATED STORE.  It reproduces identically for all
                    three ZS variants (free SET of .X, of 1, and of a bare
                    .X), so it is the MAPF-with-free-SET shape and not the
                    value being stored.  The stores in that region are
                    #TOKEN [8 ...] entries -- STORE:TVAR, expanded later by
                    EXP-MAC (cup.mud) -- so that expansion is where to look.

                    AND CHASED, IT LANDS IN ZV3'S OWN REGION.  Logging every
                    <PUT sym ,STORED v> beside the stores shows SLOTS marked
                    stored and then UN-marked, which forces the second store:

                      63 PUT-STORED SLOTS <- <>
                      64 emit       #TOKEN [STORE:VAR ...]   first store
                      65 PUT-STORED SLOTS <- T
                      68 PUT-STORED SLOTS <- <>              CLEARED
                      69 PUT-STORED SLOTS <- <>
                      70 emit       #TOKEN [STORE:VAR ...]   THE DUPLICATE

                    The MDL backtrace names both clears.  The last is inside
                    SPEC-STOREV (newrep.mud:879), whose body is

                      <AND <NOT .STORED>
                           <MAPF <> ,SEMIT <PROG (...)
                                 <PUT .SYMT ,STORED <>>
                                 <STOREV .SYMT> ...>>>

                    -- it re-stores precisely because its STORED ARGUMENT is
                    false.  And that argument comes from the clear just
                    before it, <PUT .SYMT ,STORED <CSTORED-SLOT .CP>> in
                    MERGE-SINGLE-RETURN's ELSE arm.  So THE SAVED RETURN
                    STATE RECORDED STORED AS FALSE where the era's records
                    true, and everything downstream follows.

                    That slot is written by CURRENT-AC-STATE (newrep.mud:590),
                    and it is not a plain copy of STORED:

                      <COND (<STORED .SYMT>
                             <OR <NOT <TYPE? <NUM-SYM .SYMT> LIST>>
                                 <NOT <1 <NUM-SYM .SYMT>>>
                                 <L? <LENGTH <NUM-SYM .SYMT>> 2>
                                 <2 <NUM-SYM .SYMT>>>)>

                    so it answers <> only when NUM-SYM is a LIST whose first
                    element is true, whose length is at least 2, and whose
                    second element is false.  NUM-SYM is COMPOSIT-TYPE's slot
                    under another name (compdec.mud:639).

                    MEASURED, AND IT IS NOT THE NUM-SYM CLAUSES.  At BOTH
                    snapshots SLOTS reads STORED=<> with NUM-SYM the ATOM T,
                    so the COND's TEST fails and the OR never runs.  SLOTS is
                    simply not marked stored when the snapshot is taken, and
                    the question moves one step further back again.

                    ONE STEP FURTHER BACK: SET-GEN.  The first clear is
                      <PUT .SYM ,STORED .STORE-SET>        (codgen.mud:1686)
                    the last line of SET-GEN, where STORE-SET is a SPECIAL
                    that SET-GEN binds to <> in its own AUX list and expects
                    the value's generation to raise.  IT IS SET IN EXACTLY
                    TWO PLACES IN THE WHOLE COMPILER --

                      cargen.mud:124   the direct-store arithmetic path
                      strgen.mud:1038  strgen's STAY-MEM path

                    -- and NEITHER fires for a LIST-BUILD value, which is
                    what <SET SLOTS (.X !.SLOTS)> is.  So STORE-SET stays <>,
                    STORED goes <>, CSTORED-SLOT records <>,
                    MERGE-SINGLE-RETURN clears it, and SPEC-STOREV re-stores.
                    That chain is complete on OUR side and every link is
                    measured.

                    SEQUENCING VS MISSING STORE-SET, DISCRIMINATED.  Hold the
                    loop shape fixed (MAPF with a free SET) and vary only the
                    SET's VALUE, so that different generator paths run:

                      ZA  <SET SLOTS (.X !.SLOTS)>   LIST-BUILD   +1 word
                      ZB  <SET SLOTS <REST .SLOTS>>  structure    +1 word
                      ZC  <SET SLOTS .FRM>           plain LVAL   +1 word
                      ZD  <SET N <+ .N 1>>           arithmetic   +0

                    ZD IS THE ONE THAT AGREES, and arithmetic is exactly the
                    path that DOES <SET STORE-SET T> (cargen.mud:124).

                    *** BUT THIS DOES NOT DISCRIMINATE, AND THE CONCLUSION
                    FIRST DRAWN FROM IT IS RETRACTED. ***  ZD agreeing says
                    only that a variable already marked STORED is not
                    re-stored -- which BOTH hypotheses predict.  It does not
                    rule sequencing out.

                    And the corpus rules out the reading it was used for.
                    "ecomp must set STORE-SET somewhere we do not" is FALSE:
                    every archived tree sets it in exactly the same two
                    places we do --

                      mitdata7202/compil  2   cargen.mud.1  strgen.mud.2
                      1100482/compil      2   cargen.mud.1  strgen.mud.2
                      100332/compil       2   cargen.mud.1  strgen.mud.2
                      7005458/xcompi      3   two cargen revisions + strgen
                      ours                2

                    -- so no revision raises STORE-SET more widely, and the
                    earlier claim that this is "a SOURCE difference, not an
                    engine defect" is NOT supported by anything measured.

                    THE ORDERING, MEASURED.  Logging the snapshots beside the
                    stores places every event:

                      31 SNAPSHOT (via RETURN-UP)
                      59 SNAPSHOT (via AGAIN-UP)     both BEFORE any store
                      68 emit STORE:VAR              the first store
                      69 PUT-STORED SLOTS <- T
                      72 SPEC-STOREV stored-arg=<>   re-store #1
                      75 emit STORE:VAR              THE DUPLICATE
                      79 SPEC-STOREV stored-arg=<>   re-store #2

                    Both snapshots record STORED=<> CORRECTLY -- SLOTS really
                    is unstored at that point in the generated code.  The
                    duplication is that SPEC-STOREV RUNS TWICE, once for each
                    saved state (the AGAIN state and the RETURN state, taken
                    at AGAIN-UP and RETURN-UP), and each call takes its STORED
                    argument from ITS OWN snapshot:

                      <AND <NOT .STORED> ... <STOREV .SYMT>>

                    so the second call cannot see that the first has just
                    stored the variable -- the symbol's live STORED flag, set
                    T at 69, is not what the guard consults.

                    So the era either reaches LOOP-RESTORE with one such saved
                    entry rather than two, or its second entry carries
                    CSTORED-SLOT=T.  Which of those, and why, is not
                    measurable without instrumenting a compiler on the era
                    side.  The engine-versus-revision question stays OPEN here,
                    exactly as the round-14 retraction left it.

                    *** AND IT IS NOT A REDUNDANT STORE.  IT IS A
                    MISCOMPILATION. ***  Calling the result settles what
                    counting words could not:

                      <W5 (1 2 3) ()>   interpreted        (3 2 1)
                                        era, ecomp-compiled(3 2 1)
                                        ours, compiled     (3)

                    Disassembled, our extra word is a VERBATIM REPEAT of
                    word 26, and it lands one instruction too late:

                      24  MOVEM 2,0(13)      save the list across the call
                      25  PUSHJ 17,-16201    <SET A (.X !.A)>
                      26  MOVEM 2,-2(13)     store the result -- A's slot
                      27  MOVE  2,0(13)      reload AC2 with the LIST
                      28  MOVEM 2,-2(13)     OURS: store AC2 -- now the list
                      29  HRRZ  2,0(2)       advance
                      30  JUMPN 2,13(15)     loop
                      31  MOVE  2,-2(13)     exit: load A

                    The token is identical both times; the MACHINE STATE is
                    not, because 27 has already clobbered AC2.  So A's slot
                    ends each iteration holding the loop pointer, and the
                    function returns the last cell.  Every other difference
                    in the 43 words is an address past 28 shifted by one --
                    words 8, 12, 14, 20 and 31, all of them +1, and nothing
                    else.  The ANSWER is a far cheaper and sharper oracle
                    than a byte diff, and it should have been the first test.

                    THE TWO STORES COME FROM TWO DIFFERENT ROUTINES, not from
                    two entries of one list.  PROG-REP-GEN (newrep.mud:425)
                    ends

                      <LOOP-REPEAT .LOOPVARS .AGAIN-ST>
                      <LOOP-RETURN .RETURN-ST>

                    and instrumenting STOREV with the live MDL frame stack
                    (interp._frames) names both paths:

                      #1  LOOP-REPEAT > LOOP-RESTORE > STORE-SAVED-ACS
                                      > SPEC-STOREV      the AGAIN state
                      #2  LOOP-RETURN > MERGE-SINGLE-RETURN
                                      > SPEC-STOREV      the RETURN state

                    -- and each SEMITs at its own SAVED-CODE:PTR, which for
                    W5 are two points INSIDE the loop body, 26 and 28.  The
                    <PUT .SYMT ,STORED <>> that lets the second through is
                    SPEC-STOREV's own (newrep.mud:886), by design: it clears
                    the live flag so STOREV cannot refuse, and its only guard
                    is the STORED it was PASSED, from its own snapshot.

                    NEITHER STORE IS KILLABLE, AND THAT IS THE MECHANISM THE
                    ERA HAS AND WE DO NOT REACH.  A STORE:VAR token carries a
                    NAME, and CHECK:VARS/CLEAN-AC delete a store later by
                    <KILL-STORE name> (cacs.mud:637,645,660).  The name comes
                    from GET-NUM-SYM (cacs.mud:832), which mints a
                    <MAKE:TAG "VAR"> only when <NUM-SYM .SYM> is a LIST whose
                    first element is true, and answers the bare ATOM T
                    otherwise.  Both of W5's emitted tokens read

                      #TOKEN [4 T #ADDRESS:C (<- -1 ,FRM1!-TMP> ...) ...]

                    -- NAME = T, so no KILL-STORE can ever name them.
                    SMASH-NUM-SYM sets NUM-SYM to the LIST (T) (cacs.mud:846);
                    CLEANUP-SYMT sets it to the ATOM T (newrep.mud:893); and
                    PROG-START-AC calls SMASH-NUM-SYM only for symbols that
                    are IN AN AC at loop entry (newrep.mud:315, over
                    <CLEAN-AC .AC> across ,ALLACS).  A is a bound argument
                    living in a temp slot at that moment, so it is not one.
                    Whether the era tags A there, or never emits the second
                    store at all, is still not measurable from outside -- but
                    the tag is the machinery the question should be asked of
                    next, and it was not on the table before.

                    EC_RAW CANNOT DISCRIMINATE THIS, AND HAS A FAILURE OF ITS
                    OWN.  Staged properly -- stage() and THEN stage_fbins(),
                    35 fbins wrapped -- MIT's own ncompi binaries on our
                    engine get W5 wrong too, and W1 and W4 with it:

                                    default          EC_RAW
                      W1  era 19    19  (1 9)  OK    16  #LOSE  WRONG
                      W2  era 32    32  (9)    OK    32  (9)    OK
                      W3  era 43    43  (9)    OK    35  (9)    OK
                      W4  era 24    24  (1 9)  OK    21  #LOSE  WRONG
                      W5  era 42    43  (3)  WRONG   34  #LOSE  WRONG

                    W1 fails alone in a fresh image, so it is not the
                    memory-pressure shape.  Raw mode breaks two functions the
                    default build compiles BYTE-IDENTICALLY to the era, and
                    its outputs are SHORTER than both -- three words short on
                    W1 and W4 -- which reads like stores being killed that
                    should have stayed, the mirror of W5's unkillable pair.
                    Since raw mode is broken on the controls, it says nothing
                    about W5; the engine-versus-revision question stays open.
                    None of this is in the 14-sample gate, which raw mode
                    still passes.

                    AND A HARNESS TRAP, THE ONE THE GATE TEST WARNS ABOUT,
                    caught live: a driver that calls EC.stage(root) alone
                    NEVER REACHES EC_RAW -- the variable is read only inside
                    stage_fbins (era_compiler.py:2085).  The scratch battery
                    that produced the "EC_RAW" word counts above had exactly
                    that bug, so what it measured was the default build under
                    another name.  Print the wrapped-fbin count or do not
                    claim the configuration.

                    THE DUPLICATE IS ONE SAVED STATE PROCESSED TWICE, and
                    W4 -- the byte-identical control, same free SET, REPEAT
                    instead of MAPF -- is what names it.  Instrumented side
                    by side:

                                              W4              W5
                      AGAIN-ST entries        1               1
                      its SAVED-RET-FLAG      <>              T
                      LOOP-RETURN's RETINFO   1 entry         2 entries
                      MERG-IT                 not called      curr=[A] new=[]
                                                              -> EMPTY (x2)
                      MERGE-RETURNS ACKEEP    [A ...]         []
                      MERGE-SINGLE-RETURN     ELSE arm        arm 1, stores

                    LOOP-REPEAT (newrep.mud:427) republishes an AGAIN state
                    onto RETURN-ST when its SAVED-RET-FLAG is set:

                      <COND (<SAVED-RET-FLAG .APTR>
                             <SET RETURN-ST (<SAVED-AC-STATE .APTR> ... T
                                             !.RETURN-ST)>)>

                    -- and it does that AFTER calling LOOP-RESTORE on the
                    same entry.  LOOP-RESTORE is what runs STORE-SAVED-ACS ->
                    SPEC-STOREV, so by then the entry has ALREADY been
                    stored: that is word 26.  LOOP-RETURN then walks RETINFO
                    and hands the very same entry to MERGE-SINGLE-RETURN,
                    which stores it a second time: word 28.  The other
                    RETINFO entry -- the MAPF's real exit state -- records
                    NOTHING in any AC (correctly: A is loaded from its slot
                    at word 31), so its MERGE-SINGLE-RETURN emits nothing,
                    and MERG-IT merging [A] against [] answers EMPTY, which
                    empties ACKEEP and puts the republished entry on arm 1
                    instead of the ELSE arm it would otherwise take.

                    W4's REPEAT sets no RET-FLAG, so nothing is republished,
                    RETINFO stays at one entry, MERGE-RETURNS keeps A in an
                    AC, and the ELSE arm runs.  One store, 24 words, byte
                    for byte the era's.

                    AND THE FLAG IS SET ON PURPOSE, BY ONE LINE.  AGAIN-UP
                    takes RET "OPTIONAL" <> (newrep.mud:387) and exactly one
                    caller in the whole compiler passes it:

                      mapgen.mud:1219  <AGAIN-UP .INRAP <AND .GMF <1? .NARG>>>
                      mapgen.mud:1228  <COND (<NOT <AND .GMF <1? .NARG>>>
                                              <BRANCH:TAG .MAPLP>)>

                    -- a ONE-ARGUMENT MAPF emits NO back-branch, because
                    REST-STRUCS' own advance-and-test is the branch (our
                    words 29 HRRZ / 30 JUMPN).  So its AGAIN point and its
                    exit are the SAME PLACE, and flagging that state as a
                    return is correct.  W4's REPEAT reaches AGAIN-UP through
                    newrep.mud:121 with one argument, so RET is <>.  That is
                    the whole difference between the two functions, and it is
                    by design in both.

                    SO THE WHOLE QUESTION IS NOW ONE LINE: should an AGAIN
                    state that LOOP-RESTORE has already stored be stored
                    again when LOOP-REPEAT republishes it as a return?  Note
                    LOOP-REPEAT does adjust the republished entry's CODE:PTR
                    (the <MAPR ...> that stops at .REST-CODE-PTR), so the
                    design clearly intends the copy to be handled at a
                    DIFFERENT code point -- but STORE-SAVED-ACS never sees
                    the RET flag that LOOP-RESTORE is passed, and nothing
                    writes CSTORED-SLOT back into the state it just stored,
                    so the republished copy cannot know.  Nothing in
                    LOOP-RESTORE empties .ACS either -- MOVE-AROUND-ACS and
                    GET-ACS-FROM-STACK both work on LPV, not ACS -- so the
                    republished entry still names A in AC1 and AC2, measured.
                    That is where to look next, and it is a much smaller
                    question than "MAPF differs".

                    *** ANSWERED, AND IT WAS NEVER AN ENGINE BUG. ***  The
                    question above -- "should an AGAIN state that LOOP-RESTORE
                    has already stored be stored again" -- is answered NO by
                    every revision in the archive except ours.  Their
                    STORE-SAVED-ACS ends the clause with one more line:

                      <SPEC-STOREV .SYMT .CINAC <CSTORED-SLOT .PTR>>
                      <PUT .PTR ,CSTORED-SLOT T>)>       <-- ours lacks this

                    so the republished copy READS CSTORED-SLOT as T, and
                    SPEC-STOREV's <AND <NOT .STORED> ...> short-circuits.
                    Staged in (era_compiler.stage(), same precedent as
                    RET-TMP-AC), W5 compiles to 42 WORDS and answers (3 2 1)
                    -- the era's own count and the era's own answer.  W1-W5
                    are now all byte-identical to MDL 55.

                    IT DOES NOT FIX PRE-ALLOC-VAR.  ZV3 still dies
                    TOO-FEW-ARGUMENTS-SUPPLIED.

                    HOW IT WAS FOUND IS THE PART WORTH KEEPING, because this
                    arc had no way to reach it.  Every comparison here has
                    been our compiler against an era TRANSCRIPT -- five
                    hand-written W cases and ZV3 -- and every one of them
                    conflates two questions: is our ENGINE wrong, or is our
                    SOURCE a different program?  MIT's tape fbins settle the
                    second one directly.  9006255/ncompi carries 38 compiled
                    modules, and every RSUBR and RSUBR-ENTRY in them holds
                    the NAME and #DECL of a function MIT compiled -- ~780
                    signatures, free, with no compiler in the loop.

                      tools/era_source_audit.py     names + signatures vs the
                                                    binaries
                      tools/era_source_outliers.py  bodies vs every tape,
                                                    reporting where OURS is
                                                    in the minority

                    WHAT THE AUDIT SAYS, and it is not comfortable: of the
                    ten candidate source tapes, OURS IS THE WORST MATCH to
                    the binaries MIT shipped.

                      100332/compil       0 signature mismatches
                      1100482/compil      0
                      mitdata7202/compil  0
                      9002206/compil      0
                      7445/compil         2
                      2100099/mdl/comp    2
                      100159, 7005401     3
                      7005458/xcompi      5
                      OURS                6   BBLT LVAL-UP PASS:1
                                              PUSH-STRUCS SUB-CASE-1/2

                    The tree was assembled for COHERENCE -- one tape, 41 of
                    43 files byte-identical to 7005458/xcompi (era_compiler.py
                    line 216) -- and never checked against a binary.  xcompi
                    is the outlier lineage: LVAL-UP's "OPTIONAL" argument is
                    in ten archived newreps and absent only from xcompi's
                    three and ours; PUSH-STRUCS' fifth argument NONO is in
                    fourteen mapgens and absent only from xcompi's three and
                    ours.  The four perfect tapes are no free lunch -- they
                    carry ~690 names to our 877, so a wholesale swap trades
                    fidelity for coverage, which is why this is a repair and
                    not a re-import.

                    *** THAT TABLE IS UNCONTROLLED, AND THE 6 IS INFLATED. ***
                    Two objections, both fair, and the corrected measurement
                    is below.

                    ERA.  The archived tapes are undated snapshots and a
                    majority across them is not evidence about release 55 --
                    it is evidence about which tapes survived.  ONLY TWO
                    TAPES CARRY MDL 55 MATERIAL AT ALL: 7005458 and 9006255,
                    and nothing else in the archive has a .55save, a ts.mud55
                    or a squoze.tab55.  So score against BINARIES, and only
                    against those two.

                    COVERAGE.  A tape sharing 596 names with the reference
                    has fewer chances to mismatch than one sharing 746.
                    Score every candidate on the SAME name set.

                    CONTROLLED FOR BOTH -- 75 names common to all twelve
                    candidates, against each 55-era binary set, same answer
                    from both:

                      eight tapes             0
                      100159, 7005401         1   DO-FUNNY-MAPRET
                      7005458/xcompi, OURS    2   LVAL-UP PUSH-STRUCS

                    The RANKING survives; the size does not.  Ours is still
                    last, by two functions rather than six, and both of them
                    are on W5's own path.

                    AND THE TAPE QUESTION HAS A CLEAN ANSWER: no, we are not
                    taking source from the tape the reference binaries came
                    from, and we could not.  9006255 carries NO source at all
                    -- 48 fbin, 5 nbin, zero .mud.  7005458 carries both, and
                    it is where our tree came from, so our source and a 55-era
                    binary set DO sit on one tape.  They still disagree:
                    audited against 7005458's OWN ncompi, our source
                    mismatches BBLT, LVAL-UP, PASS:1 and PUSH-STRUCS.  So
                    xcompi is not the source that built ncompi even on its own
                    tape -- consistent with the x, for experimental -- and
                    the two tapes' ncompi are DIFFERENT BUILDS: 11 fbins
                    differ between them, among them newrep, mapgen, comsub,
                    cacs, chkdcl and codgen, exactly the files at issue.

                    NONE OF WHICH TOUCHES THE W5 RESULT, because that one was
                    never a vote.  ecomp.55save, pcomp.55save, npcomp.55save,
                    ts.mud55 and squoze.tab55 are BYTE-IDENTICAL between the
                    two 55 tapes, and the oracle that answered W5 with 42
                    words and (3 2 1) IS that shipped MDL 55 compiler.  The
                    repair moves our source toward release 55's own behaviour;
                    there is no danger of drifting into a later compiler here,
                    because the target is the 55 save itself.

                    TWO INSTRUMENT FAULTS CAUGHT WHILE BUILDING IT, both of
                    the kind that manufacture findings:
                      * <DEFINE NAME ACT (...)> -- an ACTIVATION atom between
                        the name and the argument list -- was unparsed, so
                        ARITH-GEN, ABS-GEN, FUNC-ANA, VARS and FLUSH-COMMONS
                        were reported "defined nowhere in our source".
                      * slicing a body "from this DEFINE to the next" glues
                        on whatever top-level text follows.  cacs' SAVE-STATE
                        -- the function this arc has spent the most rounds
                        on -- was reported a 1-vs-8 outlier purely because
                        the <SETG SS-SYM-SLOT 1> run after it sits elsewhere
                        in our file.  It is NOT an outlier.  Extract the
                        balanced form.

                    A ROW IN THE OUTLIER LIST IS A LEAD, NOT A FINDING: our
                    tree is a coherent 1980-81 snapshot and the archive spans
                    a decade, so most of the 132 minority bodies are just
                    being LATER.  What earned STORE-SAVED-ACS attention was a
                    1-vs-10 split on a function an actual measured failure
                    already implicated.  The same test applied to what is
                    left: MAPFR-GEN (1-vs-10) and HMAPFR (1-vs-6) in mapgen,
                    LVAL-UP (1-vs-10) and FIXUP-STORES (2-vs-9) in newrep,
                    ARGS-TO-ACS (0-vs-9, matching NO tape) and LADDR (0-vs-6)
                    in codgen.

                    tests/test_compiled_loop_stores.py pins all five by
                    ANSWER, and all five now pass.

                    A SECOND, INDEPENDENT DIFFERENCE rides along in the MAPF
                    shapes and is NOT the store: one constant word, index 27
                    in ZD and 36 in ZS,
                      era 001200000004   ours 003600000004
                    same right half, left half 0o1200 against 0o3600.

                    THE BOUNDARY, BRACKETED.  Vary the loop, the freeness of
                    the SET, and whether there is a SET at all:

                      W1  SET, no loop                     IDENTICAL
                      W4  REPEAT + free SET                IDENTICAL
                      W2  MAPF, no SET                     1 cell differs
                      W3  MAPF + SET of an INNER variable  2 cells
                      W5  MAPF + free SET of an OUTER var  +1 word, 18 cells

                    -- as of the SAT fix below, W2 and W3 are IDENTICAL too,
                    and only W5 is left (still +1 word).

                    So it is NOT "a free SET inside a loop" -- REPEAT WITH A
                    FREE SET IS BYTE-IDENTICAL.  It is MAPF specifically,
                    whose inline expansion (HMAPFR -> CLEANUP-STATE ->
                    LOOP-RETURN) is where every thread in this section has
                    led.  The free SET adds the duplicate store on top; MAPF
                    alone already differs.

                    AND THE MINIMAL REPRODUCER IS NOW W2 -- 32 words, no SET
                    at all, ONE WORD DIFFERENT:

                      <DEFINE W2 (FRM A) #DECL ((FRM A) LIST)
                        <MAPF <> <FUNCTION (X) .X> .FRM> .A>

                    and the difference is a BIT MASK with two extra bits set.
                    Written as bits of the 18-bit field, the era has {9,11}
                    where we have {8,9,10,11}; W3's second differing cell
                    repeats it exactly one nibble-group over (era
                    120000000000, ours 360000000000, {2,4} against {1,2,3,4}).
                    Ours is a strict SUPERSET of the era's bits both times.
                    Identifying that mask is the smallest, sharpest question
                    this arc has reached -- 32 words, no store machinery, no
                    OPTIONAL, no merge.

                    AND THE EMIT THAT CARRIES IT IS IDENTIFIED.  W2's emit
                    stream has exactly one entry holding the value:

                      <#OPCODE *005000000000*
                       [<(#WORD *000000003600*) #WORD *000000000004*>]>

                    -- our 0o3600 sitting there as a LITERAL #WORD where the
                    era's is 0o1200, with the 4 that becomes the right half
                    beside it.  So the number is COMPUTED BY THE COMPILER
                    before emission, not mangled by the assembler, and the
                    vector-literal shape is mapgen's own idiom (compare
                    mapgen.mud:247's '[<2 (2)>]).  0o005 is an MDL LUUO --
                    opcodes 001-037 are MDL's own calls, not PDP-10
                    instructions -- and the emit sits between the MAP8 and
                    X13 tags, immediately after a SKIPGE on a MUDREF, so it
                    is inside HMAPFR's per-element step.

                    AND THE WORD IS A BYTE POINTER, WHICH DECODES.  The
                    [<(X) Y>] shape is the compiler's byte-pointer literal --
                    compare primhk.mud:13 <LDB B* [<(*1100*) (A)>]> and
                    istruc.mud:303 <DPB `A* [<(#WORD *000000300600*) `(P) >]>,
                    whose 0o300600 reads as P=24, S=6 under the PDP-10 layout
                    (P in bits 0-5, S in bits 6-11).  So the differing word is
                    not an instruction at all -- it is the LITERAL the 005
                    LUUO addresses -- and it decodes:

                      era   001200000004    P=0  S=0o12 = 10   address 4
                      ours  003600000004    P=0  S=0o36 = 30   address 4

                    -- but IT IS NOT A BYTE POINTER, and reading it as one
                    was a wrong turn.  Catching the EMIT that carries the
                    value names the site outright: CALL-INTERRUPT, cacs.mud
                    682, whose emit is

                      <EMIT <INSTRUCTION
                        <COND (<0? <2 .ACDATA>> #OPCODE *005000000000*)
                              (ELSE ...)> ...>>

                    ACDATA is CALL-INTERRUPT's LIVE-AC DESCRIPTOR: it walks
                    ,ALLACS and deposits an entry for every AC carrying an
                    ACLINK or an ACRESIDUE, so the interrupt handler knows
                    what the ACs hold.  The word is that descriptor, and our
                    extra bits mean our description differs.

                    MEASURED at that moment in W2, three ACs are live:
                      AC2  res=(SYM:DUMMY-MAPF)
                      AC4  res=(SYM:X)
                      AC6  res=(SYM:X)
                    X, the MAPF's own loop variable, sits in TWO of them --
                    and since the REST of the code vector is byte-identical
                    to ecomp's, the register ALLOCATION agrees; only the
                    descriptor differs.

                    AND WHAT DEPOSIT-DATA (cacs.mud:742) ENCODES IS EXACTLY
                    THE RECURRING THEME:

                      <COND (<TYPE? <SET TYP <DATTYP .DAT>> ATOM>
                             <DEPOSIT-TYPE .DATA .ACNUM .TYP>)
                            (<TYPE? .TYP AC>
                             <COND (<N=? .AC .TYP> <DEPOSIT-AC ...>) (.DATA)>)
                            (<TYPE? .TYP OFFPTR> <DEPOSIT-TYPE ...>)>

                    -- different bits according to whether a datum's type
                    half is a STATIC TYPE or an AC.  That is the same
                    static-versus-type-AC distinction that ZV3's two exits
                    disagree over, now visible in a 32-word function that
                    COMPILES.  So this thread and PRE-ALLOC-VAR share a
                    theme, which is more than the proximity the earlier
                    threads had -- though sharing a theme is still not the
                    same as sharing a cause, and that has not been shown.

                    This matters because it is the SAME REGION AS ZV3'S
                    DEATH: MERGE-SINGLE-RETURN's ELSE arm, the saved CSTATE,
                    the STORED/residue bookkeeping SAVE-STATE then walks.
                    The difference is that ZS COMPILES, so the divergence can
                    be diffed against ecomp word by word instead of
                    instrumented through a crash.

                    WHERE TO LOOK, and it is NOT MDL-level compiler code.
                    TYPE-WORD is an ASSEMBLER SYMDEF -- newop.mud:18 declares
                    it beside ENTER, INTGO, VARIABLE, ADDR and HERE as
                    "defined in the assembler" -- so the word is computed at
                    ASSEMBLY time, and our compil/*.mud contains the constant
                    400000000000 exactly ONCE, in an unrelated IMCHK
                    comparison (comcod.mud:582).  Under EC_RAW the assembler
                    is MIT's own assem.fbin, so the bit is being lost either
                    in how our engine runs that assembler or in pymdl's own
                    assembler bridge.  That is the sharpest lead this arc has
                    produced: one bit, one known word pair, one four-line
                    reproducer, and a reference (ecomp) that agrees with us
                    everywhere else.

                    SOLVED, AND THE ASSEMBLER HYPOTHESIS ABOVE IS WRONG.
                    Nothing was lost in the assembler.  DEPOSIT-DATA's ATOM
                    arm calls DEPOSIT-TYPE (cacs.mud:751), which deposits

                        <+ <CHTYPE <PRIM-CODE <TYPE-C .TYP>> FIX> 8>

                    into one of ,DATABITS' SIX 6-BIT FIELDS (cacs.mud:774,
                    ![<BITS 6 30> <BITS 6 24> ... <BITS 6 0>]).  So the value
                    PRIM-CODE hands back must be small -- and ours were not.
                    pymdl synthesized them by allocating a type code for a
                    made-up "PRIM:<primtype>" key, which lands past the
                    census (NUMPRI 82): LIST 83, VECTOR 84 ... PROCESS 94.
                    The 6-bit field truncated them (94 & 63 = 30), which is
                    precisely the S=30-vs-S=10 above: 10 is the era's LIST
                    SAT 2, plus DEPOSIT-TYPE's 8.

                    The era's numbers are the SATs -- storage allocation
                    types, a byte of the interpreter's type-vector entry,
                    which is what primhk.1's IPTYPE-C loads
                    (LDB B,[<(*1100*) (A)>]).  A SAT is a property of the
                    PRIMTYPE, not the TYPE, and it is NOT the type code:
                    LIST is type 11 but SAT 2.  Measured on MDL 55 for all 64
                    built-in TYPEs (2026-09-06):

                        1  WORD-ish (FIX FLOAT CHARACTER SUBR BITS TIME ...)
                        2  LIST (FALSE FORM FUNCTION MACRO SEGMENT DECL ...)
                        4  UVECTOR (OBLIST CODE)      5  VECTOR (CHANNEL
                        RSUBR TAG HANDLER IHEADER QUICK-*)
                        8  TUPLE      11 FRAME (ACTIVATION ENVIRONMENT READA)
                        12 BYTES      13 ATOM (LINK DISMISS)
                        14 LOCD       15 PROCESS       16 STRING
                        17 ASOC       19 STORAGE (PICTURE)
                        20/22/23/24/25/26/28/29/31  the other LOCatives
                        32 INTERNAL   33 OFFSET       34 TEMPLATE

                    Types sharing a PRIMTYPE agree, which is the check that
                    the table is a SAT table and not a coincidence.  It now
                    lives in spec_subrs as _PRIMTYPE_SAT, read by BOTH the
                    PRIMTYPE-C SUBR (ch19.5) and PRIMHK's PRIM-CODE -- the
                    55 answers those identically, also measured.

                    CONVERT-SAT is the inverse and is NOT simply "the
                    PRIMTYPE": ICONV walks the type vector and takes the
                    FIRST TYPE with the wanted SAT, so SAT 1 answers LOSE
                    (census 0) rather than WORD (56), SAT 19 answers STORAGE
                    rather than PICTURE, and TEMPLATE is skipped, leaving its
                    SAT 34 to run off the end into FALSE.  All 25 rows
                    measured; _SAT_TYPE records them.

                    THE RESULT, against ecomp's own words: W1 W2 W3 W4 now
                    compile BYTE-IDENTICALLY (19/32/43/24 words).  W5 still
                    differs, 42 words to our 43 -- the MAPF-plus-free-SET
                    duplicated store, untouched by this.

                    AND IT DOES NOT FIX PRE-ALLOC-VAR.  ZV3 still dies
                    TOO-FEW-ARGUMENTS-SUPPLIED after the fix, so the shared
                    "static type versus type-in-an-AC" THEME noted above was
                    a theme and not a cause, exactly as that paragraph
                    warned.  What the chase bought is a real engine defect
                    closed and three of the five reproducers now exact --
                    which narrows the remaining divergence to W5's shape,
                    the same shape ZV3 has.

                    ONE HARNESS NOTE WORTH THE ROUNDS IT COST: apsim has
                    $APSIM_TTY_ECHO=on|off, and its help says outright that a
                    harness piping a script in and parsing the transcript
                    "WILL see its own script echoed back ahead of any output".
                    That is exactly the echo-vs-sentinel fight above; setting
                    it off is the supported fix.

                    AND THE ARCHIVED LOAD FILES DO NOT MATCH THE ARCHIVED
                    FBINS, in both directions.  1comp.load's vector names
                    NCHKDCL, which exists nowhere in the corpus.  2comp.load's
                    vector omits NEWREP, so running it verbatim dies
                    UNASSIGNED-VARIABLE PROG-REP-GEN at CODGEN.  The union
                    list with NEWREP moved before CODGEN gets further than
                    either archived recipe does -- which also means the two
                    split builds were never meant to be merged, and a FULL
                    era-side compiler may need the glued NEWCMP/BIGANA/BIGGEN
                    bundles after all.  Those are not in 9006255; the only
                    archived newcmp is 7005401's.

                    Also worth knowing: 1comp.load's own module vector names
                    NCHKDCL, which exists NOWHERE in the corpus, so that load
                    file does not match the fbins shipped beside it -- driving
                    the list ourselves is not a shortcut, it is necessary.

                    So the order of work is: install the | reader, finish the
                    module list, then ZV3.  And note the
                    alternative that sidesteps pure code entirely -- compile
                    OUR module sources to fbins ON the era with pcomp.55save,
                    one at a time in dependency order, which is what "build
                    one fbin at a time" originally meant.  Those outputs would
                    be ordinary RSUBRs with no pure blocks to resolve.

                    A REFINEMENT TO THE CONFOUND, from the same dig.  EC_RAW's
                    module fbins come from 9006255/ncompi (era_compiler.py's
                    _NCOMPI), which is the SAME TREE as mudsav/pcomp.55save
                    and its ncompi/pcomp.load -- closer to the era's compiler
                    than our 7005458/xcompi sources are.  That is not enough
                    to undo round 14's retraction, though, because pcomp.load
                    builds the save by FLOADing "COMPIL;NEWCMP NBIN", a GLUED
                    binary that is NOT in 9006255 (the only archived newcmp is
                    7005401's).  So the save's bulk comes from a binary we do
                    not have, and whether it agrees with the individual ncompi
                    fbins is exactly what an era-side 1comp/2comp build would
                    tell us.

                    Probes that mattered, so they are not re-derived:
                      * ONLY FUNCTIONS MAY BE WRAPPED.  DECL-SYM, TYPE-INFO
                        and RESULT-TYPE are OFFSETs that are also PUT
                        indices; wrapping them as SUBRs turned the compile
                        into OUT-OF-BOUNDS -- a different bug entirely.
                      * unparse THROWS on the compiler's own NEWTYPEs, so a
                        probe needs a structural printer (SYMTAB slot 2 is
                        NAME-SYM, AC slot 5 is ACNUM) or it prints <Vector>
                        and hides everything.
                      * gv() by first-oblist-hit can wrap the WRONG atom;
                        wrap every atom of the name before believing a
                        "never called".
                      * the caller of a mutation is best read off the live
                        Python stack: _eval_form's local `form` IS the MDL
                        form, so walking sys._getframe gives a real MDL
                        backtrace.
                      * emit-stream diffing the failing and passing variants
                        is a DEAD END -- they are different programs, so
                        their AC numbers legitimately differ from the first
                        instruction that touches one.
                      * GENERATORS is a VECTOR of FUNCTIONs; wrapping a
                        generator's GVAL intercepts NOTHING, the vector
                        element must be replaced.  (SEG-BUILD-LIST looked
                        innocent for a whole round because of this -- it is
                        in fact never called here at all.)
                      * A DATUM passed as a request is MUTATED IN PLACE by
                        GEN/MOVE:ARG as ACs are allocated.  Logging args[1]
                        after the call reports the ANSWER, not the request,
                        and makes GEN look like it honoured a static type
                        when it replaced one.  Snapshot before the call.
                      * an "orphan" check that fires on any INACS change is
                        useless: codgen.mud:1547 legitimately smashes INACS
                        to <> and flushes the two residues on the NEXT TWO
                        LINES, so both V3 and V4 orphan there, transiently.
                        Check the invariant at quiet points instead.

                    AN ERA-INTERNALS ORACLE IS NOT AVAILABLE THIS WAY.
                    SMASH-INACS is an ENTRY of our CACS package, so it looked
                    redefinable from the era listener -- but the restored
                    pcomp.55save answers

                        <USE "CACS">   *ERROR* PACKAGE "CACS" NOT-FOUND

                    with a 2-oblist reader path, COMPILE in the ROOT and
                    SMASH-INACS nowhere: that image's compiler is NOT split
                    into the packages this tree has.  (Consistent with round
                    10's unarchived-pass1 finding.)  Tracing the era's
                    internals needs a different route -- most likely FLOADing
                    THIS tree's compil/*.mud into a bare MDL 55.
                    Two mechanical traps when driving the era terminal: a
                    read can match the TERMINAL ECHO of the form it just
                    sent, so a sentinel must be built from pieces
                    (<PRINC <STRING "@@K" "3@@">>) to differ from its echo;
                    and a trailer naming an unknown oblist FORKS a fresh one
                    rather than failing, so <GASSIGNED? X!-CACS!-PACKAGE>
                    answering #FALSE proves nothing at all.

                    Getting the oracle to run was its own archaeology --
                    recorded in the era-terminal-oracle memory: the
                    "UNAVAILABLE" that greets a RESTORE is DUMP-COMP's
                    ACCESS GATE (pcomp.load), passed by staging an empty
                    MUDSYS;USER OK; the guest arm's <RUNTIMER 480> is
                    disarmed from the listener with <OFF "RUNT">; RESTORE
                    FLUSHES read-ahead console input, so the session must be
                    driven in stages; and a hung FLOAD at 0.3% CPU was the
                    world retrying MUDSAV;AGC MUD55 forever -- stage the
                    agc/agcn/sgc mud55 files beside sav.file.
                    The EC_RAW discriminator is NOT available here: raw mode
                    stages the era binary for this name, and compiling a
                    RENAMED copy dies in the bridge on TYPMAK type code 4
                    (TENTRY, a TP-stack frame marker), which is substrate
                    work of its own.

WHAT IS KNOWN ABOUT THE SECOND BUCKET, `D!-ICACS` unassigned (8).  cacs has

    <DEFINE RET-TMP-AC (ADR "OPTIONAL" D "AUX" (AD .ADR))
        <COND (<TYPE? .ADR AC> <RELREG .ADR .D>)
              ...
              (<TYPE? .ADR OFFPTR> <RET-TMP-AC <2 .ADR>>)>>

-- the AC branch reads D, and there are many ONE-argument call sites (ten in
bitsgen alone) which leave it unassigned.  Instrumented, the call that fails
is exactly that: one argument, .ADR an AC.  This is not a revision artifact;
every cacs in the archive -- muddle's .28, mitdata7202's .6, 7005401's .19,
100159's .1 -- carries the identical signature and the identical one-argument
recursion.

Traced one link at a time, the chain is:

    cargen SAME-AC-FIX   #DECL ((D1 D2) DATUM), and its MAPF body does
                         <RET-TMP-AC .D2> -- the failing call, at depth 1,
                         with .D2 an AC.  So D2 violates its own DECL, and
                         DECL-checking is off, so nothing caught it.
    cargen ARITH-GEN     <SET NXT <SAME-AC-FIX .REG .NXT>>; NXT is FREE
                         there, bound by callers.
    both NXT binders     #DECL ((NXT REG) DATUM), initialising NXT from
                         <GEN node where>.
    codgen GEN           has NO value decl -- it returns whatever
                         <APPLY <NTH ,GENERATORS <NODE-TYPE .NOD>> ...>
                         hands back.

Instrumented over a failing compile, GEN returned DATUM 17 times and ATOM
ONCE: the atom DONT-CARE, from a node of type 13 -- AND-CODE, so AND-GEN
into BOOL-GEN.  BOOL-GEN ends `.FIN`, which is `<MOVE:ARG .WHERE .RW>`, and
comcod's MOVE:ARG answers FLUSHED for an ATOM `TO1` (line 323) -- not
DONT-CARE, which is what GOODACS answers when its W1 is FLUSHED.  So the
value has come round a path this trace has not closed.

It does NOT reproduce on the shape alone: <+ <AND .X 1> 2>, the OR and the
commuting * forms, a bare <AND>, all compile under BOTH compilers.  So the
trigger needs SAME-AC-FIX's own context -- the commuting swap, ACRESIDUE, a
STORED symbol -- and not merely an AND inside arithmetic.

Worth knowing before pushing further: this region of the era compiler is
DELIBERATELY loose about types, because DECL-checking is off while it runs.
GOODACS returns the atom DONT-CARE where its callers DECL DATUM; MOVE:ARG
returns FLUSHED the same way.  So "a value violates its DECL here" is not by
itself the bug -- the era does it too -- and what has to be shown is that
OURS diverges from what the era's own compiler would have had at that point.
"""

import collections
import io
import os
import re
import signal
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import era_compiler as EC

from pymdl import eval as _ev
from pymdl.reader import Reader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CDIR = os.path.join(ROOT, "src", "pymdl", "mdl", "compil")
# durable, and overridable so two measurements (a baseline worktree and the
# tree) can run side by side without staging over each other
STAGE = os.environ.get("PYMDL_SELFHOST_STAGE", os.path.expanduser("~/scratch/pymdl/selfhost-stage"))


def _defined_names(text):
    """Every name a file DEFINEs.

    Two shapes, and a character class that has to be right:

      <DEFINE NAME ...>              the ordinary one
      <DEFINE <ENTRY NAME> ...>      defines AND exports in one form; cdrive
                                     writes COMPILE and COMPILE-GROUP that
                                     way, so a pattern that only reads the
                                     first shape never tests the compiler's
                                     own two entry points

    and MDL atoms contain characters an [A-Z0-9?!-*=&:.] class leaves out --
    `+` above all: cacs has AC+1OK? and comsub has BLTAC+NUM and BLTAC+DAT.
    Truncating those invented three names that are not in the image (counted
    as failures) while silently dropping the three that are (never tested at
    all).  Both directions flatter the result, which is why this is a
    function with a comment rather than a regex inline."""
    # STRINGs first: lsrtns.mud's header comment quotes rooms.395's
    # <DEFINE ITS-GET-NAME ...> inside a ;"..." string, and that counted as
    # a seventh function the file never defines (lsrtns 6/7 for three runs).
    # A backslash quotes the next character anywhere (critic.mud's !\" is
    # the CHARACTER double-quote), and !" is the older CHARACTER spelling
    # (cup's <PRINC !" >, mudhak's <ASCII !"|>); neither opens a string.
    # Those pairs are taken first, then whole strings.
    text = re.sub(
        r'\\(?:.|\n)|!"(?:.|\n)|"(?:[^"\\]|\\(?:.|\n))*"',
        lambda m: m.group(0) if m.group(0)[0] in "\\!" else '""',
        text,
    )
    out = []
    for m in re.finditer(r"(?<!;)<DEFINE\s+(?:<ENTRY\s+([^\s>]+)\s*>|([^\s(<]+))", text):
        # (?<!;) -- a ;<DEFINE ...> is a COMMENTED-OUT form (clean.mud carries
        # four); counting it reported "not in image" for names never defined
        out.append(m.group(1) or m.group(2))
    return out


def _atom_of(ip, nm, mod=None):
    """The atom of this name whose GVAL is the FUNCTION, when there is one.

    A name can live on several oblists at once, and the first match is often
    NOT the definition: a module's own name is also a PACKAGE registry entry
    (NPRINT and PASS1 are both, holding a LIST), and a name can collide with
    an opcode (confor's M* is an OPCODE on OP as well as a FUNCTION on
    ICONFOR).  Returning the first hit reported three perfectly compilable
    functions as "not loaded as a FUNCTION" -- an instrument fault that
    flattered the denominator and would have flattered an exclusion list.

    AND WHEN TWO OBLISTS BOTH HOLD A FUNCTION, preferring neither is just as
    wrong.  Measured 2026-09-07: 39 of the corpus's names are a FUNCTION on
    more than one oblist, and for 23 of them "the first FUNCTION" is not the
    module's own -- comtem's BYTE is `(BOUND SIZE "TUPLE" LOC)` on ICOMTEM
    while CODING's, on OP, is the same name with "ARGS", so the bar measured
    CODING's under comtem's name and reported a refusal comtem had not
    earned.  Both directions of that error are silent.  So `mod` names the
    module being measured and its own internal oblist wins."""
    fallback = None
    wanted = None
    if mod:
        wanted = ("I" + mod.upper(), mod.upper())
    first_fn = None
    for obname, ob in getattr(ip, "oblists", {}).items():
        a = getattr(ob, "table", {}).get(nm)
        if a is None or (nm, a.oblist) not in ip.gvals:
            continue
        if getattr(ip.gvals[(nm, a.oblist)], "type_name", None) == "FUNCTION":
            if wanted and obname in wanted:
                return a
            if first_fn is None:
                first_fn = a
        elif fallback is None:
            fallback = a
    return first_fn if first_fn is not None else fallback


# Binaries the library and debugger SOURCES FLOAD by ITS name, none of which
# the compiler's own staging needs: (archive-relative source, staged path).
# atosq is deliberately absent -- era_compiler stages its own; subrad is
# staged for subrfy (pymdl serves HACK-NAME natively; the RSUBR lands beside it).
_TREE_BINARIES = (
    ("7005458/muddle/rglocs.nbin", "muddle/rglocs.nbin"),
    ("7005458/muddle/hasher.nbin", "muddle/hasher.nbin"),
    ("7005458/muddle/rand.nbin", "muddle/rand.nbin"),
    ("7005458/muddle/rotate.nbin", "muddle/rotate.nbin"),
    ("7005458/muddle/loc.nbin", "btb/loc.nbin"),
    ("7005458/mudbug/unpure.nbin", "mudbug/unpure.nbin"),
    ("7005401/clr/nbyter.nbin", "clr/nbyter.nbin"),
    ("100332/compil/byter.nbin.1", "clr/byter.nbin"),
    ("9004499/compil/reput.nbin.1", "muddle/reput.nbin"),
    # the second layer (2026-09-09): what the files that would not FLOAD ask for
    ("7005458/mudbug/dfl.cruft", "mudbug/dfl.cruft"),  # dfl: "MUDBUG;DFL CRUFT"
    ("9006260/clr/subrad.nbin", "clr/subrad.nbin"),  # subrfy: "CLR;SUBRAD NBIN"
    ("7005458/muddle/mudhak.2", "muddle/mudhak.mud"),  # unassm: "MUDDLE;MUDHAK >"
    ("7005458/muddle/mudhak.2", "muddle/mudhak.2"),
    ("7005401/btb/ophack.gbin", "btb/ophack.gbin"),  # subrfy: "BTB;OPHACK GBIN"
    ("9006260/btb/mudref.nbin", "btb/mudref.nbin"),  # unassm: "BTB;MUDREF NBIN"
    ("9006260/clr/mudhak.3", "clr/mudhak.mud"),  # subrfy: "CLR;MUDHAK >"
    ("9006260/clr/mudhak.3", "clr/mudhak.3"),
    # mend.mud reads %<FIXUP!-RSUBRS ...> literals: the era image had the
    # RSUBRS oblist's FIXUP loaded (measured: an RSUBR on RSUBRS there); its
    # source is the tape's own MUDDLE;FIXUP, preloaded by _tree_env below
    ("9006255/muddle/fixup.ugp014", "muddle/fixup.mud"),
)


# pymdl serves these natively on ROOT; the era's ecomp image leaves them
# UNASSIGNED until a file FLOADs the NBIN that defines them (sweep of all 351
# root SUBRs against ecomp.55save, 2026-09-09: 73 unassigned there, of which
# these are the library names -- the rest are pymdl's own I*/PY*/L-* internals
# and the package system's, which the image runs on).  A native on ROOT costs
# a library file twice: its own <ENTRY PURE?> dies ALREADY-USED-ELSEWHERE
# against the ROOT atom, and a call to HASHER goes down coding.mud's SUBR path
# where the era's RSUBR takes the external MCALL (HASH: 97 words once
# withheld).  So for a tree run they are withheld, atom and all, and the
# file's own NBINs supply them the way they did on the era.
# ...minus the ones our INTERPRETED compiler calls itself (PUREQ, MANIFEST?):
# the era's compiled compiler reached those through its own package oblists,
# ours resolves them to the natives, and withholding them broke every compile
# (measured, the first rerun).
_ERA_UNASSIGNED_NATIVES = (
    "PURE?",
    "UNPURIFY",
    "NOPURE",
    "REPURE",
    "SET-PUR",
    "HASHER",
    "RGLOC-CHTYPE",
    "ASSOCIATED?",
    "MUDOBJ",
    "MYIOT",
    "SAV-BLOCK",
    "STR-BLT",
    "SUBUV",
    "ZERO",
    "TDSKDATE",
)


def _load_tree_file(ip, path, root):
    """FLOAD the file -- or, when it carries assembly, do what the era did
    with it.  rdb.mud and nlib.mud end in <TITLE ...> sections (MDL
    assembler source for their ADR, SYM-TO-DDT, DB-BUF-INIT ...); they were
    never FLOADed on the era, they went through CODING's FILE-ASSEMBLE, which
    EVALs the MDL statements as it goes and assembles the rest.  A top-level
    <TITLE> under FLOAD dies UNBOUND-VARIABLE NAMED on MDL 55 too (measured).
    So a file with a top-level <TITLE is FILE-ASSEMBLEd, through CODING's own
    FUNCTION (the ROOT name is pymdl's stub), into a scratch output.

    One accommodation, documented: the image already holds the era's LIB
    binary, whose atom table interned an UNASSIGNED TITLE on ILIB; read
    inside <PACKAGE "LIB">, nlib.mud's <TITLE ...> then found THAT atom
    first and FILE-ASSEMBLE's <==? <1 .STMNT> TITLE> (ROOT's) failed.  The
    era assembled nlib in a fresh image.  The stray atom is dropped."""
    import re

    from pymdl import types as T

    text = open(path, encoding="latin-1", errors="replace").read()
    if not re.search(r"^\s*<TITLE\s", text, re.M):
        _ev.evaluate(ip, Reader('<FLOAD "%s">' % path, ip).read())
        return
    m = re.search(r'<R?PACKAGE\s+"([^"]+)"', text)
    if m:
        ob = ip.oblists.get("I" + m.group(1).upper())
        a = ob.table.get("TITLE") if ob is not None else None
        if a is not None and ("TITLE", a.oblist) not in ip.gvals:
            ob.table.pop("TITLE")
    fa = next(
        (
            ip.gvals[("FILE-ASSEMBLE", a.oblist)]
            for obn, ob in ip.oblists.items()
            for a in [ob.table.get("FILE-ASSEMBLE")]
            if obn == "CODING" and a is not None and ("FILE-ASSEMBLE", a.oblist) in ip.gvals
        ),
        None,
    )
    if fa is None:
        raise RuntimeError("no CODING FILE-ASSEMBLE in the image")
    out = os.path.join(root, os.path.basename(path) + ".asmout")
    _ev.apply_evaluated(ip, fa, [T.String(path), T.String(out)])


def _tree_env(ip, root):
    """The environment a library file finds in the era's image and not in the
    compiler's: names measured on ecomp.55save (2026-09-09) and supplied the
    same way here, BEFORE the file is FLOADed.

      SQUOZE      an RSUBR on INITIAL there; ours is op.mud's, on OP
      FIXUP       RSUBRS' FIXUP, from the tape's MUDDLE;FIXUP source
    What the era does NOT have is not supplied: ,ITS is unassigned there too
    (newlf.mud dies on it either side) and a top-level <TITLE> dies
    UNBOUND-VARIABLE NAMED on both (rdb.mud, nlib.mud)."""
    from pymdl.reader import Reader

    def ev(src):
        return _ev.evaluate(ip, Reader(src, ip).read())

    # (the !-OP spelling would intern a NEW atom; find OP's SQUOZE directly)
    op = ip.oblists.get("OP")
    sq = op.table.get("SQUOZE") if op is not None else None
    if sq is not None and ("SQUOZE", sq.oblist) in ip.gvals:
        ip.gvals[("SQUOZE", None)] = ip.gvals[("SQUOZE", sq.oblist)]
    else:
        print("    (env) SQUOZE not supplied: not on OP", flush=True)
    for nm in _ERA_UNASSIGNED_NATIVES:
        ip.gvals.pop((nm, None), None)
        for ob in ip.oblists.values():
            a = ob.table.get(nm)
            if a is not None and a.oblist is None:
                ob.table.pop(nm, None)
    # newlf.mud sets ITS itself -- <COND (<L? ,MUDDLE 100> <SETG ITS T>) ...>
    # -- unless COMPILE is on ROOT, i.e. it is being loaded into a compiler
    # image, where it expects the batch environment to have done so.  Its
    # own rule, applied here for it.
    try:
        ev("<COND (<NOT <GASSIGNED? ITS>> <SETG ITS <L? ,MUDDLE 100>>)>")
    except Exception as exc:
        print("    (env) ITS not supplied: %s" % str(exc)[:60], flush=True)
    # pymdl's mudbug.py wires the library's ASSEMBLED entries (nlib's
    # <TITLE> sections: MAKE-STRING, HASH-NAME, ...; rdb's ADR; glue's
    # MAKE-CODE) to its natives.  On the era each is an RSUBR, and the compiler
    # compiles a call to one as an external MCALL by name; handed a SUBR it
    # takes coding.mud's SUBR path and asks ATOSQ for a label it cannot have
    # (newlf's GET-FILE -> MAKE-STRING: STORAGE-TYPES-DIFFER).  For a TREE run
    # each such entry is re-presented as an RSUBR with the native in its code
    # slot -- apply() delegates to the slot, so it still runs -- and the
    # compiler takes the era's path.  Not done in mudbug.py itself: era CLEAN
    # inspects RSUBRs for real code (BAD-RSUBR), and a normal session keeps
    # the substitute honest.  SQUOTA is an interpreter SUBR on the era; left.
    import re as _re

    from pymdl import mudbug as _mb
    from pymdl import types as T

    for forms in getattr(_mb, "_POST_SETUP", {}).values():
        for form in forms:
            for atom_txt, native in _re.findall(
                r"<SETG ([A-Z0-9=?:&*!-]+!-[A-Z]+) ,(I[A-Z-]+|SUBUV|RGLOC-CHTYPE)>", form
            ):
                name, obn = atom_txt.split("!-")
                if name == "SQUOTA":
                    continue
                ob = ip.oblists.get(obn)
                a = ob.table.get(name) if ob is not None else None
                if a is None or (name, a.oblist) not in ip.gvals:
                    continue
                val = ip.gvals[(name, a.oblist)]
                if getattr(val, "type_name", None) not in ("SUBR", "FSUBR"):
                    continue
                decl = Reader('#DECL ("VALUE" ANY "TUPLE" ANY)', ip).read()
                ip.gvals[(name, a.oblist)] = T.Vector([val, a, decl]).chtype("RSUBR")
    fx = os.path.join(root, "muddle", "fixup.mud")
    if os.path.isfile(fx):
        try:
            ev('<FLOAD "%s">' % fx)
        except Exception as exc:
            print("    (env) FIXUP not loaded: %s" % str(exc)[:60], flush=True)


def _stage_tree(root, tree):
    """What a non-compil tree needs on top of the compiler's own staging: our
    mdllib SOURCES where <USE> looks (the staged mdllib holds era fbins only),
    the tree's own sources, and the binaries those sources FLOAD."""
    import shutil

    mdl = os.path.normpath(os.path.join(CDIR, ".."))
    for sub in {"mdllib", tree}:
        d = os.path.join(mdl, sub)
        if not os.path.isdir(d):
            continue
        os.makedirs(os.path.join(root, sub), exist_ok=True)
        for f in os.listdir(d):
            if f.endswith(".mud"):
                shutil.copy(os.path.join(d, f), os.path.join(root, sub, f))
                # a sibling's <USE> looks in mdllib (matxgp USEs MAT, a loose
                # file), so the tree's sources are findable there as well
                if sub != "mdllib":
                    shutil.copy(os.path.join(d, f), os.path.join(root, "mdllib", f))
    # the vendored corpus (tests/data/era/mdl) holds only what the COMPILER
    # loads; these live in the archive proper, PYMDL_ERA_CORPUS or its default
    archive = os.environ.get("PYMDL_ERA_CORPUS", os.path.expanduser("~/mdl-1971-1987/mdl"))
    # unassm FLOADs "BTB;NEW VECS": our mudbug/newvecs.mud under the ITS name
    # subrfy READBs "DSK:OPS VEC" -- the ops table era_compiler already stages
    # under compil/, wanted at the top of the tree too
    for leaf in ("ops.vec", "ops.ovec"):
        ov = os.path.join(root, "compil", leaf)
        if os.path.isfile(ov):
            shutil.copy(ov, os.path.join(root, leaf))
    nv = os.path.join(mdl, "mudbug", "newvecs.mud")
    if os.path.isfile(nv):
        os.makedirs(os.path.join(root, "btb"), exist_ok=True)
        shutil.copy(nv, os.path.join(root, "btb", "new.vecs"))
    for src, dest in _TREE_BINARIES:
        s = os.path.join(archive, src)
        if not os.path.isfile(s):
            s = os.path.join(EC.CORPUS, src)
        if os.path.isfile(s):
            os.makedirs(os.path.dirname(os.path.join(root, dest)), exist_ok=True)
            shutil.copy(s, os.path.join(root, dest))


def main():
    signal.signal(signal.SIGALRM, EC._alarm)
    # TREE=compil (default) | mdllib | mudbug | mprog | . -- which of
    # src/pymdl/mdl's trees to measure.  compil's modules ARE the image; any
    # other tree's file has to be FLOADed into a fresh image first, with
    # REDEFINE on because the image already holds some of those packages as
    # era binaries (CODING, OP, ...), and what gets measured is then the
    # compiler compiling OUR source of them.
    tree = os.environ.get("TREE", "compil")
    tdir = CDIR if tree == "compil" else os.path.normpath(os.path.join(CDIR, "..", tree))
    mods = sys.argv[1:] or os.environ.get("MODS", "").split()
    if not mods:
        mods = sorted(f[:-4] for f in os.listdir(tdir) if f.endswith(".mud"))
    budget = float(os.environ.get("BUDGET", "30000"))
    per_fn = int(os.environ.get("SECONDS", "150"))
    EC.stage(STAGE)
    if tree != "compil":
        _stage_tree(STAGE, tree)
    tot = ok = 0
    buckets = collections.Counter()
    rows = []
    t0 = time.time()
    for mod in mods:
        path = os.path.join(tdir, mod + ".mud")
        if not os.path.isfile(path):
            print("%-9s no source" % mod, flush=True)
            continue
        names = _defined_names(open(path, encoding="latin-1", errors="replace").read())
        if not names:
            continue
        try:
            ip, _ev_ = EC.load(STAGE, verbose=False)  # a fresh image per FILE
        except Exception as exc:
            print("%-9s LOAD FAILED %s" % (mod, str(exc)[:50]), flush=True)
            continue
        # FILE-COMPILE's model again, for a file that is NOT part of the
        # image: FLOAD it, take its FUNCTIONs, and then put back whatever the
        # image had under those names BEFORE the load.  The compiler must
        # keep running on ITS OWN runtime -- datime.mud redefines the RTIME
        # that formats "Job done in:", and with the interpreted one installed
        # every compile after the load died UNBOUND DSKDATE in the printout,
        # not in the compiler.  Each FUNCTION is installed only while it is
        # being compiled.
        loaded = {}
        if tree != "compil":
            _tree_env(ip, STAGE)
            pre = dict(ip.gvals)
            ip.out = io.StringIO()
            try:
                # the LOAD gets more room than one compile: FILE-ASSEMBLE of
                # nlib.mud's many assembly sections runs past 300s here
                signal.alarm(max(per_fn, int(os.environ.get("LOADSECS", "1500"))))
                _ev.evaluate(ip, Reader("<SET REDEFINE T>", ip).read())
                _load_tree_file(ip, path, STAGE)
                signal.alarm(0)
            except Exception as exc:
                signal.alarm(0)
                print("%-9s FLOAD FAILED %s" % (mod, str(exc)[:60]), flush=True)
                buckets["file did not FLOAD"] += len(names)
                tot += len(names)
                rows.append((mod, 0, len(names)))
                continue
            for nm in names:
                a = _atom_of(ip, nm, mod)
                if a is not None:
                    loaded[nm] = (a, ip.gvals.get((nm, a.oblist)))
            for key, val in list(ip.gvals.items()):
                if key in pre and pre[key] is not val:
                    ip.gvals[key] = pre[key]
        m_ok = m_tot = 0
        for nm in names:
            if time.time() - t0 > budget:
                break
            a = loaded[nm][0] if nm in loaded else _atom_of(ip, nm, mod)
            if a is None:
                buckets["not in image"] += 1
                m_tot += 1
                continue
            key = (nm, a.oblist)
            original = ip.gvals.get(key)  # what the image runs on; restored after
            if nm in loaded and key in pre:
                # the image RUNS on this name (datime's DATE and RTIME format
                # "Job done in:"), so compiling the file's version under it
                # kills the compile from inside the printout -- MDL 55 does
                # exactly the same when DATE is redefined.  Compile it under
                # an alias on the same oblist; the code is the same, only the
                # RSUBR's name atom differs, and the count is what is kept.
                from pymdl.reader import _intern

                ob = next(o for o in ip.oblists.values() if o.table.get(nm) is a)
                a = _intern(ob, nm + "-SELFHOST")
                key = (a.name, a.oblist)
                original = None
                buckets["compiled under an alias (the image runs on the name)"] += 0
            if nm in loaded:
                ip.gvals[key] = loaded[nm][1]  # the file's FUNCTION, to compile
            if getattr(ip.gvals.get(key), "type_name", None) != "FUNCTION":
                ip.gvals[key] = original
                buckets["not loaded as a FUNCTION"] += 1
                m_tot += 1
                continue
            try:
                fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
            except Exception as exc:
                buckets["COMPILE unavailable: " + str(exc)[:30]] += 1
                m_tot += 1
                continue
            ip.out = io.StringIO()
            try:
                signal.alarm(per_fn)
                _ev.apply_evaluated(ip, fn, [a])
                signal.alarm(0)
                good = getattr(ip.gvals.get(key), "type_name", None) in (
                    "RSUBR",
                    "RSUBR-ENTRY",
                )
                if not good:
                    said = ip.out.getvalue()
                    hit = re.search(r"\*\*\* (ERROR|WARNING|NOTE)\s+([^\n]*)", said)
                    why = (
                        re.sub(
                            r"\*\*\*\*[^*]*\*\*\*\*",
                            "<X>",
                            (hit.group(1) + " " + hit.group(2).strip())[:52],
                        )
                        if hit
                        else "declined, said nothing"
                    )
                    buckets["compiler declined: " + why] += 1
                    if os.environ.get("VERBOSE"):
                        print("    %-24s declined: %s" % (nm, why), flush=True)
            except Exception as exc:
                signal.alarm(0)
                good = False
                full = str(exc)
                if os.environ.get("VERBOSE"):
                    print(
                        "    %-24s RAISED %s: %s" % (nm, type(exc).__name__, full[:70]), flush=True
                    )
                buckets[
                    "FRETOP"
                    if "marshal heap exhausted" in full
                    else type(exc).__name__ + ": " + full[:44]
                ] += 1
            finally:
                # FILE-COMPILE writes the RSUBR OUT; the compiler keeps its own
                # interpreted definition.  This restore IS the model.
                if original is None:
                    ip.gvals.pop(key, None)
                else:
                    ip.gvals[key] = original
            m_tot += 1
            m_ok += good
        tot += m_tot
        ok += m_ok
        rows.append((mod, m_ok, m_tot))
        print(
            "%-9s %3d/%-3d   running %d/%d = %.1f%%  (%.0fm)"
            % (mod, m_ok, m_tot, ok, tot, 100.0 * ok / max(tot, 1), (time.time() - t0) / 60),
            flush=True,
        )
        if time.time() - t0 > budget:
            print("[budget reached]", flush=True)
            break
    print("\nSELF-HOST: %d/%d = %.1f%%" % (ok, tot, 100.0 * ok / max(tot, 1)))
    print("why the rest did not:")
    for why, count in buckets.most_common(20):
        print("  %4d  %s" % (count, why))
    # ...and again with the two buckets that are NOT compiler defects taken
    # out, because conflating them distorts the one number this project
    # steers by.  A TIMEOUT is the $SECONDS budget, not a failure to compile:
    # measured 2026-09-06 at a 1200s budget, all four of the run's named
    # timeouts compile -- SGETREG 178s/221 words, GET1REG 185s/30,
    # GET-ELE-TYPE 273s/1589, HMAPFR 361s/2507 -- every one of them just over
    # the 150s default.  And "not loaded as a FUNCTION" is atosq, popwr2 and
    # wofch, the three stand-ins we wrote for binaries the tapes carry only as
    # PCODE; they are not era source and cannot be a verdict on the compiler.
    _timeouts = sum(c for w, c in buckets.items() if "Timeout" in w)
    _notfn = sum(c for w, c in buckets.items() if "not loaded as a FUNCTION" in w)
    _real = tot - _timeouts - _notfn
    if _timeouts or _notfn:
        print(
            "\nDEFECTS ONLY (%d timeouts at %ds and %d non-FUNCTION stand-ins "
            "excluded): %d/%d = %.1f%%"
            % (_timeouts, per_fn, _notfn, ok, _real, 100.0 * ok / max(_real, 1))
        )


if __name__ == "__main__":
    main()
