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


def _sfix(w):
    w &= _W36
    return T.Fix(w - (1 << 36) if w & (1 << 35) else w)


def _db_words(ch):
    """The channel's live word store: for an era WRITE channel the mutable
    _era_store itself; for a read channel a cached store built from the
    decoded words (FIX semantics are signed 36-bit -- the *5...* octal
    literals the era code compares against read that way)."""
    store = getattr(ch, "_era_store", None)
    if store is not None:
        return store
    store = getattr(ch, "_nlib_store", None)
    if store is None:
        words = getattr(ch, "_era_words", None)
        if words is None:
            data = getattr(ch, "_filedata", None)
            if data is None:
                raise MDLError("DB-ACCESS: channel not open")
            from .. import its36

            words = its36.decode(data.encode("latin-1"))
        store = [_sfix(w) for w in words]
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
    db.set(2, T.Fix(1))  # DB-BUF: "a buffer exists"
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
    db.set(5, T.Fix(off >> 10))  # DB-CPAGE: something is mapped
    db.set(6, v)  # DB-DATA
    return v


@subr("IFLUSH")
def s_db_buf_flush(interp, args):
    """<DB-BUF-FLUSH data-base> — unmap and give back the buffer (nlib)."""
    db = args[0]
    db.set(2, T.Fix(0))  # no buffer
    db.set(3, T.Fix(-1))
    db.set(4, T.Fix(-1))
    db.set(5, T.Fix(-1))  # nothing mapped
    db.set(6, T.Uvector([]))
    return db


@subr("IMAKST")
def s_make_string(interp, args):
    """<MAKE-STRING uv len> — a STRING of *len* characters ASCII-packed five
    per word starting at the front of *uv* (nlib)."""
    uv, n = args[0], args[1].value
    from .. import its36

    out = []
    got = 0
    i = 1
    while got < n:
        w = uv.nth(i)
        out.append(its36.ascii_word((w.value if isinstance(w, T.Fix) else 0) & _W36))
        got += 5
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
        for j, c in enumerate(name[k : k + 5]):
            w |= (ord(c) & 0x7F) << (29 - 7 * j)
        acc ^= w
    if acc & (1 << 35):  # signed 36-bit dividend
        acc -= 1 << 36
    idx = acc % tablelen + _HDRLEN + 1
    if o != 4:  # function table: skip package table
        idx += uv.nth(o).value
    return T.Fix(idx)


def _era_date(t):
    """Epoch seconds -> the ITS disk-date word PDSKDATE decodes: year-1900 in
    <BITS 7 27>, month <BITS 4 23>, day <BITS 5 18>, 2*seconds-since-midnight
    in <BITS 18 0>.  Field order makes it chronologically monotonic, so the
    datfile freshness gate (DEF-CRDATE vs CRDATE) still just compares FIXes."""
    import time

    tm = time.localtime(t)
    secs = tm.tm_hour * 3600 + tm.tm_min * 60 + tm.tm_sec
    return (
        (((tm.tm_year - 1900) & 0o177) << 27)
        | (tm.tm_mon << 23)
        | (tm.tm_mday << 18)
        | (2 * secs & 0o777777)
    )


@subr("ICR")
def s_crdate(interp, args):
    """<CRDATE channel> — the open file's creation date (ITS RFDATE).  The
    host analog is the file's mtime, rendered as an ITS disk-date word -- the
    same unit as TDSKDATE, so nlup's datfile freshness gate (DEF-CRDATE vs
    CRDATE of the reopened source) works on pymdl-written libraries."""
    import os

    ch = args[0] if args else None
    path = getattr(ch, "_rpath", None) or getattr(ch, "_wpath", None)
    if path and os.path.isfile(path):
        return T.Fix(_era_date(os.stat(path).st_mtime))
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
    from .builtins2 import s_access
    from .channels import s_open
    from .io import s_read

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
        from .channels import s_close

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


