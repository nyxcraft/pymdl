"""Structure SUBRs: LENGTH EMPTY? REST NTH GET PUT PUTREST MEMQ MEMBER SUBSTRUC,
constructors LIST VECTOR UVECTOR FORM STRING, and the I-constructors.

Phase 2 uses copy semantics for REST/MEMQ (they return a fresh structure of the
same type rather than a shared view); true shared substructures and TOP/BACK
arrive with the storage model in a later phase.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .pred import eq_exact, mdl_bool
from .registry import subr

# canonical ERRORS-oblist condition names (appendix-4)
_E_NONSTRUC = "NON-STRUCTURED-ARG-TO-INTERNAL-PUT-REST-NTH-TOP-OR-BACK"


def _argerr(err, who):
    """The 55 names the argument POSITION, with the SUBR as the irritant:
    <REST 5> is FIRST-ARG-WRONG-TYPE REST there, not the generic
    NON-STRUCTURED-ARG-TO-INTERNAL-PUT-REST-NTH-TOP-OR-BACK (2026-08-16)."""
    e = MDLError(err, T.Atom(who))
    e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
    return e


_E_RANGE = "OUT-OF-BOUNDS"  # the 55's name (NTH-REST-PUT-OUT-OF-RANGE is a later release's)

_SEQ = (T.List, T.Form, T.Vector, T.Uvector, T.Segment, T.False_, T.Function)


def _same(struct, items):
    """A new structure of struct's class+type holding items."""
    new = type(struct)(items)
    new.type_name = struct.type_name
    if isinstance(struct, T.Bytes):  # byte-size is part of a BYTES's nature;
        new.byte_size = struct.byte_size  # carry it over, exactly as REST/view do
    return new


def _index(o):
    """An index argument may be a FIX or an OFFSET."""
    if isinstance(o, T.Offset):
        return o.index
    if isinstance(o, T.Fix):
        return o.value
    raise MDLError("index must be a FIX or OFFSET", o)


def _len(o, err="ARG-WRONG-TYPE"):
    if isinstance(o, T.String):
        return len(o.value)
    if isinstance(o, T._Seq):
        return o.length()  # O(1) via the flat cache; .items would rebuild O(n)
    if getattr(o, "type_name", None) == "OBLIST":
        return len(o.items)  # PRIMTYPE UVECTOR of buckets: the bucket count
    raise MDLError(err, o)


@subr("LENGTH")
def s_length(interp, args):
    return T.Fix(_len(args[0], "FIRST-ARG-WRONG-TYPE"))


@subr("EMPTY?")
def s_empty(interp, args):
    o = args[0]
    if isinstance(o, T._Seq) and hasattr(o, "_empty"):
        # O(1) on a cons LIST: _len flattens the whole remaining spine, and
        # an EMPTY?-per-step REST walk of a 20000-list took 97 SECONDS that
        # way (bench_mdl restwalk, 2026-08-29) -- the LENGTH? lesson again
        return mdl_bool(o._empty())
    return mdl_bool(_len(o) == 0)


@subr("LENGTH?")
def s_lengthp(interp, args):
    # the 55 checks the max: <LENGTH? (1 2) "A"> is SECOND-ARG-WRONG-TYPE
    # LENGTH? (2026-08-16), where pymdl died of a Python TypeError
    o = args[0]
    limit = _count_arg(args, 1, "LENGTH?", "SECOND-ARG-WRONG-TYPE")
    # 8.2.4: LENGTH? need not step to the end -- stop once it exceeds `limit`.  On a
    # cons LIST that keeps it O(limit), not O(length) (avoids the peephole going n^2).
    if isinstance(o, T._Seq) and hasattr(o, "_rest"):
        node, n = o, 0
        while not node._empty():
            n += 1
            if n > limit:
                return T.False_()
            node = node._rest()
        return T.Fix(n)
    n = _len(o)
    return T.Fix(n) if n <= limit else T.False_()


_STRUCT = (T._Seq, T.String)


