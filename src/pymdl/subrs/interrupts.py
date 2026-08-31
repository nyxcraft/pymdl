"""Interrupts (ch21) -- the OS-independent core.

An interrupt associates an IHEADER (a priority + a list of HANDLERs) with a name.
External interrupts (CHAR/GC/CLOCK/IPC/BLOCKED/READ/WRITE/...) have no event
source in pymdl's environment -- the host never signals them -- so they can be
registered but never auto-fire.  The synchronous, program-defined interrupts of
ch21.9 work fully: <ON name fcn pri> registers a handler and <INTERRUPT name
args> runs the enabled handlers (highest-priority IHEADER) in order, stopping if
a handler returns a DISMISS.  <INTERRUPT> may also fire "artificial" occurrences
of the standard interrupts.

Data model (both PRIMTYPE VECTOR, ch21.5):
  IHEADER [name  disabled?(0/-1)  first-HANDLER  priority]
  HANDLER [next  prev-or-IHEADER  applicable  process]
A zero-length HANDLER ([] chtyped HANDLER) terminates the doubly-linked list.
"""

from __future__ import annotations

import time
import weakref

from .. import eval as _ev
from .. import types as T
from ..env import MDLError
from .assoc import getprop, putprop
from .oblist import get_oblist
from .registry import subr


def _is(o, tn):
    return getattr(o, "type_name", None) == tn


def _ind(natom=None):
    """The indicator an IHEADER hangs off its item under.  READ/WRITE/CHAR monitors
    all hang off the same locative/CHANNEL item, so qualify the indicator by the
    interrupt name (an ATOM is ==? only to a same-named one) -- otherwise a READ and
    a WRITE monitor on the same cell would collide in association space (their
    locative items are now ==?, ch13)."""
    nm = natom.name if isinstance(natom, T.Atom) else natom
    # READ and WRITE monitors can share one locative item, so those two hang
    # under the name ATOM itself -- <GET locative READ!-INTERRUPTS> / <GET
    # locative WRITE!-INTERRUPTS> (21.5.1, witnessed on the 55).  CHAR (on a
    # CHANNEL item) and the rest stay under plain INTERRUPT -- code like
    # DEBUGR reads its CHAR IHEADER via <GET ,INCHAN INTERRUPT>.
    if nm in ("READ", "WRITE"):
        return T.Atom(nm, "INTERRUPTS")
    return T.Atom("INTERRUPT")


def _empty_handler():
    return T.Vector([]).chtype("HANDLER")


def _process0():
    return T.Process(0)  # "whatever PROCESS was running" (ch21.5.2)


def _proc_arg(p):
    """A HANDLER's slot 4 is a PROCESS or ``#PROCESS 0`` (21.5.2); a plain FIX 0
    written for it means the latter -- the era's own initial CHAR handler, made
    by <ON "CHAR" ,QUITTER 8 0 ,INCHAN>, holds ``#PROCESS 0`` of TYPE PROCESS."""
    if isinstance(p, T.Fix) and p.value == 0 and p.type_name == "FIX":
        return _process0()
    return p


def make_iheader(name, priority):
    return T.Vector([name, T.Fix(0), _empty_handler(), T.Fix(priority)]).chtype("IHEADER")


def _name_atom(interp, name):
    """Resolve an interrupt name to its ATOM in the INTERRUPTS oblist (ch21.1)."""
    if isinstance(name, T.Atom):
        return name
    if isinstance(name, T.String):
        ob = get_oblist(interp, "INTERRUPTS")
        a = ob.table.get(name.value)
        if a is None:
            a = T.Atom(name.value, "INTERRUPTS")
            ob.table[name.value] = a
        return a
    return name


def _assoc_item(interp, name_atom, which):
    """The object the IHEADER is associated on: the CHANNEL/LOCATIVE for
    CHAR/READ/WRITE, else the name ATOM (ch21.5.1)."""
    nm = name_atom.name if isinstance(name_atom, T.Atom) else None
    if which is not None and nm in ("CHAR", "READ", "WRITE"):
        return which
    return name_atom


# IHEADER/HANDLER are PRIMTYPE VECTOR; .items is a read-only slice, so mutate via
# .set(i, val) (1-based).  Layout: IHEADER [1 name, 2 disabled?, 3 first-HANDLER,
# 4 priority]; HANDLER [1 next, 2 prev/IHEADER, 3 applicable, 4 process].


