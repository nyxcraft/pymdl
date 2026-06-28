"""Additional standard MDL builtins needed at run time (Phase 5).

Bit-field ops (BITS/GETBITS/PUTBITS), TUPLE, error/control (ERROR/ERRET/UNWIND),
and a batch of system/IO operations that the game bodies call.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from ..printer import unparse, princ
from .. import eval as _ev
from .registry import subr, fsubr
from .arith import wrap_fix, _MASK36


# --- bit fields ------------------------------------------------------------

@subr("BITS")
def s_bits(interp, args):
    """<BITS width pos> -> a bit-pointer (width-bit field, low bit at pos)."""
    width = args[0].value
    pos = args[1].value if len(args) > 1 else 0
    return T.Vector([T.Fix(width), T.Fix(pos)]).chtype("BITS")


def _wp(bitsobj):
    if isinstance(bitsobj, T._Seq) and bitsobj.length() >= 2:
        return bitsobj.nth(1).value, bitsobj.nth(2).value
    if isinstance(bitsobj, T.Fix):
        return bitsobj.value, 0
    raise MDLError("expected a BITS object", bitsobj)


@subr("GETBITS")
def s_getbits(interp, args):
    val = args[0].value & _MASK36
    width, pos = _wp(args[1])
    mask = (1 << width) - 1
    return T.Fix((val >> pos) & mask)


@subr("PUTBITS")
def s_putbits(interp, args):
    val = args[0].value & _MASK36
    width, pos = _wp(args[1])
    new = args[2].value if len(args) > 2 else 0
    mask = (1 << width) - 1
    val = (val & ~(mask << pos)) | ((new & mask) << pos)
    return T.Fix(wrap_fix(val))


# --- TUPLE -----------------------------------------------------------------

@subr("TUPLE")
def s_tuple(interp, args):
    return T.Vector(list(args)).chtype("TUPLE")


# --- errors / frames / LISTEN levels (ch16) --------------------------------

def _error_frames(interp):
    return interp.__dict__.setdefault("_error_frames", [])


def _resolve_frame(interp, obj):
    """An ERRET/RETRY frame argument -> the ErrorFrame it denotes (or None)."""
    from ..env import ErrorFrame
    if isinstance(obj, ErrorFrame):
        return obj
    ef = getattr(obj, "_errorframe", None)         # a FRAME object wrapping a level
    return ef if isinstance(ef, ErrorFrame) else None


def _listen_loop(interp, frame):
    """The READ-EVAL-PRINT body of one LISTEN/ERROR level: read forms from the
    current input, EVAL and PRINT each, until input is exhausted (return the last
    value) -- ERRET/RETRY unwind out via their transfer exceptions."""
    from ..reader import Reader
    result = T.False_()
    while True:
        try:
            line = interp._read_line()
        except SystemExit:
            return result                          # end of input: leave this level
        r = Reader(line, interp)
        while not r.at_end():
            val = r.read()
            result = _ev.evaluate(interp, val)
            interp.out.write(unparse(result) + "\n")


def _error_level(interp, args, is_error):
    """Enter a LISTEN level (a new control-stack frame), running its loop.  An
    <ERRET v> targeting this level returns v as the level's value; <RETRY> re-runs
    the loop.  ERROR (16.2) first prints ``*ERROR*`` and its arguments."""
    from ..env import ErrorFrame, ErretTransfer, RetryTransfer
    frames = _error_frames(interp)
    level = len(frames) + 2                         # the base REPL is level 1
    frame = ErrorFrame(level)
    if is_error:
        interp.out.write("\n*ERROR*\n"
                         + " ".join(princ(a) if isinstance(a, T.String)
                                    else unparse(a) for a in args) + "\n")
    interp.out.write("LISTENING-AT-LEVEL %d PROCESS 1\n" % level)
    frames.append(frame)
    try:
        while True:
            try:
                return _listen_loop(interp, frame)
            except RetryTransfer as rt:
                if rt.target is frame:
                    continue                       # re-run this level's loop
                raise
            except ErretTransfer as e:
                if e.target is frame:
                    return e.value
                raise
    finally:
        if frames and frames[-1] is frame:
            frames.pop()


@subr("LISTEN")
def s_listen(interp, args):
    """<LISTEN ...> -- enter a new READ-EVAL-PRINT level (ch16.1); returns the
    value an <ERRET> hands it, or its last result when input ends."""
    return _error_level(interp, args, is_error=False)


@subr("ERROR")
def s_error(interp, args):
    """<ERROR ...> -- signal an error.  With ``interp.interactive_errors`` set it
    PRINTs ``*ERROR*`` and enters a resumable LISTEN level (ch16.2), returning
    whatever ERRET/RETRY yield; otherwise (batch/default) it raises an MDLError,
    so the SUBR that called ERROR propagates it."""
    if getattr(interp, "interactive_errors", False):
        return _error_level(interp, args, is_error=True)
    msg = " ".join(princ(a) if isinstance(a, T.String) else unparse(a) for a in args)
    raise MDLError(msg or "ERROR", *args)


@subr("ERRET")
def s_erret(interp, args):
    """<ERRET value [frame]> -- strip the control stack to ``frame`` (default: the
    innermost ERROR/LISTEN level) and make it return ``value`` (ch16.4).  An
    explicit FRAME wrapping an ACTIVATION returns from that activation instead.
    With no arguments, drop to the lowest level."""
    from ..env import ErretTransfer, ReturnTransfer
    value = args[0] if args else T.False_()
    frames = _error_frames(interp)
    if len(args) > 1:
        ef = _resolve_frame(interp, args[1])
        if ef is not None:
            raise ErretTransfer(ef, value)
        act = getattr(args[1], "_frame", None) or getattr(args[1], "_activation", None)
        if act is not None:
            raise ReturnTransfer(act, value)
    if not args:                                    # drop to the bottom level
        if frames:
            raise ErretTransfer(frames[0], value)
        return value
    if frames:                                      # default: innermost level
        raise ErretTransfer(frames[-1], value)
    return value


@subr("RETRY")
def s_retry(interp, args):
    """<RETRY [frame]> -- strip the stack to ``frame`` (default: the innermost
    ERROR/LISTEN level) and re-run it (ch16.5)."""
    from ..env import RetryTransfer
    frames = _error_frames(interp)
    ef = _resolve_frame(interp, args[0]) if args else (frames[-1] if frames else None)
    if ef is not None:
        raise RetryTransfer(ef)
    return T.False_()


@fsubr("UNWIND")
def f_unwind(interp, forms):
    """<UNWIND normal cleanup> -- run cleanup even on non-local exit."""
    try:
        return _ev.evaluate(interp, forms[0])
    finally:
        if len(forms) > 1:
            _ev.evaluate(interp, forms[1])


# --- parsing / printing ----------------------------------------------------

@subr("PARSE")
def s_parse(interp, args):
    from ..reader import read
    s = args[0]
    text = s.value if isinstance(s, T.String) else princ(s)
    try:
        return read(text)
    except Exception:
        return T.False_()


@subr("LPARSE")
def s_lparse(interp, args):
    from ..reader import read_all
    s = args[0]
    text = s.value if isinstance(s, T.String) else princ(s)
    return T.List(read_all(text))


@subr("UNPARSE")
def s_unparse(interp, args):
    return T.String(unparse(args[0]))


@subr("IMAGE")
def s_image(interp, args):
    a = args[0]
    if isinstance(a, T.Fix):
        interp.out.write(chr(a.value))
    elif isinstance(a, T.Character):
        interp.out.write(a.ch)
    return a


# --- type machinery extras -------------------------------------------------

@subr("EVALTYPE")
def s_evaltype(interp, args):
    return args[0]              # declaring how a TYPE evaluates: no-op for us


@subr("APPLYTYPE")
def s_applytype(interp, args):
    return args[0]


@subr("SUBSTITUTE")
def s_substitute(interp, args):
    return args[0] if args else T.False_()


@subr("SPECIAL")
def s_special(interp, args):
    return args[0] if args else T.False_()


@subr("SNAME")
def s_sname(interp, args):
    return T.String("DSK") if not args else args[0]


# --- system / time / files (stubs sufficient for play) ---------------------

@subr("SLEEP")
def s_sleep(interp, args):
    return T.False_()


@subr("DSKDATE")
def s_dskdate(interp, args):
    return T.Fix(0)


@subr("GXUNAME")
def s_gxuname(interp, args):
    return T.String("player")


@subr("FILE-LENGTH")
def s_file_length(interp, args):
    ch = args[0] if args else None
    data = getattr(ch, "_filedata", None)
    if data is not None:
        return T.Fix(len(data))
    wbuf = getattr(ch, "_wbuf", None)
    return T.Fix(len(wbuf) if wbuf is not None else 0)


@subr("ACCESS")
def s_access(interp, args):
    """<ACCESS channel n> — seek to byte n (random access; RECORD positions the
    log for append)."""
    ch = args[0] if args else None
    n = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    if getattr(ch, "_wbuf", None) is not None:
        ch._wpos = n
    elif getattr(ch, "_filedata", None) is not None:
        ch._filepos = n
    return ch if ch is not None else T.Fix(0)


@subr("CHANNEL")
def s_channel(interp, args):
    return T.Vector([T.Fix(0) for _ in range(30)]).chtype("CHANNEL")


@subr("SAVE")
def s_save(interp, args):
    """<SAVE [filename]> -> snapshot the game state under that name; return T."""
    name = args[0].value if args and isinstance(args[0], T.String) else "*SAVE*"
    if not hasattr(interp, "_saves"):
        interp._saves = {}
    interp._saves[name] = interp.snapshot()
    return T.String("SAVED")      # MDL SAVE returns "SAVED" (the game checks this)


@subr("RESTORE")
def s_restore(interp, args):
    """<RESTORE [filename]> -> reload the snapshot; FALSE if none.

    (The real MDL RESTORE doesn't return on success -- it resumes the saved
    continuation; here the state is overlaid and the listener loop continues
    with the restored world, which is equivalent for play.)"""
    name = args[0].value if args and isinstance(args[0], T.String) else "*SAVE*"
    saves = getattr(interp, "_saves", {})
    if name not in saves:
        return T.False_()
    interp.restore(saves[name])
    return T.Atom("T")


# --- byte-strings (ch18) ---------------------------------------------------

@subr("BYTES")
def s_bytes(interp, args):
    """<BYTES size byte ...> — a byte-string of SIZE-bit FIX bytes (masked)."""
    size = args[0].value if args and isinstance(args[0], T.Fix) else 8
    mask = (1 << size) - 1
    elems = [T.Fix((a.value if isinstance(a, T.Fix) else 0) & mask) for a in args[1:]]
    return T.Bytes(elems, size)


@subr("IBYTES")
def s_ibytes(interp, args):
    """<IBYTES size length [element]> — a byte-string of LENGTH SIZE-bit bytes,
    each ELEMENT (default 0)."""
    size = args[0].value
    length = args[1].value
    e = args[2] if len(args) > 2 else None
    ev = (e.value & ((1 << size) - 1)) if isinstance(e, T.Fix) else 0
    return T.Bytes([T.Fix(ev) for _ in range(length)], size)


@subr("BYTE-SIZE")
def s_byte_size(interp, args):
    """<BYTE-SIZE byte-string> — the bit-width of each byte."""
    return T.Fix(getattr(args[0], "byte_size", 8))
