"""The evaluator — EVAL / APPLY (Phase 2).

Implements the core of MDL evaluation:

* self-evaluating: FIX FLOAT STRING CHARACTER FALSE SUBR FSUBR FUNCTION
* ATOM            -> its LVAL
* FORM <f a b>    -> resolve f (GVAL-then-LVAL if an ATOM), apply to a b
* LIST/VECTOR/UVECTOR -> a new structure of evaluated elements (segments splice)
* SEGMENT         -> spliced where it appears inside a structure / arg list

Application: SUBR (args pre-evaluated), FSUBR (args raw), FUNCTION (bind the
arg-list, run the body).  ``"OPTIONAL"``/``"AUX"``/``"ARGS"``/``"TUPLE"`` and
quoted params are supported; ``#DECL`` in a body is skipped (Phase 3 enforces it).
"""

from __future__ import annotations

from . import types as T
from .env import (
    UNASSIGNED,
    Activation,
    AgainTransfer,
    ErretTransfer,
    Frame,
    Interpreter,
    MDLError,
    RetryTransfer,
    ReturnTransfer,
    Unbound,
)

_MAX_DEPTH = 1200  # MDL-call depth; runaway loops -> catchable MDLError
# (new_interpreter raises sys recursionlimit to suit)

# --- the control stack (ch16) ----------------------------------------------
# The era pushes a FRAME for every MCALL: each pending EVAL of a structured
# object, each SUBR/FSUBR application, each ERROR/LISTEN level (main.mcr342,
# eval.mcr111; witnessed on the 55 image 2026-08-15 -- ERROR / + [A 1] /
# EVAL [<+ A 1>] / EVAL [<* 3 <+ A 1>>] / LISTEN [] / TOPLEVEL []).  A frame's
# owner catches the transfers that target it: <ERRET v frame> makes that
# call return v, <RETRY frame> re-runs it, and an error detected in its
# dynamic extent is "a call to ERROR" made at that frame -- whatever the
# ERROR level returns is the frame's value (16.2).

_EVAL_ATOM = T.Atom("EVAL")

# SUBRs whose single ATOM argument the era EVAL passes UNEVALUATED
_ATOM_ARG_FAST = frozenset(("LVAL", "GVAL"))


def _push_frame(interp, funct, argvals):
    """Push a visible frame (FUNCT funct, ARGS a TUPLE view of argvals) on
    the running PROCESS's control stack (interp._frames -- process.enter
    swaps it per process)."""
    fr = Frame()
    fr.funct = funct
    fr._argvals = argvals
    frames = interp._frames
    if frames is None:
        frames = interp._frames = []
    if frames:
        fr._below = frames[-1]
    else:
        fr._below = process_bottom(interp)  # ... > f > LISTEN > TOPLEVEL
    fr._process = interp._current_process
    frames.append(fr)
    return fr


def process_bottom(interp):
    """The frame under a PROCESS's first frame: MAIN's is the REP's LISTEN
    (over TOPLEVEL); any other PROCESS has its own TOPLEVEL bottom, where the
    FRAME walk of ITS stack ends (ch20: one control stack per PROCESS)."""
    proc = interp._current_process
    if proc is None or proc is interp.__dict__.get("_main_process"):
        from .subrs.control import _listen_frame

        return _listen_frame(interp)
    bot = proc.__dict__.get("_bottom")
    if bot is None:
        bot = Activation()
        bot.funct = T.Atom("TOPLEVEL")
        bot._argvals = []
        bot._process = proc
        bot._seq = 0
        proc._bottom = bot
    return bot


def is_bottom(act):
    """A control stack's bottom frame (FUNCT TOPLEVEL, nothing below):
    <FRAME bottom> is the era's TOP-LEVEL-FRAME error."""
    return act is not None and act._below is None and getattr(act.funct, "name", None) == "TOPLEVEL"


def frames_of(interp, proc):
    """The live control stack of *proc* (the running one's is interp._frames)."""
    if proc is None or proc is interp._current_process:
        return interp._frames or []
    return proc.__dict__.get("_frames") or []


def _pop_frame(interp, fr):
    frames = interp._frames
    if frames and frames[-1] is fr:
        frames.pop()
    else:  # a coroutine may sit above us
        try:
            frames.remove(fr)
        except ValueError:
            pass
    fr.dead = True  # FRAME-NO-LONGER-EXISTS from now


def _signal(interp, e, fr):
    """An internal error surfaced at frame *fr* -- the SUBR/FSUBR whose body
    detected it, or the EVAL whose own checking did (16.2: "it calls ERROR ...
    and then returns whatever the call to ERROR returns").  Offered ONCE to
    the "ERROR" interrupt (appendix 4 / 21.8.11); then, in a session with
    error levels, an ERROR level runs with fr the frame below it and its
    ERRET value becomes fr's value.  Otherwise the error propagates (batch)."""
    if getattr(e, "_offered", False) or getattr(interp, "_aborting", False):
        raise e
    e._offered = True
    from .subrs.builtins2 import canonical_args
    from .subrs.errctl import _NO_HANDLE, _error_level, _fire_error_interrupt

    args = canonical_args(interp, e, fr)
    v = _fire_error_interrupt(interp, args)
    if v is not _NO_HANDLE:
        return v
    if getattr(interp, "interactive_errors", False):
        return _error_level(interp, args, is_error=True, unattended=e)
    raise e


# set by subrs.process when a PROCESS is in single-step mode (ch20.7.6); a no-op
# slot otherwise, so the EVAL hot path stays a single truthy check
_step_hook = None

# set by subrs.interrupts; polled at a throttled cadence when interrupt sources
# (timers) are armed -- MDL delivers interrupts at "well-defined points" (ch21.7.1)
_int_poll = None


def evaluate(interp: Interpreter, obj: T.Object) -> T.Object:
    # once depth is exceeded we latch "aborting" so every nested eval (incl.
    # UNWIND cleanups, which run as the stack pops) fails fast and the whole
    # stack unwinds to the top instead of re-recursing.
    # _aborting, _depth and _any_stepping are initialized in Interpreter's
    # __init__, so the hot path reads them as plain attributes -- getattr with
    # a default cost a bound-method dispatch per evaluation, three times over.
    if interp._aborting:
        raise MDLError("evaluation aborted (runaway recursion)")
    d = interp._depth + 1
    interp._depth = d
    try:
        if d > _MAX_DEPTH:
            interp._aborting = True
            raise MDLError("evaluation too deep (runaway recursion)")
        if interp._any_stepping and _step_hook is not None:
            return _step_hook(interp, obj)  # 1STEP single-step break (ch20.7.6)
        if interp._int_armed and _int_poll is not None:
            interp._int_tick += 1  # throttle: poll every 64 evals
            if interp._int_tick >= 64:
                interp._int_tick = 0
                _int_poll(interp)
        try:
            result = _evaluate(interp, obj)
            # ch20.7.6: single-step events fire at EVAL boundaries dynamically --
            # "if an application of EVAL just finished", whether or not the mode
            # was on when it BEGAN.  An EVAL entered before 1STEP (this plain
            # path) whose exit finds the process stepped still hands its stepper
            # the EVLOUT; MEND counts on it (its discarded <RESUME "MENDING">
            # return is the EVLOUT of the <MEND> form's own EVAL).
            if getattr(interp, "_any_stepping", 0) and _step_hook is not None:
                from .subrs.process import _late_evlout

                _late_evlout(interp, result)
            return result
        except MDLError as e:
            # an error raised OUTSIDE any frame's extent (a bare object's
            # evaluation) is signalled here as a last resort: offered once to
            # the "ERROR" interrupt (appendix 4) -- errors inside frames were
            # signalled at their frame by _run_framed and arrive _offered
            if getattr(e, "_offered", False) or getattr(interp, "_aborting", False):
                raise
            e._offered = True
            from .subrs.builtins2 import offer_internal_error
            from .subrs.errctl import _NO_HANDLE

            v = offer_internal_error(interp, e)
            if v is not _NO_HANDLE:
                return v
            raise
        except RetryTransfer:
            # a RETRY whose frame no Python frame above us owns any more
            if d > 1:
                raise
            raise MDLError("FRAME-NO-LONGER-EXISTS", T.Atom("RETRY"))
        except (ReturnTransfer, AgainTransfer) as tr:
            # OUTERMOST eval only: a control transfer nothing above can catch
            # must never escape as a Python exception (the oracle saw a raw
            # ReturnTransfer traceback from <PROG () <ERRET 9 <FRAME>>>,
            # 2026-08-13).  The era equivalent -- ERRET/RETURN stripping to
            # the REP -- ends the computation, which for an API-driven eval
            # is a refusal.
            if d > 1:
                raise
            raise MDLError("TOP-LEVEL-CONTROL-TRANSFER", getattr(tr, "value", None) or T.False_())
        except ErretTransfer as te:
            # ERRET stripping past everything (16.4: unwind-then-return; the
            # default frame is the REP's LISTEN).  An interactive error level
            # catches its own ErretTransfer below this point, so one reaching
            # the OUTERMOST eval is targeting the REP itself -- the
            # computation is over, and for an API-driven eval that is a
            # refusal carrying the value.
            if d > 1:
                raise
            # A transfer aimed at a LIVE error/LISTEN level belongs to that
            # level even at depth 1.  A level entered from the READ side --
            # ^G, whose _error_level the console driver calls directly, not
            # from inside an evaluation -- has no enclosing eval to unwind
            # through, so converting here stole the ERRET from its owner and
            # printed a top-level banner the era does not: MDL 55
            # (2026-08-31) answers ^G then <ERRET 0> with nothing at all.
            from .subrs.errctl import _error_frames

            if any(te.target is f for f in _error_frames(interp)):
                raise
            val = te.value if te.value is not None else T.False_()
            raise MDLError("ERRET-TO-TOP-LEVEL", val)
    finally:
        interp._depth = d - 1


