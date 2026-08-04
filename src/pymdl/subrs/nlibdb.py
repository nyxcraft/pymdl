"""LIBMUD data-base crufties (env-manual ch4.1.6 / libmud/nlib).

Registered under the assembly blocks' INTERNAL-ENTRY names (IACCESS, IHASH,
...) so the vendored LIB package's <ENTRY ...> declarations stay free to
intern the real names; after the package loads, mudbug's post-setup SETGs
each LIB entry atom to its builtin (DB-ACCESS!-LIB <- ,IACCESS etc.).

The authentic LIB package (vendored as ``mdl/nlib.mud`` + ``mdl/nlibma.mud``)
implements the library-database search — DB-OPEN/DB-RESET, PACKAGE-FIND,
ENTRY-FIND, DEFER-FIND — in pure MDL, on top of a handful of hand-assembled
primitives (``<TITLE ...>`` blocks in the same file) that did ITS CORBLK page
mapping and byte-pointer string work.  Those are supplied here as builtins:

- DB-ACCESS: "return a UVECTOR pointing at the file at word address N".  The
  channel's file is an itstar-evacuated 36-bit image (its36.py); it is decoded
  once per channel and served as a shared store of FIXes, so the era code's
  GETBITS/NTH arithmetic works on the real words.
- DB-BUF-INIT / DB-BUF-FLUSH: page-buffer management -- nothing to map here.
- MAKE-STRING: string from ASCII packed five-chars-per-word.
- ATOM=?: compare a function entry's packed name field to a PNAME.
- HASH-NAME: the library hash -- XOR of the name's packed words, IDIV by the
  table length (signed remainder), plus the header offset.  Verified against
  every entry of the 1976 LIBMUD: 302/302 packages, 2380/2389 functions (the
  9 misses are mis-bucketed in the real file -- era bit-rot, unreachable by
  the era's own lookup too).
- CRDATE: file creation date; no ITS RFDATE here, so 0.

Field/slot layout follows nlib.17: header FILNAM/LASTUP/LASTGC/FREEPT/HLEN1/
HLEN2 (words 0-5), package hash table, function hash table, then chained
entries; pointers are <BITS 25 0>, lengths <BITS 10 25>, type <BITS 1 35>.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr

_HDRLEN = 6
_W36 = (1 << 36) - 1


def _db_channel(db):
    ch = db.nth(1) if isinstance(db, T._Seq) and db.length() >= 1 else None
    if getattr(ch, "type_name", "") != "CHANNEL":
        raise MDLError("DB-ACCESS: DATA-BASE has no CHANNEL", db)
    return ch


def _db_words(ch):
    """The channel's file as a store of FIX words (decoded once, cached)."""
    store = getattr(ch, "_nlib_store", None)
    if store is None:
        data = getattr(ch, "_filedata", None)
        if data is None:
            raise MDLError("DB-ACCESS: channel not open")
        from .. import its36
        words = its36.decode(data.encode("latin-1"))
        # FIX semantics are signed 36-bit (a word with bit 35 set is negative;
        # the *5...* octal literals the era code compares against read that way)
        store = [T.Fix(w - (1 << 36) if w & (1 << 35) else w) for w in words]
        ch._nlib_store = store
    return store


def _view(store, offset):
    v = object.__new__(T.Uvector)
    v.store = store
    v.offset = offset
    v.type_name = "UVECTOR"
    return v


@subr("IDBINIT")
def s_db_buf_init(interp, args):
    """<DB-BUF-INIT data-base> — get buffer pages (nlib).  Nothing to map:
    mark the buffer slot non-zero and return the DATA-BASE."""
    db = args[0]
    db.set(2, T.Fix(1))                     # DB-BUF: "a buffer exists"
    return db


