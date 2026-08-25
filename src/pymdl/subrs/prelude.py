"""Standard-library macros MDL programs rely on but that aren't in core MDL.

These were resident in the version-104 environment:
NEWSTRUC, FLAGWORD, PSETG and MSETG.  Implemented in Python here so the
interpreter can load the world files; the faithful MDL definitions
(81prim.mud) can replace them.  TELL was here too until 2026-08-25; it is
the GAME's routine and lives in the game's pymac now.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import fsubr, subr


@fsubr("NEWSTRUC")
def f_newstruc(interp, forms):
    """<NEWSTRUC NAME PRIMTYPE  FIELD1 DECL1  FIELD2 DECL2 ...>

    Registers the type and binds each field name's GVAL to an OFFSET (slot i),
    so ,FIELD is the index and <FIELD struct> reads the slot.
    """
    if len(forms) < 2:
        raise MDLError("NEWSTRUC needs a name and primtype")
    name, primtype = forms[0], forms[1]
    interp.newtypes[name.name] = primtype.name if isinstance(primtype, T.Atom) else "VECTOR"
    rest = forms[2:]
    slot = 0
    i = 0
    while i < len(rest):
        field = rest[i]
        # standalone STRING markers ("REST", "OPTIONAL", "NULL", a leader-count
        # STRING, etc.) don't introduce a field — skip them without pairing
        if isinstance(field, T.String):
            i += 1
            continue
        i += 2  # skip the field's element DECL
        if not isinstance(field, T.Atom):
            continue
        slot += 1
        # The OFFSET's Pattern (ch14.8) is the STRUCTURE it applies to, i.e. this
        # NEWTYPE -- so <FIELD wrong-structure> errors -- not the field's own type.
        interp.setg(field.name, T.Offset(slot, name), field.oblist)
    return name


@fsubr("FLAGWORD")
def f_flagword(interp, forms):
    """<FLAGWORD NAME1 tester1 NAME2 tester2 ...> — bind each NAMEi to bit i."""
    bit = 0
    i = 0
    while i < len(forms):
        nm = forms[i]
        i += 2  # skip the tester that follows each name
        if isinstance(nm, T.Atom):
            interp.setg(nm.name, T.Fix(1 << bit), nm.oblist)
            bit += 1
    return T.Atom("T")


@subr("PSETG")
def s_psetg(interp, args):
    if not isinstance(args[0], T.Atom):
        raise MDLError("PSETG needs an ATOM", args[0])
    return interp.setg(args[0].name, args[1], args[0].oblist)


@subr("MSETG")
def s_msetg(interp, args):
    if not isinstance(args[0], T.Atom):
        raise MDLError("MSETG needs an ATOM", args[0])
    return interp.setg(args[0].name, args[1], args[0].oblist)
