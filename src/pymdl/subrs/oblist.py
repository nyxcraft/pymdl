"""OBLISTs and atom interning: LOOKUP INSERT MOBLIST ROOT OBLIST? GUNASSIGN.

An OBLIST maps print-names to ATOMs.  Phase 3 models it as a thin object over a
dict; the reader/parser refinements (full trailer resolution) come in Phase 4.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import REGISTRY, fsubr, subr

# OBLISTs whose atoms carry the default (None) namespace tag -- preserving the
# (name, None) global keying.  MDL's INITIAL (default user oblist) and ROOT
# (home of the SUBRs) both map to None here.
_DEFAULT_OBLISTS = ("INITIAL", "ROOT")


def _tag(ob) -> "str | None":
    return None if ob.name in _DEFAULT_OBLISTS else ob.name


_HASH_MEMO: dict = {}


def oblist_hash(pname: str) -> int:
    """The era per-oblist atom hash (mudsys/atomhk ILOOK): XOR of the pname's
    5-chars-per-word packings, sign bit cleared.  Validated bucket-for-bucket
    against the REAL oblists inside 1977 MADADV save images (2861/2861 atoms)
    and the MDL team's release-55 newmud.save (414/414).

    Memoized on the pname: a string's hash never changes, this is called once
    per token read (1.5M times over a CI run), and the set of distinct pnames
    a session meets is small.  The memo is global on purpose -- the function
    is pure, so sharing it across interpreters cannot leak state."""
    v = _HASH_MEMO.get(pname)
    if v is not None:
        return v
    h, w = 0, 0
    for k, c in enumerate(pname):
        w |= (ord(c) & 0x7F) << (29 - 7 * (k % 5))
        if k % 5 == 4:
            h ^= w
            w = 0
    if len(pname) % 5:
        h ^= w
    h &= ~(1 << 35)
    _HASH_MEMO[pname] = h
    return h


class _ObTable(dict):
    """The pname index of an OBLIST.  Every interning path in the interpreter
    assigns into this dict; each mutation is forwarded to the oblist so the
    REAL bucket LISTs (the oblist's UVECTOR store, ch15.1) stay coherent."""

    __slots__ = ("_ob",)

    def __init__(self, ob=None):
        super().__init__()
        self._ob = ob

    def __setitem__(self, k, v):
        old = dict.get(self, k)
        dict.__setitem__(self, k, v)
        ob = getattr(self, "_ob", None)  # unset mid-unpickle: buckets ride in state
        if ob is not None and v is not old:
            ob._bucket_put(k, old, v)

    def setdefault(self, k, default=None):
        if k in self:
            return dict.get(self, k)
        self[k] = default
        return default

    def pop(self, k, *default):
        if k in self:
            v = dict.pop(self, k)
            ob = getattr(self, "_ob", None)
            if ob is not None:
                ob._bucket_del(v)
            return v
        if default:
            return default[0]
        raise KeyError(k)

    def __delitem__(self, k):
        self.pop(k)


class Oblist(T._Seq):
    """An OBLIST: really PRIMTYPE UVECTOR of hash buckets, each a LIST of
    atoms (ch15.1).  The buckets are REAL, persistent LISTs -- <1 <ROOT>> is
    the same LIST every time, PUT replaces a bucket for real, and REMOVE
    splices the chain -- with ``table`` as the pname index kept in sync.

    Both era lineages INSERT by consing onto the bucket head (atomhk INSRT8),
    so a chain runs in REVERSE interning order:
    - ITS 54/55 (atomhk.mcr131): a UVECTOR of n buckets, bucket =
      oblist_hash(pname) % n -- exactly the layout in the 1977 MADADV save
      images;
    - Tops-20 105 (atomhk.mid.150): the declared count is IGNORED, the
      oblist is ONE bucket (lookup goes through the global HASHTB) -- which
      is why 1984 ZILCH's object numbering came out in reversed interning
      order.
    The declared count is kept either way; the store presents the shape of
    the session personality, reshaping if it changes."""

    type_name = "OBLIST"
    primtype = "UVECTOR"
    # class-level defaults so a structural view made by _Seq.view() (which
    # bypasses __init__) degrades gracefully
    name = "?"
    nbuckets = None
    table = None
    _interp = None
    _shape = None

    def __init__(self, name: str, nbuckets: "int | None" = None):
        super().__init__()
        self.name = name
        self.table = _ObTable(self)
        self.nbuckets = nbuckets  # the declared count (MOBLIST/READ/boot)
        self._interp = None  # for the personality check
        self._shape = None  # bucket count the store is built for

    def __repr__(self):
        return f"<OBLIST {self.name} ({len(self.table or ())})>"

    def __getstate__(self):
        # the interpreter back-reference must not ride along in SAVE's
        # deepcopy (it reaches live channels); get_oblist re-stamps it
        d = self.__dict__.copy()
        d["_interp"] = None
        return d

    def __deepcopy__(self, memo):
        # controlled copy: rebuild the index WITHOUT notifications (the copied
        # store already holds the copied atoms; notifying would double-add)
        import copy as _copy

        new = object.__new__(Oblist)
        memo[id(self)] = new
        new.name = self.name
        new.nbuckets = self.nbuckets
        new._interp = None
        new._shape = self._shape
        new.offset = self.offset
        new.store = _copy.deepcopy(self.store, memo)
        t = _ObTable(new)
        if self.table is not None:
            for k, v in dict.items(self.table):
                dict.__setitem__(t, k, _copy.deepcopy(v, memo))
        new.table = t
        return new

    def _bucket_count(self):
        # the declared count takes effect only under the ITS personality
        # (,MUDDLE < 100); the Tops-20 lineage IGNORES it
        if not self.nbuckets or self._interp is None:
            return None
        muddle = self._interp.gvals.get(("MUDDLE", None))
        if isinstance(muddle, T.Fix) and muddle.value < 100:
            return self.nbuckets
        return None

    def _ensure(self):
        """Build (or reshape, after a personality switch) the real bucket
        store from the index, newest atoms at each bucket head."""
        if self.table is None:  # a structural view: as-is
            return
        n = self._bucket_count() or 1
        if self._shape == n:
            return
        groups = [[] for _ in range(n)]
        for a in dict.values(self.table):  # interning order
            groups[oblist_hash(a.name) % n if n > 1 else 0].append(a)
        self.store[:] = [T.List(list(reversed(g))) for g in groups]
        self.offset = 0
        self._shape = n

    def _bucket_of(self, pname: str) -> int:
        return oblist_hash(pname) % self._shape if self._shape > 1 else 0

    def _bucket_put(self, pname, old, new):
        if self._shape is None:  # store not built yet
            return
        if old is not None:
            self._bucket_del(old)
        i = self._bucket_of(pname)
        head = T.List([new])
        head._cdr = self.store[i]  # cons onto the bucket head
        self.store[i] = head

    def _bucket_del(self, atom):
        if self._shape is None:
            return
        i = self._bucket_of(getattr(atom, "name", ""))
        node, prev = self.store[i], None
        while not node._empty():
            if node.store[node.offset] is atom:
                rest = node._rest()
                if prev is None:
                    self.store[i] = rest  # drop the head node
                else:
                    prev.putrest(rest)  # era RPLACD splice
                return
            prev, node = node, node._rest()

    # structure ops see the real store (built on first touch)
    @property
    def items(self):
        self._ensure()
        return self.store[self.offset :]

    def length(self):
        self._ensure()
        return T._Seq.length(self)

    def nth(self, i):
        self._ensure()
        return T._Seq.nth(self, i)

    def set(self, i, val):
        # <PUT oblist n list> replaces a bucket for real
        self._ensure()
        T._Seq.set(self, i, val)

    def find(self, name: str):
        """Look up a pname the way the session's lineage does (ch15.2.1).
        ITS ILOOK (atomhk.mcr131) hashes into THIS oblist's buckets and walks
        the chain -- the real structure, hand surgery included.  Tops-20 ILOOK
        (atomhk.mid.150) goes through the global HASHTB, an index OUTSIDE the
        structure -- the pname index here plays exactly that role.  Returns
        the ATOM (or LINK), or None."""
        if self._bucket_count():  # the ITS lineage: chain walk
            self._ensure()
            node = self.store[self._bucket_of(name)]
            while not node._empty():
                car = node.store[node.offset]
                if getattr(car, "name", None) == name:
                    return car
                node = node._rest()
            return None
        return self.table.get(name) if self.table is not None else None


# the interpreter's own oblists carry their era bucket counts (mudsys boot
# code; the counts appear live in release 55's newmud.save) -- shown under
# the ITS personality, single-bucket under Tops-20 like everything else.
# Every other oblist gets the MOBLIST/READ default of 13 (ch15.2.2/15.3):
# the ITS lineage has no bucketless oblist.
# MDL 55, 2026-08-16 (walking <ROOT> for every ATOM with an OBLIST
# property, and <LENGTH> of each):
_BOOT_BUCKETS = {
    "ROOT": 317,
    "INITIAL": 151,
    "ERRORS": 151,
    "INTERRUPTS": 151,
    "PACKAGE": 29,
    "RPACKAGE": 7,
    "USE-DATUM": 17,
    "RSUBRS": 13,
    "MUDDLE": 13,
}


def get_oblist(interp, name: str) -> Oblist:
    ob = interp.oblists.get(name)
    if ob is None:
        ob = Oblist(name, _BOOT_BUCKETS.get(name, 13))
        ob._interp = interp
        interp.oblists[name] = ob
    elif ob._interp is None:
        ob._interp = interp
    return ob


def qualified_name(atom) -> str:
    """The flat registry key for the OBLIST named by ``atom``: the PNAME alone
    for a default-oblist name atom (today's single-level behavior), the full
    trailered form otherwise -- unique per (pname, oblist) since atoms are."""
    tag = getattr(atom, "oblist", None)
    return atom.name if tag is None else f"{atom.name}!-{tag}"


def oblist_named_by(interp, atom) -> Oblist:
    """The OBLIST whose name is ``atom`` (ch15.2.2): its OBLIST association.
    Absent one, find-or-create by qualified name -- READ creates trailer-named
    oblists of 13 buckets (ch15.3) -- and associate both ways."""
    from .assoc import getprop, putprop

    obl = T.Atom("OBLIST")
    ob = getprop(interp, atom, obl)
    if isinstance(ob, Oblist):
        return ob
    key = qualified_name(atom)
    if getattr(atom, "oblist", None) == "PACKAGE":
        # a PACKAGE-oblist name atom names a PACKAGE's oblist: PKG-OB is the
        # era's one registry for those, so the flat key is the bare PNAME
        # (npck's <MOBLIST OP!-PACKAGE> and a trailered read of
        # OPCODE!-OP!-PACKAGE must land on ONE oblist regardless of which
        # runs first -- the MDL-55 migration's first blocker).  The bare key
        # yields only to a DIFFERENT name atom's prior claim.
        existing = interp.oblists.get(atom.name)
        claimant = None if existing is None else getprop(interp, existing, obl)
        if not (
            isinstance(claimant, T.Atom)
            and not (
                claimant is atom or (claimant.name == atom.name and claimant.oblist == atom.oblist)
            )
        ):
            key = atom.name
    ob = interp.oblists.get(key)
    if ob is not None:
        # a registry entry of that key already CLAIMED by a different name
        # atom is not this atom's oblist (the 55: QQQ!-ZOP typed at top
        # level, ZOP not on the path, is a NEW oblist -- not ZOP!-PACKAGE's)
        claimant = getprop(interp, ob, obl)
        if isinstance(claimant, T.Atom) and not (
            claimant is atom or (claimant.name == atom.name and claimant.oblist == atom.oblist)
        ):
            key = key + "!-" + (getattr(atom, "oblist", None) or "INITIAL")
            ob = interp.oblists.get(key)
    if ob is None:
        ob = Oblist(key, 13)
        ob._interp = interp
        interp.oblists[key] = ob
    putprop(interp, atom, obl, ob)
    putprop(interp, ob, obl, atom)
    return ob


def intern_builtins(interp) -> None:
    """Intern every builtin SUBR/FSUBR into ROOT, so the OBLIST path resolves them
    at its ROOT end (MDL keeps the SUBRs in ROOT) instead of re-interning."""
    root = get_oblist(interp, "ROOT")
    for (name, ob), val in list(interp.gvals.items()):
        if ob is None and isinstance(val, (T.Subr, T.Fsubr)) and name not in root.table:
            root.table[name] = T.Atom(name, _tag(root))
    # the built-in TYPE-name atoms live in ROOT (era: the type system's own
    # atoms), so a package's <==? <PRIMTYPE x> WORD> or <CHTYPE x FIX>
    # resolves the SAME atom the interpreter answers with -- the assembler's
    # item validator does exactly that comparison
    from .spec_subrs import _BUILTIN_PRIMTYPE

    for nm in _BUILTIN_PRIMTYPE:
        if nm not in root.table:
            root.table[nm] = T.Atom(nm, _tag(root))
    # canonical marker ATOMs that live in ROOT, so a bare reference anywhere
    # (e.g. PP's FRAMES/FRM comparing <FUNCT frame> to TOPLEVEL, or DEBUGR's
    # MAIN-LOOP comparing a 1STEP TUPLE's tag to EVLIN/EVLOUT, ch20.7.6) resolves
    # to the same atom the interpreter uses, not a fresh per-package one.  T is
    # the universal truth atom -- every package's T must be THE T.
    for marker in ("TOPLEVEL", "EVLIN", "EVLOUT", "T"):
        if marker not in root.table:
            root.table[marker] = T.Atom(marker, _tag(root))
    # the OBLIST-name atoms of the initial oblists are ROOT atoms carrying the
    # OBLIST association (ch15.2.2) -- npck itself does <GET <LOOKUP "INITIAL"
    # <ROOT>> OBLIST>, and CRITIC's bare INITIAL must resolve to this atom.
    from .assoc import putprop

    # MUDDLE is the interpreter-internals oblist of the era builds: not in the
    # manual, but era tools know it (CLEAN's IGNOBL is (<ROOT> <GET MUDDLE
    # OBLIST>), DECLed <LIST [REST OBLIST]>, so the association must yield a
    # real OBLIST).
    # ERRORS and INTERRUPTS are named the same way (15.2.2 / 15.6; the 55:
    # <GET ERRORS OBLIST> is the ERRORS oblist, <GET <ERRORS> OBLIST> = ERRORS)
    for obname in ("INITIAL", "ROOT", "MUDDLE", "ERRORS", "INTERRUPTS"):
        atom = root.table.get(obname)
        if atom is None:
            atom = root.table[obname] = T.Atom(obname, _tag(root))
        ob = get_oblist(interp, obname)
        putprop(interp, atom, T.Atom("OBLIST"), ob)
        putprop(interp, ob, T.Atom("OBLIST"), atom)


def _obl_err(err, who):
    """The 55 names the argument POSITION, or the arity, with the SUBR as the
    irritant (2026-08-16): <OBLIST? 5> and <MOBLIST 5> are
    FIRST-ARG-WRONG-TYPE, <REMOVE 5> TOO-FEW-ARGUMENTS-SUPPLIED, and
    <ROOT 1> / <ENDBLOCK 1> TOO-MANY-ARGUMENTS-SUPPLIED."""
    e = MDLError(err, T.Atom(who))
    e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
    return e


def _name_of(o, err=None):
    """The PNAME a LOOKUP/INSERT names.  The 55 is not uniform: <INSERT 5
    <ROOT>> is FIRST-ARG-WRONG-TYPE INSERT, while <LOOKUP 5 <ROOT>> is a
    plain ARG-WRONG-TYPE LOOKUP (2026-08-16)."""
    if isinstance(o, T.String):
        return o.value
    if isinstance(o, T.Atom):
        return o.name
    if err is not None:
        e = MDLError(err[0], T.Atom(err[1]))
        e._era_args = [T.Atom(err[0], "ERRORS"), T.Atom(err[1])]
        raise e
    raise MDLError("LOOKUP/INSERT need a STRING or ATOM", o)


@subr("LOOKUP")
def s_lookup(interp, args):
    """<LOOKUP string oblist> -- the lineage's ILOOK (ch15.2.1): the ITS
    personality walks the pname's hash chain in the REAL bucket structure,
    hand surgery included; Tops-20 goes through its index (the HASHTB role)."""
    name = _name_of(args[0])
    ob = args[1]
    if not isinstance(ob, Oblist):
        # lenient: env-setup code does <LOOKUP "X" <GET PACKAGE OBLIST>> where
        # the OBLIST may be absent in the interpreter -> treat as "not found"
        return T.False_()
    a = ob.find(name)
    return a if a is not None else T.False_()


@subr("INSERT")
def s_insert(interp, args):
    arg = args[0]
    ob = args[1]
    if not isinstance(ob, Oblist):
        # the 55: <INSERT "A" 5> is SECOND-ARG-WRONG-TYPE INSERT (2026-08-16)
        e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("INSERT"))
        e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom("INSERT")]
        raise e
    name = _name_of(arg, ("FIRST-ARG-WRONG-TYPE", "INSERT"))
    existing = ob.find(name)
    # <INSERT atom oblist>: the atom must be on NO oblist -- "it must have been
    # REMOVEd, or just created by ATOM -- else an error occurs" (15.7.6).  It is
    # re-homed preserving identity and value cells, so the move idiom
    # <INSERT <REMOVE a> ob> keeps a's value.
    if isinstance(arg, (T.Atom, T.Link)):
        if existing is not None:
            raise MDLError("INSERT: PNAME already in OBLIST", arg)
        if isinstance(arg, T.Atom) and _home_oblist(interp, arg) is not None:
            raise MDLError("INSERT: ATOM is already on an OBLIST", arg)
        old_tag, new_tag = getattr(arg, "oblist", None), _tag(ob)
        if old_tag != new_tag:  # the atom keeps its cells: move them with it
            _move_cells(interp, arg, new_tag)
        if getattr(arg, "_homeless", False):  # re-homed: no longer oblist-less
            arg._homeless = False
        if getattr(arg, "uninterned", False):  # an <ATOM ...> atom, now interned
            arg.uninterned = False
        ob.table[name] = arg
        return arg
    # <INSERT pname oblist>: a fresh atom of that name; a PNAME already in the
    # OBLIST is an error (15.7.6) -- the find-or-create idiom is
    # <OR <LOOKUP s ob> <INSERT s ob>>.
    if existing is not None:
        raise MDLError("INSERT: PNAME already in OBLIST", arg)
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
    if ob.find(name) is not None:
        raise MDLError("LINK: already INSERTed", args[1])
    link = T.Link(exp, name, _tag(ob))
    ob.table[name] = link
    return exp