@subr("IACCESS")
def s_db_access(interp, args):
    """<DB-ACCESS data-base addr> — a UVECTOR pointing at word *addr* of the
    database file (nlib; the ITS version CORBLK-mapped the containing page)."""
    db, addr = args[0], args[1]
    ch = _db_channel(db)
    store = _db_words(ch)
    off = addr.value if isinstance(addr, T.Fix) else 0
    if not 0 <= off < len(store):
        raise MDLError("DB-ACCESS: address past end of data base", addr)
    v = _view(store, off)
    db.set(5, T.Fix(off >> 10))             # DB-CPAGE: something is mapped
    db.set(6, v)                            # DB-DATA
    return v


@subr("IFLUSH")
def s_db_buf_flush(interp, args):
    """<DB-BUF-FLUSH data-base> — unmap and give back the buffer (nlib)."""
    db = args[0]
    db.set(2, T.Fix(0))                     # no buffer
    db.set(3, T.Fix(-1))
    db.set(4, T.Fix(-1))
    db.set(5, T.Fix(-1))                    # nothing mapped
    db.set(6, T.Uvector([]))
    return db


@subr("IMAKST")
def s_make_string(interp, args):
    """<MAKE-STRING uv len> — a STRING of *len* characters ASCII-packed five
    per word starting at the front of *uv* (nlib)."""
    uv, n = args[0], args[1].value
    from .. import its36
    out = []
    i = 1
    while len(out) < n:
        w = uv.nth(i)
        out.append(its36.ascii_word((w.value if isinstance(w, T.Fix) else 0) & _W36))
        i += 1
    return T.String("".join(out)[:n])


@subr("IATM")
def s_atom_eq(interp, args):
    """<ATOM=? uv pname> — does this function entry's name field equal the
    PNAME string? (nlib; called only on function entries)."""
    uv, s = args[0], args[1]
    name = s.value if isinstance(s, T.String) else str(s)
    w0 = uv.nth(1)
    namelen = (((w0.value if isinstance(w0, T.Fix) else 0) & _W36) >> 25) & 0x3FF
    if namelen != len(name):
        return T.False_()
    got = s_make_string(interp, [_rest_of(uv, 2), T.Fix(namelen)])
    return T.Atom("T") if got.value == name else T.False_()


def _rest_of(uv, k):
    v = object.__new__(T.Uvector)
    v.store = uv.store
    v.offset = uv.offset + k
    v.type_name = "UVECTOR"
    return v


@subr("IHASH")
def s_hash_name(interp, args):
    """<HASH-NAME string uv hlen-offset> — the library hash (nlib): XOR the
    name's ASCII-packed words, IDIV by the table length at *hlen-offset* in
    the header (signed remainder made positive), and offset past the header
    (plus the package table when hashing into the function table).  Returns a
    1-based NTH index into the database."""
    s, uv, offs = args[0], args[1], args[2]
    name = s.value if isinstance(s, T.String) else str(s)
    o = offs.value
    tablelen = uv.nth(o + 1).value
    acc = 0
    for k in range(0, len(name), 5):
        w = 0
        for j, c in enumerate(name[k:k + 5]):
            w |= (ord(c) & 0x7F) << (29 - 7 * j)
        acc ^= w
    if acc & (1 << 35):                     # signed 36-bit dividend
        acc -= 1 << 36
    idx = acc % tablelen + _HDRLEN + 1
    if o != 4:                              # function table: skip package table
        idx += uv.nth(o).value
    return T.Fix(idx)


@subr("ICR")
def s_crdate(interp, args):
    """<CRDATE channel> — the open file's creation date (ITS RFDATE).  No ITS
    filesystem: 0."""
    return T.Fix(0)