def _handlers(ih):
    """The IHEADER's HANDLERs, front to back."""
    out = []
    h = ih.nth(3)
    while h.length() > 0:
        out.append(h)
        h = h.nth(1)
    return out


def _add_handler(ih, applicable, process):
    first = ih.nth(3)
    h = T.Vector([first, ih, applicable, process]).chtype("HANDLER")
    if first.length() > 0:
        first.set(2, h)
    ih.set(3, h)
    return h


def _remove_handler(h):
    nxt, prev = h.nth(1), h.nth(2)
    if _is(prev, "IHEADER"):
        prev.set(3, nxt)
    else:
        prev.set(1, nxt)
    if nxt.length() > 0:
        nxt.set(2, prev)
    return h


# --- create / associate ----------------------------------------------------


@subr("EVENT")
def s_event(interp, args):
    """<EVENT name priority which> -> an enabled IHEADER (created+associated, or
    the existing one); <EVENT iheader> re-associates+enables one (ch21.2/21.4)."""
    if args and _is(args[0], "IHEADER"):
        ih = args[0]
        ih.set(2, T.Fix(0))
        putprop(interp, ih.nth(1), getattr(ih, "_aind", None) or _ind(), ih)
        return ih
    if not args:
        raise MDLError("EVENT needs a name")
    pri = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    which = args[2] if len(args) > 2 else None
    natom = _name_atom(interp, args[0])
    item = _assoc_item(interp, natom, which)
    ind = _ind(natom)
    existing = getprop(interp, item, ind)
    if _is(existing, "IHEADER"):
        return existing
    ih = make_iheader(item, pri)
    ih._aind = ind  # remember the indicator (for <EVENT iheader>)
    putprop(interp, item, ind, ih)
    if isinstance(natom, T.Atom) and natom.name == "CLOCK":
        _add_timer(interp, "CLOCK", 0.5, repeat=True)  # ITS slow-clock (ch21.8.6)
    if isinstance(natom, T.Atom) and natom.name == "GC":
        _arm_gc(interp)
        _arm(interp)  # Python gc -> "GC" (ch21.8.4)
    if isinstance(natom, T.Atom) and natom.name in ("BLOCKED", "UNBLOCKED"):
        interp._block_armed = True
        _arm(interp)  # input wait -> ch21.8.7-8
    if isinstance(natom, T.Atom) and natom.name in ("READ", "WRITE"):
        _register_monitor(interp, natom.name, which, ih)  # ch21.8.9 monitors
    if isinstance(natom, T.Atom) and natom.name == "CHAR":
        interp._char_armed = True
        _arm(interp)  # input chars -> ch21.8.1
    return ih


@subr("HANDLER")
def s_handler(interp, args):
    """<HANDLER iheader applicable process> -> a new HANDLER at the front of the
    list; <HANDLER iheader handler> re-adds a removed one (ch21.3)."""
    if not args or not _is(args[0], "IHEADER"):
        raise MDLError("HANDLER needs an IHEADER", *args)
    ih = args[0]
    if len(args) >= 2 and _is(args[1], "HANDLER"):
        h = args[1]
        first = ih.nth(3)
        if first is h:
            return h  # already at the front: re-adding is a no-op
        # a handler must never become its own successor -- a self-cycle in the
        # linked list hangs _handlers.  DEBUG re-adds its (still-installed) front
        # CHAR-HANDLER on every <DEBUG>; the guard above makes that idempotent.
        h.set(1, first)
        h.set(2, ih)
        if first.length() > 0:
            first.set(2, h)
        ih.set(3, h)
        return h
    if len(args) < 2:
        raise MDLError("HANDLER needs an applicable", *args)
    process = _proc_arg(args[2]) if len(args) > 2 else _process0()
    return _add_handler(ih, args[1], process)


@subr("ON")
def s_on(interp, args):
    """<ON name applicable priority process which> = HANDLER over EVENT (ch21.6)."""
    if len(args) < 2:
        raise MDLError("ON needs: name applicable", *args)
    pri = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else 1
    if len(args) > 2 and not isinstance(args[2], T.Fix):
        # the 55 (2026-08-16): <ON "AB" 1 "A"> is SECOND-ARG-WRONG-TYPE EVENT
        # -- ON builds its HANDLER over an EVENT, and the banner names the
        # SUBR that rejected the argument rather than the one called
        e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("EVENT"))
        e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom("EVENT")]
        raise e
    process = _proc_arg(args[3]) if len(args) > 3 else _process0()
    which = args[4] if len(args) > 4 else None
    ev_args = [args[0], T.Fix(pri)] + ([which] if which is not None else [])
    ih = s_event(interp, ev_args)
    return _add_handler(ih, args[1], process)


