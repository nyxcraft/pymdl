"""The MDL type system (Phase 1 subset).

Every MDL value is a triple (TYPE, PRIMTYPE, value).  We model that as a small
class hierarchy: each object carries a ``type_name`` (the MDL TYPE, e.g. ROOM,
FORM, FIX) and exposes a ``primtype`` (the storage class the type is built on).
``CHTYPE`` changes ``type_name`` while keeping the same underlying storage.

Phase 1 only needs enough to round-trip the *standard* MDL surface syntax through
reader and printer; the evaluator (Phase 2) builds on these same objects.
"""

from __future__ import annotations

from typing import List as _PyList

# ---------------------------------------------------------------------------
# PRIMTYPE names (the storage classes).  Kept as bare strings for simplicity.
# ---------------------------------------------------------------------------
WORD = "WORD"
FIX_PT = "WORD"  # FIX/CHARACTER are PRIMTYPE WORD
FLOAT_PT = "WORD"  # FLOAT is also PRIMTYPE WORD in MDL
LIST_PT = "LIST"
VECTOR_PT = "VECTOR"
UVECTOR_PT = "UVECTOR"
BYTES_PT = "BYTES"  # a byte-string is its own PRIMTYPE (appendix 3)
STRING_PT = "STRING"
ATOM_PT = "ATOM"
TEMPLATE_PT = "TEMPLATE"  # PRIMTYPE TEMPLATE (env-manual ch6.6)


class Object:
    """Base class for every MDL object."""

    #: the MDL TYPE name; subclasses set a default, CHTYPE may override
    type_name: str = "OBJECT"
    #: the PRIMTYPE this object is stored as
    primtype: str = WORD

    def chtype(self, new_type: str) -> "Object":
        """A new object with this TYPE changed (6.3.4: "returns a NEW object
        that has TYPE type and the same data part").

        For a STRUCTURE the data part is its storage, and sharing it is the
        documented point -- those types override this to share (see
        ``_Seq.view`` / ``_share_as``).  For an UNSTRUCTURED object the data
        part is one word BY VALUE, so retyping in place is not sharing, it is
        aliasing: it changed the TYPE of every other holder of the same
        object.  That is a real defect -- it retyped the ``,MUDDLE`` global to
        WORD under the GLUE/PDUMP pipeline, which is what blocked arming the
        era's UVECTOR construction check.  Copy instead.

        Permissive about PRIMTYPE compatibility, as before: the DECL/type
        machinery enforces that.
        """
        if isinstance(self, (_Seq, String, Bytes, Atom)):
            # structures (and ATOMs, whose identity IS the object) keep the
            # in-place behaviour every caller here already relies on; callers
            # that want a distinct structure make the view/share first
            # (subrs.type_ops._share_data_part) and retype that.
            self.type_name = new_type
            return self
        import copy as _copy

        new = _copy.copy(self)
        new.type_name = new_type
        if getattr(self, "word", None) is not None and getattr(new, "word", None) is None:
            # "the same data part": a SUBR's data part is its routine's
            # address word (appendix 1, populate_subr_addresses), and
            # Subr.__reduce__ rebuilds copies from (name, fn) alone, so the
            # word must ride explicitly.  The era assembler depends on it:
            # CODING CHTYPEs ,PRINTSTRING before reading the word, and the
            # retyped copy arriving wordless is how July 1977's TELL still
            # failed to assemble after the words were populated
            # (zork-player, 2026-08-29).
            new.word = self.word
        return new


# --- PDP-10 36-bit floating point <-> Python double ------------------------
# MDL FLOATs are Python doubles here, but CHTYPE between FLOAT and FIX (both
# PRIMTYPE WORD) must reinterpret the 36-bit machine word, not just relabel.  A
# PDP-10 float word is: sign (bit 0), excess-128 exponent (bits 1-8), 27-bit
# normalized fraction in [0.5,1) (bits 9-35); negatives are the two's complement
# of the whole word.  (Zork's BIGFIX = </ <CHTYPE <MIN> FIX> 2>, where <MIN>'s
# greatest FLOAT is the word 0377777777777, reinterprets to the FIX 2^35-1.)
_W36 = (1 << 36) - 1


def float_to_word(v: float) -> int:
    """Encode a Python double as a PDP-10 36-bit float word (unsigned int)."""
    import math

    if v == 0.0:
        return 0
    neg = v < 0.0
    m, e = math.frexp(abs(v))  # abs(v) = m * 2^e, m in [0.5, 1)
    frac = int(round(m * (1 << 27)))
    if frac == (1 << 27):  # rounding carried into the exponent
        frac >>= 1
        e += 1
    w = (((e + 128) & 0xFF) << 27) | (frac & ((1 << 27) - 1))
    return (-w) & _W36 if neg else w


def word_to_float(w: int) -> float:
    """Decode a PDP-10 36-bit float word (unsigned int) to a Python double."""
    import math

    w &= _W36
    if w == 0:
        return 0.0
    neg = bool(w & (1 << 35))  # sign bit (bit 0 == the 2^35 place)
    if neg:
        w = (-w) & _W36  # two's complement to the magnitude word
    exp = (w >> 27) & 0xFF
    frac = w & ((1 << 27) - 1)
    val = math.ldexp(frac / (1 << 27), exp - 128)
    return -val if neg else val