@subr("REMOVE")
def s_remove(interp, args):
    """<REMOVE pname [oblist]> — remove an ATOM from an OBLIST (ch15.7.5).
    Returns the removed ATOM, or #FALSE if it wasn't there.  <REMOVE atom>
    removes the atom from whichever OBLIST actually holds it."""
    pn = args[0]
    # MDL 55, 2026-08-16: <REMOVE 5> is TOO-FEW-ARGUMENTS-SUPPLIED (a
    # non-ATOM name has no home OBLIST to find, so the second argument is
    # required), <REMOVE 5 <ROOT>> is FIRST-ARG-WRONG-TYPE, and
    # <REMOVE 1 2> / <REMOVE "A" 5> are SECOND-ARG-WRONG-TYPE
    if len(args) < 2:
        if not isinstance(pn, (T.Atom, T.Link)):
            raise _obl_err("TOO-FEW-ARGUMENTS-SUPPLIED", "REMOVE")
    elif not isinstance(args[1], Oblist):
        raise _obl_err("SECOND-ARG-WRONG-TYPE", "REMOVE")
    elif not isinstance(pn, (T.Atom, T.String, T.Link)):
        raise _obl_err("FIRST-ARG-WRONG-TYPE", "REMOVE")
    name = _name_of(pn)
    ob = args[1] if len(args) > 1 else None
    if ob is None and isinstance(pn, T.Atom):
        ob = _home_oblist(interp, pn)
        if ob is None:
            return T.False_()  # not on any OBLIST
    if not isinstance(ob, Oblist):
        raise MDLError("REMOVE needs an OBLIST", ob)
    atom = ob.table.pop(name, None)
    if atom is None:
        # the ITS lineage REMOVEs what the chain holds, index or not --
        # a hand-spliced atom is spliced back out (ch15.7.5)
        atom = ob.find(name)
        if atom is None:
            return T.False_()
        ob._bucket_del(atom)
    # the removed ATOM is now on no OBLIST: <OBLIST? it> -> #FALSE and a second
    # <REMOVE it> -> #FALSE (ch15.7.5).  It keeps its value cells, but it is
    # no longer the atom a bare READ of its PNAME finds.
    atom._homeless = True
    _retag_removed(interp, atom)
    return atom