@subr("OFF")
def s_off(interp, args):
    """<OFF handler> removes one action; <OFF iheader> or <OFF name which>
    disassociates and disables the IHEADER (ch21.4)."""
    if not args:
        raise MDLError("OFF needs an argument")
    a = args[0]
    if _is(a, "HANDLER"):
        return _remove_handler(a)
    if _is(a, "IHEADER"):
        putprop(interp, a.nth(1), getattr(a, "_aind", None) or _ind())  # remove assoc
        a.set(2, T.Fix(-1))
        return a
    pre = (
        not isinstance(a, T.String)
        or get_oblist(interp, "INTERRUPTS").table.get(a.value) is not None
    )
    natom = _name_atom(interp, a)
    which = args[1] if len(args) > 1 else None
    item = _assoc_item(interp, natom, which)
    ind = _ind(natom)
    ih = getprop(interp, item, ind)
    if _is(ih, "IHEADER"):
        putprop(interp, item, ind)
        ih.set(2, T.Fix(-1))
        if isinstance(natom, T.Atom) and natom.name in ("CLOCK", "REALT", "RUNT"):
            _add_timer(interp, natom.name, None, repeat=False)  # disarm its timer
        if isinstance(natom, T.Atom) and natom.name == "GC":
            _disarm_gc(interp)
            _arm(interp)
        if isinstance(natom, T.Atom) and natom.name in ("READ", "WRITE"):
            reg = getattr(interp, "_rmon" if natom.name == "READ" else "_wmon", None)
            if reg is not None:
                reg.pop(_loc_key(which), None)
        return ih
    # nothing to turn off is an error (21.4; the 55: <OFF "QUUX"> -> *ERROR*
    # "QUUX" NOT-HANDLED OFF; a name atom that exists precedes the string)
    e = MDLError("NOT-HANDLED", a)
    e._era_args = ([natom] if pre and isinstance(natom, T.Atom) else []) + [
        a,
        T.Atom("NOT-HANDLED", "ERRORS"),
        T.Atom("OFF"),
    ]
    raise e


@subr("ENABLE")
def s_enable(interp, args):
    if args and _is(args[0], "IHEADER"):
        args[0].set(2, T.Fix(0))
    return args[0] if args else T.False_()


@subr("DISABLE")
def s_disable(interp, args):
    if args and _is(args[0], "IHEADER"):
        args[0].set(2, T.Fix(-1))
    return args[0] if args else T.False_()


# --- levels / firing -------------------------------------------------------


@subr("INT-LEVEL")
def s_int_level(interp, args):
    """<INT-LEVEL [fix]> -> the previous interrupt level; sets it if given.
    Lowering it runs any queued interrupts now eligible (ch21.7.2)."""
    prev = getattr(interp, "_int_level", 0)
    if args and isinstance(args[0], T.Fix):
        interp._int_level = args[0].value
        if interp._int_level < prev:
            _drain_queue(interp)
    return T.Fix(prev)


def _drain_queue(interp):
    q = getattr(interp, "_int_queue", None)
    if not q:
        return
    level = getattr(interp, "_int_level", 0)
    ready = [item for item in q if item[0].nth(4).value > level]
    if not ready:
        return
    interp._int_queue = [item for item in q if item not in ready]
    for ih, hargs in ready:
        _run_handlers(interp, ih, hargs)


def _run_handlers(interp, ih, hargs):
    prev = getattr(interp, "_int_level", 0)
    interp._int_level = ih.nth(4).value
    try:
        for h in _handlers(ih):
            # ch21.5.2: a HANDLER may name a PROCESS to run in.  If that PROCESS
            # is suspended (started, RESUMABLE), the handler genuinely runs on top
            # of ITS stack via a greenlet switch -- so <RESUMER> is right and a
            # DISMISS-with-activation unwinds THAT process (DEBUGR's ^N).  A
            # never-started PROCESS falls back to a context flip for <ME>.
            proc = h.nth(4)
            run_in = (
                proc
                if isinstance(proc, T.Process) and proc.id != 0 and proc.state == "RESUMABLE"
                else None
            )
            if run_in is not None and getattr(run_in, "_greenlet", None) is not None:
                from .process import run_handler_in

                r = run_handler_in(interp, run_in, h.nth(3), list(hargs))
            else:
                from ..env import DismissTransfer

                saved = getattr(interp, "_current_process", None)
                if run_in is not None:
                    from .process import enter

                    enter(interp, run_in)
                interp._in_handler = getattr(interp, "_in_handler", 0) + 1
                try:
                    r = _ev.apply_evaluated(interp, h.nth(3), list(hargs))
                except DismissTransfer as dt:
                    r = dt.value  # <DISMISS val> ended the handler
                finally:
                    interp._in_handler -= 1
                    if run_in is not None and saved is not None:
                        enter(interp, saved)
            if _is(r, "DISMISS"):  # a handler dismissed the rest
                break
    finally:
        interp._int_level = prev
        _drain_queue(interp)
    return T.Atom("T")


