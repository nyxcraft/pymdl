#!/usr/bin/env python3
"""Compile a module with MIMC-under-pymdl and compare with MIT's own M-code.

The archive carries 80 modules as BOTH the `.mud` MIMC read and the `.mima` it
emitted, so MIT left an answer key.  This is the bar that measures against it:
for each function, compile it here and line the opcodes up with the era's.

    PYTHONPATH=src python tools/mim_compare.py            # hash
    PYTHONPATH=src python tools/mim_compare.py hash peep  # named modules
    PYTHONPATH=src python tools/mim_compare.py --all      # every pair we have
    PYTHONPATH=src python tools/mim_compare.py hash -v    # print both sides

WHAT IS COMPARED is the OPCODE SEQUENCE, not the text.  The text differs for
reasons that are ours rather than the compiler's -- we print an OBLIST trailer
where the era's reading path made the name bare, `#FCN-ATOM F` where MIMC's
printer writes a ^Z, `#ADECL [T FIX]` where MIM writes `T:FIX` -- and none of
those is a difference in the code generated.  The opcodes are.

A function the era compiled under <IFSYS "TOPS20"> as well as "UNIX" carries
both arms; ours carries whichever the interpreter is set for.  Arms are
dropped from both sides before comparing (--arms keeps them).

This is a MEASUREMENT, not a test: the number it prints is where the work is,
and it is expected to be short of 100% until MIMC's type analysis has
everything it reads on the era's machine.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pymdl
from pymdl.mim import compiler, load_text


#: where the era's own .mima live, vendored first then the archive
def _mima_dir():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    vendored = os.path.join(here, "tests", "data", "era", "muddle", "mim", "development", "mim")
    if os.path.isdir(vendored):
        return vendored
    return os.path.expanduser("~/muddle/mim/development/mim")


def _era_functions(path, system):
    """The era's .mima, read by our own loader."""
    interp = pymdl.new_interpreter()
    return load_text(interp, open(path, encoding="latin-1").read(), system=system).functions


def _ours(module, system, verbose=False):
    """Compile every function of *module* with MIMC, newest definition wins."""
    interp, _report = compiler.load()
    src = os.path.join(compiler.SOURCE_ROOT, module + ".mud")
    n, err = compiler._load_file(interp, src)
    if err:
        return None, f"{module}.mud stopped after {n} forms: {err[:120]}"
    compiler._run(interp, '<USE "CDRIVE">')
    # a module's own functions live on its INTERNAL oblist, "I" + its name
    oblist = "I" + module.upper()
    atoms = compiler.functions_of(interp, oblist) or compiler.functions_of(interp, module.upper())
    out = {}
    for atom in atoms:
        try:
            code = compiler.compile_function(interp, atom)
            out[atom.name] = [_op(x) for x in getattr(code, "items", code)]
        except Exception as e:  # a gap, recorded rather than raised
            out[atom.name] = f"{type(e).__name__}: {str(e)[:60]}"
    return out, None


def _op(instr):
    """The opcode of one emitted instruction, or None for a label."""
    from pymdl import types as T

    if isinstance(instr, T.Atom):
        return None  # a label
    if isinstance(instr, T.Form) and instr.items and isinstance(instr.items[0], T.Atom):
        return instr.items[0].name
    return "?"


def _era_ops(fn, keep_arms):
    ops = []
    for ins in fn.code:
        if not keep_arms and ins.op in ("IFSYS", "ENDIF"):
            continue
        ops.append(ins.op)
    return ops


def compare(module, system="UNIX", keep_arms=False, verbose=False):
    era_path = os.path.join(_mima_dir(), *module.split("/")) + ".mima"
    if not os.path.exists(era_path):
        for sub in ("mimc", "20", "20c", "vaxc", "boot"):
            p = os.path.join(_mima_dir(), sub, module + ".mima")
            if os.path.exists(p):
                era_path = p
                break
    if not os.path.exists(era_path):
        return None, f"no era .mima for {module}"
    era = _era_functions(era_path, system)
    ours, err = _ours(module, system, verbose)
    if err:
        return None, err
    rows = []
    for name, era_fn in era.items():
        mine = ours.get(name)
        want = _era_ops(era_fn, keep_arms)
        if mine is None:
            rows.append((name, "not compiled", len(want), 0))
        elif isinstance(mine, str):
            rows.append((name, mine, len(want), 0))
        else:
            got = [o for o in mine if o is not None]
            same = got == want
            rows.append((name, "SAME" if same else "differs", len(want), len(got)))
            if verbose and not same:
                print(f"    {name}: era {want}")
                print(f"    {name}: ours {got}")
    return rows, None


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("modules", nargs="*", default=None, help="module names (default: hash)")
    ap.add_argument("--all", action="store_true", help="every .mud with a .mima beside it")
    ap.add_argument("--system", default="UNIX", choices=("UNIX", "TOPS20", "VAX"))
    ap.add_argument("--arms", action="store_true", help="keep IFSYS arms in the comparison")
    ap.add_argument("-v", "--verbose", action="store_true", help="print both opcode lists")
    args = ap.parse_args(argv)

    mods = args.modules or ["hash"]
    if args.all:
        mods = sorted(
            os.path.basename(p)[:-4]
            for p in glob.glob(os.path.join(compiler.SOURCE_ROOT, "*.mud"))
            if os.path.exists(os.path.join(_mima_dir(), "mimc", os.path.basename(p)[:-4] + ".mima"))
        )
    total = same = 0
    for module in mods:
        rows, err = compare(module, args.system, args.arms, args.verbose)
        if err:
            print(f"{module}: {err}")
            continue
        s = sum(1 for r in rows if r[1] == "SAME")
        total += len(rows)
        same += s
        print(f"\n{module}: {s}/{len(rows)} functions match MIT's opcodes")
        print(f"  {'function':28} {'verdict':14} {'era':>5} {'ours':>5}")
        for name, verdict, nwant, ngot in rows:
            print(f"  {name:28} {verdict[:14]:14} {nwant:5} {ngot:5}")
    if len(mods) > 1:
        print(f"\nTOTAL: {same}/{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
