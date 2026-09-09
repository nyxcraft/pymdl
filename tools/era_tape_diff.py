"""Our compiler's words against MIT's tape words, with the GLUE accounted for.

`era_tape_code.py` recovers MIT's own compiled machine words per function out
of the tape's pure-code database.  This diffs ours against them.

THE THING THAT MAKES THIS HARD, and why a raw byte diff is not the measurement:
a pure block is a whole GROUP-GLUEd package, and we compile ONE FUNCTION at a
time.  The same source, compiled the same way, MUST produce different words in
four places, none of them a codegen difference:

    M-REL      an M-relative field.  M is the package base there and the
               function base here, so the OFFSET differs while the
               instruction is identical.
    R-REL      an index into the reference vector.  The glued package has ONE
               shared vector for all its functions; a standalone RSUBR has its
               own, so the same reference sits at a different index.
    GLUE-CALL  a call to a SIBLING in the same package.  Glued it becomes a
               direct PUSHJ P,offset(M); standalone it is an MCALL/ACALL UUO
               through the reference vector -- a different INSTRUCTION for the
               same source.
    TAIL       constants.  The glued build pools them in the package's shared
               area; ours appends them to the function's own vector.

So each word is classified, and the number that matters is UNEXPLAINED: words
that differ and are NOT one of those four.  An unexplained word is either a
real codegen divergence or a source-revision difference -- which is the whole
question, and the two are separated by compiling the same source with ecomp on
apsim (era_selfhost.py's oracle), not here.

EXACTLY WHAT IS BEING COMPARED, for the run below:

    tape side   9006255/ncompi/peeph.fbin     4,789 bytes, sha1 8733b44c5a5e
                  -- the function names and their offsets
                9006255/mudsav/sav.file       9,705,397 bytes
                  -- block 2PEEPH, 5120 words
    our side    src/pymdl/mdl/compil/peeph.mud
                  = 7005458/xcompi/peeph.ucr093, Mar 26 1980, byte-identical
                    to the archive (one of the 45 unmodified files)

peeph.fbin is byte-identical on BOTH MDL 55 tapes and so is the 2PEEPH block,
so this particular pairing is not cross-tape even though the source and the
binary were named from different ones.  That is NOT true of eleven modules --
see era_tape_code.py -- which is why the default tape is now 7005458.

MEASURED, ALL 37 MODULES WITH AN FBIN, 2026-09-09, before and after the day's
two codegen fixes (bitsgen's ZERQ, codgen's FUDGE marking), --seconds 300,
each run on its own tree (a worktree at the commit before them, and HEAD):

    before   84872 of 141163 words agree (60.1%)     873 functions
    after    83729 of 138125 words agree (60.6%)     872 functions

The denominators differ by HMAPFR, mapgen's 3,000-word generator, which made
its 300-second budget in one run and not the other; on the 872 functions
measured both sides exactly ONE moved: codgen's BIND-CODE, 769 to 774 of its
810 words.  So the two fixes, decisive on the oracle's small functions (SP2
and its ten SPECIAL shapes, GK137 and the PUTBITS arms), are five words in
the compiler's own 138,000, and the 60% here is something else -- the
revision distance between our xcompi sources and the binaries MIT shipped,
which era_selfhost.py's provenance notes already name.  The per-function
spread, not the total, is where to look; tape_ab.py-style diffs of two runs
are how to see a fix move.

MEASURED, peeph, 2026-09-07:

    2270 of 5029 words agree (45.1%)
      1343 BYTE-IDENTICAL   687 M-rel   184 R-rel   56 glue-call
    204 words only MIT emits, 249 only we emit, 2306 substituted

and the spread across the 23 functions is the interesting part, not the total:

    HACK-PRINT  100%   PEEP-PRINT 97%   MUNG-LAB 88%   NFIND-LAB 86%
    PRT          84%   FIND-LAB   81%   FF       79%   SKIPPABLE 75%
    ...
    INSTYPE      19%   DEL-JUMP-LN 19%  PSEUDO?  23%   FLUSH-LABELS 25%

HACK-PRINT is the proof of concept: a real MIT compiler function, reproduced
from MIT's own source, agreeing with the tape on every one of its 23
instruction words once the four glue effects are accounted for -- including
word 11, where the tape does PUSHJ P,5101(M) into its own block and we emit
MCALL A,6(R) for the same call.

THE SCOPE THIS OPENS.  Every one of the 48 compiler modules on the tape has a
recoverable block -- 1136 functions, 196,608 words of MIT machine code.  That
is the sample the seven-function apsim oracle cannot reach.

WHAT A DISAGREEMENT DOES *NOT* TELL YOU, and this is the whole caution.  A
function can differ here for two completely different reasons and this tool
cannot tell them apart:

    the ENGINE compiled it differently, or
    the SOURCE we hold is not the revision that built that binary.

FIND-LAB is the worked example: words 0-25 are identical, then MIT emits two
words we do not (PUSH TP,1 / PUSH TP,2) and from there allocates A and B where
we allocate D and 6.  That is a register-allocation divergence -- but whether
it is ours or a different cacs revision's is not decidable from this diff.

GENERATIONS -- A THIRD CONFOUND, and the one nobody would guess.  A tape block
is the output of the compiler generation BEFORE the one it contains.  Measured
2026-09-07 and it is not a subtlety:

    every optional-argument entry vector in MIT's tape code -- 129 sites, 332
    words, identical on both MDL 55 tapes -- has opcode ZERO

    but MIT's own ncompi fbins, executed on our emulator (EC_RAW), compile ZO
    to an entry vector of 400015000016 / 400015000014, WITH SETZ

Both are true.  codgen's source writes `SETZ; the binary that codgen lives in
was produced by an earlier codgen that did not.  So a function can differ from
the tape because the ENGINE differs, because the SOURCE differs, OR because the
tape binary simply predates a codegen change -- and the third is invisible
unless you run the tape's own compiler and compare it to the tape's own code.

This is also the independent confirmation of the SETZ restoration in
compil/codgen.mud: two era artifacts that never see each other -- ecomp.55save
on apsim, and the ncompi fbins on this emulator -- both emit it.

THE CEILING, AND WHY EVERY NUMBER ABOVE IS UNINTERPRETABLE WITHOUT IT.  Because
a tape block is not a fixed point, nobody knows how much of the disagreement
ANY compiler could close.  If MIT's own compiler cannot reproduce MIT's own
binary either, then our 40.6% on peeph may already be most of what is
reachable, and chasing individual functions is chasing MIT's version drift.

`--raw` is meant to measure that: MIT's compiled compiler (the era fbins on the
in-process PDP-10) compiling MIT's source, diffed against MIT's binary, with no
code of ours generating anything.  IT STILL DOES NOT WORK, but it now fails
somewhere much more interesting, and both walls are recorded rather than left
as puzzles.

  WALL 1 -- FIXED (c0de580).  Staged as a binary the module under test has no
  FUNCTIONs to compile, so it is held back with EC_RAW_EXCEPT -- and held back,
  its names were not in the image at all.  stage_fbins strips the PACKAGE
  wrapper off source-staged modules so they join the era's flat namespace, but
  it skipped every module that HAS a binary, and a held-back module still has
  one.  It kept its wrapper while everything around it went flat.  Fixed by
  skipping the modules actually WRAPPED instead.

  WALL 2 -- THE ADDRESS SPACE, and this one is structural.  The module now
  loads and its functions are found, but they do not compile:

      HACK-PRINT ... FIND-LAB ... PEEP-PRINT     "did not compile"
      ADDON / FF / SKIPPABLE / PSEUDO?           1-word degenerate results
      PEEP        PDP-10 bridge: marshal heap exhausted

  This is the limit era_compiler already documents from the other side -- raw
  mode runs at 94% of the code region (122,647 of 131,072 words) and 83% of the
  marshal heap (67,662 of 81,408) on FOURTEEN small samples, and a fifteenth
  does not fit.  Compiling 23 real compiler functions in one image is far past
  that.  Getting the ceiling needs a fresh image per function (23 loads, ~45
  minutes for peeph alone) or a heap that can be reset between compiles.

So the ceiling is STILL UNKNOWN and the agreement percentages below remain a
measurement without a scale -- but the remaining obstacle is resources, not a
missing capability.

THE TRIANGULATION THAT DECIDES IT.  There are three artifacts, not two:

    1  the tape binary        MIT's compiler, MIT's source at some revision
    2  ecomp on apsim         MIT's compiler, OUR source
    3  this stack             OUR compiler,   OUR source

2 vs 3 isolates the ENGINE (source held fixed).  1 vs 2 isolates the SOURCE
(compiler held fixed).  era_selfhost.py owns the oracle for 2.  Neither number
means much alone; the pair does.

    python tools/era_tape_diff.py peeph
    python tools/era_tape_diff.py --tape 9006255 cacs   # the other MDL 55 tape
    N=4 python tools/era_tape_diff.py peeph        just the four smallest
"""

