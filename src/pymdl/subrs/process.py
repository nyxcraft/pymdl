"""Coroutines -- PROCESS / RESUME and friends (ch20).

MDL coroutines are cooperative and single-threaded: a PROCESS saves/restores the
interpreter's control stack ("depth of application, position within each applied
function"), and only one PROCESS ever runs at a time -- control is handed back
and forth by RESUME.  pymdl is a recursive tree-walker, so to freeze a
computation at arbitrary depth and continue it later we swap the call stack with
``greenlet`` -- a tiny cooperative-coroutine library that does exactly what
MDL's control-stack swap did (single-threaded, no concurrency).  This is the
faithful analog of the original mechanism, unlike OS threads.

greenlet is an *optional* dependency: the core interpreter (loading/playing the
game) never uses coroutines, and the side-effect-free ch20 SUBRs (PROCESS the
TYPE, <PROCESS>, STATE, ME, MAIN, RESUMER) work with pure stdlib.  Only the
stack-swapping SUBRs (RESUME/SUICIDE/BREAK-SEQ) need greenlet; without it they
raise a clear error rather than crashing.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError, ErretTransfer
from .registry import subr
from .. import eval as _ev


def _greenlet():
    try:
        import greenlet
    except ImportError:                      # pragma: no cover - optional dep
        raise MDLError(
            "coroutine RESUME needs the optional 'greenlet' package "
            "(pip install greenlet)")
    return greenlet


def enter(interp, proc):
    """Make *proc* the running PROCESS: interp._current_process, and
    interp._frames becomes ITS control stack (ch20: each PROCESS has its own;
    the FRAME walk of one never crosses into another's, and DEBUGR's
    FRAME-COUNT of the stepped process sees only that process's EVAL frames)."""
    interp._current_process = proc
    fl = proc.__dict__.get("_frames")
    if fl is None:
        fl = proc._frames = []
    interp._frames = fl


def _init(interp):
    """Set up MAIN as the running PROCESS (pure stdlib; no greenlet needed yet)."""
    if getattr(interp, "_main_process", None) is not None:
        return
    main = T.Process(1)
    main.state = "RUNNING"
    main.started = True
    main._greenlet = None                    # captured lazily on first RESUME
    interp._main_process = main
    main._frames = interp.__dict__.setdefault("_frames", [])   # MAIN's stack
    enter(interp, main)
    interp._proc_counter = 1
    interp.setg("THIS-PROCESS", main)
    interp.set_lval("THIS-PROCESS", main)    # appendix-5: <SET THIS-PROCESS <SETG ...>>


def _current(interp):
    _init(interp)
    return interp._current_process


class _HandlerCall:
    """Switched into a suspended PROCESS to run an interrupt handler on top of
    its stack (ch21.5.2); the result is switched back to the requester."""
    __slots__ = ("requester", "fn", "args")

    def __init__(self, requester, fn, args):
        self.requester, self.fn, self.args = requester, fn, args


class _XferReq:
    """Delivered to a suspended PROCESS instead of a RESUME value: raise this
    transfer there (20.8: GO/RETURN/AGAIN/ERRET "given arguments which lie in
    another PROCESS ... effectively restart the PROCESS of its argument")."""
    __slots__ = ("exc",)

    def __init__(self, exc):
        self.exc = exc


def transfer_into(interp, owner, exc):
    """Restart *owner* (RESUMABLE) by raising *exc* -- a Return/Again/Go/
    ErretTransfer whose target lies on its stack -- at its wake-up point;
    the caller then waits as after a RESUME (the 55: <RETURN 99 .A2> with
    .A2 P2's PROG activation restarts P2, whose later <RESUME 77 <MAIN>>
    is the RETURN's value)."""
    return _switch(interp, owner, _XferReq(exc))


class _AbandonBreakseq(Exception):
    """A handler running in another PROCESS did a nonlocal exit there (DISMISS
    with an activation, ch21.7.3): the computation interrupted in THIS process is
    abandoned -- unwind it back to the BREAK-SEQ / resume boundary."""


def run_handler_in(interp, target, fn, hargs):
    """Apply *fn* (an interrupt handler) to *hargs* ON *target*'s own stack
    (ch21.5.2, a HANDLER's PROCESS slot): switch to the suspended process handing
    it a _HandlerCall; its _switch wake-loop runs the application there and
    switches the result back.  If the handler instead exits nonlocally (DISMISS
    with an ACTIVATION, as DEBUGR's ^N/^O/^R continuation does into READER's
    DEBUG-RDR PROG), the unwind happens in *target*'s stack and the computation
    interrupted HERE is abandoned (ch21.7.3)."""
    cur = interp._current_process
    r = _switch(interp, target, _HandlerCall(cur, fn, hargs))
    if getattr(cur, "abandon_handler", False):
        cur.abandon_handler = False
        raise _AbandonBreakseq(r)
    return r


def _run_breakseq(interp, proc):
    """EVAL any BREAK-SEQ thunks queued on *proc*, LIFO, in this PROCESS (ch20.7.1)."""
    while proc.breakseq:
        floor = getattr(proc, "dismiss_floor", None)
        try:
            _ev.evaluate(interp, proc.breakseq.pop())
        except _AbandonBreakseq:
            proc.dismiss_floor = floor    # the abandoned eval's DISMISS floor dies with it


def _proc_body(interp, proc, first_value):
    """A worker greenlet: apply the starter to its first value; when it returns,
    the PROCESS becomes DEAD and control passes to its resumer (ch20.5.2)."""
    try:
        # 20.7: "the LVAL of THIS-PROCESS in a RUNABLE (new) PROCESS is what
        # ME always returns" -- the process's own binding (the 55 answers
        # PROCESS for <TYPE .THIS-PROCESS> in a starter)
        interp.bind("THIS-PROCESS", proc)
        _run_breakseq(interp, proc)
        if type(first_value) is _XferReq:
            raise first_value.exc
        result = _ev.apply_evaluated(interp, proc.starter, [first_value])
        err = None
    except BaseException as e:                # propagate to the resumer
        result, err = None, e
    back = proc.resumer or interp._main_process
    proc.state = "DEAD"
    back.state = "RUNNING"
    back.error = err
    enter(interp, back)
    back._greenlet.switch(result)            # hand control back; never returns


def _switch(interp, target, value):
    """Hand control to *target* (delivering *value*) and block the caller until it
    is RESUMEd again; return the value it is then handed."""
    g = _greenlet()
    _init(interp)
    cur = interp._current_process
    if cur._greenlet is None:                # capture the running greenlet lazily
        cur._greenlet = g.getcurrent()
    if target._greenlet is None and target is not interp._main_process:
        gl = g.greenlet(lambda v: _proc_body(interp, target, v))
        if interp._main_process._greenlet is not None:
            gl.parent = interp._main_process._greenlet
        target._greenlet = gl
    if cur.state == "RUNNING":
        cur.state = "RESUMABLE"
    target.state = "RUNNING"
    if target is not interp._main_process:       # <MAIN> never has a resumer (ch20.7.2/.4)
        target.resumer = cur
    enter(interp, target)
    back = target._greenlet.switch(value)    # -> target; returns when resumed
    if cur.error is not None:
        e = cur.error
        cur.error = None
        raise e
    # a _HandlerCall wake: another PROCESS asks us to run an interrupt handler on
    # top of our suspended stack (ch21.5.2).  Apply it here, hand the result
    # back, and wait again for our real resumption.  A nonlocal exit from the
    # handler (DISMISS with an activation, ch21.7.3) propagates DOWN OUR stack --
    # the requester's interrupted computation is flagged abandoned.
    if type(back) is _XferReq:               # restarted by a transfer (20.8)
        raise back.exc
    while type(back) is _HandlerCall:
        hc = back
        from ..env import DismissTransfer
        interp._in_handler = getattr(interp, "_in_handler", 0) + 1
        try:
            res = _ev.apply_evaluated(interp, hc.fn, hc.args)
        except DismissTransfer as dt:
            res = dt.value                   # <DISMISS val> ended the handler
        except BaseException:
            hc.requester.abandon_handler = True
            raise
        finally:
            interp._in_handler -= 1
        back = _switch(interp, hc.requester, res)
    _run_breakseq(interp, cur)
    return back


# --- the SUBRs -------------------------------------------------------------

@subr("PROCESS")
def s_process(interp, args):
    """<PROCESS starter> -> a new RUNABLE PROCESS (not yet run); starter is
    applied to one argument when the PROCESS is first RESUMEd (ch20.3)."""
    _init(interp)
    if not args or not T.is_applicable(args[0]):
        raise MDLError("PROCESS needs an APPLICABLE starter", *args)
    interp._proc_counter += 1
    p = T.Process(interp._proc_counter, args[0])
    p._greenlet = None
    import weakref
    interp.__dict__.setdefault("_procs", weakref.WeakSet()).add(p)
    # ch20: from now on binding visibility is per-PROCESS (one process's LVALs
    # are invisible to another except via the 20.8 env-arg SUBRs)
    interp._multiproc = True
    return p


@subr("RESUME")
def s_resume(interp, args):
    """<RESUME retval [process]> -- start/continue *process*, handing it *retval*;
    returns the value the next RESUME hands back (ch20.4).  *process* defaults to
    the RESUMER of the current PROCESS."""
    _init(interp)
    retval = args[0] if args else T.False_()
    if len(args) > 1:
        target = args[1]
    else:
        target = interp._current_process.resumer
        if target is None:
            raise MDLError("RESUME: no resumer to default to")
    if not isinstance(target, T.Process):
        raise MDLError("RESUME needs a PROCESS", target)
    if target.state == "DEAD":
        raise MDLError("RESUME of a DEAD process", target)
    return _switch(interp, target, retval)


@subr("STATE")
def s_state(interp, args):
    """<STATE process> -> RUNABLE / RUNNING / RESUMABLE / DEAD (an ATOM, ch20.2)."""
    p = args[0]
    if not isinstance(p, T.Process):
        raise MDLError("STATE needs a PROCESS", p)
    return T.Atom(p.state)


@subr("ME")
def s_me(interp, args):
    """<ME> -> the PROCESS in which it is evaluated (ch20.7.3)."""
    return _current(interp)


@subr("MAIN")
def s_main(interp, args):
    """<MAIN> -> the initial PROCESS, #PROCESS 1 (ch20.7.2)."""
    _init(interp)
    return interp._main_process


@subr("RESUMER")
def s_resumer(interp, args):
    """<RESUMER [process]> -> the PROCESS that last RESUMEd it (<ME> by default),
    else #FALSE () (ch20.7.4)."""
    p = args[0] if args else _current(interp)
    if not isinstance(p, T.Process):
        raise MDLError("RESUMER needs a PROCESS", p)
    return p.resumer if p.resumer is not None else T.False_()


@subr("SUICIDE")
def s_suicide(interp, args):
    """<SUICIDE retval [process]> -- like RESUME, but mark the current PROCESS
    DEAD (it cannot be MAIN) (ch20.7.5)."""
    _init(interp)
    cur = interp._current_process
    if cur is interp._main_process:
        raise MDLError("SUICIDE: MAIN cannot die")
    retval = args[0] if args else T.False_()
    target = args[1] if len(args) > 1 else cur.resumer
    if not isinstance(target, T.Process):
        raise MDLError("SUICIDE needs a PROCESS", target)
    if target.state == "DEAD":
        raise MDLError("SUICIDE into a DEAD process", target)
    cur.state = "DEAD"
    return _switch(interp, target, retval)   # cur is dead; this never returns


def _stepped_evaluate(interp, obj):
    """EVAL hook for single-step mode (ch20.7.6).  When the running PROCESS is
    being 1STEP'd, RESUME its stepper with an EVLIN TUPLE before evaluating and an
    EVLOUT TUPLE after, so the stepper sees each EVAL begin and finish.  A DISMISS
    retval at an EVLIN suppresses breaks for the nested EVALs of that call (the
    stepper still sees its EVLOUT)."""
    proc = getattr(interp, "_current_process", None)
    if proc is None or proc.stepping_by is None:
        return _ev._evaluate(interp, obj)        # not actually being stepped
    proc.eval_depth += 1
    d = proc.eval_depth
    # push a real EVAL frame (ch16): real MDL pushes one per EVAL recursion, and
    # steppers count them -- DEBUGR's FRAME-COUNT walks <FRAME <RESUMER>> tallying
    # frames whose FUNCT is EVAL to derive the display depth.  Only while stepped.
    from ..env import Activation
    frames = interp.__dict__.setdefault("_frames", [])
    act = _ev.eval_frame_for(interp, obj)    # <EVAL obj>'s own frame stands
    own = act is None
    if own:
        act = Activation(None)
        act.funct = _ev._EVAL_ATOM
        act._argvals = [obj]
        act._below = frames[-1] if frames else _ev.process_bottom(interp)
        act._process = proc
        frames.append(act)
    try:
        suppressed = proc.dismiss_floor is not None and d > proc.dismiss_floor
        if not suppressed:
            # ch20.7.6: "the TUPLE contains the ATOM EVLIN and the arguments to
            # EVAL" -- the payload is the argument TUPLE itself, not the bare
            # object.  Both era steppers read it so: MEND takes <1 <2 tup>>
            # unconditionally, and DEBUGR unwraps <1 .ARG> whenever the payload
            # is a non-empty TUPLE (i.e. always).  EVLOUT hands the bare result.
            tup = T.Vector([T.Atom("EVLIN"),
                            T.Vector([obj]).chtype("TUPLE")]).chtype("TUPLE")
            r = _switch(interp, proc.stepping_by, tup)
            if proc.stepping_by is not None and getattr(r, "type_name", None) == "DISMISS":
                proc.dismiss_floor = d
        # this EVAL's frame is already up: the evaluator's own EVAL-frame
        # push (eval._eval_framed) reuses it instead of stacking a second
        interp._hookframe = act
        try:
            result = _ev._evaluate(interp, obj)
        finally:
            interp._hookframe = None
        if proc.stepping_by is not None and not (
                proc.dismiss_floor is not None and d > proc.dismiss_floor):
            tup = T.Vector([T.Atom("EVLOUT"), result]).chtype("TUPLE")
            _switch(interp, proc.stepping_by, tup)
            if proc.dismiss_floor == d:
                proc.dismiss_floor = None
        return result
    except ErretTransfer as t:
        # this EVAL's own frame is the target (a stepper's <ERRET v .TLF>
        # into a frame it captured at an earlier break, 20.8): the EVAL
        # returns v -- the era's frame return
        if t.target is act:
            return t.value
        raise
    finally:
        if own:
            _ev._pop_frame(interp, act)
        act.dead = True
        proc.eval_depth -= 1


def _late_evlout(interp, result):
    """EVLOUT for an EVAL that BEGAN before its process entered single-step mode
    (ch20.7.6 fires at every EVAL exit, checked dynamically).  Called from the
    plain evaluate() path when stepping turned on mid-eval; delivers the EVLOUT
    and ignores the stepper's retval (the eval is already finished)."""
    proc = getattr(interp, "_current_process", None)
    if proc is None or proc.stepping_by is None:
        return
    if proc.dismiss_floor is not None:       # inside a DISMISSed subtree
        return
    tup = T.Vector([T.Atom("EVLOUT"), result]).chtype("TUPLE")
    _switch(interp, proc.stepping_by, tup)


@subr("1STEP")
def s_1step(interp, args):
    """<1STEP process> -- put *process* into single-step mode and return it
    (ch20.7.6).  Thereafter each RESUME of it stops before and after every EVAL,
    handing the stepper an EVLIN/EVLOUT TUPLE."""
    _init(interp)
    p = args[0] if args else None
    if not isinstance(p, T.Process):
        raise MDLError("1STEP needs a PROCESS", p)
    if p.state == "DEAD":
        raise MDLError("1STEP of a DEAD process", p)
    if p.stepping_by is None:
        interp._any_stepping = getattr(interp, "_any_stepping", 0) + 1
    p.stepping_by = interp._current_process
    p.dismiss_floor = None
    p.eval_depth = 0
    return p


@subr("FREE-RUN")
def s_free_run(interp, args):
    """<FREE-RUN process> -- take *process* out of single-step mode (ch20.7.7).
    Only the PROCESS that 1STEP'd it may; otherwise returns #FALSE ()."""
    _init(interp)
    p = args[0] if args else None
    if not isinstance(p, T.Process):
        raise MDLError("FREE-RUN needs a PROCESS", p)
    if p.stepping_by is not interp._current_process:
        return T.False_()
    p.stepping_by = None
    p.dismiss_floor = None
    interp._any_stepping = max(0, getattr(interp, "_any_stepping", 0) - 1)
    return p


@subr("BREAK-SEQ")
def s_break_seq(interp, args):
    """<BREAK-SEQ any process> -- arrange that when *process* (RESUMABLE) is next
    RESUMEd it first EVALs *any* (LIFO if stacked), then resumes normally (ch20.7.1)."""
    if len(args) < 2 or not isinstance(args[1], T.Process):
        raise MDLError("BREAK-SEQ needs: any process", *args)
    proc = args[1]
    if proc.state != "RESUMABLE":
        raise MDLError("BREAK-SEQ needs a RESUMABLE process", proc)
    proc.breakseq.append(args[0])
    return proc


# install the EVAL single-step hook (a no-op until some PROCESS is 1STEP'd)
_ev._step_hook = _stepped_evaluate