# --- PRIMTYPE WORD scalars -------------------------------------------------


class Fix(Object):
    """A 36-bit integer (overflow semantics handled in Phase 2 arithmetic)."""

    type_name = "FIX"
    primtype = WORD

    def __init__(self, value: int):
        self.value = int(value)

    def __eq__(self, other):
        return (
            isinstance(other, Fix)
            and other.value == self.value
            and other.type_name == self.type_name
        )

    def __hash__(self):
        return hash((self.type_name, self.value))


class Float(Object):
    type_name = "FLOAT"
    primtype = WORD

    def __init__(self, value: float):
        self.value = float(value)

    def __eq__(self, other):
        return isinstance(other, Float) and other.value == self.value

    def __hash__(self):
        return hash((self.type_name, self.value))


class Character(Object):
    """A single character; PRIMTYPE WORD, read/printed as ``!\\c``."""

    type_name = "CHARACTER"
    primtype = WORD

    def __init__(self, ch: str):
        assert len(ch) == 1
        self.ch = ch

    def __eq__(self, other):
        return isinstance(other, Character) and other.ch == self.ch

    def __hash__(self):
        return hash((self.type_name, self.ch))


# --- PRIMTYPE STRING -------------------------------------------------------


class String(Object):
    """A string, backed by a shared character list + offset (like _Seq) so that
    REST/BACK/TOP return views sharing storage -- the parser's input-buffer
    protocol (READSTRING fills a buffer; LEX walks it with REST/BACK) needs this.
    """

    type_name = "STRING"
    primtype = STRING_PT

    def __init__(self, value: str = ""):
        self.store: list = list(value)
        self.offset: int = 0

    @property
    def value(self) -> str:
        return "".join(self.store[self.offset :])

    @value.setter
    def value(self, s: str) -> None:
        self.store = list(s)
        self.offset = 0

    # the same view interface as _Seq, so structure SUBRs work on STRINGs
    def length(self) -> int:
        return len(self.store) - self.offset

    def nth(self, i: int) -> "Character":
        return Character(self.store[self.offset + i - 1])

    def set(self, i: int, ch) -> None:
        check_not_pure(self.store)
        if isinstance(ch, Character):
            v = ch.ch
        elif isinstance(ch, Fix):
            v = chr(ch.value & 0x7F)  # a FIX is a character code
        else:
            v = ch
        self.store[self.offset + i - 1] = v
        h = _Seq._mut_hook
        if h is not None:
            h(self.store)

    def view(self, n: int) -> "String":
        v = object.__new__(String)
        v.store = self.store
        v.offset = self.offset + n
        return v

    def top(self) -> "String":
        v = object.__new__(String)
        v.store = self.store
        v.offset = 0
        return v

    def back(self, n: int) -> "String":
        if n > self.offset:
            raise IndexError("BACK past the top of the structure")
        v = object.__new__(String)
        v.store = self.store
        v.offset = self.offset - n
        return v

    def __eq__(self, other):
        return (
            isinstance(other, String)
            and other.value == self.value
            and other.type_name == self.type_name
        )

    def __hash__(self):
        return hash((self.type_name, self.value))


# --- PRIMTYPE ATOM ---------------------------------------------------------


class Atom(Object):
    """An identifier.  ``oblist`` is the optional ``!-OBLIST`` trailer name.

    Phase 1 keeps atoms as plain (name, trailer) pairs; real interning into
    OBLISTs arrives with the evaluator/oblist module (Phase 2).
    """

    type_name = "ATOM"
    primtype = ATOM_PT

    def __init__(self, name: str, oblist: str | None = None):
        self.name = name
        self.oblist = oblist  # trailer text after '!-', or None

    def __eq__(self, other):
        # an uninterned ATOM (<ATOM ...>) is distinct from every other ATOM,
        # even a same-PNAME one -- so it compares by identity (ch15.7.4).
        if getattr(self, "uninterned", False) or getattr(other, "uninterned", False):
            return self is other
        return isinstance(other, Atom) and other.name == self.name and other.oblist == self.oblist

    def __hash__(self):
        if getattr(self, "uninterned", False):
            return id(self)
        return hash((self.type_name, self.name, self.oblist))


# --- PRIMTYPE LIST family --------------------------------------------------

# --- pure storage (ch22.9.2 PURIFY) -----------------------------------------
# PURIFY marks an object's backing store pure: any write through it faults with
# the appendix-4 error, and the registry keeps a strong reference so pure objects
# are "ignored by the garbage collector" (never reclaimed).  Keyed by store
# identity so every view (REST/TOP/CHTYPE) of the same storage is guarded.
_PURE_STORES: dict = {}  # PURE? truth: stores PURIFYed this session
_LOCKED_STORES: dict = {}  # write-faulting: mapped-in pure pages, pnames


def check_not_pure(store):
    if id(store) in _LOCKED_STORES:
        from .env import MDLError

        raise MDLError("ATTEMPT-TO-MUNG-PURE-STRUCTURE")


