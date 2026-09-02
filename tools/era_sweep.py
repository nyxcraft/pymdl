#!/usr/bin/env python3
"""How much of MDLLIB the era MDL compiler compiles, running interpreted on
pymdl -- the reproducible instrument behind the number.

Method, each piece the result of a measured correction:

* every top-level DEFINE from the library sources (the same 439 the pycomp
  coverage harness scores);
* a FRESH compiler load every few functions: even the interpreted compiler's
  assembly output consumes the PDP-10 bridge's marshal heap, and a
  single-session sweep measures the heap, not the compiler;
* each function's own PACKAGE is <USE>d before its compile -- the era
  compiled files WITH their environment loaded, and without it a function
  referencing its package's NEWTYPEs dies in analysis ("ARG TO TYPE? NOT A
  TYPE" for its own CURSOR), which is a fact about the harness, not the
  compiler;
* the staging serves the era image's own in-core symbol table (5365 symbols,
  harvested from ts.mud55) rather than the 515-symbol export -- see stage().

    PYTHONPATH=src python3 tools/era_sweep.py [--limit N]

Reading the buckets: STORAGE-TYPES-DIFFER is the fixup path's ATOSQ finding
no DDT symbol for a SUBR the function references.  Some of those are the
ERA'S OWN (RETURN has no symbol even in the image's full table -- measured --
so a fixup naming the RETURN SUBR dies on era hardware too); the rest are
names whose DDT label differs from the SUBR's MDL name, which a name-keyed
lookup cannot bridge.  "left TYPE=FUNCTION" is COMPILE printing one of its
own *** ERROR messages and aborting -- read the captured output before
calling it a bug in anything.
"""

import argparse
import collections
import importlib.util
import io
import os
import re
import signal
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in ("tools", "src", "tests"):
    sys.path.insert(0, os.path.join(ROOT, _p))
os.environ.pop("EC_RAW", None)

import era_compiler as EC

import pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader

_spec = importlib.util.spec_from_file_location(
    "mh", os.path.join(ROOT, "tests", "test_pycomp_mdllib.py")
)
mh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mh)

LIB = os.path.join(ROOT, "src", "pymdl", "mdl", "mdllib")
BATCH = 12


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="/tmp/pymdl-era-sweep")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seconds", type=int, default=90, help="per-compile budget")
    args = ap.parse_args()
    if not os.path.isdir(EC.MUDDLE) or not os.path.isfile(EC.LOADFILE):
        print("era compiler sources not present (%s); nothing to do" % EC.MUDDLE)
        return 0
    signal.signal(signal.SIGALRM, EC._alarm)
    EC.stage(args.root)
    plain = pymdl.new_interpreter()
    defs = mh._defines(plain)
    if args.limit:
        defs = defs[: args.limit]
    pkg_of = {}
    for f in sorted(set(f for f, _, _ in defs)):
        try:
            head = open(os.path.join(LIB, f), encoding="latin-1", errors="replace").read(400)
        except OSError:
            continue
        m = re.search(r'<R?PACKAGE\s+"([^"]+)"', head)
        if m:
            pkg_of[f] = m.group(1)
    ok = 0
    buckets = collections.Counter()
    ip = None
    used = set()
    t0 = time.time()
    for n, (fil, name, fnobj) in enumerate(defs):
        if n % BATCH == 0:
            ip, _ = EC.load(args.root, verbose=False)
            used = set()
            if n % 60 == 0:
                print("  %3d/%d ok=%d (%.0fs)" % (n, len(defs), ok, time.time() - t0), flush=True)
        pkg = pkg_of.get(fil)
        if pkg and pkg not in used:
            used.add(pkg)
            ip.out = io.StringIO()
            try:
                signal.alarm(120)
                _ev.evaluate(ip, Reader('<USE "%s">' % pkg, ip).read())
            except Exception:
                pass  # a package that will not load leaves its functions to fail visibly
            finally:
                signal.alarm(0)
        src = "<DEFINE ZS%d %s>" % (
            n,
            " ".join(pymdl.unparse(b) for b in [fnobj.arglist] + list(fnobj.body)),
        )
        try:
            signal.alarm(25)
            atom = _ev.evaluate(ip, Reader(src, ip).read())
            signal.alarm(0)
        except Exception:
            signal.alarm(0)
            buckets["could not DEFINE here"] += 1
            continue
        ip.out = io.StringIO()
        try:
            signal.alarm(args.seconds)
            fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
            _ev.apply_evaluated(ip, fn, [atom])
            signal.alarm(0)
            ty = getattr(ip.gval(atom.name, atom.oblist), "type_name", None)
            good = ty in ("RSUBR", "RSUBR-ENTRY")
            if not good:
                buckets["left TYPE=%s (see the *** output)" % ty] += 1
        except Exception as e:
            signal.alarm(0)
            good = False
            buckets[type(e).__name__ + ": " + str(e)[:44]] += 1
        ok += good
    print(
        "\ninterpreted era compiler over MDLLIB: %d/%d compiled to RSUBR (%.1f%%)  [%.0fs]"
        % (ok, len(defs), 100.0 * ok / max(1, len(defs)), time.time() - t0)
    )
    print("why not, most common first:")
    for r, c in buckets.most_common(14):
        print("   %3d  %s" % (c, r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