# The self-evaluating classes, hoisted: writing the tuple inline in _evaluate
# loaded eight attributes of T and built the tuple PER EVALUATION.  A frozenset
# of classes hashes by identity, one lookup.
_SELF_EVAL = frozenset(
    (
        T.Fix,
        T.Float,
        T.String,
        T.Character,
        T.Subr,
        T.Fsubr,
        T.Function,
        T.False_,
        T.Atom,
    )
)


def _evaluate(interp: Interpreter, obj: T.Object) -> T.Object:
    t = type(obj)
    tn = obj.type_name

    # MIM's ADECL -- `OBJECT:DECL` -- evaluates to its OBJECT.  This is the
    # LANGUAGE's rule, not a user EVALTYPE, so it is not behind the
    # _evaltypes gate below: that one is skipped while a library FUNCTION is
    # running (_in_sysfn), and MIMC's own PASS1 writes <+ <2 .L>:FIX 1>.
    # 55/105 has no ADECL TYPE and no interpreter of them, so an interpreter
    # that mim/dialect.py has not touched never takes this branch.
    if tn == "ADECL" and interp._mim:
        items = getattr(obj, "items", None)
        if items:
            return _evaluate(interp, items[0])

    # EVALTYPE (ch6.4.4) comes first: a TYPE -- built-in or NEWTYPE -- may
    # be declared to evaluate as another TYPE of its TYPEPRIM (<EVALTYPE
    # GRITCH LIST>, <EVALTYPE LIST FORM>: the 55 honours both) or by an
    # applicable (<EVALTYPE ATOM ,LVAL>).  The table is empty in an initial
    # MDL, so this is one dict lookup on the hot path.
    et = interp._evaltypes
    if et and not interp._in_sysfn:
        how = et.get(tn)
        if how is not None:
            if isinstance(how, T.Atom):
                return _eval_as(interp, obj, how.name)
            return apply_evaluated(interp, how, [obj])

    if t in _SELF_EVAL:
        return obj  # ATOMs included: self-evaluating (use .X/,X)

    if t is T.Form:
        # the overwhelmingly common structured case, taken directly rather
        # than through _eval_as's tn ladder
        if tn == "FORM":
            return _eval_form(interp, obj)

    # type declarations are data, not code: a #DECL must not have its type
    # patterns (e.g. <<PRIMTYPE VECTOR> ATOM CEXIT>) evaluated/applied
    if tn == "DECL":
        return obj

    return _eval_as(interp, obj, tn, t)


def _eval_as(interp, obj, tn, t=None):
    """EVAL obj as an object of TYPE tn (its own, or its EVALTYPE's TYPE
    how).  EVAL dispatches on the TYPE, not the Python class -- the era's
    EVAL is a GETYP over the type word, so a LIST CHTYPEd to FORM evaluates
    as a form (6.3.4) and a FORM CHTYPEd to LIST element-wise (MDL 55
    oracle, 2026-08-12).  Element-wise evaluation as LIST/VECTOR/UVECTOR
    builds a new structure OF THE OBJECT'S OWN TYPE (``#GRITCH (A <+ 1 5>)``
    -> ``#GRITCH (A 6)`` on the 55).  Anything else evaluates to itself
    (7.5: a structure of a custom TYPE with no EVALTYPE is not evaluated
    element-wise -- which also keeps cyclic data such as the maze's CEXIT
    exits from recursing forever)."""
    if t is None:
        t = type(obj)
    if tn == "FORM" and isinstance(obj, T._Seq):
        return _eval_form(interp, obj if t is T.Form else T.Form(list(obj.items)))
    if tn == "LIST" and isinstance(obj, T._Seq):
        r = _eval_framed(interp, obj, _eval_list_literal, interp, obj.items)
        return r if obj.type_name == "LIST" else r.chtype(obj.type_name)
    if tn == "VECTOR" and isinstance(obj, T.Vector):
        r = _eval_framed(interp, obj, _eval_vector_literal, interp, obj)
        return r if obj.type_name == "VECTOR" else r.chtype(obj.type_name)
    if tn == "UVECTOR" and isinstance(obj, T.Uvector):
        r = _eval_framed(interp, obj, _eval_uvector_literal, interp, obj)
        return r if obj.type_name == "UVECTOR" else r.chtype(obj.type_name)
    if tn == "SEGMENT":
        # a SEGMENT evaluates only INSIDE a structure or a FORM's arguments
        # (7.7 / 8.4); on its own it is ILLEGAL-SEGMENT (the 55: !.ARF at top
        # level -> *ERROR* ILLEGAL-SEGMENT EVAL)
        raise MDLError("ILLEGAL-SEGMENT", obj)
    if t is T.ReadEval:
        return evaluate(interp, obj.obj)
    return obj


# --- helpers ---------------------------------------------------------------


def _eval_seq(interp, items):
    """Evaluate a sequence, splicing any SEGMENT elements.

    A segment is anything whose TYPE is SEGMENT — both the reader's Segment
    objects and a structure CHTYPEd to SEGMENT (e.g. INSERT-OBJECT builds
    ``<CHTYPE <ROBJS .ROOM> SEGMENT>`` to splice the existing object list).
    """
    out = []
    for it in items:
        if getattr(it, "type_name", None) == "SEGMENT":
            spliced = _segment_value(interp, it)
            out.extend(_as_items(spliced))
        elif type(it) is T.ReadEval and it.discard:
            evaluate(interp, it.obj)  # %%form: eval for side effect, splice nothing
        else:
            out.append(evaluate(interp, it))
    return out


def _stack_tuple(interp, vals):
    """A TUPLE built on the interpreter's tuple stack (9.2.1): the object is
    a VIEW of stack words, and the stack pointer pops with the frame -- so a
    TUPLE outliving its frame reads whatever LATER frames put in those words,
    exactly the era's reused-stack shape.  (Era MDL 55 keeps these on TP; a
    dangling TUPLE there read reused stack words, witnessed 2026-08-12.)"""
    stk = interp.__dict__.setdefault("_tuple_stack", [])
    base = interp.__dict__.setdefault("_tuple_sp", 0)
    need = base + len(vals)
    if len(stk) < need:
        stk.extend([T.False_()] * (need - len(stk)))
    for k, v in enumerate(vals):
        stk[base + k] = v
    interp._tuple_sp = need
    t = T.Vector().chtype("TUPLE")  # exact TUPLE typing (own PRIMTYPE)
    t.store, t.offset, t._end = stk, base, need
    t._start = base  # TOP/BACK stop at the TUPLE's base
    return t


def _eval_param_init(interp, form):
    """Evaluate an OPTIONAL/AUX (or PROG-binding) initialiser.

    TUPLE and ITUPLE are DUMMY SUBRs in the era -- eval.mcr111:1294's
    "DUMMY TUPLE AND ITUPLE" errors NOT-IN-AUX-LIST unconditionally --
    and the real construction happens HERE, in the binder, and only when
    the call is the WHOLE initialiser: manual 9.2.2 shows
    ``(C <REST <TUPLE !.A>>)`` as invalid, the nested call reaching the
    dummy SUBR.  Segments splice (``<TUPLE !.A 1 2 3>`` is the manual's
    own example), and ITUPLE keeps IVECTOR's per-element init EVAL."""
    if (
        isinstance(form, T.Form)
        and form.items
        and isinstance(form.items[0], T.Atom)
        and form.items[0].name in ("TUPLE", "ITUPLE")
    ):
        try:
            gv = interp.gvals.get((form.items[0].name, form.items[0].oblist)) or interp.gval(
                form.items[0].name
            )
        except Exception:
            gv = None
        if isinstance(gv, T.Subr) and gv.name in ("TUPLE", "ITUPLE"):
            vals = _eval_seq(interp, form.items[1:])
            if gv.name == "TUPLE":
                return _stack_tuple(interp, list(vals))
            from .subrs.struc import _ielems

            return _stack_tuple(interp, _ielems(interp, vals))
    return evaluate(interp, form)


def _eval_vector_literal(interp, obj):
    return T.Vector(_eval_seq(interp, obj.items))


def uvector_from_values(vals):
    """A UVECTOR from already-evaluated elements, enforcing stbuil's WRNGUT:
    one TYPE throughout.  Shared with the native compiler (pycomp), which
    builds the same literal without going through EVAL -- the rule lives here
    so the two cannot drift."""
    if len(vals) > 1:
        t0 = getattr(vals[0], "type_name", None)
        for v in vals[1:]:
            if getattr(v, "type_name", None) != t0:
                raise MDLError("TYPES-DIFFER-IN-UNIFORM-VECTOR", v)
    return T.Uvector(vals)


def _eval_uvector_literal(interp, obj):
    return uvector_from_values(_eval_seq(interp, obj.items))


def splice_parts(parts):
    """[(is_segment, value), ...] flattened, splicing the segments.

    The values-level half of `_eval_seq`, shared with the native compiler
    (pycomp), which evaluates the elements itself and then needs the same
    splicing."""
    out = []
    for is_seg, v in parts:
        if is_seg:
            out.extend(_as_items(v))
        else:
            out.append(v)
    return out


def list_from_parts(parts):
    """A LIST from [(is_segment, value), ...].

    7.6: "if .L is a LIST, <LIST !.L> makes a copy of .L whereas (!.L)
    doesn't."  So a trailing SEGMENT whose value is a LIST is SHARED as the new
    list's tail -- the prefix is consed onto it, exactly as the era interpreter
    conses (ICONS links a new node's cdr to the existing list).  Only the LIST
    SUBR copies.

    The compiler depends on this: CODGEN's ADD:STACK grows its stack model with
    <SET STK (0 !.STK)> and STACK:L then walks by REST until <==? .TO .FROM>,
    which only terminates if the old list IS the new one's tail.  Which is also
    why the rule lives HERE and is shared with pycomp rather than reimplemented
    there: getting it nearly right would break the era compiler's own idiom."""
    if parts and parts[-1][0]:
        head = splice_parts(parts[:-1])  # left to right, as MDL
        tail = parts[-1][1]
        if type(tail) is T.List and tail.type_name == "LIST":
            if not head:
                return tail  # (!.L) is .L, uncopied
            new = T.List(head)
            new.view(len(head) - 1).putrest(tail)  # last node's cdr := .L
            return new
        return T.List(head + _as_items(tail))
    return T.List(splice_parts(parts))


