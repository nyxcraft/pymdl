#!/usr/bin/env python3
"""Ask the ERA compiler about every shape THIS compiler still refuses.

`tests/test_pycomp_mdllib.py` says what fraction of the MDL library pycomp
compiles.  On its own that number means nothing: the interesting question is
not "how much do we compile" but "how much of what we refuse could the era
compiler have compiled, and did it keep the answer".  Those are different
questions, because the two compilers refuse differently --

    pycomp REFUSES what it cannot compile without changing the answer, and
    the FUNCTION stays interpreted (ch5.1.1: failures stay unchanged).

    the ERA compiler compiles nearly anything and WARNS; where ch5's scoping
    change bites, it emits code that answers DIFFERENTLY from the interpreted
    original, and expects the programmer to have written <SPECIAL X>.

So a bare percentage comparison is apples to oranges.  What this measures per
shape is the pair that IS comparable:

    era DONE?          did the era compiler produce an RSUBR at all
    era ANSWER?        does that RSUBR, run on pymdl's PDP-10 emulator, give
                       the same answer the INTERPRETED function gives

A shape the era compiled AND kept the answer on is one of OUR limitations --
ordinary work, not a semantic decision.  A shape the era compiled but where
the answer CHANGED is a shape our refusal is right about: we would have to
either reproduce the era's divergence deliberately or refuse, and refusing is
what the rest of this compiler does.

    PYTHONPATH=src python3 tools/era_refusals.py [--only NAME]

TWO CONTROLS RUN FIRST and the run aborts if either misbehaves, because every
column here can fail silently:

  ADD1  must come back DONE and SAME.  If it does not, the era compiler did
        not load and every "era refused it too" below would be a lie of
        omission -- which is exactly how an instrument reports a clean sweep
        while measuring nothing.
  DIVG  must come back DONE and DIFFERENT.  It is the documented ch5
        divergence (a callee reading its caller's UNSPECIAL local), so it is
        the one shape we KNOW the era compiles wrongly.  Without it, a bug
        that made the ANSWER column always say SAME would be invisible.
"""

import argparse
import io
import os
import signal
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import era_compiler as EC

import pymdl
from pymdl import eval as _ev
from pymdl import pycomp
from pymdl.reader import Reader

