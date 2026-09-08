"""Predicates and comparisons: ==? N==? =? N=? G? L? G=? L=? 0? 1?
NOT TYPE? APPLICABLE? ASSIGNED? GASSIGNED?.

MDL truth: only FALSE-typed values are false.  Predicates return the atom T for
true and ``#FALSE ()`` for false.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr

TRUE = T.Atom("T")
FALSE = T.EMPTY_FALSE


def mdl_bool(b):
    return TRUE if b else T.False_()


def _scalar(o):
    return isinstance(o, (T.Fix, T.Float, T.Character))


def eq_exact(a, b):
    """==? : same object, same scalar value/type, or the same ATOM.

    MDL ATOMs are interned (unique per name+oblist), so two atoms with the same
    name+oblist are ==?.  We don't physically intern, so compare structurally.
    """
    if a is b:
        return True
    if _scalar(a) and _scalar(b):
        # 8.2.2: "==? and =? always return the same value for FIXes, FLOATs,
        # ATOMs, etc.", and =? wants "the same TYPE and structurally equal" --
        # so the TYPE counts here exactly as it does for ATOMs below.  A
        # NEWTYPE of PRIMTYPE WORD is not ==? to a bare FIX of the same value:
        # CUP's ADDIT walks compiled instructions replacing every <==? <1 .X>
        # .SC> with the slot's offset, and if a literal 1 matched the SCL *1*
        # it was replacing, it rewrote the instruction's base expression.
        return type(a) is type(b) and a.type_name == b.type_name and _value(a) == _value(b)
    if isinstance(a, T.Atom) and isinstance(b, T.Atom):
        # ==? compares the whole pair (TYPE + value), so an atom CHTYPEd to a
        # different TYPE is NOT ==? to the original or to a differently-typed copy
        # (appendix-1): <==? #INS FOO #LABEL FOO> is #FALSE even though both point
        # at the atom FOO.  ZILCH's PEEPH relies on this (MEMQ of a #LABEL vs #INS).
        if a.type_name != b.type_name:
            return False
        # an uninterned ATOM (<ATOM ...>) is ==? only to itself (a is b, handled
        # above); otherwise atoms are interned-unique per name+oblist.
        if getattr(a, "uninterned", False) or getattr(b, "uninterned", False):
            return False
        return a.name == b.name and a.oblist == b.oblist
    # two LOCATIVEs are ==? when they point at the same cell (ch12): same kind,
    # same backing container, same key/index -- so e.g. <LLOC X F1> and
    # <LLOC X F2> compare equal when they reference the same binding (FRLVAL).
    if isinstance(a, T.Locative) and isinstance(b, T.Locative):
        return a.kind == b.kind and a.container is b.container and a.key == b.key
    # structures are ==? when they are the same pointer: same backing store at
    # the same offset (two REST/BACK views of one structure compare equal)
    if isinstance(a, (T._Seq, T.String)) and type(a) is type(b):
        if a.store is b.store and a.offset == b.offset and a.type_name == b.type_name:
            return True
        # 8.2.2 / appendix-1: empty objects of PRIMTYPE LIST (and no other
        # structured PRIMTYPE) are ==? if their TYPEs match -- an empty LIST's
        # pointer is 0, so the bit patterns are identical.  Empty arrays
        # (VECTOR/UVECTOR/STRING/BYTES) each have a distinct header, so two
        # separately-created empty ones are NOT ==?.
        return (
            a.primtype == T.LIST_PT
            and a.type_name == b.type_name
            and _struc_len(a) == 0
            and _struc_len(b) == 0
        )
    return False


def _struc_len(o):
    return len(o.value) if isinstance(o, T.String) else o.length()


def _value(o):
    return o.ch if isinstance(o, T.Character) else o.value


@subr("==?")
def s_eqeq(interp, args):
    return mdl_bool(eq_exact(args[0], args[1]))


@subr("N==?")
def s_neqeq(interp, args):
    return mdl_bool(not eq_exact(args[0], args[1]))


def _equal(a, b):
    """8.2: `=?` -- same TYPE and structurally equal, "their printed
    representations are the same".

    ANYTHING `==?` SATISFIES THAT, because being the same object means having
    the same printed representation, and the manual is explicit that `==?` is
    the stricter and faster of the two.  Python `==` alone does not honour it:
    a type that defines no `__eq__` falls back to IDENTITY, so two distinct
    Python objects denoting one MDL object compared `==?` T and `=?` #FALSE --
    a contradiction, since the stricter relation held and the weaker did not.

    LOCR is where it bit.  `<SETG GLX 7> ,GLX` makes two `%<RGLOC GLX>`
    objects for one global; `==?` compared the LOCATION and said T, `=?` fell
    back to identity and said #FALSE.  coding.mud's QUOTER coalesces
    reference-vector entries with `<=? .GOODIE <1 .L>>`, so the assembler
    stopped coalescing and every compiled function that mentions one global
    twice grew a DUPLICATE reference-vector entry -- MDL 55 reads slot 7 both
    times where we read 7 and then 11 (era_oracle case GL1).
    """
    return eq_exact(a, b) or a == b


@subr("=?")
def s_eq(interp, args):
    return mdl_bool(_equal(args[0], args[1]))


@subr("N=?")
def s_neq(interp, args):
    return mdl_bool(not _equal(args[0], args[1]))


def _nv(o):
    if isinstance(o, (T.Fix, T.Float)):
        return o.value
    raise MDLError("comparison on non-number", o)


@subr("G?")
def s_gt(interp, args):
    return mdl_bool(_nv(args[0]) > _nv(args[1]))


@subr("L?")
def s_lt(interp, args):
    return mdl_bool(_nv(args[0]) < _nv(args[1]))


@subr("G=?")
def s_ge(interp, args):
    return mdl_bool(_nv(args[0]) >= _nv(args[1]))


@subr("L=?")
def s_le(interp, args):
    return mdl_bool(_nv(args[0]) <= _nv(args[1]))


@subr("0?")
def s_zero(interp, args):
    o = args[0]
    return mdl_bool(isinstance(o, (T.Fix, T.Float)) and o.value == 0)


@subr("1?")
def s_one(interp, args):
    o = args[0]
    return mdl_bool(isinstance(o, (T.Fix, T.Float)) and o.value == 1)


@subr("NOT")
def s_not(interp, args):
    return mdl_bool(T.is_false(args[0]))


@subr("AND?")
def s_andp(interp, args):
    result = T.Atom("T")
    for a in args:
        if T.is_false(a):
            return a
        result = a
    return result


@subr("OR?")
def s_orp(interp, args):
    result = T.False_()
    for a in args:
        result = a
        if not T.is_false(a):
            return a
    return result  # the last FALSE seen (the 55)


@subr("TYPE?")
def s_typep(interp, args):
    obj = args[0]
    for ty in args[1:]:
        if isinstance(ty, T.Atom) and obj.type_name == ty.name:
            return ty
    return T.False_()


@subr("APPLICABLE?")
def s_applicablep(interp, args):
    return mdl_bool(T.is_applicable_form(args[0]))  # a FIX is applicable (8.2.4)


@subr("ASSIGNED?")
def s_assignedp(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("ASSIGNED? needs an ATOM", a)
    if getattr(interp, "_rmon_lval", False):  # ch21.8.9: ASSIGNED? is a read reference
        from .interrupts import monitor_lval

        monitor_lval(interp, a.name, "ASSIGNED?")
    if len(args) > 1:  # 9.7.1: <ASSIGNED? atom env>
        from .. import eval as _ev

        t, ow = _ev._env_ref(interp, args[1])
        if t is not None:
            return mdl_bool(interp.assigned_in_env(a, t, owner=ow))
        # the second argument IS an ENVIRONMENT (or a FRAME / ACTIVATION /
        # PROCESS standing for one), and anything else is rejected rather than
        # ignored -- MDL 55 (2026-08-17): <PROG ((X 1)) <ASSIGNED? X 1.0>> is
        # SECOND-ARG-WRONG-TYPE ASSIGNED?, where pymdl answered T.  The same
        # rule EVAL already had (control.py).
        e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("ASSIGNED?"))
        e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom("ASSIGNED?")]
        raise e
    return mdl_bool(interp.assigned(a))


@subr("GASSIGNED?")
def s_gassignedp(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("GASSIGNED? needs an ATOM", a)
    return mdl_bool(interp.gassigned(a.name, a.oblist))