class _Seq(Object):
    """Common storage for the sequence types.

    Backed by a shared list + an offset, so ``REST`` returns a *view* that
    aliases the same storage: a ``PUT`` through a REST view is visible in the
    original (MDL's structure-sharing semantics).  ``TOP``/``BACK`` move the
    offset back toward the start.
    """

    def __init__(self, items: _PyList[Object] | None = None):
        self.store: _PyList[Object] = list(items) if items else []
        self.offset: int = 0

    # -- live view of the elements (reads); slicing it copies, which is fine --
    # An optional ``_end`` caps the structure short of its storage end, so a
    # structure can be shorter than its backing store -- needed by GROW (ch7),
    # which appends to the storage past the original structure's extent.  Default
    # (absent) means "runs to the end of the store".
    @property
    def items(self) -> _PyList[Object]:
        return self.store[self.offset : getattr(self, "_end", None)]

    def length(self) -> int:
        end = getattr(self, "_end", None)
        return (len(self.store) if end is None else end) - self.offset

    def nth(self, i: int) -> Object:  # 1-based
        return self.store[self.offset + i - 1]

    # In-place mutation hook (set by the PDP-10 bridge): the persistent
    # machine's boundary refresh re-renders only structures whose backing
    # store changed since it last looked, and .set/.putrest are the only
    # slot-replacement funnels for the sequence types it sweeps.
    _mut_hook = None

    def set(self, i: int, val: Object) -> None:
        check_not_pure(self.store)
        self.store[self.offset + i - 1] = val
        h = _Seq._mut_hook
        if h is not None:
            h(self.store)

    def view(self, n: int) -> "_Seq":
        """A REST-by-n view sharing this structure's storage.  A capped
        structure (``_end``: GROW extents, stack TUPLEs) keeps its cap --
        without it a REST view of a stack TUPLE ran off into the shared
        tuple stack and read its neighbors' words."""
        v = object.__new__(type(self))
        v.store = self.store
        v.offset = self.offset + n
        v.type_name = self.type_name
        for cap in ("_end", "_start"):
            c = getattr(self, cap, None)
            if c is not None:
                setattr(v, cap, c)
        return v

    def top(self) -> "_Seq":
        v = object.__new__(type(self))
        v.store = self.store
        v.offset = getattr(self, "_start", 0)  # a stack TUPLE's own base
        v.type_name = self.type_name
        for cap in ("_end", "_start"):
            c = getattr(self, cap, None)
            if c is not None:
                setattr(v, cap, c)
        return v

    def back(self, n: int) -> "_Seq":
        if self.offset - n < getattr(self, "_start", 0):
            raise IndexError("BACK past the top of the structure")
        v = object.__new__(type(self))
        v.store = self.store
        v.offset = self.offset - n
        for cap in ("_end", "_start"):
            c = getattr(self, cap, None)
            if c is not None:
                setattr(v, cap, c)
        v.type_name = self.type_name
        return v

    def putrest(self, rest: "_Seq") -> None:
        """Splice ``rest`` on as this cell's tail (MDL cons semantics): copy its
        elements in after this one, and re-point ``rest`` to share this backing
        store at the new position.  That way a spine built incrementally with
        ``<PUTREST .L <SET L (x)>>`` actually links up -- a later PUTREST through
        the shared tail is visible from the head (e.g. NEWSTRUC building a DECL)."""
        check_not_pure(self.store)
        items = list(rest.items)
        self.store[self.offset + 1 :] = items
        if isinstance(rest, _Seq):
            rest.store = self.store
            rest.offset = self.offset + 1
        h = _Seq._mut_hook
        if h is not None:
            h(self.store)

    def __eq__(self, other):
        return (
            type(self) is type(other)
            and self.type_name == other.type_name
            and self.items == other.items
        )

    def __hash__(self):
        return hash((self.type_name, tuple(self.items)))


_CYCLE_CAP = 1 << 20  # bound for INTERNAL spine sweeps (SUBSTITUTE's heap
# scan, GC-DUMP): pymdl machinery that must terminate.
# User-level ch7.8 traversals (LENGTH/NTH/PRINT) run
# forever on circular structures, as real MDL does.
_CONS_GEN = [0]  # bumped only by a *relink* PUTREST (head/middle splice);
# a tail append uses a per-node ._tailgen instead, so
# appending one list doesn't invalidate every other's cache


# Every spine traversal -- a walk, a flatten, a bounded step -- passes
# through _ConsList._rest, so this counter measures TOTAL NODE VISITS
# deterministically.  tests/test_scaling_guards.py asserts the canonical
# idioms (REST walk, MAPF, PUTREST tail-build, MEMQ) stay O(n) in visits:
# the flatten-in-a-walk bug class (LENGTH?, EMPTY?, REST bounds, nth --
# four serial instances before the gate existed) now fails a TEST instead
# of costing 97 wall-clock seconds to rediscover.
_NODE_VISITS = [0]


