"""Atom-level SUBRs: SPNAME ATOM, plus identity helpers.

Full OBLIST machinery (LOOKUP/INSERT/MOBLIST) arrives in Phase 3; these are the
pieces the manual examples and basic programs need now.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


def _argerr(err, who):
    """The 55 names the argument POSITION with the SUBR as the irritant:
    <PNAME 5> is FIRST-ARG-WRONG-TYPE PNAME, <ASCII "AB"> FIRST-ARG-WRONG-TYPE
    ASCII (2026-08-16), where pymdl said a plain ARG-WRONG-TYPE."""
    e = MDLError(err, T.Atom(who))
    e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
    return e


@subr("SPNAME")
def s_spname(interp, args):
    """<SPNAME atom> -- the ATOM's PNAME as a STRING that shares its
    storage (15.7.3): a PUT into it is ATTEMPT-TO-MUNG-ATOMS-PNAME."""
    a = args[0]
    if not isinstance(a, T.Atom):
        raise _argerr("FIRST-ARG-WRONG-TYPE", "SPNAME")
    s = T.String(a.name)
    s._atom_pname = True
    return s


@subr("ATOM")
def s_atom(interp, args):
    """<ATOM string> -- a brand-new ATOM of that PNAME, guaranteed on no OBLIST
    (ch15.7.4).  It PRINTs with a ``!-#FALSE ()`` trailer and is distinct from
    every other ATOM (even same-PNAME ones).  A CHARACTER argument makes the
    one-character PNAME -- era witness: PP's own
    <SETG NULL <INSERT <ATOM <ASCII 127>> <ROOT>>> (pprint.mud)."""
    s = args[0]
    if isinstance(s, T.Character):
        s = T.String(s.ch)
    if not isinstance(s, T.String):
        raise _argerr("FIRST-ARG-WRONG-TYPE", "ATOM")
    a = T.Atom(s.value)
    a.uninterned = True
    return a


@subr("PNAME")
def s_pname(interp, args):
    """<PNAME atom> -- a fresh copy of the ATOM's PNAME (15.7.3)."""
    a = args[0]
    if not isinstance(a, T.Atom):
        raise _argerr("FIRST-ARG-WRONG-TYPE", "PNAME")
    return T.String(a.name)


@subr("ASCII")
def s_ascii(interp, args):
    """<ASCII fix> -> CHARACTER for that code; <ASCII char> -> its FIX code."""
    a = args[0]
    if isinstance(a, T.Fix):
        # an ASCII code is 7-bit, and a FIX outside 0..177 octal is
        # ARGUMENT-OUT-OF-RANGE blamed on ASCII -- MDL 55's own answer to
        # <ASCII -1> (mdl55_errors, 2026-08-29).  This raised
        # BAD-ASCII-CHARACTER, a real appendix-4 name but not the one the
        # era uses here.
        if not (0 <= a.value <= 127):
            e = MDLError("ARGUMENT-OUT-OF-RANGE", T.Atom("ASCII"))
            e._era_args = [T.Atom("ARGUMENT-OUT-OF-RANGE", "ERRORS"), T.Atom("ASCII")]
            raise e
        return T.Character(chr(a.value))
    if isinstance(a, T.Character):
        return T.Fix(ord(a.ch))
    raise _argerr("FIRST-ARG-WRONG-TYPE", "ASCII")