# the canonical Python class for each PRIMTYPE (used by REST's CHTYPE-to-PRIMTYPE)
_PRIM_CLASS = {
    "LIST": T.List,
    "VECTOR": T.Vector,
    "UVECTOR": T.Uvector,
    "STRING": T.String,
    "BYTES": T.Bytes,
}


def _to_primtype(v, prim):
    """§7.1.3: the REST view CHTYPEd to its PRIMTYPE.  Usually just a TYPE relabel,
    but FORM's view is a `Form` whose PRIMTYPE `LIST` must actually behave/PRINT as a
    LIST, so reclass to the canonical class (sharing storage) when they differ."""
    cls = _PRIM_CLASS.get(prim)
    if cls is not None and not isinstance(v, cls):
        if isinstance(v, T._ConsList):
            # SHARE the cons node, never copy it.  MDL 55, measured 2026-09-09:
            # <SET F '<A B C>> <PUTREST <REST .F> (Z)> .F  ->  <A B Z>, and
            # <PUTREST .R <REST .R 2>> through R = <REST .F> -> <A B>.  A fresh
            # List over the same cells took the PUTREST onto ITS cdr and the
            # FORM's own node never saw it, so CUP's constant folding (cup.mud
            # :573, PUTREST through <REST .ELE> of an instruction FORM) ran to
            # completion and changed nothing -- or, when it later PUTRESTed the
            # FORM directly, dropped the folded sum: '<MOVSI 0 *400000*> came
            # out <MOVSI>, MOVSI 0,0 in the code where the era has MOVSI
            # 0,400000.  _share_as is CHTYPE's sharing header (twins kept in
            # step by putrest); only the class is the canonical one for prim.
            r = v._share_as(prim)
            r.__class__ = cls
            return r
        r = object.__new__(cls)
        r.store, r.offset, r.type_name = v.store, v.offset, prim
        end = getattr(v, "_end", None)
        if end is not None:
            r._end = end
        cdr = getattr(v, "__dict__", {}).get("_cdr")
        if cdr is not None:
            r._cdr = cdr
        return r
    v.type_name = prim
    return v


def _count_arg(args, i, who, err, default=1):
    """The FIX an offsetting SUBR takes.  MDL 55 (2026-08-16) checks it:
    <REST (1 2) "A"> is SECOND-ARG-WRONG-TYPE REST, <BACK <REST (1 2)> "A">
    SECOND-ARG-WRONG-TYPE BACK, <SUBSTRUC "AB" "X" 1> ARG-WRONG-TYPE
    SUBSTRUC -- where pymdl used to reach for .value and die of a Python
    TypeError.  The banner's irritant is the SUBR."""
    if len(args) <= i:
        return default
    a = args[i]
    if not isinstance(a, T.Fix) or a.type_name not in ("FIX", "OFFSET"):
        e = MDLError(err, T.Atom(who))
        e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
        raise e
    return a.value


@subr("REST")
def s_rest(interp, args):
    o = args[0]
    n = _count_arg(args, 1, "REST", "SECOND-ARG-WRONG-TYPE")
    if isinstance(o, _STRUCT):
        # MDL 55 lets REST reach exactly the end and refuses to go past it
        # (OUT-OF-BOUNDS); clamping instead let walkers run off quietly (the
        # oracle's first run).
        # A circular LIST has every finite REST (ch7.8.1).
        if n < 0 or not _rest_in_bounds(o, n):
            raise MDLError(_E_RANGE, o)
        # §7.1.3: REST returns the structure (minus n elements) CHTYPEd to its
        # PRIMTYPE -- e.g. REST of a FORM is a LIST; <REST x 0> does only that.
        # Use the MDL-level PRIMTYPE (TYPEPRIM), not the Python storage class: a
        # TUPLE's PRIMTYPE is TUPLE (appendix-3), so REST of a TUPLE stays a TUPLE.
        from .spec_subrs import _primtype_of

        return _to_primtype(o.view(n), _primtype_of(interp, o.type_name))
    raise _argerr("FIRST-ARG-WRONG-TYPE", "REST")