def _find_ih(interp, name, which=None):
    if _is(name, "IHEADER"):
        return name
    natom = _name_atom(interp, name)
    return getprop(interp, _assoc_item(interp, natom, which), _ind(natom))


def _fire(interp, ih, hargs):
    """Deliver an occurrence of *ih*: run its handlers now if its priority beats
    the current INT-LEVEL, else queue it (ch21.7).  Returns T if enabled."""
    if not _is(ih, "IHEADER") or ih.nth(2).value != 0:
        return T.False_()
    if ih.nth(4).value <= getattr(interp, "_int_level", 0):
        interp.__dict__.setdefault("_int_queue", []).append((ih, hargs))
        return T.Atom("T")  # queued; runs when level drops
    _run_handlers(interp, ih, hargs)
    return T.Atom("T")


@subr("INTERRUPT")
def s_interrupt(interp, args):
    """<INTERRUPT name arg...> -- fire a (usually program-defined) interrupt: run
    the enabled handlers, honoring priority vs INT-LEVEL (ch21.9).  Returns T if
    the interrupt is enabled (it may be queued), else #FALSE ()."""
    if not args:
        raise MDLError("INTERRUPT needs a name")
    return _fire(interp, _find_ih(interp, args[0]), list(args[1:]))


# --- emulated event sources (ch21.8): real timers, delivered at safe points ----
# MDL interrupts are POLLED, not preemptive (ch21.7.1): they occur "at well-
# defined points" -- here, at the EVAL poll below and during SLEEP/HANG waits.
# A timer is {name, interval, next, repeat}; when due it enqueues an occurrence.


def _arm(interp):
    # _int_armed gates the throttled EVAL poll, which delivers only the
    # poll-driven sources (timers, IPC, GC, input BLOCK).  "CHAR" is NOT
    # poll-delivered -- it is handled in env._after_input off _char_armed -- so it
    # must not arm the poll (else the appendix-5 init CHAR handler would leave the
    # poll on for every program, for a source the poll never services).
    interp._int_armed = (
        len(getattr(interp, "_int_timers", ()))
        + (1 if getattr(interp, "_ipc", None) else 0)
        + (1 if interp._gc_cb else 0)
        + (1 if getattr(interp, "_block_armed", False) else 0)
        # a live terminal: the poll checks it for typed interrupt
        # characters (^S/^O/^G) during a running eval (ch1.2).  Only
        # interactive sessions set _tty_fd, so batch/tests pay nothing.
        + (1 if getattr(interp, "_tty_fd", None) is not None else 0)
    )


def _add_timer(interp, name, interval, repeat):

    timers = interp._int_timers
    timers[:] = [t for t in timers if t["name"] != name]  # one per name
    if interval is not None:
        timers.append(
            {
                "name": name,
                "interval": float(interval),
                "next": time.monotonic() + float(interval),
                "repeat": repeat,
            }
        )
    _arm(interp)


def _poll(interp):
    """Check timers/IPC and deliver any due/queued interrupts (a safe poll point)."""

    if getattr(interp, "_ipc", None):
        from . import ipc

        ipc.drain_ipc(interp)
    if interp._gc_pending:
        _drain_gc(interp)
    timers = getattr(interp, "_int_timers", None)
    if timers:
        now = time.monotonic()
        due = [t for t in timers if now >= t["next"]]
        for t in due:
            if t["repeat"]:
                t["next"] = now + t["interval"]
            else:
                timers.remove(t)
            ih = _find_ih(interp, T.String(t["name"]))
            if _is(ih, "IHEADER"):
                _fire(interp, ih, [])
        if due:
            _arm(interp)
    _drain_tty(interp)
    _drain_queue(interp)