def _retag_removed(interp, atom):
    """Give a REMOVEd atom a tag of its own and carry its cells along.

    MDL 55, measured 2026-09-09:

        <SETG <INSERT "FOO" <ROOT>> 1> <REMOVE "FOO" <ROOT>>
            <GASSIGNED? FOO> -> #FALSE   <OBLIST? FOO> -> INITIAL's OBLIST
        <SET X BAR> <REMOVE .X>   <==? .X BAR> -> #FALSE   <GASSIGNED? BAR> -> #FALSE

    A bare read after the REMOVE makes a NEW atom (interned in <1 .OBLIST>),
    and the removed one is a different variable that keeps its own values.
    pymdl keys value cells by (PNAME, oblist tag) and lets INITIAL and ROOT
    share the None tag, so the removed atom and the fresh one collided on the
    same cells and compared ==?: mudbug/coding.mud, loaded into a compiler
    image, does <REMOVE "TITLE" <ROOT>> and re-DEFINEs TITLE, and the new
    definition (reading .NAMED on INITIAL) landed on the compiler's own
    assembler pseudo-op, which then died UNBOUND NAMED inside DO-ASSEMB.
    INSERT already migrates cells when it re-homes an atom, so the unique tag
    given here is undone by <INSERT <REMOVE a> ob> in the normal way."""
    n = interp.__dict__.get("_removed_seq", 0) + 1
    interp._removed_seq = n
    _move_cells(interp, atom, " REMOVED-%d" % n)  # no OBLIST can be named this


