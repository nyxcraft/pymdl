"""GC-DUMP / GC-READ object serialization (ch11.5).

The manual promises that GC-READ reproduces a GC-DUMPed object "exactly,
including sharing".  The PDP-10 format was a relocated copy of the GC graph;
this is pymdl's equivalent "clever format": a byte stream (chars 0-255, so it
survives PRINTB/READB byte channels and the GC-DUMP-to-FALSE UVECTOR path)
encoding the object graph with one entry per backing store, so REST-sharing,
shared tails, and cycles all round-trip.

Restrictions follow ch11.5.1: nothing of PRIMTYPE PROCESS, LOCD, or ASOC, and
nothing living on the control stack (TUPLE/FRAME), can be dumped.
"""

from . import types as T

MAGIC = "\x01GCD1"

# seq kinds (tag 6)
_KINDS = [
    ("VECTOR", T.Vector),
    ("UVECTOR", T.Uvector),
    ("FALSE", T.False_),
    ("FUNCTION", T.Function),
    ("BYTES", T.Bytes),
    ("TEMPLATE", T.Template),
]
_CONS_KINDS = [("LIST", T.List), ("FORM", T.Form), ("SEGMENT", T.Segment)]


# 11.5.1: a GC-DUMP is read back into a LATER MDL, so anything that only means
# something inside THIS one -- the control stack and the associations -- cannot
# go out.  MDL 55 (2026-08-16), dumping to a real "PRINTB" channel:
#   <GC-DUMP <FRAME> .C>       *ERROR* STRUCTURE-CONTAINS-UNDUMPABLE-TYPE FRAME
#   <GC-DUMP <LLOC Q> .C>      ... LOCD ;  <TT 1 2> of a "TUPLE" ... TUPLE
#   <PROG AC () <GC-DUMP .AC .C>>  ... FRAME  (an ACTIVATION IS a FRAME, app-3)
#   <GC-DUMP (1 <FRAME> 3) .C> ... FRAME     (nested, hence "STRUCTURE-CONTAINS")
_UNDUMPABLE = {
    "FRAME": "FRAME",
    "ACTIVATION": "FRAME",
    "ENVIRONMENT": "FRAME",
    "PROCESS": "PROCESS",
    "TUPLE": "TUPLE",
    "ARGS": "TUPLE",
}


def _undumpable(obj):
    from .env import MDLError

    tn = getattr(obj, "type_name", type(obj).__name__)
    raise MDLError("STRUCTURE-CONTAINS-UNDUMPABLE-TYPE", T.String(_UNDUMPABLE.get(tn, tn)))


class _Enc:
    def __init__(self):
        self.out = []
        self.memo = {}  # store/node key -> table index
        self.n = 0

    def byte(self, b):
        self.out.append(chr(b & 0xFF))

    def varint(self, v):
        while True:
            b = v & 0x7F
            v >>= 7
            if v:
                self.byte(b | 0x80)
            else:
                self.byte(b)
                return

    def zz(self, v):  # signed -> zigzag varint
        self.varint((v << 1) if v >= 0 else ((-v) << 1) - 1)

    def string(self, s):
        bs = s.encode("utf-8", "surrogateescape")
        self.varint(len(bs))
        for b in bs:
            self.byte(b)

    # -- objects ------------------------------------------------------------

    def obj(self, o):
        from .printer import unparse

        tname = getattr(o, "type_name", "")
        if tname in _UNDUMPABLE:  # the control stack (11.5.1)
            _undumpable(o)
        if isinstance(o, T.Fix):  # FIX and every WORD chtype
            self.byte(1)
            self.zz(o.value)
            self.string("" if tname == "FIX" else tname)
        elif isinstance(o, T.Float):
            self.byte(2)
            self.string(repr(o.value))
            self.string("" if tname == "FLOAT" else tname)
        elif isinstance(o, T.Character):
            w = getattr(o, "word", None)
            self.byte(3)
            self.varint(ord(o.ch) if w is None else w)
            self.string("" if tname == "CHARACTER" else tname)
        elif isinstance(o, T.Atom):
            self.byte(4)
            self.string(unparse(o))
        elif isinstance(o, (T.Subr, T.Fsubr)):  # by name; re-linked on read
            self.byte(8 if isinstance(o, T.Subr) else 9)
            self.string(getattr(o, "name", ""))
        elif isinstance(o, T.String):
            self.byte(5)
            self._cstore(o.store)
            self.varint(o.offset)
            self.string("" if tname == "STRING" else tname)
        elif isinstance(o, T._ConsList):
            self.byte(7)
            self.byte(next((i for i, (nm, cls) in enumerate(_CONS_KINDS) if isinstance(o, cls)), 0))
            self._node(o)
            self.string(tname)
        elif isinstance(o, (T.Process, T.Locative, T.Asoc)):
            _undumpable(o)
        elif isinstance(o, T._Seq):
            kind = next(
                (i for i, (nm, cls) in enumerate(_KINDS) if type(o) is cls or isinstance(o, cls)),
                None,
            )
            if kind is None:
                _undumpable(o)
            self.byte(6)
            self.byte(kind)
            self._ostore(o.store)
            self.varint(o.offset)
            end = getattr(o, "_end", None)
            self.varint(0 if end is None else end + 1)
            if isinstance(o, T.Bytes):
                self.varint(o.byte_size)
            self.string(tname)
        else:
            _undumpable(o)

    # -- shared backings ----------------------------------------------------

    def _cstore(self, store):  # STRING char store
        k = id(store)
        if k in self.memo:
            self.byte(1)
            self.varint(self.memo[k])
            return
        self.memo[k] = self.n
        self.n += 1
        self.byte(0)
        self.string("".join(store))

    def _ostore(self, store):  # seq object store
        k = id(store)
        if k in self.memo:
            self.byte(1)
            self.varint(self.memo[k])
            return
        self.memo[k] = self.n
        self.n += 1  # registered BEFORE contents,
        self.byte(0)
        self.varint(len(store))  # so cycles hit the memo
        for el in store:
            self.obj(el)

    def _node(self, node):  # cons chain, memoized tails
        while True:
            if node is None or node._empty():
                self.byte(0)
                return
            k = id(node) if "_cdr" in node.__dict__ else (id(node.store), node.offset)
            if k in self.memo:
                self.byte(2)
                self.varint(self.memo[k])
                return
            self.memo[k] = self.n
            self.n += 1
            self.byte(1)
            self.obj(
                node.store[node.offset]
                if "_cdr" in node.__dict__ or node.offset < len(node.store)
                else T.False_()
            )
            node = node._rest() if not node._empty() else None


