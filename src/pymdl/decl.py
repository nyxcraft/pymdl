"""#DECL type-checking engine.

MDL's DECL system declares the types of variables/values: a pattern matcher
over the documented forms, plus the 14.7.1 enforcement pass (on by default,
like an initial MDL): SET/SETG, FUNCTION arguments and (VALUE) results,
PROG/REPEAT values, and CHTYPE to a DECLed NEWTYPE.

Patterns (an MDL object):
  ANY                       -> matches anything
  <type-name>               -> obj.type_name == name  (FIX STRING ROOM ...)
  STRUCTURED / APPLICABLE   -> category predicates
  <PRIMTYPE p>              -> obj.primtype == p
  <OR p1 p2 ...>            -> any sub-pattern matches
  <LIST p1 p2 ...>          -> a LIST whose elements match p1,p2,... in order
  <VECTOR [REST p]>         -> a VECTOR all of whose elements match p
  <type ... [REST p]>       -> fixed prefix patterns, then p repeats
"""

from __future__ import annotations

import operator as _operator

from . import types as T

_CATEGORY = {
    "ANY": lambda o: True,
    "STRUCTURED": lambda o: isinstance(o, (T._Seq, T.String)),
    "APPLICABLE": lambda o: T.is_applicable_form(o),
    "ATOM": lambda o: isinstance(o, T.Atom),
    # the category of all locative TYPEs (LOCD/LOCL/LOCV/LOCS/LOCA/...), ch12
    "LOCATIVE": lambda o: isinstance(o, T.Locative),
}

# "system" TYPEs whose internal layout pymdl doesn't model element-by-element:
# a <TYPE elt...> decl on these is satisfied by the TYPE alone.
_OPAQUE = {"CHANNEL", "ACTIVATION", "FRAME", "OBLIST", "PROCESS", "TUPLE"}

# bare-atom pattern names that `matches` answers BEFORE its plain TYPE test, so
# a tail of them cannot be bulk-checked by comparing type_name (see _REST below).
_ATOM_SPECIAL = frozenset(("FALSE", "ACTIVATION", "FRAME"))

# the bulk tail check's per-element operation, hoisted so it is built once
_TYPE_NAME = _operator.attrgetter("type_name")


def _atom_name(p):
    return p.name if isinstance(p, T.Atom) else None


def _named_decl(interp, atom):
    """A *named DECL* (ch14): an ATOM given a DECL Pattern via <PUT atom DECL pat>
    (e.g. RAPPLIC == <OR ATOM FALSE OFFSET>, APPTRACE == <OR TFUNCTION ...>).
    Returns the Pattern or None.

    ``atom`` is the actual pattern ATOM, so the association is looked up on the
    atom's own OBLIST -- a named DECL defined inside a PACKAGE (e.g. APPTRACE in
    the TRACE package) lives on that package's OBLIST, not the default one."""
    from .subrs.assoc import getprop

    if not isinstance(atom, T.Atom):
        atom = T.Atom(atom)
    # The DECL indicator is interned in the same lexical context as the named-DECL
    # atom, so inside a PACKAGE it lives on that package's OBLIST (a bare `DECL`
    # read there is not the default-oblist DECL).  Look it up on the atom's own
    # OBLIST first, then fall back to the default.
    ob = getattr(atom, "oblist", None)
    for ind in ((T.Atom("DECL", ob),) if ob is not None else ()) + (T.Atom("DECL"),):
        pat = getprop(interp, atom, ind)
        if pat is not None and not T.is_false(pat) and pat is not True:
            return pat
    return None


def _obj_pt(interp, obj):
    """The observable PRIMTYPE of an object.  appendix-3: TUPLE is its own
    PRIMTYPE (pymdl shares VECTOR storage for it, so key off the TYPE name)."""
    name = getattr(obj, "type_name", None)
    # A later dialect may re-primtype the builtins: MIM makes a TUPLE PRIMTYPE
    # VECTOR and a FIX PRIMTYPE FIX (mim.txt:58, :49), and MIMC's own CHKDCL
    # declares <DEFINE TYPE-MERGE ("TUPLE" TYPS) #DECL ((TYPS) <PRIMTYPE
    # VECTOR> ...)> on the strength of it.  mim/dialect.py sets the override;
    # an interpreter without it reads the 55's primtypes, below, unchanged.
    over = getattr(interp, "_mim_primtypes", None)
    if over is not None and name in over:
        return over[name]
    if name == "TUPLE":
        return "TUPLE"
    return getattr(obj, "primtype", None)


