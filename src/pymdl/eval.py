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
from .env import (Interpreter, MDLError, Unbound, Activation,
                  ReturnTransfer, AgainTransfer, ErretTransfer, UNASSIGNED)


_MAX_DEPTH = 1200          # MDL-call depth; runaway loops -> catchable MDLError
                           # (new_interpreter raises sys recursionlimit to suit)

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
    if getattr(interp, "_aborting", False):
        raise MDLError("evaluation aborted (runaway recursion)")
    d = getattr(interp, "_depth", 0) + 1
    interp._depth = d
    try:
        if d > _MAX_DEPTH:
            interp._aborting = True
            raise MDLError("evaluation too deep (runaway recursion)")
        if getattr(interp, "_any_stepping", 0) and _step_hook is not None:
            return _step_hook(interp, obj)        # 1STEP single-step break (ch20.7.6)
        if interp._int_armed and _int_poll is not None:
            interp._int_tick += 1                 # throttle: poll every 64 evals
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
            # appendix 4: an internal error offers itself ONCE to the "ERROR"
            # interrupt (canonical name atom first), exactly as an explicit
            # <ERROR ...> does; a handler that takes care of it supplies the
            # failing subexpression's value via <ERRET value frame>
            if getattr(e, "_offered", False) or getattr(interp, "_aborting", False):
                raise
            e._offered = True
            from .subrs.builtins2 import offer_internal_error, _NO_HANDLE
            v = offer_internal_error(interp, e)
            if v is not _NO_HANDLE:
                return v
            raise
        except (ReturnTransfer, AgainTransfer) as tr:
            # OUTERMOST eval only: a control transfer nothing above can catch
            # must never escape as a Python exception (the oracle saw a raw
            # ReturnTransfer traceback from <PROG () <ERRET 9 <FRAME>>>,
            # 2026-08-13).  The era equivalent -- ERRET/RETURN stripping to
            # the REP -- ends the computation, which for an API-driven eval
            # is a refusal.
            if d > 1:
                raise
            raise MDLError("TOP-LEVEL-CONTROL-TRANSFER",
                           getattr(tr, "value", None) or T.False_())
        except ErretTransfer as te:
            # ERRET stripping past everything (16.4: unwind-then-return; the
            # default frame is the REP's LISTEN).  An interactive error level
            # catches its own ErretTransfer below this point, so one reaching
            # the OUTERMOST eval is targeting the REP itself -- the
            # computation is over, and for an API-driven eval that is a
            # refusal carrying the value.
            if d > 1:
                raise
            val = te.value if te.value is not None else T.False_()
            raise MDLError("ERRET-TO-TOP-LEVEL", val)
    finally:
        interp._depth = d - 1


