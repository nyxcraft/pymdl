"""pymac for tell.mud — the assembly routines, in Python.

These are the ~16 hand-assembled PDP-10 routines from tell.mud (and, in the
1978-04 dated source, a few that live in crufty.1/pobl.1).  They are I/O and
string/system primitives that can't be interpreted, so the multi-version loader
installs these instead of the assembly source.  Where pymdl already has a core
implementation (TELL, DSKDATE, GXUNAME, GET-NAME, GETSYS) we reuse it.
"""
from __future__ import annotations

from .. import types as T
from ..subrs.registry import REGISTRY
from ..env import MDLError


def _sub(name, fn):
    return name, T.Subr(name, fn)


def install(interp):
    g = interp.gvals

    # TELL: the headline assembly routine -- reuse the single Python impl
    # (registered by subrs.prelude even under core_only).
    if "TELL" in REGISTRY:
        g[("TELL", None)] = REGISTRY["TELL"]

    # DSKDATE / GXUNAME / GET-NAME / GETSYS are tell.mud routines too, but pymdl
    # already registers them as builtins; leave those in place if present.

    # STARTER: number of the starting room batch -- the game uses <STARTER> as 1.
    def starter(interp, args):
        return T.Fix(1)

    # STRINGP: predicate, true for STRING / PSTRING (PRIMTYPE STRING).
    def stringp(interp, args):
        o = args[0]
        true = isinstance(o, T.String) or getattr(o, "primtype", None) == "STRING"
        return T.Atom("T") if true else T.False_()

    # PSTRING: a "packed string" -- model as the STRING itself (PRIMTYPE WORD in
    # the original; for us a STRING value is sufficient for the game's use).
    def pstring(interp, args):
        s = args[0]
        if isinstance(s, T.String):
            return s.chtype("PSTRING") if hasattr(s, "chtype") else s
        return s

    # READST / READSTRING: read a line of input into the reader string.
    def readst(interp, args):
        line = ""
        rd = getattr(interp, "input_reader", None)
        lines = getattr(interp, "input_lines", None)
        if lines:
            line = lines.pop(0)
        elif rd:
            try:
                line = rd()
            except EOFError:
                line = ""
        s = T.String(line)
        interp.setg("READER-STRING", s)
        return s

    # TTY-INIT / TTY-UNINIT / CTRL-S / CLEAR-UV: terminal setup -- no-ops here
    # (pymdl uses host stdio).  CLEAR-UV zeroes a uvector in place.
    def noop_t(interp, args):
        return T.Atom("T")

    def clear_uv(interp, args):
        uv = args[0]
        if isinstance(uv, T._Seq):
            for i in range(1, uv.length() + 1):
                uv.set(i, T.Fix(0))
        return uv

    # ATMFIX: ATOM -> the FIX an atom names (parser tokens); FIXSTR: FIX -> STRING.
    def atmfix(interp, args):
        o = args[0]
        return o if isinstance(o, T.Fix) else T.Fix(0)

    def fixstr(interp, args):
        o = args[0]
        return T.String(str(o.value) if isinstance(o, T.Fix) else "")

    # --- parser-oblist assembly routines (pobl.1) -------------------------
    # A POBLIST is a hash structure of (string -> value); we back it with a
    # Python dict stashed on the object so PLOOKUP/PINSERT work for the game.
    def _pkey(o):
        if isinstance(o, T.String):
            return o.value
        if isinstance(o, T.Atom):
            return o.name
        return str(getattr(o, "value", o))

    def pinsert(interp, args):           # <PINSERT string poblist value>
        s, pobl = args[0], args[1]
        val = args[2] if len(args) > 2 else T.False_()
        name = _pkey(s)
        d = getattr(pobl, "_pdict", None)
        if d is None:
            try:
                d = pobl._pdict = {}
            except Exception:
                d = None
        if d is not None:
            d[name] = val
        # Also intern the word as an ATOM in the WORDS oblist with GVAL=value, so
        # <LOOKUP str <GET WORDS OBLIST>> and ,that-atom resolve -- the net effect
        # the real (assembly) parser relies on, e.g. ADD-BUNCHER.
        wob = interp.oblists.get("WORDS")
        if wob is not None:
            if name not in wob.table:
                wob.table[name] = T.Atom(name, "WORDS")
            interp.setg(name, val, "WORDS")
        return val

    def plookup(interp, args):           # <PLOOKUP string poblist>
        s, pobl = args[0], args[1]
        d = getattr(pobl, "_pdict", None) or {}
        return d.get(_pkey(s), T.False_())

    def oget(interp, args):              # <OGET ...> object get -- stub
        return T.False_()

    def excruciating(interp, args):     # EXCRUCIATINGLY-UNTASTEFUL-CODE -- stub
        return T.False_()

    for name, fn in [("STARTER", starter), ("STRINGP", stringp),
                     ("PSTRING", pstring), ("READST", readst),
                     ("READSTRING", readst), ("TTY-INIT", noop_t),
                     ("TTY-UNINIT", noop_t), ("CTRL-S", noop_t),
                     ("CLEAR-UV", clear_uv), ("ATMFIX", atmfix),
                     ("FIXSTR", fixstr), ("PINSERT", pinsert),
                     ("PLOOKUP", plookup), ("OGET", oget),
                     ("EXCRUCIATINGLY-UNTASTEFUL-CODE", excruciating)]:
        g[(name, None)] = T.Subr(name, fn)