def _move_cells(interp, atom, new_tag):
    """Re-tag ``atom`` and carry its value cells along: GVAL, global DECL and
    the LOCAL binding stacks, which are keyed by the qualified name.  Used by
    REMOVE (to a private tag) and by INSERT (to the new home's tag), so the
    move idiom <INSERT <REMOVE a> ob> keeps every cell -- MDL 55's atom is one
    object throughout.  DOCTOR's RR does <SET .A .RANK> and then moves the
    keyword atom onto its KW oblist, and read .HOW!-KW afterwards."""
    from ..env import _lkey

    name = atom.name
    old_tag = atom.oblist
    if old_tag == new_tag:
        return
    old_key = _lkey(atom)
    for table in (interp.gvals, getattr(interp, "gdecls", {})):
        if (name, old_tag) in table:
            table[(name, new_tag)] = table.pop((name, old_tag))
    atom.oblist = new_tag
    new_key = _lkey(atom)
    for attr in ("lvals", "lval_frames", "lval_ids", "lval_procs"):
        d = getattr(interp, attr, None)
        if d is not None and old_key in d:
            d[new_key] = d.pop(old_key)


@subr("MOBLIST")
def s_moblist(interp, args):
    """<MOBLIST atom [fix]> -- find-or-create the OBLIST named ATOM and associate
    it with ATOM, so <GET atom OBLIST> retrieves it (ch15.2.2).  Returns the
    EXISTING OBLIST of that name unchanged if one exists (so the standard
    <OR <GET x OBLIST> <MOBLIST x>> idiom never clears a live oblist).  ``fix``
    is the bucket count (default 13, ch15.2.2), effective under the ITS
    personality (,MUDDLE < 100); the Tops-20 lineage IGNORES it -- every
    oblist presents as ONE bucket (atomhk.mid.150)."""
    if not args:
        # the 55 answers a fresh 13-bucket OBLIST, named by nothing
        # (2026-08-16); pymdl indexed args[0] and errored
        n = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 13
        ob = Oblist(None, n)
        ob._interp = interp  # the personality decides how it presents
        return ob
    nm = args[0]
    if not isinstance(nm, (T.Atom, T.Link)):
        # the 55: FIRST-ARG-WRONG-TYPE MOBLIST (2026-08-16)
        raise _obl_err("FIRST-ARG-WRONG-TYPE", "MOBLIST")
    from .assoc import getprop, putprop

    obl = T.Atom("OBLIST")
    if isinstance(nm, T.Atom):
        # the association IS the era name->oblist map; a trailered name atom
        # (IPKG!-PKG!-PACKAGE) finds its own oblist here regardless of what
        # the flat registry holds under its bare PNAME
        ob = getprop(interp, nm, obl)
        if isinstance(ob, Oblist):
            putprop(interp, ob, obl, nm)
            return ob
        name = nm.name
        existing = interp.oblists.get(name)
        if existing is not None:
            # reuse a bare-keyed oblist UNLESS a DIFFERENT name atom already
            # claims it -- then this atom's oblist keys by its trailered form
            claimant = getprop(interp, existing, obl)
            if isinstance(claimant, T.Atom) and not (
                claimant is nm or (claimant.name == nm.name and claimant.oblist == nm.oblist)
            ):
                name = qualified_name(nm)
    else:
        name = _name_of(nm)
    ob = interp.oblists.get(name)
    if ob is None:
        n = (
            args[1].value
            if (len(args) > 1 and isinstance(args[1], T.Fix) and args[1].value > 0)
            else 13
        )
        ob = Oblist(name, n)
        ob._interp = interp
        interp.oblists[name] = ob
    if isinstance(nm, T.Atom):
        putprop(interp, nm, obl, ob)  # name -> oblist (<GET atom OBLIST>)
        putprop(interp, ob, obl, nm)  # oblist -> name (<GET oblist OBLIST>, L-OBL)
    return ob