def _evaluate(interp: Interpreter, obj: T.Object) -> T.Object:
    t = type(obj)

    if t in (T.Fix, T.Float, T.String, T.Character, T.Subr, T.Fsubr,
             T.Function, T.False_):
        return obj

    if t is T.Atom:
        return obj                      # ATOMs are self-evaluating (use .X/,X)

    # type declarations are data, not code: a #DECL must not have its type
    # patterns (e.g. <<PRIMTYPE VECTOR> ATOM CEXIT>) evaluated/applied
    if getattr(obj, "type_name", None) == "DECL":
        return obj

    # EVAL dispatches on the TYPE, not the Python class -- the era's EVAL is
    # a GETYP over the type word, so a LIST CHTYPEd to FORM evaluates as a
    # form (the manual's own CHTYPE example, 6.3.4: <CHTYPE (+ 2 2) FORM>)
    # and a FORM CHTYPEd to LIST evaluates element-wise.  Confirmed against
    # the MDL 55 oracle (2026-08-12 report).  CHTYPE guarantees the PRIMTYPE
    # matches, so .items is always right for these.
    tn = getattr(obj, "type_name", None)
    if tn == "FORM" and isinstance(obj, T._Seq):
        return _eval_form(interp, obj if t is T.Form else T.Form(list(obj.items)))

    # Only TYPE LIST/VECTOR/UVECTOR evaluates element-wise (a new structure of
    # the EVALs of its elements).  A structure CHTYPEd to a custom TYPE keeps its
    # Python class but has a different type_name; per the manual (7.5) it is NOT
    # evaluated element-wise (it has no EVALTYPE) -- it evaluates to itself.  This
    # also avoids infinite recursion on cyclic custom structures such as the maze's
    # CEXIT exits (which point back to their rooms).
    if tn == "LIST" and isinstance(obj, T._Seq):
        return _eval_list_literal(interp, obj.items)
    if t is T.Vector and tn == "VECTOR":
        return T.Vector(_eval_seq(interp, obj.items))
    if t is T.Uvector and tn == "UVECTOR":
        return T.Uvector(_eval_seq(interp, obj.items))

    if obj.type_name == "SEGMENT":          # reader Segment or CHTYPE'd-to-SEGMENT
        return _segment_value(interp, obj)

    if t is T.ReadEval:
        return evaluate(interp, obj.obj)

    # A CHTYPEd structure (a custom TYPE whose TYPEPRIM is LIST/VECTOR/UVECTOR)
    # is NOT evaluated element-wise.  Per the manual (7.5): EVAL of such a TYPE
    # returns the object itself unless the TYPE has a user EVALTYPE (ch6.4.4) --
    # then EVAL is that ``how`` applied to the object.  (The built-in EVALTYPEs,
    # FORM and SEGMENT, are handled above; evaluating element-wise would recurse
    # forever on cyclic data such as the maze's CEXIT exits.)
    et = interp.__dict__.get("_evaltypes")
    if et:
        how = et.get(obj.type_name)
        if how is not None and not isinstance(how, T.Atom):
            return apply_evaluated(interp, how, [obj])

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
            evaluate(interp, it.obj)      # %%form: eval for side effect, splice nothing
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
    t = T.Vector().chtype("TUPLE")         # exact TUPLE typing (own PRIMTYPE)
    t.store, t.offset, t._end = stk, base, need
    t._start = base                        # TOP/BACK stop at the TUPLE's base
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
    if isinstance(form, T.Form) and form.items and \
            isinstance(form.items[0], T.Atom) and \
            form.items[0].name in ("TUPLE", "ITUPLE"):
        try:
            gv = interp.gvals.get((form.items[0].name, form.items[0].oblist)) \
                or interp.gval(form.items[0].name)
        except Exception:
            gv = None
        if isinstance(gv, T.Subr) and gv.name in ("TUPLE", "ITUPLE"):
            vals = _eval_seq(interp, form.items[1:])
            if gv.name == "TUPLE":
                return _stack_tuple(interp, list(vals))
            from .subrs.struc import _ielems
            return _stack_tuple(interp, _ielems(interp, vals))
    return evaluate(interp, form)


def _eval_list_literal(interp, items):
    """A LIST written directly: ( ... ).

    7.6: "if .L is a LIST, <LIST !.L> makes a copy of .L whereas (!.L)
    doesn't."  So a trailing SEGMENT whose value is a LIST is SHARED as the new
    list's tail -- the prefix is consed onto it, exactly as the era interpreter
    conses (ICONS links a new node's cdr to the existing list).  Only the LIST
    SUBR copies.

    The compiler depends on this: CODGEN's ADD:STACK grows its stack model with
    <SET STK (0 !.STK)> and STACK:L then walks by REST until <==? .TO .FROM>,
    which only terminates if the old list IS the new one's tail."""
    if items and getattr(items[-1], "type_name", None) == "SEGMENT":
        head = _eval_seq(interp, items[:-1])          # left to right, as MDL
        tail = _segment_value(interp, items[-1])
        if type(tail) is T.List and tail.type_name == "LIST":
            if not head:
                return tail                           # (!.L) is .L, uncopied
            new = T.List(head)
            new.view(len(head) - 1).putrest(tail)     # last node's cdr := .L
            return new
        return T.List(head + _as_items(tail))
    return T.List(_eval_seq(interp, items))


