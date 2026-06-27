"""Standard-library macros Zork relies on but that aren't in its source.

These were resident in the version-104 environment (see docs/PHASE0.md §4):
NEWSTRUC, FLAGWORD, PSETG, MSETG, and TELL.  Implemented in Python here so the
interpreter can load the world files; the faithful MDL definitions
(81tell-repl.mud / 81prim.mud) can replace TELL in Phase 4.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from ..printer import princ
from .. import eval as _ev
from .registry import subr, fsubr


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
        decl = rest[i + 1] if i + 1 < len(rest) else None
        i += 2
        if not isinstance(field, T.Atom):
            continue
        slot += 1
        interp.setg(field.name, T.Offset(slot, decl), field.oblist)
    return name


@fsubr("FLAGWORD")
def f_flagword(interp, forms):
    """<FLAGWORD NAME1 tester1 NAME2 tester2 ...> — bind each NAMEi to bit i."""
    bit = 0
    i = 0
    while i < len(forms):
        nm = forms[i]
        i += 2                      # skip the tester that follows each name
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


_POST_CRLF = 1
_PRE_CRLF = 2


@fsubr("TELL")
def f_tell(interp, forms):
    """TELL: print STRING/value args in order; FIX args are CRLF control bits
    (1=POST-CRLF, 2=PRE-CRLF, 0=none); default is POST-CRLF if no bits given.
    Atoms D/CR are handled (D prints the current object's short description,
    as used by the melee tables); other atoms print via PRINC.
    """
    vals = [_ev.evaluate(interp, f) for f in forms]
    bits = None
    for v in vals:
        if isinstance(v, T.Fix):
            bits = (bits or 0) | v.value
    if bits is None:
        bits = _POST_CRLF
    if bits & _PRE_CRLF:
        interp.out.write("\n")
    for v in vals:
        if isinstance(v, T.Fix):
            continue                       # control bits, not printed
        if isinstance(v, T.Atom):
            if v.name in ("CR", "CRLF"):
                interp.out.write("\n")
            elif v.name == "D":
                interp.out.write(_describe_current(interp))
            else:
                interp.out.write(princ(v))
        else:
            interp.out.write(princ(v))
    if bits & _POST_CRLF:
        interp.out.write("\n")
    interp.setg("TELL-FLAG", T.Atom("T"))
    return T.Atom("T")


def _describe_current(interp):
    """The 'D' token: short description of the object being talked about
    (the parser direct object ,PRSO), used by the melee message tables."""
    if interp.gassigned("PRSO"):
        obj = interp.gval("PRSO")
        if isinstance(obj, T._Seq) and obj.length() >= 3:
            d = obj.nth(3)               # ODESC2 slot
            if isinstance(d, T.String):
                return d.value
    return "creature"
