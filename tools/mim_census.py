#!/usr/bin/env python3
"""Census of an M-code corpus against the machine: what it uses, what runs.

    PYTHONPATH=src python tools/mim_census.py [DIR-or-.mima ...] [--system UNIX]

Default corpus: ~/muddle/mim/development/mim (PDP-10/muddle's checkout), every
*/*.mima under it.  For each file: does the loader read it (the compiler
modules need COMPDEC's types for their %<OFFSET ...> literals, and say so);
how many functions and instructions; and across the corpus, every opcode by
frequency with a mark for whether the Machine implements it, every hint kind,
every SYSOP, and the <IFSYS> arms met.  The table is the round-by-round
worklist: the unimplemented opcodes at the top of it are the next ones.
"""

from __future__ import annotations

import argparse
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pymdl
from pymdl import types as T
from pymdl.mim import Machine, load_file

DEFAULT_ROOT = os.path.expanduser("~/muddle/mim/development/mim")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="*", help="directories or .mima files (default: the corpus)")
    ap.add_argument("--system", default="UNIX", choices=("UNIX", "TOPS20", "VAX"))
    ap.add_argument("--top", type=int, default=200, help="opcode rows to print")
    args = ap.parse_args(argv)

    files = []
    for p in args.paths or [DEFAULT_ROOT]:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.mima"))) + sorted(
                glob.glob(os.path.join(p, "*", "*.mima"))
            )
        else:
            files.append(p)
    if not files:
        print("no .mima files found", file=sys.stderr)
        return 2

    implemented = set(Machine._ops)
    ops = collections.Counter()
    hints = collections.Counter()
    sysops = collections.Counter()
    ifsys = collections.Counter()
    nfun = ninstr = ok = 0
    failed = []
    for f in files:
        interp = pymdl.new_interpreter()  # a fresh interpreter per module: no cross-talk
        text = open(f, encoding="latin-1").read()
        for arm in ("UNIX", "TOPS20", "VAX"):
            ifsys[arm] += text.count(f'<IFSYS "{arm}">')
        try:
            mod = load_file(interp, f, system=args.system)
        except Exception as e:
            failed.append((f, f"{type(e).__name__}: {str(e)[:90]}"))
            continue
        ok += 1
        nfun += len(mod.functions)
        for fn in mod.functions.values():
            for ins in fn.code:
                ninstr += 1
                ops[ins.op] += 1
                for h in ins.hints:
                    if h.items and isinstance(h.items[0], T.Atom):
                        hints[h.items[0].name] += 1
                if ins.op == "SYSOP" and ins.args:
                    a = ins.args[0]
                    name = a.items[1].name if isinstance(a, T.Form) else getattr(a, "name", "?")
                    sysops[name] += 1

    rel = lambda p: os.path.relpath(p, DEFAULT_ROOT) if p.startswith(DEFAULT_ROOT) else p
    print(f"files: {ok} loaded, {len(failed)} failed;  {nfun} functions, {ninstr} instructions")
    print(f"IFSYS arms in the text: {dict(ifsys)};  loaded with system={args.system}")
    if failed:
        print("\nnot loaded:")
        for f, why in failed:
            print(f"  {rel(f):40} {why}")
    done = sum(n for op, n in ops.items() if op in implemented)
    print(
        f"\nopcodes: {len(ops)} distinct; {sum(1 for o in ops if o in implemented)} implemented, "
        f"covering {done}/{ninstr} instructions ({100.0 * done / max(ninstr, 1):.1f}%)"
    )
    print(f"{'opcode':16} {'count':>7}  machine")
    for op, n in ops.most_common(args.top):
        print(f"{op:16} {n:7}  {'yes' if op in implemented else '--'}")
    if hints:
        print("\nhints: " + "  ".join(f"{k}:{v}" for k, v in hints.most_common()))
    if sysops:
        print(
            f"\nSYSOPs ({len(sysops)} distinct): "
            + "  ".join(f"{k}:{v}" for k, v in sysops.most_common())
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
