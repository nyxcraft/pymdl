"""The superior job: a mini-DDT over the in-process PDP-10 (ch7.2).

On ITS, MDL ran as an inferior of DDT; the "RDB" package is a thin client
that hands the superior commands -- <VALRET "...">  strings for breakpoints
and label definitions, and the .BREAK-UUO symbol insertions SYM-TO-DDT
performs pair by pair.  pymdl plays the superior: this module owns the
symbol table and the breakpoint set the persistent Machine consults, parses
exactly the command shapes rdb.mud emits, and serves the DDT stop -- a small
examine/deposit/step/proceed loop over the live core, with addresses
rendered through the symbols it has been taught.

The symbol table is seeded from the release's own exports (the machine's
squoze.tab55 addresses), so interpreter locations render as FINIS, MPOPJ,
STACKF+3 from the first stop.
"""
from __future__ import annotations

import re

from . import types as T

_SQUOZE_CHARS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"


def squoze_name(w):
    """Decode a DDT squoze word (radix 40, six characters, flag bits above
    bit 32 ignored) back to the symbol text."""
    w &= (1 << 32) - 1
    out = []
    for _ in range(6):
        w, d = divmod(w, 40)
        out.append(_SQUOZE_CHARS[d])
    return "".join(reversed(out)).strip()


# the complete command vocabulary rdb.mud VALRETs (\x1b = altmode):
#   <octal>$B        set a breakpoint            (RBREAK)
#   <octal>$0B       clear the breakpoint there  (RUNBREAK)
#   <octal>/SYM::    define SYM as a label there (RFREEZE, no symbol table)
#   :CONTIN          proceed the inferior        (a no-op here: MDL returns)
_CMD_SET = re.compile(r"([0-7]+)\x1bB")
_CMD_CLEAR = re.compile(r"([0-7]+)\x1b0B")
_CMD_DEFSYM = re.compile(r"([0-7]+)/\s*([A-Za-z0-9$%.]+)::")


class MiniDDT:
    def __init__(self, interp):
        self.interp = interp
        self.syms = {}                  # name -> address (globals win)
        self.breaks = set()             # absolute breakpoint addresses
        self._render = []               # (addr, prio, name); prio 0 = global
        self._by_addr = None            # sorted [(addr, name)] cache

    # -- symbols -----------------------------------------------------------
    def defsym(self, name, addr, local=False):
        """Teach the DDT a symbol.  A LOCAL label (a module-internal name,
        possibly shared between modules) never displaces a global from the
        name lookup, but it does render addresses -- the point of carrying
        the era's local labels at all."""
        addr &= 0o777777
        if not local or name not in self.syms:
            self.syms[name] = addr
        self._render.append((addr, 1 if local else 0, name))
        self._by_addr = None

    def render(self, addr):
        """DDT-style symbolic rendering: the nearest symbol at or below the
        address (within 100 octal), as SYM or SYM+n; octal otherwise."""
        addr &= 0o777777
        if self._by_addr is None:
            best = {}
            for a, prio, name in self._render:
                cur = best.get(a)
                if cur is None or prio < cur[0]:
                    best[a] = (prio, name)
            self._by_addr = sorted((a, nm) for a, (_p, nm) in best.items())
        import bisect
        i = bisect.bisect_right(self._by_addr, (addr, "\x7f")) - 1
        if i >= 0:
            base, name = self._by_addr[i]
            if addr == base:
                return name
            if addr - base < 0o100:
                return "%s+%o" % (name, addr - base)
        return "%o" % addr

    # -- the VALRET side ---------------------------------------------------
    def valret(self, text):
        """Act on a command string the inferior VALRETs."""
        for m in _CMD_CLEAR.finditer(text):
            self.breaks.discard(int(m.group(1), 8))
        for m in _CMD_SET.finditer(text):
            self.breaks.add(int(m.group(1), 8))
        for m in _CMD_DEFSYM.finditer(text):
            self.defsym(m.group(2).upper(), int(m.group(1), 8))
        return True

    # -- the DDT stop ------------------------------------------------------
    def _emit(self, text):
        out = getattr(self.interp, "out", None)
        if out is not None:
            out.write(text)

    def _read_line(self):
        """One command line from the session's input channel; None at EOF."""
        from .subrs.io import s_readchr
        interp = self.interp
        ch = None
        for get in (interp.lval, interp.gval):
            try:
                ch = get("INCHAN")
                break
            except Exception:
                ch = None
        if ch is None:
            return None
        buf = []
        while True:
            try:
                c = s_readchr(interp, [ch])
            except Exception:
                return None
            if not isinstance(c, T.Character):
                return "".join(buf) if buf else None      # EOF
            if c.ch in ("\n", "\r"):
                return "".join(buf)
            buf.append(c.ch)

    def on_break(self, mach):
        """The stop: announce the breakpoint DDT-style, then a small command
        loop -- <octal>/ examine (an octal value after deposits), ^N step,
        $P (or EOF) proceed."""
        self._emit("\n$B  %s>>   %o\n"
                   % (self.render(mach.pc), mach.rd(mach.pc)))
        empties = 0
        while True:
            line = self._read_line()
            if line is None:
                return                              # EOF: proceed
            line = line.strip()
            if not line:
                # the TTY path serves line-terminator stubs (io._read_char):
                # a run of them means no scripted input -- proceed rather
                # than spin
                empties += 1
                if empties > 8:
                    return
                continue
            empties = 0
            if line in ("\x1bP", "$P", ":CONTIN"):
                return
            if line in ("\x0e", "^N"):              # step one instruction
                mach.step()
                self._emit("%s/   %o\n"
                           % (self.render(mach.pc), mach.rd(mach.pc)))
                continue
            m = re.match(r"^([0-7]+)/\s*([0-7]+)?$", line)
            if m:
                a = int(m.group(1), 8)
                if m.group(2) is not None:          # deposit
                    mach.wr(a, int(m.group(2), 8))
                self._emit("%s/   %o\n" % (self.render(a), mach.rd(a)))
                continue
            self._emit("?\n")


def ensure_ddt(interp):
    """The session's superior DDT, created on first need (loading the RDB
    tool is 'running under DDT') and wired to the persistent Machine.  Its
    table starts as the era developer's did: the release's FULL symbol
    table -- globals and local labels -- extracted from MIT's own dumped
    image (mdl/mudsav/ddt.syms55, the same link squoze.tab55 describes),
    with the machine's own service symbols as a fallback seed."""
    d = getattr(interp, "_ddt", None)
    if d is None:
        import os
        from . import pdp10
        d = MiniDDT(interp)
        interp._ddt = d
        m = pdp10._machine_for(interp)
        for n, a in m._syms.items():
            d.defsym(n, a)
        path = os.path.join(os.path.dirname(__file__),
                            "mdl", "mudsav", "ddt.syms55")
        try:
            with open(path) as f:
                for line in f:
                    if line.startswith(";"):
                        continue
                    parts = line.split()
                    if len(parts) >= 3:
                        d.defsym(parts[0], int(parts[1], 8),
                                 local=parts[2] == "L")
        except (OSError, ValueError):
            pass
        m.breaks = d.breaks
        m.on_break = d.on_break
    return d