def _eval_list_literal(interp, items):
    """A LIST written directly: ( ... )."""
    parts = []
    for it in items:
        if getattr(it, "type_name", None) == "SEGMENT":
            parts.append((True, _segment_value(interp, it)))
        elif type(it) is T.ReadEval and it.discard:
            evaluate(interp, it.obj)  # %%form: side effect only, splices nothing
        else:
            parts.append((False, evaluate(interp, it)))
    return list_from_parts(parts)


def _as_items(obj):
    if isinstance(obj, T._Seq):  # LIST/VECTOR/UVECTOR/BYTES
        return list(obj.items)
    if isinstance(obj, T.String):  # 7.7.3: splice its CHARACTERs
        return [obj.nth(i) for i in range(1, obj.length() + 1)]
    raise MDLError("SEGMENT did not evaluate to a structure", obj)


def _segment_value(interp, seg: T.Segment):
    if len(seg.items) == 1:
        return evaluate(interp, seg.items[0])
    return _apply_form(interp, seg.items)


def _run_framed(interp, fr, fn, *a, subr=False):
    """Run fn(*a) as the body of frame fr: catch the transfers that target
    fr (ERRET returns, RETRY re-runs) and turn an error detected in fr's own
    extent into a call to ERROR at fr (see _signal).

    ``subr`` marks a SUBR/FSUBR body.  Those index their arguments directly,
    so calling one short raised a Python IndexError straight out of the
    listener; the era has a name for it (MDL 55, 2026-08-16: <NTH> is
    TOO-FEW-ARGUMENTS-SUPPLIED NTH).  Only the SUBR sites opt in, so an
    IndexError from the evaluator itself still surfaces as the pymdl bug it
    is."""
    pending = None
    while True:
        try:
            if pending is not None:
                e, pending = pending, None
                return _signal(interp, e, fr)
            try:
                return fn(*a)
            except IndexError:
                if not subr:
                    raise
                who = getattr(fr.funct, "name", None) or "SUBR"
                e = MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom(who))
                e._era_args = [T.Atom("TOO-FEW-ARGUMENTS-SUPPLIED", "ERRORS"), T.Atom(who)]
                raise e from None
        except ErretTransfer as t:
            if t.target is fr:
                return t.value
            raise
        except RetryTransfer as t:
            if t.target is fr:
                continue
            raise
        except MDLError as e:
            if getattr(e, "_offered", False) or getattr(interp, "_aborting", False):
                raise  # signalled deeper (or unwinding)
            pending = e


def _opaque_call(interp, fn, args):
    """fn(interp, args) with its dynamic extent marked opaque to the
    resumable-frame protocol (un-instrumented applicable)."""
    from . import resume as _R

    with _R.opaque(interp):
        return fn(interp, args)


def _funct_atom(app):
    """The ATOM naming a SUBR/FSUBR, cached on it (a frame's FUNCT)."""
    a = app.__dict__.get("_fatom")
    if a is None:
        a = app._fatom = _EVAL_ATOM if app.name == "EVAL" else T.Atom(app.name)
    return a


def eval_frame_for(interp, obj):
    """The frame already standing for THIS evaluation of obj, if the top
    frame is an EVAL of exactly it -- the EVAL SUBR's own application frame
    (``EVAL [<SQ 3>]`` is ONE frame on the era, the SUBR's; the recursion it
    starts must not stack a second) -- else None."""
    frames = interp._frames
    if frames:
        top = frames[-1]
        if top.funct is _EVAL_ATOM and top._argvals and top._argvals[0] is obj and not top.hidden:
            return top
    return None


def _eval_framed(interp, obj, fn, *a):
    """Evaluate structured object obj under its EVAL frame (era: EVAL is
    MCALLed per pending evaluation -- ``EVAL [<form>]``, ``EVAL [(1 ...)]``).
    While a PROCESS is single-stepped, the step hook has already pushed this
    EVAL's frame (before its EVLIN break); it hands it down in _hookframe."""
    hf = None
    if interp._any_stepping:
        hf = interp._hookframe
        if hf is not None:
            interp._hookframe = None
    frames = interp._frames
    if frames is None:
        frames = interp._frames = []
    if hf is None and frames:
        top = frames[-1]  # <EVAL obj>: the SUBR's own frame
        if top.funct is _EVAL_ATOM and top._argvals and top._argvals[0] is obj and not top.hidden:
            hf = top
    if hf is not None:
        return _run_framed(interp, hf, fn, *a)
    fr = Frame()  # (_push_frame, inlined: hot path)
    fr.funct = _EVAL_ATOM
    fr._argvals = [obj]
    fr._below = frames[-1] if frames else process_bottom(interp)
    fr._process = interp._current_process
    frames.append(fr)
    try:
        return _run_framed(interp, fr, fn, *a)
    finally:
        if frames and frames[-1] is fr:
            frames.pop()
        else:
            _pop_frame(interp, fr)
        fr.dead = True


def _eval_form(interp, form: T.Form):
    # ONE .items, not two: each is a _flat validity check plus (contiguous) a
    # fresh store slice, and this is the hottest line in the interpreter --
    # 1.28M of the 1.85M _flat calls in an era-compiler load were the second,
    # redundant build here.
    it = form.items
    if not it:
        return T.EMPTY_FALSE
    # _eval_framed + _run_framed, INLINED (bench_mdl: seven Python call
    # layers per MDL apply were ~36% of profile time; this site and apply's
    # SUBR arm are the two hottest).  Every clause below replicates the
    # canonical functions verbatim -- change those, change this.
    if interp._any_stepping:
        return _eval_framed(interp, form, _apply_form, interp, it, form)
    frames = interp._frames
    if frames is None:
        frames = interp._frames = []
    if frames:
        top = frames[-1]
        if top.funct is _EVAL_ATOM and top._argvals and top._argvals[0] is form and not top.hidden:
            return _run_framed(interp, top, _apply_form, interp, it, form)
    fr = Frame()
    fr.funct = _EVAL_ATOM
    fr._argvals = [form]
    fr._below = frames[-1] if frames else process_bottom(interp)
    fr._process = interp._current_process
    frames.append(fr)
    try:
        pending = None
        while True:
            try:
                if pending is not None:
                    e, pending = pending, None
                    return _signal(interp, e, fr)
                return _apply_form(interp, it, form)
            except ErretTransfer as t:
                if t.target is fr:
                    return t.value
                raise
            except RetryTransfer as t:
                if t.target is fr:
                    continue
                raise
            except MDLError as e:
                if getattr(e, "_offered", False) or interp._aborting:
                    raise
                pending = e
    finally:
        if frames and frames[-1] is fr:
            frames.pop()
        else:
            _pop_frame(interp, fr)
        fr.dead = True


def _apply_form(interp, items, call_form=None):
    head = items[0]
    if type(head) is T.Atom:
        try:
            app = interp.head_value(head.name, head.oblist)
        except Unbound as ue:
            # ch4.1.2 dynamic loading: an undefined ATOM on the INITIAL OBLIST may
            # be the ENTRY of a not-yet-loaded PACKAGE -- load it and continue.
            app = None
            if head.oblist is None:
                dl = getattr(interp, "_dyn_load", None)
                if dl is not None:
                    app = dl(head.name)
            if app is None:
                # applying an unbound atom: the era irritants are
                # (UNBOUND-VARIABLE atom VALUE) on the 55 image (witnessed
                # 2026-08-15; later releases say CALLER -- npck's L-HANDLER
                # dynamic loading dispatches on either, appendix 4)
                ue.era = ("UNBOUND-VARIABLE", head.name, head.oblist, "VALUE")
                raise
    else:
        app = evaluate(interp, head)
    return apply(interp, app, items[1:], call_form=call_form)


