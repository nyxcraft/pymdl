"""General-purpose SUBRs from the MDL manual (Appendix 2) that Zork doesn't
use but that round out the language: predicates (STRUCTURED?/BOUND?/GBOUND?/
LEGAL?/MANIFEST?), structure ops (CONS/SORT/SUBSTRUC kin), word ops (ROT),
string compare (STRCOMP), type/offset helpers (TYPEPRIM/OFFSET), and the
binding mutators (UNASSIGN/MANIFEST/UNMANIFEST).

Semantics follow docs/mdl/appendix-2-predefined-subroutines.md.
"""
from __future__ import annotations

import functools

from .. import types as T
from ..env import MDLError
from ..printer import unparse
from .. import eval as _ev
from .registry import subr

TRUE = T.Atom("T")


def _bool(b):
    return TRUE if b else T.False_()


def _atom(args, who):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError(f"{who} needs an ATOM", a)
    return a


# --- predicates ------------------------------------------------------------

@subr("STRUCTURED?")
def s_structuredp(interp, args):
    return _bool(isinstance(args[0], (T._Seq, T.String)))


@subr("BOUND?")
def s_boundp(interp, args):
    # has a local binding (we don't separate "bound but unassigned")
    return _bool(interp.assigned(_atom(args, "BOUND?").name))


@subr("GBOUND?")
def s_gboundp(interp, args):
    a = _atom(args, "GBOUND?")
    return _bool(interp.gassigned(a.name, a.oblist))


@subr("LEGAL?")
def s_legalp(interp, args):
    # stack objects can go "illegal" when their frame dies; pymdl values never
    # do (Python keeps them alive), so everything is always legal.
    return TRUE


# --- binding mutators ------------------------------------------------------

@subr("UNASSIGN")
def s_unassign(interp, args):
    a = _atom(args, "UNASSIGN")
    stk = interp.lvals.get(a.name)
    if stk:
        stk.pop() if len(stk) > 1 else interp.lvals.pop(a.name, None)
    return a


@subr("MANIFEST")
def s_manifest(interp, args):
    """Declare globals constant; we record the set so MANIFEST? can answer."""
    m = interp.__dict__.setdefault("_manifest", set())
    for a in args:
        if isinstance(a, T.Atom):
            m.add((a.name, a.oblist))
    return TRUE


@subr("UNMANIFEST")
def s_unmanifest(interp, args):
    m = interp.__dict__.setdefault("_manifest", set())
    for a in args:
        if isinstance(a, T.Atom):
            m.discard((a.name, a.oblist))
    return TRUE


@subr("MANIFEST?")
def s_manifestp(interp, args):
    a = _atom(args, "MANIFEST?")
    m = getattr(interp, "_manifest", ())
    return _bool((a.name, a.oblist) in m)


# --- structure ops ---------------------------------------------------------

@subr("CONS")
def s_cons(interp, args):
    new, lst = args[0], args[1]
    if not (isinstance(lst, T._Seq) and lst.primtype == "LIST"):
        raise MDLError("CONS needs a LIST as its second argument", lst)
    return T.List([new] + list(lst.items))


def _sort_key(o):
    """Default ordering for SORT/STRCOMP-free comparison: numbers, then
    characters, then strings, then atoms by print-name."""
    if isinstance(o, (T.Fix, T.Float)):
        return (0, o.value)
    if isinstance(o, T.Character):
        return (0, ord(o.ch))
    if isinstance(o, T.String):
        return (1, o.value)
    if isinstance(o, T.Atom):
        return (2, o.name)
    return (3, id(o))