def _rest_in_bounds(o, n):
    """REST may reach exactly the end (n == length), never past it.

    Steps AT MOST n nodes on a cons LIST instead of flattening the whole
    remaining spine: _flat here made every <REST x 1> of a walk O(rest of
    the list), the walk O(n^2) -- 97 seconds for a 20000-list (bench_mdl
    restwalk, 2026-08-29).  A circular spine never runs out of nodes, so
    every finite REST lands on it exactly as before (ch7.8.1)."""
    if n == 0:
        return True
    if isinstance(o, T._Seq) and hasattr(o, "_rest"):
        node = o
        for _ in range(n):
            if node._empty():
                return False
            node = node._rest()
        return True
    if hasattr(o, "_flat"):
        f = o._flat()
        if f is None:  # circular spine: every REST lands
            return True
        return n <= len(f)
    return n <= o.length()


# a PRIMTYPE LIST is singly-linked, so its RESTed-off elements are unreachable:
# BACK and TOP error on one (appendix 1, "a list cannot be BACKed or TOPped").
# A LIST has no back-pointer, so neither BACK nor TOP can reach its front.
# MDL 55 (2026-08-16) names the argument that is wrong for the operation:
# <TOP (1 2)> is FIRST-ARG-WRONG-TYPE TOP, while <BACK (1 2)> and
# <BACK (1 2) 1> are SECOND-ARG-WRONG-TYPE BACK -- the AMOUNT is what a LIST
# cannot supply.
def _no_back(who, err):
    e = MDLError(err, T.Atom(who))
    e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
    return e


@subr("TOP")
def s_top(interp, args):
    o = args[0]
    if isinstance(o, _STRUCT):
        if getattr(o, "primtype", None) == T.LIST_PT:
            raise _no_back("TOP", "FIRST-ARG-WRONG-TYPE")
        return o.top()
    raise _argerr("FIRST-ARG-WRONG-TYPE", "TOP")


@subr("BACK")
def s_back(interp, args):
    o = args[0]
    n = _count_arg(args, 1, "BACK", "SECOND-ARG-WRONG-TYPE")
    if isinstance(o, _STRUCT):
        if getattr(o, "primtype", None) == T.LIST_PT:
            raise _no_back("BACK", "SECOND-ARG-WRONG-TYPE")
        try:
            return o.back(n)
        except IndexError as e:
            raise MDLError(str(e), o)
    raise _argerr("SECOND-ARG-WRONG-TYPE", "BACK")


@subr("NTH")
def s_nth(interp, args):
    o = args[0]
    i = _index(args[1]) if len(args) > 1 else 1  # 7.1.2: fix defaults to 1
    if isinstance(o, T.String):
        if not (1 <= i <= len(o.value)):
            raise MDLError(_E_RANGE, o)
        return T.Character(o.value[i - 1])
    if isinstance(o, T._Seq):
        if not _in_range(o, i):
            raise MDLError(_E_RANGE, o)
        if interp._rmon:  # ch21.8.9 READ monitor
            from .interrupts import monitor_read

            monitor_read(interp, o, i)
        return o.nth(i)
    raise _argerr("FIRST-ARG-WRONG-TYPE", "NTH")


def _in_range(o, i):
    """Bounded index check: does element ``i`` exist?  A circular LIST has
    EVERY finite index (ch7.8.1 -- the manual's waltz reads out forever), so
    the check must not precompute a length that doesn't exist."""
    if i < 1:
        return False
    if hasattr(o, "_flat"):
        f = o._flat()
        return True if f is None else i <= len(f)  # None: circular spine
    return i <= o.length()


def _is_index(ind):
    return isinstance(ind, (T.Fix, T.Offset))