def _as_items(obj):
    if isinstance(obj, T._Seq):                       # LIST/VECTOR/UVECTOR/BYTES
        return list(obj.items)
    if isinstance(obj, T.String):                     # 7.7.3: splice its CHARACTERs
        return [obj.nth(i) for i in range(1, obj.length() + 1)]
    raise MDLError("SEGMENT did not evaluate to a structure", obj)


def _segment_value(interp, seg: T.Segment):
    if len(seg.items) == 1:
        return evaluate(interp, seg.items[0])
    return _apply_form(interp, seg.items)


def _eval_form(interp, form: T.Form):
    if not form.items:
        return T.EMPTY_FALSE
    return _apply_form(interp, form.items, call_form=form)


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
                # (UNBOUND-VARIABLE atom CALLER) -- what npck's L-HANDLER
                # dynamic loading dispatches on (appendix 4)
                ue.era = ("UNBOUND-VARIABLE", head.name, head.oblist, "CALLER")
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
    at = interp.__dict__.get("_applytypes")
    if at:
        how = at.get(getattr(app, "type_name", None))
        if how is not None:
            return apply_evaluated(interp, how, [app] + _eval_seq(interp, arg_forms))
    if type(app) is T.Fsubr:
        if not interp.__dict__.get("_resumable"):
            return app.fn(interp, arg_forms)
        from . import resume as _R
        if app.fn in _R.TRANSPARENT:         # records its own construct frame
            return app.fn(interp, arg_forms)
        with _R.opaque(interp):              # un-instrumented: honest opacity
            return app.fn(interp, arg_forms)
    if type(app) is T.Subr:
        if not interp.__dict__.get("_resumable"):
            return app.fn(interp, _eval_seq(interp, arg_forms))
        from . import resume as _R
        if app.fn in _R.TRANSPARENT:
            return app.fn(interp, _eval_seq(interp, arg_forms))
        # the resumable-frame call record: arg position while evaluating,
        # then the fn's dynamic extent marked opaque
        vals = []
        rec = _R.push(interp, ["call", app, list(arg_forms), vals, 0, "args"])
        try:
            for _ai, f in enumerate(arg_forms):
                rec[4] = _ai
                if getattr(f, "type_name", None) == "SEGMENT" or \
                        type(f) is T.ReadEval:
                    vals.extend(_eval_seq(interp, [f]))    # splice as _eval_seq
                else:
                    vals.append(evaluate(interp, f))
            rec[5] = "applied"
            with _R.opaque(interp):
                return app.fn(interp, vals)
        finally:
            _R.pop(interp, rec)
    if type(app) is T.Function:
        if app.type_name == "MACRO":
            return _apply_macro(interp, app, arg_forms)
        return _apply_function(interp, app, arg_forms, raw=True, call_form=call_form)
    if type(app) is T.Closure:
        bound = []
        try:
            for name, val in app.captures:        # restore captured VALUEs (ch9.11)
                bound.append((name, interp.bind(name, val)))
            return apply(interp, app.fn, arg_forms)
        finally:
            for name, bid in reversed(bound):
                interp.unbind(name, bid)
    if type(app) is T.Offset:
        return _apply_index(interp, app.index, _eval_seq(interp, arg_forms), app.decl)
    if type(app) is T.Fix and app.type_name == "FIX":
        # a FIX is applicable: <N struct> = NTH, <N struct val> = PUT
        # (only TYPE FIX: a retyped WORD/OPCODE is not applicable)
        return _apply_index(interp, app.value, _eval_seq(interp, arg_forms))
    # ch19 compiled subroutines: an RSUBR/RSUBR-ENTRY is a VECTOR whose first
    # element is the code (the real machine code on the PDP-10; in pymdl, the
    # applicable host/interpreted routine).  Apply by delegating to that slot.
    if getattr(app, "type_name", None) in T._RSUBR_TYPES and isinstance(app, T._Seq) \
            and app.items:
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
        holder = app          # whose vector the code's M/R-relative refs mean
        if isinstance(target, T.Atom):
            target = interp.gvals.get((target.name, target.oblist)) or \
                interp.gval(target.name)
            if entry_off and getattr(target, "type_name", None) in T._RSUBR_TYPES \
                    and isinstance(target, T._Seq) and target.items:
                # An RSUBR-ENTRY shares its PARENT's code block -- and its
                # parent's REFERENCE VECTOR.  Compiled type tests are CAIE
                # @n(R) through that vector's %<TYPE-C ...> items (cacs.fbin's
                # REACS), so R built from the entry's own 3-item vector reads
                # garbage past it.
                holder = target
                target = target.items[0]          # the parent's code slot
        if getattr(target, "type_name", None) == "CODE":
            # real machine code (e.g. the assembler's own output): execute it
            # on the in-process PDP-10 under the MDL calling convention
            from .pdp10 import execute_rsubr
            return execute_rsubr(interp, holder, _eval_seq(interp, arg_forms),
                                 code=target, entry=entry_off,
                                 m_base=0 if entry_off else None)
        if getattr(target, "type_name", None) == "PCODE":
            from .pdp10 import execute_pcode      # purified: code in the SAV
            return execute_pcode(interp, holder, _eval_seq(interp, arg_forms),
                                 target, entry=entry_off or None)
        return apply(interp, target, arg_forms)
    raise MDLError("not applicable", app)