def fixup_record(interp, name):
    """The ch19.9 fixup record for a pure-code block, out of MUDSAV;FIXUP FILE.

    The FBIN triad (ch19.8) is code file + SAV block + fixup record; the manual
    says the FBIN fixups are "in a fast internal format that looks like a
    UVECTOR of PRIMTYPE WORDs" -- the same format apply_fixups already takes
    from NBINs.  Measured against 9006255's own fixup.file (3CACS, release 55):
    the file carries the SAV directory layout but in 256-WORD blocks, and each
    record is [total-length][release][squoze][old,,loc1][locs...0]... with
    1-based locations absolute in the pure block (FINIS at loc 2 is the block's
    word 1, its TITLE's JRST FINIS).  Every symbol in the record is an
    interpreter symbol -- NO user-NEWTYPE entries -- so type-code agreement for
    user types rests on deterministic NEWTYPE allocation, not on fixups.
    Returns a UVECTOR starting at the release word, or None."""
    import os

    from .channels import _candidate_paths

    path = next(
        (
            pp
            for pp in _candidate_paths(interp, [T.String("MUDSAV;FIXUP FILE")])
            if os.path.isfile(pp)
        ),
        None,
    )
    if path is None:
        return None
    ws = _sav_words(interp, path)
    target = 0
    for c in name.upper().ljust(6)[:6]:
        target = (target << 6) | ((ord(c) - 0o40) & 0o77)
    for d in range(1, (ws[0] & 0o777777) + 1):
        base = (ws[d] & 0o777777) * 1024
        for k in range(ws[base] & 0o777777):
            if ws[base + 1 + 2 * k] == target:
                info = ws[base + 2 + 2 * k]
                st = (info & 0o777777) * 256
                ln = ws[st] & 0o777777
                return T.Uvector([T.Fix(w) for w in ws[st + 1 : st + ln]])
    return None


@subr("SAV-BLOCK")
def s_sav_block(interp, args):
    """<SAV-BLOCK name sav-spec> -- a pure-code block from an era SAV file
    (ch19.8/ch4.2: "a special large file that contains all currently-used
    pure code", the page-mapped backing of every FBIN's %<PCODE name offset>
    pointers).  Layout per DBMAIN's own newlf.mud (LOAD-DIRECTORY/SRCH-DIR):
    header word 0 is the 'directory' count, words 1..n their page numbers;
    a directory page is a count word then sorted (sixbit-fn1, info) pairs
    with info = length(7 bits at 28) | version(10 at 18) | start-block(18),
    lengths and starts in 1024-word blocks; the block is the GROUP-GLUEd
    concatenation of the package's code (ch6).  Returns the block as a
    #CODE UVECTOR for UNASSM, or #FALSE if the name is not there."""
    import os

    from .channels import _candidate_paths

    name = args[0].value if args and isinstance(args[0], T.String) else ""
    spec = [a for a in args[1:] if isinstance(a, T.String)]
    path = next((p for p in _candidate_paths(interp, spec) if os.path.isfile(p)), None)
    if path is None:
        return T.False_()
    ws = _sav_words(interp, path)
    target = 0
    for c in name.upper().ljust(6)[:6]:
        target = (target << 6) | ((ord(c) - 0o40) & 0o77)
    entry = None
    for d in range(1, (ws[0] & 0o777777) + 1):
        base = (ws[d] & 0o777777) * 1024
        cnt = ws[base] & 0o777777  # words of (name, info) entries
        for i in range(base + 1, min(base + 1 + cnt, len(ws) - 1), 2):
            if ws[i] == target:
                entry = ws[i + 1]  # last entry wins: highest release
    if entry is None:
        return T.False_()
    page = entry & 0o777777
    blocks = (entry >> 28) & 0x7F
    length = min(blocks * 1024, len(ws) - page * 1024)
    base = page * 1024
    code = T.Uvector(
        [T.Fix(w - (1 << 36) if w & (1 << 35) else w) for w in ws[base : base + length]]
    )
    code.type_name = "CODE"
    return code


