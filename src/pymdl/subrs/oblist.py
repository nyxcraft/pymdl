"""OBLISTs and atom interning: LOOKUP INSERT MOBLIST ROOT OBLIST? GUNASSIGN.

An OBLIST maps print-names to ATOMs.  Phase 3 models it as a thin object over a
dict; the reader/parser refinements (full trailer resolution) come in Phase 4.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr
from .pred import mdl_bool


class Oblist(T.Object):
    type_name = "OBLIST"
    primtype = "UVECTOR"

    def __init__(self, name: str):
        self.name = name
        self.table: dict[str, T.Atom] = {}

    def __repr__(self):
        return f"<OBLIST {self.name} ({len(self.table)})>"

    @property
    def items(self):
        # An OBLIST is PRIMTYPE UVECTOR of hash buckets (each a LIST of atoms);
        # MAPF over it yields buckets.  We keep one bucket holding every atom,
        # which is all the runtime tools (ORDER, GET-WORDS) need: <MAPRET !.X>.
        return [T.List(list(self.table.values()))]


def get_oblist(interp, name: str) -> Oblist:
    ob = interp.oblists.get(name)
    if ob is None:
        ob = Oblist(name)
        interp.oblists[name] = ob
    return ob


def _name_of(o):
    if isinstance(o, T.String):
        return o.value
    if isinstance(o, T.Atom):
        return o.name
    raise MDLError("LOOKUP/INSERT need a STRING or ATOM", o)


@subr("LOOKUP")
def s_lookup(interp, args):
    name = _name_of(args[0])
    ob = args[1]
    if not isinstance(ob, Oblist):
        # lenient: env-setup code does <LOOKUP "X" <GET PACKAGE OBLIST>> where
        # the OBLIST may be absent in the interpreter -> treat as "not found"
        return T.False_()
    return ob.table.get(name, T.False_())


@subr("INSERT")
def s_insert(interp, args):
    name = _name_of(args[0])
    ob = args[1]
    if not isinstance(ob, Oblist):
        raise MDLError("INSERT needs an OBLIST", ob)
    if name in ob.table:
        return ob.table[name]
    atom = T.Atom(name, None if ob.name == "INITIAL" else ob.name)
    ob.table[name] = atom
    return atom


@subr("REMOVE")
def s_remove(interp, args):
    """<REMOVE pname [oblist]> — remove an ATOM from an OBLIST (ch15).  Returns
    the removed ATOM, or #FALSE if it wasn't there.  With no OBLIST, an ATOM
    argument is removed from its own home OBLIST."""
    pn = args[0]
    name = _name_of(pn)
    ob = args[1] if len(args) > 1 else None
    if ob is None and isinstance(pn, T.Atom):
        ob = get_oblist(interp, pn.oblist or "INITIAL")
    if not isinstance(ob, Oblist):
        raise MDLError("REMOVE needs an OBLIST", ob)
    atom = ob.table.pop(name, None)
    return atom if atom is not None else T.False_()


@subr("MOBLIST")
def s_moblist(interp, args):
    nm = args[0]
    name = nm.name if isinstance(nm, T.Atom) else _name_of(nm)
    ob = Oblist(name)
    interp.oblists[name] = ob
    return ob


@subr("ROOT")
def s_root(interp, args):
    return get_oblist(interp, "ROOT")


@subr("OBLIST?")
def s_oblistp(interp, args):
    return mdl_bool(isinstance(args[0], Oblist))


@subr("GUNASSIGN")
def s_gunassign(interp, args):
    a = args[0]
    if isinstance(a, T.Atom):
        interp.gvals.pop((a.name, a.oblist), None)
    return a


@subr("GDECL")
def s_gdecl(interp, args):
    # global DECL declaration: recorded but not enforced in Phase 3
    return T.False_()


@subr("USE")
def s_use(interp, args):
    # package loading: not needed (the games we load gate their only USE off by version)
    return T.False_()