# Each probe is (name, [setup...], definition, call).  The definition is the
# SHAPE pycomp refuses, cut down to the smallest thing that still exhibits it
# and still has an answer worth comparing.  Every one is modelled on a real
# MDLLIB refusal, named in the comment.
PROBES = (
    # --- the two controls -------------------------------------------------
    (
        "ADD1",
        (),
        "<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>",
        "<ADD1 5>",
        "control: must be DONE and SAME",
    ),
    (
        "DIVG",
        ("<DEFINE DIVG-CALLEE () .HID>",),
        '<DEFINE DIVG ("AUX" (HID 9)) <DIVG-CALLEE>>',
        "<DIVG>",
        "control: ch5 UNSPECIAL local -- must be DONE and DIFFERENT",
    ),
    # --- shapes only OUR STAGED REVISION declines -------------------------
    (
        "GDECLNTH",
        (
            "<SETG ZGU ![1 2 3 4 5 6 7 8!]>",
            "<GDECL (ZGU) <UVECTOR [8 FIX]>>",
            "<SETG ZGX ![1 2 3 4 5 6 7 8!]>",  # same value, NO GDECL
        ),
        "<DEFINE GDECLNTH (N) #DECL ((N) FIX) <NTH ,ZGU .N>>",
        "<GDECLNTH 3>",
        "OURS, and the archive says so.  The era declines <NTH ,global> "
        "when the global IS GDECLed and compiles the identical body when it "
        "is NOT -- but only in SOURCE mode.  Under EC_RAW=1, the era's own "
        "1980 fbins compile it fine.  The difference is the REVISION this "
        "stages: symana.mud.70 (muddle <mdl.comp>, 1981-04-27) analyses a "
        "GVAL with\n"
        "    (<AND <GBOUND? .TEM1> <SET TEM1 <GET-DECL <GLOC .TEM1>>>>\n"
        "     <TYPE-OK? .TEM .RTYP>)\n"
        "passing .TEM -- the NODE -- where the decl it just fetched into "
        ".TEM1 belongs, and TYPE-OK? cannot read a NODE as a pattern "
        "(measured: P1=NODE, and the non-GDECLed path passes a proper "
        "<OR FIX FLOAT>).  EVERY other revision in the archive -- symana.35 "
        "(1979-01), symana.40 (1979-10), symana.mud.1 (1982-12) in eight "
        "trees -- instead does\n"
        "    (<SET TEM1 <GSRCH-SYM .TEM1>>\n"
        "     <TYPE-OK? <GDECL-SYM <SET TT .TEM1>> .RTYP>)\n"
        "looking the global up in the compiler's own symbol table and "
        "passing its DECL.  So this is one branch's bug, not the era's "
        "behaviour, and the fbins we stage (1980-02-23) predate it.  "
        "NOT cacs, though -- or at least not shown to be.  An earlier note "
        "blamed cacs's ,ALLACS failures on this; what is actually measured "
        "is only that UNPREFER, RATE and GETREG decline FROM SOURCE, saying "
        "BAD ARGUMENT TO MAPF / BAD ARGUMENT TO NTH / BAD-SYNTAX.  There is "
        "no raw comparison for them: under EC_RAW those atoms are "
        "RSUBR-ENTRYs out of cacs.fbin, so COMPILE answers NOT A FUNCTION "
        "and nothing was compiled to compare.  Reloading the source over the "
        "binary image does not help either -- every module TRANSLATEs to CC, "
        "so the FLOAD splices the registered package instead of redefining, "
        "and 0 of 55 names came back as FUNCTIONs.  The verified claim is "
        "the narrow one, re-measured on the current tree: <+ ,REGS 1> and "
        "<MEMQ 1 ,SUBRS>, declined from source, compiled raw.  "
        "Swapping in a sibling revision is NOT a small change and was "
        "measured before being proposed: GSRCH-SYM exists nowhere in this "
        "corpus (symana.mud.1 defines it itself, over a ,GVARTBL we do not "
        "have), that revision spells MANIFESTQ where ours spells MANIFEST?, "
        "and it carries no <PACKAGE> header at all -- a cross-vintage "
        "corpus decision, not a line",
    ),
    # --- the shapes we still refuse ---------------------------------------
    (
        "ARGS",
        (),
        '<DEFINE PARGS ("ARGS" A) <LENGTH .A>>',
        "<PARGS 1 2 3>",
        'argument-list marker "ARGS" (11: IF-NEEDED, IFOPSYS, BYTE ...)',
    ),
    (
        "QUOTEDP",
        (),
        "<DEFINE PQ ('X) <TYPE .X>>",
        "<PQ <+ 1 2>>",
        "a QUOTEd parameter (11: SUB-ENTRY, DECLARE, GETYP ...)",
    ),
    (
        "RETACT",
        (),
        "<DEFINE PR ACT (L) <MAPF <> <FUNCTION (X) <COND (<==? .X 2> <RETURN T .ACT>)>> .L> <>>",
        "<PR '(1 2 3)>",
        "RETURN to our activation from inside a FUNCTION literal (FEATURE?)",
    ),
    # NOTE the shape of these two: the function being COMPILED must be the one
    # that carries the refusal, and its CALLER goes in setup.  Getting that
    # backwards measured the caller instead -- and since compiling the caller
    # hides its locals from an interpreted callee, both rows came back DIFFERS
    # for the ch5 reason DIVG already covers, which looks exactly like a
    # finding about the shape and is not one.
    (
        "LVALENV",
        ("<DEFINE PECL A (QQQ) <PEGL .A>>",),
        "<DEFINE PEGL (E) <LVAL QQQ .E>>",
        "<PECL 7>",
        "<LVAL ATOM env> (7: MEND, MAIN-LOOP, CHAR-INTERRUPT ...)",
    ),
    (
        "SETCOMP",
        ("<DEFINE PSC () <PROG ((QQ 0)) <PSG QQ> .QQ>>",),
        "<DEFINE PSG (A) <SET .A 5>>",
        "<PSC>",
        "<SET <computed atom> v> (6: QUOTER, MCREATE, ABUNCH ...)",
    ),
    (
        # the argument has to READ A LOCAL.  A CLOSED FSUBR call already
        # compiles -- pycomp emits an interpreted evaluation of the whole form
        # -- so `<UNWIND <+ 1 2> ...>` measured nothing and reported pymdl
        # "YES" in a table of things pymdl refuses.
        "FSUBRU",
        (),
        '<DEFINE PU (C) <UNWIND <+ .C 1> <PRINC "">>>',
        "<PU 2>",
        "call to the FSUBR UNWIND, reading a local (7: DO-DFL, INTREAD ...)",
    ),
    # --- the RETURN/AGAIN family, all of it "control transfer to a named
    # --- activation compiled code does not publish".  Each is cut from a real
    # --- MDLLIB refusal, named in its note.
    (
        "FNACT",
        (),
        "<DEFINE PFA ACT (X) #DECL ((ACT) ACTIVATION (X) FIX) "
        "<COND (<==? .X 1> <RETURN 99 .ACT>)> 5>",
        "<PFA 1>",
        "RETURN to THIS FUNCTION's own activation (UNLINK, MINIT, PCOMP ... 8)",
    ),
    (
        "NAMEDREP",
        (),
        "<DEFINE PNR (N) <REPEAT UP ((I 0)) <COND (<==? .I .N> <RETURN .I .UP>)> "
        "<SET I <+ .I 1>>>>",
        "<PNR 3>",
        "a NAMED <REPEAT UP (...)> and a RETURN to it (BINSRCH)",
    ),
    (
        "AGAINACT",
        (),
        '<DEFINE PAA ACT ("AUX" (N 0)) #DECL ((ACT) ACTIVATION (N) FIX) '
        "<SET N <+ .N 1>> <COND (<L? .N 3> <AGAIN .ACT>)> .N>",
        "<PAA>",
        "AGAIN to this function's activation (SCANNER, RDR, CTRL-F-HANDLER ... 4)",
    ),
    (
        "COMPHEAD",
        (),
        "<DEFINE PH (F) <<1 .F> 2 3>>",
        "<PH (,+)>",
        "a computed head (MON-LIST-GC)",
    ),
    (
        "ITUPLE",
        (),
        '<DEFINE PT ("AUX" (TT <ITUPLE 2 0>)) <LENGTH .TT>>',
        "<PT>",
        "a TUPLE/ITUPLE initialiser (UN-DFL)",
    ),
)