@subr("ROOT")
def s_root(interp, args):
    if args:  # the 55 takes none
        raise _obl_err("TOO-MANY-ARGUMENTS-SUPPLIED", "ROOT")
    return get_oblist(interp, "ROOT")


@subr("INTERRUPTS")
def s_interrupts(interp, args):
    """<INTERRUPTS> -> the OBLIST where interrupt names are kept (ch21.1)."""
    return get_oblist(interp, "INTERRUPTS")


@subr("ERRORS")
def s_errors(interp, args):
    """<ERRORS> -> the OBLIST where error-message names are kept (ch16/appendix-4)."""
    return get_oblist(interp, "ERRORS")


def populate_errors(interp):
    """Pre-intern the standard error-naming ATOMs (appendix-4) into the ERRORS
    OBLIST, so <ERRORS> matches the manual and NAME!-ERRORS references resolve to
    one canonical atom."""
    from ..errnames import ERROR_NAMES

    ob = get_oblist(interp, "ERRORS")
    for nm in ERROR_NAMES:
        ob.table.setdefault(nm, T.Atom(nm, "ERRORS"))


# DECL keywords that are not TYPE names (14.1): the TYPE names themselves are
# already ROOT atoms, but these are not, and era code compares them BY IDENTITY
# -- CHKDCL's VTS validates a pattern with <MEMQ .X '![STRUCTURED LOCATIVE
# APPLICABLE ANY!]>, so a package that interned its own ANY makes every
# <TYPE-AND ANY x> answer FALSE and the compiler reject every function.
# ONLY the type-pattern keywords belong here.  The argument-list markers
# ("OPTIONAL", "AUX", "ARGS", "VALUE", "NAME", ...) appear in DECLs as STRINGs,
# not atoms, and packages legitimately claim those names as ENTRYs -- COMPDEC's
# 320-name <ENTRY> list contains NAME, and interning it in ROOT made that entry
# unclaimable, aborting the rest of the list.
# exactly the four CHKDCL's VTS tests by identity; NO-RETURN is a COMPDEC
# ENTRY, so pre-interning it would abort that <ENTRY> list too
_DECL_KEYWORDS = ("ANY", "STRUCTURED", "LOCATIVE", "APPLICABLE")


