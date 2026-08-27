"""Active loader for **zork-1977-06-12** -- the era's own build, minus GLUE.

The version's README gives the 1977 recipe: PCOMP the four MDL units, then

    :MUD54
    <USE "CODING">
    <FILE-ASSEMBLE "TELL 3" "TELL NBIN">

then GLUE them and <SAVE-IT> a world.  pymdl interprets source instead of
compiling and linking it, so steps 1, 3 and 4 have nothing to do here -- but
STEP 2 IS REAL AND IS PERFORMED.  TELL is MIDAS, and rather than stand in for
it in Python this loader hands tell.3 to the era's own MDL assembler (the
CODING package, interpreted) and runs the PDP-10 code that comes out, on the
in-process machine, with its <*CALL SIOT> serviced through the ITS layer.
There is no Python TELL anywhere in this path.

That is the whole reason this generation is the one carried.  Later Zork takes
a FIX bit mask in TELL's second argument over hundreds of call sites, and the
MIDAS for those generations does not assemble here yet -- so they could only be
played with a Python stand-in, and a stand-in that happens to be right is where
a generational mismatch hides.  June's TELL assembles, so June needs none.

DECL-CHECK IS TURNED OFF, and that is era-faithful rather than a convenience.
The era played Zork COMPILED, where DECLs are not checked, and the source says
so about this very routine -- rooms.mud on SCORE: "and no .SCOR: the routine
answers the CRLF, which is T.  FINISH still DECLs its SCOR as FIX -- the era's
own inconsistency, and DECL-CHECK is off in the compiled world either way."
Interpreting with checking ON turns that inconsistency into a TYPE-MISMATCH
that the era never saw, on <QUIT>.
"""

from __future__ import annotations

import os
import sys

# make src/ (for `import pymdl`/`zork`) and this dir (for `import pymac`) importable
# tests/zork/py -> repo root is three up (there is no version dir any more:
# the suite carries ONE Zork, and the version matrix lives in ~/zork-archive)
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
for _p in (os.path.join(_REPO, "src"), os.path.dirname(os.path.abspath(__file__))):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zork.versions import _load_source_file, _new_core_interpreter

from pymdl import eval as _ev
from pymdl import read
from pymdl.env import MDLError

V_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


ASSEMBLE_SETUP = (
    # coding.mud declares (MESS-CHAN) <OR CHANNEL FALSE> and defaults it to the
    # STRING "TTY:", which fails its own DECL; the other three are read as LVALs
    # by ASSEMBLE's AUX list.  The era's standalone-assembler recipe sets the
    # same four (zork-mdl's asm-tell.sh does).
    "<SET MESSAGE-CHANNEL <>>",
    "<SET LINE-CHANNEL <>>",
    "<SET MAKE-SYM-TABLE <>>",
    "<SET GLUE <>>",
)

# upper.mud sits where UPPERCASE used to live, inside rooms.mud.  Upstream
# extracted it because their compiler miscompiles the "AUX"-initialiser-inside-
# a-MAPR-FUNCTION idiom -- .C never binds to a FIX, the range guard never fires,
# and UPPERCASE silently returns its argument unchanged.  That is a COMPILER
# deviation, not a source one: this loader interprets, so the routine is correct
# either way and the file is simply one more unit.  It is not optional -- LEX
# upcases every word it splits, so a load without it leaves the game unable to
# parse any input at all ("unassigned atom: UPPERCASE" on the first command).
UNITS = ("defs.mud", "rooms.mud", "upper.mud", "mazer.mud", "aact.mud", "foo.mud")