import argparse
import collections
import io
import os
import signal
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import era_compiler as EC
import era_selfhost as ES
import era_tape_code as TC

AC_M, AC_R = 0o15, 0o16
MCALL, ACALL = 0o002, 0o003  # the two call UUOs (mdllib/op.mud)

# every way a word can AGREE: byte-identical, or differing only in something
# the packaging or the compiler generation is entitled to move
AGREE_KEYS = ("same", "M-REL", "R-REL", "ADDR", "GLUE-CALL", "GEN-EVEC")


def fields(w):
    return (w >> 27, (w >> 23) & 0o17, (w >> 22) & 1, (w >> 18) & 0o17, w & 0o777777)


def classify(ours, tape, blocklen):
    """Why this pair of words differs, or None if it does not."""
    if ours == tape:
        return None
    fo, ft = fields(ours), fields(tape)
    if fo[:4] == ft[:4]:  # same opcode, AC, indirect bit and index register
        if fo[3] == AC_M:
            return "M-REL"
        if fo[3] == AC_R:
            return "R-REL"
        return "ADDR"
    # an intra-package call the glue turned into a direct jump
    if ft[0] == 0o260 and ft[3] == AC_M and ft[4] < blocklen and fo[0] in (MCALL, ACALL):
        return "GLUE-CALL"
    # an optional-entry-vector word whose opcode field records which compiler
    # GENERATION wrote it -- SETZ or zero; see GENERATIONS above
    if (
        fo[1] == ft[1] == 0
        and not fo[2]
        and not ft[2]
        and fo[3] == ft[3] == AC_M
        and fo[0] in (0, 0o400)
        and ft[0] in (0, 0o400)
    ):
        return "GEN-EVEC"
    return "UNEXPLAINED"