@subr("SORT")
def s_sort(interp, args):
    """<SORT PRED KEY-STRUC [REC-LEN [KEY-OFFSET [OTHER-STRUC OTHER-LEN ...]]]>

    Sorts KEY-STRUC ascending in place and returns it.  Records are REC-LEN
    elements wide, compared at KEY-OFFSET.  PRED FALSE = default ordering; else
    PRED is a "greater-than" predicate applied to two keys.  Extra
    (struc, rec-len) pairs are rearranged by the same permutation.
    """
    pred = args[0]
    key = args[1]
    reclen = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else 1
    keyoff = args[3].value if len(args) > 3 and isinstance(args[3], T.Fix) else 0
    others = []
    i = 4
    while i + 1 < len(args):
        others.append((args[i], args[i + 1].value))
        i += 2
    if not isinstance(key, T._Seq):
        raise MDLError("SORT needs a structured KEY-STRUC", key)

    items = list(key.items)
    nrec = len(items) // reclen
    recs = list(range(nrec))

    def keyval(r):
        return items[r * reclen + keyoff]

    use_pred = T.is_applicable(pred)

    def greater(a, b):
        if use_pred:
            res = _ev.apply_evaluated(interp, pred, [a, b])
            return not isinstance(res, T.False_)
        return _sort_key(a) > _sort_key(b)

    def cmp(ra, rb):
        a, b = keyval(ra), keyval(rb)
        if greater(a, b):
            return 1
        if greater(b, a):
            return -1
        return 0

    recs.sort(key=functools.cmp_to_key(cmp))

    def reorder(struc, rl):
        src = list(struc.items)
        out = []
        for r in recs:
            out.extend(src[r * rl:(r + 1) * rl])
        # tail (elements beyond whole records) stays put
        out.extend(src[nrec * rl:])
        for idx, v in enumerate(out, start=1):
            struc.set(idx, v)

    reorder(key, reclen)
    for struc, rl in others:
        if isinstance(struc, T._Seq):
            reorder(struc, rl)
    return key


# --- word ops --------------------------------------------------------------

_W = 36
_WMASK = (1 << _W) - 1


@subr("ROT")
def s_rot(interp, args):
    """Rotate the bits of a 36-bit word left by AMOUNT (negative = right)."""
    word = args[0].value & _WMASK
    amt = args[1].value % _W
    rotated = ((word << amt) | (word >> (_W - amt))) & _WMASK if amt else word
    return T.Fix(rotated).chtype(args[0].type_name) if args[0].type_name != "FIX" \
        else T.Fix(rotated)


# --- strings ---------------------------------------------------------------

def _text(o):
    if isinstance(o, T.String):
        return o.value
    if isinstance(o, T.Atom):
        return o.name
    raise MDLError("STRCOMP needs STRING or ATOM arguments", o)


@subr("STRCOMP")
def s_strcomp(interp, args):
    a, b = _text(args[0]), _text(args[1])
    return T.Fix(0 if a == b else (1 if a > b else -1))


# --- type / offset helpers -------------------------------------------------

_BUILTIN_PRIMTYPE = {
    "FIX": "WORD", "FLOAT": "WORD", "CHARACTER": "WORD", "OFFSET": "WORD",
    "SUBR": "WORD", "FSUBR": "WORD", "WORD": "WORD",
    "LIST": "LIST", "FORM": "LIST", "FUNCTION": "LIST", "MACRO": "LIST",
    "SEGMENT": "LIST", "FALSE": "LIST",
    "VECTOR": "VECTOR", "TUPLE": "VECTOR",
    "UVECTOR": "UVECTOR",
    "STRING": "STRING", "BYTES": "STRING",
    "ATOM": "ATOM",
}


@subr("TYPEPRIM")
def s_typeprim(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("TYPEPRIM needs a TYPE ATOM", a)
    name = a.name
    if name in _BUILTIN_PRIMTYPE:
        return T.Atom(_BUILTIN_PRIMTYPE[name])
    if name in interp.newtypes:
        pt = interp.newtypes[name]
        # newtype primtype may itself be a user type; resolve one level
        return T.Atom(_BUILTIN_PRIMTYPE.get(pt, pt))
    raise MDLError("TYPEPRIM: unknown type", a)


@subr("VALID-TYPE?")
def s_valid_typep(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("VALID-TYPE? needs an ATOM", a)
    known = a.name in _BUILTIN_PRIMTYPE or a.name in interp.newtypes \
        or a.name in ("SEGMENT", "TUPLE", "ASOC", "CHANNEL", "OBLIST",
                      "ACTIVATION", "ENVIRONMENT", "FRAME", "PROCESS")
    return T.Atom(a.name) if known else T.False_()


@subr("OFFSET")
def s_offset(interp, args):
    n = args[0]
    if not isinstance(n, T.Fix):
        raise MDLError("OFFSET needs a FIX index", n)
    pattern = args[1] if len(args) > 1 else None
    return T.Offset(n.value, pattern)


# --- printing measure ------------------------------------------------------

@subr("FLATSIZE")
def s_flatsize(interp, args):
    obj = args[0]
    mx = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else None
    n = len(unparse(obj))
    if mx is not None and n > mx:
        return T.False_()
    return T.Fix(n)