def assemble_tell(interp, *, verbose=True):
    """README step 2: <FILE-ASSEMBLE "TELL 3" "TELL NBIN"> -- for real.

    JUNE ASSEMBLES; JULY'S tell.37 DOES NOT, and the difference is not the
    assembler's competence but what the two files reach for.  June's body is
    <*CALL SIOT>, an ITS call with a fixed number.  July's line 118 is

        <MCALL  2 PRINTSTRING>          ; "DO PRINTSTRING"

    a call to an interpreter SUBR, and assembling it means putting that SUBR's
    ADDRESS in an instruction word.  In the era that is free: an MDL SUBR IS a
    machine word, so the assembler's <PUTBITS> on it just works.  Here a SUBR
    is a Python object with no address, and builtins2.word_val refuses it --
    "expected a PRIMTYPE WORD", on a FIX whose value is the SUBR PRINTSTRING.

    Two further gaps sit behind that one, so nobody mistakes this for a
    one-line fix:

      * pymdl HAS era addresses -- _symbol_addresses reads 559 of them out of
        MUDSAV;SQUOZE TAB55 -- but they are SQUOZE symbols, six characters, so
        the table holds PSTRNG and not PRINTSTRING.  Mapping SUBR names to
        assembler symbols is not mechanical.
      * that table is TAB55, and July 1977 Zork is MDL 54 code.

    Reported by the zork-player session, whose harness wires an `assemble`
    entry for July already, so if this is ever closed July goes pymac-free
    with no change on their side.
    """
    from pymdl.mudbug import load_tool

    load_tool(interp, "CODING")
    _ev.evaluate(interp, read('<USE "CODING">'))
    for form in ASSEMBLE_SETUP:
        _ev.evaluate(interp, read(form))
    _ev.evaluate(interp, read('<FILE-ASSEMBLE "TELL 3" "TELL NBIN" T>'))
    got = _ev.evaluate(interp, read("<TYPE ,TELL>"))
    if getattr(got, "name", None) != "RSUBR":
        raise RuntimeError("tell.3 did not assemble to an RSUBR (got %r)" % (got,))
    if verbose:
        print("  ASSEMBLE tell.3      -> RSUBR (the era's own MIDAS)")


def _working_root():
    """A throwaway copy of the tree to assemble in.

    <FILE-ASSEMBLE "TELL 3" "TELL NBIN"> WRITES its output beside its input, as
    it did in 1977.  Pointed at the vendored corpus that drops a tell.nbin into
    it on every load -- a build product inside material whose whole point is
    that it is byte-identical to the tape, and MANIFEST.tsv would rightly call
    it a file with no row.  So the era's write happens in a copy."""
    import shutil
    import tempfile

    root = tempfile.mkdtemp(prefix="zork-06-12-")
    for f in ("tell.3",) + UNITS:
        shutil.copy(os.path.join(V_ROOT, f), os.path.join(root, f))
    return root


def load_june(interp=None, *, verbose=True):
    """Assemble TELL, then load the four MDL units and foo.  Returns
    (interp, report) with per-file (name, forms_ok, total, asm, first_err)."""
    interp = interp or _new_core_interpreter()
    root = _working_root()
    interp._file_root = root
    assemble_tell(interp, verbose=verbose)
    report = []
    for unit in UNITS:
        path = os.path.join(root, unit)
        ok, total, asm, first = _load_source_file(interp, path)
        report.append((unit, ok, total, asm, first))
        if verbose:
            print(
                f"  FLOAD {unit:12} {ok:4d}/{total:<4d} "
                f"asm={asm:<3d} {'OK' if first is None else first}"
            )
    # the era ran this game compiled, so nothing checked its DECLs (see the
    # module docstring; SCORE/FINISH disagree about SCOR and the source says so)
    _ev.evaluate(interp, read("<DECL-CHECK <>>"))
    return interp, report


def load_zork(interp=None, *, verbose=True, stop_on_error=False):
    """The suite's entry point.  ``stop_on_error`` is accepted for API parity."""
    return load_june(interp, verbose=verbose)


def play(commands=None, interp=None, out=None):
    """Boot the game and run the command loop.

    ``commands`` = a list of input lines for scripted play; if omitted, reads
    from stdin interactively.  Returns the interpreter.
    """
    interp, _ = load_zork(interp, verbose=False)
    if out is not None:
        interp.out = out
    if commands is not None:
        interp.input_lines = list(commands)
    else:
        interp.input_reader = lambda: input()
    # START sets up WINNER/HERE and prints the banner; RDCOM is the command loop.
    evaluate = _ev.evaluate
    evaluate(interp, read('<START "WHOUS">'))
    try:
        evaluate(interp, read("<RDCOM>"))
    except SystemExit:
        pass
    except MDLError as e:
        irr = " ".join(str(getattr(i, "value", i)) for i in e.irritants)
        interp.out.write(f"\n[pymdl: unfinished path: {e.message}{(' ' + irr) if irr else ''}]\n")
    interp._aborting = False
    interp._depth = 0
    return interp


if __name__ == "__main__":
    interp, rep = load_june()
    ok = sum(r[1] for r in rep if isinstance(r[1], int))
    tot = sum(r[2] for r in rep if isinstance(r[2], int))
    print(
        f"\nzork-1977-06-12: {ok}/{tot} forms from authentic source "
        f"({100 * ok // max(1, tot)}%), TELL assembled from its own MIDAS"
    )
