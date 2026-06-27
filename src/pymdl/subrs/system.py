"""System / interrupt / scoping SUBRs.

The interrupt subsystem (HANDLER/EVENT/ON/OFF/DISMISS/INT-LEVEL) and lexical
blocking (BLOCK/ENDBLOCK) are stubbed enough to let the world files load and run;
faithful interrupt semantics and a real search-path are later work.
"""
from __future__ import annotations

from .. import types as T
from .registry import subr
from .oblist import get_oblist


# --- interrupt system (stubs) ----------------------------------------------

@subr("HANDLER")
def s_handler(interp, args):
    return T.False_()


@subr("EVENT")
def s_event(interp, args):
    return args[0] if args else T.False_()


@subr("ON")
def s_on(interp, args):
    return args[0] if args else T.Atom("T")


@subr("OFF")
def s_off(interp, args):
    return T.False_()


@subr("DISMISS")
def s_dismiss(interp, args):
    return args[0] if args else T.False_()


@subr("INT-LEVEL")
def s_int_level(interp, args):
    return T.Fix(0)


# --- lexical blocking (search path) ----------------------------------------

@subr("BLOCK")
def s_block(interp, args):
    # <BLOCK (oblist ...)> pushes a read/lookup path; tracked loosely for now
    interp._block_stack = getattr(interp, "_block_stack", [])
    interp._block_stack.append(args[0] if args else T.False_())
    return args[0] if args else get_oblist(interp, "INITIAL")


@subr("ENDBLOCK")
def s_endblock(interp, args):
    stack = getattr(interp, "_block_stack", [])
    if stack:
        stack.pop()
    return T.Atom("T")


# --- misc system -----------------------------------------------------------

@subr("RESET")
def s_reset(interp, args):
    return args[0] if args else T.False_()      # rewind a channel: no-op for TTY


@subr("XUNAME")
def s_xuname(interp, args):
    return T.String("player")


@subr("UNAME")
def s_uname(interp, args):
    return T.String("player")


@subr("GET-NAME")
def s_get_name(interp, args):
    return T.False_()           # fall back to XUNAME in START


@subr("GETSYS")
def s_getsys(interp, args):
    return T.False_()


@subr("GC")
def s_gc(interp, args):
    return T.Fix(0)             # Python manages storage; report "0 reclaimed"


@subr("BLOAT")
def s_bloat(interp, args):
    return T.Fix(0)


@subr("QUIT")
def s_quit(interp, args):
    raise SystemExit(0)


@subr("RANDOM")
def s_random(interp, args):
    """A deterministic, well-distributed PRNG returning a non-negative 35-bit
    FIX (so <MOD <RANDOM> n> is 0..n-1).  <RANDOM seed> reseeds.  Uses a
    full-period xorshift so the low bits the game relies on are unbiased,
    unlike a plain LCG."""
    if args and isinstance(args[0], T.Fix):
        interp._rng = (args[0].value & ((1 << 35) - 1)) or 0x1234567
    x = getattr(interp, "_rng", 0x9E3779B9)
    x ^= (x << 13) & ((1 << 64) - 1)
    x ^= x >> 7
    x ^= (x << 17) & ((1 << 64) - 1)
    interp._rng = x & ((1 << 64) - 1)
    return T.Fix((interp._rng >> 20) & ((1 << 35) - 1))


def _channel(status=196691):
    """A minimal CHANNEL structure.  Field 3 is the open/status word; the
    high-score RECORD loop polls it -- 196691 means 'done/idle' so RECORD's
    <RETURN T> fires instead of looping forever on an IPC server we don't have."""
    v = T.Vector([T.Fix(0) for _ in range(20)])
    v.set(3, T.Fix(status))
    return v.chtype("CHANNEL")


@subr("OPEN")
def s_open(interp, args):
    # we have no real filesystem; return an idle channel so channel-status code
    # (RECORD high-score logging, scripts) completes cleanly rather than crashing.
    return _channel()


@subr("CLOSE")
def s_close(interp, args):
    return args[0] if args else T.False_()
