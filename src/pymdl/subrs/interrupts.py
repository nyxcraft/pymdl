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

from .. import types as T
from ..env import MDLError
from .registry import subr
from .. import eval as _ev
from .assoc import putprop, getprop
from .oblist import get_oblist


def _is(o, tn):
    return getattr(o, "type_name", None) == tn


def _ind():
    return T.Atom("INTERRUPT")


def _empty_handler():
    return T.Vector([]).chtype("HANDLER")


def _process0():
    return T.Process(0)                       # "whatever PROCESS was running" (ch21.5.2)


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
        putprop(interp, ih.nth(1), _ind(), ih)
        return ih
    if not args:
        raise MDLError("EVENT needs a name")
    pri = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    which = args[2] if len(args) > 2 else None
    natom = _name_atom(interp, args[0])
    item = _assoc_item(interp, natom, which)
    existing = getprop(interp, item, _ind())
    if _is(existing, "IHEADER"):
        return existing
    ih = make_iheader(item, pri)
    putprop(interp, item, _ind(), ih)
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
        h.set(1, first)
        h.set(2, ih)
        if first.length() > 0:
            first.set(2, h)
        ih.set(3, h)
        return h
    if len(args) < 2:
        raise MDLError("HANDLER needs an applicable", *args)
    process = args[2] if len(args) > 2 else _process0()
    return _add_handler(ih, args[1], process)


@subr("ON")
def s_on(interp, args):
    """<ON name applicable priority process which> = HANDLER over EVENT (ch21.6)."""
    if len(args) < 2:
        raise MDLError("ON needs: name applicable", *args)
    pri = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else 1
    process = args[3] if len(args) > 3 else _process0()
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
        putprop(interp, a.nth(1), _ind())        # remove association
        a.set(2, T.Fix(-1))
        return a
    natom = _name_atom(interp, a)
    which = args[1] if len(args) > 1 else None
    item = _assoc_item(interp, natom, which)
    ih = getprop(interp, item, _ind())
    if _is(ih, "IHEADER"):
        putprop(interp, item, _ind())
        ih.set(2, T.Fix(-1))
        return ih
    return T.False_()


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
            r = _ev.apply_evaluated(interp, h.nth(3), list(hargs))
            if _is(r, "DISMISS"):                # a handler dismissed the rest
                break
    finally:
        interp._int_level = prev
        _drain_queue(interp)
    return T.Atom("T")


@subr("INTERRUPT")
def s_interrupt(interp, args):
    """<INTERRUPT name arg...> -- fire a (usually program-defined) interrupt: run
    the enabled handlers, honoring priority vs INT-LEVEL (ch21.9).  Returns T if
    the interrupt is enabled (it may be queued), else #FALSE ()."""
    if not args:
        raise MDLError("INTERRUPT needs a name")
    if _is(args[0], "IHEADER"):
        ih = args[0]
    else:
        natom = _name_atom(interp, args[0])
        ih = getprop(interp, _assoc_item(interp, natom, None), _ind())
    if not _is(ih, "IHEADER") or ih.nth(2).value != 0:
        return T.False_()
    hargs = list(args[1:])
    if ih.nth(4).value <= getattr(interp, "_int_level", 0):
        interp.__dict__.setdefault("_int_queue", []).append((ih, hargs))
        return T.Atom("T")                       # queued; will run when level drops
    _run_handlers(interp, ih, hargs)
    return T.Atom("T")


@subr("DISMISS")
def s_dismiss(interp, args):
    """<DISMISS value ...> -- a handler's value of TYPE DISMISS stops the rest of
    the action list (ch21.3/21.7.3).  We return the value CHTYPEd to DISMISS."""
    val = args[0] if args else T.False_()
    return val.chtype("DISMISS") if hasattr(val, "chtype") else T.Atom("DISMISS").chtype("DISMISS")


# --- waiting (ch21.10) -----------------------------------------------------

@subr("SLEEP")
def s_sleep(interp, args):
    """<SLEEP time pred> -- suspend for *time* seconds, then return T (ch21.10.2).
    pred would early-return on an interrupt, but pymdl has no async interrupt
    source, so we simply wait the duration."""
    if args and isinstance(args[0], (T.Fix, T.Float)):
        t = float(args[0].value)
        if t > 0:
            time.sleep(t)
    return T.Atom("T")


@subr("HANG")
def s_hang(interp, args):
    """<HANG pred> -- wait for an interrupt (ch21.10.1).  pymdl has no async
    interrupt source, so HANG with a pred evaluates it once and returns it if
    non-FALSE; otherwise it would wait forever, which we report rather than do."""
    if args:
        r = _ev.apply_evaluated(interp, args[0], [])
        if not T.is_false(r):
            return r
    raise MDLError("HANG: no interrupt source to wake from (would hang forever)")