def _drain_tty(interp):
    """During a running EVAL, check the live terminal (``interp._tty_fd``) for typed
    interrupt characters (ch1.2 / ch21.8.1): deliver each *active* one (^S/^O/^G) as
    a "CHAR" interrupt -- so QUITTER aborts -- and buffer the rest in ``_tty_pushback``
    for a subsequent <TYI>, so the poll never steals the program's own input."""
    fd = getattr(interp, "_tty_fd", None)
    if fd is None:
        return
    import os
    import select

    try:
        if not select.select([fd], [], [], 0)[0]:
            return
        data = os.read(fd, 256)
    except (OSError, ValueError):
        return
    if not data:
        return
    active = getattr(interp, "_active_chars", None)
    if active is None:
        active = set(_DEFAULT_ACTIVE)
    ch = interp.gval("INCHAN") if interp.gassigned("INCHAN", None) else T.False_()
    ih = _find_ih(interp, T.String("CHAR"), which=ch)
    pushback = interp.__dict__.setdefault("_tty_pushback", [])
    for c in data.decode("latin-1"):
        if c in active and _is(ih, "IHEADER") and ih.nth(2).value == 0:
            _fire(interp, ih, [T.Character(c), ch])  # may abort (QUITTER)
        else:
            pushback.append(c)


# called from eval at a throttled cadence when sources are armed (see eval.py)
def poll_hook(interp):
    _poll(interp)


_ev._int_poll = poll_hook  # install the EVAL poll hook (no-op until armed)


@subr("REALTIMER")
def s_realtimer(interp, args):
    """<REALTIMER N> -- after this, "REALT" occurs every N real seconds; <REALTIMER
    0> stops it; <REALTIMER> returns the current N or #FALSE () (ch21.8.14)."""
    if not args:
        for t in getattr(interp, "_int_timers", ()):
            if t["name"] == "REALT":
                return T.Fix(int(t["interval"]))
        return T.False_()
    n = args[0].value
    _add_timer(interp, "REALT", None if n == 0 else n, repeat=True)
    return args[0]


@subr("RUNTIMER")
def s_runtimer(interp, args):
    """<RUNTIMER N> -- "RUNT" occurs once, N seconds of run time later; <RUNTIMER>
    returns the seconds left or #FALSE () (ch21.8.14).  pymdl approximates run
    time with elapsed wall time."""

    if not args:
        for t in getattr(interp, "_int_timers", ()):
            if t["name"] == "RUNT":
                return T.Fix(max(0, int(t["next"] - time.monotonic())))
        return T.False_()
    _add_timer(interp, "RUNT", args[0].value, repeat=False)
    return args[0]


# --- READ/WRITE monitors (ch21.8.9): fire when a monitored slot is used --------
# A monitor is set via a locative `which`; we key the slot so the read/write hooks
# (eval._apply_index and the NTH/PUT subrs) can find it.  These cannot be queued.


def _loc_key(loc):
    if not isinstance(loc, T.Locative):
        return None
    if loc.kind == "struct":
        return ("s", id(loc.container), loc.key)
    if loc.kind == "dict":
        return ("g", loc.key)
    if loc.kind == "list":
        return ("l", id(loc.container), loc.key)
    return None


def _register_monitor(interp, name, which, ih):
    key = _loc_key(which)
    if key is None:
        return
    reg = "_rmon" if name == "READ" else "_wmon"
    interp.__dict__.setdefault(reg, {})[key] = ih
    if key[0] == "l":  # an LVAL-stack monitor: arm the cheap SET/LVAL hook
        interp.__dict__[reg + "_lval"] = True


def _fire_unqueued(interp, ih, hargs):
    """READ/WRITE occurrences cannot be queued (ch21.8.9): error if INT-LEVEL is
    too high, else run the handlers now."""
    if not _is(ih, "IHEADER") or ih.nth(2).value != 0:
        return
    if ih.nth(4).value <= getattr(interp, "_int_level", 0):
        raise MDLError("READ/WRITE interrupt cannot be queued at this INT-LEVEL")
    _run_handlers(interp, ih, hargs)


def _frame_obj(interp, opname):
    f = T.Atom(opname)
    f.type_name = "FRAME"  # a stand-in #FRAME naming the op
    return f


def monitor_read(interp, struct, index):
    reg = getattr(interp, "_rmon", None)
    if reg:
        ih = reg.get(("s", id(struct), index))
        if ih is not None:
            loc = T.Locative("struct", struct, index, "LOCV")
            _fire_unqueued(interp, ih, [loc, _frame_obj(interp, "NTH")])