def norm(w):
    """A word with the fields the glue is ALLOWED to move blanked out.

    An M- or R-relative offset cannot agree across the glue boundary -- M is
    the package base there and the function base here, and the reference
    vector is shared there and private here -- so the offset is dropped and
    only the instruction is kept.  Everything else, absolute addresses
    included, is compared as-is.

    This is what makes the ALIGNMENT possible: without it, difflib cannot see
    that two identical instruction streams are identical, and a single word
    inserted early makes the entire rest of the function read as a
    difference.  That is exactly how a first pass at this reported FIND-LAB as
    33 unexplained words when it is 26 identical, 2 inserted, and a register
    allocation that then diverges.
    """
    op, ac, i, x, y = fields(w)
    # A call to a sibling in the same package is PUSHJ P,offset(M) once glued
    # and an MCALL/ACALL UUO through the reference vector when standalone.
    # They are the same source construct, so they get the same token -- the
    # UUO's argument count (its AC field) is dropped with the rest.
    if (op in (MCALL, ACALL) and x == AC_R) or (op == 0o260 and ac == 0o17 and x == AC_M):
        return ("CALL",)
    # An optional-argument entry vector.  The opcode field of these words is
    # ignored by the hardware (they are indirect words), and MIT's own code
    # carries BOTH forms depending on which compiler GENERATION wrote it --
    # SETZ in what the tape's compiler emits, zero in the tape's own blocks.
    # See GENERATIONS in the module docstring; folded so a generation gap does
    # not read as a codegen difference.
    if ac == 0 and not i and x == AC_M and op in (0, 0o400):
        return ("EVEC?", 0)
    if x in (AC_M, AC_R):
        y = 0
    return (op, ac, i, x, y)


ENTRY_TRAP = 0o254000703120  # JRST to the wrong-number-of-arguments trap
FINIS = 0o254000763432  # JRST FINIS -- an RSUBR's return


