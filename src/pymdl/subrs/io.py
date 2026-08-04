"""Output SUBRs: PRINC PRIN1 PRINT CRLF TERPRI PRINTSTRING.

Output is overwhelmingly to the TTY (``interp.out``), but a SUBR can be handed an
explicit output CHANNEL (``<PRINC x .CH>``) or run with ``OUTCHAN`` rebound to
one; when that channel is an OPENed write-file (see subrs/system.OPEN) the text
is captured into the file's buffer and flushed on CLOSE.  This is what makes
LOG-OUT / RECORD logging write real files.
"""
from __future__ import annotations

from .. import types as T
from ..printer import unparse, princ
from .registry import subr


def _write_chan(interp, explicit):
    """The write-file channel (has ``_wbuf``) to target, or None for the TTY:
    an explicit channel arg wins, else the current OUTCHAN binding."""
    if explicit is not None and getattr(explicit, "_wbuf", None) is not None:
        return explicit
    for get in (lambda: interp.lval("OUTCHAN"), lambda: interp.gval("OUTCHAN")):
        try:
            ch = get()
        except Exception:
            continue
        if getattr(ch, "_wbuf", None) is not None:
            return ch
    return None


def _outchan(interp):
    """The active output CHANNEL (the OUTCHAN LVAL, else GVAL), or None."""
    for get in (lambda: interp.lval("OUTCHAN"), lambda: interp.gval("OUTCHAN")):
        try:
            ch = get()
        except Exception:
            continue
        if getattr(ch, "type_name", "") == "CHANNEL":
            return ch
    return None