class _ConsList(_Seq):
    """PRIMTYPE LIST with cons-cell semantics over the array backing.

    A LIST is a chain of cons nodes.  A node's car is ``store[offset]``; its cdr
    (REST 1) is a STABLE object -- an explicit ``_cdr`` set by PUTREST, else a
    *memoized* view at ``offset+1``.  All access walks these node references rather
    than recomputed offsets, so PUTREST is O(1) (just relink the cdr) and a tail
    pointer stays valid even when the spine is spliced elsewhere -- true cons
    semantics (ch7.6.1, 7.8), unlike mutating a shared array.  LISTs not touched by
    PUTREST keep ``_cdr`` unset and behave exactly like the old array view.
    """

    def _empty(self) -> bool:
        return self.offset >= len(self.store) and "_cdr" not in self.__dict__

    def _rest(self) -> "_ConsList":
        _NODE_VISITS[0] += 1  # the complexity gate's chokepoint (see below)
        if "_cdr" in self.__dict__:
            return self._cdr
        m = self.__dict__.get("_cdrmemo")
        if m is None:
            base = self.__dict__.get("_base")
            if base is not None:
                # a CHTYPEd header (see _share_as): its cdr IS the base cell's
                # cdr, shared the same way, so a PUTREST further down the chain
                # is seen through either header
                m = base._rest()._share_as(self.type_name)
            else:
                m = object.__new__(type(self))
                m.store = self.store
                m.offset = self.offset + 1
                m.type_name = self.type_name
            self._cdrmemo = m
        return m

    def _nodes(self):
        # Walk the spine, yielding each cons node.  A self-referencing LIST
        # makes this yield forever -- exactly real MDL (ch7.8); bounded
        # consumers (LENGTH?, a finite NTH/REST) stop themselves.
        node = self
        while not node._empty():
            yield node
            node = node._rest()

    def _spin(self):
        """ch7.8: traversal of a self-referencing structure "begins and never
        terminates".  Run as real MDL runs -- forever, at constant memory --
        until the user aborts (era ^S; here the host's interrupt)."""
        node = self
        while True:
            node = node._rest() if not node._empty() else self

    def _flat(self) -> "_PyList[_ConsList] | None":
        """The cons nodes from here to the end, cached until this spine changes
        -- or None when the spine is circular (Floyd's tortoise/hare): a
        self-referencing LIST has no finite flat form.

        Caching makes LENGTH/NTH/items O(1) amortized.  Validity is checked
        *locally* so an unrelated list's PUTREST can't dump this cache: the cache
        holds iff (1) no relink-PUTREST happened anywhere (the global ``_CONS_GEN``)
        and (2) this spine's tail node wasn't appended to (its per-node ``_tailgen``).
        ``set`` changes a car *value*, read live from the node, so needs no
        invalidation."""
        gen = _CONS_GEN[0]
        c = self.__dict__.get("_flatcache")
        if c is not None:
            f, fgen, ftail, ftgen, _ = c
            if fgen == gen and (ftail is None or ftail.__dict__.get("_tailgen", 0) == ftgen):
                return f
        f = []
        slow = hare = self
        while not slow._empty():
            f.append(slow)
            slow = slow._rest()
            if not hare._empty():
                hare = hare._rest()
            if not hare._empty():
                hare = hare._rest()
            if hare is slow and not slow._empty():
                return None  # spine cycle
        tail = f[-1] if f else None
        ftgen = tail.__dict__.get("_tailgen", 0) if tail is not None else 0
        # Contiguous spine (no PUTREST relink): every node is a consecutive slot in
        # this same store.  Then `items` can be a live store slice instead of a
        # per-node rebuild -- still PUT-safe, since the slice reads current values.
        store, off = self.store, self.offset
        contig = all(n.store is store and n.offset == off + k for k, n in enumerate(f))
        self._flatcache = (f, gen, tail, ftgen, contig)
        return f

    @property
    def items(self) -> _PyList[Object]:
        # The cache-hit test is INLINED from _flat rather than delegated.  This
        # is the hottest property in the interpreter -- eval._eval_form alone
        # reaches it 1.09M times in one SAVE-STATE compile, 75% of all uses --
        # and delegating cost a Python call plus a SECOND __dict__ lookup for
        # the contiguity flag on every hit.  The miss path still goes through
        # _flat, so the walk, the cycle test and the cache write live in one
        # place; only the hit is duplicated, and it must stay in step with the
        # test at the top of _flat.
        c = self.__dict__.get("_flatcache")
        if c is not None:
            f, fgen, ftail, ftgen, contig = c
            if fgen == _CONS_GEN[0] and (
                ftail is None or ftail.__dict__.get("_tailgen", 0) == ftgen
            ):
                if contig:  # contiguous: fast live slice
                    return self.store[self.offset : self.offset + len(f)]
                return [n.store[n.offset] for n in f]
        f = self._flat()
        if f is None:
            self._spin()  # circular: never terminates
        if self.__dict__["_flatcache"][4]:  # contiguous: fast live slice
            return self.store[self.offset : self.offset + len(f)]
        return [n.store[n.offset] for n in f]

    def length(self) -> int:
        f = self._flat()
        if f is None:
            self._spin()  # circular: never terminates
        return len(f)

    def nth(self, i: int) -> Object:
        # Use a VALID cache when one exists; otherwise step -- never build
        # the flat form for a small index.  MAPF advances by fresh view(1)s
        # and read each element with nth(1): the _flat here made every step
        # O(rest of the spine) and the map O(n^2) -- 63 seconds over a
        # 16000-list (scaling_probe mapf-big, 2026-08-29).  Deep repeated
        # indexing on a STABLE node still amortizes through _flat below.
        gen = _CONS_GEN[0]
        c = self.__dict__.get("_flatcache")
        if c is not None:
            f, fgen, ftail, ftgen, _ = c
            if fgen == gen and (ftail is None or ftail.__dict__.get("_tailgen", 0) == ftgen):
                node = f[i - 1]
                return node.store[node.offset]
        if i <= 8:
            node = self
            for _ in range(i - 1):
                node = node._rest()
            return node.store[node.offset]
        f = self._flat()
        if f is None:
            # a circular LIST still has every finite index: walk to it (the
            # manual's (3 1 2 3 1 2 3 ... reads out forever, ch7.8.1)
            node = self
            for _ in range(i - 1):
                node = node._rest()
            return node.store[node.offset]
        node = f[i - 1]
        return node.store[node.offset]

    def set(self, i: int, val: Object) -> None:
        node = self
        for _ in range(i - 1):
            node = node._rest()
        check_not_pure(node.store)
        node.store[node.offset] = val

    def view(self, n: int) -> "_ConsList":
        node = self
        for _ in range(n):
            node = node._rest()
        return node

    def putrest(self, rest: "_Seq") -> None:
        # <PUTREST head tail>: head's cdr becomes tail (CHTYPEd to LIST), O(1).
        check_not_pure(self.store)
        if isinstance(rest, _Seq) and not isinstance(rest, _ConsList):
            c = object.__new__(List)
            c.store, c.offset, c.type_name = rest.store, rest.offset, "LIST"
            rest = c
        # An *append* -- this node's current cdr is empty -- can only lengthen lists
        # that END here, so bump just this node's tail-generation; every disjoint
        # list's flat cache stays valid (this is the common <PUTREST .LAST (.NEW)>
        # tail-build idiom).  A *relink* of a non-empty cdr can change an interior
        # node of any list sharing this node, so fall back to the global counter.
        append = (not self._empty()) and self._rest()._empty()
        self._cdr = rest
        self._cdrmemo = rest
        # A CHTYPEd header is a second object for the SAME cons cell (see
        # _share_as), and a node keeps its cdr on itself -- so the write has to
        # reach every header of this cell or one of them keeps the stale tail.
        twins = self.__dict__.get("_twins", ())
        for twin in twins:
            if twin is not self:
                twin._cdr = rest
                twin._cdrmemo = rest
                twin.__dict__.pop("_flatcache", None)
        if append:
            self._tailgen = self.__dict__.get("_tailgen", 0) + 1
            # the twins END here too, so every list whose flat cache ends on one
            # of them has to see the append
            for twin in twins:
                if twin is not self:
                    twin._tailgen = twin.__dict__.get("_tailgen", 0) + 1
        else:
            _CONS_GEN[0] += 1  # relink: invalidate all _flat caches

    def _share_as(self, new_type: str) -> "_ConsList":
        """CHTYPE (6.3.4): "a new object that has TYPE type and the same DATA
        PART".  The data part is shared, not copied -- a PUTREST through the
        result is visible through the original, which is what MDLLIB's EXP-MAC
        relies on: it PUTRESTs through <CHTYPE <REST .ELE ...> LIST> to hang the
        remaining code off a SPLICE's last cell, then splices .ELE itself into
        the list.  Copy instead and every instruction after that splice is lost.

        A cons node carries its cdr on the node object, so the two headers are
        registered as twins and putrest keeps them in step."""
        new = object.__new__(type(self))
        new.store, new.offset, new.type_name = self.store, self.offset, new_type
        new._base = self
        if "_cdr" in self.__dict__:
            new._cdr = self._cdr
        if "_end" in self.__dict__:
            new._end = self._end
        twins = self.__dict__.get("_twins")
        if twins is None:
            twins = self._twins = [self]
        twins.append(new)
        new._twins = twins
        return new