def _apply_index(interp, idx, args, decl=None):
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
        buckets = struct.items                    # PRIMTYPE UVECTOR of buckets
        if not (1 <= idx <= len(buckets)):
            raise MDLError("NTH-REST-PUT-OUT-OF-RANGE", struct)
        return buckets[idx - 1]
    if isinstance(struct, (T._Seq, T.String)):
        from .subrs.struc import _in_range        # circular-LIST-safe (ch7.8)
        if not _in_range(struct, idx):
            raise MDLError("NTH-REST-PUT-OUT-OF-RANGE", struct)   # appendix-4
    elif not isinstance(struct, T._Seq):
        raise MDLError("NON-STRUCTURED-ARG-TO-INTERNAL-PUT-REST-NTH-TOP-OR-BACK",
                       struct)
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
    if interp._rmon:                              # ch21.8.9 READ monitor
        from .subrs.interrupts import monitor_read
        monitor_read(interp, struct, idx)
    return struct.nth(idx)


def apply_evaluated(interp, app, args):
    """APPLY/MAPF entry point: args are already evaluated objects."""
    at = interp.__dict__.get("_applytypes")       # APPLYTYPE dispatch (ch6.4.4)
    if at:
        how = at.get(getattr(app, "type_name", None))
        if how is not None and how is not app:    # guard self-reference
            return apply_evaluated(interp, how, [app] + list(args))
    if type(app) is T.Fsubr:
        if interp.__dict__.get("_resumable"):
            from . import resume as _R
            if app.fn not in _R.TRANSPARENT:
                with _R.opaque(interp):           # honest opacity (as apply)
                    return app.fn(interp, args)
        return app.fn(interp, args)               # rare; pass through
    if type(app) is T.Subr:
        if interp.__dict__.get("_resumable"):
            from . import resume as _R
            if app.fn not in _R.TRANSPARENT:
                with _R.opaque(interp):
                    return app.fn(interp, list(args))
        return app.fn(interp, list(args))
    if type(app) is T.Function:
        if app.type_name == "MACRO":
            return _apply_macro(interp, app, args)
        return _apply_function(interp, app, list(args), raw=False)
    if type(app) is T.Closure:                     # ch9.11: rebind captures, then apply
        bound = []
        try:
            for name, val in app.captures:
                bound.append((name, interp.bind(name, val)))
            return apply_evaluated(interp, app.fn, args)
        finally:
            for name, bid in reversed(bound):
                interp.unbind(name, bid)
    if type(app) is T.Offset:
        return _apply_index(interp, app.index, list(args), app.decl)
    if type(app) is T.Fix:
        return _apply_index(interp, app.value, list(args))
    if getattr(app, "type_name", None) in T._RSUBR_TYPES and isinstance(app, T._Seq) \
            and app.items:
        _ovr = interp.__dict__.get("_pymac_overrides")    # see apply() above
        if _ovr and len(app.items) > 1 and isinstance(app.items[1], T.Atom):
            _fn = _ovr.get(app.items[1].name)
            if _fn is not None:
                return _fn(interp, list(args))
        target = app.items[0]
        entry_off = getattr(app, "_entry_offset", 0)      # ch19.7 ENTRY-LOC
        holder = app          # whose vector the code's M/R-relative refs mean
        if isinstance(target, T.Atom):
            target = interp.gvals.get((target.name, target.oblist)) or \
                interp.gval(target.name)
            if entry_off and getattr(target, "type_name", None) in T._RSUBR_TYPES \
                    and isinstance(target, T._Seq) and target.items:
                holder = target       # the entry shares the PARENT's vector
                target = target.items[0]          # ... and its code slot
        if getattr(target, "type_name", None) == "CODE":
            from .pdp10 import execute_rsubr
            return execute_rsubr(interp, holder, list(args), code=target,
                                 entry=entry_off,
                                 m_base=0 if entry_off else None)
        if getattr(target, "type_name", None) == "PCODE":
            from .pdp10 import execute_pcode          # purified: code in the SAV
            return execute_pcode(interp, holder, list(args), target,
                                 entry=entry_off or None)
        return apply_evaluated(interp, target, args)         # ch19: via code slot
    raise MDLError("not applicable", app)