def code_only(words):
    """The INSTRUCTION region: up to and including the function's last return.

    Both layouts end a function with JRST FINIS and then carry data -- our
    constants live right there in the vector, the glued build's are pooled in
    the package's shared area -- so truncating both at their last return
    compares instructions with instructions and drops two tails that cannot
    correspond.  On peeph this alone takes HACK-PRINT from 83% to 96%.

    A REJECTED RULE, recorded because it is the obvious one and it is wrong.
    An inferred tape extent can run past its function into a package-internal
    one with no RSUBR-ENTRY, and since every compiled function opens with a
    JRST to the argument-count trap, "cut at the next trap" looks like the
    way to find that boundary.  It is not: an inline <FUNCTION ...> inside a
    MAPF gets its OWN argument-count trap, so the rule cuts in the middle of
    any function containing one.  Measured -- it truncated PEEP-PRINT from
    176 words to 9 and dropped it from 95% agreement to 5%, and did the same
    to BACKS and NEXTS.  The trap word is not a function boundary.
    """
    for i in range(len(words) - 1, -1, -1):
        if words[i] == FINIS:
            return words[: i + 1]
    return words


def align(ours, tape):
    """SequenceMatcher opcodes over the glue-normalised words."""
    import difflib

    return difflib.SequenceMatcher(
        None, [norm(w) for w in ours], [norm(w) for w in tape], autojunk=False
    ).get_opcodes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modules", nargs="*", default=["peeph"])
    ap.add_argument("--tape", default=TC.DEFAULT_TAPE)
    ap.add_argument("--seconds", type=int, default=600)
    ap.add_argument(
        "--raw",
        action="store_true",
        help="compile with MIT'S OWN compiler (the era fbins on the in-process "
        "PDP-10) instead of ours -- this measures the CEILING, not us",
    )
    a = ap.parse_args()
    limit = int(os.environ.get("N", "0"))

    signal.signal(signal.SIGALRM, EC._alarm)
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    # durable and overridable, so a baseline worktree and the tree can be
    # measured side by side without staging over each other
    base = os.environ.get("PYMDL_TAPE_DIFF_ROOT", os.path.expanduser("~/scratch/pymdl/tape-diff"))
    root = base + "-raw" if a.raw else base
    EC.stage(root)
    if a.raw:
        # THE CEILING RUN.  MIT's compiled compiler, compiling MIT's source,
        # diffed against MIT's own binary -- no code of ours generates anything.
        # Whatever it FAILS to reproduce is drift that no engine could close,
        # because the tape blocks are not a fixed point: they were built by an
        # earlier generation than the compiler they contain (see GENERATIONS).
        # Our own agreement is only meaningful against this number.
        #
        # The module under test must stay MDL SOURCE -- staged as a binary it
        # has no FUNCTIONs left to compile, only RSUBRs -- so EC_RAW_EXCEPT
        # holds it back while every other module runs from MIT's binary.  The
        # caveat that leaves: that module's own pass runs interpreted from our
        # source rather than from MIT's fbin, so a ceiling measured on peeph
        # has our peephole optimiser in the loop.  It is a much smaller
        # perturbation than compiling everything ourselves, and it is the only
        # arrangement in which the question can be asked at all.
        os.environ["EC_RAW"] = "1"
        os.environ["EC_RAW_EXCEPT"] = ",".join(a.modules)
        print(
            "CEILING MODE: %d era fbins wrapped; %s held back as source"
            % (EC.stage_fbins(root), ",".join(a.modules))
        )

    grand = {}
    for mod in a.modules:
        got, err = TC.module_functions(mod, a.tape)
        if not got:
            print("%s: %s" % (mod, err))
            continue
        pcode, nblk, rows = got
        print(
            "\n%s -> block %s (%d words, %d functions), tape %s"
            % (mod, pcode, nblk, len(rows), a.tape),
            flush=True,
        )
        print(
            "  %-20s %5s %5s  %6s  %5s %5s %5s  %s"
            % ("function", "ours", "tape", "agree", "M-rel", "R-rel", "glue", "ins/del/sub"),
            flush=True,
        )
        ip, _e = EC.load(root, verbose=False)  # a fresh image per module
        comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
        order = sorted(rows, key=lambda r: r[2])
        if limit:
            order = order[:limit]
        for nm, off, ext, ewords in order:
            atom = ES._atom_of(ip, nm, mod)
            if atom is None:
                print("  %-20s -- not in image" % nm, flush=True)
                continue
            fn = ip.gvals.get((nm, atom.oblist))
            if getattr(fn, "type_name", None) != "FUNCTION":
                print("  %-20s -- not a FUNCTION" % nm, flush=True)
                continue
            ip.out = io.StringIO()
            try:
                signal.alarm(a.seconds)
                _ev.apply_evaluated(ip, comp, [atom])
            except Exception as exc:
                signal.alarm(0)
                ip.setg(nm, fn, atom.oblist)
                print("  %-20s -- COMPILE RAISED %s" % (nm, str(exc)[:40]), flush=True)
                continue
            finally:
                signal.alarm(0)
            r = ip.gvals.get((nm, atom.oblist))
            # PUT THE INTERPRETED FUNCTION BACK.  <COMPILE> INSTALLS its RSUBR
            # over the global, and these are the COMPILER'S OWN modules -- so
            # without this the compiler progressively replaces itself with the
            # code under test while the sweep is still running.  Measured: on
            # cacs, the register allocator, compiling one function then leaving
            # it installed makes the NEXT 50 fail.  A quieter version of the
            # same thing was silently skewing peeph, where the later (larger)
            # functions were being compiled by a compiler whose peephole
            # optimiser had already been swapped for freshly generated code.
            ip.setg(nm, fn, atom.oblist)
            if getattr(r, "type_name", None) != "RSUBR":
                print("  %-20s -- did not compile" % nm, flush=True)
                continue
            ours = [x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)]
            ours = code_only(ours)
            ewords = code_only(ewords)
            ext = len(ewords)
            c = collections.Counter()
            ins = dele = sub = 0
            for tag, i1, i2, j1, j2 in align(ours, ewords):
                if tag == "equal":
                    # an aligned run: the instructions agree, so say WHICH
                    # words were literally identical and which the glue moved
                    for k in range(i2 - i1):
                        why = classify(ours[i1 + k], ewords[j1 + k], nblk)
                        c["same" if why is None else why] += 1
                elif tag == "insert":
                    ins += j2 - j1  # in the tape, not in ours
                elif tag == "delete":
                    dele += i2 - i1  # in ours, not on the tape
                else:
                    sub += max(i2 - i1, j2 - j1)
            agree = sum(c[k] for k in AGREE_KEYS)
            print(
                "  %-20s %5d %5d  %5d%%  %5d %5d %5d  %d/%d/%d%s"
                % (
                    nm,
                    len(ours),
                    ext,
                    round(100.0 * agree / max(len(ours), ext)),
                    c["M-REL"],
                    c["R-REL"],
                    c["GLUE-CALL"],
                    ins,
                    dele,
                    sub,
                    "" if (ins or dele or sub) == 0 else "  <--",
                ),
                flush=True,
            )
            for k in c:
                grand[k] = grand.get(k, 0) + c[k]
            unex = c["UNEXPLAINED"]
            if unex:
                print("        (%d word(s) differ in a way nothing explains)" % unex, flush=True)
            grand["ins"] = grand.get("ins", 0) + ins
            grand["del"] = grand.get("del", 0) + dele
            grand["sub"] = grand.get("sub", 0) + sub

    agree = sum(grand.get(k, 0) for k in AGREE_KEYS)
    tot = agree + grand.get("ins", 0) + grand.get("del", 0) + grand.get("sub", 0)
    if tot:
        print(
            "\nALIGNED AGAINST THE TAPE: %d of %d words agree (%.1f%%) -- %d BYTE-IDENTICAL, "
            "%d M-rel, %d R-rel, %d glue-call, %d other-address."
            % (
                agree,
                tot,
                100.0 * agree / tot,
                grand.get("same", 0),
                grand.get("M-REL", 0),
                grand.get("R-REL", 0),
                grand.get("GLUE-CALL", 0),
                grand.get("ADDR", 0),
            )
        )
        print(
            "REAL DIVERGENCE: %d word(s) only MIT emits, %d only we emit, %d substituted."
            % (grand.get("ins", 0), grand.get("del", 0), grand.get("sub", 0))
        )


if __name__ == "__main__":
    main()
