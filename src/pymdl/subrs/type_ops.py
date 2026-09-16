"""Type machinery: TYPE PRIMTYPE CHTYPE CHUTYPE NEWTYPE ALLTYPES."""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


@subr("TYPE")
def s_type(interp, args):
    # The atom TYPE answers is the type's IDENTITY, not just its spelling.  A
    # NEWTYPE registers under a specific ATOM (s_newtype records it in
    # _newtype_atoms, and s_alltypes already answers from there); minting a
    # fresh bare atom here made <==? <TYPE #SAVED-STATE ()> SAVED-STATE>
    # answer #FALSE whenever SAVED-STATE lives on a package oblist -- which is
    # every compiler NEWTYPE.  chkdcl's DTMATCH opens with <=? .PAT1 .PAT2>,
    # so <TYPE-OK? SAVED-STATE SAVED-STATE> failed against ITSELF and every
    # AUX initialiser written as a NEWTYPE literal died BAD AUX/OPT INIT
    # (cacs SAVE-STATE, codgen COND-GEN and BOOL-GEN).  Builtin types never
    # showed it: their atom IS the bare one.
    nm = args[0].type_name
    a = interp.__dict__.get("_newtype_atoms", {}).get(nm)
    return a if a is not None else T.Atom(nm)


@subr("PRIMTYPE")
def s_primtype(interp, args):
    # The PRIMTYPE of the object's TYPE (TYPEPRIM), which is what MDL reports -- so a
    # value CHTYPEd across storage classes answers by its TYPE, not its Python class.
    # (appendix-3: TUPLE is its own PRIMTYPE; ACTIVATION's is FRAME though it is
    # stored as an ATOM.)  Fall back to the Python primtype for an untracked TYPE.
    pt = _typeprim_of(interp, getattr(args[0], "type_name", None))
    return T.Atom(pt if pt is not None else args[0].primtype)