# --- FUNCTION application --------------------------------------------------

_MARKERS = ("OPTIONAL", "OPT", "AUX", "EXTRA", "ARGS", "TUPLE", "CALL", "BIND",
            "NAME", "ACT")
# argument-list string aliases (ch9): canonicalize before dispatch
_MARKER_ALIAS = {"OPT": "OPTIONAL", "EXTRA": "AUX", "ACT": "NAME"}


def _apply_function(interp, fn: T.Function, args, raw=False, call_form=None):
    spec = fn.arglist
    # a usable FUNCTION needs an argument LIST and at least one body object (5.2);
    # an ill-formed one errors only WHEN APPLIED, e.g. #FUNCTION () or ((A B C)).
    if getattr(spec, "type_name", None) != "LIST" or not fn.body:
        raise MDLError("apply: FUNCTION needs an argument LIST and a body", fn)
    params = spec.items if isinstance(spec, T._Seq) else []
    bound = []           # names we pushed, to unbind in finally
    _opa = False
    if interp.__dict__.get("_resumable"):
        # the BINDER phase (argument evaluation, defaults) has no record
        # type yet: opaque until the fbody record stands (released there)
        interp._opaque += 1
        _opa = True
    act = Activation(getattr(fn, "actname", None))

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

    def as_val(item):
        kind, pay = item
        return pay if kind == "val" else evaluate(interp, pay)

    def as_raw(item):
        return item[1]                       # the form (or value, for spliced)

    def is_seg(item):
        return item[0] == "raw" and getattr(item[1], "type_name", None) == "SEGMENT"

    def seg_splice(ai):
        """If items[ai] is a raw SEGMENT (consumed by a value param), replace it in
        place with its EVALuated, spliced elements (0+ values)."""
        while ai < len(items) and is_seg(items[ai]):
            vals = _as_items(_segment_value(interp, items[ai][1]))
            items[ai:ai + 1] = [("val", v) for v in vals]
            if vals:
                break                        # items[ai] is now the first spliced value

    def push(name, value):
        bound.append((name, interp.bind(name, value)))

    argvals = []                             # the call's arguments (for the FRAME)
    pushed_frame = False
    _tsp = interp.__dict__.setdefault("_tuple_sp", 0)   # frame's TP mark (9.2.1)
    try:
        # 9.2: ALL supplied arguments EVAL in the caller's environment before
        # ANY parameter is bound (they're the frame's TUPLE first) -- era code
        # passes a local both restructured and raw under the parameter's own
        # name, e.g. nlup's <HASH-HACK <REST .HUV ,HDRLEN> <NTH .HUV ..> ..>.
        # So: compute values with no pushes, then bind in order; OPTIONAL/AUX
        # defaults evaluate at bind time and see the earlier parameters.
        binds = []                           # (name, "val" value | "default" form)
        if act.name:                         # <DEFINE F ACT (..) ..> activation
            binds.append((act.name, "val", _act_obj(act)))
        mode = "required"
        saw_call = False
        ai = 0
        i = 0
        while i < len(params):
            p = params[i]; i += 1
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
                        binds.append((params[i].name, "val", cf)); i += 1
                    saw_call = True
                    mode = "required"
                elif m == "BIND":
                    # 9.7: bind the ENVIRONMENT that existed at call time (before any
                    # of this FUNCTION's own binding), for <EVAL form E> / <LVAL a E>
                    if i < len(params) and isinstance(params[i], T.Atom):
                        binds.append((params[i].name, "val", _env_obj(interp))); i += 1
                    mode = "required"
                elif m == "NAME":
                    # next param names the activation (9.8)
                    if i < len(params) and isinstance(params[i], T.Atom):
                        binds.append((params[i].name, "val", _act_obj(act))); i += 1
                    mode = "required"
                else:
                    mode = m
                continue

            name, default, quoted = _param_parts(p)

            if mode in ("required", "OPTIONAL"):
                if not quoted:
                    seg_splice(ai)           # a value param splices a SEGMENT arg
                if ai < len(items):
                    it = items[ai]; ai += 1
                    v = as_raw(it) if quoted else as_val(it)
                    binds.append((name, "val", v)); argvals.append(v)
                elif mode == "OPTIONAL":
                    binds.append((name, "default", default))
                else:
                    hint = ""
                    if call_form is not None and getattr(call_form, "items", None):
                        head = call_form.items[0]
                        hint = " in <%s ...>" % getattr(head, "name", head)
                    raise MDLError(
                        f"too few arguments to FUNCTION (need {name}){hint}")
            elif mode in ("AUX", "EXTRA"):
                binds.append((name, "default", default))
            elif mode == "ARGS":
                forms = [as_raw(it) for it in items[ai:]]
                binds.append((name, "val", T.List(forms)))
                argvals.extend(forms); ai = len(items)
            elif mode == "TUPLE":
                vals = []                    # evaluated rest; SEGMENTs splice in
                for it in items[ai:]:
                    if is_seg(it):
                        vals.extend(_as_items(_segment_value(interp, it[1])))
                    else:
                        vals.append(as_val(it))
                tup = _stack_tuple(interp, vals)
                tup._activation = act        # a "TUPLE" lives on this frame's stack:
                tup._param_tuple = True      # LEGAL? -> #FALSE once it dies, and
                binds.append((name, "val", tup))   # PRIN1 of a dead one refuses
                argvals.extend(vals)               # ILLEGAL-ARGUMENT-BLOCK (9.2.1)
                ai = len(items)

        # primit.mcr310's TMA (:2779): arguments left over once the whole
        # argument list -- OPTIONAL/TUPLE/ARGS absorption included -- has had
        # its say are an error, not silently dropped.  A "CALL" parameter
        # receives the invoking FORM whole, so any count is legal there.
        if ai < len(items) and not saw_call:
            hint = ""
            if call_form is not None and getattr(call_form, "items", None):
                head = call_form.items[0]
                hint = " in <%s ...>" % getattr(head, "name", head)
            raise MDLError("TOO-MANY-ARGUMENTS-SUPPLIED" + hint)
        for name, kind, pay in binds:
            if kind == "default":
                push(name, _eval_param_init(interp, pay) if pay is not None else UNASSIGNED)
            else:
                push(name, pay)

        act.funct = getattr(fn, "_defname", None)        # FRAME info (ch16)
        act.args = T.Vector(argvals).chtype("TUPLE")
        act.args._activation = act                       # frame's arg TUPLE (§9.2.1)
        _frames = interp.__dict__.setdefault("_frames", [])
        # link to the caller's Activation so <FRAME f> can walk down the control
        # stack even after f's own call has returned (FRM/FRAMES, ch16.3.3) -- the
        # live list is popped on return, but the chain persists.
        if _frames:
            act._below = _frames[-1]
        else:
            # a call made from the REP sits ABOVE the REP's LISTEN frame
            # (16.3.3): the downward walk shows ... > F1 > LISTEN > TOPLEVEL
            from .subrs.control import _listen_frame
            act._below = _listen_frame(interp)
        act._process = interp.__dict__.get("_current_process")   # its stack (ch20.8)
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
            _decl.check_args(interp, fn.body, [nm for nm, _ in bound])
            # track this FUNCTION's #DECL so mid-body <SET>s can be checked too
            fn_decls = {}
            for b in fn.body:
                if getattr(b, "type_name", None) == "DECL":
                    fn_decls = _decl.parse_decl(b)
                    break
            interp.__dict__.setdefault("_decl_stack", []).append(fn_decls)
            act._decls = fn_decls            # binder's #DECL (SPECIAL-CHECK, 14.7.2)
            pushed_decl = True
        interp.activations.append(act)
        _rec = None
        if interp.__dict__.get("_resumable"):    # the resumable-frame record
            from . import resume as _R
            _rec = _R.push(interp, ["fbody", fn, list(fn.body), 0,
                                    list(bound)])
            if _opa:                             # binder done: transparent now
                interp._opaque -= 1
                _opa = False
        try:
            result = T.EMPTY_FALSE
            while True:
                try:
                    for _bi, b in enumerate(fn.body):
                        if getattr(b, "type_name", None) == "DECL":
                            continue
                        if _rec is not None:
                            _rec[3] = _bi
                        result = evaluate(interp, b)
                    if pushed_decl:                      # (VALUE) decl, 14.7.1
                        _decl.check_value(interp, fn_decls, result, "FUNCTION")
                    return result
                except AgainTransfer as ag:
                    if ag.activation is act:
                        continue
                    raise
                except ReturnTransfer as rt:
                    if rt.activation is act:
                        if pushed_decl:                  # (VALUE) decl, 14.7.1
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
        if _opa:                             # binder never reached the record
            interp._opaque -= 1
        interp._tuple_sp = _tsp              # pop the frame's TUPLEs (9.2.1):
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
            act.dead = True            # the call has returned: ACTIVATIONs / TAGs /
            # LOCDs into this frame's bindings are now illegal (ch10.4 / ch12.1.1),
            # exactly as a PROG/REPEAT marks itself dead on exit.
        for name, bid in reversed(bound):
            interp.unbind(name, bid)


