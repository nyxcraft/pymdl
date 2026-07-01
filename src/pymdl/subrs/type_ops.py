"""Type machinery: TYPE PRIMTYPE CHTYPE CHUTYPE NEWTYPE ALLTYPES."""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


@subr("TYPE")
def s_type(interp, args):
    return T.Atom(args[0].type_name)


@subr("PRIMTYPE")
def s_primtype(interp, args):
    # appendix-3: TUPLE is its own PRIMTYPE ("vector on the control stack"),
    # though pymdl shares VECTOR storage for it internally.
    if getattr(args[0], "type_name", None) == "TUPLE":
        return T.Atom("TUPLE")
    return T.Atom(args[0].primtype)


def _typeprim_of(interp, name):
    """The PRIMTYPE of a TYPE name, or None if it is not a known TYPE (mirrors
    TYPEPRIM without raising)."""
    from .spec_subrs import _BUILTIN_PRIMTYPE      # lazy: avoid import cycle
    if name in _BUILTIN_PRIMTYPE:
        return _BUILTIN_PRIMTYPE[name]
    if name in interp.newtypes:
        pt = interp.newtypes[name]
        return _BUILTIN_PRIMTYPE.get(pt, pt)
    return None


@subr("CHTYPE")
def s_chtype(interp, args):
    obj, ty = args[0], args[1]
    if not isinstance(ty, T.Atom):
        raise MDLError("CHTYPE needs a type ATOM", ty)
    name = ty.name
    # CHARACTER and FIX are both PRIMTYPE WORD, so CHTYPE between them reinterprets
    # the word (ch6): a CHARACTER's word is its ASCII code (<CHTYPE !\Q FIX> => 81)
    # and back (<CHTYPE 65 CHARACTER> => !\A).  EDIT/ZAP compare chars this way.
    if name == "FIX" and isinstance(obj, T.Character):
        return T.Fix(ord(obj.ch))
    if name == "CHARACTER" and isinstance(obj, T.Fix):
        return T.Character(chr(obj.value & 0x7F))
    # 6.3.4: target must name a TYPE, and <PRIMTYPE any> must equal <TYPEPRIM type>.
    target_prim = _typeprim_of(interp, name)
    if target_prim is None:
        raise MDLError("CHTYPE: not a type", ty)
    if getattr(obj, "primtype", None) != target_prim:
        raise MDLError("CHTYPE: PRIMTYPE of object is not TYPEPRIM of type", obj, ty)
    return _shallow_copy(obj).chtype(name)


@subr("CHUTYPE")
def s_chutype(interp, args):
    # change a UVECTOR's uniform element type; permissive in Phase 2
    obj, ty = args[0], args[1]
    new = _shallow_copy(obj)
    new._utype = ty.name if isinstance(ty, T.Atom) else None
    return new


@subr("NEWTYPE")
def s_newtype(interp, args):
    name, primtype = args[0], args[1]
    if not (isinstance(name, T.Atom) and isinstance(primtype, T.Atom)):
        raise MDLError("NEWTYPE needs (ATOM ATOM ...)", name)
    interp.newtypes[name.name] = primtype.name
    return name


@subr("ALLTYPES")
def s_alltypes(interp, args):
    # 6.4.1: every ATOM that TYPE or PRIMTYPE can return -- the full predefined set
    # (appendix-3), then any NEWTYPEs.  The leading order is kept stable because the
    # game indexes fixed slots (<PUT <ALLTYPES> 6 <7 <ALLTYPES>>>); pymdl returns a
    # fresh VECTOR (not the interpreter's own TYPE vector), so that PUT is a no-op.
    from .spec_subrs import _BUILTIN_PRIMTYPE      # lazy: avoid import cycle
    lead = ["FIX", "FLOAT", "ATOM", "LIST", "FORM", "VECTOR", "UVECTOR",
            "STRING", "CHARACTER", "FUNCTION", "SUBR", "FSUBR", "FALSE",
            "SEGMENT", "TUPLE"]
    seen = set(lead)
    names = list(lead)
    for n in _BUILTIN_PRIMTYPE:                    # the rest of the predefined TYPEs
        if n not in seen:
            seen.add(n); names.append(n)
    for n in interp.newtypes:
        if n not in seen:
            seen.add(n); names.append(n)
    return T.Vector([T.Atom(n) for n in names])


def _shallow_copy(obj):
    if isinstance(obj, T.Bytes):                  # carry the byte-size (CHTYPE keeps it)
        new = T.Bytes(list(obj.items), getattr(obj, "byte_size", 8))
        new.type_name = obj.type_name
        return new
    if isinstance(obj, T._Seq):
        new = type(obj)(list(obj.items)); new.type_name = obj.type_name
        return new
    if isinstance(obj, T.Fix):
        return T.Fix(obj.value)
    if isinstance(obj, T.Float):
        return T.Float(obj.value)
    if isinstance(obj, T.String):
        return T.String(obj.value)
    if isinstance(obj, T.Character):
        return T.Character(obj.ch)
    if isinstance(obj, T.Atom):
        return T.Atom(obj.name, obj.oblist)
    return obj
