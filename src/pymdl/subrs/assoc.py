"""ASSOCIATIONs: PUTPROP / GETPROP / ASSOCIATED? and the GET/PUT-on-atom forms.

An association links (item, indicator) -> value.  Matching uses ==? semantics:
scalars by value, ATOMs by name/oblist, other structures by identity.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


def assoc_key(o):
    """A hashable key with the SAME identity ==? gives (13.2.1) -- so an item or
    indicator matches whenever it is ==? to the one PUT, not only when it is the
    same Python object."""
    if isinstance(o, T.Atom):
        return ("ATOM", o.name, o.oblist)
    if isinstance(o, T.Fix):
        return ("FIX", o.value)
    if isinstance(o, T.Float):
        return ("FLOAT", o.value)
    if isinstance(o, T.Character):
        return ("CHAR", o.ch)
    if isinstance(o, T.Locative):
        # two LOCATIVEs are ==? when they point at the same cell (ch12)
        return ("LOC", o.kind, id(o.container), o.key)
    if isinstance(o, (T._Seq, T.String)):
        # structures are ==? by shared backing store + offset + TYPE; an empty
        # PRIMTYPE LIST is ==? to any same-TYPE empty list (ch8), so key by type
        if o.length() == 0 and getattr(o, "primtype", None) == T.LIST_PT:
            return ("EMPTYLIST", o.type_name)
        return ("STRUC", id(o.store), o.offset, o.type_name)
    return ("ID", id(o))                 # everything else: identity


def putprop(interp, item, indicator, value=None):
    key = (assoc_key(item), assoc_key(indicator))
    if value is None:                    # 2-arg PUTPROP removes the association,
        old = interp.assocs.pop(key, None)          # returning the old value
        return old.value if old is not None else T.False_()
    a = interp.assocs.get(key)
    if a is not None:
        a.value = value                  # update keeps its place in the chain
    else:
        interp.assocs[key] = T.Asoc(item, indicator, value)
    return item                          # PUTPROP/PUT return the ITEM (ch.13)


def getprop(interp, item, indicator, default=None):
    key = (assoc_key(item), assoc_key(indicator))
    a = interp.assocs.get(key)
    if a is not None:
        return a.value
    if default is not None:
        # ch13.2.1: with no association, GETPROP returns EVAL of *exp* -- it is
        # evaluated both at call time and again here (the '<...> idiom: CRITIC's
        # <GET <2 .X> VALUE '<2 .X>> yields the ATOM on a miss).
        from .. import eval as _ev
        return _ev.evaluate(interp, default)
    return T.False_()


@subr("PUTPROP")
def s_putprop(interp, args):
    item, ind = args[0], args[1]
    value = args[2] if len(args) > 2 else None
    return putprop(interp, item, ind, value)


@subr("GETPROP")
def s_getprop(interp, args):
    item, ind = args[0], args[1]
    default = args[2] if len(args) > 2 else None
    # MDL applies a 3rd-arg APPLICABLE when the prop is absent
    return getprop(interp, item, ind, default)


@subr("GETPL")
def s_getpl(interp, args):
    """<GETPL item indicator [if-none]> — a locative (LOCAS) to the association's
    value, or IF-NONE (default #FALSE) if there is no such association (ch13)."""
    a = interp.assocs.get((assoc_key(args[0]), assoc_key(args[1])))
    if a is not None:
        return T.Locative("asoc", a, None, "LOCAS")
    if len(args) > 2:
        # 13.2.1: with no association the if-none expression is EVALuated --
        # once per call (the 55: a counting default counts up each time)
        from .. import eval as _ev
        return _ev.evaluate(interp, args[2])
    return T.False_()


@subr("GETL")
def s_getl(interp, args):
    """<GETL item indicator [if-none]> — like GET: a structure-element locative
    (AT) when indicator is a FIX/OFFSET into a structure, else the association
    locative (GETPL) (ch13)."""
    item, ind = args[0], args[1]
    if isinstance(item, (T._Seq, T.String)) and isinstance(ind, (T.Fix, T.Offset)):
        n = ind.value if isinstance(ind, T.Fix) else ind.index
        if 1 <= n <= item.length():
            from .spec_subrs import s_at
            return s_at(interp, [item, T.Fix(n)])
        # 13.3: a FIX indicator into a structure is NTH's, so it is
        # range-checked (the 55: OUT-OF-BOUNDS GETL, as GET)
        raise MDLError("OUT-OF-BOUNDS", item)
    return s_getpl(interp, args)


def _asoc_arg(args, who):
    """The ASOC an association SUBR walks.  MDL 55 (2026-08-16):
    <ITEM 5>, <INDICATOR 5>, <AVALUE 5> and <NEXT 5> are all
    FIRST-ARG-WRONG-TYPE <subr> -- pymdl crashed with an AttributeError on
    the first three and answered #FALSE to the fourth."""
    a = args[0] if args else None
    if getattr(a, "type_name", None) != "ASOC":
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom(who))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom(who)]
        raise e
    return a


@subr("ASSOCIATIONS")
def s_associations(interp, args):
    """The first ASOC in the global association chain, or #FALSE.  The chain is
    in order of creation, NEWEST first (ch13.4)."""
    if args:
        # the 55 takes NO argument here: TOO-MANY-ARGUMENTS-SUPPLIED
        e = MDLError("TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom("ASSOCIATIONS"))
        e._era_args = [T.Atom("TOO-MANY-ARGUMENTS-SUPPLIED", "ERRORS"),
                       T.Atom("ASSOCIATIONS")]
        raise e
    for a in reversed(interp.assocs.values()):
        return a
    return T.False_()


@subr("NEXT")
def s_next(interp, args):
    """The next ASOC after the given one in the chain (newest-first), or #FALSE
    (ch13.4)."""
    cur = _asoc_arg(args, "NEXT")
    seen = False
    for a in reversed(interp.assocs.values()):
        if seen:
            return a
        if a is cur:
            seen = True
    return T.False_()


@subr("ITEM")
def s_item(interp, args):
    return _asoc_arg(args, "ITEM").item


@subr("INDICATOR")
def s_indicator(interp, args):
    return _asoc_arg(args, "INDICATOR").indicator


@subr("AVALUE")
def s_avalue(interp, args):
    return _asoc_arg(args, "AVALUE").value


@subr("ASSOCIATED?")
def s_associatedp(interp, args):
    from .pred import mdl_bool
    key = (assoc_key(args[0]), assoc_key(args[1]))
    return mdl_bool(key in interp.assocs)