def monitor_write(interp, struct, index, newval):
    reg = getattr(interp, "_wmon", None)
    if reg:
        ih = reg.get(("s", id(struct), index))
        if ih is not None:
            loc = T.Locative("struct", struct, index, "LOCV")
            _fire_unqueued(interp, ih, [loc, newval, _frame_obj(interp, "PUT")])


def monitor_gval(interp, name, oblist):
    """READ monitor on an ATOM's GVAL slot (ch21.8.9), keyed off a GLOC locative."""
    reg = getattr(interp, "_rmon", None)
    if reg:
        ih = reg.get(("g", (name, oblist)))
        if ih is not None:
            loc = T.Locative("dict", interp.gvals, (name, oblist), "LOCD")
            _fire_unqueued(interp, ih, [loc, _frame_obj(interp, "GVAL")])


def monitor_setg(interp, name, oblist, newval):
    """WRITE monitor on an ATOM's GVAL slot (ch21.8.9)."""
    reg = getattr(interp, "_wmon", None)
    if reg:
        ih = reg.get(("g", (name, oblist)))
        if ih is not None:
            loc = T.Locative("dict", interp.gvals, (name, oblist), "LOCD")
            _fire_unqueued(interp, ih, [loc, newval, _frame_obj(interp, "SETG")])


def monitor_lval(interp, name, opname="LVAL"):
    """READ monitor on an ATOM's current local binding (ch21.8.9), keyed off the
    LLOC locative ("l", id(stack), top-index) -- so a read of `.atom` / BOUND? /
    ASSIGNED? fires it, just as GVAL reads fire a GLOC monitor."""
    reg = getattr(interp, "_rmon", None)
    if not reg:
        return
    stk = interp.lvals.get(name)
    if not stk:
        return
    ih = reg.get(("l", id(stk), len(stk) - 1))
    if ih is not None:
        loc = T.Locative("list", stk, len(stk) - 1, "LOCD")
        _fire_unqueued(interp, ih, [loc, _frame_obj(interp, opname)])


def monitor_setlval(interp, name, newval):
    """WRITE monitor on an ATOM's current local binding (ch21.8.9), keyed off LLOC."""
    reg = getattr(interp, "_wmon", None)
    if not reg:
        return
    stk = interp.lvals.get(name)
    if not stk:
        return
    ih = reg.get(("l", id(stk), len(stk) - 1))
    if ih is not None:
        loc = T.Locative("list", stk, len(stk) - 1, "LOCD")
        _fire_unqueued(interp, ih, [loc, newval, _frame_obj(interp, "SET")])


# --- input-driven sources: BLOCKED / UNBLOCKED (ch21.8.7-8) ----------------
# Called from env._read_line around a real (blocking) terminal read.


def on_input_block(interp):
    ih = _find_ih(interp, T.String("BLOCKED"))
    if _is(ih, "IHEADER") and ih.nth(2).value == 0:
        from .process import _current

        _fire(interp, ih, [_current(interp)])


def on_input_unblock(interp):
    ih = _find_ih(interp, T.String("UNBLOCKED"))
    if _is(ih, "IHEADER") and ih.nth(2).value == 0:
        ch = interp.gval("INCHAN") if interp.gassigned("INCHAN", None) else T.False_()
        _fire(interp, ih, [ch])


# --- CHAR source (ch21.8.1): "interesting" input characters ------------------
# Our REPL is line-based, so we scan each input line for "active" characters,
# fire "CHAR" (char, channel) for each, and omit them from the stream (the
# manual: the interrupting character "is omitted from the input stream").

_DEFAULT_ACTIVE = "\x07\x13\x0f"  # ^G ^S ^O (ch21.8.1 initial set)


@subr("ACTIVATE-CHARS")
def s_activate_chars(interp, args):
    """<ACTIVATE-CHARS string> -- set the characters that cause a "CHAR" input
    interrupt; <ACTIVATE-CHARS> returns the current set (ch21.8.1)."""
    if args and isinstance(args[0], T.String):
        # kept as an ORDERED string: MDL 105 itself answers the set in the
        # order given -- the initial answer is appendix 5's own
        # <STRING <ASCII 7> <ASCII 19> <ASCII 15>>, ^G ^S ^O, and pymdl's
        # sorted() answered ^G ^O ^S (mdl105 differential, 2026-08-28)
        seen = []
        for c in args[0].value:
            if c not in seen:
                seen.append(c)
        interp._active_chars = "".join(seen)
        return args[0]
    cur = getattr(interp, "_active_chars", None)
    if cur is None:
        cur = _DEFAULT_ACTIVE
        interp._active_chars = cur
    return T.String("".join(cur))