class List(_ConsList):
    """( ... ) — PRIMTYPE LIST."""

    type_name = "LIST"
    primtype = LIST_PT


class Form(_ConsList):
    """< ... > — an applicable LIST, evaluated by the evaluator."""

    type_name = "FORM"
    primtype = LIST_PT


class Segment(_ConsList):
    """!< ... !> / !.X / !,X — a SEGMENT (splices when evaluated)."""

    type_name = "SEGMENT"
    primtype = LIST_PT


class Vector(_Seq):
    """[ ... ] — PRIMTYPE VECTOR."""

    type_name = "VECTOR"
    primtype = VECTOR_PT


class Uvector(_Seq):
    """![ ... !] — PRIMTYPE UVECTOR (uniform vector)."""

    type_name = "UVECTOR"
    primtype = UVECTOR_PT


class Bytes(_Seq):
    """A byte-string (ch18): a STRUCTURED uniform vector of FIX bytes, each
    ``byte_size`` bits wide.  Its own PRIMTYPE (appendix 3)."""

    type_name = "BYTES"
    primtype = BYTES_PT

    def __init__(self, items=None, byte_size: int = 8):
        super().__init__(items)
        self.byte_size = byte_size

    def view(self, n: int):
        v = super().view(n)  # _Seq.view doesn't copy custom attrs
        v.byte_size = self.byte_size
        return v

    def set(self, i: int, val) -> None:  # PUT masks to the byte width
        if isinstance(val, Fix):
            val = Fix(val.value & ((1 << self.byte_size) - 1))
        super().set(i, val)


