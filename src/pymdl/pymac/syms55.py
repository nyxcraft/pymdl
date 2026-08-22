"""The release-55 interpreter symbol table (MUDSAV;SQUOZE TAB55).

The era's own export of its DDT symbols: (squoze-name, address) pairs.  SQUOTA
answers from it, the FIXUP records were validated against it, and the emulator
keys its interpreter SERVICES on these addresses -- a jump to *703120* in
era-linked code means FINIS because this table says so.

The era file is BINARY, so the data lives as text where the era kept it,
mdl/mudsav/squoze.tab55.txt, beside ddt.syms55 -- the fuller DDT table, which
has always been text here.  This module reads and renders; it used to hold the
1031 numbers itself.

A site's own MUDSAV;SQUOZE TAB55 under the file root still wins over this one,
as it should: a differently-linked interpreter needs ITS table, not ours.
"""
import os

from pymdl import its36

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "mdl", "mudsav", "squoze.tab55.txt")


def read():
    words = []
    with open(_DATA, encoding="latin-1") as fh:
        for line in fh:
            line = line.split(";", 1)[0].strip()
            if line:
                words.extend(int(w, 8) for w in line.split())
    return words


def write(path):
    """Render the table back into the era's itstar-evacuated file form."""
    with open(path, "wb") as fh:
        fh.write(its36.encode(read()))
    return path


def __getattr__(name):
    if name == "WORDS":
        return read()
    raise AttributeError(name)
