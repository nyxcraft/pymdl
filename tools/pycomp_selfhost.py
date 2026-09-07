"""How much of the era compiler can OUR compiler compile?

`era_selfhost.py` asks whether the ERA compiler can compile its own source.
That number was always meant as a CEILING for the native one: whatever the
1980 compiler manages on this corpus is what a faithful reimplementation may
aspire to, and as of 2026-09-06 the era compiler manages all of it -- 885 of
885, with every remaining loss a timeout or one of our own stand-ins.

So this asks the same question of `pymdl/pycomp.py`, over the SAME corpus,
with the same name extraction and the same fresh-image-per-file discipline, so
the two numbers mean the same thing and can be put side by side.

WHAT IS AND IS NOT COUNTED, matching era_selfhost exactly:

  * the unit is a FUNCTION the file DEFINEs and the image holds.  A name the
    image does not carry as a FUNCTION is bucketed, not silently dropped.
  * "compiled" means the compiler RETURNED something, not that the result is
    correct.  The era bar has the same limit and says so; agreement is what
    tests/test_pycomp.py checks on the 14 samples.
  * pycomp declines by raising Unsupported, which is a REFUSAL and not a
    crash.  Those are counted separately from exceptions, because a compiler
    that knows what it cannot do is in a different state from one that breaks,
    and collapsing the two would hide which.

    python tools/pycomp_selfhost.py              every module
    python tools/pycomp_selfhost.py cacs newrep  just these
    SECONDS=300 python tools/pycomp_selfhost.py  a bigger per-function budget
"""

import collections
import os
import signal
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import era_compiler as EC
import era_selfhost as ES

from pymdl import pycomp

STAGE = "/tmp/pymdl-pycomp-selfhost"


def main():
    signal.signal(signal.SIGALRM, EC._alarm)
    mods = sys.argv[1:] or os.environ.get("MODS", "").split()
    if not mods:
        mods = sorted(f[:-4] for f in os.listdir(ES.CDIR) if f.endswith(".mud"))
    per_fn = int(os.environ.get("SECONDS", "150"))
    budget = float(os.environ.get("BUDGET", "30000"))
    EC.stage(STAGE)
    tot = ok = 0
    buckets = collections.Counter()
    t0 = time.time()
    for mod in mods:
        path = os.path.join(ES.CDIR, mod + ".mud")
        if not os.path.isfile(path):
            continue
        names = ES._defined_names(open(path, encoding="latin-1", errors="replace").read())
        if not names:
            continue
        try:
            ip, _ev = EC.load(STAGE, verbose=False)  # a fresh image per FILE
        except Exception as exc:
            print("%-9s LOAD FAILED %s" % (mod, str(exc)[:50]), flush=True)
            continue
        m_ok = m_tot = 0
        for nm in names:
            if time.time() - t0 > budget:
                break
            a = ES._atom_of(ip, nm, mod)
            if a is None:
                buckets["not in image"] += 1
                m_tot += 1
                continue
            fn = ip.gvals.get((nm, a.oblist))
            if getattr(fn, "type_name", None) != "FUNCTION":
                buckets["not loaded as a FUNCTION"] += 1
                m_tot += 1
                continue
            m_tot += 1
            try:
                signal.alarm(per_fn)
                r = pycomp.compile_function(ip, fn, nm)
                signal.alarm(0)
                if r is None:
                    buckets["compiler returned None"] += 1
                else:
                    m_ok += 1
            except pycomp.Unsupported as exc:
                signal.alarm(0)
                buckets["Unsupported: " + str(exc)[:58]] += 1
            except Exception as exc:
                signal.alarm(0)
                buckets["%s: %s" % (type(exc).__name__, str(exc)[:48])] += 1
        ok += m_ok
        tot += m_tot
        print(
            "%-9s %3d/%-4d running %d/%d = %.1f%%  (%.0fm)"
            % (mod, m_ok, m_tot, ok, tot, 100.0 * ok / max(tot, 1), (time.time() - t0) / 60),
            flush=True,
        )
    print("\nPYCOMP SELF-HOST: %d/%d = %.1f%%" % (ok, tot, 100.0 * ok / max(tot, 1)))
    refused = sum(c for w, c in buckets.items() if w.startswith("Unsupported"))
    print("  declined (Unsupported): %d      other: %d" % (refused, tot - ok - refused))
    print("why the rest did not:")
    for why, count in buckets.most_common(25):
        print("  %4d  %s" % (count, why))


if __name__ == "__main__":
    main()