class Template(_Seq):
    """{ ... } — PRIMTYPE TEMPLATE (env-manual ch6.6): a compact typed record.
    Stored like a VECTOR, but every TEMPLATE TYPE is a distinct primitive type and
    element access is type-checked against the TYPE's field specs (kept in
    ``interp._templates``).  Each instance's ``type_name`` is its TEMPLATE TYPE
    (e.g. ``BAR``); ``primtype`` is TEMPLATE."""

    type_name = "TEMPLATE"
    primtype = TEMPLATE_PT


# --- The canonical FALSE ---------------------------------------------------


class False_(_Seq):
    """#FALSE ( ... ) — PRIMTYPE LIST, the only "false" value in MDL.

    The empty form ``<>`` evaluates to ``#FALSE ()``; everything else is true.
    """

    type_name = "FALSE"
    primtype = LIST_PT


#: shared singleton-ish empty false used by the evaluator later
EMPTY_FALSE = False_()


# --- Applicables -----------------------------------------------------------


class Subr(Object):
    """A built-in whose arguments are evaluated before the call.

    ``fn`` has signature ``fn(interp, args)`` where ``args`` is the list of
    already-evaluated argument objects.
    """

    type_name = "SUBR"
    primtype = WORD

    def __init__(self, name: str, fn):
        self.name = name
        self.fn = fn

    def __eq__(self, other):
        return isinstance(other, Subr) and other.fn is self.fn

    def __hash__(self):
        return hash((self.type_name, id(self.fn)))

    def __reduce__(self):
        """Pickle a pycomp-built SUBR as the recipe that built it.

        A builtin's `fn` is a module-level function and pickles by reference,
        which is why SAVE has always worked for those.  A compiled FUNCTION's
        is not: it was exec'd into a private namespace and pickle cannot name
        it.  `_pycomp_recipe` is the generated source plus its constant and
        #DECL tables -- the same pair an object file carries -- so it rebuilds
        exactly, rather than the SAVE failing or the code being dropped.
        """
        recipe = getattr(self, "_pycomp_recipe", None)
        if recipe is not None:
            from .pycomp import _rebuild_pycomp_subr

            return (_rebuild_pycomp_subr, tuple(recipe))
        return (self.__class__, (self.name, self.fn))


class PyCode(Subr):
    """A ch19 RSUBR's code slot when the compiler was pycomp: TYPE `PYCODE`.

    The era has two code flavours and pymdl needed a third.  `CODE` is a
    UVECTOR of PDP-10 words; `PCODE` is a WORD pointing into a purified SAV
    file; this is a Python callable.  It was a plain SUBR before, which made
    it indistinguishable from `,PRINT` -- `<TYPE <1 ,SQ>>` answered SUBR where
    an era RSUBR answers CODE -- so the dump path, which must refuse to write
    a code slot no reader could read back, sniffed a `_pycomp_recipe`
    attribute instead of asking the type.  The recipe stays, but as what it
    is: the data `__reduce__` rebuilds from, not a badge saying what this is.

    PRIMTYPE WORD, like SUBR and PCODE: it is one opaque thing, not a
    structure to be indexed.  Still applicable, because it is still the code.
    """

    type_name = "PYCODE"


class Fsubr(Object):
    """A built-in whose arguments are passed UNevaluated (a special form).

    ``fn`` has signature ``fn(interp, arg_forms)`` — the raw argument objects.
    """

    type_name = "FSUBR"
    primtype = WORD

    def __init__(self, name: str, fn):
        self.name = name
        self.fn = fn

    def __eq__(self, other):
        return isinstance(other, Fsubr) and other.fn is self.fn

    def __hash__(self):
        return hash((self.type_name, id(self.fn)))


class Function(_Seq):
    """A user FUNCTION: PRIMTYPE LIST; items[0] is the arg-list, rest is body --
    UNLESS the function NAMES ITS OWN ACTIVATION, <FUNCTION ACT (A) ...> or
    <DEFINE F ACT (A) ...>, in which case items[0] is that ATOM, items[1] is the
    arg-list and the body follows.

    That is MDL 55's own layout, measured on ecomp.55save rather than assumed:

        <LENGTH ,AR10>    3
        <1 ,AR10>         ACT, an ATOM
        <2 ,AR10>         (A)
        <PRIN1 ,AR10>     #FUNCTION (ACT (A) <RETURN .A .ACT>)

    It was carried in a Python attribute here instead, which made the FUNCTION
    two elements long and the activation INVISIBLE TO MDL CODE THAT WALKS IT.
    The era compiler does exactly that walk: with the atom missing it compiled
    <RETURN .A .ACT> as a generic RETURN through a free variable and the result
    died "LVAL of unbound atom: ACT" -- 21 words against MDL 55's 16, which
    turns the whole tail into a plain return (era_oracle.py case AR10).  The
    "NAME" spelling, <DEFINE F (A "NAME" ACT) ...>, keeps the name inside the
    argument list and never had the problem; that is why only one of the two
    spellings was broken.

    `actname`/`actatom` are still set by the constructor as a fast path, so
    nothing that already reads them changes.
    """

    type_name = "FUNCTION"
    primtype = LIST_PT

    @property
    def _abase(self):
        """0, or 1 when items[0] is the activation ATOM."""
        it = self.items
        return 1 if it and isinstance(it[0], Atom) else 0

    @property
    def arglist(self):
        i = self._abase
        it = self.items
        return it[i] if len(it) > i else List([])

    @property
    def body(self):
        return self.items[self._abase + 1 :]


