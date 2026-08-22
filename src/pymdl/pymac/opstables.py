"""The compiler's opcode tables (env-manual ch5 / BTB;OPS).

BOPHAC's BEGIN-HACK does <READB> of PS:<COMPIL>OPS.VEC and OPS.OVEC into two
IUVECTORs bound to ,OPT and ,OOPT.  The words are (squoze-name, opcode-word)
pairs, and they are LOAD-BEARING: staging zeros in their place takes the
compiler bar from 14 to 0.

The era files are itstar-evacuated BINARY.  pymdl keeps no binaries, so the
DATA lives where the era kept it -- mdl/compil/ops.vec.txt and ops.ovec.txt,
octal words in file order, beside the sources BOPHAC loads with them -- and
this module only reads and renders.  It used to BE the data, 400 lines of
Python holding 1676 numbers; data belongs in a data file.

`write()` renders a table back into the itstar form, which is what a staged
root needs: BOPHAC opens a FILE, not a Python list.
"""
import os

from pymdl import its36

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "mdl", "compil")


def read(name):
    """The words of one table: `name` is "ops.vec" or "ops.ovec"."""
    words = []
    with open(os.path.join(_DATA, name + ".txt"), encoding="latin-1") as fh:
        for line in fh:
            line = line.split(";", 1)[0].strip()
            if line:
                words.extend(int(w, 8) for w in line.split())
    return words


def write(path, table):
    """Render a table into the itstar-evacuated form BEGIN-HACK opens."""
    with open(path, "wb") as fh:
        fh.write(its36.encode(table))
    return path


def __getattr__(name):                      # OPT / OOPT, read on first use
    if name == "OPT":
        return read("ops.vec")
    if name == "OOPT":
        return read("ops.ovec")
    raise AttributeError(name)
