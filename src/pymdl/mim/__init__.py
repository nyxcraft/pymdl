"""MIM -- Machine-Independent MDL -- the M-code machine.

MIM is the virtual machine Blank and Reeve designed (1981-84) to carry MDL
off the PDP-10: MIMC, a compiler written in MDL, emits M-code; MUM, the
interpreter rewritten in MDL, is compiled to it; the machine runs on whatever
hardware has an M-code interpreter.  Its design document and difference list
survive in ~/muddle/mim (doc.mss, mim.txt); ~/mdl106.changes rounds 6-9
record what was established about it.

This package is that machine, in Python, over pymdl's own objects:

    loader.py   reads .mima -- the M-code MIMC emits, which is MDL syntax --
                into Modules of Functions, with pymdl's own reader
    machine.py  executes it; an MSUBR is installed as its ATOM's GVAL, so
                M-code and pymdl SUBRs call each other through GVAL alike
    dialect.py  MIM's own MDL, installed on one interpreter (mim.txt's list)
    compiler.py runs MIMC itself -- the MDL->M-code compiler, vendored as
                mdl/mimc -- so pymdl produces M-code as well as running it

The flavour is the UNIX MIM: 32-bit words, native 32-bit ROT.  The corpus
carries three arms -- <IFSYS "TOPS20">, <IFSYS "VAX">, <IFSYS "UNIX"> -- and
the TOPS-20 arm spends five instructions emulating the 32-bit rotate the UNIX
arm does in one, so the UNIX arm is the machine's natural target.
"""

from . import compiler, dialect  # noqa: F401
from .loader import Function, Instr, Module, load_file, load_text  # noqa: F401
from .machine import Machine, MimError, MSubr  # noqa: F401