class Asoc(Object):
    """An ASSOCIATION (ch13): links (ITEM, INDICATOR) -> a value, and is a node
    in the global association chain walked by ASSOCIATIONS/NEXT."""

    type_name = "ASOC"
    primtype = "ASOC"

    def __init__(self, item, indicator, value):
        self.item = item
        self.indicator = indicator
        self.value = value


class Offset(Object):
    """A structure slot index (what NEWSTRUC binds each field name to).

    Applicable: ``<offset struct>`` reads the slot, ``<offset struct val>`` sets
    it.  Also accepted directly as the index argument to GET/PUT/NTH.
    """

    type_name = "OFFSET"
    primtype = "OFFSET"  # OFFSET is its own PRIMTYPE (appendix 3)

    def __init__(self, index: int, decl=None):
        self.index = index
        self.decl = decl

    def __eq__(self, other):
        return isinstance(other, Offset) and other.index == self.index

    def __hash__(self):
        return hash((self.type_name, self.index))


class Locative(Object):
    """A "pointer" to a value cell (chapter 12): the LVAL/GVAL of an ATOM
    (TYPE LOCD) or an element of a structure (LOCL/LOCV/LOCU/LOCS/LOCA).
    Read with IN, written with SETLOC -- direct replacement without re-copying.

    Backed by (kind, container, key): a Python list slot (atom binding), a dict
    slot (global), or a structure + 1-based index.  Capturing the container/key
    at creation makes the locative independent of later re-binding / REST / etc.
    """

    def __init__(self, kind, container, key, type_name="LOCD"):
        self.kind = kind  # 'list' | 'dict' | 'struct'
        self.container = container
        self.key = key
        self.type_name = type_name
        # for a LOCD to an LVAL binding (from LLOC): the FUNCTION/PROG frame that
        # owns that binding.  When the frame returns (dead), the locative is
        # illegal even if the ATOM is later re-bound at the same stack slot
        # (ch12.1.1) -- index alone can't tell the old binding from a new one.
        self._frame = None

    def illegal(self) -> bool:
        """A LOCD/LOCx is illegal (LEGAL? -> #FALSE) once the binding it points at
        is gone: its owning frame died, or its LVAL/GVAL slot no longer exists."""
        fr = self._frame
        if fr is not None and getattr(fr, "dead", False):
            return True
        if self.kind == "list":
            return not (0 <= self.key < len(self.container))
        if self.kind == "dict":
            return self.key not in self.container
        return False

    @property
    def primtype(self):  # each locative TYPE is its own PRIMTYPE (appendix 3)
        return self.type_name

    def read(self):
        from .env import MDLError

        if self.kind == "asoc":  # locative to an ASOC's value
            return self.container.value
        if self._frame is not None and getattr(self._frame, "dead", False):
            raise MDLError("locative points to an unbound LVAL")  # frame returned
        if self.kind == "dict":
            if self.key not in self.container:
                raise MDLError("locative points to a vanished GVAL")
            return self.container[self.key]
        if self.kind == "list":
            if not (0 <= self.key < len(self.container)):
                raise MDLError("locative points to an unbound LVAL")
            return self.container[self.key]
        return self.container.nth(self.key)  # struct

    def write(self, val):
        from .env import MDLError

        if self.kind == "asoc":  # locative to an ASOC's value
            self.container.value = val
            return val
        if self._frame is not None and getattr(self._frame, "dead", False):
            raise MDLError("locative points to an unbound LVAL")  # frame returned
        if self.kind == "dict":
            self.container[self.key] = val
        elif self.kind == "list":
            if not (0 <= self.key < len(self.container)):
                raise MDLError("locative points to an unbound LVAL")
            self.container[self.key] = val
        else:
            self.container.set(self.key, val)  # struct
        return val


class Tag(Object):
    """<TAG atom> (ch10.4): a jumpable position -- the PROG/REPEAT ``activation``
    and the body ``index`` just after the label -- usable by GO from within
    nested calls.  Goes illegal once that PROG/REPEAT returns."""

    type_name = "TAG"
    primtype = "TAG"

    def __init__(self, activation, index):
        self.activation = activation
        self.index = index


class Closure(Object):
    """<CLOSURE function atom...> (ch9.11): an applicable that, when applied,
    first binds the captured ATOMs to the VALUEs they had when the CLOSURE was
    made, then applies ``fn`` -- a "poor man's funarg"."""

    type_name = "CLOSURE"
    primtype = "LIST"

    def __init__(self, fn, captures):
        self.fn = fn
        self.captures = captures  # list of (atom-name, captured value)


