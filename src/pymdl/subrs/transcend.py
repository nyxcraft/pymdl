"""The transcendental functions: SQRT SIN COS ATAN LOG EXP (ch18.2).

They take a FIX or a FLOAT and answer a FLOAT, and they are the one corner of
the arithmetic where pymdl's substrate shows: the era computed these on PDP-10
hardware floats and this computes them on Python's, so the last bits can
differ.  That is platform substrate, not a gap -- doubles ARE this machine's
floats -- and the era observables are the tests.

Split out of spec_subrs.py, which had accumulated ch18 arithmetic beside ch19
RSUBR machinery, locatives, TYPE constructors and DECL-CHECK.  The group is
7 functions with NO edge back, measured by tools/split_closure.py.
"""

from __future__ import annotations

import math

from .. import types as T
from ..env import MDLError
from .registry import subr


def _fnum(o, who):
    if isinstance(o, (T.Fix, T.Float)):
        return float(o.value)
    raise MDLError(f"{who} needs a number", o)


@subr("SQRT")
def s_sqrt(interp, args):
    return T.Float(math.sqrt(_fnum(args[0], "SQRT")))


@subr("SIN")
def s_sin(interp, args):
    return T.Float(math.sin(_fnum(args[0], "SIN")))


@subr("COS")
def s_cos(interp, args):
    return T.Float(math.cos(_fnum(args[0], "COS")))


@subr("ATAN")
def s_atan(interp, args):
    return T.Float(math.atan(_fnum(args[0], "ATAN")))


@subr("LOG")
def s_log(interp, args):
    return T.Float(math.log(_fnum(args[0], "LOG")))


@subr("EXP")
def s_exp(interp, args):
    return T.Float(math.exp(_fnum(args[0], "EXP")))