# Failures that come from PYMDL while the compiler runs, not from the compiler
# deciding anything.  Counting one of these as "the era refused it too" is the
# same mistake as the ImportError that made five shapes look era-refused for a
# day and a half.
#
# STORAGE-TYPES-DIFFER earned its place here by being traced to the exact
# form, off the interpreter stack rather than by reading around:
#
#     <SET ITM <CHTYPE <ATOSQ ,.ITM> MUDREF!-OP>>     in ADD-TO-B-FIXUPS
#
# and atosq.mud is
#
#     <DEFINE ATOSQ (X) #DECL (("VALUE" <OR <PRIMTYPE WORD> FALSE>))
#         <COND (<TYPE? .X ATOM> <SQUOZE <SPNAME .X> 0 T>)
#               (<TYPE? .X STRING> <SQUOZE .X 0 T>)
#               (T <>)>>
#
# ATOSQ's own DECL says FALSE is one of its answers -- for an X that is
# neither ATOM nor STRING, and for a name `<SQUOZE ... T>` cannot squoze.  The
# caller CHTYPEs that answer to MUDREF!-OP without checking it, and MUDREF is
# PRIMTYPE WORD (mudref.mud:1) while a FALSE is PRIMTYPE LIST, so pymdl's
# CHTYPE is RIGHT to refuse.
#
# NOT ESTABLISHED, and the reason this is "unmeasured" rather than a finding
# either way: what `,.ITM` is at that moment, and therefore whether the era
# reached the same FALSE.  An earlier version of this comment blamed the `|`
# read-macro MUDREFIN -- that was wrong and is recorded here because it read
# plausibly: MUDREFIN loads fine, is an RSUBR, and applying it answers a
# proper `#MUDREF *010265455000*`.
_NOT_AN_ERA_REFUSAL = ("STORAGE-TYPES-DIFFER",)


