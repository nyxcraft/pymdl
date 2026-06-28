"""TTY output SUBRs: PRINC PRIN1 PRINT CRLF TERPRI.

MDL game runtimes are overwhelmingly TTY in/out; channels and READ arrive in Phase 3.
Output goes to ``interp.out``.
"""
from __future__ import annotations

from .. import types as T
from ..printer import unparse, princ
from .registry import subr


@subr("PRINC")
def s_princ(interp, args):
    interp.out.write(princ(args[0]))
    return args[0]


@subr("PRIN1")
def s_prin1(interp, args):
    interp.out.write(unparse(args[0]))
    return args[0]


@subr("PRINT")
def s_print(interp, args):
    interp.out.write("\n" + unparse(args[0]) + " ")
    return args[0]


@subr("PRINTSTRING")
def s_printstring(interp, args):
    """<PRINTSTRING str [channel] [count]> — write (up to count chars of) str."""
    s = args[0]
    if not isinstance(s, T.String):
        s = T.String(princ(s))
    n = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else len(s.value)
    interp.out.write(s.value[:n])
    return s


@subr("READSTRING")
def s_readstring(interp, args):
    """<READSTRING buffer channel breakchars> — read one input line into the
    STRING buffer; return the number of characters read.

    Input comes from interp.input_lines (a queue) so play can be scripted or
    driven from a real stdin reader installed by the play driver.
    """
    buf = args[0]
    line = interp._read_line()
    if isinstance(buf, T.String):
        # fill the buffer in place, preserving its length so <REST buf n> still
        # has trailing room for the parser's BACK walk
        need = buf.offset + len(line)
        if len(buf.store) < need:
            buf.store.extend(" " * (need - len(buf.store)))
        for i, ch in enumerate(line):
            buf.store[buf.offset + i] = ch
    return T.Fix(len(line))


@subr("READCHR")
def s_readchr(interp, args):
    """Consume/return the line terminator after READSTRING (newline)."""
    return T.Character("\n")


@subr("CRLF")
def s_crlf(interp, args):
    interp.out.write("\n")
    return T.Atom("T")


@subr("TERPRI")
def s_terpri(interp, args):
    interp.out.write("\n")
    return args[0] if args else T.Atom("T")