def _typeprim_of(interp, name):
    """The PRIMTYPE of a TYPE name, or None if it is not a known TYPE (mirrors
    TYPEPRIM without raising)."""
    from .spec_subrs import _BUILTIN_PRIMTYPE, builtin_primtype  # lazy: import cycle

    if name in _BUILTIN_PRIMTYPE:
        return builtin_primtype(interp, name)  # a dialect may re-primtype it
    if name in interp.newtypes:
        pt = interp.newtypes[name]
        r = builtin_primtype(interp, pt)
        return r if r is not None else pt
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
        return T.Fix(getattr(obj, "word", ord(obj.ch)))
    if name == "CHARACTER" and isinstance(obj, T.Fix):
        c = T.Character(chr(obj.value & 0x7F))
        if obj.value & ~0x7F:
            # the full 36-bit word survives the reinterpretation (ch6) -- e.g.
            # the INT-channel EOF signal *777777000003* (-1 || ^C, ch11.9)
            c.word = obj.value
        return c
    # FLOAT and FIX are both PRIMTYPE WORD; CHTYPE reinterprets the 36-bit PDP-10
    # word (ch6), so <CHTYPE <MIN> FIX> (greatest FLOAT) => 2^35-1, not a relabel.
    if name == "FIX" and isinstance(obj, T.Float):
        w = getattr(obj, "_word", None)  # a CHTYPEd word round-trips
        if w is None:
            w = T.float_to_word(obj.value)
        return T.Fix(w - (1 << 36) if w & (1 << 35) else w)  # sign-extend
    if name == "FLOAT" and isinstance(obj, T.Fix):
        w = obj.value & ((1 << 36) - 1)
        fl = T.Float(T.word_to_float(w))
        fl._word = w  # the era CHTYPE is bit identity: the word
        return fl  # rides along (the printer's octal punt)
    # 6.3.4: target must name a TYPE, and <PRIMTYPE any> must equal <TYPEPRIM type>.
    target_prim = _typeprim_of(interp, name)
    if target_prim is None:
        # MDL 55: "*ERROR* BAD-TYPE-NAME CHTYPE" (mdl55_errors, 2026-08-29)
        _e = MDLError("BAD-TYPE-NAME", T.Atom("CHTYPE"))
        _e._era_args = [T.Atom("BAD-TYPE-NAME", "ERRORS"), T.Atom("CHTYPE")]
        raise _e
    if target_prim == "FRAME" and _typeprim_of(interp, getattr(obj, "type_name", None)) == "FRAME":
        # the stack types (20.8): a FRAME or ACTIVATION may become an
        # ENVIRONMENT, an ACTIVATION a FRAME; nothing becomes an ACTIVATION
        # (the 55: <CHTYPE <FRAME> ACTIVATION> is CANT-CHTYPE-INTO)
        if name == "ACTIVATION":
            e = MDLError("CANT-CHTYPE-INTO", ty)
            e._era_args = [T.Atom("CANT-CHTYPE-INTO", "ERRORS"), ty, T.Atom("CHTYPE")]
            raise e
        act = (
            getattr(obj, "_frame", None)
            or getattr(obj, "_activation", None)
            or getattr(obj, "_env_frame", None)
        )
        if act is not None:
            if name == "FRAME":
                from .control import _frame_obj

                return _frame_obj(act)
            if name == "ENVIRONMENT":
                e = T.Atom("ENVIRONMENT")
                e._env_threshold = act._seq
                e._env_process = getattr(act, "_process", None)
                e._env_frame = act
                e.type_name = "ENVIRONMENT"
                return e
    obj_prim = getattr(obj, "primtype", None)
    # `target_prim` came from the TYPE table, which a dialect may have
    # rewritten (MIM gives FIX PRIMTYPE FIX where 55 gives WORD), while
    # `obj_prim` is the Python storage class and still says WORD.  Put the
    # object's side through the same table so the two are compared in one
    # vocabulary; without it MIMC cannot compile <* .N 3>, whose generator
    # CHTYPEs between FIX and TYPE-C.  No override, no change.
    _over = getattr(interp, "_mim_primtypes", None)
    if _over is not None:
        obj_prim = _over.get(getattr(obj, "type_name", None), _over.get(obj_prim, obj_prim))
    if obj_prim != target_prim:
        # the 55 (2026-08-16): a PRIMTYPE mismatch is STORAGE-TYPES-DIFFER
        # CHTYPE -- appendix 4's own example is <CHTYPE 1 LIST>.
        # CANT-CHTYPE-INTO is the OTHER case: primtypes agree but the target
        # may not be built by relabeling (<CHTYPE 1 SUBR>), handled below.
        e = MDLError("STORAGE-TYPES-DIFFER", T.Atom("CHTYPE"))
        e._era_args = [T.Atom("STORAGE-TYPES-DIFFER", "ERRORS"), T.Atom("CHTYPE")]
        raise e
    # appendix 4's own example: <CHTYPE 1 SUBR> is CANT-CHTYPE-INTO -- a
    # plain word cannot become interpreter code by relabeling; appendix 3's
    # X flag: nothing may be CHTYPEd to ILLEGAL (the 55: CANT-CHTYPE-INTO
    # ILLEGAL CHTYPE)
    if (name in ("SUBR", "FSUBR") and not isinstance(obj, (T.Subr, T.Fsubr))) or name == "ILLEGAL":
        e = MDLError("CANT-CHTYPE-INTO", ty)
        e._era_args = [T.Atom("CANT-CHTYPE-INTO", "ERRORS"), ty, T.Atom("CHTYPE")]
        raise e
    check_newtype_decl(interp, obj, ty)
    if isinstance(obj, (T.Subr, T.Fsubr)) and name not in ("SUBR", "FSUBR"):
        # A SUBR's PRIMTYPE is WORD because on the era a SUBR *is* a word --
        # its entry address -- so <CHTYPE ,ASCII FIX> is legal MDL and yields
        # a NUMBER there.  Relabeling our Subr OBJECT instead produced
        # `#FIX #SUBR ASCII`: something wearing type FIX with no numeric value
        # in it, which every word operation then refused --
        #
        #     <+ <CHTYPE ,ASCII FIX> 0>            ARG-WRONG-TYPE
        #     <PUTBITS <CHTYPE ,ASCII FIX> ...>    expected a PRIMTYPE WORD
        #
        # and the second is how symana's ASCII-ANA dies: comcod builds an
        # instruction out of the SUBR it is compiling a call to.  Answer with
        # the address, which is what the word HELD; ISUBRAD already computes
        # it (release symbol table via the era assembly label, falling back to
        # a stable stand-in).  The identity is not preserved -- it was not on
        # the era either, where the result is just a number and getting back
        # to the SUBR means looking the address up again.
        from .nlibdb import s_subrad

        w = s_subrad(interp, [obj])
        if isinstance(w, T.Fix):
            return T.Fix(w.value).chtype(name)
    return _share_data_part(obj).chtype(name)