@subr("GET")
def s_get(interp, args):
    """<GET item indicator [exp]>: uses NTH if item is structured and indicator
    is a FIX/OFFSET, else reads an association via GETPROP (ch.13)."""
    o, ind = args[0], args[1]
    if not (isinstance(o, (T._Seq, T.String)) and _is_index(ind)):
        from .assoc import getprop

        return getprop(interp, o, ind, args[2] if len(args) > 2 else None)
    # an out-of-range index into a REAL structure is OUT-OF-BOUNDS in MDL 55,
    # not an association miss;
    # only a NON-structured first argument reads the association (above).
    i = _index(ind)
    if isinstance(o, T.String):
        if 1 <= i <= len(o.value):
            return T.Character(o.value[i - 1])
        raise MDLError(_E_RANGE, o)
    if _in_range(o, i):
        return o.nth(i)
    raise MDLError(_E_RANGE, o)


@subr("PUT")
def s_put(interp, args):
    """<PUT item indicator value>: index-sets if item is structured and
    indicator is a FIX/OFFSET, else associates via PUTPROP (ch.13).  Returns
    the item either way."""
    o, ind = args[0], args[1]
    if not (isinstance(o, (T._Seq, T.String)) and _is_index(ind)):
        from .assoc import putprop

        return putprop(interp, o, ind, args[2] if len(args) > 2 else None)
    i, val = _index(ind), args[2]
    if isinstance(o, T.String):
        # era PUT type-checks the store against the element type instead of
        # converting: a STRING slot holds a CHARACTER, and a FIX refuses
        # (primit.mcr310 SSTUF: GETYP/CAIE TCHRS -> WTYP3; MDL 55 oracle,
        # 2026-08-12).  <ASCII fix> is the sanctioned spelling.
        if not isinstance(val, T.Character):
            raise MDLError("THIRD-ARG-WRONG-TYPE", val)
        if getattr(o, "_atom_pname", False):
            # 15.7.3: SPNAME's STRING "shares storage with atom ... PUTting
            # into such a STRING will cause an error" (the 55:
            # ATTEMPT-TO-MUNG-ATOMS-PNAME "FOO2" PUT)
            e = MDLError("ATTEMPT-TO-MUNG-ATOMS-PNAME", o)
            e._era_args = [T.Atom("ATTEMPT-TO-MUNG-ATOMS-PNAME", "ERRORS"), o, T.Atom("PUT")]
            raise e
        o.set(i, val)  # in place: preserves shared views
        return o
    if not _in_range(o, i):
        raise MDLError(_E_RANGE, o)
    uniform_store_check(o, val)  # USTUF's UTYPE compare
    if isinstance(o, T.Template):  # ch6.6: element type/width check
        from .template import template_store_value

        val = template_store_value(interp, o, i, val)
    if interp._wmon:  # ch21.8.9 WRITE monitor
        from .interrupts import monitor_write

        monitor_write(interp, o, i, val)
    o.set(i, val)
    return o


@subr("PUTREST")
def s_putrest(interp, args):
    o, rest = args[0], args[1]
    if not isinstance(o, T._Seq):
        raise _argerr("FIRST-ARG-WRONG-TYPE", "PUTREST")
    if not isinstance(rest, T._Seq):
        raise _argerr("SECOND-ARG-WRONG-TYPE", "PUTREST")
    # primit.mcr310's PUTREST checks BOTH args: CAIE A,P2WORD / JRST WTYP1
    # for the first, then the same for the second -- a LIST's cdr must be a
    # LIST, and a VECTOR there is SECOND-ARG-WRONG-TYPE (MDL 55 oracle,
    # 2026-08-12).  We accepted it and built a list whose rest was a vector,
    # a structure the era cannot represent.
    if getattr(o, "primtype", None) == "LIST" and getattr(rest, "primtype", None) != "LIST":
        raise MDLError("SECOND-ARG-WRONG-TYPE", rest)
    o.putrest(rest)
    return o