def apply(interp, app, arg_forms, call_form=None):
    """Apply an applicable to its (still-unevaluated) argument forms.

    ``call_form`` is the actual FORM that invoked this application (when known),
    passed through so a FUNCTION with a ``"CALL"`` parameter can bind it (ch9.6).
    """
    # APPLYTYPE (ch6.4.4): a TYPE with a registered applier dispatches to it --
    # ``how`` is called with the object then its (evaluated) argument objects.
    # (TRACE CHTYPEs a function to TFUNCTION and registers <APPLYTYPE TFUNCTION
    # ,TRACER>, so applying it routes through TRACER.)
    at = interp._applytypes
    if at:
        how = at.get(getattr(app, "type_name", None))
        if how is not None:
            if isinstance(how, T.Atom):  # "applied just like TYPE how"
                return _apply_as_type(interp, app, how.name, _eval_seq(interp, arg_forms))
            return apply_evaluated(interp, how, [app] + _eval_seq(interp, arg_forms))
    if type(app) is T.Fsubr:
        # the FSUBR's frame: FUNCT its name, ARGS the one LIST of raw forms
        # (era: ``COND [((<+ 1 A> 2))]``, ``REPEAT [(((F <FRAME>)) ...)]``)
        fr = _push_frame(interp, _funct_atom(app), [T.List(list(arg_forms))])
        try:
            if not interp._resumable:
                return _run_framed(interp, fr, app.fn, interp, arg_forms, subr=True)
            from . import resume as _R

            if app.fn in _R.TRANSPARENT:  # records its own construct frame
                return _run_framed(interp, fr, app.fn, interp, arg_forms, subr=True)
            return _run_framed(interp, fr, _opaque_call, interp, app.fn, arg_forms, subr=True)
        finally:
            _pop_frame(interp, fr)
    if type(app) in T.SUBR_CLASSES:
        if len(arg_forms) == 1 and type(arg_forms[0]) is T.Atom and app.name in _ATOM_ARG_FAST:
            # the era EVAL's fast path for <LVAL atom> / <GVAL atom> (what
            # .X and ,X read as): the ATOM is pushed unevaluated -- so the
            # manual's <EVALTYPE 'ATOM ,EVAL> undo works with ,EVAL bare
            # while atoms evaluate as LVALs.  The frame still exists (era:
            # LVAL [Q] over EVAL [.Q]).
            vals = [arg_forms[0]]
            fr = _push_frame(interp, _funct_atom(app), vals)
            try:
                return _run_framed(interp, fr, app.fn, interp, vals, subr=True)
            finally:
                _pop_frame(interp, fr)
        if not interp._resumable:
            vals = _eval_seq(interp, arg_forms)
            # the EVALUATED arguments, never the forms: a SEGMENT (`!.L`) is
            # one form and splices into many, so counting forms refused calls
            # that are perfectly legal
            if getattr(app, "_pycomp_arity", None) is not None:
                _pycomp_arity_check(app, len(vals), call_form)
            # _push_frame + _run_framed(subr=True), INLINED (see _eval_form's
            # twin note): the SUBR frame ``+ [A 1]``, transfers caught, an
            # IndexError from a short call named the era way
            frames = interp._frames
            if frames is None:
                frames = interp._frames = []
            fr = Frame()
            fr.funct = _funct_atom(app)
            fr._argvals = vals
            fr._below = frames[-1] if frames else process_bottom(interp)
            fr._process = interp._current_process
            frames.append(fr)
            try:
                pending = None
                while True:
                    try:
                        if pending is not None:
                            e, pending = pending, None
                            return _signal(interp, e, fr)
                        try:
                            return app.fn(interp, vals)
                        except IndexError:
                            who = getattr(fr.funct, "name", None) or "SUBR"
                            e = MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom(who))
                            e._era_args = [
                                T.Atom("TOO-FEW-ARGUMENTS-SUPPLIED", "ERRORS"),
                                T.Atom(who),
                            ]
                            raise e from None
                    except ErretTransfer as t:
                        if t.target is fr:
                            return t.value
                        raise
                    except RetryTransfer as t:
                        if t.target is fr:
                            continue
                        raise
                    except MDLError as e:
                        if getattr(e, "_offered", False) or interp._aborting:
                            raise
                        pending = e
            finally:
                _pop_frame(interp, fr)
        from . import resume as _R

        if app.fn in _R.TRANSPARENT:
            vals = _eval_seq(interp, arg_forms)
            fr = _push_frame(interp, _funct_atom(app), vals)
            try:
                return _run_framed(interp, fr, app.fn, interp, vals, subr=True)
            finally:
                _pop_frame(interp, fr)
        # the resumable-frame call record: arg position while evaluating,
        # then the fn's dynamic extent marked opaque
        vals = []
        rec = _R.push(interp, ["call", app, list(arg_forms), vals, 0, "args"])
        try:
            for _ai, f in enumerate(arg_forms):
                rec[4] = _ai
                if getattr(f, "type_name", None) == "SEGMENT" or type(f) is T.ReadEval:
                    vals.extend(_eval_seq(interp, [f]))  # splice as _eval_seq
                else:
                    vals.append(evaluate(interp, f))
            rec[5] = "applied"
            fr = _push_frame(interp, _funct_atom(app), vals)
            try:
                return _run_framed(interp, fr, _opaque_call, interp, app.fn, vals, subr=True)
            finally:
                _pop_frame(interp, fr)
        finally:
            _R.pop(interp, rec)
    if type(app) is T.Function:
        if app.type_name == "MACRO":
            return _apply_macro(interp, app, arg_forms, call_form)
        return _apply_function(interp, app, arg_forms, raw=True, call_form=call_form)
    if type(app) is T.Closure:
        bound = []
        try:
            for name, val in app.captures:  # restore captured VALUEs (ch9.11)
                bound.append((name, interp.bind(name, val)))
            return apply(interp, app.fn, arg_forms)
        finally:
            for name, bid in reversed(bound):
                interp.unbind(name, bid)
    if getattr(app, "type_name", None) == "MACRO" and isinstance(app, T._Seq):
        return _apply_macro(interp, app, arg_forms, call_form)
    if getattr(app, "type_name", None) == "FUNCTION" and isinstance(app, T._Seq):
        # a LIST CHTYPEd to FUNCTION (6.3.4): the same data, applied
        return apply(interp, _as_function(app), arg_forms, call_form=call_form)
    if type(app) is T.Offset:
        return _apply_index(
            interp, app.index, _eval_seq(interp, arg_forms), app.decl, call_form=call_form
        )
    if type(app) is T.Fix and app.type_name == "FIX":
        # a FIX is applicable: <N struct> = NTH, <N struct val> = PUT
        # (only TYPE FIX: a retyped WORD/OPCODE is not applicable)
        return _apply_index(interp, app.value, _eval_seq(interp, arg_forms), call_form=call_form)
    # ch19 compiled subroutines: an RSUBR/RSUBR-ENTRY is a VECTOR whose first
    # element is the code (the real machine code on the PDP-10; in pymdl, the
    # applicable host/interpreted routine).  Apply by delegating to that slot.
    if getattr(app, "type_name", None) in T._RSUBR_TYPES and isinstance(app, T._Seq) and app.items:
        # pymac override: when the session names a Python peer for a compiled
        # routine (era_compiler's PRIMHK), that peer IS this machine's code
        # for it -- the era NBIN's words index interpreter internals (TYPVEC
        # through TVP) that live outside machine memory here.  Checked at the
        # apply boundary because reference vectors capture the NBIN's RSUBR
        # OBJECT at read time: rebinding the GVAL alone cannot reach those
        # call sites.
        _ovr = interp.__dict__.get("_pymac_overrides")
        if _ovr and len(app.items) > 1 and isinstance(app.items[1], T.Atom):
            _fn = _ovr.get(app.items[1].name)
            if _fn is not None:
                return _fn(interp, _eval_seq(interp, arg_forms))
        target = app.items[0]
        # 19.7: an RSUBR-ENTRY's first slot may be the ATOM naming its RSUBR
        # (a forward reference) -- resolve through the GVAL at apply time.
        # The entry's OWN offset (ENTRY-LOC) must ride along: the era fbins
        # define one purified RSUBR per package (cacs.fbin's REACS at
        # %<PCODE "3CACS" 0>) and every other function as an RSUBR-ENTRY at
        # its offset into the same block -- entering the parent instead runs
        # the wrong function.
        entry_off = getattr(app, "_entry_offset", 0)
        holder = app  # whose vector the code's M/R-relative refs mean
        if isinstance(target, T.Atom):
            target = interp.gvals.get((target.name, target.oblist)) or interp.gval(target.name)
            if (
                entry_off
                and getattr(target, "type_name", None) in T._RSUBR_TYPES
                and isinstance(target, T._Seq)
                and target.items
            ):
                # An RSUBR-ENTRY shares its PARENT's code block -- and its
                # parent's REFERENCE VECTOR.  Compiled type tests are CAIE
                # @n(R) through that vector's %<TYPE-C ...> items (cacs.fbin's
                # REACS), so R built from the entry's own 3-item vector reads
                # garbage past it.
                holder = target
                target = target.items[0]  # the parent's code slot
        if getattr(target, "type_name", None) == "CODE":
            # real machine code (e.g. the assembler's own output): execute it
            # on the in-process PDP-10 under the MDL calling convention
            from .pdp10 import execute_rsubr

            return execute_rsubr(
                interp,
                holder,
                _rsubr_call_args(interp, holder, arg_forms, call_form),
                code=target,
                entry=entry_off,
                m_base=0 if entry_off else None,
            )
        if getattr(target, "type_name", None) == "PCODE":
            from .pdp10 import execute_pcode  # purified: code in the SAV

            return execute_pcode(
                interp,
                holder,
                _rsubr_call_args(interp, holder, arg_forms, call_form),
                target,
                entry=entry_off or None,
            )
        # call_form travels: the FORM is still what is being evaluated, so an
        # arity error inside a compiled routine is blamed on EVAL, as the era
        # blames it.  Dropping it here made every compiled FUNCTION's arity
        # error say APPLY.
        return apply(interp, target, arg_forms, call_form=call_form)
    raise _dispatch_error("NON-APPLICABLE-TYPE", call_form)


def _check_evaluated_apply(fn):
    """9.2: a FUNCTION applied to ALREADY-EVALUATED arguments (APPLY, MAPF)
    cannot want them unevaluated: a QUOTEd parameter, "ARGS" or "CALL" is
    MEANINGLESS-PARAMETER-DECLARATION (the 55, for APPLY and MAPF alike)."""
    spec = fn.arglist
    for p in spec.items if isinstance(spec, T._Seq) else ():
        if isinstance(p, T.String) and p.value in ("ARGS", "CALL"):
            raise MDLError("MEANINGLESS-PARAMETER-DECLARATION", p)
        if (
            isinstance(p, T.Form)
            and p.items
            and isinstance(p.items[0], T.Atom)
            and p.items[0].name == "QUOTE"
        ):
            raise MDLError("MEANINGLESS-PARAMETER-DECLARATION", p)
        if (
            isinstance(p, T._Seq)
            and not isinstance(p, T.Form)
            and p.items
            and isinstance(p.items[0], T.Form)
            and p.items[0].items
            and getattr(p.items[0].items[0], "name", None) == "QUOTE"
        ):
            raise MDLError("MEANINGLESS-PARAMETER-DECLARATION", p)


def _as_function(obj):
    """A FUNCTION/MACRO object over the data of a LIST CHTYPEd to that TYPE."""
    fn = T.Function(list(obj.items))
    fn.type_name = obj.type_name
    fn.actname = None
    return fn