APPLICABLE_TYPES = (Subr, Fsubr, Function, Offset, Closure)

# compiled-subroutine TYPEs (ch19): structurally PRIMTYPE VECTOR, applied via
# their code slot.  pymdl has no machine code, so these are our analog wrappers.
_RSUBR_TYPES = ("RSUBR", "RSUBR-ENTRY", "QUICK-RSUBR", "QUICK-ENTRY")

# the classes applied like a SUBR: args evaluated, then fn(interp, args).
# PYCODE is one of these -- a pycomp code slot is still code -- so dispatch
# must test membership, not `type(x) is Subr`, which a subclass fails.
SUBR_CLASSES = (Subr, PyCode)


def is_applicable(obj: Object) -> bool:
    tn = getattr(obj, "type_name", None)
    return (
        isinstance(obj, APPLICABLE_TYPES)
        or tn in _RSUBR_TYPES
        # a LIST CHTYPEd to FUNCTION/MACRO IS one (6.3.4: same data part)
        or (tn in ("FUNCTION", "MACRO") and isinstance(obj, _Seq))
    )


def is_applicable_form(obj: Object) -> bool:
    """Can OBJ legally head a FORM (be applied)?  Like ``is_applicable`` but also
    a FIX -- ``<n struct>`` is NTH/PUT (ch7.1.6) -- so a FIX is APPLICABLE (8.2.4,
    14.1 "FIX (!)").  Distinct from ``is_applicable``, which a FIX must NOT satisfy
    or e.g. ``<IVECTOR 5 6>`` would try to apply its init 6 instead of reusing it."""
    # only TYPE FIX itself: a WORD/BITS/OPCODE (same Python class, retyped)
    # is NOT applicable -- the era assembler's item dispatch RELIES on
    # <APPLICABLE? #OPCODE-word> being FALSE to tell instructions from
    # computed sub-forms
    return is_applicable(obj) or (isinstance(obj, Fix) and obj.type_name == "FIX")


# --- Read-time constructs we cannot evaluate yet ---------------------------


class ReadEval(Object):
    """``%obj`` (eval at read time) / ``%%obj`` (eval-and-discard).

    Phase 1 has no evaluator, so we preserve these structurally for round-trip
    and resolve them in Phase 2.
    """

    type_name = "READ-EVAL"
    primtype = LIST_PT

    def __init__(self, obj: Object, discard: bool = False):
        self.obj = obj
        self.discard = discard

    def __eq__(self, other):
        return (
            isinstance(other, ReadEval) and other.obj == self.obj and other.discard == self.discard
        )

    def __hash__(self):
        return hash((self.type_name, self.obj, self.discard))


class Link(Object):
    """``<LINK exp string oblist>`` (ch17.1.2): an ATOM-like object with a PNAME
    that resides in an OBLIST and carries a "value".  When READ encounters its
    PNAME, it substitutes the value -- exactly as if the value had been read."""

    type_name = "LINK"
    primtype = ATOM_PT

    def __init__(self, value: Object, name: str, oblist: str | None = None):
        self.value = value
        self.name = name
        self.oblist = oblist

    def __eq__(self, other):
        return isinstance(other, Link) and other.name == self.name and other.oblist == self.oblist

    def __hash__(self):
        return hash((self.type_name, self.name, self.oblist))


class Process(Object):
    """A coroutine (ch20): a captured computation that can be RESUMEd.  pymdl runs
    each PROCESS on its own Python thread with cooperative hand-off (only one runs
    at a time), so symmetric RESUME works.  Opaque (PRIMTYPE PROCESS)."""

    type_name = "PROCESS"
    primtype = "PROCESS"

    def __init__(self, pid: int, starter=None):
        self.id = pid
        self.starter = starter  # applicable of one arg (None for MAIN)
        self.state = "RUNABLE"  # RUNABLE / RUNNING / RESUMABLE / DEAD
        self.resumer = None  # last PROCESS to RESUME this one
        self.thread = None
        self.started = False
        self.inbox = None  # value delivered by a RESUME
        self.error = None  # exception to re-raise on return
        self.breakseq = []  # BREAK-SEQ thunks, LIFO
        self.stepping_by = None  # the PROCESS that 1STEP'd this one (ch20.7.6)
        self.eval_depth = 0  # EVAL nesting while single-stepping
        self.dismiss_floor = None  # depth below which a DISMISS suppresses breaks

    def __getstate__(self):
        # a greenlet stack cannot serialize (SAVE/deepcopy): the copied
        # PROCESS is a husk -- resume.unsafe_reason warns at SAVE time,
        # and a restored suspended PROCESS reads DEAD, not a live lie
        st = dict(self.__dict__)
        if st.get("_greenlet") is not None:
            st["_greenlet"] = None
            st["state"] = "DEAD"
        return st


def is_false(obj: Object) -> bool:
    """MDL truth: only FALSE-typed objects are false."""
    return isinstance(obj, False_) or obj.type_name == "FALSE"