def uniform_store_check(uv, val):
    """primit.mcr310 USTUF: a store into a uniform vector reads the UTYPE out
    of the dope word and refuses TYPES-DIFFER-IN-UNIFORM-VECTOR unless the
    stored value's type matches (GETYP/CAIE 0,(A) / JRST WRNGUT).  stbuil's
    own WRNGUT makes the same check at CONSTRUCTION."""
    if not isinstance(uv, T.Uvector):
        return
    cur = None
    if uv.length() > 0:
        cur = getattr(uv.nth(1), "type_name", None)
    else:
        cur = getattr(uv, "_utype", None)
    if cur and getattr(val, "type_name", None) != cur:
        raise MDLError("TYPES-DIFFER-IN-UNIFORM-VECTOR", val)


def uniform_build_check(items, utype=None):
    """The construction-side arm (stbuil.mcr003:1653): every element of a
    UVECTOR must share one TYPE -- <UVECTOR 1 A> refuses in MDL 55."""
    want = utype
    for el in items:
        tn = getattr(el, "type_name", None)
        if want is None:
            want = tn
        elif tn != want:
            raise MDLError("TYPES-DIFFER-IN-UNIFORM-VECTOR", el)


def _string_member(x, o):
    """MEMBER/MEMQ substring search when both args are PRIMTYPE STRING (ch8.2.2):
    the REST of ``o`` at the first occurrence of ``x``, else #FALSE."""
    pos = o.value.find(x.value)
    return o.view(pos) if pos >= 0 else T.False_()


def _bytes_member(x, o):
    """MEMBER/MEMQ sub-BYTES search when both args are PRIMTYPE BYTES (ch8.2.2):
    the REST of ``o`` at the first contiguous occurrence of ``x``, else #FALSE.
    Bytes elements are FIX, so ==? and =? compare identically (by value)."""
    xs = [e.value for e in x.items]
    ys = [e.value for e in o.items]
    if not xs:
        return o.view(0)
    for pos in range(len(ys) - len(xs) + 1):
        if ys[pos : pos + len(xs)] == xs:
            return o.view(pos)
    return T.False_()


@subr("MEMQ")
def s_memq(interp, args):
    x, o = args[0], args[1]
    if not isinstance(o, _STRUCT):  # ch7: 2nd arg must be STRUCTURED
        raise MDLError("SECOND-ARG-WRONG-TYPE", o)
    if isinstance(x, T.String) and isinstance(o, T.String):
        return _string_member(x, o)
    if isinstance(x, T.Bytes) and isinstance(o, T.Bytes):
        return _bytes_member(x, o)
    # walk incrementally: on a circular LIST (ch7.8) a PRESENT element is
    # still found and returned; only an absent one searches forever, as
    # real MDL does
    if hasattr(o, "_rest"):
        node, idx = o, 0
        while not node._empty():
            if eq_exact(x, node.store[node.offset]):
                return o.view(idx)
            node, idx = node._rest(), idx + 1
        return T.False_()
    for idx in range(o.length()):
        if eq_exact(x, o.nth(idx + 1)):
            return o.view(idx)
    return T.False_()


@subr("MEMBER")
def s_member(interp, args):
    x, o = args[0], args[1]
    if not isinstance(o, _STRUCT):  # ch7: 2nd arg must be STRUCTURED
        raise MDLError("SECOND-ARG-WRONG-TYPE", o)
    # PRIMTYPE STRING (or BYTES) args do a SUBSTRING search (ch8.2.2), e.g.
    # <MEMBER "PART" "SUM OF PARTS"> => "PARTS" -- the REST at the match.
    if isinstance(x, T.String) and isinstance(o, T.String):
        return _string_member(x, o)
    if isinstance(x, T.Bytes) and isinstance(o, T.Bytes):
        return _bytes_member(x, o)
    if hasattr(o, "_rest"):  # see MEMQ: circular-safe walk
        node, idx = o, 0
        while not node._empty():
            if x == node.store[node.offset]:
                return o.view(idx)
            node, idx = node._rest(), idx + 1
        return T.False_()
    for idx in range(o.length()):
        if x == o.nth(idx + 1):
            return o.view(idx)
    return T.False_()