def _apply_as_type(interp, app, tname, vals):
    """<APPLYTYPE type how> with a TYPE how (6.4.4): app is applied "just
    like" an object of TYPE tname -- a FIX indexes (NTH/PUT), a FUNCTION/
    MACRO runs the same data as one; nothing else is applicable."""
    if tname == "FIX" and isinstance(app, T.Fix):
        return _apply_index(interp, app.value, vals)
    if tname in ("FUNCTION", "MACRO") and isinstance(app, T._Seq):
        fn = _as_function(app)
        fn.type_name = tname
        return apply_evaluated(interp, fn, vals)
    raise _dispatch_error("NON-APPLICABLE-TYPE", None)


def _index_out_of_bounds(struct, args):
    """OUT-OF-BOUNDS from an index application blames the SUBR the dispatch
    would have reached -- NTH for a read, PUT for a write -- and does so on
    BOTH paths: <APPLY 5 (1 2 3)> is OUT-OF-BOUNDS NTH, not APPLY (measured
    2026-08-18)."""
    who = "PUT" if len(args) >= 2 else "NTH"
    e = MDLError("OUT-OF-BOUNDS", struct)
    e._era_args = [T.Atom("OUT-OF-BOUNDS", "ERRORS"), T.Atom(who)]
    return e


def _apply_index(interp, idx, args, decl=None, call_form=None):
    # <5> -- an index applied to NOTHING.  The 55 answers
    # TOO-FEW-ARGUMENTS-SUPPLIED blaming the dispatcher, EVAL or APPLY
    # (measured 2026-08-18); this used to leak a Python IndexError.
    if not args:
        raise _dispatch_error("TOO-FEW-ARGUMENTS-SUPPLIED", call_form)
    struct = args[0]
    # 14.8: an OFFSET's STRUCTURED argument "must match the Pattern contained in
    # the OFFSET, or an error will result" -- and that is a DECL Pattern, so
    # DECL-CHECK governs it: "this entire complex checking mechanism ... when
    # DECL checking is off, none of these checks is performed" (14.7.1).  The
    # chapter's own example still errors, because "in an initial MDL DECL
    # checking is on"; the era ran its COMPILER with it off, and the compiler
    # relies on that -- CODGEN's AC-ARGS applies DATTYP (<OFFSET 1 DATUM>) to
    # SUBRTY's raw AC-assignment lists, and says so: #DECL ((W) <OR DATUM LIST>).
    if decl is not None and getattr(interp, "enforce_decl", False):
        from .decl import matches

        if not matches(interp, struct, decl):
            raise MDLError("ARG-WRONG-TYPE", struct)
    if getattr(struct, "type_name", None) == "OBLIST" and len(args) < 2:
        buckets = struct.items  # PRIMTYPE UVECTOR of buckets
        if not (1 <= idx <= len(buckets)):
            raise _index_out_of_bounds(struct, args)
        return buckets[idx - 1]
    if isinstance(struct, (T._Seq, T.String)):
        from .subrs.struc import _in_range  # circular-LIST-safe (ch7.8)

        if not _in_range(struct, idx):
            raise _index_out_of_bounds(struct, args)  # the 55's name
    elif not isinstance(struct, T._Seq):
        # MIM -- a later dialect, not 55 or 105 -- gives some objects a
        # STRUCTURED primtype that this interpreter does not: its OFFSET is
        # PRIMTYPE VECTOR with the index in slot 1, which is how MIMC's
        # COMPDEC reads one (<OFFSET <1 ,KIDS> NODE>).  mim/dialect.py sets
        # the hook on the interpreters it is installed on; every other
        # interpreter has no such attribute and falls straight through to the
        # 55's error, unchanged.
        if len(args) < 2:
            _mim = getattr(interp, "_mim_read_slot", None)
            if _mim is not None:
                _r = _mim(struct, idx)
                if _r is not None:
                    return _r
        # One argument is a READ, and the 55 lets NTH blame itself: <1 5>
        # banners FIRST-ARG-WRONG-TYPE NTH (2026-08-16).  TWO arguments is
        # the PUT hack, and there the 55 catches it in the DISPATCHER before
        # PUT runs: <5 1 2> banners FIRST-ARG-WRONG-TYPE EVAL, and under
        # <APPLY 5 1 2> the same error blames APPLY (measured 2026-08-18).
        if len(args) >= 2:
            raise _dispatch_error("FIRST-ARG-WRONG-TYPE", call_form)
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("NTH"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("NTH")]
        raise e
    if len(args) >= 2:
        # eval.mcr111's APNUM3, comment and all: "HACK FOR TURNING <3 .FOO
        # .BAR> INTO <PUT .FOO 3 .BAR>" -- it ends MCALL 3,PUT / POPJ P, so
        # the value is PUT's (the STRUCTURE), and every check PUT makes
        # (STRING wants a CHARACTER, uniform vectors want their UTYPE, the
        # WRITE monitor) applies here too.  Delegating gets all of that.
        from .subrs.struc import s_put

        return s_put(interp, [struct, T.Fix(idx), args[1]])
    if isinstance(struct, T.String):
        return T.Character(struct.value[idx - 1])
    if interp._rmon:  # ch21.8.9 READ monitor
        from .subrs.interrupts import monitor_read

        monitor_read(interp, struct, idx)
    return struct.nth(idx)


def apply_evaluated(interp, app, args):
    """APPLY/MAPF entry point: args are already evaluated objects."""
    if interp._depth == 0:
        # An API-DRIVEN application: no enclosing evaluate.  Without this,
        # the applied FUNCTION's own body evaluate ran at d == 1, and the
        # top-level guard in `evaluate` -- whose test for "nothing above can
        # catch this" is `d > 1` -- converted any control transfer CROSSING
        # that body to TOP-LEVEL-CONTROL-TRANSFER while the frame that OWNED
        # it sat one Python frame higher, in _apply_function, never offered
        # the exception.  Measured: the era compiler's own abort,
        # <RETURN " COMPILATION ABORTED " .COMPILER> out of compiled MESSAGE,
        # escaped as TOP-LEVEL-CONTROL-TRANSFER through the LIVE COMPILER
        # activation under every apply_evaluated-driven harness, while the
        # same compile through a top-level <COMPILE X> form aborted cleanly.
        # Claiming depth 1 here puts the body at d >= 2, so transfers reach
        # their owners; one that no frame owns arrives back here and gets
        # the same conversions the evaluate guard gives it.
        interp._depth = 1
        try:
            return apply_evaluated(interp, app, args)
        except RetryTransfer:
            raise MDLError("FRAME-NO-LONGER-EXISTS", T.Atom("RETRY"))
        except (ReturnTransfer, AgainTransfer) as tr:
            raise MDLError("TOP-LEVEL-CONTROL-TRANSFER", getattr(tr, "value", None) or T.False_())
        finally:
            interp._depth = 0
    at = interp._applytypes  # APPLYTYPE dispatch (ch6.4.4)
    if at:
        how = at.get(getattr(app, "type_name", None))
        if how is not None and how is not app:  # guard self-reference
            if isinstance(how, T.Atom):
                return _apply_as_type(interp, app, how.name, list(args))
            return apply_evaluated(interp, how, [app] + list(args))
    if type(app) is T.Fsubr:
        # 9.5 / appendix 4: an FSUBR cannot be APPLYed to evaluated arguments
        # (the 55: <APPLY ,QUOTE 1> is APPLY-OR-STACKFORM-OF-FSUBR APPLY)
        raise MDLError("APPLY-OR-STACKFORM-OF-FSUBR", app)
    if type(app) in T.SUBR_CLASSES:
        vals = list(args)
        if getattr(app, "_pycomp_arity", None) is not None:
            _pycomp_arity_check(app, len(vals), None)
        fr = _push_frame(interp, _funct_atom(app), vals)
        try:
            if interp._resumable:
                from . import resume as _R

                if app.fn not in _R.TRANSPARENT:
                    return _run_framed(interp, fr, _opaque_call, interp, app.fn, vals, subr=True)
            return _run_framed(interp, fr, app.fn, interp, vals, subr=True)
        finally:
            _pop_frame(interp, fr)
    if type(app) is T.Function:
        if app.type_name == "MACRO":
            return _apply_macro(interp, app, args)
        _check_evaluated_apply(app)
        return _apply_function(interp, app, list(args), raw=False)
    if type(app) is T.Closure:  # ch9.11: rebind captures, then apply
        bound = []
        try:
            for name, val in app.captures:
                bound.append((name, interp.bind(name, val)))
            return apply_evaluated(interp, app.fn, args)
        finally:
            for name, bid in reversed(bound):
                interp.unbind(name, bid)
    if getattr(app, "type_name", None) == "MACRO" and isinstance(app, T._Seq):
        return _apply_macro(interp, app, args)
    if getattr(app, "type_name", None) == "FUNCTION" and isinstance(app, T._Seq):
        return apply_evaluated(interp, _as_function(app), args)
    if type(app) is T.Offset:
        return _apply_index(interp, app.index, list(args), app.decl)
    if type(app) is T.Fix:
        return _apply_index(interp, app.value, list(args))
    if getattr(app, "type_name", None) in T._RSUBR_TYPES and isinstance(app, T._Seq) and app.items:
        _ovr = interp.__dict__.get("_pymac_overrides")  # see apply() above
        if _ovr and len(app.items) > 1 and isinstance(app.items[1], T.Atom):
            _fn = _ovr.get(app.items[1].name)
            if _fn is not None:
                return _fn(interp, list(args))
        target = app.items[0]
        entry_off = getattr(app, "_entry_offset", 0)  # ch19.7 ENTRY-LOC
        holder = app  # whose vector the code's M/R-relative refs mean
        if isinstance(target, T.Atom):
            target = interp.gvals.get((target.name, target.oblist)) or interp.gval(target.name)
            if (
                entry_off
                and getattr(target, "type_name", None) in T._RSUBR_TYPES
                and isinstance(target, T._Seq)
                and target.items
            ):
                holder = target  # the entry shares the PARENT's vector
                target = target.items[0]  # ... and its code slot
        if getattr(target, "type_name", None) == "CODE":
            from .pdp10 import execute_rsubr

            return execute_rsubr(
                interp,
                holder,
                list(args),
                code=target,
                entry=entry_off,
                m_base=0 if entry_off else None,
            )
        if getattr(target, "type_name", None) == "PCODE":
            from .pdp10 import execute_pcode  # purified: code in the SAV

            return execute_pcode(interp, holder, list(args), target, entry=entry_off or None)
        return apply_evaluated(interp, target, args)  # ch19: via code slot
    raise _dispatch_error("NON-APPLICABLE-TYPE", None)


