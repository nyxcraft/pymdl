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

A failure here is NOT automatically ours: the compiler declining and saying so
is the largest bucket, and at least one such decline is a bug in the module
REVISION this stages rather than in pymdl (see era_refusals.py's GDECLNTH).
Read the buckets, not just the total.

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
recursion.  So either the era never reached that branch with an AC, or it had
the same latent bug and never tripped it, and the open question is whether
pymdl puts an AC where the era's structures had a TEMP or a DATUM.  Not
resolved; recorded so the next look starts here.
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


def _atom_of(ip, nm):
    for _obname, ob in getattr(ip, "oblists", {}).items():
        a = getattr(ob, "table", {}).get(nm)
        if a is not None and (nm, a.oblist) in ip.gvals:
            return a
    return None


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
        names = re.findall(
            r"<DEFINE\s+([A-Z0-9?!\-\*=&:.]+)",
            open(path, encoding="latin-1", errors="replace").read(),
        )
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