def check_newtype_decl(interp, obj, ty):
    """14.6: an object about to be CHTYPEd (or read as a #TYPE literal) to a
    NEWTYPE that carries the optional DECL Pattern must satisfy it -- when DECL
    checking is on (14.7.1).  The Pattern lives in the (type-atom, DECL)
    association, so a PUT there replaces the check."""
    name = ty.name if isinstance(ty, T.Atom) else ty
    if not getattr(interp, "enforce_decl", False):
        return
    if name not in getattr(interp, "newtypes", {}):
        return
    from ..decl import _named_decl, matches

    pat = _named_decl(interp, ty if isinstance(ty, T.Atom) else T.Atom(name))
    if pat is not None and not matches(interp, obj, pat):
        raise MDLError(
            "DECL violation: CHTYPE to %s does not satisfy its NEWTYPE DECL%s"
            % (name, _decl_blame(interp, obj, pat)),
            obj,
        )


def _decl_blame(interp, obj, pat):
    """Name the element that failed, for a structured Pattern.  A NEWTYPE DECL
    like AC's runs to nine element patterns; saying which one rejected the
    value (and what it holds) turns a wall into a lead."""
    from ..decl import matches
    from ..printer import unparse

    items = getattr(pat, "items", None)
    vals = getattr(obj, "items", None)
    if not items or vals is None or len(items) < 2:
        return ""
    for k, el in enumerate(items[1:]):
        if k >= len(vals):
            return " (fewer elements than the pattern: %d vs %d)" % (len(vals), len(items) - 1)
        try:
            if matches(interp, vals[k], el):
                continue
        except Exception:
            continue
        try:
            return " -- element %d is %s, wanted %s" % (
                k + 1,
                unparse(vals[k])[:40],
                unparse(el)[:50],
            )
        except Exception:
            return " -- element %d" % (k + 1)
    if len(vals) != len(items) - 1:
        return " (element count %d, pattern wants %d)" % (len(vals), len(items) - 1)
    return ""


@subr("CHUTYPE")
def s_chutype(interp, args):
    # change a UVECTOR's uniform element type; permissive in Phase 2
    obj, ty = args[0], args[1]
    # 7.6.5.2: the first argument IS a UVECTOR.  MDL 55 (2026-08-16):
    # <CHUTYPE 5 LIST> is FIRST-ARG-WRONG-TYPE CHUTYPE -- pymdl reached for
    # .items and died of an AttributeError
    if getattr(obj, "primtype", None) != T.UVECTOR_PT:
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("CHUTYPE"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("CHUTYPE")]
        raise e
    new_ty = ty.name if isinstance(ty, T.Atom) else None
    # current UTYPE: an explicit _utype, else the elements' shared TYPE (LOSE for a
    # fresh <IUVECTOR n>)
    cur = getattr(obj, "_utype", None)
    if cur is None and getattr(obj, "items", None):
        cur = getattr(obj.items[0], "type_name", None)
    if new_ty is not None and cur == "LOSE" and new_ty != "LOSE":
        # §7.6.5.2 exception: a UTYPE LOSE UVECTOR CHUTYPEs to *any* type, its LOSE
        # place-holders becoming "empty" objects of that type (as for GROW):
        # <CHUTYPE <IUVECTOR 2> FORM> => ![<> <>!], ... LIST => ![() ()!].  CHUTYPE
        # mutates in place ("all references reflect the change"), so replace the
        # backing slice and return the same object.
        end = getattr(obj, "_end", None)
        T.check_not_pure(obj.store)
        obj.store[obj.offset : end] = [_empty_element(interp, new_ty) for _ in obj.items]
        obj._utype = new_ty
        return obj
    # era CHUTYPE mutates IN PLACE ("all references reflect the change") and
    # the uniform type code IS every element's TYPE -- retag the elements
    # (fresh retyped words; the originals elsewhere are untouched), so a
    # [REST WORD]-style DECL sees what era saw (PDUMP's FIXUP-MUNG relies
    # on <CHUTYPE fixups WORD>)
    if new_ty is not None:
        # 7.6.5.2: the new UTYPE must have the current one's TYPEPRIM (the
        # 55: <CHUTYPE ![A B!] FIX> is STORAGE-TYPES-DIFFER; ATOM elements
        # cannot be retagged in place at all -- <CHUTYPE ![A B!] LINK> is
        # CANT-CHTYPE-INTO LINK -- since the interned ATOM IS the object)
        if _typeprim_of(interp, new_ty) is None:
            raise MDLError("BAD-TYPE-NAME", ty)
        if cur is not None and _typeprim_of(interp, cur) != _typeprim_of(interp, new_ty):
            raise MDLError("STORAGE-TYPES-DIFFER", obj)
        if any(isinstance(el, T.Atom) for el in obj.items) and new_ty != cur:
            e = MDLError("CANT-CHTYPE-INTO", ty)
            e._era_args = [T.Atom("CANT-CHTYPE-INTO", "ERRORS"), ty, T.Atom("CHUTYPE")]
            raise e
        T.check_not_pure(obj.store)
        end = getattr(obj, "_end", None)
        obj.store[obj.offset : end] = [
            el.chtype(new_ty) if hasattr(el, "chtype") else el for el in obj.items
        ]
        obj._utype = new_ty
        return obj
    new = _shallow_copy(obj)
    new._utype = new_ty
    return new


