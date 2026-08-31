"""Boot SPELUNK, the synthetic five-room world.

The load is the assembled-code round trip the game corpus used to prove:
FILE-ASSEMBLE turns speak.3 into a real RSUBR nbin in a temporary working
copy (the assembler WRITES beside its input, so the repo sources stay
read-only), the nbin loads, and the world's SAY path calls the machine code
through the glue every turn.  DECL-CHECK stays ON -- stricter than the era
game got.
"""

import io
import os
import shutil
import tempfile

import pymdl
from pymdl import eval as _ev
from pymdl import read  # noqa: F401  (kept for callers below)
from pymdl.env import MDLError
from pymdl.reader import Reader

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
UNITS = ("defs.mud", "world.mud", "verbs.mud")


def _working_root():
    """A temp copy of the sources: FILE-ASSEMBLE writes its nbin beside its
    input, and the suite's own tree must never be written."""
    root = tempfile.mkdtemp(prefix="pymdl-spelunk-")
    for f in ("speak.3",) + UNITS:
        shutil.copy(os.path.join(SRC, f), os.path.join(root, f))
    return root


def load_world(interp=None, *, verbose=False):
    """Assemble BLESS, load it, load the three source units.  Returns the
    interpreter with the world defined and HERE at FIELD."""
    if interp is None:
        interp = pymdl.new_interpreter()
        interp.out = io.StringIO()
    root = _working_root()
    interp._file_root = root
    from pymdl.mudbug import load_tool

    load_tool(interp, "CODING")
    _ev.evaluate(interp, Reader('<USE "CODING">', interp).read())
    # coding.mud declares (MESS-CHAN) <OR CHANNEL FALSE> and defaults it to
    # the STRING "TTY:", which fails its own DECL; the other three are read
    # as LVALs by ASSEMBLE's AUX list.  The same four the era's standalone
    # assembler recipe sets.
    for form in (
        "<SET MESSAGE-CHANNEL <>>",
        "<SET LINE-CHANNEL <>>",
        "<SET MAKE-SYM-TABLE <>>",
        "<SET GLUE <>>",
    ):
        _ev.evaluate(interp, Reader(form, interp).read())
    _ev.evaluate(interp, Reader('<FILE-ASSEMBLE "SPEAK 3" "SPEAK NBIN" T>', interp).read())
    _ev.evaluate(interp, Reader('<FLOAD "SPEAK NBIN">', interp).read())
    for unit in UNITS:
        _ev.evaluate(
            interp,
            Reader('<FLOAD "%s">' % unit.replace(".mud", " MUD").upper(), interp).read(),
        )
    return interp


def play(commands, interp=None, out=None):
    """Boot and run the command loop over scripted input; the transcript."""
    if interp is None:
        interp = load_world()
    if out is None:
        out = io.StringIO()
    interp.out = out
    interp.input_lines = list(commands)
    _ev.evaluate(interp, Reader("<START>", interp).read())
    try:
        _ev.evaluate(interp, Reader("<RDCOM>", interp).read())
    except SystemExit:
        pass
    except MDLError as e:
        out.write("\n[pymdl error: %s]\n" % e.message)
    return out.getvalue()
