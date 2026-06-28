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


def _emit(interp, text, explicit=None):
    ch = _write_chan(interp, explicit)
    if ch is None:
        interp.out.write(text)
        return
    buf, pos = ch._wbuf, ch._wpos          # write at the channel's position
    for c in text:
        if pos < len(buf):
            buf[pos] = c
        else:
            buf.append(c)
        pos += 1
    ch._wpos = pos


def _chan_arg(args, i):
    return args[i] if len(args) > i and isinstance(args[i], T.Object) \
        and getattr(args[i], "type_name", "") == "CHANNEL" else None


@subr("PRINC")
def s_princ(interp, args):
    _emit(interp, princ(args[0]), _chan_arg(args, 1))
    return args[0]


@subr("PRIN1")
def s_prin1(interp, args):
    _emit(interp, unparse(args[0]), _chan_arg(args, 1))
    return args[0]


@subr("PRINT")
def s_print(interp, args):
    _emit(interp, "\n" + unparse(args[0]) + " ", _chan_arg(args, 1))
    return args[0]


@subr("PRINTSTRING")
def s_printstring(interp, args):
    """<PRINTSTRING str [channel] [count]> — write (up to count chars of) str."""
    s = args[0]
    if not isinstance(s, T.String):
        s = T.String(princ(s))
    n = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else len(s.value)
    _emit(interp, s.value[:n], _chan_arg(args, 1))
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
            c = data[end]
            end += 1
            if c in breaks:
                found = True
                break
        chunk = data[pos:end]
        ch._eof = not found and end >= n     # EOF reached before a break char
    else:
        chunk = data[pos:pos + min(buflen, n - pos)]
        ch._eof = pos + len(chunk) >= n
    ch._filepos = pos + len(chunk)
    _fill_buf(buf, chunk)
    return T.Fix(len(chunk))


@subr("READSTRING")
def s_readstring(interp, args):
    """<READSTRING buffer channel breakchars [eof-routine]> — read into the STRING
    buffer; return the number of characters read.

    From an OPENed file channel (INFO/HELP, LOG-CONS) we read the file's bytes,
    applying the optional eof-routine (e.g. ``'<RETURN>``) when EOF is hit before
    a break char; otherwise input comes from interp.input_lines or a stdin reader.
    """
    buf = args[0]
    ch = args[1] if len(args) > 1 else None
    data = getattr(ch, "_filedata", None)
    if data is not None:
        eof_routine = args[3] if len(args) > 3 else None
        if eof_routine is not None and ch._filepos >= len(data):
            from .. import eval as _ev
            return _ev.evaluate(interp, eof_routine)
        res = _readstring_file(buf, ch, data, args[2] if len(args) > 2 else None)
        if eof_routine is not None and getattr(ch, "_eof", False):
            from .. import eval as _ev          # hit EOF before the break char
            return _ev.evaluate(interp, eof_routine)
        return res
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
    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if data is not None:
        r = Reader(data, interp)
        r.i = ch._filepos
        try:
            r._skip_ws()
        except Exception:
            pass
        if r.i >= len(data):
            if len(args) > 1:
                from .. import eval as _ev
                return _ev.evaluate(interp, args[1])
            return T.False_()
        obj = r.read()
        ch._filepos = r.i
        return obj
    line = interp._read_line()
    return _read1(line) if line else T.False_()


@subr("READCHR")
def s_readchr(interp, args):
    """Consume/return the line terminator after READSTRING (newline)."""
    return T.Character("\n")


@subr("CRLF")
def s_crlf(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0))        # <CRLF [channel]>
    return T.Atom("T")


@subr("TERPRI")
def s_terpri(interp, args):
    _emit(interp, "\n", _chan_arg(args, 0))
    return args[0] if args else T.Atom("T")