def _empty_element(interp, type_name):
    """An "empty" object of TYPE *type_name* (§7.6.4): a zero WORD, or an empty
    structure of the right PRIMTYPE, CHTYPEd to *type_name*."""
    from .spec_subrs import _primtype_of

    pt = _primtype_of(interp, type_name)
    if pt == "LIST":
        base = T.Form([]) if type_name == "FORM" else T.List([])
    elif pt == "VECTOR":
        base = T.Vector([])
    elif pt == "UVECTOR":
        base = T.Uvector([])
    elif pt == "STRING":
        base = T.String("")
    elif pt == "BYTES":
        base = T.Bytes([], 8)
    else:  # WORD (and any fallback): a zero word
        base = T.Fix(0)
    return base if base.type_name == type_name else base.chtype(type_name)


@subr("NEWTYPE")
def s_newtype(interp, args):
    name, primtype = args[0], args[1]
    if not (isinstance(name, T.Atom) and isinstance(primtype, T.Atom)):
        raise MDLError("NEWTYPE needs (ATOM ATOM ...)", name)
    interp.newtypes[name.name] = primtype.name
    # keep the ATOM itself, not just its PNAME: a TYPE named on a package
    # OBLIST (<NEWTYPE MUDREF!-OP WORD>) must come back out of <ALLTYPES> as
    # THAT atom, or the assembler's <MEMQ .TYP <ALLTYPES>> misses it and
    # TYPE-CODE reports BAD TYPE-CODE
    interp.__dict__.setdefault("_newtype_atoms", {})[name.name] = name
    # ... and keep EVERY atom a name has been NEWTYPEd under, not just the
    # last.  Under PACKAGE loading two modules can each <NEWTYPE ADDRESS:PAIR
    # LIST> -- compdec.mud:944 and comcod.mud:49 both do -- and those are two
    # different ATOMs on two oblists.  The era never saw this: its build was
    # flattened fbins with bare atoms, so there was one ADDRESS:PAIR and one
    # entry.  Here the dict above keeps only the last, and ALLTYPES caches by
    # NAME, so whichever module NEWTYPEd first owns the vector slot for good
    # -- and notana's analyzer tests membership by IDENTITY:
    #
    #     <OR <MEMQ <NODE-NAME .N> <ALLTYPES>>
    #         <MESSAGE ERROR "ARG TO TYPE? NOT A TYPE " .NOD>>
    #
    # so comcod's own <TYPE? .ADR ADDRESS:PAIR> was rejected as "not a type"
    # while the type plainly existed.  Every registered atom goes in the
    # vector, which is also what the era would have had if its packages HAD
    # been separate: two atoms, two entries.
    _seen = interp.__dict__.setdefault("_newtype_atom_list", {}).setdefault(name.name, [])
    if not any(a is name for a in _seen):
        _seen.append(name)
    if len(args) > 2:
        # 14.6: the optional QUOTEd Pattern is saved as an association (item =
        # the TYPE's ATOM, indicator = DECL) and checked on every CHTYPE to the
        # NEWTYPE; a later NEWTYPE or a PUT into the association replaces it.
        from .assoc import putprop

        putprop(interp, name, T.Atom("DECL"), args[2])
    return name