@subr("SUBSTRUC")
def s_substruc(interp, args):
    """<SUBSTRUC src [rest [amount [dest]]]> — copy a slice of src.

    With a 4th arg, copy the slice *into* dest (in place, preserving dest's
    backing) and return dest; otherwise return a fresh structure.  The in-place
    form is what LEX uses to fill its fixed-size word buffers.
    """
    o = args[0]
    rest = _count_arg(args, 1, "SUBSTRUC", "ARG-WRONG-TYPE", 0)
    amount = _count_arg(args, 2, "SUBSTRUC", "ARG-WRONG-TYPE", _len(o) - rest)
    dest = args[3] if len(args) > 3 else None
    # The slice must lie within the source: MDL 55 wants rest + amount <=
    # <LENGTH src> and signals OUT-OF-BOUNDS otherwise, where a Python slice
    # would just come back short.  Reaching exactly the end is legal both
    # ways round -- <SUBSTRUC "AB" 0 2> and <SUBSTRUC "AB" 2 0> are "AB" and
    # "" -- and only going past it is the error.  Same missing check as REST
    # and GET had.
    if rest < 0 or amount < 0 or rest + amount > _len(o):
        raise MDLError(_E_RANGE, o)
    # the destination must be the SAME PRIMTYPE as the source: MDL 55 refuses
    # <SUBSTRUC "AB" 0 2 [1 2]> with ARG-WRONG-TYPE (oracle, 2026-08-12) --
    # the copy is a word/byte BLT, so a string cannot land in a vector.
    if dest is not None and getattr(dest, "primtype", None) != getattr(o, "primtype", None):
        raise MDLError("ARG-WRONG-TYPE", dest)
    if isinstance(o, T.String):
        chunk = o.value[rest : rest + amount]
        if dest is not None and isinstance(dest, T.String):
            for i, ch in enumerate(chunk):
                dest.set(i + 1, ch)
            return dest
        return T.String(chunk)
    chunk = o.items[rest : rest + amount]
    if dest is not None and isinstance(dest, T._Seq):
        for i, v in enumerate(chunk):
            dest.set(i + 1, v)
        return dest
    if getattr(o, "type_name", None) == "TUPLE":
        return T.Vector(list(chunk))  # 7.6.4: a TUPLE's copy is a VECTOR (the 55)
    return _same(o, chunk)


# --- constructors ----------------------------------------------------------


@subr("LIST")
def s_list(interp, args):
    return T.List(list(args))


@subr("VECTOR")
def s_vector(interp, args):
    return T.Vector(list(args))


@subr("UVECTOR")
def s_uvector(interp, args):
    # stbuil.mcr003's IMFUNCTION EUVECTOR takes the first argument's type in
    # C and loops EUVLP: GETYP 0,(D) / CAIE 0,(C) / JRST WRNGUT -- so a mixed
    # UVECTOR refuses at CONSTRUCTION, not just on store.  (Armed once
    # Object.chtype stopped retyping shared scalars IN PLACE, which had been
    # turning the ,MUDDLE global into a WORD under the GLUE/PDUMP pipeline and
    # made this check fire on era-correct code.)
    uniform_build_check(list(args))
    return T.Uvector(list(args))


@subr("FORM")
def s_form(interp, args):
    return T.Form(list(args))


@subr("STRING")
def s_string(interp, args):
    out = []
    for a in args:
        if isinstance(a, T.String):
            out.append(a.value)
        elif isinstance(a, T.Character):
            out.append(a.ch)
        else:
            # the 55: ARG-WRONG-TYPE STRING -- no position, like the other
            # variadic constructors (2026-08-16)
            raise MDLError("ARG-WRONG-TYPE", a)
    return T.String("".join(out))