def _macro_applicable(mac):
    """A MACRO built around an already-applicable object rather than a FUNCTION
    body (ch17): a MACRO is PRIMTYPE LIST holding one applicable, so a compiled
    package's MACRO holds an RSUBR -- `<1 ,IF>` in the era MDLLIB MACROS is
    `#RSUBR [... IF #DECL ("VALUE" FORM "ARGS" ANY) COND]`.  Stored that way,
    what a FUNCTION would call its arglist IS the applicable.  Returns it, or
    None for an ordinary FUNCTION-bodied macro."""
    spec = getattr(mac, "arglist", None)
    if getattr(spec, "type_name", None) in T._RSUBR_TYPES or type(spec) is T.Subr:
        return spec
    return None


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
        i = 2 if (items and isinstance(items[0], T.String)
                  and items[0].value == "VALUE") else 0
        n = 0
        while i < len(items):
            d = items[i]
            if isinstance(d, T.String):
                if d.value == "ARGS":
                    return n
                i += 1                      # QUOTE / OPTIONAL: marks the next
                continue
            n += 1
            i += 1
        return n
    return None


def _expand_macro(interp, mac: T.Function, raw_args):
    """The FIRST EVAL of a MACRO (ch17): bind params to the UNevaluated args,
    evaluate the body, and return the expansion -- WITHOUT the second EVAL.
    EXPAND uses this; _apply_macro adds the second EVAL."""
    app = _macro_applicable(mac)
    if app is not None:                  # compiled macro: apply it, unevaluated
        n = _decl_args_split(app)
        args = (list(raw_args) if n is None
                else list(raw_args[:n]) + [T.List(list(raw_args[n:]))])
        return apply_evaluated(interp, app, args)
    spec = mac.arglist
    params = spec.items if isinstance(spec, T._Seq) else []
    bound = []
    try:
        mode = "required"
        ai = 0
        i = 0
        while i < len(params):
            p = params[i]; i += 1
            if isinstance(p, T.String) and p.value in _MARKERS:
                mode = _MARKER_ALIAS.get(p.value, p.value)
                continue
            name, default, _q = _param_parts(p)
            if mode in ("required", "OPTIONAL"):
                if ai < len(raw_args):
                    bound.append((name, interp.bind(name, raw_args[ai]))); ai += 1
                elif mode == "OPTIONAL":
                    val = _eval_param_init(interp, default) if default is not None else UNASSIGNED
                    bound.append((name, interp.bind(name, val)))
                else:
                    raise MDLError(f"too few arguments to MACRO (need {name})")
            elif mode in ("AUX", "EXTRA"):
                val = _eval_param_init(interp, default) if default is not None else UNASSIGNED
                bound.append((name, interp.bind(name, val)))
            elif mode in ("ARGS", "TUPLE"):
                bound.append((name, interp.bind(name, T.List(list(raw_args[ai:])))))
                ai = len(raw_args)
        expansion = T.EMPTY_FALSE
        for b in mac.body:
            if getattr(b, "type_name", None) == "DECL":
                continue
            expansion = evaluate(interp, b)
    finally:
        for name, bid in reversed(bound):
            interp.unbind(name, bid)
    return expansion