@subr("ALLTYPES")
def s_alltypes(interp, args):
    # 6.4.1: "the very TYPE vector the interpreter uses: look, but don't touch."
    # Return ONE persistent VECTOR -- stable identity (<==? <ALLTYPES> <ALLTYPES>>
    # is T) and PUTs into it persist -- and append any TYPEs defined since the last
    # call, so it always reflects the current set (the predefined ATOMs, appendix-3,
    # then NEWTYPEs).  The lead order is fixed because the game indexes slots
    # (<PUT <ALLTYPES> 6 <7 <ALLTYPES>>>).  (pymdl resolves TYPEs by name, so PUTting
    # this VECTOR does not reconfigure the type system -- but the manual forbids it.)
    from .spec_subrs import _BUILTIN_PRIMTYPE  # lazy: avoid import cycle

    st = interp.__dict__.get("_alltypes")
    if st is None:
        # MDL 55's own vector, measured on ecomp.55save 2026-09-10: element
        # k+1 is the TYPE whose code is k, and the codes no TYPE is named for
        # hold the ATOM INTERNAL.  Codes 0-82 (NUMPRI) are the built-ins; the
        # image's NEWTYPEs follow in creation order, as they do here.  UNASSM
        # indexes this vector BY CODE (<NTH <ALLTYPES> <+ code 1>>) to name a
        # TYPE-CODE, and a game PUTs into it by position, so the order is the
        # era's and not a convenience.
        lead = (
            "LOSE FIX FLOAT CHARACTER INTERNAL SUBR FSUBR UNBOUND INTERNAL "
            "ILLEGAL TIME LIST FORM SEGMENT FUNCTION CLOSURE LOCL FALSE INTERNAL "
            "UVECTOR OBLIST VECTOR CHANNEL LOCV INTERNAL INTERNAL TAG PROCESS "
            "INTERNAL INTERNAL INTERNAL INTERNAL MACRO INTERNAL TUPLE INTERNAL "
            "INTERNAL FRAME STRING ATOM LOCD BYTES ENVIRONMENT ACTIVATION ASOC "
            "LOCU LOCS LOCA INTERNAL TEMPLATE LOCT LOCR INTERNAL QUICK-RSUBR "
            "QUICK-ENTRY INTERNAL WORD RSUBR CODE PRIMTYPE-C BITS STORAGE PICTURE "
            "INTERNAL LINK IHEADER HANDLER LOCAS DECL DISMISS INTERNAL RSUBR-ENTRY "
            "SPLICE PCODE TYPE-W TYPE-C INTERNAL READA INTERNAL INTERNAL LOCB "
            "INTERNAL OFFSET"
        ).split()
        seen, names = set(lead), list(lead)  # INTERNAL: the era's fillers ARE its INTERNAL type
        for n in list(_BUILTIN_PRIMTYPE) + list(interp.newtypes):
            if n not in seen:
                seen.add(n)
                names.append(n)
        na = interp.__dict__.get("_newtype_atoms", {})
        vec = T.Vector([na.get(n) or T.Atom(n) for n in names])
        interp._alltypes = (vec, seen)
        _add_other_type_atoms(interp, vec)
        return vec
    vec, seen = st
    for n in list(_BUILTIN_PRIMTYPE) + list(interp.newtypes):
        if n not in seen:  # a TYPE NEWTYPE'd since last call
            seen.add(n)
            vec.store.append(interp.__dict__.get("_newtype_atoms", {}).get(n) or T.Atom(n))
    _add_other_type_atoms(interp, vec)
    return vec


def _add_other_type_atoms(interp, vec):
    """Append any atom a TYPE has been NEWTYPEd under that the vector lacks.

    One entry per NAME is enough while every type name is one atom, which is
    what the era's flattened build gave it.  Under PACKAGE loading a name can
    be NEWTYPEd on two oblists, and the module that lost the race then fails
    an identity MEMQ against ALLTYPES -- notana's TYPE? analyzer does exactly
    that test.  Appending (never reordering) keeps the fixed lead the manual
    lets programs index into.
    """
    lists = interp.__dict__.get("_newtype_atom_list")
    if not lists:
        return
    have = {id(a) for a in vec.store}
    for atoms in lists.values():
        for a in atoms:
            if id(a) not in have:
                have.add(id(a))
                vec.store.append(a)


def _share_data_part(obj):
    """6.3.4: CHTYPE returns "a new object that has TYPE type and the same DATA
    PART".  The storage is SHARED, so a PUT or PUTREST through the result is
    visible through the original -- MDLLIB's EXP-MAC PUTRESTs through <CHTYPE
    <REST .ELE ...> LIST> to hang the rest of the code off a SPLICE's last cell
    and then splices .ELE itself, so a copy loses every instruction after it.
    Contrast FREEZE (22.2.1), which really does copy."""
    if isinstance(obj, T._ConsList):
        return obj._share_as(obj.type_name)
    if isinstance(obj, T._Seq):
        return obj.view(0)
    return _shallow_copy(obj)


def _shallow_copy(obj):
    if isinstance(obj, T.Bytes):  # carry the byte-size (CHTYPE keeps it)
        new = T.Bytes(list(obj.items), getattr(obj, "byte_size", 8))
        new.type_name = obj.type_name
        return new
    if isinstance(obj, T._Seq):
        new = type(obj)(list(obj.items))
        new.type_name = obj.type_name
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