def matches(interp, obj, pattern, exact=False, seen=None) -> bool:
    # Cycle guard: matching a cyclic structure (or a structure against a
    # recursively-defined pattern) revisits (object, pattern) pairs; treat a
    # revisit as satisfied (the coinductive reading) instead of recursing forever.
    # pattern first: it is the more selective half, and for a bare-atom
    # pattern -- a type name, the common case -- this short-circuits without
    # touching obj.  Both are pure predicates, so the order is free.
    if isinstance(pattern, (T.Form, T.Vector, T.Segment)) and isinstance(obj, (T._Seq, T.String)):
        key = (id(obj), id(pattern))
        if seen is None:
            seen = set()
        elif key in seen:
            return True
        seen.add(key)
    # a SEGMENT-prefixed decl, !<struc ...>, means EXACTLY that many elements (no
    # extra), where the plain FORM <struc ...> is "at least" (14.1).  Match the
    # rebuilt FORM but require no trailing elements.
    if isinstance(pattern, T.Segment):
        return matches(interp, obj, T.Form(list(pattern.items)), exact=True, seen=seen)
    # a bare atom: a type name or a category
    name = _atom_name(pattern)
    if name is not None:
        if name in _CATEGORY:
            return _CATEGORY[name](obj)
        if name == "FALSE":
            return T.is_false(obj)
        # pymdl represents ACTIVATIONs/FRAMEs as tagged ATOMs (see control.py)
        if name == "ACTIVATION":
            return obj.type_name == "ACTIVATION" or hasattr(obj, "_activation")
        if name == "FRAME":
            return obj.type_name == "FRAME" or hasattr(obj, "_frame")
        # a TYPE name is an exact TYPE test (14.1) -- a chtyped object does NOT
        # satisfy its base type's atom (the documented 14.6 "OOPS" behavior:
        # <LIST ...> rejects an OOPS; write <<PRIMTYPE LIST> ...> to accept any
        # LIST-primtype).  A NEWTYPE atom is likewise a TYPE test, never an
        # expansion into the NEWTYPE's own DECL -- expanding would recurse
        # forever on recursively-DECLed TYPEs (the 14.6 BAR example).
        if obj.type_name == name:
            return True
        nt = getattr(interp, "newtypes", {})
        if name in nt:
            return False
        # a named DECL (RAPPLIC, ...): an ATOM that is not a TYPE name, given a
        # Pattern via <PUT atom DECL pattern>; match against that Pattern
        named = _named_decl(interp, pattern)
        if named is not None and _atom_name(named) != name:
            return matches(interp, obj, named, seen=seen)
        return False

    # a FORM pattern: <OR ...> / <PRIMTYPE ...> / <type elt-patterns...>
    if isinstance(pattern, T.Form) and pattern.items:
        head = _atom_name(pattern.items[0])
        rest = pattern.items[1:]
        if head == "OR":
            return any(matches(interp, obj, p, seen=seen) for p in rest)
        if head == "QUOTE":
            # a 'value pattern: 14.1 -- "the test used is =?, not ==?"
            # (the 55: <DECL? '(1 2) ''(1 2)> is T)
            return bool(rest) and obj == rest[0]
        if head == "PRIMTYPE":
            want = _atom_name(rest[0]) if rest else None
            return _obj_pt(interp, obj) == want
        if head == "ANY":
            return True
        if head in ("SPECIAL", "UNSPECIAL"):  # specialty wrapper: match inner
            return matches(interp, obj, rest[0], seen=seen) if rest else True
        # <BYTES n>: a leading FIX is the byte-SIZE (bit width), not an element
        # pattern (ch18 / IBYTES size length).  Check it against the BYTES'
        # byte_size; any further patterns are real element patterns.
        if head == "BYTES":
            if not matches(interp, obj, pattern.items[0]):
                return False  # not a BYTES at all
            return _match_bytes(obj, rest, exact)
        # opaque "system" types whose internal layout we don't model element-wise
        # (CHANNEL/ACTIVATION/FRAME/...): a <TYPE elt...> decl matches on type alone
        if head in _OPAQUE and obj.type_name == head:
            return True
        # <type ...elt-patterns...> : obj must be that type/category, and its
        # elements must match the element patterns (supporting a [REST p] tail)
        if head is not None:
            if not (matches(interp, obj, pattern.items[0], seen=seen)):
                # head may be a category (STRUCTURED) or a type name
                if head not in _CATEGORY and obj.type_name != head:
                    return False
            return _match_elements(interp, obj, rest, exact, seen=seen)
        # the head is itself a pattern, e.g. <<PRIMTYPE VECTOR> [REST ...]> : the
        # object must satisfy that head-pattern, then its elements match the rest
        if isinstance(pattern.items[0], (T.Form, T.Vector)):
            if not matches(interp, obj, pattern.items[0], seen=seen):
                return False
            # <<PRIMTYPE BYTES> n m>: FIXes are byte-size / element count (as <BYTES>),
            # for any BYTES-primtype object incl. a CHTYPE'd one (e.g. ZSTR).
            if getattr(obj, "primtype", None) == "BYTES" and rest and isinstance(rest[0], T.Fix):
                return _match_bytes(obj, rest, exact)
            return _match_elements(interp, obj, rest, exact, seen=seen)

    # a VECTOR pattern (e.g. the [REST p] form, or a structure template)
    if isinstance(pattern, T.Vector):
        return _match_elements(interp, obj, pattern.items, exact, seen=seen)

    return False