def _apply_macro(interp, mac: T.Function, raw_args):
    """Apply a MACRO: expand it (first EVAL) then EVAL the expansion (ch17)."""
    if interp.__dict__.get("_resumable"):
        from . import resume as _R
        with _R.opaque(interp):              # expansion state is unrecorded
            expansion = _expand_macro(interp, mac, raw_args)
        return evaluate(interp, expansion)
    return evaluate(interp, _expand_macro(interp, mac, raw_args))


def _param_parts(p):
    """Return (name, default_or_None, quoted_bool) for a FUNCTION parameter."""
    if type(p) is T.Atom:
        return p.name, None, False
    if type(p) is T.Form:               # 'X  ->  <QUOTE X>
        if (len(p.items) == 2 and isinstance(p.items[0], T.Atom)
                and p.items[0].name == "QUOTE" and isinstance(p.items[1], T.Atom)):
            return p.items[1].name, None, True
    if isinstance(p, T._Seq) and p.items:   # (ATOM default) or ('ATOM default)
        head = p.items[0]
        default = p.items[1] if len(p.items) > 1 else None
        if isinstance(head, T.Atom):
            return head.name, default, False
        if (isinstance(head, T.Form) and len(head.items) == 2
                and isinstance(head.items[0], T.Atom)
                and head.items[0].name == "QUOTE"
                and isinstance(head.items[1], T.Atom)):
            return head.items[1].name, default, True   # ('NAME default)
    raise MDLError("unsupported FUNCTION parameter", p)


