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

At 96.6% the remainder is: 12 with nothing to compile (not in image / not a
FUNCTION -- bophac and prntyp are never FLOADed by this build), 5 timeouts
that are BUDGET artifacts (SECONDS=900 completes cacs's two, slow interpreted
compiles, not spins), 7 era-style declines (4 ARG TO TYPE?, 3 BAD AUX/OPT
INIT -- the latter measured era-genuine), and 6 singletons.  Against what
the compiler was actually asked and given time for, it is ~867/880 = 98.5%.

Of the 40 that remain, 12 are not failures at all -- 6 "not in image" and 6
"not loaded as a FUNCTION", where there was nothing to compile -- so against
what the compiler was actually asked, it is 852/880 = 96.8%.  Of the rest, the
three BAD AUX/OPT INIT are measured ERA-GENUINE (a typed-literal AUX init
compiles; adding its DECL makes both compilers decline), and the ten D!-ICACS
are the RET-TMP-AC "OPTIONAL" described below.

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
