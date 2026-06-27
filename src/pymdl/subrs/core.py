"""Atom-level SUBRs: SPNAME ATOM, plus identity helpers.

Full OBLIST machinery (LOOKUP/INSERT/MOBLIST) arrives in Phase 3; these are the
pieces the manual examples and basic programs need now.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


@subr("SPNAME")
def s_spname(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("SPNAME needs an ATOM", a)
    return T.String(a.name)


@subr("ATOM")
def s_atom(interp, args):
    s = args[0]
    if not isinstance(s, T.String):
        raise MDLError("ATOM needs a STRING", s)
    return T.Atom(s.value)


@subr("PNAME")
def s_pname(interp, args):
    return s_spname(interp, args)


@subr("ASCII")
def s_ascii(interp, args):
    """<ASCII fix> -> CHARACTER for that code; <ASCII char> -> its FIX code."""
    a = args[0]
    if isinstance(a, T.Fix):
        return T.Character(chr(a.value))
    if isinstance(a, T.Character):
        return T.Fix(ord(a.ch))
    raise MDLError("ASCII needs a FIX or CHARACTER", a)