@subr("QUITTER")
def s_quitter(interp, args):
    """The built-in "CHAR" handler for ^S/^O/^G on ,INCHAN (ch21.8.1 / ch1.2).

    ch16.8: ^S (and, in the Tenex/Tops-20 versions, ^O) "causes it to stop what
    is happening and return to the FRAME .LERR\\ !-INTERRUPTS, returning the ATOM
    T" -- i.e. exactly <ERRET T .LERR>, which is a RECOVERABLE return of T at
    the current error/LISTEN level, not an abort to level 1.  ^G is the
    *error-like* interrupt: it enters a nested LISTEN level (ch16.7)."""
    c = args[0].ch if args and isinstance(args[0], T.Character) else ""
    # ^O is ^S only OFF ITS.  16.8 puts it in parentheses -- "(In the Tenex and
    # Tops-20 versions, ^O also has the same effect)" -- and MDL 55 under ITS
    # agrees: measured 2026-08-31, a typed ^S answers T while a typed ^O
    # answers nothing at all.  Treating them alike gave ITS a ^S it never had.
    if c == "\x0f" and getattr(interp, "os_name", "ITS") == "ITS":
        return T.False_()
    if c in ("\x13", "\x0f"):  # ^S (and ^O off ITS): <ERRET T .LERR>
        from .control import _frame_obj, _top_frame
        from .errctl import s_erret

        return s_erret(interp, [T.Atom("T"), _frame_obj(_top_frame(interp))])
    if c == "\x07":  # ^G: recoverable interrupt (ch1.2)
        # enter a nested LISTEN level; when <ERRET value> (or end of input) exits it,
        # this handler returns and the interrupted evaluation RESUMES from here.
        from .errctl import _error_level

        _error_level(interp, [], is_error=False)
    return T.False_()


def on_input_chars(interp, line):
    """Fire "CHAR" for each active character in *line* and return the line with
    those characters removed (called from env._read_line when CHAR is armed)."""
    active = getattr(interp, "_active_chars", None)
    if active is None:
        active = set(_DEFAULT_ACTIVE)
    if not any(c in active for c in line):
        return line
    ch = interp.gval("INCHAN") if interp.gassigned("INCHAN", None) else T.False_()
    ih = _find_ih(interp, T.String("CHAR"), which=ch)
    out = []
    for c in line:
        if c in active and _is(ih, "IHEADER") and ih.nth(2).value == 0:
            _fire(interp, ih, [T.Character(c), ch])
        else:
            out.append(c)
    return "".join(out)


# --- GC source (ch21.8.4): Python's gc, surfaced as the MDL "GC" interrupt ----


def _gc_callback_factory(interp):
    # A WEAK reference, because `gc.callbacks` is a global list that outlives
    # any one Interpreter.  Closing over `interp` directly made the callback
    # pin its interpreter -- and everything the interpreter reached -- for the
    # life of the process: a run of three test files ended with ten of these
    # installed, ten whole interpreters unreachable but uncollectable, and
    # every Python collection calling all ten to append a dict to a
    # _gc_pending list that nothing would ever drain.  Those dicts are
    # themselves GC-tracked, so each collection had more to trace than the
    # last.  Found by sampling the suite: this trivial callback held 1.77s.
    ref = weakref.ref(interp)

    def _cb(phase, info):
        if phase == "stop":  # just after a Python collection
            ip = ref()
            if ip is not None:
                ip._gc_pending.append(info)

    _cb._interp_ref = ref
    return _cb


def _forget_dead_gc_callbacks():
    """Drop callbacks whose interpreter is gone.

    Deliberately NOT done from a finalizer: a finalizer runs during a
    collection, and `gc.callbacks` is being iterated by index at that moment,
    so removing from it there can make CPython skip the next callback.  Here
    it runs while arming, which is never inside a collection."""
    import gc

    for cb in [
        c
        for c in gc.callbacks
        if getattr(c, "_interp_ref", None) is not None and c._interp_ref() is None
    ]:
        try:
            gc.callbacks.remove(cb)
        except ValueError:
            pass


def _arm_gc(interp):
    import gc

    if interp._gc_cb is None:
        _forget_dead_gc_callbacks()
        cb = _gc_callback_factory(interp)
        interp._gc_cb = cb
        gc.callbacks.append(cb)


def _disarm_gc(interp):
    import gc

    cb = interp._gc_cb
    if cb is not None:
        try:
            gc.callbacks.remove(cb)
        except ValueError:
            pass
        interp._gc_cb = None


