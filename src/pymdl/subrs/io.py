"""Output SUBRs: PRINC PRIN1 PRINT CRLF TERPRI PRINTSTRING.

Output is overwhelmingly to the TTY (``interp.out``), but a SUBR can be handed an
explicit output CHANNEL (``<PRINC x .CH>``) or run with ``OUTCHAN`` rebound to
one; when that channel is an OPENed write-file (see subrs/system.OPEN) the text
is captured into the file's buffer and flushed on CLOSE.  This is what makes
LOG-OUT / RECORD logging write real files.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from ..printer import princ, unparse
from .registry import subr


def eof_action(interp, ch, args, i):
    """11.3: what an input SUBR returns at end of file -- the explicit
    eof-routine argument (args[i]) EVALed, else the CHANNEL's own slot 13,
    "the value ... used by default is a call to ERROR"; the CHANNEL has been
    CLOSEd by the time it is evaluated."""
    from .. import eval as _ev

    if len(args) > i:
        return _ev.evaluate(interp, args[i])
    routine = None
    if ch is not None:
        try:
            routine = ch.nth(13)
        except Exception:
            routine = None
    from .channels import s_close

    if ch is not None:
        try:
            s_close(interp, [ch])
        except Exception:
            pass
    if routine is not None and not isinstance(routine, T.Fix):
        return _ev.evaluate(interp, routine)
    raise MDLError("END-OF-FILE", ch if ch is not None else T.False_())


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
    """Maintain the channel's current output position: slot 14 the column
    (a newline resets to 0, a TAB advances to the next 8-column stop, any other
    character is one column), slot 16 the current line number on the page
    (bumped per newline, wrapping at slot 15's lines-per-page), and slot 17 the
    access pointer -- the 55's own ,OUTCHAN carries all three
    (`... 80 3 24 17 967 10 ""`, 11.2.8.1).  PPRINT/COLPP read <14 ch> to fit
    objects within <13 ch>, and INDENT-TO relies on TABs landing on 8-column
    boundaries."""
    if ch is None or not text:
        return
    cur = ch.nth(14)
    col = cur.value if isinstance(cur, T.Fix) else 0
    lines = 0
    for c in text:
        if c == "\n":
            col = 0
            lines += 1
        elif c == "\t":
            col = (col // 8 + 1) * 8
        else:
            col += 1
    try:
        ch.set(14, T.Fix(col))
        if lines:
            page = ch.nth(15)
            page = page.value if isinstance(page, T.Fix) else 0
            ln = ch.nth(16)
            ln = (ln.value if isinstance(ln, T.Fix) else 0) + lines
            ch.set(16, T.Fix(ln % page if page > 0 else ln))
        ptr = ch.nth(17)
        if isinstance(ptr, T.Fix):
            ch.set(17, T.Fix(ptr.value + len(text)))
    except Exception:
        pass


_CARET_KEEP = "\t\n\f\r"  # format effectors pass through raw (11.4.2.3)


def _caretize(text):
    """Render ASCII control characters as caret notation ``^X`` for terminal output
    in non-display mode (ch11.8 / 11.4.2.3): C0 controls (except TAB/LF/FF/CR) and
    DEL become ``^`` + the control-shifted letter.  Fast-paths plain text."""
    if not any(c < " " or c == "\x7f" for c in text):
        return text
    out = []
    for c in text:
        o = ord(c)
        if o == 0x7F:
            out.append("^?")
        elif o < 0x20 and c not in _CARET_KEEP:
            out.append("^" + chr(o + 0x40))
        else:
            out.append(c)
    return "".join(out)


def _int_fn(ch, attr):
    """The function an internal CHANNEL reads from / writes to: element 19,
    "sink for an internal CHANNEL" (11.2.8), which the 55 lets you replace
    live -- <PUT .C 19 ,ASCII> makes the next READCHR call ASCII.  The Python
    attribute is the fallback, and the marker that says this IS an INT
    channel."""
    try:
        v = ch.nth(19)
    except Exception:
        v = None
    if v is not None and T.is_applicable(v):
        return v
    return getattr(ch, attr, None)


def _transcripts(ch):
    """11.2.8: a CHANNEL's element -1 (``<NTH <TOP ch> 1>``) may hold a LIST
    of CHANNELs -- "anything input or output on the original CHANNEL is
    output on these CHANNELs".

    This sits in the output hot path, so it reads the slot straight out of the
    store (a CHANNEL is a view at offset 2 of its 21-element store) and gets
    out on the usual empty-LIST case without allocating a <TOP>."""
    st = getattr(ch, "store", None)
    if st is None:
        return ()
    off = getattr(ch, "offset", 0)
    if off < 2:
        return ()
    slot = st[off - 2]
    items = getattr(slot, "items", None)
    if not items or getattr(slot, "type_name", None) != "LIST":
        return ()
    return [c for c in items if getattr(c, "type_name", None) == "CHANNEL" and c is not ch]


def _emit(interp, text, explicit=None, display=False):
    out = _emit1(interp, text, explicit, display)
    for t in _transcripts(explicit if explicit is not None else _outchan(interp)):
        _emit1(interp, text, t, display)  # the transcript copy
    return out


def _emit1(interp, text, explicit=None, display=False):
    # keep the output column current for PPRINT/COLUMN (the channel actually
    # written to; an explicit CHANNEL arg wins, else the active OUTCHAN)
    _track_column(
        explicit
        if (explicit is not None and getattr(explicit, "type_name", "") == "CHANNEL")
        else _outchan(interp),
        text,
    )
    if (
        explicit is not None
        and getattr(explicit, "_net_sock", None) is not None
        and getattr(explicit, "_net_mode", "") == "PRINT"
    ):
        try:
            explicit._net_sock.sendall(text.encode("latin-1"))
        except OSError:
            pass
        return
    if explicit is not None and getattr(explicit, "_int_write", None) is not None:
        from .. import eval as _ev  # INT channel: hand each char to its fn

        for c in text:
            _ev.apply_evaluated(interp, _int_fn(explicit, "_int_write"), [T.Character(c)])
        return
    ch = _write_chan(interp, explicit)
    if ch is None:
        # the terminal (OUTCHAN -> interp.out): non-display conversion output shows
        # control chars as ^X (ch11.8); display mode (PRINC of a STRING) and file
        # output stay raw.  unparse/princ themselves stay raw, so serialization and
        # PRIN1-to-file round-trip unchanged.
        interp.out.write(text if display else _caretize(text))
        return
    buf, pos = ch._wbuf, ch._wpos  # write at the channel's position
    if getattr(ch, "_binary", False) and "\n" in text:
        text = text.replace("\n", "\r\n")  # era files are CRLF in-word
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
        pos = ch._wpos if getattr(ch, "_wbuf", None) is not None else getattr(ch, "_filepos", 0)
        if ch.length() >= 17:
            ch.set(17, T.Fix(pos))
    except Exception:
        pass


def _chan_arg(args, i, who=None):
    """The optional CHANNEL argument at position *i*, else None (the current
    OUTCHAN/INCHAN).  Given *who*, a non-CHANNEL there is the 55's own error:
    MDL 55 (2026-08-16) answers BAD-CHANNEL PRIN1 / PRINC / PRINT / TERPRI /
    CRLF / READ, where pymdl used to ignore the argument and print anyway."""
    if len(args) <= i:
        return None
    a = args[i]
    if isinstance(a, T.Object) and getattr(a, "type_name", "") == "CHANNEL":
        return a
    if who is not None:
        e = MDLError("BAD-CHANNEL", T.Atom(who))
        e._era_args = [T.Atom("BAD-CHANNEL", "ERRORS"), T.Atom(who)]
        raise e
    return None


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


# --- NBIN writing (ch19.8): compiled RSUBRs printed on a binary channel ----
# GROUP-DUMP's compiled path opens its output "PRINTB" and PRINTs each
# <SETG name '#RSUBR ...> form; the era printer emits the RSUBR as a ^C
# binary portion -- the exact stream Reader._read_nbin_rsubr consumes:
# ^C (pad to word boundary), [N][N code words], the RSUBR vector as TEXT
# with 0 in the code slot, (pad) [L][L fixup words, release first].  The
# channel's _wbuf carries chars AND raw word ints; its36.pack_stream packs
# the mixture at CLOSE/BUFOUT.

_W36 = (1 << 36) - 1


def _rsubr_with_code(obj):
    return (
        getattr(obj, "type_name", None) in T._RSUBR_TYPES
        and isinstance(obj, T._Seq)
        and obj.items
        and getattr(obj.items[0], "type_name", None) == "CODE"
    )


def _contains_rsubr_code(obj, depth=0):
    if depth > 6:
        return False
    if _rsubr_with_code(obj):
        return True
    if isinstance(obj, T._Seq) and getattr(obj, "type_name", None) in ("FORM", "LIST", "VECTOR"):
        return any(_contains_rsubr_code(x, depth + 1) for x in obj.items)
    return False


def _nbin_charpos(ch):
    return sum(5 if isinstance(x, int) else 1 for x in ch._wbuf)


def _nbin_pad(ch, c):
    while _nbin_charpos(ch) % 5:
        ch._wbuf.append(c)
    ch._wpos = len(ch._wbuf)


def _emit_nbin_obj(interp, obj, ch):
    """Render obj into a binary channel's stream, RSUBRs as binary portions."""
    if _rsubr_with_code(obj):
        code = obj.items[0]
        # era protocol (reader.mcr342 RRSUBR): the ^C lives in a word whose
        # LOW BIT IS SET -- "SEE IF FLAG SAYS START OF RSUBR" is TRNN C,1 --
        # and an UNflagged ^C is the EOF idiom instead.  Match the era files:
        # pad text to a fresh word, then one raw word of ^C + four spaces
        # with the flag bit.
        _nbin_pad(ch, " ")
        ch._wbuf.append((3 << 29) | (0o40 << 22) | (0o40 << 15) | (0o40 << 8) | (0o40 << 1) | 1)
        ch._wbuf.append(code.length())
        ch._wbuf.extend((x.value if isinstance(x, T.Fix) else 0) & _W36 for x in code.items)
        ch._wpos = len(ch._wbuf)
        # the textual vector tail, code slot a 0 placeholder; reference-vector
        # items (%<TYPE-C ...> and kin) re-evaluate on READ, as in the era
        tail = T.Vector([T.Fix(0)] + list(obj.items[1:]))
        _emit(interp, _render(interp, unparse, tail), ch)
        _nbin_pad(ch, " ")
        from .assoc import getprop

        fx = getprop(interp, obj, T.Atom("RSUBR"))
        if fx is not None and isinstance(fx, T._Seq) and fx.items:
            ch._wbuf.append(fx.length() & _W36)
            ch._wbuf.extend((x.value if isinstance(x, T.Fix) else 0) & _W36 for x in fx.items)
        else:
            ch._wbuf.extend((1, 55))  # no fixups: length + release
        ch._wpos = len(ch._wbuf)
        return
    tn = getattr(obj, "type_name", None)
    if (
        tn == "FORM"
        and isinstance(obj, T._Seq)
        and len(obj.items) == 2
        and getattr(obj.items[0], "name", None) == "QUOTE"
    ):
        _emit(interp, "'", ch)
        _emit_nbin_obj(interp, obj.items[1], ch)
        return
    if isinstance(obj, T._Seq) and tn in ("FORM", "LIST", "VECTOR") and _contains_rsubr_code(obj):
        op, cl = {"FORM": ("<", ">"), "LIST": ("(", ")"), "VECTOR": ("[", "]")}[tn]
        _emit(interp, op, ch)
        for k, it in enumerate(obj.items):
            if k:
                _emit(interp, " ", ch)
            _emit_nbin_obj(interp, it, ch)
        _emit(interp, cl, ch)
        return
    _emit(interp, _render(interp, unparse, obj), ch)


def _native_code_slot(obj, depth=0):
    """The name of a NATIVELY compiled RSUBR inside obj, or None.

    ch19.8's dump writes an RSUBR's code as WORDS -- `_rsubr_with_code` above
    is that case.  pycomp's code slot is a Python callable, which has no
    words, so it fell through to the text path and printed as `#SUBR NAME`.
    That reads back as nothing: a fresh interpreter FLOADing the file dies
    `READ-ERROR-IN-FLOAD ... #SUBR: PRIMTYPE of object`, at load time, far
    from the dump that caused it.
    """
    if depth > 6:
        return None
    # the bare code SUBR, which is how it actually arrives: PPRINT walks the
    # RSUBR's structure and PRIN1s the slot as a LEAF, so a guard that only
    # looked for the RSUBR wrapper never fired on the dump path
    if getattr(obj, "type_name", None) == "PYCODE":
        return getattr(obj, "name", "?")
    if getattr(obj, "type_name", None) in T._RSUBR_TYPES and isinstance(obj, T._Seq) and obj.items:
        code = obj.items[0]
        if getattr(code, "type_name", None) == "PYCODE":
            return getattr(code, "name", "?")
    if isinstance(obj, T._Seq) and getattr(obj, "type_name", None) in ("FORM", "LIST", "VECTOR"):
        for x in obj.items:
            got = _native_code_slot(x, depth + 1)
            if got:
                return got
    return None


def _refuse_native_dump(interp, args):
    """Refuse to write a natively compiled RSUBR to a FILE.

    Printing one to a terminal is fine and stays fine -- `,SQ` shows
    `#RSUBR [#SUBR SQ ...]`, which is what you want to read.  What cannot be
    done is DUMPING it: the era's NBIN carries code words for another MDL to
    read, and a Python callable has none.  GROUP-DUMP used to write the file
    anyway; this refuses at the dump, where the cause is, and names the path
    that does work -- FILE-COMPILE's object file, which carries the generated
    source and its constants and reloads into a working RSUBR.
    """
    # GROUP-DUMP BINDS OUTCHAN rather than passing a channel argument, so the
    # effective channel is what matters, not just an explicit one.
    ch = _chan_arg(args, 1)
    if ch is None:
        ch = _outchan(interp)
    if ch is None or getattr(ch, "_wbuf", None) is None:
        return None  # not a file write channel
    name = _native_code_slot(args[0])
    if name is None:
        return None
    raise MDLError(
        "GROUP-DUMP: %s is compiled NATIVELY -- its code is a Python "
        "callable, not the code WORDS an NBIN carries.  Use FILE-COMPILE, "
        "whose object file reloads into a working RSUBR." % name,
        args[0],
    )


def _nbin_print(interp, args, lead, trail):
    """The binary-channel interception for PRIN1/PRINT: real when the object
    carries a compiled RSUBR and the channel is a binary write channel."""
    _refuse_native_dump(interp, args)
    ch = _chan_arg(args, 1)
    if (
        ch is not None
        and getattr(ch, "_binary", False)
        and getattr(ch, "_wbuf", None) is not None
        and _contains_rsubr_code(args[0])
    ):
        if lead:
            _emit(interp, lead, ch)
        _emit_nbin_obj(interp, args[0], ch)
        if trail:
            _emit(interp, trail, ch)
        return args[0]
    return None


@subr("PRINC")
def s_princ(interp, args):
    # PRINC of a STRING is "display mode" (raw control chars, ch11.8); PRINC of a
    # CHARACTER or other object is non-display -> its control chars caret-note.
    display = getattr(args[0], "primtype", None) == T.STRING_PT
    _emit(interp, _render(interp, princ, args[0]), _chan_arg(args, 1, "PRINC"), display=display)
    return args[0]


@subr("PRIN1")
def s_prin1(interp, args):
    r = _nbin_print(interp, args, "", "")
    if r is not None:
        return r
    _emit(interp, _render(interp, unparse, args[0]), _chan_arg(args, 1, "PRIN1"))
    return args[0]


@subr("PRINT")
def s_print(interp, args):
    r = _nbin_print(interp, args, "\n", " ")
    if r is not None:
        return r
    _emit(interp, "\n" + _render(interp, unparse, args[0]) + " ", _chan_arg(args, 1, "PRINT"))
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
    """<PRINTSTRING str [channel] [count]> — write (up to count chars of) str;
    return the number of characters output (ch11.4.2.2)."""
    s = args[0]
    if not isinstance(s, T.String):
        s = T.String(princ(s))
    n = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else len(s.value)
    out = s.value[:n]
    _emit(interp, out, _chan_arg(args, 1), display=True)  # a STRING: display/raw
    return T.Fix(len(out))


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
        chunk = data[pos : pos + take]
        ch._eof = take < arg.value  # ran out before the requested count
    elif isinstance(arg, T.String):
        breaks = set(arg.value)
        end = pos
        found = False
        while end < n and (end - pos) < buflen:
            if data[end] in breaks:
                found = True
                break  # stop AT the break char -- leave it in
            end += 1  # the input, and don't store it (ch11.4.1.2)
        chunk = data[pos:end]  # excludes the break char
        ch._eof = not found and end >= n  # EOF reached before a break char
    else:
        chunk = data[pos : pos + min(buflen, n - pos)]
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
            take += 1  # stop AT the break char (left in input)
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
        if ch._filepos >= len(data):  # already at EOF: nothing to read
            ch._eof = True
            if eof_routine is not None:  # side effect / possible non-local exit
                from .. import eval as _ev

                _ev.evaluate(interp, eof_routine)
            return T.Fix(0)
        return _readstring_file(buf, ch, data, args[2] if len(args) > 2 else None)
    if getattr(ch, "_int_read", None) is not None:
        # INT channel (ch11.9): pull characters from the source function until
        # the buffer fills, a break character arrives, or the EOF signal.
        from .. import eval as _ev

        arg = args[2] if len(args) > 2 else None
        buflen = min(
            len(buf.value) if isinstance(buf, T.String) else 200,
            arg.value if isinstance(arg, T.Fix) else 10**9,
        )
        breaks = set(arg.value) if isinstance(arg, T.String) else set()
        got = []
        while len(got) < buflen:
            c = _read_char(interp, [ch], peek=True)
            if not isinstance(c, T.Character) or _int_char_str(c) in breaks:
                break
            _read_char(interp, [ch], peek=False)
            got.append(_int_char_str(c))
        _fill_buf(buf, "".join(got))
        return T.Fix(len(got))
    line = interp._read_line()
    _fill_buf(buf, line)
    return T.Fix(len(line))


def chan_radix(ch):
    """11.2.8 / 17.1: a CHANNEL's slot 18 is the radix READ uses for FIXes
    (initially 10; the 55 reads ``10`` as 8 after <PUT .INCHAN 18 8>)."""
    try:
        v = ch.nth(18)
    except Exception:
        return 10
    return v.value if isinstance(v, T.Fix) and v.value >= 2 else 10


@subr("READ")
def s_read(interp, args):
    """<READ [channel] [eof-routine] ...> — read one MDL object (ch11).  From an
    OPENed file channel, parse the next object and advance past it; at EOF apply
    the eof-routine if given, else return #FALSE.  Otherwise read one object from
    the next line of TTY/scripted input."""
    from ..reader import _SKIP, Reader

    # inside a read-table macro-character routine, <READ> continues from the
    # active reader's stream (ch17.1.3.1) -- e.g. <LIST COLON <READ>>
    ar = getattr(interp, "_active_reader", None)
    if ar is not None and not args:
        return ar.read()
    ch = args[0] if args else None
    if ch is None:
        # 11.3: with no channel READ uses .INCHAN -- a program that binds it
        # to a file reads from there (the era's conversion input)
        try:
            cur = interp.lval("INCHAN") if interp.assigned("INCHAN") else None
        except Exception:
            cur = None
        if (
            getattr(cur, "_filedata", None) is not None
            or getattr(cur, "_int_read", None) is not None
        ):
            ch = cur
    # fullest call <READ channel eof-routine look-up read-table:vector> (ch11.3):
    # the 3rd arg is the OBLIST (or LIST of OBLISTs) to read against, the 4th a
    # VECTOR read-table to use for this call (ch17.1.3.1).
    rt = args[3] if len(args) > 3 and isinstance(args[3], T._Seq) else None
    lookup = args[2] if len(args) > 2 else None
    path = None  # an explicit OBLIST path for this read
    if lookup is not None and getattr(lookup, "type_name", "") == "OBLIST":
        path = T.List([lookup])
    elif (
        isinstance(lookup, T._Seq)
        and getattr(lookup, "type_name", "") == "LIST"
        and getattr(lookup, "items", None)
    ):
        path = lookup
    bound = False
    if path is not None:  # bind .OBLIST so atoms read intern there
        interp.bind("OBLIST", path)
        bound = True
    try:
        data = getattr(ch, "_filedata", None)
        if data is not None:
            r = Reader(data, interp, read_table=rt, radix=chan_radix(ch))
            r.i = ch._filepos
            r._nbin_words = getattr(ch, "_nbin_words", None)
            while True:
                try:
                    r._skip_ws()
                except Exception:
                    pass
                if r.i >= len(data):
                    ch._filepos = r.i
                    _sync_access(ch)
                    return eof_action(interp, ch, args, 1)
                # a read-macro returning an (empty) SPLICE -- e.g. ZAP's
                # FLUSH-COMMENT for a ';' comment -- contributes no object: skip it
                # and read the next, rather than handing the SPLICE back to <READ>
                # (mirrors the structure reader's _read_element, ch17.1.3.1).
                c0 = data[r.i]
                me = r._macro_entry(c0)
                from_macro = me is not None and me[0] == "apply"
                obj = r.read()
                # `%%<form>` is read-eval-and-DISCARD (ch17.1.3): the reader
                # answers its _SKIP sentinel, which is a bare Python object and
                # must never reach MDL.  It used to be RETURNED -- <READ> over
                # a file whose first form was `%%<...>` handed that object
                # straight back, and the next <TYPE? ...> died with
                # "'object' object has no attribute 'type_name'".  Found while
                # assembling the era's own tell.dec12, whose fourth line is
                # `%%<SETG ASSEMBLY-OPSYS!-CODING!-PACKAGE ITS>`.  Discard and
                # read the next object, exactly as the empty SPLICE below does.
                if obj is _SKIP:
                    continue
                if from_macro and getattr(obj, "type_name", None) == "SPLICE":
                    if not obj.items:
                        continue  # empty splice: read the next object
                    obj = obj.items[0]  # non-empty: the first spliced object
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
                from ..reader import _COMMENT_ATOM  # canonical, un-interned indicator
                from .assoc import putprop

                putprop(interp, ch, _COMMENT_ATOM, r.top_comment)
                return obj
        fn = _int_fn(ch, "_int_read")
        if fn is not None:
            # ch11.9: READ from an INT channel applies the char-source function
            # "several times per call", assembling text until one object parses
            # (attempted at whitespace boundaries) or the EOF signal arrives.
            from .. import eval as _ev

            acc = []
            if getattr(ch, "_int_peek", None) is not None:
                acc.append(_int_char_str(ch._int_peek))
                ch._int_peek = None
            if getattr(ch, "_int_push", ""):  # text an earlier READ over-pulled
                acc.append(ch._int_push)
                ch._int_push = ""
            while True:
                c = _ev.apply_evaluated(interp, fn, [])
                at_eof = _int_eof_char(c)
                if not at_eof:
                    acc.append(_int_char_str(c))
                text = "".join(acc)
                if (at_eof or (acc and acc[-1] in " \t\n\r\x1b>)]}")) and text.strip():
                    try:
                        r = Reader(text, interp, read_table=rt, radix=chan_radix(ch))
                        obj = r.read()
                    except Exception:
                        if not at_eof:
                            continue  # object still incomplete: keep pulling
                    else:
                        # whatever the parse did not consume belongs to the NEXT
                        # read -- "1<ESC>C 99" is 1, then C, then 99 on the 55,
                        # so the tail cannot be thrown away with the object
                        if r.i < len(text):
                            ch._int_push = text[r.i :] + getattr(ch, "_int_push", "")
                        return obj
                if at_eof:
                    return eof_action(interp, ch, args, 1)
        line = interp._read_line()
        if not line:
            return T.False_()
        # the console: .INCHAN's slot 18 is the input radix too (17.1)
        tty = (
            ch if ch is not None else (interp.lval("INCHAN") if interp.assigned("INCHAN") else None)
        )
        return Reader(line, interp, read_table=rt, radix=chan_radix(tty)).read()
    finally:
        if bound:
            interp.unbind("OBLIST")


def _int_eof_char(c):
    """True for the INT-channel end-of-file signal (ch11.9): a CHARACTER word
    with -1 in the left half and control-C (ITS) or control-Z (Tenex/Tops-20)
    in the right."""
    v = getattr(c, "word", None)
    if v is None:
        v = getattr(c, "value", None)
    if not isinstance(v, int):
        return False
    v &= (1 << 36) - 1
    return (v >> 18) == 0o777777 and (v & 0o777777) in (3, 0o32)


def _int_char_str(c):
    """The python character an INT function's CHARACTER return denotes."""
    v = getattr(c, "ch", None)
    if isinstance(v, str):
        return v
    v = getattr(c, "value", "")
    return v if isinstance(v, str) else chr(v & 0o177)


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
    #
    # A macro that names the channel explicitly gets the same cursor: the era's
    # reader IS the channel, so .INCHAN during a read macro is the object being
    # read.  MUDHAK's `|` reader (CLR;MUDREF) does exactly this -- CILVAL of
    # INCHAN, then CNXTC1/CREDC1 on that channel pair.
    if (
        ch is not None
        and getattr(interp, "_active_reader", None) is not None
        and ch is _bound_chan(interp, "INCHAN")
    ):
        ch = None
    if ch is None:
        ar = getattr(interp, "_active_reader", None)
        if ar is not None:
            if ar.i >= ar.n:  # EOF: eof-routine if given, else #FALSE
                if len(args) > 1:
                    from .. import eval as _ev

                    return _ev.evaluate(interp, args[1])
                return T.False_()
            c = ar.s[ar.i]
            if not peek:
                ar.i += 1
            return T.Character(c)
        # 11.1.1.2: with no channel the input is .INCHAN -- a program that
        # binds it to a file reads characters from there
        cur = _bound_chan(interp, "INCHAN")
        if any(
            getattr(cur, a, None) is not None
            for a in ("_filedata", "_int_read", "_net_sock", "_sty")
        ):
            ch = cur
    sock = getattr(ch, "_net_sock", None)
    if sock is not None and getattr(ch, "_net_mode", "") == "READ":
        buf, pos = getattr(ch, "_netbuf", ""), getattr(ch, "_netpos", 0)
        if pos >= len(buf):
            try:
                data = sock.recv(4096)
            except OSError:
                data = b""
            if not data:  # connection closed -> EOF
                if len(args) > 1:
                    from .. import eval as _ev

                    return _ev.evaluate(interp, args[1])
                return T.False_()
            buf = buf + data.decode("latin-1")
            ch._netbuf = buf
        if not peek:
            ch._netpos = pos + 1
        return T.Character(buf[pos])
    fn = _int_fn(ch, "_int_read")
    if fn is not None:  # INT channel: a function yields chars
        from .. import eval as _ev

        if peek and getattr(ch, "_int_peek", None) is not None:
            return ch._int_peek
        if not peek and getattr(ch, "_int_peek", None) is not None:
            c = ch._int_peek
            ch._int_peek = None
            return c
        push = getattr(ch, "_int_push", "")
        if push:  # text a previous READ over-pulled
            if not peek:
                ch._int_push = push[1:]
            return T.Character(push[0])
        c = _ev.apply_evaluated(interp, fn, [])
        if _int_eof_char(c):  # ch11.9: -1||^C (ITS) or -1||^Z (Tenex)
            if len(args) > 1:  # end-of-file: the eof routine, if any
                return _ev.evaluate(interp, args[1])
            return T.False_()
        if peek:
            ch._int_peek = c
        return c
    sty = getattr(ch, "_sty", None)
    if sty is not None:  # STY pseudo-terminal (ch11.8)
        if not sty:  # no input queued -> FIX -1, not eof/block
            return T.Fix(-1)
        return T.Character(sty[0] if peek else sty.pop(0))
    data = getattr(ch, "_filedata", None)
    if data is not None:
        pos = ch._filepos
        if pos >= len(data):
            return eof_action(interp, ch, args, 1)
        if not peek:
            ch._filepos = pos + 1
            _sync_access(ch)
        return T.Character(data[pos])
    if _is_terminal_chan(ch) and getattr(interp, "_active_reader", None) is None:
        # THE TERMINAL, a character at a time: a line from the source READ
        # uses (scripted input or the tty), handed out one character at a
        # time with the ESC that activated it LAST -- MDL 55's READCHR sees
        # the activation character (measured 2026-09-10: a loaded file's
        # <NEXTCHR> answers the FLOAD command's ESC), and DOCTOR ends each
        # sentence on exactly that character.  TYI's remainder buffer is
        # shared, so the two agree about what has been consumed.  Before
        # this the terminal answered an endless newline stub, and a program
        # that read its conversation with READCHR could not run at all.
        buf = interp.__dict__.get("_tyi_chars", "")
        if not buf and interp.__dict__.get("_activation_pending"):
            # the ESC that activated the last line READ took (env._read_line)
            if not peek:
                interp._activation_pending = False
            return T.Character("\x1b")
        if not buf:
            try:
                line = interp._read_line()
            except SystemExit:
                if len(args) > 1:  # end of input: the eof routine, if any
                    from .. import eval as _ev

                    return _ev.evaluate(interp, args[1])
                raise
            interp._activation_pending = False  # this line's ESC is in the buffer
            buf = line.rstrip("\n") + "\x1b"
        interp._tyi_chars = buf if peek else buf[1:]
        return T.Character(buf[0])
    return T.Character("\n")


def _mirror_input(interp, ch, text):
    """11.2.8 element -1: "anything INPUT or output on the original CHANNEL is
    output on these CHANNELs" -- the input half of the transcript slot."""
    if not text:
        return
    for t in _transcripts(ch if ch is not None else _bound_chan(interp, "INCHAN")):
        _emit1(interp, text, t)


@subr("READCHR")
def s_readchr(interp, args):
    """<READCHR channel [eof]> — read and consume the next character (ch11.1.1.2)."""
    c = _read_char(interp, args, peek=False)
    if isinstance(c, T.Character):
        _mirror_input(interp, args[0] if args else None, c.ch)
    return c


@subr("NEXTCHR")
def s_nextchr(interp, args):
    """<NEXTCHR channel [eof]> — the next character WITHOUT consuming it (ch11.1.1.3)."""
    return _read_char(interp, args, peek=True)


def _is_terminal_chan(ch):
    """True if ch is the terminal input channel (no file/INT/NET backing) or None."""
    if ch is None:
        return True
    return not any(
        getattr(ch, a, None) is not None for a in ("_filedata", "_int_read", "_net_sock")
    )


@subr("TYI")
def s_tyi(interp, args):
    """<TYI [channel] [eof]> — read one CHARACTER immediately, without waiting for
    ESC (ch11.8.3).  In an interactive session the listener has put the tty in
    cbreak, so read a raw key from it directly; otherwise (batch/piped input, an
    explicit non-terminal channel, or inside a read-macro) fall back to READCHR."""
    fd = getattr(interp, "_tty_fd", None)
    ch = args[0] if args else None
    if fd is not None and _is_terminal_chan(ch) and getattr(interp, "_active_reader", None) is None:
        pb = interp.__dict__.get("_tty_pushback")
        if pb:  # a char the eval-poll read ahead
            return T.Character(chr(ord(pb.pop(0)) & 0x7F))
        import os

        try:
            b = os.read(fd, 1)
        except OSError:
            b = b""
        if not b:  # EOF on the tty
            if len(args) > 1:
                from .. import eval as _ev

                return _ev.evaluate(interp, args[1])
            return T.False_()
        return T.Character(chr(b[0] & 0x7F))
    # piped/redirected stdin: TYI's "as soon as it is typed" means as soon
    # as the writer sends it -- read the pipe unbuffered, byte by byte,
    # without waiting for a newline
    import sys as _sys

    # A LEFTOVER of an opened line is served BEFORE anything decides where the
    # next line would come from.  The two branches below choose a source by
    # whether input_lines is non-empty NOW -- but a line opened while it was
    # non-empty can still be part-consumed after it empties, and the pipe
    # branch then answered end-of-file with characters still buffered: TYI of
    # ["AB", "CD"] delivered A, B, newline, C and then #FALSE, dropping D.
    # Found by the synthetic world's line reader the day it replaced the game
    # corpus; the game never hit it because its scripted runs end with QUIT
    # inside the last line.
    if (
        fd is None
        and _is_terminal_chan(ch)
        and getattr(interp, "_active_reader", None) is None
        and getattr(interp, "_tyi_chars", "")
    ):
        c, interp._tyi_chars = interp._tyi_chars[0], interp._tyi_chars[1:]
        return T.Character(c)

    if (
        fd is None
        and _is_terminal_chan(ch)
        and getattr(interp, "_active_reader", None) is None
        and not getattr(interp, "input_lines", None)
        and getattr(interp, "input_reader", None) is None
        and not getattr(interp, "_script_ran", False)
    ):
        try:
            stdin_fd = _sys.stdin.fileno()
            tty = _sys.stdin.isatty()
        except Exception:
            stdin_fd, tty = None, True
        if stdin_fd is not None and not tty:
            import os

            try:
                b = os.read(stdin_fd, 1)
            except OSError:
                b = b""
            if not b:
                if len(args) > 1:
                    from .. import eval as _ev

                    return _ev.evaluate(interp, args[1])
                return T.False_()
            return T.Character(chr(b[0] & 0x7F))
    # A PROGRAMMATIC line source (input_lines / input_reader).  TYI used to
    # exclude this case and fall through to _read_char, which for a terminal
    # channel answers the line-terminator stub -- so <TYI> returned a newline
    # for ever and <MEMQ <TYI> "TtYy"> could never match.  1977 Zork asks both
    # of its yes/no questions that way, so a scripted player always answered
    # "no": FINISH's "do you wish to leave the game?" and, worse, JIGS-UP's
    # "do you want me to try to patch you?", which made every death final
    # (reported by the zork-player session, whose harness had to wrap TYI).
    #
    # TYI is a CHARACTER read (ch11.8.3, "as soon as it is typed") and the
    # source hands out LINES, so the line is opened here and its characters
    # served one at a time.  _read_line returns whatever is left of it, so a
    # partly-consumed line is not lost -- see Interpreter._read_line.
    if (
        fd is None
        and _is_terminal_chan(ch)
        and getattr(interp, "_active_reader", None) is None
        # _script_ran, NOT truthiness of input_lines: an EXHAUSTED scripted
        # list ([]) is still a scripted session, and its end must reach
        # _read_line's SystemExit -> the eof arm.  Truthiness made a run-dry
        # script indistinguishable from an unscripted one, so control fell
        # through to _read_char's endless "\n" stub -- visible only under
        # pytest, whose captured stdin also defeats the pipe branch; a real
        # stdin at EOF hid it by answering the eof arm from the OTHER branch.
        # And `is not None` was wrong the other way: a FRESH interpreter's
        # input_lines is [] by default, which sent a real pipe session down
        # this branch to a spurious eof.  So the marker is having actually
        # SERVED a scripted line, set below when one is opened.
        and (
            getattr(interp, "input_lines", None)
            or getattr(interp, "input_reader", None) is not None
            or getattr(interp, "_script_ran", False)
        )
    ):
        if not interp._tyi_chars:
            try:
                interp._tyi_chars = interp._read_line() + "\n"
                interp._script_ran = True
            except SystemExit:  # the scripted input ran out
                if len(args) > 1:
                    from .. import eval as _ev

                    return _ev.evaluate(interp, args[1])
                return T.False_()
        c, interp._tyi_chars = interp._tyi_chars[0], interp._tyi_chars[1:]
        return T.Character(c)
    return _read_char(interp, args, peek=False)


@subr("LOAD")
def s_load(interp, args):
    """<LOAD channel [oblist]> — READ and EVAL every object remaining on the
    channel, until end-of-file; returns "DONE" (ch11.7.1)."""
    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if data is None:
        return T.String("DONE")
    from .. import eval as _ev
    from ..reader import Reader

    r = Reader(data, interp)
    r.i = ch._filepos
    r._nbin_words = getattr(ch, "_nbin_words", None)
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
    chunk = data[inp._filepos :]
    inp._filepos = len(data)
    # FILECOPY reproduces file bytes verbatim -> raw, even to the terminal
    _emit(interp, chunk, out if getattr(out, "_wbuf", None) is not None else None, display=True)
    from .channels import s_close

    s_close(interp, [inp])
    return T.Fix(len(chunk))


@subr("GC-DUMP")
def s_gc_dump(interp, args):
    """<GC-DUMP object printb:channel-or-false> — dump an object for GC-READ
    (ch11.5.1), reproducing it "exactly, including sharing".

    On a BINARY channel (OPEN "PRINTB"/"PRINTO") a byte-size-8 BYTES is written
    as its raw element bytes -- the one case where the dump IS the object's
    content, which ZAP relies on to emit a real Z-machine ``.ZIP``.  Any other
    object goes out in pymdl's graph format (gcdump.py: magic + shared-store
    encoding, so REST-sharing and cycles survive).  With a FALSE instead of a
    channel, the dump is returned as a UVECTOR of byte-valued words that can be
    PRINTBed anywhere.  On a text channel the dump is textual UNPARSE (legible,
    but sharing collapses on re-read).  PROCESS/LOCD/ASOC can't be dumped."""
    from .. import gcdump

    obj = args[0] if args else T.False_()
    ch = args[1] if len(args) > 1 else None
    if ch is None or isinstance(ch, T.False_):  # FALSE: dump into a UVECTOR
        payload = gcdump.MAGIC + gcdump.encode(obj)
        return T.Uvector([T.Fix(ord(c)) for c in payload])
    target = ch if getattr(ch, "_wbuf", None) is not None else None
    if getattr(ch, "_binary", False):
        if isinstance(obj, T.Bytes) and obj.byte_size == 8:
            raw = "".join(chr(x.value & 0xFF) for x in obj.items if isinstance(x, T.Fix))
            _emit(interp, raw, target)
        else:
            _emit(interp, gcdump.MAGIC + gcdump.encode(obj), target)
    else:
        _emit(interp, unparse(obj) + " ", target)
    return obj


@subr("GC-READ")
def s_gc_read(interp, args):
    """<GC-READ channel eof> — read one object dumped by GC-DUMP (ch11.5.2).

    On a BINARY channel (OPEN "READB"): a graph-format dump (recognized by its
    magic) reconstructs the object exactly, sharing included; anything else is
    raw image bytes, read back into a byte-size-8 BYTES (what ZIP does to load
    the .ZIP image ZAP wrote).  On a text channel it reads one object with
    textual READ, round-tripping GC-DUMP's UNPARSE."""
    from .. import gcdump

    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if data is not None and data.startswith(gcdump.MAGIC, ch._filepos):
        obj, ch._filepos = gcdump.decode(interp, data, ch._filepos + len(gcdump.MAGIC))
        _sync_access(ch)
        return obj
    if getattr(ch, "_binary", False) and data is not None:
        raw = data[ch._filepos :]
        ch._filepos = len(data)
        _sync_access(ch)
        if not raw and len(args) > 1:  # nothing left: apply the eof arg
            from .. import eval as _ev

            return _ev.evaluate(interp, args[1])
        return T.Bytes([T.Fix(ord(c) & 0xFF) for c in raw], byte_size=8)
    return s_read(interp, args)


def _buf_chan(args):
    """(buffer, channel) from READB/PRINTB args — manual order is buffer first
    (ch11.4, and Zork's sr.mud <PRINTB <TOP .V> .CH>); tolerate the reverse."""
    a = args[0] if args else None
    b = args[1] if len(args) > 1 else None
    if getattr(a, "type_name", "") == "CHANNEL":
        return b, a
    return a, b


@subr("READB")
def s_readb(interp, args):
    """<READB buffer channel [eof]> — binary read: fill the UVECTOR with
    successive byte codes; return the count actually read (ch11.4.1.1).  An
    attempt to read at EOF evaluates the eof routine if given."""
    uv, ch = _buf_chan(args)
    data = getattr(ch, "_filedata", None)
    if data is None or not isinstance(uv, T._Seq):
        return T.Fix(0)
    words = getattr(ch, "_era_words", None)
    if words is not None:
        # era-binary channel: whole 36-bit words (signed FIXes), at the word
        # position (_filepos stays in rendering characters, 5 per word --
        # newlf's <ACCESS ch dir> <READB ,DIRBUF ch> directory paging)
        wp = ch._filepos // 5
        if wp >= len(words) and len(args) > 2:  # at EOF already
            from .. import eval as _ev

            return _ev.evaluate(interp, args[2])
        got = 0
        for i in range(1, uv.length() + 1):
            if wp >= len(words):
                break
            w = words[wp] & ((1 << 36) - 1)
            uv.set(i, T.Fix(w - (1 << 36) if w & (1 << 35) else w))
            wp += 1
            got += 1
        ch._filepos = wp * 5
        _sync_access(ch)
        return T.Fix(got)
    if ch._filepos >= len(data) and len(args) > 2:  # at EOF already
        from .. import eval as _ev

        return _ev.evaluate(interp, args[2])
    pos, got = ch._filepos, 0
    for i in range(1, uv.length() + 1):
        if pos >= len(data):
            break
        uv.set(i, T.Fix(ord(data[pos])))
        pos += 1
        got += 1
    ch._filepos = pos
    _sync_access(ch)
    return T.Fix(got)


@subr("PRINTB")
def s_printb(interp, args):
    """<PRINTB buffer channel> — binary write: emit each FIX of the UVECTOR as a
    byte to the channel; return the buffer (ch11.4.2.1)."""
    uv, ch = _buf_chan(args)
    store = getattr(ch, "_era_store", None)
    if store is not None and isinstance(uv, T._Seq):
        # era-binary channel: write WORDS at the word position (nlup's
        # GROW-ALLOC PRINTBs a page at <ACCESS ch file-length>)
        pos = getattr(ch, "_wordpos", 0)
        for x in uv.items:
            w = x.value if isinstance(x, T.Fix) else 0
            while len(store) <= pos:
                store.append(T.Fix(0))
            store[pos] = T.Fix(w)
            pos += 1
        ch._wordpos = pos
        return uv
    target = ch if getattr(ch, "_wbuf", None) is not None else None
    if isinstance(uv, T._Seq):
        s = "".join(chr(x.value & 0xFF) for x in uv.items if isinstance(x, T.Fix))
        _emit(interp, s, target)
    return uv if uv is not None else T.False_()


@subr("CRLF")
def s_crlf(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0, "CRLF"))  # <CRLF [channel]>
    return T.Atom("T")


@subr("TERPRI")
def s_terpri(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0, "TERPRI"))
    return T.False_()  # 11.1.2.4: TERPRI returns #FALSE () (CRLF returns T)