def _act_obj(act):
    a = T.Atom("ACTIVATION")
    a._activation = act
    a.type_name = "ACTIVATION"     # its own TYPE (ch9.8), though stored as an ATOM
    return a


def _env_obj(interp):
    """The ENVIRONMENT at call time (ch9.7): a threshold on Activation._seq equal to
    the caller's frame, so this FUNCTION's own (later) bindings are excluded from it.
    Stored as a magic ATOM of TYPE ENVIRONMENT (PRIMTYPE FRAME)."""
    frames = interp.__dict__.get("_frames")
    caller = frames[-1] if frames else None      # this frame isn't pushed yet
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
    fr = getattr(env, "activation", None)        # a FRAME object wraps an activation
    if fr is not None and hasattr(fr, "_seq"):
        return fr._seq
    return None


def _env_ref(interp, env):
    """(threshold, owner-process) for an environment-ish argument.  Handles
    everything _env_threshold does, plus a PROCESS (20.9: "a RESUMABLE PROCESS
    can be used in place of an ENVIRONMENT in any application" -- the
    environment current at its topmost frame).  (None, None) if unusable."""
    if isinstance(env, T.Process):
        for fr in reversed(interp.__dict__.get("_frames", ())):
            if getattr(fr, "_process", None) is env and not fr.dead:
                return fr._seq, env
        return 0, env                            # no frames yet: only its own cells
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