@subr("ZERO")
def s_zero(interp, args):
    """<ZERO data-base addr len> -- zero *len* words of the database at word
    address *addr* (NLUPCRF; a SETZM/BLT loop over the CORBLK-mapped page in
    the era).  Returns the DATA-BASE."""
    db, addr, ln = args[0], args[1].value, args[2].value
    store = _db_words(_db_channel(db))
    while len(store) < addr + ln:
        store.append(T.Fix(0))
    for k in range(ln):
        store[addr + k] = T.Fix(0)
    return db


@subr("STR-BLT")
def s_str_blt(interp, args):
    """<STR-BLT uv string word-offset lenfield-offset> -- pack the STRING's
    characters five-per-word into the entry starting at *word-offset*, and
    deposit the character count into the LENGET field (<BITS 10 25>) of the
    word at *lenfield-offset* (NLUPCRF: the ILDB/IDPB blit loop plus the
    closing DPB).  Returns the UVECTOR."""

    uv, s = args[0], args[1]
    off = args[2].value
    lenoff = args[3].value
    text = s.value if isinstance(s, T.String) else str(s)
    nwords = (len(text) + 4) // 5
    for k in range(nwords):
        chunk = text[k * 5 : k * 5 + 5]
        w = 0
        for j, c in enumerate(chunk):
            w |= (ord(c) & 0x7F) << (29 - 7 * j)
        uv.set(off + 1 + k, _sfix(w))
    old = uv.nth(lenoff + 1)
    w = (old.value if isinstance(old, T.Fix) else 0) & _W36
    w = (w & ~(0x3FF << 25)) | ((len(text) & 0x3FF) << 25)
    uv.set(lenoff + 1, _sfix(w))
    return uv


@subr("MYIOT")
def s_myiot(interp, args):
    """<MYIOT buf channel [count]> -- raw block word I/O (NLUPCRF's IOT):
    on a read channel, fill *buf* with up to *count* (default: its length)
    words from the channel position and return the number read; on a write
    channel, write *count* words from *buf*.  Word positions ride the char
    position at five characters per word (the evacuated-text rendering)."""
    from .. import its36

    buf, ch = args[0], args[1]
    count = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else buf.length()
    count = min(count, buf.length())
    store = getattr(ch, "_era_store", None)
    if store is not None:  # era write channel: words in place
        pos = getattr(ch, "_wordpos", 0)
        for k in range(count):
            x = buf.nth(k + 1)
            while len(store) <= pos:
                store.append(T.Fix(0))
            store[pos] = _sfix(x.value if isinstance(x, T.Fix) else 0)
            pos += 1
        ch._wordpos = pos
        return T.Fix(count)
    if getattr(ch, "_wbuf", None) is not None:  # text write channel: render
        out = []
        for k in range(count):
            x = buf.nth(k + 1)
            out.append(its36.ascii_word((x.value if isinstance(x, T.Fix) else 0) & _W36))
        from .io import _emit

        _emit(interp, "".join(out), ch, display=True)
        return T.Fix(count)
    words = getattr(ch, "_era_words", None)  # era read channel: the REAL words
    if words is not None:  # (the 5-char rendering drops bit 0)
        pos = getattr(ch, "_filepos", 0)
        wp = pos // 5
        got = 0
        while got < count and wp < len(words):
            buf.set(got + 1, _sfix(words[wp]))
            got += 1
            wp += 1
        ch._filepos = wp * 5
        from .io import _sync_access

        _sync_access(ch)
        return T.Fix(got)
    data = getattr(ch, "_filedata", None)  # text channel: pack the rendering
    if data is None:
        return T.Fix(0)
    pos = getattr(ch, "_filepos", 0)
    got = 0
    while got < count and pos < len(data):
        chunk = data[pos : pos + 5]
        w = 0
        for j, c in enumerate(chunk):
            w |= (ord(c) & 0x7F) << (29 - 7 * j)
        buf.set(got + 1, _sfix(w))
        got += 1
        pos += 5
    ch._filepos = pos
    from .io import _sync_access

    _sync_access(ch)
    return T.Fix(got)


