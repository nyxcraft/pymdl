#!/usr/bin/env python3
"""Can the era compiler still compile ITS OWN SOURCE, here?

The surviving fbins are proof by artifact that MIT's compiler compiled its own
56 modules.  This asks the same question of the compiler running on pymdl, and
the answer is a number that moves when the ENGINE gets better -- unlike
`era_refusals.py`, which asks about individual SHAPES.

    PYTHONPATH=src python3 tools/era_selfhost.py [MODULE ...]
    MODS="symana cacs" BUDGET=3600 PYTHONPATH=src python3 tools/era_selfhost.py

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

So each compile here is followed by restoring the FUNCTION, and the image is
fresh per FILE, which is the era's own unit of work.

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

  PRED:BRANCH:GEN   HEADROOM, and the cause is the ADDRESS-SPACE SPLIT, not
                    waste.  It wants ~77,400 words in a single machine entry
                    against an 81,408-word heap, so it compiles from a fresh
                    image and fails once earlier compiles have left residue
                    (failed as the ninth function in an image, succeeded as
                    the second).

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

                    The fix is therefore layout, not a GC: let the heap grow
                    DOWN from _GCTOP while code grows UP from _CODE_BASE, so
                    they collide only on true exhaustion and each mode takes
                    what it needs (default would get ~200K of heap, raw ~114K
                    of code and ~98K of heap -- both fit).  _DATA_BASE has
                    only five uses, so the surface is small; the risk is any
                    code assuming heap addresses ascend or lie in
                    [_DATA_BASE, _GCTOP).  Not attempted here: an
                    address-space change wants its own session and its own
                    gate run.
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
STAGE = "/tmp/pymdl-selfhost"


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
    out = []
    for m in re.finditer(r"<DEFINE\s+(?:<ENTRY\s+([^\s>]+)\s*>|([^\s(<]+))", text):
        out.append(m.group(1) or m.group(2))
    return out


def _atom_of(ip, nm):
    """The atom of this name whose GVAL is the FUNCTION, when there is one.

    A name can live on several oblists at once, and the first match is often
    NOT the definition: a module's own name is also a PACKAGE registry entry
    (NPRINT and PASS1 are both, holding a LIST), and a name can collide with
    an opcode (confor's M* is an OPCODE on OP as well as a FUNCTION on
    ICONFOR).  Returning the first hit reported three perfectly compilable
    functions as "not loaded as a FUNCTION" -- an instrument fault that
    flattered the denominator and would have flattered an exclusion list."""
    fallback = None
    for _obname, ob in getattr(ip, "oblists", {}).items():
        a = getattr(ob, "table", {}).get(nm)
        if a is None or (nm, a.oblist) not in ip.gvals:
            continue
        if getattr(ip.gvals[(nm, a.oblist)], "type_name", None) == "FUNCTION":
            return a
        if fallback is None:
            fallback = a
    return fallback


def main():
    signal.signal(signal.SIGALRM, EC._alarm)
    mods = sys.argv[1:] or os.environ.get("MODS", "").split()
    if not mods:
        mods = sorted(f[:-4] for f in os.listdir(CDIR) if f.endswith(".mud"))
    budget = float(os.environ.get("BUDGET", "30000"))
    per_fn = int(os.environ.get("SECONDS", "150"))
    EC.stage(STAGE)
    tot = ok = 0
    buckets = collections.Counter()
    rows = []
    t0 = time.time()
    for mod in mods:
        path = os.path.join(CDIR, mod + ".mud")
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
        m_ok = m_tot = 0
        for nm in names:
            if time.time() - t0 > budget:
                break
            a = _atom_of(ip, nm)
            if a is None:
                buckets["not in image"] += 1
                m_tot += 1
                continue
            key = (nm, a.oblist)
            original = ip.gvals.get(key)
            if getattr(original, "type_name", None) != "FUNCTION":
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
            except Exception as exc:
                signal.alarm(0)
                good = False
                full = str(exc)
                buckets[
                    "FRETOP"
                    if "marshal heap exhausted" in full
                    else type(exc).__name__ + ": " + full[:44]
                ] += 1
            finally:
                # FILE-COMPILE writes the RSUBR OUT; the compiler keeps its own
                # interpreted definition.  This restore IS the model.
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


if __name__ == "__main__":
    main()