def _match_bytes(obj, fixes, exact) -> bool:
    """A BYTES decl carries only FIXes: <BYTES> (any), <BYTES n> (byte-size n),
    <BYTES n m> (byte-size n, at least m elements; `!` form => exactly m).  BYTES
    elements are always FIX, so they are never declared individually (14.1)."""
    fixes = [f for f in fixes if isinstance(f, T.Fix)]
    if fixes:
        if getattr(obj, "byte_size", 8) != fixes[0].value:
            return False
    if len(fixes) > 1:
        n = fixes[1].value
        ln = obj.length() if hasattr(obj, "length") else len(getattr(obj, "items", []))
        return ln == n if exact else ln >= n
    return True


# backstop for _Elems' lazy walk of a truly circular LIST under an unbounded
# [REST ...] pattern.  (ch7.8 traversals -- LENGTH/NTH/PRINT -- run forever as
# real MDL does; the DECL checker is pymdl's substitute for compiler-time type
# machinery and stays bounded so a bad DECL diagnoses instead of hanging.)
_DECL_WALK_CAP = 1 << 20


class _Elems:
    """Lazy element access for pattern matching.  Real MDL's DECL check inspects
    only as many elements as the pattern needs, so it terminates on structures
    that are momentarily circular (e.g. DEBUGR's DTRACE ring mid-rotation, whose
    GDECL <LIST <VECTOR [6 ANY]>> constrains just the first element).  Cons-list
    spines are walked node by node on demand; array-backed structures are cheap
    to take whole.  A cap backstops a deep walk of a truly circular LIST."""

    def __init__(self, obj):
        if isinstance(obj, T.String):
            self._elems, self._node = list(obj.value), None
        elif isinstance(obj, T._ConsList):
            self._elems, self._node = [], obj
        else:
            self._elems, self._node = list(obj.items), None

    def _fill(self, n):
        while self._node is not None and len(self._elems) < n:
            if self._node._empty():
                self._node = None
                return
            if len(self._elems) > _DECL_WALK_CAP:
                from .env import MDLError

                raise MDLError("circular structure: traversal would not terminate (ch7.8)")
            self._elems.append(self._node.store[self._node.offset])
            self._node = self._node._rest()

    # `has` then `get` is the caller's idiom, so an element cost TWO _fill
    # calls -- and for an array-backed structure (_node is None, the common
    # case) _fill only tests that and returns.  A deep [REST p] check over a
    # 15,000-element structure made 231 MILLION of those calls in one test.
    # The lazy walk still happens; it is just no longer entered when there is
    # nothing left to walk.
    def has(self, i):
        if self._node is None:
            return i < len(self._elems)
        self._fill(i + 1)
        return i < len(self._elems)

    def get(self, i):
        if self._node is None:
            return self._elems[i]
        self._fill(i + 1)
        return self._elems[i]