# --- FUNCTION application --------------------------------------------------

_MARKERS = ("OPTIONAL", "OPT", "AUX", "EXTRA", "ARGS", "TUPLE", "CALL", "BIND", "NAME", "ACT")
# argument-list string aliases (ch9): canonicalize before dispatch
_MARKER_ALIAS = {"OPT": "OPTIONAL", "EXTRA": "AUX", "ACT": "NAME"}


def _pycomp_arity_check(app, n, call_form):
    """A compiled FUNCTION's arity error, blamed the way the era blames it.

    The check itself lives in the generated prologue, but the prologue cannot
    name the APPLIER -- EVAL when a FORM was being evaluated, APPLY otherwise
    -- because it does not know which path reached it.  So the dispatcher,
    which does, refuses the call first.  Interpreted FUNCTIONs have always
    been refused here (_apply_function); this puts compiled ones on the same
    footing instead of raising an error that named the function and carried no
    era arguments at all.
    """
    ar = getattr(app, "_pycomp_arity", None)
    if ar is None:
        return
    lo, hi = ar
    if n < lo:
        raise _dispatch_error("TOO-FEW-ARGUMENTS-SUPPLIED", call_form)
    if hi is not None and n > hi:
        raise _dispatch_error("TOO-MANY-ARGUMENTS-SUPPLIED", call_form)


def _dispatch_error(kind, call_form):
    """A FUNCTION's own arity error names the APPLIER, not the function and not
    the SUBR that happened to be on the stack.  MDL 55 (2026-08-16):

        <PROG () <DEFINE ZF9 () 1> <ZF9 5>>      TOO-MANY-...-SUPPLIED EVAL
        <<FUNCTION () 1> 5>                      TOO-MANY-...-SUPPLIED EVAL
        <APPLY <FUNCTION () 1> 5>                TOO-MANY-...-SUPPLIED APPLY
        <MAPF ,LIST <FUNCTION (A B) 1> '(1 2)>   TOO-FEW-...-SUPPLIED  APPLY
        <PROG () <SET P <PROCESS <FUNCTION () 5>>> <RESUME 0 .P>>
                                                 TOO-MANY-...-SUPPLIED APPLY

    The same two names blame every error the DISPATCHER raises before any
    SUBR runs -- NON-APPLICABLE-TYPE, and the wrong-type of an index
    application's structure when there are two arguments.  Errors raised by
    the SUBR the dispatch reaches blame that SUBR instead, whichever path led
    there: <APPLY 5 (1 2 3)> is OUT-OF-BOUNDS NTH, not APPLY (measured
    2026-08-18).

    Only two names appear: EVAL when a FORM is being evaluated, APPLY for
    every path through the era's APPLY (APPLY itself, MAPF/MAPR, RESUME's
    start of a PROCESS).  `call_form` is exactly that distinction here -- the
    FORM-evaluating path sets it, `apply_evaluated` does not."""
    who = "EVAL" if call_form is not None else "APPLY"
    e = MDLError(kind, T.Atom(who))
    e._era_args = [T.Atom(kind, "ERRORS"), T.Atom(who)]
    return e


def _fn_decls(fn, body):
    """The FUNCTION's parsed #DECL -- an empty dict when it has none -- cached
    on the FUNCTION and validated by IDENTITY against the current body
    objects, so a PUT into a live body still takes effect.

    Whether a body carries a #DECL is a property OF THE FUNCTION, and
    re-deciding it per application cost two getattr scans of the body plus a
    bound-name list: ~25-33% of FUNCTION application, by ablation
    (2026-08-29).  The identity check is one `is` per body element.
    """
    cached = fn.__dict__.get("_declcache")
    if cached is not None:
        snap, decls = cached
        if len(snap) == len(body):
            for a, b in zip(snap, body):
                if a is not b:
                    break
            else:
                return decls
    from . import decl as _decl

    decls = {}
    for b in body:
        if getattr(b, "type_name", None) == "DECL":
            decls = _decl.parse_decl(b)
            break
    fn._declcache = (tuple(body), decls)
    return decls


def _arg_val(interp, item):
    """A parameter item's VALUE: already evaluated, or the raw form EVALed."""
    kind, pay = item
    return pay if kind == "val" else evaluate(interp, pay)


def _is_seg(item):
    """A raw SEGMENT argument -- spliced only when a non-quoted param eats it."""
    return item[0] == "raw" and getattr(item[1], "type_name", None) == "SEGMENT"


def _seg_splice(interp, items, ai):
    """If items[ai] is a raw SEGMENT (consumed by a value param), replace it in
    place with its EVALuated, spliced elements (0+ values)."""
    while ai < len(items) and _is_seg(items[ai]):
        vals = _as_items(_segment_value(interp, items[ai][1]))
        items[ai : ai + 1] = [("val", v) for v in vals]
        if vals:
            break  # items[ai] is now the first spliced value