def encode(obj):
    """Serialize obj; returns the payload as a str of chars 0-255 (no magic)."""
    e = _Enc()
    e.obj(obj)
    return "".join(e.out)


class _Dec:
    def __init__(self, data, pos, interp):
        self.d = data
        self.i = pos
        self.interp = interp
        self.table = []  # index -> store list / char store / cons node

    def byte(self):
        b = ord(self.d[self.i])
        self.i += 1
        return b

    def varint(self):
        v = shift = 0
        while True:
            b = self.byte()
            v |= (b & 0x7F) << shift
            if not b & 0x80:
                return v
            shift += 7

    def zz(self):
        u = self.varint()
        return (u >> 1) if not (u & 1) else -((u + 1) >> 1)

    def string(self):
        n = self.varint()
        bs = bytes(self.byte() for _ in range(n))
        return bs.decode("utf-8", "surrogateescape")

    def _retype(self, o, tname):
        if tname and getattr(o, "type_name", "") != tname:
            o.type_name = tname
        return o

    def obj(self):
        tag = self.byte()
        if tag == 1:
            v = self.zz()
            return self._retype(T.Fix(v), self.string())
        if tag == 2:
            v = float(self.string())
            return self._retype(T.Float(v), self.string())
        if tag == 3:
            v = self.varint()
            c = T.Character(chr(v & 0x7F))
            if v & ~0x7F:
                c.word = v
            return self._retype(c, self.string())
        if tag == 4:  # ATOM: re-intern via the reader
            from .reader import Reader

            return Reader(self.string(), self.interp).read()
        if tag in (8, 9):
            name = self.string()
            try:
                return self.interp.gval(name)
            except Exception:
                return T.Atom(name)
        if tag == 5:
            store = self._cstore()
            off = self.varint()
            tname = self.string()
            s = object.__new__(T.String)
            s.store = store
            s.offset = off
            s.type_name = tname or "STRING"
            return s
        if tag == 7:
            kind = self.byte()
            head = self._node()
            tname = self.string()
            cls = _CONS_KINDS[kind][1]
            if head is None:
                head = object.__new__(cls)
                head.store = []
                head.offset = 0
            elif type(head) is not cls:
                head.__class__ = cls
            head.type_name = tname or cls.type_name
            return head
        if tag == 6:
            kind = self.byte()
            cls = _KINDS[kind][1]
            store = self._ostore()
            off = self.varint()
            end = self.varint()
            o = object.__new__(cls)
            o.store = store
            o.offset = off
            if end:
                o._end = end - 1
            if cls is T.Bytes:
                o.byte_size = self.varint()
            o.type_name = self.string() or cls.type_name
            return o
        raise ValueError("GC-READ: corrupt dump (tag %d)" % tag)

    def _cstore(self):
        if self.byte():
            return self.table[self.varint()]
        store = list(self.string())
        self.table.append(store)
        return store

    def _ostore(self):
        if self.byte():
            return self.table[self.varint()]
        n = self.varint()
        store = [None] * n
        self.table.append(store)  # registered before contents
        for j in range(n):
            store[j] = self.obj()
        return store

    def _node(self):
        first = prev = None
        while True:
            sub = self.byte()
            if sub == 1:  # a new cons node
                node = object.__new__(T.List)
                node.type_name = "LIST"
                self.table.append(node)  # before its car (cycles)
                node.store = [self.obj()]
                node.offset = 0
                if prev is not None:
                    prev._cdr = node
                if first is None:
                    first = node
                prev = node
                continue
            # terminal: 0 = nil, 2 = ref to an already-built shared tail
            nxt = None if sub == 0 else self.table[self.varint()]
            if prev is not None:
                if nxt is None:
                    tail = object.__new__(T.List)
                    tail.type_name = "LIST"
                    tail.store = prev.store
                    tail.offset = 1
                    prev._cdrmemo = tail
                else:
                    prev._cdr = nxt
            return first if first is not None else nxt


def decode(interp, data, pos=0):
    """Decode one object at data[pos]; returns (object, next-pos)."""
    dec = _Dec(data, pos, interp)
    o = dec.obj()
    return o, dec.i