def _match_elements(interp, obj, elt_patterns, exact=False, seen=None) -> bool:
    """Match a structure's elements against a list of patterns.

    Positional patterns are *minimum-length* (MDL ch14.2): ``<VECTOR ATOM FIX>``
    means "a VECTOR at least two long whose 1st/2nd elements are ATOM/FIX";
    extra trailing elements are allowed.  A ``[REST p...]`` vector constrains the
    remaining tail, checked in full -- as the era interpreter did: ch14.2 advises
    [1 FIX] over [REST FIX] in a MAPR precisely because [REST FIX] "would take
    excessive checking time", i.e. every element was checked.  Clearing
    ``interp.decl_deep`` opts into first-period-only (shallow) REST checking."""
    if not isinstance(obj, (T._Seq, T.String)):
        return not elt_patterns
    deep = getattr(interp, "decl_deep", False)
    cur = _Elems(obj)
    i = 0
    for pi, pat in enumerate(elt_patterns):
        if isinstance(pat, T.Vector) and pat.items:
            head0 = pat.items[0]
            # [OPT p...] / [OPTIONAL p...] : the following element decls are each
            # optional, matched positionally (ch14.2).  Consume up to len(p...)
            # elements -- a present one must match its pattern; once an element is
            # absent the rest of the group is too.  Like REST it is a tail
            # constraint: if it is the last pattern group, no extra elements may
            # remain ([OPT FIX] accepts (), (5), but not (5 10)).
            if _atom_name(head0) in ("OPT", "OPTIONAL"):
                reps = pat.items[1:]
                for rp in reps:
                    if not cur.has(i):
                        break  # remaining optionals absent -- OK
                    if rp is not None and not _scalar_or_match(interp, cur.get(i), rp, seen):
                        return False  # a present optional must match
                    i += 1
                if pi == len(elt_patterns) - 1:
                    return not cur.has(i)  # last group: no extra allowed
                continue
            # [REST p...] : remaining elements match p... (cyclically).  Shallow
            # by default -- one full period suffices for a uniform tail.
            if _atom_name(head0) == "REST":
                reps = pat.items[1:]
                # Bulk tail check.  ch14.2 warns [REST FIX] "would take
                # excessive checking time" and it does: one library test spends
                # 66s deep-checking [REST FIX] against 19,000-element UVECTORs,
                # 4,389 times -- 83 million trips through has/get/_fill/
                # _scalar_or_match/matches/_atom_name for what is one attribute
                # compare per element.  When the pattern is a single bare ATOM
                # naming a plain TYPE, `matches` answers every element at its
                # `obj.type_name == name` test, so scanning the type names IS
                # the check.  An element that fails is NOT a failure -- it falls
                # through to the loop below, which still consults NEWTYPEs and
                # named DECLs.  So this only ever skips work, never verdicts.
                #
                # This scan is what DECL checking now costs (115M element visits
                # across the suite, all of them faithful: ch14 checks a DECL on
                # every SET, which is where they come from).  So it does the one
                # unavoidable operation and does it in C.  `type_name` is a plain
                # class attribute on every MDL object -- never a property -- so
                # there is nothing cheaper to read.  An element that carries none
                # (a STRING's characters are raw `str`) raises, and raising falls
                # through to the loop, which handles those via _scalar_or_match.
                if deep and cur._node is None and len(reps) == 1:
                    _nm = reps[0].name if isinstance(reps[0], T.Atom) else None
                    if _nm is not None and _nm not in _CATEGORY and _nm not in _ATOM_SPECIAL:
                        try:
                            # set(map(...)) does the whole scan in C -- no Python
                            # frame per element -- which is 14ns/element against
                            # 23 for the equivalent generator.  Two differences,
                            # both of which only ever cost a fall-through to the
                            # loop below and never change its verdict: it cannot
                            # short-circuit on a mismatch (rare -- a failing DECL
                            # raises), and on an EMPTY tail it yields False where
                            # `all` yields True (the loop then returns True at
                            # once, having nothing to walk).
                            _ok = set(map(_TYPE_NAME, cur._elems[i:])) == {_nm}
                        except AttributeError:
                            _ok = False
                        if _ok:
                            return True
                k = 0
                while cur.has(i):
                    rp = reps[k % len(reps)] if reps else None
                    if rp is not None and not _scalar_or_match(interp, cur.get(i), rp, seen):
                        return False
                    i += 1
                    k += 1
                    if not deep and reps and k >= len(reps):
                        return True  # shallow: first period checked, accept tail
                    if not deep and not reps:
                        return True  # [REST] with no pattern constrains nothing
                return True
            # [N p...] : exactly N elements match p... (cyclically); a trailing
            # REST after the count means "N or more" (e.g. [3 ANY], [1 REST FIX])
            if isinstance(head0, T.Fix):
                # 14.2: "the sequence of Patterns which is REST of the VECTOR
                # is repeated the number of times given" -- N repetitions of
                # the WHOLE group (the 55: <VECTOR [2 FIX STRING]> wants four
                # elements; [1 "A" 2] fails)
                count = head0.value
                tail = pat.items[1:]
                rest = bool(tail) and _atom_name(tail[0]) == "REST"
                reps = tail[1:] if rest else tail
                for _r in range(count):
                    for rp in reps or [None]:
                        if not cur.has(i):
                            return False
                        if rp is not None and not _scalar_or_match(interp, cur.get(i), rp, seen):
                            return False
                        i += 1
                if rest:
                    k = 0
                    while cur.has(i):
                        rp = reps[k % len(reps)] if reps else None
                        if rp is not None and not _scalar_or_match(interp, cur.get(i), rp, seen):
                            return False
                        i += 1
                        k += 1
                        if not deep and reps and k >= len(reps):
                            return True  # shallow: first period checked
                    return True
                continue
        if not cur.has(i):
            return False
        if not _scalar_or_match(interp, cur.get(i), pat, seen):
            return False
        i += 1
    # positional patterns are minimum-length; a SEGMENT pattern (!<...>) is exact,
    # so it additionally forbids trailing elements (14.1).
    return not cur.has(i) if exact else True