def _track_column(ch, text):
    """Maintain the channel's current output column (slot 14, 1-indexed): a newline
    resets to 0, a TAB advances to the next 8-column stop, any other character is
    one column.  PPRINT/COLPP read <14 ch> to fit objects within <13 ch> (the line
    width), and INDENT-TO relies on TABs landing on 8-column boundaries."""
    if ch is None or not text:
        return
    cur = ch.nth(14)
    col = cur.value if isinstance(cur, T.Fix) else 0
    for c in text:
        if c == "\n":
            col = 0
        elif c == "\t":
            col = (col // 8 + 1) * 8
        else:
            col += 1
    try:
        ch.set(14, T.Fix(col))
    except Exception:
        pass


_CARET_KEEP = "\t\n\f\r"                    # format effectors pass through raw (11.4.2.3)


def _caretize(text):
    """Render ASCII control characters as caret notation ``^X`` for terminal output
    in non-display mode (ch11.8 / 11.4.2.3): C0 controls (except TAB/LF/FF/CR) and
    DEL become ``^`` + the control-shifted letter.  Fast-paths plain text."""
    if not any(c < " " or c == "\x7f" for c in text):
        return text
    out = []
    for c in text:
        o = ord(c)
        if o == 0x7f:
            out.append("^?")
        elif o < 0x20 and c not in _CARET_KEEP:
            out.append("^" + chr(o + 0x40))
        else:
            out.append(c)
    return "".join(out)


def _emit(interp, text, explicit=None, display=False):
    # keep the output column current for PPRINT/COLUMN (the channel actually
    # written to; an explicit CHANNEL arg wins, else the active OUTCHAN)
    _track_column(explicit if (explicit is not None
                  and getattr(explicit, "type_name", "") == "CHANNEL")
                  else _outchan(interp), text)
    if explicit is not None and getattr(explicit, "_net_sock", None) is not None \
            and getattr(explicit, "_net_mode", "") == "PRINT":
        try:
            explicit._net_sock.sendall(text.encode("latin-1"))
        except OSError:
            pass
        return
    if explicit is not None and getattr(explicit, "_int_write", None) is not None:
        from .. import eval as _ev          # INT channel: hand each char to its fn
        for c in text:
            _ev.apply_evaluated(interp, explicit._int_write, [T.Character(c)])
        return
    ch = _write_chan(interp, explicit)
    if ch is None:
        # the terminal (OUTCHAN -> interp.out): non-display conversion output shows
        # control chars as ^X (ch11.8); display mode (PRINC of a STRING) and file
        # output stay raw.  unparse/princ themselves stay raw, so serialization and
        # PRIN1-to-file round-trip unchanged.
        interp.out.write(text if display else _caretize(text))
        return
    buf, pos = ch._wbuf, ch._wpos          # write at the channel's position
    for c in text:
        if pos < len(buf):
            buf[pos] = c
        else:
            buf.append(c)
        pos += 1
    ch._wpos = pos
    _sync_access(ch)


def _sync_access(ch):
    """Keep CHANNEL slot 17 -- "access pointer for file-oriented devices"
    (ch11's channel table) -- current with the read/write position.  DFL/UN-DFL
    record <17 chn> to remember where a function's text begins and ends."""
    try:
        pos = ch._wpos if getattr(ch, "_wbuf", None) is not None \
            else getattr(ch, "_filepos", 0)
        if ch.length() >= 17:
            ch.set(17, T.Fix(pos))
    except Exception:
        pass


def _chan_arg(args, i):
    return args[i] if len(args) > i and isinstance(args[i], T.Object) \
        and getattr(args[i], "type_name", "") == "CHANNEL" else None


def _render(interp, fn, obj):
    """Render obj to text via fn (princ/unparse) with PRINTTYPE dispatch enabled --
    so a TYPE's custom print ``how`` runs (ch6.4.4).  Reentrant (saves/restores)."""
    from .. import printer as _P
    prev = _P._PRINT_INTERP
    _P._PRINT_INTERP = interp
    try:
        return fn(obj)
    finally:
        _P._PRINT_INTERP = prev


@subr("PRINC")
def s_princ(interp, args):
    # PRINC of a STRING is "display mode" (raw control chars, ch11.8); PRINC of a
    # CHARACTER or other object is non-display -> its control chars caret-note.
    display = getattr(args[0], "primtype", None) == T.STRING_PT
    _emit(interp, _render(interp, princ, args[0]), _chan_arg(args, 1), display=display)
    return args[0]


@subr("PRIN1")
def s_prin1(interp, args):
    _emit(interp, _render(interp, unparse, args[0]), _chan_arg(args, 1))
    return args[0]


@subr("PRINT")
def s_print(interp, args):
    _emit(interp, "\n" + _render(interp, unparse, args[0]) + " ", _chan_arg(args, 1))
    return args[0]


# Ampersand printing (docs/mdl-environment 3.1.3): print an object on a SINGLE
# line, `&` analogous to PRINT and `&1` to PRIN1.  The real PP-package version
# abbreviates big objects with `&` markers; this minimal builtin prints in full
# on one line (collapsing newlines), which is what TRACE needs for arg/value
# display -- PPRINT can override these with the abbreviating version when loaded.
@subr("&1")
def s_amp1(interp, args):
    _emit(interp, unparse(args[0]).replace("\n", " "), _chan_arg(args, 1))
    return args[0]


@subr("&")
def s_amp(interp, args):
    _emit(interp, "\n" + unparse(args[0]).replace("\n", " ") + " ", _chan_arg(args, 1))
    return args[0]


@subr("PRINTSTRING")
def s_printstring(interp, args):
    """<PRINTSTRING str [channel] [count]> — write (up to count chars of) str."""
    s = args[0]
    if not isinstance(s, T.String):
        s = T.String(princ(s))
    n = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else len(s.value)
    _emit(interp, s.value[:n], _chan_arg(args, 1), display=True)   # a STRING: display/raw
    return s


def _fill_buf(buf, chunk):
    """Write chunk into a STRING buffer in place, growing backing store if needed
    (preserve length so the parser's <REST buf n> BACK walk still has room)."""
    if isinstance(buf, T.String):
        need = buf.offset + len(chunk)
        if len(buf.store) < need:
            buf.store.extend(" " * (need - len(buf.store)))
        for i, ch in enumerate(chunk):
            buf.store[buf.offset + i] = ch


def _readstring_file(buf, ch, data, arg):
    """<READSTRING buf file-channel COUNT|BREAKCHARS> reading from an OPENed file
    (FILE-TO-TTY): COUNT (FIX) reads that many chars; a STRING of break chars
    reads up to and including the first break char, the buffer length, or EOF."""
    pos = ch._filepos
    n = len(data)
    buflen = len(buf.value) if isinstance(buf, T.String) else 200
    if pos >= n:
        ch._eof = True
        return T.Fix(0)
    if isinstance(arg, T.Fix):
        take = min(arg.value, buflen, n - pos)
        chunk = data[pos:pos + take]
        ch._eof = take < arg.value          # ran out before the requested count
    elif isinstance(arg, T.String):
        breaks = set(arg.value)
        end = pos
        found = False
        while end < n and (end - pos) < buflen:
            if data[end] in breaks:
                found = True
                break                        # stop AT the break char -- leave it in
            end += 1                         # the input, and don't store it (ch11.4.1.2)
        chunk = data[pos:end]                # excludes the break char
        ch._eof = not found and end >= n     # EOF reached before a break char
    else:
        chunk = data[pos:pos + min(buflen, n - pos)]
        ch._eof = pos + len(chunk) >= n
    ch._filepos = pos + len(chunk)
    _sync_access(ch)
    _fill_buf(buf, chunk)
    return T.Fix(len(chunk))


def _readstring_sty(buf, sty, arg):
    """<READSTRING buf sty-channel COUNT|BREAKCHARS> from an STY pseudo-terminal:
    like the file case, but reading also stops when the queue empties -- i.e. when
    <READCHR> would return -1 (ch11.8) -- rather than at a file EOF."""
    buflen = len(buf.value) if isinstance(buf, T.String) else 200
    if isinstance(arg, T.Fix):
        take = min(arg.value, buflen, len(sty))
    elif isinstance(arg, T.String):
        breaks = set(arg.value)
        take = 0
        while take < buflen and take < len(sty) and sty[take] not in breaks:
            take += 1                        # stop AT the break char (left in input)
    else:
        take = min(buflen, len(sty))
    chunk = "".join(sty[:take])
    del sty[:take]
    _fill_buf(buf, chunk)
    return T.Fix(len(chunk))


@subr("READSTRING")
def s_readstring(interp, args):
    """<READSTRING buffer channel breakchars [eof-routine]> — read into the STRING
    buffer; return the number of characters read.

    The value is always the CHARACTER COUNT (a FIX), as with ``READB`` (ch11.4.1).
    The optional eof-routine is a side-effect hook -- like READB's, "a call to
    ERROR by default" -- fired only on an *attempt to read when already at EOF*
    (nothing left to read), not on the partial read that first reaches EOF.  If
    it returns normally, READSTRING still returns the count; a non-local exit
    (e.g. ``'<RETURN>``) leaves through it.  Returning the eof-routine's *value*
    would wrongly store a non-FIX where callers expect the count (e.g. MAT's
    FILL-BUFFER, whose eof-routine ``'<PUT .BUF 6 T>`` yields the buffer).
    """
    buf = args[0]
    ch = args[1] if len(args) > 1 else None
    sty = getattr(ch, "_sty", None)
    if sty is not None:
        return _readstring_sty(buf, sty, args[2] if len(args) > 2 else None)
    data = getattr(ch, "_filedata", None)
    if data is not None:
        eof_routine = args[3] if len(args) > 3 else None
        if ch._filepos >= len(data):            # already at EOF: nothing to read
            ch._eof = True
            if eof_routine is not None:         # side effect / possible non-local exit
                from .. import eval as _ev
                _ev.evaluate(interp, eof_routine)
            return T.Fix(0)
        return _readstring_file(buf, ch, data, args[2] if len(args) > 2 else None)
    line = interp._read_line()
    _fill_buf(buf, line)
    return T.Fix(len(line))


@subr("READ")
def s_read(interp, args):
    """<READ [channel] [eof-routine] ...> — read one MDL object (ch11).  From an
    OPENed file channel, parse the next object and advance past it; at EOF apply
    the eof-routine if given, else return #FALSE.  Otherwise read one object from
    the next line of TTY/scripted input."""
    from ..reader import Reader, read as _read1
    # inside a read-table macro-character routine, <READ> continues from the
    # active reader's stream (ch17.1.3.1) -- e.g. <LIST COLON <READ>>
    ar = getattr(interp, "_active_reader", None)
    if ar is not None and not args:
        return ar.read()
    ch = args[0] if args else None
    # fullest call <READ channel eof-routine look-up read-table:vector> (ch11.3):
    # the 3rd arg is the OBLIST (or LIST of OBLISTs) to read against, the 4th a
    # VECTOR read-table to use for this call (ch17.1.3.1).
    rt = args[3] if len(args) > 3 and isinstance(args[3], T._Seq) else None
    lookup = args[2] if len(args) > 2 else None
    path = None                                 # an explicit OBLIST path for this read
    if lookup is not None and getattr(lookup, "type_name", "") == "OBLIST":
        path = T.List([lookup])
    elif (isinstance(lookup, T._Seq) and getattr(lookup, "type_name", "") == "LIST"
          and getattr(lookup, "items", None)):
        path = lookup
    bound = False
    if path is not None:                        # bind .OBLIST so atoms read intern there
        interp.bind("OBLIST", path); bound = True
    try:
        data = getattr(ch, "_filedata", None)
        if data is not None:
            r = Reader(data, interp, read_table=rt)
            r.i = ch._filepos
            while True:
                try:
                    r._skip_ws()
                except Exception:
                    pass
                if r.i >= len(data):
                    ch._filepos = r.i
                    _sync_access(ch)
                    if len(args) > 1:
                        from .. import eval as _ev
                        return _ev.evaluate(interp, args[1])
                    return T.False_()
                # a read-macro returning an (empty) SPLICE -- e.g. ZAP's
                # FLUSH-COMMENT for a ';' comment -- contributes no object: skip it
                # and read the next, rather than handing the SPLICE back to <READ>
                # (mirrors the structure reader's _read_element, ch17.1.3.1).
                c0 = data[r.i]
                me = r._macro_entry(c0)
                from_macro = me is not None and me[0] == "apply"
                obj = r.read()
                if from_macro and getattr(obj, "type_name", None) == "SPLICE":
                    if not obj.items:
                        continue                  # empty splice: read the next object
                    obj = obj.items[0]            # non-empty: the first spliced object
                # ch13: a top-level comment FOLLOWING the object is PUT on the
                # CHANNEL (removed if none), so a reader can look for it after each
                # READ.  Look ahead past trailing whitespace -- which consumes and
                # captures a following top-level comment -- but only keep the
                # advanced position when a comment was actually there, so a plain
                # <READ> doesn't otherwise swallow inter-object whitespace.
                after_obj = r.i
                r.top_comment = None
                try:
                    r._skip_ws()
                except Exception:
                    pass
                if r.top_comment is None:
                    r.i = after_obj
                ch._filepos = r.i
                _sync_access(ch)
                from .assoc import putprop
                from ..reader import _COMMENT_ATOM   # canonical, un-interned indicator
                putprop(interp, ch, _COMMENT_ATOM, r.top_comment)
                return obj
        line = interp._read_line()
        return _read1(line) if line else T.False_()
    finally:
        if bound:
            interp.unbind("OBLIST")


def _read_char(interp, args, peek):
    """Next character of a channel.  From an OPENed file channel, read (and unless
    ``peek``, consume) the next byte; at EOF apply the eof-routine if given, else
    #FALSE.  From the TTY (our input is line-buffered, read whole by READSTRING)
    return the line-terminator stub the parser's READCHRs expect."""
    ch = args[0] if args else None
    # Inside a read-macro, <READ> continues from the active reader (see s_read);
    # so must READCHR/NEXTCHR/TYI with no channel -- a macro that scans the input
    # with <READCHR> reads from the same cursor (consuming, or peeking for NEXTCHR)
    # instead of getting an endless newline stub (ch17.1.3 read-macros).
    if ch is None:
        ar = getattr(interp, "_active_reader", None)
        if ar is not None:
            if ar.i >= ar.n:                 # EOF: eof-routine if given, else #FALSE
                if len(args) > 1:
                    from .. import eval as _ev
                    return _ev.evaluate(interp, args[1])
                return T.False_()
            c = ar.s[ar.i]
            if not peek:
                ar.i += 1
            return T.Character(c)
    sock = getattr(ch, "_net_sock", None)
    if sock is not None and getattr(ch, "_net_mode", "") == "READ":
        buf, pos = getattr(ch, "_netbuf", ""), getattr(ch, "_netpos", 0)
        if pos >= len(buf):
            try:
                data = sock.recv(4096)
            except OSError:
                data = b""
            if not data:                     # connection closed -> EOF
                if len(args) > 1:
                    from .. import eval as _ev
                    return _ev.evaluate(interp, args[1])
                return T.False_()
            buf = buf + data.decode("latin-1"); ch._netbuf = buf
        if not peek:
            ch._netpos = pos + 1
        return T.Character(buf[pos])
    fn = getattr(ch, "_int_read", None)
    if fn is not None:                       # INT channel: a function yields chars
        from .. import eval as _ev
        if peek:
            if getattr(ch, "_int_peek", None) is None:
                ch._int_peek = _ev.apply_evaluated(interp, fn, [])
            return ch._int_peek
        if getattr(ch, "_int_peek", None) is not None:
            c = ch._int_peek; ch._int_peek = None; return c
        return _ev.apply_evaluated(interp, fn, [])
    sty = getattr(ch, "_sty", None)
    if sty is not None:                      # STY pseudo-terminal (ch11.8)
        if not sty:                          # no input queued -> FIX -1, not eof/block
            return T.Fix(-1)
        return T.Character(sty[0] if peek else sty.pop(0))
    data = getattr(ch, "_filedata", None)
    if data is not None:
        pos = ch._filepos
        if pos >= len(data):
            if len(args) > 1:
                from .. import eval as _ev
                return _ev.evaluate(interp, args[1])
            return T.False_()
        if not peek:
            ch._filepos = pos + 1
            _sync_access(ch)
        return T.Character(data[pos])
    return T.Character("\n")


@subr("READCHR")
def s_readchr(interp, args):
    """<READCHR channel [eof]> — read and consume the next character (ch11.1.1.2)."""
    return _read_char(interp, args, peek=False)


@subr("NEXTCHR")
def s_nextchr(interp, args):
    """<NEXTCHR channel [eof]> — the next character WITHOUT consuming it (ch11.1.1.3)."""
    return _read_char(interp, args, peek=True)


def _is_terminal_chan(ch):
    """True if ch is the terminal input channel (no file/INT/NET backing) or None."""
    if ch is None:
        return True
    return not any(getattr(ch, a, None) is not None
                   for a in ("_filedata", "_int_read", "_net_sock"))


@subr("TYI")
def s_tyi(interp, args):
    """<TYI [channel] [eof]> — read one CHARACTER immediately, without waiting for
    ESC (ch11.8.3).  In an interactive session the listener has put the tty in
    cbreak, so read a raw key from it directly; otherwise (batch/piped input, an
    explicit non-terminal channel, or inside a read-macro) fall back to READCHR."""
    fd = getattr(interp, "_tty_fd", None)
    ch = args[0] if args else None
    if (fd is not None and _is_terminal_chan(ch)
            and getattr(interp, "_active_reader", None) is None):
        pb = interp.__dict__.get("_tty_pushback")
        if pb:                                   # a char the eval-poll read ahead
            return T.Character(chr(ord(pb.pop(0)) & 0x7f))
        import os
        try:
            b = os.read(fd, 1)
        except OSError:
            b = b""
        if not b:                                # EOF on the tty
            if len(args) > 1:
                from .. import eval as _ev
                return _ev.evaluate(interp, args[1])
            return T.False_()
        return T.Character(chr(b[0] & 0x7f))
    return _read_char(interp, args, peek=False)


@subr("LOAD")
def s_load(interp, args):
    """<LOAD channel [oblist]> — READ and EVAL every object remaining on the
    channel, until end-of-file; returns "DONE" (ch11.7.1)."""
    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if data is None:
        return T.String("DONE")
    from ..reader import Reader
    from .. import eval as _ev
    r = Reader(data, interp); r.i = ch._filepos
    while True:
        try:
            r._skip_ws()
        except Exception:
            break
        if r.i >= len(data):
            break
        try:
            obj = r.read()
        except Exception:
            break
        ch._filepos = r.i
        _sync_access(ch)
        _ev.evaluate(interp, obj)
    ch._filepos = len(data)
    _sync_access(ch)
    return T.String("DONE")


def _bound_chan(interp, name):
    for get in (lambda: interp.lval(name), lambda: interp.gval(name)):
        try:
            return get()
        except Exception:
            continue
    return None


@subr("FILECOPY")
def s_filecopy(interp, args):
    """<FILECOPY input output> — copy characters from input to output until EOF on
    input (closing input); returns the count copied.  Defaults: ,INCHAN / ,OUTCHAN
    (ch11.7.6)."""
    inp = args[0] if len(args) > 0 else _bound_chan(interp, "INCHAN")
    out = args[1] if len(args) > 1 else _bound_chan(interp, "OUTCHAN")
    data = getattr(inp, "_filedata", None)
    if data is None:
        return T.Fix(0)
    chunk = data[inp._filepos:]
    inp._filepos = len(data)
    # FILECOPY reproduces file bytes verbatim -> raw, even to the terminal
    _emit(interp, chunk, out if getattr(out, "_wbuf", None) is not None else None,
          display=True)
    from .system import s_close
    s_close(interp, [inp])
    return T.Fix(len(chunk))


@subr("GC-DUMP")
def s_gc_dump(interp, args):
    """<GC-DUMP object channel> — dump an object to a channel for later GC-READ.

    On a BINARY channel (OPEN "PRINTB") a PRIMTYPE BYTES is written as its raw
    element bytes -- the PDP-10 binary GC-DUMP for the one case the toolchain
    relies on: ZAP dumping the assembled byte-size-8 image to a ``.ZIP``, which
    yields a real Z-machine file (not the printed ``#8 {..}`` text).  Otherwise --
    a text channel, or a structured object we can't lay out in the historical
    binary format -- it uses pymdl-native textual serialization (UNPARSE), which
    round-trips any legible object via GC-READ (ch11.5.1), e.g. save-game state
    dumped to a PRINTB channel and RESTOREd with GC-READ."""
    obj = args[0] if args else T.False_()
    ch = args[1] if len(args) > 1 else None
    target = ch if getattr(ch, "_wbuf", None) is not None else None
    if getattr(ch, "_binary", False) and isinstance(obj, T.Bytes):
        raw = "".join(chr(x.value & 0xff) for x in obj.items if isinstance(x, T.Fix))
        _emit(interp, raw, target)
    else:
        _emit(interp, unparse(obj) + " ", target)
    return obj


@subr("GC-READ")
def s_gc_read(interp, args):
    """<GC-READ channel eof> — read one object dumped by GC-DUMP (ch11.5.2).

    The inverse of GC-DUMP: on a BINARY channel (OPEN "READB") it reads the raw
    bytes back into a byte-size-8 BYTES -- what ZIP does to load the .ZIP image
    ZAP wrote with binary GC-DUMP.  On a text channel it reads one object with
    textual READ, round-tripping GC-DUMP's UNPARSE (e.g. save-game state)."""
    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if getattr(ch, "_binary", False) and data is not None:
        raw = data[ch._filepos:]
        ch._filepos = len(data)
        _sync_access(ch)
        if not raw and len(args) > 1:              # nothing left: apply the eof arg
            from .. import eval as _ev
            return _ev.evaluate(interp, args[1])
        return T.Bytes([T.Fix(ord(c) & 0xff) for c in raw], byte_size=8)
    return s_read(interp, args)


@subr("READB")
def s_readb(interp, args):
    """<READB channel uvector ...> — binary read: fill UVECTOR with successive
    byte codes from the channel; return the count actually read (ch11.4.1.1)."""
    ch = args[0] if args else None
    uv = args[1] if len(args) > 1 else None
    data = getattr(ch, "_filedata", None)
    if data is None or not isinstance(uv, T._Seq):
        return T.Fix(0)
    pos, got = ch._filepos, 0
    for i in range(1, uv.length() + 1):
        if pos >= len(data):
            break
        uv.set(i, T.Fix(ord(data[pos]))); pos += 1; got += 1
    ch._filepos = pos
    _sync_access(ch)
    return T.Fix(got)


@subr("PRINTB")
def s_printb(interp, args):
    """<PRINTB channel uvector> — binary write: emit each FIX of UVECTOR as a byte
    to the channel; return the UVECTOR (ch11.4.2.1)."""
    ch = args[0] if args else None
    uv = args[1] if len(args) > 1 else (args[0] if args else None)
    target = ch if getattr(ch, "_wbuf", None) is not None else None
    if isinstance(uv, T._Seq):
        s = "".join(chr(x.value & 0xff) for x in uv.items if isinstance(x, T.Fix))
        _emit(interp, s, target)
    return uv if uv is not None else T.False_()


@subr("CRLF")
def s_crlf(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0))        # <CRLF [channel]>
    return T.Atom("T")


@subr("TERPRI")
def s_terpri(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0))
    return T.False_()                  # 11.1.2.4: TERPRI returns #FALSE () (CRLF returns T)