# ch15.3: READ's insertion marker.  "If the ATOM DEFAULT is in that LIST, the
# OBLIST following that ATOM will be used" -- so DEFAULT is a keyword of the
# reader itself, named bare in an OBLIST path, and therefore a ROOT ATOM.  That
# is also what makes MDLLIB's CASE usable: its DEFAULT clause marker is written
# bare by packages that never USE "MACROS" (assem.mud, the four cup.mud
# snapshots, and the macro's own sample usage), and they all mean this ATOM.
_READER_KEYWORDS = ("DEFAULT",)


def populate_decl_keywords(interp):
    """Intern the DECL and reader keywords in ROOT so every OBLIST path shares
    one atom."""
    ob = get_oblist(interp, "ROOT")
    for nm in _DECL_KEYWORDS + _READER_KEYWORDS:
        ob.table.setdefault(nm, T.Atom(nm, None))


def _home_oblist(interp, a):
    """The OBLIST whose table holds THIS atom, or None.  A default-oblist atom
    carries a None tag (no trailer printed), so INITIAL and ROOT are both
    candidates for it -- resolve by table identity, not by guessing INITIAL."""
    if (
        not isinstance(a, T.Atom)
        or getattr(a, "uninterned", False)
        or getattr(a, "_homeless", False)
    ):
        return None
    for nm in [a.oblist] if a.oblist is not None else ["INITIAL", "ROOT"]:
        ob = interp.oblists.get(nm)
        if ob is not None:
            cur = ob.table.get(a.name)
            if cur is a or (cur is not None and cur == a):
                return ob
    return None


@subr("OBLIST?")
def s_oblistp(interp, args):
    """<OBLIST? atom> -- the OBLIST containing ATOM, or #FALSE if it is on none
    (ch15.2.3).  (An OBLIST argument is itself, for convenience.)"""
    a = args[0]
    if isinstance(a, Oblist):
        return a
    if not isinstance(a, (T.Atom, T.Link)):
        raise _obl_err("FIRST-ARG-WRONG-TYPE", "OBLIST?")
    ob = _home_oblist(interp, a)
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
        return o.key  # (name, oblist) of a GVAL slot
    return None