def _pymdl_verdict(name, setup, defn):
    """What THIS compiler says about the shape, in a clean interpreter."""
    ip = pymdl.new_interpreter()
    for s in setup:
        pymdl.evaluate_str(s, ip)
    atom = pymdl.evaluate_str(defn, ip)
    try:
        pycomp.compile_function(ip, ip.gval(atom.name, atom.oblist), atom.name)
        return "compiles"
    except pycomp.Unsupported as e:
        return "REFUSED: %s" % str(e)[:44]
    except Exception as e:  # a BROKE, which the coverage harness counts apart
        return "BROKE: %s" % str(e)[:44]


def _era(ip, ev, setup, defn, call):
    """(era compile result, interpreted answer, era-compiled answer)."""
    for s in setup:
        _ev.evaluate(ip, Reader(s, ip).read())
    atom = _ev.evaluate(ip, Reader(defn, ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        interpreted = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
    except Exception as exc:
        interpreted = "%s: %s" % (type(exc).__name__, str(exc)[:40])
    finally:
        signal.alarm(0)
    # apply COMPILE to the atom we already defined.  NOT EC.compile_function:
    # that evaluates the <DEFINE> itself, and defining it twice hits the
    # redefinition gate (ALREADY-DEFINED-ERRET-NON-FALSE-TO-REDEFINE) -- which
    # is the interpreter being right, since we need the INTERPRETED answer
    # before the compiled one and so must define it ourselves first.
    fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(300)
        result = pymdl.unparse(_ev.apply_evaluated(ip, fn, [atom]))
    except Exception as exc:
        result = "%s: %s" % (type(exc).__name__, str(exc)[:60])
    finally:
        signal.alarm(0)
    value = ip.gval(atom.name, atom.oblist)
    if getattr(value, "type_name", None) != "RSUBR":
        return result, interpreted, None
    ip.out = io.StringIO()
    try:
        signal.alarm(300)
        compiled = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
    except Exception as exc:
        compiled = "%s: %s" % (type(exc).__name__, str(exc)[:40])
    finally:
        signal.alarm(0)
    return result, interpreted, compiled


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="/tmp/pymdl-era-refusals")
    ap.add_argument("--only")
    args = ap.parse_args()
    if not os.path.isdir(EC.MUDDLE) or not os.path.isfile(EC.LOADFILE):
        print("era compiler sources not present (%s); nothing to do" % EC.MUDDLE)
        return 0
    signal.signal(signal.SIGALRM, EC._alarm)
    EC.stage(args.root)
    # WHICH era compiler.  By default the 50 modules load from MDL SOURCE and
    # the whole compiler runs as INTERPRETED MDL on pymdl -- MIT's algorithms,
    # pymdl's interpreter.  With EC_RAW=1 the era FBINs are staged instead and
    # ~933 of its entry points are PDP-10 machine code running on pymdl's
    # emulator, which is the authentic path.  This tool used to ignore EC_RAW
    # entirely (stage_fbins is where it is read, and this never called it), so
    # every verdict it has ever printed was the interpreted compiler's.
    #
    # WHAT AGREEMENT BETWEEN THE TWO PROVES, and what it does not.  Both run
    # ON PYMDL.  So when the fbins and the MDL source decline the same shape,
    # that rules out our staging of the compiler's SOURCE being at fault -- it
    # does NOT distinguish the era's own behaviour from a pymdl substrate
    # defect that both inherit, because both ask pymdl the same questions.
    #
    # Measured, so this is not a hypothetical: compiling symana one function
    # at a time, the two configurations fail the SAME 14 functions in the same
    # order -- and five of those (RETURN-ANA, AGAIN-ANA, GO-ANA, TAG-ANA,
    # SEGMENT-ANA) are provably OURS, the GLOC cell that makes <GASSIGNED?
    # DEBUGSW> true and turns compdec's WARNINGs into signalled ERRORs.
    # Perfect agreement, five of them our own bug.  Read the "era refused it
    # too" column with that in mind; it is evidence, not a certificate.
    wrapped = 0
    if os.environ.get("EC_RAW") and not os.environ.get("EC_SOURCE"):
        wrapped = EC.stage_fbins(args.root)
    ip, ev = EC.load(args.root, verbose=False)
    print(
        "era compiler: %s"
        % ("%d fbins on the emulator (EC_RAW)" % wrapped if wrapped else "MDL source, interpreted")
    )
    print()
    print("%-9s %-9s %-9s %-9s %s" % ("PROBE", "pymdl", "era", "answer", "shape"))
    print("-" * 96)
    rows = []
    for name, setup, defn, call, note in PROBES:
        if args.only and args.only != name:
            continue
        mine = _pymdl_verdict(name, setup, defn)
        result, interpreted, compiled = _era(ip, ev, setup, defn, call)
        # COMPILE RETURNS "DONE" even when it printed COMPILATION ABORTED and
        # left the FUNCTION exactly as it found it -- measured on the era's own
        # CACS, where every <NTH ,ALLACS ...> function comes back "DONE" with
        # no RSUBR anywhere.  So the return string does not answer the question
        # the header asks.  `_era` already decides the real one: `compiled` is
        # None precisely when no RSUBR was produced.
        done = compiled is not None
        if compiled is None:
            answer = "-"
        elif compiled == interpreted:
            answer = "SAME"
        elif (
            "UnimplementedInstruction" in compiled
            or "_Timeout" in compiled
            or "indirect address chain" in compiled
        ):
            # the era emitted an RSUBR and OUR PDP-10 emulator could not run
            # it.  That is a fact about the emulator, not about whether the
            # era compiled the shape correctly, and counting it as DIFFERS
            # would credit our own refusal with the era's agreement.
            answer = "UNRUN"
        else:
            answer = "DIFFERS"
        rows.append((name, mine, done, answer, interpreted, compiled))
        print(
            "%-9s %-9s %-9s %-9s %s"
            % (
                name,
                "no" if mine.startswith(("REF", "BRO")) else "YES",
                "DONE" if done else "no",
                answer,
                note,
            )
        )
        print("%-9s   interpreted %-24s era-compiled %s" % ("", interpreted, compiled))
        if mine.startswith(("REF", "BRO")):
            print("%-9s   %s" % ("", mine))
        if not done:
            # WHY the era produced no RSUBR, not merely that it did not.  "no"
            # alone cannot tell a deliberate era refusal from this probe
            # failing for an unrelated reason, and the difference is the whole
            # verdict.
            print("%-9s   era said: %s" % ("", result[:80]))
            if any(m in result for m in _NOT_AN_ERA_REFUSAL):
                print(
                    "%-9s   ^ NOT AN ERA REFUSAL: that is pymdl failing INSIDE "
                    "the compiler; treat this row as unmeasured" % ""
                )
    print()
    by = {r[0]: r for r in rows}
    if "ADD1" in by and not (by["ADD1"][2] and by["ADD1"][3] == "SAME"):
        print("CONTROL FAILED: ADD1 did not compile-and-agree; the era compiler is")
        print("not answering, so nothing above is a measurement.  Read no further.")
        return 2
    if "DIVG" in by and by["DIVG"][3] != "DIFFERS":
        print("CONTROL FAILED: DIVG did not diverge.  The ANSWER column cannot be")
        print("trusted to notice a divergence, so nothing above is a measurement.")
        return 2
    probes = [r for r in rows if r[0] not in ("ADD1", "DIVG")]
    ours = [r for r in probes if r[2] and r[3] == "SAME"]
    theirs = [r for r in probes if not r[2] or r[3] == "DIFFERS"]
    unrun = [r for r in probes if r[3] == "UNRUN"]
    print("of %d refused shapes measured:" % (len(probes) - len(unrun)))
    print(
        "   OURS to fix (era compiled it AND kept the answer): %s"
        % (" ".join(r[0] for r in ours) or "none")
    )
    print(
        "   era refused it too, or era diverged             : %s"
        % (" ".join(r[0] for r in theirs) or "none")
    )
    if unrun:
        print(
            "   NOT MEASURED (era emitted code our emulator cannot run): %s"
            % " ".join(r[0] for r in unrun)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