def _drain_gc(interp):
    pend = interp._gc_pending
    if not pend:
        return
    n = len(pend)
    pend.clear()
    ih = _find_ih(interp, T.String("GC"))
    if _is(ih, "IHEADER"):
        for _ in range(n):  # (seconds, cause, initiator) ch21.8.4
            _fire(interp, ih, [T.Float(0.0), T.Fix(0), T.Atom("GC")])


@subr("RUNINT")
def s_runint(interp, args):
    """<RUNINT handler arg...> -- apply an interrupt *handler* to its arguments
    (ch21.5.2).  The handler's PROCESS slot would direct which PROCESS runs it;
    pymdl shares LVALs across PROCESSes, so we apply it in the current one."""
    if not args:
        raise MDLError("RUNINT needs a handler")
    return _ev.apply_evaluated(interp, args[0], list(args[1:]))


@subr("DISMISS")
def s_dismiss(interp, args):
    """<DISMISS value activation int-level> (ch21.7.3).  With an *activation*, it
    returns *value* from that ACTIVATION (an ERRET/RETURN-like transfer), after
    setting INT-LEVEL (the *int-level* arg, else leaving it).  With no activation,
    it returns to the place interrupted from: we yield a DISMISS-typed value,
    which stops the rest of the handler action list (ch21.3)."""
    val = args[0] if args else T.False_()
    if len(args) > 1 and args[1] is not None and not T.is_false(args[1]):
        from ..env import ErretTransfer, ReturnTransfer
        from .errctl import _error_frames, _resolve_frame

        act = _resolve_frame(interp, args[1])
        if act is not None:
            if len(args) > 2 and isinstance(args[2], T.Fix):
                interp._int_level = args[2].value
            errs = _error_frames(interp)
            raise (ErretTransfer if act in errs else ReturnTransfer)(act, val)
    from ..env import DismissTransfer
    from .type_ops import _shallow_copy

    dval = (
        _shallow_copy(val).chtype("DISMISS")
        if hasattr(val, "chtype")
        else T.Atom("DISMISS").chtype("DISMISS")
    )
    if getattr(interp, "_in_handler", 0):
        raise DismissTransfer(dval)  # exits the handler application (ch21.7.3)
    return dval


# --- waiting (ch21.10) -----------------------------------------------------


def _wait(interp, deadline, pred):
    """Wait until *deadline* (monotonic, or None=forever), polling emulated
    interrupt timers in small slices so they fire during the wait; if *pred* is
    given, evaluate it after each poll and return its value when non-FALSE, else
    None at the deadline."""
    while True:
        _poll(interp)
        if pred is not None:
            r = _ev.apply_evaluated(interp, pred, [])
            if not T.is_false(r):
                return r
        now = time.monotonic()
        if deadline is not None and now >= deadline:
            return None
        nxt = deadline if deadline is not None else now + 3600
        for t in getattr(interp, "_int_timers", ()):
            nxt = min(nxt, t["next"])
        slice_ = min(max(nxt - now, 0.0), 0.05)
        time.sleep(slice_ if slice_ > 0 else 0.01)


@subr("SLEEP")
def s_sleep(interp, args):
    """<SLEEP time pred> -- suspend for *time* seconds, then return T (ch21.10.2);
    emulated interrupt timers fire during the wait, and a non-FALSE *pred*
    (evaluated on each interrupt) returns early."""
    t = float(args[0].value) if args and isinstance(args[0], (T.Fix, T.Float)) else 0.0
    pred = args[1] if len(args) > 1 and T.is_applicable(args[1]) else None
    if t <= 0:
        _poll(interp)
        return T.Atom("T")
    r = _wait(interp, time.monotonic() + t, pred)
    return r if r is not None else T.Atom("T")


@subr("HANG")
def s_hang(interp, args):
    """<HANG pred> -- hang interruptibly until *pred* (evaluated on each emulated
    interrupt) returns non-FALSE (ch21.10.1).  With no armed interrupt source
    nothing can change, so rather than hang forever we evaluate *pred* once and,
    if still FALSE, report it."""
    pred = args[0] if args and T.is_applicable(args[0]) else None
    if pred is not None:
        r = _ev.apply_evaluated(interp, pred, [])
        if not T.is_false(r):
            return r
    if not getattr(interp, "_int_timers", None):
        raise MDLError("HANG: no interrupt source to wake from (would hang forever)")
    return _wait(interp, None, pred)