@subr("IDSKDATE")
@subr("TDSKDATE")
def s_dskdate(interp, args):
    """<TDSKDATE>/<IDSKDATE> -- the current date-time as a FIX (NLUPCRF /
    the ITS compiled twin; nlup's DSKDATE dispatches on the version), in the
    ITS disk-date layout so LIB-STAT's PDSKDATE prints LASTUP/LASTGC right."""
    import time

    from .builtins2 import pinned_dskdate

    pinned = pinned_dskdate(interp)  # one clock: a pinned date pins these too
    return T.Fix(pinned if pinned is not None else _era_date(time.time()))


class _WordBytes(T.Bytes):
    """A BYTES view PACKED INTO a UVECTOR's words -- what the era BYTER
    (CLR;NBYTER NBIN, a hand-crafted RSUBR) returned: <BYTER uvector> is a
    <BYTES 2 0> whose 18 two-bit bytes per word ARE the uvector's words, so
    writes through the view land in the vector (PDUMP builds new glue bits
    in an IUVECTOR through it).  Byte 1 is the HIGH field (bits 35-34)."""

    def __init__(self, uv, bits=2, byte_offset=0):
        self.uv = uv
        self.bits = bits
        self.per = 36 // bits
        self.offset = byte_offset  # in bytes, view()-advanced
        self.store = []  # _Seq protocol; unused
        self.byte_size = bits

    def length(self):
        return self.uv.length() * self.per - self.offset

    def nth(self, i):
        k = self.offset + i - 1
        w = self.uv.nth(k // self.per + 1).value & 0o777777777777
        sh = 36 - self.bits * (k % self.per + 1)
        return T.Fix((w >> sh) & ((1 << self.bits) - 1))

    def set(self, i, val):
        from .arith import wrap_fix

        k = self.offset + i - 1
        wi = k // self.per + 1
        w = self.uv.nth(wi).value & 0o777777777777
        sh = 36 - self.bits * (k % self.per + 1)
        mask = ((1 << self.bits) - 1) << sh
        v = (getattr(val, "value", 0) & ((1 << self.bits) - 1)) << sh
        self.uv.set(wi, T.Fix(wrap_fix((w & ~mask) | v)))

    def view(self, n):
        return _WordBytes(self.uv, self.bits, self.offset + n)

    @property
    def items(self):
        return [self.nth(i + 1) for i in range(max(0, self.length()))]


@subr("IBYTER")
def s_byter(interp, args):
    """<BYTER uvector> -- the 2-bit glue-bits BYTES view over a UVECTOR's
    words, sharing its storage (the era CLR;NBYTER helper RSUBR)."""
    uv = args[0]
    if not isinstance(uv, T._Seq):
        raise MDLError("BYTER needs a UVECTOR", uv)
    return _WordBytes(uv)


@subr("ILOC")
def s_iloc(interp, args):
    """<LOC object> -- the object's core address as a FIX (the BTB;LOC
    helper RSUBR).  Stable per-object stand-in addresses; SUBRFY plants
    them in rewritten code and entry tables."""
    tab = interp.__dict__.setdefault("_loc_tab", {})
    key = id(args[0]) if args else 0
    if key not in tab:
        # the LOC region sits at 0o360000, inside the persistent machine's
        # code span (which grows from 0o40000 toward _DATA_BASE); the code
        # loader caps itself below the lowest LOC-registered address, so
        # configurations that use LOC keep their old 0o360000 ceiling
        free = interp.__dict__.setdefault("_loc_free", [0o360000])
        tab[key] = free[0]
        interp.__dict__.setdefault("_loc_objs", {})[tab[key]] = args[0]
        try:
            extent = max(1, args[0].length())
        except Exception:
            extent = 1
        free[0] += extent + 8  # real extents: objects never overlap
    return T.Fix(tab[key])


@subr("ISUBRAD")
def s_subrad(interp, args):
    """<SUBRAD subr> -- the interpreter address of a SUBR (CLR;SUBRAD):
    answered from the release symbol table via the SUBR's name, else a
    stable stand-in like LOC."""
    o = args[0] if args else None
    nm = getattr(o, "name", None)
    if nm:
        # .squoze, not .system: SQUOZE/SQUOTA moved to their own module with
        # the alphabet and this import was left behind, so every <SUBRAD> of a
        # NAMED subr raised ImportError instead of answering.  It hid because
        # the fallback path (an unnamed argument) works and nothing in the
        # default suite calls it with a name -- found when it crashed five
        # probes of tools/era_refusals.py, which reported them as the ERA
        # refusing to compile.
        from .squoze import s_squota, s_squoze, subr_label

        # the release table is keyed by the era ASSEMBLY LABEL (RETURN is
        # MRETUR there, ASCII is GASCII), so try that first and the MDL name
        # after -- the same miss ATOSQ had.
        for cand in (subr_label(nm), nm):
            v = s_squota(interp, [s_squoze(interp, [T.String(cand)])])
            if isinstance(v, T.Fix):
                return v
    return s_iloc(interp, args)


@subr("ISBYTER")
def s_sbyter(interp, args):
    """<BYTER uvector> as SUBRFY's flavor wants it: a STRING whose k-th
    CHARACTER carries the 2-bit glue code (the walk <CHTYPE <1 str> FIX>
    yields the code; DECL (GLUESTR) STRING in subrfy.mud is the witness)."""
    uv = args[0]
    if not isinstance(uv, T._Seq):
        raise MDLError("BYTER needs a UVECTOR", uv)
    out = []
    for w in uv.items:
        v = (w.value if isinstance(w, T.Fix) else 0) & ((1 << 36) - 1)
        for k in range(18):
            out.append(chr((v >> (34 - 2 * k)) & 3))
    return T.String("".join(out))


@subr("SUBUV")
def s_subuv(interp, args):
    """<SUBUV uvector len> -- a fresh UVECTOR of the first *len* elements
    (the era CLR;NBYTER family's uvector-substring helper RSUBR)."""
    uv, n = args[0], args[1].value
    if not isinstance(uv, T._Seq):
        raise MDLError("SUBUV needs a UVECTOR", uv)
    return T.Uvector(list(uv.items[:n]))


@subr("IHASHER")
def s_hasher(interp, args):
    """<HASHER atom-or-string> -> WORD: the era hashing RSUBR, reimplemented
    from its own MDL-assembler source (muddle/hasher.ujil05): C starts as the
    FLOAT 3.1457's word; a STRING folds each character in by swapped-XOR
    (TSC) then rotates by the character's code; an ATOM folds each packed
    PNAME word in by swapped-XOR then rotates by 1."""
    o = args[0]
    _W = (1 << 36) - 1

    def swap(w):
        return ((w & 0o777777) << 18) | ((w >> 18) & 0o777777)

    def rot(w, n):
        n = ((n & 0o377) ^ 0o200) - 0o200  # hardware count, mod 256
        n %= 36
        return ((w << n) | (w >> (36 - n))) & _W

    c = T.float_to_word(3.1457)
    if getattr(o, "primtype", None) == "STRING" or isinstance(o, T.String):
        for ch in o.value:
            c = rot(c ^ swap(ord(ch)), ord(ch))
    elif isinstance(o, T.Atom):
        pn = o.name
        for k in range(0, len(pn) + 1, 5):  # ASCIZ: the NUL word counts
            w = 0
            for j, ch in enumerate(pn[k : k + 5]):
                w |= (ord(ch) & 0x7F) << (29 - 7 * j)
            c = rot(c ^ swap(w), 1)
    else:
        raise MDLError("HASHER needs an ATOM or STRING", o)
    return T.Fix(c - (1 << 36) if c & (1 << 35) else c).chtype("WORD")


@subr("IFIXMUNG")
def s_fixmung(interp, args):
    """<FIXMUNG rested-fixups delta> -- relocate a fixup UVECTOR's code
    offsets by *delta*, in place (the era helper GLUE FLOADs).  The argument
    starts at the RELEASE word; each record is [squoze+flags, addr,,offset,
    offset,,offset..., 0] (the format validated against squoze.tab55): the
    interpreter-address left half of the first word stays, every code-offset
    half shifts."""
    uv, delta = args[0], args[1].value
    if not isinstance(uv, T._Seq):
        raise MDLError("FIXMUNG needs a UVECTOR", uv)
    _H = 0o777777
    i = 2  # 1 = the release word
    n = uv.length()
    while i <= n:
        i += 1  # the squoze/flags word
        if i > n:
            break
        w = uv.nth(i).value & 0o777777777777
        uv.set(
            i,
            T.Fix(
                ((w & ~_H) | ((w + delta) & _H)) - (1 << 36)
                if w & (1 << 35)
                else (w & ~_H) | ((w + delta) & _H)
            ),
        )
        i += 1
        while i <= n:
            w = uv.nth(i).value & 0o777777777777
            if w == 0:
                i += 1
                break
            lh, rh = (w >> 18) & _H, w & _H
            lh = (lh + delta) & _H if lh else 0
            rh = (rh + delta) & _H if rh else 0
            nw = (lh << 18) | rh
            uv.set(i, T.Fix(nw - (1 << 36) if nw & (1 << 35) else nw))
            i += 1
    return uv


@subr("IMAKE-CODE")
def s_make_code(interp, args):
    """<MAKE-CODE size ocod syms qword> -- build the final glued #CODE
    vector (the era helper GLUE FLOADs): the concatenation of the OCOD
    chunks (a LIST of (length uvector) pairs -- the relocated per-RSUBR code,
    ending with the QCALL arglist), then the symbol words, then the
    QL,,POINT trailer word PDUMP reads lengths from."""
    size = args[0].value
    out = []
    if len(args) >= 4:
        for pair in getattr(args[1], "items", []):
            it = getattr(pair, "items", [])
            if len(it) >= 2:
                ln = it[0].value
                out.extend(list(it[1].items[:ln]))
        out.extend(list(getattr(args[2], "items", [])))
        out.append(args[3])
    if len(out) < size:
        out.extend(T.Fix(0) for _ in range(size - len(out)))
    return T.Uvector(out[:size]).chtype("CODE")


_SQTAB_CACHE = {}


def _sq_pairs(ws):
    """(squoze -> address) from the table's raw words, plus the type-code
    family the export prunes.  Shared by the file and the pymac data."""
    tab = {
        ws[k] & ((1 << 32) - 1): ws[k + 1]
        for k in range(0, len(ws) - 1, 2)
        if ws[k] & ((1 << 32) - 1)
    }
    # the type-code symbol family: interpreter MIDAS symbols pruned from
    # the export but present in the era in-core table.  Names and order
    # from muddle.mcr324's TYPMAK list (position = code); cross-checked
    # against mdlsave's validated codes (TUVEC 19, TOBLS 20, TVEC 21,
    # TCHSTR 38, TATOM 39) and the era-assembled hasher.nbin (TSTRING 46,
    # TWORD 70 octal).  TSTRING is the source alias for TCHSTR.
    typmak = (
        "TLOSE TFIX TFLOAT TCHRS TENTRY TSUBR TFSUBR TUNBOU TBIND"
        " TILLEG TTIME TLIST TFORM TSEG TEXPR TFUNAR TLOCL TFALSE"
        " TDEFER TUVEC TOBLS TVEC TCHAN TLOCV TTVP TBVL TTAG TPVP"
        " TLOCI TTP TSP TLOCS TPP TPLD TARGS TAB TTB TFRAME TCHSTR"
        " TATOM TLOCD TBYTE TENV TACT TASOC TLOCU TLOCS TLOCA TENTS"
        " TBS TPLDS TPC TINFO TNBS TBVLS TCSUBR TWORD TRSUBR TCODE"
        " TCLIST TBITS TSTORA TPICTU TSKIP TLINK TINTH THAND TLOCN"
        " TDECL TDISMI TDCLI TMENT TENTER TSPLIC TPCODE"
    ).split()
    for code, nm in list(enumerate(typmak)) + [(38, "TSTRING")]:
        v = 0
        for c in nm.ljust(6)[:6]:
            v = v * 40 + " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%".find(c)
        tab.setdefault(v, code)
    return tab


def _squoze_table(interp):
    """The interpreter symbol table (squoze -> address), served from
    MUDSAV;SQUOZE TAB55 -- the release's own export of its DDT symbols (the
    same table that validated the FIXUP records).  A site file-root copy wins;
    otherwise the copy shipped with the installation serves (a site's MDL
    always had its SQUOZE TAB alongside -- SQUOTA answering from it is what
    lets UNASSM and the assembler resolve interpreter symbols)."""
    import os

    from .channels import _candidate_paths

    path = next(
        (
            p
            for p in _candidate_paths(interp, [T.String("MUDSAV;SQUOZE TAB55")])
            if os.path.isfile(p)
        ),
        None,
    )
    if path is None:
        shipped = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "mdl",
            "mudsav",
            "squoze.tab55",
        )
        path = shipped if os.path.isfile(shipped) else None
    # No file anywhere: the installation's own copy is PYTHON now
    # (pymac/syms55.py), the last era binary converted rather than vendored.
    # A site file wins above; this is what a bare installation answers from.
    if path is None:
        key = ("<pymac/syms55>", 0)
        tab = _SQTAB_CACHE.get(key)
        if tab is None:
            from ..pymac import syms55

            ws = syms55.WORDS
            tab = _sq_pairs(ws)
            _SQTAB_CACHE[key] = tab
        return tab
    key = (path, os.path.getmtime(path))
    tab = _SQTAB_CACHE.get(key)
    if tab is None:
        from .. import its36

        tab = _sq_pairs(its36.decode(open(path, "rb").read()))
        _SQTAB_CACHE[key] = tab
    return tab


