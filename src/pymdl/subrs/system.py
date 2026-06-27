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
    # deterministic placeholder until a faithful PRNG lands (scoring/combat)
    interp._rng = (getattr(interp, "_rng", 12345) * 1103515245 + 12345) & ((1 << 31) - 1)
    return T.Fix(interp._rng - (1 << 30))