@subr("DATFILE-LOAD")
def s_datfile_load(interp, args):
    """<DATFILE-LOAD package library-spec [datfile-spec]> -- the core of
    npck's LOAD-DATFILE (libmud/npck.22) against era databases: the authentic
    DEFER-FIND (verbose) supplies the DEFINF -- entry lists plus the datfile
    ACCPTR and ENTLEN -- then the record's ENTLEN forms are READ-EVALed from
    the datfile at character ACCPTR, with .NO-LOAD bound as the era loader
    binds it.  The record defines the PACKAGE's entry stubs: RSUBR-ENTRYs
    carrying the era RSUBR DECLs, MANIFEST GVALs, NEWTYPEs, MACROs (4.1.6).
    The era CRDATE freshness gate has no referent on host files and is
    skipped.  Returns the package name, or #FALSE if the library doesn't
    know the package."""
    from .. import eval as _ev
    from .io import s_read
    from .system import s_open
    from .builtins2 import s_access
    pkg = args[0]
    lib = args[1] if len(args) > 1 else T.String("LIBMUD NLIB")
    dat = args[2] if len(args) > 2 else None
    if dat is None:
        # the era default: the library's first name with second name "DAT"
        base = lib.value.split(" ")[0] if isinstance(lib, T.String) else "LIBMUD"
        dat = T.String(base + " DAT")
    deffind = interp.gvals.get(("DEFER-FIND", "LIB"))
    if deffind is None:
        raise MDLError("DATFILE-LOAD: the LIB package is not loaded (NLIB tool)")
    definf = _ev.apply_evaluated(interp, deffind, [pkg, lib, T.Atom("T")])
    if T.is_false(definf):
        return definf
    accptr = definf.nth(7)
    entlen = T.Fix(definf.nth(8).value & 0o777777)
    ch = s_open(interp, [T.String("READ"), dat])
    if T.is_false(ch):
        return ch
    s_access(interp, [ch, accptr])
    interp.bind("NO-LOAD", T.Atom("T"))
    try:
        for _ in range(entlen.value):
            obj = s_read(interp, [ch])
            if T.is_false(obj) and getattr(obj, "items", None) == []:
                break
            try:
                _ev.evaluate(interp, obj)
            except Exception:
                # per-form resilience, like the tool loader: a benign ENTRY
                # conflict (PP's NULL) must not abort the rest of the record
                pass
    finally:
        interp.unbind("NO-LOAD")
        from .system import s_close
        s_close(interp, [ch])
    return pkg


def _sav_words(interp, path):
    cache = interp.__dict__.setdefault("_sav_cache", {})
    ws = cache.get(path)
    if ws is None:
        from .. import its36
        ws = its36.decode(open(path, "rb").read())
        cache[path] = ws
    return ws


@subr("SAV-BLOCK")
def s_sav_block(interp, args):
    """<SAV-BLOCK name sav-spec> -- a pure-code block from an era SAV file
    (ch19.8/ch4.2: "a special large file that contains all currently-used
    pure code", the page-mapped backing of every FBIN's %<PCODE name offset>
    pointers).  Layout reverse-engineered from mudsav/sav.file: header word 0
    is the directory page; the directory is sorted (sixbit-name, info) pairs
    where info = length-units(12 bits) || release(6 bits) ,, block-page; a
    block is the GROUP-GLUEd concatenation of the package's code (ch6).
    Returns the block as a #CODE UVECTOR for UNASSM, or #FALSE if the name
    is not in the directory."""
    import os
    from .system import _candidate_paths
    from .. import its36
    name = args[0].value if args and isinstance(args[0], T.String) else ""
    spec = [a for a in args[1:] if isinstance(a, T.String)]
    path = next((p for p in _candidate_paths(interp, spec) if os.path.isfile(p)),
                None)
    if path is None:
        return T.False_()
    ws = _sav_words(interp, path)
    target = 0
    for c in name.upper().ljust(6)[:6]:
        target = (target << 6) | ((ord(c) - 0o40) & 0o77)
    dirpage = ws[0] & 0o777777
    lo = dirpage * 1024
    hi = min(len(ws) - 1, lo + 2 * 1024)     # the directory fits a page or two
    entry = None
    for i in range(lo, hi):
        if ws[i] == target:
            entry = ws[i + 1]                # last entry wins (the file accretes)
    if entry is None:
        return T.False_()
    page = entry & 0o777777
    units = (entry >> 24) & 0o7777              # left half >> 6: 32-word units
    length = min(units * 32, len(ws) - page * 1024)
    base = page * 1024
    code = T.Uvector([T.Fix(w - (1 << 36) if w & (1 << 35) else w)
                      for w in ws[base: base + length]])
    code.type_name = "CODE"
    return code