@fsubr("GDECL")
def s_gdecl(interp, forms):
    """<GDECL (atom...) decl (atom...) decl ...> — record the DECL of each atom's
    global value (advisory; retrievable with GET-DECL).  Not enforced (ch14)."""
    from ..env import gunbound

    for i in range(0, len(forms) - 1, 2):
        names, pat = forms[i], forms[i + 1]
        if isinstance(names, T._Seq):
            for nm in names.items:
                if isinstance(nm, T.Atom):
                    key = (nm.name, nm.oblist)
                    interp.gdecls[key] = pat
                    # 14.2: declaring a global ALLOCATES its value cell.  The
                    # 55 then answers <GBOUND? x> T, <GLOC x> a LOCD and
                    # <GET-DECL <GLOC x>> the pattern, while <GASSIGNED? x>
                    # stays #FALSE () until a SETG.
                    if key not in interp.gvals:
                        interp.gvals[key] = gunbound()
    return T.Atom("T")


def _locd(o, who):
    """14.7.3: GET-DECL/PUT-DECL examine "the current DECL (of either the global
    or the local value) of an ATOM", so the first argument is a value-slot
    locative -- a LOCD from LLOC or GLOC -- or an OFFSET (14.8).  MDL 55
    (2026-08-16): an ATOM, a FUNCTION, a FIX, a STRING and even a structure
    locative (<AT (1 2) 1>) are all FIRST-ARG-WRONG-TYPE."""
    if isinstance(o, T.Offset) or (isinstance(o, T.Locative) and o.type_name == "LOCD"):
        return o
    raise MDLError("FIRST-ARG-WRONG-TYPE", T.Atom(who))


def _binding_id(interp, o, make=False):
    """The unique id of the BINDING an LLOC locative points at, so a DECL put
    on it is remembered even with no enclosing #DECL frame to hold it (the 55
    answers FIX to <GET-DECL <LLOC V>> after <PUT-DECL <LLOC V> FIX>, at top
    level)."""
    name = _local_decl_name(interp, o)
    if name is None:
        return None, None
    idx = o.key
    if not isinstance(idx, int):
        return name, None
    ids = interp.lval_ids.setdefault(name, [])
    stk = interp.lvals.get(name) or []
    if len(ids) < len(stk):  # keep POSITIONALLY aligned
        ids[0:0] = [None] * (len(stk) - len(ids))
    bid = ids[idx] if 0 <= idx < len(ids) else None
    if bid is None and make and 0 <= idx < len(ids):
        # an id-less cell (a lenient top-level SET): give it one now, so the
        # DECL cannot be inherited by a LATER binding pushed at this depth
        bid = interp._bind_seq = interp.__dict__.get("_bind_seq", 0) + 1
        ids[idx] = bid
    return name, bid


def _local_decl_name(interp, o):
    """The ATOM name behind an LLOC LOCD (its container is that ATOM's LVAL
    stack), or None if ``o`` isn't a locative to a local value slot."""
    if isinstance(o, T.Locative) and o.kind == "list":
        return next((nm for nm, stk in interp.lvals.items() if stk is o.container), None)
    return None


@subr("GET-DECL")
def s_get_decl(interp, args):
    """<GET-DECL loc-or-offset> — the DECL Pattern of an OFFSET, of an ATOM's
    global value (via the ATOM or a GLOC locative), or of a local value (via an
    LLOC locative, from the in-scope #DECL); #FALSE if none (ch14.7.3)."""
    o = _locd(args[0], "GET-DECL")
    if isinstance(o, T.Offset):
        return o.decl if o.decl is not None else T.False_()
    # 14.7.3: "If the slot being examined is the global slot and the value
    # is MANIFEST, then the ATOM MANIFEST is returned" (the 55)
    key = _decl_key(o)
    if (
        key is not None
        and getattr(o, "kind", None) == "dict"
        and key in getattr(interp, "_manifest", ())
    ):
        return T.Atom("MANIFEST")
    name, bid = _binding_id(interp, o)
    if name is not None:
        put = getattr(interp, "_binding_decls", None)
        if put and bid is not None and bid in put:
            return put[bid]  # a PUT-DECL on this binding
        for frame in reversed(getattr(interp, "_decl_stack", [])):
            if name in frame:
                return frame[name]
        return T.False_()
    key = _decl_key(o)
    if key is not None:
        return interp.gdecls.get(key, T.False_())
    return T.False_()