def _scalar_or_match(interp, elem, pat, seen=None):
    # string elements are characters; just accept against CHARACTER/ANY
    if isinstance(elem, str):
        n = pat.name if isinstance(pat, T.Atom) else None
        return n in (None, "ANY", "CHARACTER")
    return matches(interp, elem, pat, seen=seen)


def parse_decl(declobj):
    """A #DECL body -> {param-name: pattern}.  Body is
    ((P1 P2) PAT (P3) PAT ...); also tolerates "VALUE"/"OPTIONAL" string markers.

    Memoized on the #DECL object: it's a stable part of a FUNCTION's body, re-parsed
    on every call (twice -- check_args + the fn_decls loop).  All callers treat the
    result read-only, so the cache is shared safely."""
    cached = getattr(declobj, "_parsed_decl", None)
    if cached is not None:
        return cached
    out = {}
    items = declobj.items if isinstance(declobj, T._Seq) else []
    i = 0
    while i + 1 < len(items) + 1 and i < len(items):
        names = items[i]
        if isinstance(names, T.String):  # "VALUE"/"OPTIONAL" marker
            i += 2
            continue
        if not isinstance(names, T._Seq):
            i += 1
            continue
        pat = items[i + 1] if i + 1 < len(items) else None
        i += 2
        for nm in names.items:
            if isinstance(nm, T.Atom) and pat is not None:
                out[nm.name] = pat
    try:
        declobj._parsed_decl = out
    except (AttributeError, TypeError):
        pass
    return out


def type_mismatch(atom, pattern, val, who):
    """The era's DECL-violation ERROR call (the 55: <PROG (X) #DECL ((X) FIX)
    <SET X "A">> -> *ERROR* TYPE-MISMATCH X FIX "A" SET) -- the ATOM, its
    Pattern, the offending value, and the SUBR that complained."""
    from .env import MDLError

    e = MDLError("TYPE-MISMATCH", val)
    e._era_args = [
        T.Atom("TYPE-MISMATCH", "ERRORS"),
        atom if isinstance(atom, T.Atom) else T.Atom(str(atom)),
        pattern,
        val,
        T.Atom(who),
    ]
    return e


def check_value(interp, decls, val, where):
    """14.7.1: when DECL checking is on, the value returned by a FUNCTION (and
    by PROG and REPEAT) is checked against the body's (VALUE) DECL."""
    vd = decls.get("VALUE") if decls else None
    if vd is not None and not matches(interp, val, vd):
        raise type_mismatch(T.Atom("VALUE"), vd, val, where)
    return val


def check_args(interp, body, bound_names):
    """Optional: if body starts with a #DECL, verify each bound param matches.
    Returns None or raises MDLError on the first violation."""

    for b in body:
        if getattr(b, "type_name", None) == "DECL":
            check_args_parsed(interp, parse_decl(b), bound_names)
            return


def check_args_parsed(interp, decls, bound_names):
    """check_args's bound-name half, given ALREADY-PARSED decls -- so a caller
    holding the FUNCTION's cached decls (eval._fn_decls) need not re-scan the
    body to find them."""
    for item in bound_names:
        # An entry may be (binding-key, pname).  A #DECL names its variables by
        # PNAME, but the local CELL is keyed by the atom's identity (env._lkey),
        # so the two halves are no longer the same string: looking the binding up
        # by pname found nothing and the check silently passed -- which is how
        # <FILE-ASSEMBLE FOO> stopped raising the era's TYPE-MISMATCH.
        key, name = item if isinstance(item, tuple) else (item, item)
        if name in decls and interp.assigned(key):
            val = interp.lval(key)
            if not matches(interp, val, decls[name]):
                raise type_mismatch(T.Atom(name), decls[name], val, "EVAL")
