"""The resumable-frame protocol (ch11.6.2 across reboots; the research's
option 5, staged).

The recursive evaluator stays exactly as it is; when a session opts in
(``interp._resumable``, set by the repl alongside _park_saves), the
instrumented constructs RECORD themselves on ``interp._rstack`` as they
run -- small mutable records of (what I am, where I stand, values so
far), popped on every exit.  A frontier construct that is NOT
instrumented (a SUBR/FSUBR outside the transparent set) bumps
``interp._opaque`` for its dynamic extent instead.

At <SAVE> time the record stack is serializable iff ``_opaque`` is zero
-- every pending Python frame is then described by a record -- and the
records pickle INTO THE SAME GRAPH as the world snapshot, so the
bindings and forms they reference are the snapshot's own objects.

<RESTORE> of such a save rebuilds the recursion OUTSIDE-IN: each
record's resumer re-enters its construct's own code with the saved
position, obtaining the still-pending inner value by resuming the next
record -- so the real Python nesting comes back, and control transfers
(RETURN/AGAIN/ERRET) propagate through genuinely enclosing frames.  The
innermost pending value is the SAVE call itself, which therefore
returns "RESTORED" exactly where it stood.

Records (mutable lists; slot 0 the tag):
  ["call", app, arg_forms, vals, i, phase]   a FORM application: evaluating
        arg i ('args') or inside the applied thing ('applied')
  ["fbody", func, body, i, bound]            a FUNCTION body at form i, with
        its (name, bind-id) list for the unwind
  ["prog", body, i, repeat?, bound]          PROG/REPEAT body position
  ["cond", clauses, ci, fi]                  COND at clause ci, form fi
  ["andor", items, i, is_and]                AND/OR at argument i
"""
from __future__ import annotations

from . import types as T

# applicables that record their OWN construct frames (or, like SAVE, ARE
# the resume point): their dynamic extent is not opaque
TRANSPARENT = set()


def mark_transparent(fn):
    """Add *fn* to TRANSPARENT -- and its argcheck wrapper, if it has one.

    This set is tested by IDENTITY (``app.fn in TRANSPARENT``), and
    argcheck.wrap replaces a checked SUBR's function with a wrapper, so
    registering only the original silently drops the SUBR out of the set.
    That is how a SAVE taken inside a MAPF stopped being able to resume
    (test_save_inside_mapf_resumes_across_the_reboot)."""
    TRANSPARENT.add(fn)
    from .subrs.registry import REGISTRY
    for app in REGISTRY.values():
        w = getattr(app, "fn", None)
        if w is not None and getattr(w, "_unchecked", None) is fn:
            TRANSPARENT.add(w)
    return fn


def transparent(fn):
    return mark_transparent(fn)


def enabled(interp):
    return getattr(interp, "_resumable", False)


def push(interp, rec):
    interp._rstack.append(rec)
    return rec


def pop(interp, rec):
    st = interp._rstack
    if st and st[-1] is rec:
        st.pop()
    else:                                    # unwound past us (a transfer)
        while st and st[-1] is not rec:
            st.pop()
        if st:
            st.pop()


class opaque:
    """Dynamic extent of an un-instrumented applicable."""
    def __init__(self, interp):
        self.interp = interp

    def __enter__(self):
        self.interp._opaque += 1

    def __exit__(self, *exc):
        self.interp._opaque -= 1


def unsafe_reason(interp):
    """Why the pending state cannot be serialized, or None when it can.
    A SUSPENDED coroutine PROCESS is as opaque as compiled code: its
    continuation lives in a greenlet stack, which no record describes."""
    for p in list(interp.__dict__.get("_procs", ())):
        if getattr(p, "state", None) == "RESUMABLE" \
                and getattr(p, "_greenlet", None) is not None:
            return "SUSPENDED PROCESS"      # (its parked stack is usually
    if getattr(interp, "_opaque", 0):       # also opaque -- name the cause)
        return "OPAQUE CODE ACTIVE"
    if not getattr(interp, "_rstack", None):
        return "NO PENDING PROGRAM"
    return None


def serializable(interp):
    return enabled(interp) and unsafe_reason(interp) is None


def capture(interp):
    """The record stack, for pickling WITH the snapshot (same graph)."""
    return list(interp._rstack)


def resume(interp, records):
    """Rebuild the saved recursion and run it to completion; returns the
    outermost record's value (the restored top-level form's result)."""
    records = list(records)

    def resume_from(k):
        if k >= len(records):
            return T.String("RESTORED")      # the SAVE call, returning again
        rec = records[k]
        inner = lambda: resume_from(k + 1)
        return _RESUMERS[rec[0]](interp, rec, inner)

    interp._rstack = []
    interp._opaque = 0
    return resume_from(0)


# --- per-construct resumers (each re-enters the construct's own code) -----

def _resume_call(interp, rec, inner):
    from . import eval as _ev
    _tag, app, arg_forms, vals, i, phase = rec
    if phase == "applied":
        # the applied thing itself is pending (deeper records describe it);
        # for the innermost SAVE call the inner() IS the return value
        return inner()
    vals = list(vals)
    vals.append(inner())                     # the arg being evaluated
    if arg_forms[i + 1:]:
        vals.extend(_ev._eval_seq(interp, arg_forms[i + 1:]))
    return _ev.apply_evaluated(interp, app, vals)


def _resume_fbody(interp, rec, inner):
    from . import eval as _ev
    from .env import Activation, AgainTransfer, ReturnTransfer
    _tag, func, body, i, bound = rec
    act = Activation(getattr(func, "actname", None))
    interp.activations.append(act)
    try:
        first = True
        while True:
            try:
                val = T.EMPTY_FALSE
                start = i + 1 if first else 0
                if first:
                    val = inner()
                    first = False
                for f in body[start:]:
                    if getattr(f, "type_name", None) == "DECL":
                        continue
                    val = _ev.evaluate(interp, f)
                return val
            except AgainTransfer as ag:
                if ag.activation is act:
                    continue
                raise
            except ReturnTransfer as rt:
                if rt.activation is act:
                    return rt.value
                raise
    finally:
        interp.activations.pop()
        for name, bid in reversed(bound):
            try:
                interp.unbind(name, bid)
            except Exception:
                pass


def _resume_prog(interp, rec, inner):
    from .subrs.control import resume_prog
    return resume_prog(interp, rec, inner)


def _resume_cond(interp, rec, inner):
    from .subrs.control import resume_cond
    return resume_cond(interp, rec, inner)


def _resume_mapf(interp, rec, inner):
    from .subrs.control import resume_mapf
    return resume_mapf(interp, rec, inner)


def _resume_andor(interp, rec, inner):
    from . import eval as _ev
    _tag, items, i, is_and = rec
    val = inner()
    if is_and:
        if T.is_false(val):
            return val
        for f in items[i + 1:]:
            val = _ev.evaluate(interp, f)
            if T.is_false(val):
                return val
        return val
    if not T.is_false(val):
        return val
    for f in items[i + 1:]:
        val = _ev.evaluate(interp, f)
        if not T.is_false(val):
            return val
    return T.False_()


_RESUMERS = {"call": _resume_call, "fbody": _resume_fbody,
             "prog": _resume_prog, "cond": _resume_cond,
             "andor": _resume_andor, "mapf": _resume_mapf}