@subr("PUT-DECL")
def s_put_decl(interp, args):
    """<PUT-DECL loc-or-offset pattern> — set the DECL of an OFFSET, an ATOM's
    global value, or a local value (LLOC); returns the identifier.  With
    <DECL-CHECK> on, the current value must satisfy the new Pattern (ch14.7.3)."""
    o, pat = _locd(args[0], "PUT-DECL"), args[1]
    if isinstance(o, T.Offset):
        # 14.8: "returns a NEW OFFSET with the same INDEX ... but with a new
        # Pattern" -- the argument keeps its own (the 55)
        return T.Offset(o.index, pat)
    name, bid = _binding_id(interp, o, make=True)
    if name is not None:
        if interp.enforce_decl:  # value must satisfy the new pattern
            from ..decl import matches

            val = o.container[o.key]
            if not matches(interp, val, pat):
                raise MDLError("DECL violation: PUT-DECL", val)
        stack = getattr(interp, "_decl_stack", None) or []
        target = next((f for f in reversed(stack) if name in f), None)
        if target is None and stack:
            target = stack[-1]
        if target is not None:
            target[name] = pat
        if bid is not None:  # remembered per BINDING, so a
            if not hasattr(interp, "_binding_decls"):  # top-level SET works too
                interp._binding_decls = {}
            interp._binding_decls[bid] = pat
        return o
    key = _decl_key(o)
    if key is not None:
        interp.gdecls[key] = pat
    return o


def _path_list(interp):
    """The current .OBLIST search path as a Python list of OBLISTs."""
    from ..reader import _oblist_path

    return list(_oblist_path(interp) or [])


def _set_path(interp, oblists):
    interp.set_lval("OBLIST", T.List(oblists))


@subr("USE")
def s_use(interp, args):
    """<USE pkg...> -- add each package's OBLIST to the current .OBLIST search
    path so its ENTRY symbols resolve (the MDL package system).  An unknown
    package name yields a fresh empty OBLIST (so a forward/absent USE is a no-op
    rather than an error).  Returns the new .OBLIST."""
    path = _path_list(interp)
    added = []
    for a in args:
        name = _name_of(a)
        ob = interp.oblists.get(name) or get_oblist(interp, name)
        if ob not in path and ob not in added:
            added.append(ob)
    if added:
        # insert after the first (working) oblist, ahead of INITIAL/ROOT
        _set_path(interp, path[:1] + added + path[1:])
    return interp.lval("OBLIST") if interp.assigned("OBLIST") else T.False_()


@subr("UNUSE")
def s_unuse(interp, args):
    """<UNUSE pkg...> -- remove each package's OBLIST from the .OBLIST path."""
    names = {_name_of(a) for a in args}
    path = [o for o in _path_list(interp) if o.name not in names]
    _set_path(interp, path)
    return interp.lval("OBLIST") if interp.assigned("OBLIST") else T.False_()


# USE-DATUM / USE-TOTAL splice the same way here (no separate data oblist split)
REGISTRY["USE-DATUM"] = REGISTRY["USE"]
REGISTRY["USE-TOTAL"] = REGISTRY["USE"]


@subr("PACKAGE")
def s_package(interp, args):
    """<PACKAGE name internal-name sizes...> -- begin a package: bind .OBLIST
    so new ATOMs land in an internal OBLIST and ENTRYs go in the package's
    (external) OBLIST.  Pair with ENDPACKAGE (the MDL package system).  An
    explicit second STRING names the internal oblist -- the era's per-module
    compiler loaders share ONE internal oblist across every module this way
    (ncompi's 1comp.load/2comp.load: <PACKAGE "CC" "ICC" 13 157>), which is
    what makes a cross-module internal reference the same atom.  Trailing
    FIXes are hash-bucket size hints, meaningless here."""
    name = _name_of(args[0])
    iname = "I" + name
    if len(args) > 1 and isinstance(args[1], T.String):
        iname = args[1].value
    pkg = get_oblist(interp, name)  # external (entry) oblist
    internal = get_oblist(interp, iname)  # internal oblist
    interp.bind(
        "OBLIST", T.List([internal, pkg, get_oblist(interp, "INITIAL"), get_oblist(interp, "ROOT")])
    )
    interp.__dict__.setdefault("_pkg_stack", []).append(
        {"name": name, "pkg": pkg, "internal": internal}
    )
    return args[0]


@fsubr("ENTRY")
def s_entry(interp, forms):
    """<ENTRY atom...> -- declare ATOMs as the package's external entries: move
    them from the internal OBLIST into the package OBLIST so USErs can see them."""
    stack = getattr(interp, "_pkg_stack", None)
    if not stack:
        return T.Atom("T")
    pkg, internal = stack[-1]["pkg"], stack[-1]["internal"]
    for f in forms:
        if not isinstance(f, T.Atom):
            continue
        internal.table.pop(f.name, None)  # drop the internal copy
        a = pkg.table.get(f.name)
        if a is None:
            a = T.Atom(f.name, pkg.name)
            pkg.table[f.name] = a
    return T.Atom("T")


REGISTRY["RENTRY"] = REGISTRY["ENTRY"]  # read-only entry: same here


@subr("ENDPACKAGE")
def s_endpackage(interp, args):
    """<ENDPACKAGE> -- end the current package, restoring the prior .OBLIST."""
    if interp.assigned("OBLIST"):
        interp.unbind("OBLIST")
    stack = getattr(interp, "_pkg_stack", None)
    if stack:
        stack.pop()
    return T.Atom("T")


REGISTRY["END-PACKAGE"] = REGISTRY["ENDPACKAGE"]
