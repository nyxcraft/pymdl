"""OBLISTs and atom interning: LOOKUP INSERT MOBLIST ROOT OBLIST? GUNASSIGN.

An OBLIST maps print-names to ATOMs.  Phase 3 models it as a thin object over a
dict; the reader/parser refinements (full trailer resolution) come in Phase 4.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr, fsubr


# OBLISTs whose atoms carry the default (None) namespace tag -- preserving the
# (name, None) global keying.  MDL's INITIAL (default user oblist) and ROOT
# (home of the SUBRs) both map to None here.
_DEFAULT_OBLISTS = ("INITIAL", "ROOT")


def _tag(ob) -> "str | None":
    return None if ob.name in _DEFAULT_OBLISTS else ob.name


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


def intern_builtins(interp) -> None:
    """Intern every builtin SUBR/FSUBR into ROOT, so the OBLIST path resolves them
    at its ROOT end (MDL keeps the SUBRs in ROOT) instead of re-interning."""
    root = get_oblist(interp, "ROOT")
    for (name, ob), val in list(interp.gvals.items()):
        if ob is None and isinstance(val, (T.Subr, T.Fsubr)) and name not in root.table:
            root.table[name] = T.Atom(name, _tag(root))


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
    atom = T.Atom(name, _tag(ob))
    ob.table[name] = atom
    return atom


@subr("LINK")
def s_link(interp, args):
    """<LINK exp string oblist> (ch17.1.2): create a LINK with PNAME *string* in
    *oblist* (default <1 .OBLIST>) whose "value" is *exp*; READ substitutes the
    value when it next reads that PNAME.  Created via INSERT, so an existing ATOM
    or LINK of that PNAME is an error.  Returns *exp*."""
    if len(args) < 2:
        raise MDLError("LINK needs exp and string", *args)
    exp = args[0]
    name = _name_of(args[1])
    if len(args) >= 3 and isinstance(args[2], Oblist):
        ob = args[2]
    else:
        from ..reader import _oblist_path
        path = _oblist_path(interp)
        if not path:
            raise MDLError("LINK: no current OBLIST")
        ob = path[0]
    if name in ob.table:
        raise MDLError("LINK: already INSERTed", args[1])
    link = T.Link(exp, name, _tag(ob))
    ob.table[name] = link
    return exp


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
    """<MOBLIST atom [fix]> -- find-or-create the OBLIST named ATOM and associate
    it with ATOM, so <GET atom OBLIST> retrieves it (ch15.2.2).  Returns the
    EXISTING OBLIST of that name unchanged if one exists (so the standard
    <OR <GET x OBLIST> <MOBLIST x>> idiom never clears a live oblist); ``fix``,
    the bucket count, is advisory and ignored here."""
    nm = args[0]
    name = nm.name if isinstance(nm, T.Atom) else _name_of(nm)
    ob = interp.oblists.get(name)
    if ob is None:
        ob = Oblist(name)
        interp.oblists[name] = ob
    if isinstance(nm, T.Atom):
        from .assoc import putprop
        putprop(interp, nm, T.Atom("OBLIST"), ob)
    return ob


@subr("ROOT")
def s_root(interp, args):
    return get_oblist(interp, "ROOT")


@subr("OBLIST?")
def s_oblistp(interp, args):
    """<OBLIST? atom> -- the OBLIST containing ATOM, or #FALSE if it is on none
    (ch15.2.3).  (An OBLIST argument is itself, for convenience.)"""
    a = args[0]
    if isinstance(a, Oblist):
        return a
    if not isinstance(a, T.Atom) or getattr(a, "uninterned", False):
        return T.False_()
    ob = interp.oblists.get(a.oblist if a.oblist is not None else "INITIAL")
    return ob if ob is not None else T.False_()


@subr("GUNASSIGN")
def s_gunassign(interp, args):
    a = args[0]
    if isinstance(a, T.Atom):
        interp.gvals.pop((a.name, a.oblist), None)
    return a


def _decl_key(o):
    """The gdecls key for an ATOM or a GVAL locative (LOCD from GLOC)."""
    if isinstance(o, T.Atom):
        return (o.name, o.oblist)
    if isinstance(o, T.Locative) and o.kind == "dict" and isinstance(o.key, tuple):
        return o.key                         # (name, oblist) of a GVAL slot
    return None


@fsubr("GDECL")
def s_gdecl(interp, forms):
    """<GDECL (atom...) decl (atom...) decl ...> — record the DECL of each atom's
    global value (advisory; retrievable with GET-DECL).  Not enforced (ch14)."""
    for i in range(0, len(forms) - 1, 2):
        names, pat = forms[i], forms[i + 1]
        if isinstance(names, T._Seq):
            for nm in names.items:
                if isinstance(nm, T.Atom):
                    interp.gdecls[(nm.name, nm.oblist)] = pat
    return T.Atom("T")


@subr("GET-DECL")
def s_get_decl(interp, args):
    """<GET-DECL loc-or-offset> — the DECL of an OFFSET, or of an ATOM's global
    value (via the ATOM or a GLOC locative); #FALSE if none (ch14)."""
    o = args[0]
    if isinstance(o, T.Offset):
        return o.decl if o.decl is not None else T.False_()
    key = _decl_key(o)
    if key is not None:
        return interp.gdecls.get(key, T.False_())
    return T.False_()


@subr("PUT-DECL")
def s_put_decl(interp, args):
    """<PUT-DECL loc-or-offset pattern> — set the DECL of an OFFSET or an ATOM's
    global value; returns the identifier (ch14)."""
    o, pat = args[0], args[1]
    if isinstance(o, T.Offset):
        o.decl = pat
        return o
    key = _decl_key(o)
    if key is not None:
        interp.gdecls[key] = pat
    return o


@subr("USE")
def s_use(interp, args):
    # package loading: not needed (the games we load gate their only USE off by version)
    return T.False_()