# These four were CLOSURES rebuilt on every FUNCTION application (five
# MAKE_FUNCTIONs per call, on the interpreter's hottest user-visible path);
# module level costs an explicit interp/items argument instead.
def _apply_function(interp, fn: T.Function, args, raw=False, call_form=None):
    # ONE .items for the whole application: fn.arglist and fn.body are
    # PROPERTIES that each rebuild a store slice, and between the guard, the
    # #DECL scan, the resumable record and the body loop they were read four
    # times per call (bench_mdl fib/deepnest, 2026-08-29).
    _fitems = fn.items
    # items[0] is the activation ATOM when the function names its own
    # (<FUNCTION ACT (A) ...>), which is where MDL 55 keeps it -- see
    # types.Function.  Everything below wants the argument LIST.
    _ab = 1 if (_fitems and isinstance(_fitems[0], T.Atom)) else 0
    spec = _fitems[_ab] if len(_fitems) > _ab else T.List([])
    body = _fitems[_ab + 1 :]
    # a usable FUNCTION needs an argument LIST and at least one body object (5.2);
    # an ill-formed one errors only WHEN APPLIED, e.g. #FUNCTION () or ((A B C)).
    if getattr(spec, "type_name", None) != "LIST" or not body:
        raise MDLError("apply: FUNCTION needs an argument LIST and a body", fn)
    params = spec.items if isinstance(spec, T._Seq) else []
    bound = []  # names we pushed, to unbind in finally
    _opa = False
    if interp._resumable:
        # the BINDER phase (argument evaluation, defaults) has no record
        # type yet: opaque until the fbody record stands (released there)
        interp._opaque += 1
        _opa = True
    act = Activation(getattr(fn, "actname", None))
    act._actatom = getattr(fn, "actatom", None)

    # Positional argument items as (kind, payload): "raw" = an unevaluated form
    # (from the FORM path), "val" = an already-evaluated value (from APPLY/MAPF,
    # or a SEGMENT spliced in).  Quoted params bind the raw form; everything else
    # is evaluated.  "ARGS" gets the unevaluated rest, "TUPLE" the evaluated rest.
    if raw:
        # keep a SEGMENT arg as a raw form here; it is spliced only when a NON-quote
        # param consumes it (see seg_splice).  A QUOTE param binds the raw SEGMENT
        # itself, unspliced (bug report: !<...> to a 'param must stay a SEGMENT).
        items = [("raw", f) for f in args]
    else:
        items = [("val", v) for v in args]

    argvals = []  # the call's arguments (for the FRAME)
    pushed_frame = False
    _tsp = interp.__dict__.setdefault("_tuple_sp", 0)  # frame's TP mark (9.2.1)
    _sys = None
    if interp._evaltypes:
        # a FUNCTION standing for compiled era code (pkgsys marks the boot
        # library's) binds and runs without EVAL dispatch, as its NBIN would;
        # an ordinary FUNCTION it applies gets the dispatch back
        _sys = interp.__dict__.get("_in_sysfn", False)
        interp._in_sysfn = bool(getattr(fn, "_sysfn", False))
    try:
        # 9.2: ALL supplied arguments EVAL in the caller's environment before
        # ANY parameter is bound (they're the frame's TUPLE first) -- era code
        # passes a local both restructured and raw under the parameter's own
        # name, e.g. nlup's <HASH-HACK <REST .HUV ,HDRLEN> <NTH .HUV ..> ..>.
        # So: compute values with no pushes, then bind in order; OPTIONAL/AUX
        # defaults evaluate at bind time and see the earlier parameters.
        binds = []  # (name, "val" value | "default" form)
        if act.name:  # <DEFINE F ACT (..) ..> activation
            _aa = getattr(act, "_actatom", None)
            binds.append((_aa if _aa is not None else act.name, "val", _act_obj(act)))
        mode = "required"
        saw_call = False
        ai = 0
        i = 0
        while i < len(params):
            p = params[i]
            i += 1
            # MIM writes the FUNCTION's own value DECL into the argument list,
            # as its compiled headers do -- <GFCN ^T$READ ("VALUE" ANY VECTOR)
            # T$INCHAN4> -- and MIMC's DEATH declares itself that way:
            #     (INST "AUX" (N <LENGTH .INST>) "VALUE" ATOM)
            # 55/105 has no such marker (the value DECL is #DECL's (VALUE)),
            # so this is read only on interpreters running MIM: the marker and
            # the DECL after it bind nothing.
            if isinstance(p, T.String) and p.value == "VALUE" and interp._mim:
                i += 1  # skip the DECL that follows
                continue
            # mode markers are STRINGs
            if isinstance(p, T.String) and p.value in _MARKERS:
                m = _MARKER_ALIAS.get(p.value, p.value)
                if m == "CALL":
                    # 9.6: bind to the actual invoking FORM (not a copy), so PUTs
                    # into it change the calling code; reconstruct if unknown (APPLY).
                    if i < len(params) and isinstance(params[i], T.Atom):
                        cf = call_form
                        if cf is None:
                            head = getattr(fn, "_defname", None) or T.Atom("APPLY")
                            cf = T.Form([head] + list(args))
                        binds.append((params[i], "val", cf))
                        i += 1
                    saw_call = True
                    mode = "required"
                elif m == "BIND":
                    # 9.7: bind the ENVIRONMENT that existed at call time (before any
                    # of this FUNCTION's own binding), for <EVAL form E> / <LVAL a E>
                    if i < len(params) and isinstance(params[i], T.Atom):
                        binds.append((params[i], "val", _env_obj(interp)))
                        i += 1
                    mode = "required"
                elif m == "NAME":
                    # next param names the activation (9.8)
                    if i < len(params) and isinstance(params[i], T.Atom):
                        binds.append((params[i], "val", _act_obj(act)))
                        i += 1
                    mode = "required"
                else:
                    mode = m
                continue

            name, default, quoted = _param_parts(p)

            if mode in ("required", "OPTIONAL"):
                if not quoted:
                    _seg_splice(interp, items, ai)  # a value param splices it
                if ai < len(items):
                    it = items[ai]
                    ai += 1
                    v = it[1] if quoted else _arg_val(interp, it)
                    binds.append((name, "val", v))
                    argvals.append(v)
                elif mode == "OPTIONAL":
                    binds.append((name, "default", default))
                else:
                    raise _dispatch_error("TOO-FEW-ARGUMENTS-SUPPLIED", call_form)
            elif mode in ("AUX", "EXTRA"):
                binds.append((name, "default", default))
            elif mode == "ARGS":
                forms = [it[1] for it in items[ai:]]
                # 9.5: "the LIST is a REST of the invoking FORM" -- shared,
                # not copied: a PUT into it changes the caller's code (the
                # 55: <ASH 99 BBB> after the callee's PUT)
                if (
                    raw
                    and call_form is not None
                    and isinstance(call_form, T._Seq)
                    and not any(_is_seg(it) or it[0] == "val" for it in items[ai:])
                ):
                    rest = call_form.view(ai + 1)
                    rest = (
                        rest._share_as("LIST") if isinstance(rest, T._ConsList) else T.List(forms)
                    )
                    binds.append((name, "val", rest))
                else:
                    binds.append((name, "val", T.List(forms)))
                argvals.extend(forms)
                ai = len(items)
            elif mode == "TUPLE":
                vals = []  # evaluated rest; SEGMENTs splice in
                for it in items[ai:]:
                    if _is_seg(it):
                        vals.extend(_as_items(_segment_value(interp, it[1])))
                    else:
                        vals.append(_arg_val(interp, it))
                tup = _stack_tuple(interp, vals)
                tup._activation = act  # a "TUPLE" lives on this frame's stack:
                tup._param_tuple = True  # LEGAL? -> #FALSE once it dies, and
                binds.append((name, "val", tup))  # PRIN1 of a dead one refuses
                argvals.extend(vals)  # ILLEGAL-ARGUMENT-BLOCK (9.2.1)
                ai = len(items)

        # primit.mcr310's TMA (:2779): arguments left over once the whole
        # argument list -- OPTIONAL/TUPLE/ARGS absorption included -- has had
        # its say are an error, not silently dropped.  A "CALL" parameter
        # receives the invoking FORM whole, so any count is legal there.
        if ai < len(items) and not saw_call:
            raise _dispatch_error("TOO-MANY-ARGUMENTS-SUPPLIED", call_form)
        for name, kind, pay in binds:
            v = (
                (_eval_param_init(interp, pay) if pay is not None else UNASSIGNED)
                if kind == "default"
                else pay
            )
            bound.append((name, interp.bind(name, v, frame=act)))
        # 10.1.2: a bare AGAIN/RETURN reaches only a PROG/REPEAT "within the
        # current function": the era's binder leaves LPROG\ !-INTERRUPTS
        # unassigned for the body (the 55: <ASSIGNED? LPROG\ !-INTERRUPTS>
        # inside a FUNCTION called from a PROG is #FALSE)
        from .subrs.control import LPROG as _LPROG

        bound.append((_LPROG, interp.bind(_LPROG, UNASSIGNED, frame=act)))

        act.funct = getattr(fn, "_defname", None)  # (the DEFINEd name)
        act.args = T.Vector(argvals).chtype("TUPLE")
        act.args._activation = act  # frame's arg TUPLE (§9.2.1)
        # A FUNCTION application has NO frame of its own on the era's control
        # stack -- EVAL applies it inline, so the frame that stands for it is
        # its calling form's ``EVAL [<F 1>]`` (witnessed on the 55, 2026-08-15:
        # ``<F 1>`` -> ERROR / EVAL [<ERROR FOO>] / EVAL [<F 1>] / LISTEN).
        # The Activation still goes on the frame list -- bindings are tagged
        # with it and ENVIRONMENTs threshold on it -- but hidden from the walk.
        act.hidden = True
        _frames = interp.__dict__.setdefault("_frames", [])
        act._below = _frames[-1] if _frames else process_bottom(interp)
        act._process = interp._current_process  # its stack (ch20.8)
        _frames.append(act)
        pushed_frame = True
        # the parameters were bound before this frame was pushed, so bind() tagged
        # them with the CALLER; re-tag them to this frame so <LLOC atom frame>
        # attributes a binding to the function that made it (ch16 / FRLVAL).
        for nm, _bid in bound:
            fr = interp.lval_frames.get(nm)
            if fr:
                fr[-1] = act

        pushed_decl = False
        if interp.enforce_decl:
            from . import decl as _decl

            # ONE identity-validated lookup instead of two body scans plus a
            # name list (see _fn_decls); the check itself runs only when the
            # FUNCTION actually declares something.
            fn_decls = _fn_decls(fn, body)
            if fn_decls:
                # `bound` now carries ATOMs for parameters (env._lkey wants the
                # identity); a #DECL names its variables by PNAME, so match on that
                _decl.check_args_parsed(
                    interp, fn_decls, [(nm, getattr(nm, "name", nm)) for nm, _ in bound]
                )
            interp._decl_stack.append(fn_decls)
            act._decls = fn_decls  # binder's #DECL (SPECIAL-CHECK, 14.7.2)
            pushed_decl = True
        interp.activations.append(act)
        _rec = None
        if interp._resumable:  # the resumable-frame record
            from . import resume as _R

            _rec = _R.push(interp, ["fbody", fn, list(body), 0, list(bound)])
            if _opa:  # binder done: transparent now
                interp._opaque -= 1
                _opa = False
        try:
            result = T.EMPTY_FALSE
            while True:
                try:
                    for _bi, b in enumerate(body):
                        if getattr(b, "type_name", None) == "DECL":
                            continue
                        if _rec is not None:
                            _rec[3] = _bi
                        result = evaluate(interp, b)
                    if pushed_decl:  # (VALUE) decl, 14.7.1
                        _decl.check_value(interp, fn_decls, result, "FUNCTION")
                    return result
                except AgainTransfer as ag:
                    if ag.activation is act:
                        continue
                    raise
                except ReturnTransfer as rt:
                    if rt.activation is act:
                        if pushed_decl:  # (VALUE) decl, 14.7.1
                            _decl.check_value(interp, fn_decls, rt.value, "FUNCTION")
                        return rt.value
                    raise
        finally:
            if _rec is not None:
                _R.pop(interp, _rec)
            interp.activations.pop()
            if pushed_decl:
                interp._decl_stack.pop()
    finally:
        if _sys is not None:
            interp._in_sysfn = _sys
        if _opa:  # binder never reached the record
            interp._opaque -= 1
        interp._tuple_sp = _tsp  # pop the frame's TUPLEs (9.2.1):
        # their stack words are now reusable
        if pushed_frame:
            # remove by identity: with coroutines (ch20) another PROCESS may have
            # pushed frames onto the shared list and be suspended above us, so a
            # blind pop() could remove ITS frame instead of ours.
            _fl = interp._frames
            if _fl and _fl[-1] is act:
                _fl.pop()
            else:
                try:
                    _fl.remove(act)
                except ValueError:
                    pass
            act.dead = True  # the call has returned: ACTIVATIONs / TAGs /
            # LOCDs into this frame's bindings are now illegal (ch10.4 / ch12.1.1),
            # exactly as a PROG/REPEAT marks itself dead on exit.
        for name, bid in reversed(bound):
            interp.unbind(name, bid)


def _macro_applicable(mac):
    """The applicable a MACRO holds (ch17.2): a MACRO is PRIMTYPE LIST with
    ONE element, the applicable that computes the expansion -- a FUNCTION
    from DEFMAC (the 55 prints ``#MACRO (#FUNCTION (() ...))``), or an RSUBR
    in a compiled package (`<1 ,IF>` in the era MDLLIB MACROS is `#RSUBR
    [... IF #DECL ("VALUE" FORM "ARGS" ANY) COND]`).  A LIST retyped to
    MACRO by hand holds whatever it holds."""
    items = getattr(mac, "items", None)
    if items:
        first = items[0]
        if T.is_applicable(first):
            return first
    return None


