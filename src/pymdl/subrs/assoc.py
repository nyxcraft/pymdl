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
        return interp.assocs.pop(key, T.False_())   # returning the old value
    interp.assocs[key] = value
    return item                          # PUTPROP/PUT return the ITEM (ch.13)


def getprop(interp, item, indicator, default=None):
    key = (assoc_key(item), assoc_key(indicator))
    if key in interp.assocs:
        return interp.assocs[key]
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
    key = (assoc_key(item), assoc_key(ind))
    if key in interp.assocs:
        return interp.assocs[key]
    if default is not None and T.is_applicable(default):
        from .. import eval as _ev
        return _ev.apply_evaluated(interp, default, [])
    return default if default is not None else T.False_()


@subr("ASSOCIATED?")
def s_associatedp(interp, args):
    from .pred import mdl_bool
    key = (assoc_key(args[0]), assoc_key(args[1]))
    return mdl_bool(key in interp.assocs)
