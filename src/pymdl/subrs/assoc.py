"""ASSOCIATIONs: PUTPROP / GETPROP / ASSOCIATED? and the GET/PUT-on-atom forms.

An association links (item, indicator) -> value.  Matching uses ==? semantics:
scalars by value, ATOMs by name/oblist, other structures by identity.
"""
from __future__ import annotations

from .. import types as T
from .registry import subr


def assoc_key(o):
    if isinstance(o, T.Atom):
        return ("ATOM", o.name, o.oblist)
    if isinstance(o, T.Fix):
        return ("FIX", o.value)
    if isinstance(o, T.Float):
        return ("FLOAT", o.value)
    if isinstance(o, T.Character):
        return ("CHAR", o.ch)
    return ("ID", id(o))                 # strings & structures: identity (==?)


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
    return default if default is not None else T.False_()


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
    a = interp.assocs.get((assoc_key(item), assoc_key(ind)))
    if a is not None:
        return a.value
    if default is not None and T.is_applicable(default):
        from .. import eval as _ev
        return _ev.apply_evaluated(interp, default, [])
    return default if default is not None else T.False_()


@subr("ASSOCIATIONS")
def s_associations(interp, args):
    """The first ASOC in the global association chain, or #FALSE (ch13)."""
    for a in interp.assocs.values():
        return a
    return T.False_()


@subr("NEXT")
def s_next(interp, args):
    """The next ASOC after the given one in the chain, or #FALSE (ch13)."""
    cur = args[0]
    seen = False
    for a in interp.assocs.values():
        if seen:
            return a
        if a is cur:
            seen = True
    return T.False_()


@subr("ITEM")
def s_item(interp, args):
    return args[0].item


@subr("INDICATOR")
def s_indicator(interp, args):
    return args[0].indicator


@subr("AVALUE")
def s_avalue(interp, args):
    return args[0].value


@subr("ASSOCIATED?")
def s_associatedp(interp, args):
    from .pred import mdl_bool
    key = (assoc_key(args[0]), assoc_key(args[1]))
    return mdl_bool(key in interp.assocs)