def _rsubr_call_args(interp, holder, arg_forms, call_form=None):
    """The arguments a compiled routine is CALLED with, per its own DECL.

    An RSUBR's third slot is the compiled DECL, ("VALUE" type) then per
    parameter the marker STRINGs the source arglist had -- "QUOTE",
    "OPTIONAL", "ARGS", "TUPLE", "CALL" -- and that parameter's type.  The
    interpreter's MCALL honours them exactly as it does a FUNCTION's arglist:
    a QUOTEd parameter gets the FORM, "ARGS" the REST of the forms
    unevaluated as ONE LIST (era_oracle QU2), "TUPLE" the rest evaluated,
    singly.  Evaluating everything handed <DEFINE QU1 ('A) <TYPE .A>> a
    FIX where MDL 55's compiled QU1 answers FORM, and gave QU2 one argument
    (the LIST) where its entry vector indexes on three (measured 2026-09-09)."""
    decl = holder.items[2] if isinstance(holder, T._Seq) and len(holder.items) > 2 else None
    items = list(getattr(decl, "items", ()) or ())
    if not items or not any(
        isinstance(d, T.String) and d.value in ("QUOTE", "ARGS", "CALL") for d in items
    ):
        return _eval_seq(interp, arg_forms)
    i = 2 if (isinstance(items[0], T.String) and items[0].value == "VALUE") else 0
    out = []
    k = 0
    quote_next = False
    while i < len(items) and k < len(arg_forms):
        d = items[i]
        if isinstance(d, T.String):
            if d.value == "ARGS":
                # ONE argument, the LIST of the remaining forms: the compiled
                # prologue's entry vector indexes on the count it is called
                # with, and for an "ARGS" routine MDL 55 enters it at the
                # one-argument entry (traced 2026-09-09: with the three raw
                # forms passed singly, ADDI A,14(M) landed the PUSHJ @0(A) on
                # itself).  The compiled code takes the LIST from there.
                out.append(T.List(list(arg_forms[k:])))
                return out
            if d.value == "TUPLE":
                out.extend(evaluate(interp, f) for f in arg_forms[k:])
                return out
            if d.value == "CALL":
                out.append(call_form if call_form is not None else T.Form(list(arg_forms)))
                return out
            quote_next = d.value == "QUOTE"
            i += 1
            continue
        out.append(arg_forms[k] if quote_next else evaluate(interp, arg_forms[k]))
        quote_next = False
        k += 1
        i += 1
    out.extend(evaluate(interp, f) for f in arg_forms[k:])
    return out


def _decl_args_split(app):
    """How many arguments an applicable takes BEFORE its "ARGS" parameter, or
    None if it declares no "ARGS" (ch9).  A compiled DECL reads ("VALUE" type)
    and then, per parameter, any marker STRINGs ("QUOTE", "OPTIONAL", "ARGS")
    followed by that parameter's type.  MDLLIB's IF is ("VALUE" FORM "ARGS"
    ANY) -- everything goes in the list -- but IF-NOT is ("VALUE" FORM "QUOTE"
    ANY "ARGS" ANY): one quoted parameter first, THEN the rest, matching its
    source <DEFMAC IF-NOT (\'PRED "ARGS" BODY) ...>."""
    for it in getattr(app, "items", ()):
        items = list(getattr(it, "items", ()))
        if not any(isinstance(d, T.String) and d.value == "ARGS" for d in items):
            continue
        i = 2 if (items and isinstance(items[0], T.String) and items[0].value == "VALUE") else 0
        n = 0
        while i < len(items):
            d = items[i]
            if isinstance(d, T.String):
                if d.value == "ARGS":
                    return n
                i += 1  # QUOTE / OPTIONAL: marks the next
                continue
            n += 1
            i += 1
        return n
    return None


def _top_level_env(interp):
    """The environment a MACRO's first EVAL runs in (17.2.2): only top-level
    bindings are visible (threshold 0), plus whatever the expansion itself
    binds (frames newer than now).  Same machinery as ``<EVAL form env>``."""
    interp._env_ctx.append((0, interp._now_seq(), interp._current_process))


def _expand_macro(interp, mac, raw_args, call_form=None):
    """The FIRST EVAL of a MACRO (ch17.2): apply the applicable it holds to
    the argument FORMS -- evaluating each one the applicable does not QUOTE,
    IN A TOP-LEVEL ENVIRONMENT (17.2.2, witnessed on the 55: with <SET Z
    100> at top level and <DEFINE FZ (Z) <MZ>>, <FZ 5> expands to 100) --
    and return the expansion, WITHOUT the second EVAL.  EXPAND uses this;
    _apply_macro adds the second EVAL."""
    app = _macro_applicable(mac)
    if app is None:
        raise MDLError("BAD-USE-OF-MACRO", mac)
    _top_level_env(interp)
    try:
        if type(app) is T.Function and app.type_name != "MACRO":
            return _apply_function(interp, app, list(raw_args), raw=True, call_form=call_form)
        # a compiled macro: its DECL says how many arguments precede the
        # "ARGS" LIST; the era's own MACROS package hands them unevaluated
        n = _decl_args_split(app)
        args = list(raw_args) if n is None else list(raw_args[:n]) + [T.List(list(raw_args[n:]))]
        return apply_evaluated(interp, app, args)
    finally:
        interp._env_ctx.pop()


def _apply_macro(interp, mac, raw_args, call_form=None):
    """Apply a MACRO: expand it (first EVAL) then EVAL the expansion (ch17)."""
    if interp._resumable:
        from . import resume as _R

        with _R.opaque(interp):  # expansion state is unrecorded
            expansion = _expand_macro(interp, mac, raw_args, call_form)
        return evaluate(interp, expansion)
    return evaluate(interp, _expand_macro(interp, mac, raw_args, call_form))


def _param_parts(p):
    """Return (ATOM, default_or_None, quoted_bool) for a FUNCTION parameter.

    The ATOM, not its PNAME: env._lkey keys a local cell by the atom's
    QUALIFIED name, so a parameter interned on a package oblist must bind
    under that identity or the body's own `.X` reads a different cell.

    One .items per structure looked at: the old shape rebuilt p.items up to
    six times for a quoted parameter (66k calls per era-compiler load).
    """
    if type(p) is T.Atom:
        return p, None, False
    if type(p) is T.Form:  # 'X  ->  <QUOTE X>
        it = p.items
        if (
            len(it) == 2
            and isinstance(it[0], T.Atom)
            and it[0].name == "QUOTE"
            and isinstance(it[1], T.Atom)
        ):
            return it[1], None, True
    if isinstance(p, T._Seq) and p.type_name == "ADECL":
        # MIM writes a parameter's DECL beside it, `AP:ATOM`, and the reader
        # makes that an ADECL of (ATOM DECL) -- which is NOT (ATOM default):
        # taking it as one would bind an "AUX" parameter to its own DECL.
        # 55/105 has no ADECL TYPE, so this cannot fire there.
        it = p.items
        if it and isinstance(it[0], T.Atom):
            return it[0], None, False
    if isinstance(p, T._Seq):  # (ATOM default) or ('ATOM default)
        it = p.items
        if it:
            head = it[0]
            default = it[1] if len(it) > 1 else None
            if isinstance(head, T._Seq) and head.type_name == "ADECL" and head.items:
                head = head.items[0]  # MIM: (NAME:DECL init) -- see above
            if isinstance(head, T.Atom):
                return head, default, False
            if isinstance(head, T.Form):
                hit = head.items
                if (
                    len(hit) == 2
                    and isinstance(hit[0], T.Atom)
                    and hit[0].name == "QUOTE"
                    and isinstance(hit[1], T.Atom)
                ):
                    return hit[1], default, True  # ('NAME default)
    raise MDLError("unsupported FUNCTION parameter", p)


def _act_obj(act):
    a = T.Atom("ACTIVATION")
    a._activation = act
    a.type_name = "ACTIVATION"  # its own TYPE (ch9.8), though stored as an ATOM
    return a


def _env_obj(interp):
    """The ENVIRONMENT at call time (ch9.7): a threshold on Activation._seq equal to
    the caller's frame, so this FUNCTION's own (later) bindings are excluded from it.
    Stored as a magic ATOM of TYPE ENVIRONMENT (PRIMTYPE FRAME)."""
    frames = interp._frames
    caller = frames[-1] if frames else None  # this frame isn't pushed yet
    a = T.Atom("ENVIRONMENT")
    a._env_threshold = caller._seq if caller is not None else 0
    a._env_process = getattr(caller, "_process", None) if caller is not None else None
    a._env_frame = caller
    a.type_name = "ENVIRONMENT"
    return a


def _env_threshold(env):
    """The Activation._seq threshold for an ENVIRONMENT (ch9.7) or an ACTIVATION /
    FRAME used as one (9.7/20.8); None if the object isn't a usable environment."""
    t = getattr(env, "_env_threshold", None)
    if t is not None:
        return t
    act = getattr(env, "_activation", None)
    if act is not None:
        return act._seq
    fr = getattr(env, "activation", None)  # a FRAME object wraps an activation
    if fr is not None and hasattr(fr, "_seq"):
        return fr._seq
    return None


def _env_ref(interp, env):
    """(threshold, owner-process) for an environment-ish argument.  Handles
    everything _env_threshold does, plus a PROCESS (20.9: "a RESUMABLE PROCESS
    can be used in place of an ENVIRONMENT in any application" -- the
    environment current at its topmost frame).  (None, None) if unusable."""
    if isinstance(env, T.Process):
        for fr in reversed(frames_of(interp, env)):
            if getattr(fr, "_process", None) is env and not fr.dead:
                return fr._seq, env
        return 0, env  # no frames yet: only its own cells
    t = getattr(env, "_env_threshold", None)
    if t is not None:
        return t, getattr(env, "_env_process", None)
    act = getattr(env, "_activation", None)
    if act is None:
        # a FRAME is usable wherever an ENVIRONMENT is (ch16.3.3's <LVAL atom
        # frame>): _frame_obj hangs the Activation off ``_frame``, and without
        # this the frame argument was silently IGNORED and LVAL answered from
        # the current bindings instead (MDL 55 oracle, 2026-08-12).
        act = getattr(env, "_frame", None)
    if act is None:
        fr = getattr(env, "activation", None)
        if fr is not None and hasattr(fr, "_seq"):
            act = fr
    if act is not None:
        return act._seq, getattr(act, "_process", None)
    return None, None