def populate_subr_addresses(interp):
    """Give each SUBR/FSUBR the address of its routine, from the release symbol
    table.  Appendix 1: a SUBR's data part IS that address, which is why its
    PRIMTYPE is WORD -- and CODING's assembler depends on it, taking <SET PART
    ,.TA> for an assigned ATOM and ORing the word into the instruction, so
    <MCALL 3 APPLY> carries APPLY's address.  A SUBR the exported table does not
    name simply keeps no word, and the assembler reports it as it always would.
    """
    CH = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"
    addrs = {}
    for sq, addr in _squoze_table(interp).items():
        v, name = sq, ""
        for _ in range(6):
            v, d = divmod(v, 40)
            name = CH[d] + name
        addrs[name.strip()] = addr & ((1 << 18) - 1)
    for (nm, _ob), val in list(interp.gvals.items()):
        if (
            getattr(val, "type_name", None) in ("SUBR", "FSUBR")
            and getattr(val, "word", None) is None
        ):
            # SQUOZE holds SIX characters, so the symbol for a longer SUBR name
            # is its truncation -- MOBLIST is MOBLIS in the table -- and the era
            # assembler looks it up the same way, <SQUOZE <SPNAME .ITM> 0 T>.
            a = addrs.get(nm)
            if a is None:
                a = addrs.get(nm[:6])
            if a is None:
                # some entries are labeled by an assembly LABEL, not the
                # SUBR's (truncated) name -- PRINTSTRING's is PSTRNG -- and
                # the MCALL dispatch's alias map already knows them; without
                # this, July 1977's TELL cannot assemble its
                # <MCALL 2 PRINTSTRING> (zork-player, 2026-08-29)
                from ..pdp10 import _MCALL_SUBRS

                for lbl, sub in _MCALL_SUBRS.items():
                    if sub == nm and lbl in addrs:
                        a = addrs[lbl]
                        break
            if a is not None:
                val.word = a


@subr("ISQUOTA")
def s_squota(interp, args):
    """<SQUOTA squoze-word> -> the symbol's address (FIX), or FALSE when the
    symbol isn't in the interpreter symbol table -- the era SQUOTA SUBR the
    assembler probes before falling back to GVALs."""
    w = getattr(args[0], "value", 0) & ((1 << 32) - 1)
    v = _squoze_table(interp).get(w)
    return T.Fix(v) if v is not None else T.False_()
