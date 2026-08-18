"""Reach an ITS .CALL site: FLOAD a corpus binary and APPLY what it defines.

The corpus sweep (reports/2026-08-14-corpus-binary-sweep.md) LOADED all 749
unique binaries and none stopped on an unbridged .CALL -- because a load
never runs the code.  `callscan` finds 200 .CALL sites in 50 binaries, 43 of
them LOAD-OK, so the sites are reachable by APPLYING an entry rather than by
loading harder.

    python3 tools/probes/probe_itscall.py 9006255/mbprog/corblk.nbin
    python3 tools/probes/probe_itscall.py 9006255/mbprog/corblk.nbin PAGE-IN 1
"""
import os
import sys

sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
import pymdl                                               # noqa: E402
from pymdl.reader import Reader                            # noqa: E402
from pymdl import eval as ev                               # noqa: E402

ROOT = os.path.expanduser("~/mdl-1971-1987/mdl")


def run(rel, entry=None, args=()):
    path = os.path.join(ROOT, rel)
    snap = os.path.join(ROOT, rel.split("/")[0])
    interp = pymdl.new_interpreter()
    interp._file_root = snap
    # Diff the GVALs, not the oblists.  Boot pre-interns a long list of root
    # atoms (round 32), so a binary can define CORE-BLOCK, PAGE-FIND and
    # PAGE-GIVE and add NO atom to any oblist -- an oblist diff reports "0
    # new" for a file that just defined three RSUBRs.
    before = set(interp.gvals)
    src = '<FLOAD "%s">' % path
    try:
        ev.evaluate(interp, Reader(src, interp).read())
    except Exception as exc:
        print("LOAD FAILED: %s: %s" % (type(exc).__name__, exc))
        return
    fresh = sorted(set(interp.gvals) - before)
    print("loaded %s; %d newly assigned globals" % (rel, len(fresh)))
    applicable = []
    for key in fresh:
        t = getattr(interp.gvals.get(key), "type_name", None)
        if t in ("RSUBR", "RSUBR-ENTRY", "SUBR", "FSUBR", "FUNCTION", "MACRO"):
            applicable.append((key[0], t))
    print("applicable: %d" % len(applicable))
    for name, t in applicable[:40]:
        print("   %-28s %s" % (name, t))
    if entry is None:
        return
    form = "<%s%s>" % (entry, "".join(" " + x for x in args))
    print("\n-- applying %s" % form)
    try:
        val = ev.evaluate(interp, Reader(form, interp).read())
        print("VALUE %s" % val)
    except Exception as exc:
        print("%s: %s" % (type(exc).__name__, exc))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, sys.argv[3:])