def _ielems(interp, args, who="ILIST"):
    """N elements: if the init is a FORM/applicable it is evaluated once *per
    element* (MDL idiom <IVECTOR 10 '<...>> -> 10 distinct objects); otherwise
    the single init value is reused.

    The count is CHECKED: MDL 55 (2026-08-16) answers ARG-WRONG-TYPE ILIST /
    IVECTOR / IUVECTOR / ISTRING to a non-FIX, where pymdl used to die of a
    Python TypeError."""
    n = _count_arg(args, 0, who, "ARG-WRONG-TYPE", 0)
    if n < 0:
        # stbuil.mcr003's BADNUM (:1657): a negative count is its own error
        raise MDLError("NEGATIVE-ARGUMENT", args[0])
    if len(args) < 2:
        # 7.5.4: with no expression, fill with TYPE LOSE placeholders (PRIMTYPE
        # WORD) -- a value that can be passed around and TYPE-checked but is an
        # illegal argument otherwise -- not FIX 0.
        return [T.Fix(0).chtype("LOSE") for _ in range(n)]
    init = args[1]
    if isinstance(init, T.Form) or T.is_applicable(init):
        from .. import eval as _ev

        return [_ev.evaluate(interp, init) for _ in range(n)]
    return [init] * n


@subr("ILIST")
def s_ilist(interp, args):
    return T.List(_ielems(interp, args, "ILIST"))


@subr("IVECTOR")
def s_ivector(interp, args):
    return T.Vector(_ielems(interp, args, "IVECTOR"))


@subr("IUVECTOR")
def s_iuvector(interp, args):
    return T.Uvector(_ielems(interp, args, "IUVECTOR"))


@subr("ISTORAGE")
def s_istorage(interp, args):
    """<ISTORAGE n [init]> -- a STORAGE: "really a frozen UVECTOR" of its own
    PRIMTYPE, "always pointed to by something internal to MDL and thus never
    garbage-collectible" (ch22.2.2).  The interpreter keeps a strong reference
    so it truly cannot be collected."""
    st = T.Uvector(_ielems(interp, args, "ISTORAGE"))
    st.type_name = "STORAGE"
    st.primtype = "STORAGE"
    interp.__dict__.setdefault("_storages", []).append(st)
    return st


@subr("ITUPLE")
def s_ituple(interp, args):
    """The era's is a DUMMY sharing TUPLE's NOT-IN-ARG-LIST error
    (eval.mcr111:1294's MFUNCTIO ITUPLE / JRST TUPLE).  The implicit-tuple
    construction happens in the binder (eval._eval_param_init) when the call
    is the whole OPTIONAL/AUX initialiser (ch9.2.2)."""
    raise MDLError("NOT-IN-ARG-LIST", T.Atom("ITUPLE"))


@subr("IFORM")
def s_iform(interp, args):
    """<IFORM n [init]> — an implicit FORM of n elements, analogous to ILIST
    (the init is EVAL'd once per element if applicable) (ch7.5.5)."""
    return T.Form(_ielems(interp, args, "IFORM"))


@subr("ISTRING")
def s_istring(interp, args):
    n = _count_arg(args, 0, "ISTRING", "ARG-WRONG-TYPE", 0)
    if n < 0:
        raise MDLError("NEGATIVE-ARGUMENT", args[0])
    # 7.5.4: with no expression, a STRING of ^@ (NUL) characters, not spaces;
    # a fill that is not a CHARACTER is SECOND-ARG-WRONG-TYPE (the 55)
    if len(args) > 1:
        if not isinstance(args[1], T.Character):
            raise MDLError("SECOND-ARG-WRONG-TYPE", args[1])
        ch = args[1].ch
    else:
        ch = "\x00"
    return T.String(ch * n)


