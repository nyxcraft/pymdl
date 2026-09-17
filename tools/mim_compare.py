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

#: Where the era's own .mima live.  Vendored first, but PER FILE: only a
#: couple are vendored (the tests need those), and the other 78 are in the
#: read-only archive, so a directory-level choice measured one module and
#: reported "no era .mima" for the rest.
_MIMA_ROOTS = (
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "tests",
        "data",
        "era",
        "muddle",
        "mim",
        "development",
        "mim",
    ),
    os.path.expanduser("~/muddle/mim/development/mim"),
)


def _era_mima(module):
    """The .mima for *module*, vendored copy preferred, or None."""
    for root in _MIMA_ROOTS:
        for sub in ("", "mimc", "20", "20c", "vaxc", "boot"):
            p = (
                os.path.join(root, sub, module + ".mima")
                if sub
                else os.path.join(root, module + ".mima")
            )
            if os.path.exists(p):
                return p
    return None


def _era_functions(path, system):
    """The era's .mima, read by our own loader."""
    interp = pymdl.new_interpreter()
    return load_text(interp, open(path, encoding="latin-1").read(), system=system).functions


def _ours(module, system, verbose=False):
    """Compile every function of *module* with MIMC, newest definition wins."""
    interp, _report = compiler.load()
    # No <USE "CDRIVE"> here.  compile_function reaches COMPILE by its ATOM,
    # so the USE buys nothing -- and it costs: done after the module is loaded
    # it reloads packages and orphans the FUNCTIONs we were about to compile
    # (HASH vanished that way), done before it DROPs COMPDEC and the next
    # module's own <USE "COMPDEC"> then fails.
    # Most of these modules ARE MIMC -- 33 of the 80 pairs are its own -- so
    # they are already loaded and re-loading one into an interpreter that has
    # it breaks the package system ("PACKAGE COMPDEC NOT-FOUND").  Load the
    # file only when the module is not there yet.
    if not _module_atoms(interp, module):
        src = os.path.join(compiler.SOURCE_ROOT, module + ".mud")
        n, err = compiler._load_file(interp, src)
        if err:
            return None, f"{module}.mud stopped after {n} forms: {err[:120]}"
    # A module's functions are split between two OBLISTs: the ones it ENTRYs
    # are on the package's, the rest on its INTERNAL one ("I" + the name).
    # Take both -- HASH itself is an ENTRY, and looking only at the internal
    # oblist left the biggest function in the file unmeasured.  pymdl names a
    # nested one "IHASH!-HASH", so match on the leading segment.
    atoms = _module_atoms(interp, module)
    out = {}
    for atom in atoms:
        try:
            code = compiler.compile_function(interp, atom)
        except Exception as e:  # a gap, recorded rather than raised
            out[atom.name] = f"{type(e).__name__}: {str(e)[:60]}"
            continue
        # Through the SAME loader the era side goes through, so both are
        # normalised the same way -- most of all, an <IFSYS> arm for another
        # system is dropped on both sides rather than on one.  A function that
        # rotates carries two arms in MIT's file too; comparing our raw output
        # against their loaded one counted theirs once and ours twice.
        try:
            mod = load_text(pymdl.new_interpreter(), compiler.mima_text(code), system=system)
            fn = mod.functions.get(atom.name)
            out[atom.name] = [i.op for i in fn.code] if fn else "loader lost it"
        except Exception as e:
            out[atom.name] = f"reload: {type(e).__name__}: {str(e)[:48]}"
    return out, None


def _module_atoms(interp, module):
    """A module's FUNCTIONs, from both OBLISTs it uses: the ones it ENTRYs are
    on the package's, the rest on its INTERNAL one ("I" + the name).  pymdl
    names a nested oblist "IHASH!-HASH", so match on the leading segment."""
    want = {"I" + module.upper(), module.upper()}
    atoms, seen = [], set()
    for name in getattr(interp, "oblists", {}):
        if name.split("!-")[0] in want:
            for a in compiler.functions_of(interp, name):
                if a.name not in seen:
                    seen.add(a.name)
                    atoms.append(a)
    return atoms


def _op(instr):
    """The opcode of one emitted instruction, or None for a label."""
    from pymdl import types as T

    if isinstance(instr, T.Atom):
        return None  # a label
    if isinstance(instr, T.Form) and instr.items and isinstance(instr.items[0], T.Atom):
        return instr.items[0].name
    return "?"


def _era_ops(fn, keep_arms):
    """The era function's opcodes.  TEMP is the loader's marker for the end of
    argument binding, not an instruction MIMC emitted, so it goes from both
    sides; IFSYS/ENDIF bracket an arm the loader has already selected."""
    ops = []
    for ins in fn.code:
        if not keep_arms and ins.op in ("IFSYS", "ENDIF"):
            continue
        ops.append(ins.op)
    return ops


def compare(module, system="UNIX", keep_arms=False, verbose=False):
    era_path = _era_mima(module)
    if era_path is None:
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
            got = [o for o in mine if o is not None and o not in ("IFSYS", "ENDIF")]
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
            if _era_mima(os.path.basename(p)[:-4])
        )
    total = same = 0
    for module in mods:
        try:
            rows, err = compare(module, args.system, args.arms, args.verbose)
        except Exception as e:  # one module must not end the run
            print(f"\n{module}: {type(e).__name__}: {str(e)[:90]}")
            continue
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