@subr("GROW")
def s_grow(interp, args):
    """<GROW vu end beg> — add END elements at the end and BEG at the beginning of
    a PRIMTYPE VECTOR/UVECTOR vu (a negative count removes from that end), in
    place; return the whole (TOPped) result.  vu itself keeps referring to its
    original elements, now embedded in the grown storage (ch7.6.3.1)."""
    if len(args) < 3:
        e = MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom("GROW"))
        e._era_args = [T.Atom("TOO-FEW-ARGUMENTS-SUPPLIED", "ERRORS"), T.Atom("GROW")]
        raise e
    vu = args[0]
    # the 55 checks the amounts: <GROW (1 2) "A" 0> is SECOND-ARG-WRONG-TYPE
    # GROW (2026-08-16), where pymdl treated a non-FIX as 0 and grew nothing
    end = _count_arg(args, 1, "GROW", "SECOND-ARG-WRONG-TYPE", 0)
    # ... and the THIRD by its own name: <GROW [1] 1 "A"> is
    # THIRD-ARG-WRONG-TYPE GROW on the 55 (2026-08-16), where <GROW (1 2)
    # "A" 0> is SECOND -- the atom follows the POSITION, not the SUBR
    beg = _count_arg(args, 2, "GROW", "THIRD-ARG-WRONG-TYPE", 0)
    if not isinstance(vu, T._Seq) or isinstance(vu, (T.String,)):
        raise MDLError("GROW needs a VECTOR or UVECTOR", vu)
    T.check_not_pure(vu.store)  # a PURIFYed structure is read-only
    # 7.6.3.1: a count to ADD is rounded UP to a multiple of 32 (PRIMTYPE VECTOR)
    # or 64 (PRIMTYPE UVECTOR) -- 1 produces 32/64, -1 (removal) produces 0 added.
    x = 64 if vu.primtype == T.UVECTOR_PT else 32
    roundup = lambda n: ((n + x - 1) // x) * x
    elems = list(vu.items)
    # a negative count is "increased to a multiple of X" like any other, so
    # -1 removes nothing (the 55: <GROW [1 2 3] -1 0> is [1 2 3]) and only
    # a whole -X removes X.
    #
    # RE-MEASURED ON THE GENUINE 55 (ts.mud55 under apsim with its AGC file
    # served, 2026-08-29): every DEFINED case agrees -- grow-by-2 answers
    # length 33 (65 for a UVECTOR), the fill is #LOSE *000000000000* (FIX 0
    # for UVECTORs), begin-growth rounds the same way, -64 from exactly 64
    # empties, -64 from 96 leaves 32.  REMOVING MORE THAN THE LENGTH IS
    # UNDEFINED THERE: no error is signalled -- the shrink walks the dope
    # vector into adjacent heap and the "result" prints as debris ([TUPLE]
    # on one heap layout, [FLOAT] on another).  pymdl answers the empty
    # vector instead: a documented definedization of behaviour no working
    # era program can have relied on, same doctrine as the FP unnormalized
    # domain.
    beg, end = roundup(beg), roundup(end)
    if beg < 0:  # remove from the beginning
        elems = elems[min(-beg, len(elems)) :]
        beg = 0
    if end < 0:  # remove from the end
        elems = elems[: max(0, len(elems) + end)]
        end = 0
    # (7.6.3.1 says GROW always forces a GC; pymdl has no relocating collector,
    # so there is nothing to force -- the rounding above is the observable part.)
    # 7.6.3.1: "The elements added will be LOSEs if vu is of PRIMTYPE
    # VECTOR, and 'empty' whatever-they-are's if of PRIMTYPE UVECTOR" --
    # an "empty" PRIMTYPE WORD contains zero, so uvector fill stays FIX 0.
    if vu.primtype == T.UVECTOR_PT:
        fill = lambda k: [T.Fix(0) for _ in range(k)]
    else:
        fill = lambda k: [T.Fix(0).chtype("LOSE") for _ in range(k)]
    vu.store = fill(beg) + elems + fill(end)
    vu.offset = beg  # vu still spans its original elements
    vu._end = beg + len(elems)  # ...excluding any appended END fill
    top = vu.top()  # the whole grown object (no _end cap)
    top._end = None
    return top
