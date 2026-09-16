"""Binding, control flow, and application.

FSUBRs (raw args): QUOTE COND AND OR DEFINE FUNCTION PROG REPEAT BIND
SUBRs:             SET SETG LVAL GVAL VALUE RETURN AGAIN EVAL APPLY
                   MAPF MAPR MAPLEAVE MAPSTOP
"""

from __future__ import annotations

from .. import eval as _ev
from .. import types as T
from ..env import (
    UNASSIGNED,
    Activation,
    AgainTransfer,
    GoTransfer,
    MapLeave,
    MapRet,
    MapStop,
    MDLError,
    ReturnTransfer,
    Unbound,
    _lkey,
)
from .registry import fsubr, subr

# How many values a program-driven loop may accumulate before pymdl signals
# the era's storage error instead of exhausting the HOST's memory.  The era's
# ceiling was its core image; ours is a count, settable per interpreter
# (``interp.accum_limit``) or by PYMDL_ACCUM_LIMIT.  The number matters far
# less than having one: it turns a machine-killer into a recoverable error.
_ACCUM_LIMIT_DEFAULT = 2_000_000


def _accum_limit(interp):
    lim = getattr(interp, "accum_limit", None)
    if lim is None:
        import os

        lim = int(os.environ.get("PYMDL_ACCUM_LIMIT", _ACCUM_LIMIT_DEFAULT))
    return lim


# --- FSUBRs ----------------------------------------------------------------


@fsubr("QUOTE")
def f_quote(interp, forms):
    return forms[0]


@fsubr("COND")
def f_cond(interp, forms):
    # 8.3: "If it can't find a non-FALSE, it returns the last FALSE it saw."
    # The LAST one, not a fresh empty one -- a FALSE carries its reasons (8.1),
    # and 11.3's COUNT-CHAR is written to hand OPEN's #FALSE (reason file
    # status) straight back to its caller.  This returned T.False_() until
    # 2026-09-10, which silently threw every reason away.
    last = None
    rec = None
    if interp.__dict__.get("_resumable"):
        from .. import resume as _R

        rec = _R.push(interp, ["cond", list(forms), 0, -1])
    try:
        for _ci, clause in enumerate(forms):
            # one .items per clause -- three separate builds (the emptiness
            # check, the test, the body) each re-ran the flat-cache check
            ci = clause.items if isinstance(clause, T._Seq) else None
            if not ci:
                raise MDLError("COND clause must be a non-empty LIST", clause)
            if rec is not None:
                rec[2], rec[3] = _ci, -1
            test = _ev.evaluate(interp, ci[0])
            if T.is_false(test):
                last = test
            else:
                result = test
                for _fi, b in enumerate(ci[1:]):
                    if rec is not None:
                        rec[3] = _fi + 1
                    result = _ev.evaluate(interp, b)
                return result
        return last if last is not None else T.False_()
    finally:
        if rec is not None:
            _R.pop(interp, rec)


def resume_cond(interp, rec, inner):
    """Re-enter a saved COND at (clause ci, form fi); the pending form's
    value arrives from the inner resume."""
    _tag, clauses, ci, fi = rec
    val = inner()
    clause = clauses[ci]
    if fi == -1:  # pending was the clause TEST
        if T.is_false(val):
            rest = list(clauses[ci + 1 :])
            # with no clauses left, `val` IS the last FALSE seen (8.3); with
            # clauses left, f_cond returns the last of THOSE, which is later
            return f_cond(interp, rest) if rest else val
        result = val
        for b in clause.items[1:]:
            result = _ev.evaluate(interp, b)
        return result
    result = val
    for b in clause.items[fi + 1 :]:
        result = _ev.evaluate(interp, b)
    return result


@fsubr("AND")
def f_and(interp, forms):
    rec = None
    if interp.__dict__.get("_resumable"):
        from .. import resume as _R

        rec = _R.push(interp, ["andor", list(forms), 0, True])
    try:
        result = T.Atom("T")
        for _i, f in enumerate(forms):
            if rec is not None:
                rec[2] = _i
            result = _ev.evaluate(interp, f)
            if T.is_false(result):
                return result
        return result
    finally:
        if rec is not None:
            _R.pop(interp, rec)


@fsubr("OR")
def f_or(interp, forms):
    rec = None
    if interp.__dict__.get("_resumable"):
        from .. import resume as _R

        rec = _R.push(interp, ["andor", list(forms), 0, False])
    try:
        result = T.False_()
        for _i, f in enumerate(forms):
            if rec is not None:
                rec[2] = _i
            result = _ev.evaluate(interp, f)
            if not T.is_false(result):
                return result
        return result  # 8.2.3: the LAST FALSE seen (the 55)
    finally:
        if rec is not None:
            _R.pop(interp, rec)


def _check_redefine(interp, name):
    """MDL 5.4: if EVAL of DEFINE's first arg already has a GVAL, DEFINE errors --
    unless the LVAL of REDEFINE is non-FALSE (the switch, initially <UNASSIGN
    REDEFINE>).  This guards against accidentally clobbering SUBRs/FSUBRs or an
    existing definition.  System loaders bind .REDEFINE (env.redefine_allowed)
    exactly as the original MDL environment did when reloading source files."""
    if interp.gassigned(name.name, name.oblist):
        redef = interp.lval("REDEFINE") if interp.assigned("REDEFINE") else None
        if redef is None or T.is_false(redef):
            raise MDLError("ALREADY-DEFINED-ERRET-NON-FALSE-TO-REDEFINE", name)


def _define_name(interp, name, who="DEFINE"):
    """DEFINE/DEFMAC's name argument.  Normally an ATOM, unevaluated -- but the
    era library writes <DEFINE <ENTRY COMPILE> (...) ...> (14 files in the MIT
    corpus, CDRIVE's COMPILE among them): ENTRY returns the ATOM it declared, so
    a FORM here is EVALUATED and must yield the ATOM to define."""
    if isinstance(name, T.Atom):
        return name

    val = _ev.evaluate(interp, name)
    if not isinstance(val, T.Atom):
        # MDL 55: <DEFINE 1 () 1> is `NON-ATOMIC-ARGUMENT DEFINE`.  The prose
        # here read as ARG-WRONG-TYPE through builtins2's table, which is a
        # different era error -- a name nothing in appendix 4 gives for this.
        e = MDLError("NON-ATOMIC-ARGUMENT", T.Atom(who))
        e._era_args = [T.Atom("NON-ATOMIC-ARGUMENT", "ERRORS"), T.Atom(who)]
        raise e
    return val


def _redefine_gate(interp, name):
    """5.4's ERROR with the era's own arguments (``F ALREADY-DEFINED-ERRET-
    NON-FALSE-TO-REDEFINE``) and its nonstandard continuation: an ERRET of
    a non-FALSE value from the level redefines, FALSE gives up (the 55)."""
    try:
        _check_redefine(interp, name)
        return True
    except MDLError as e:
        e._era_args = [name, T.Atom("ALREADY-DEFINED-ERRET-NON-FALSE-TO-REDEFINE", "ERRORS")]
        fr = interp._frames[-1] if getattr(interp, "_frames", None) else None
        v = _ev._signal(interp, e, fr)  # the level's ERRET value (or raise)
        return not T.is_false(v)


@fsubr("DEFINE")
def f_define(interp, forms):
    name = _define_name(interp, forms[0])
    if not _redefine_gate(interp, name):
        return T.False_()
    fn = _make_function(forms[1:])
    fn._defname = name  # the ATOM applied — reported by FUNCT (ch16)
    if interp.__dict__.get("_sys_load"):
        fn._sysfn = True  # stands for compiled era code (pkgsys)
    interp.setg(name.name, fn, name.oblist)
    _maybe_pycompile(interp, name, fn)
    return name


def _maybe_pycompile(interp, name, fn):
    """PYMDL_PYCOMPILE_ALL=1: compile every DEFINEd FUNCTION as it appears.

    A TEST harness, not a production default.  Coverage probes measure how much
    the native compiler ACCEPTS; this makes an existing test suite RUN what it
    accepted, turning any corpus the suite already exercises into a correctness
    bar.  A refusal leaves the FUNCTION interpreted, which is the normal
    contract (ch5.1.1)."""
    import os

    if not os.environ.get("PYMDL_PYCOMPILE_ALL"):
        return
    if getattr(interp, "_no_pycompile_hook", False):
        # the COMPILER's own working interpreters -- FILE-COMPILE's scratch
        # load and the era-compiler session -- opt out.  Hooking them compiles
        # a DEFINE before the compiler under test ever sees it, so both
        # drivers received RSUBRs and refused every function "not a FUNCTION".
        # The harness exists to test compiled code in the OUTER world; inside
        # the compiler's staging areas it measures nothing, the same
        # self-referential trap that exempts test_pycomp_coverage.
        return
    only = os.environ.get("PYMDL_PYCOMPILE_ONLY")
    if only is not None and name.name not in only.split(","):
        return  # subset mode, for bisecting
    from .. import pycomp

    try:
        rs = pycomp.compile_function(interp, fn, name.name)
    except pycomp.Unsupported as e:
        pycomp.record(interp, name.name, False, e)  # 5.1.1's RECORD
        return
    except Exception as e:
        pycomp.record(interp, name.name, False, "%s: %s" % (type(e).__name__, e))
        return  # never let the harness break a load
    pycomp.record(interp, name.name, True)
    if getattr(fn, "_sysfn", False):
        rs._sysfn = True  # carry pkgsys's "compiled era code"
    interp.setg(name.name, rs, name.oblist)
    log = os.environ.get("PYMDL_PYCOMPILE_LOG")
    if log:
        with open(log, "a") as fh:  # what a run actually compiled
            fh.write(name.name + "\n")


@fsubr("DEFMAC")
def f_defmac(interp, forms):
    name = _define_name(interp, forms[0], "DEFMAC")
    if not _redefine_gate(interp, name):
        return T.False_()
    fn = _make_function(forms[1:])
    fn._defname = name
    # 17.2: a MACRO is PRIMTYPE LIST holding ONE applicable -- the 55 prints
    # <DEFMAC MZ () ...> as #MACRO (#FUNCTION (() ...)), <LENGTH ,MZ> = 1
    mac = T.List([fn])
    mac.type_name = "MACRO"
    mac._defname = name
    interp.setg(name.name, mac, name.oblist)
    return name


@fsubr("FUNCTION")
def f_function(interp, forms):
    return _make_function(forms)


@subr("CLOSURE")
def s_closure(interp, args):
    """<CLOSURE function atom...> — a CLOSURE that captures each ATOM's current
    VALUE; applying it rebinds those ATOMs to the captured values, then applies
    function ("poor man's funarg", ch9.11)."""
    fn = args[0] if args else T.False_()
    captures = []
    for a in args[1:]:
        if not isinstance(a, T.Atom):
            continue
        if interp.assigned(a):
            captures.append((_lkey(a), interp.lval(a)))
        elif interp.gassigned(a.name, a.oblist):
            # applying a CLOSURE rebinds this as a LOCAL, so it is recorded
            # under the key the body will read, not the bare pname
            captures.append((_lkey(a), interp.gval(a.name, a.oblist)))
        else:
            # the era builds the pair list with MCALL 1,VALUE per atom at
            # CONSTRUCTION (eval.mcr111:4067 CLOLP) -- an unbound atom
            # refuses right there, VALUE as the complainer (MDL 55 oracle,
            # 2026-08-12); deferring the read silently masked it
            raise MDLError("UNBOUND-VARIABLE " + a.name)
    return T.Closure(fn, captures)


def _make_function(parts):
    """Build a FUNCTION from (optional activation-name ATOM) (arglist) body...
    MDL allows <DEFINE NAME ACT (ARGS) BODY> / <FUNCTION ACT (ARGS) BODY>."""
    parts = list(parts)
    actname = None
    actatom = None
    if parts and isinstance(parts[0], T.Atom):
        actatom = parts[0]
        actname = parts[0].name
        # KEEP IT IN THE STRUCTURE.  MDL 55 stores the activation as the
        # FUNCTION's FIRST ELEMENT -- <LENGTH ,AR10> is 3 and <PRIN1 ,AR10> is
        # #FUNCTION (ACT (A) <RETURN .A .ACT>) -- and MDL code walks a FUNCTION
        # to find it.  Stripping it here left the era compiler unable to see
        # the activation at all; see types.Function.
    fn = T.Function(parts)
    fn.actname = actname
    fn.actatom = actatom
    return fn


LPROG = _lkey(T.Atom("LPROG ", "INTERRUPTS"))  # the era's LPROG\ !-INTERRUPTS (10.1.2)
# The KEY of the era's LMAP\ !-INTERRUPTS (10.3.3): pname "LMAP " (trailing
# space) on INTERRUPTS.  Same shape as LERR and LPROG -- binding the bare
# pname would put the era's own spelling out of reach under identity keying.
LMAP = _lkey(T.Atom("LMAP ", "INTERRUPTS"))


def _run_prog(interp, forms, loop, bind_lprog=True):
    idx = 0
    actname = None
    actatom = None
    if forms and isinstance(forms[0], T.Atom):
        actatom = forms[0]
        actname = forms[0].name
        idx = 1
    if idx >= len(forms) or not isinstance(forms[idx], T._Seq):
        raise MDLError("PROG/REPEAT needs a binding list")
    bindspec = forms[idx]
    body = forms[idx + 1 :]

    act = Activation(actname)
    act._process = interp.__dict__.get("_current_process")
    # A PROG/REPEAT is an FSUBR application, and its control-stack frame is
    # the one eval.apply pushed for it (``PROG [(() ...)]`` on the era, ARGS
    # the raw form list); env.bind() tags these bindings with that frame.
    # The activation itself is the RETURN/AGAIN/GO target: it stands for
    # that frame (hidden, linked below to it), like a FUNCTION's does.
    act.funct = T.Atom("REPEAT" if loop else "PROG")
    act.hidden = True
    _fl = interp.__dict__.setdefault("_frames", [])
    act._below = _fl[-1] if _fl else _ev.process_bottom(interp)
    bound = []
    pushed_decl = False
    _tsp = interp.__dict__.setdefault("_tuple_sp", 0)  # frame's TP mark (9.2.1)
    try:
        for b in bindspec.items:
            if isinstance(b, T.Atom):
                # ch10.1: the aux list "looks exactly like that part of a
                # FUNCTION's argument LIST which follows an "AUX", and serves
                # exactly the same purpose", and a bare ATOM there is bound
                # UNASSIGNED -- "explicitly given `no' LVAL" (ch9).  Binding
                # it to #FALSE instead made <ASSIGNED? X> answer T for a
                # variable never SET, which is not a nicety: mapgen.mud:1196
                # guards its <PUT .R ,ACPROT <>> with <AND <ASSIGNED? R>>
                # alone (the <TYPE? .R AC> beside it is a body form, not a
                # condition -- and that IS the era's text, identical in ten
                # archive revisions), so a spurious T sent a #FALSE .R into
                # PUT and compiling strgen's FIND-COMMON died OUT-OF-BOUNDS.
                # The era's binding leaves R unassigned and the clause is
                # simply skipped.  AUX itself was always right here; only
                # PROG/REPEAT/BIND were wrong.
                bound.append((_lkey(b), interp.bind(b, UNASSIGNED)))
            elif isinstance(b, T._Seq) and b.items and isinstance(b.items[0], (T.Atom, T._Seq)):
                # a PROG/REPEAT binding list is an AUX list (ch10), so a
                # top-level <TUPLE ...>/<ITUPLE ...> initialiser builds here
                atom = b.items[0]
                if isinstance(atom, T._Seq):
                    # MIM declares a bound variable in place, `(CODELEN:FIX
                    # <REMOVE-DEADS .CODE>)` -- an ADECL of (ATOM DECL) where
                    # 55/105 has only an ATOM.  55 has no ADECL TYPE, so this
                    # cannot fire there.  death.mud binds eleven that way.
                    if atom.type_name != "ADECL" or not atom.items:
                        raise MDLError("bad PROG binding", b)
                    atom = atom.items[0]
                    if not isinstance(atom, T.Atom):
                        raise MDLError("bad PROG binding", b)
                init = _ev._eval_param_init(interp, b.items[1]) if len(b.items) > 1 else UNASSIGNED
                bound.append((_lkey(atom), interp.bind(atom, init)))
            else:
                raise MDLError("bad PROG binding", b)
        if actname:
            _ak = _lkey(actatom) if actatom is not None else actname
            bound.append((_ak, interp.bind(_ak, _act_atom(act))))
        if bind_lprog:
            # 10.1.2: "the interpreter binds it to the ATOM LPROG\ !-INTERRUPTS
            # ('last PROG')" -- what a bare AGAIN/RETURN targets; BIND does not
            bound.append((LPROG, interp.bind(LPROG, _act_atom(act))))

        prog_decls = {}
        if interp.enforce_decl:  # track this PROG's #DECL, like a FUNCTION's, so
            from ..decl import parse_decl  # mid-body <SET>s are checked and

            for b in body:  # <GET-DECL <LLOC local>> finds it (14.7.3)
                if getattr(b, "type_name", None) == "DECL":
                    prog_decls = parse_decl(b)
                    interp._decl_stack.append(prog_decls)
                    pushed_decl = True
                    break

        act.is_prog = True  # for GO/TAG (ch10.4): the body is searchable
        act.body = body
        interp.activations.append(act)
        _rec = None
        if interp.__dict__.get("_resumable"):
            from .. import resume as _R

            _rec = _R.push(interp, ["prog", list(body), 0, loop, actname, list(bound)])
        try:
            start = 0
            while True:
                try:
                    result = T.False_()
                    i = start
                    start = 0
                    while i < len(body):
                        f = body[i]
                        i += 1
                        if isinstance(f, T.Atom):  # a GO label -- but it
                            result = f  # still EVALUATES (to
                            continue  # itself): <PROG () .. T>
                            # returns T (ch10)
                        if _rec is not None:
                            _rec[2] = i - 1  # the form being evaluated
                        result = _ev.evaluate(interp, f)
                    if loop:
                        continue
                    if pushed_decl:  # (VALUE) decl, 14.7.1
                        from ..decl import check_value

                        check_value(interp, prog_decls, result, "REPEAT" if loop else "PROG")
                    return result
                except GoTransfer as g:
                    if g.activation is act:
                        start = g.index  # resume just after the label
                        continue
                    raise
                except AgainTransfer as ag:
                    if ag.activation is act:
                        continue
                    raise
                except ReturnTransfer as rt:
                    if rt.activation is act:
                        if pushed_decl:  # (VALUE) decl, 14.7.1
                            from ..decl import check_value

                            check_value(interp, prog_decls, rt.value, "REPEAT" if loop else "PROG")
                        return rt.value
                    raise
        finally:
            if _rec is not None:
                _R.pop(interp, _rec)
            act.dead = True  # TAGs into here now illegal
            interp.activations.pop()
    finally:
        interp._tuple_sp = _tsp  # pop this frame's TUPLEs (9.2.1)
        if pushed_decl:
            interp._decl_stack.pop()
        for name, bid in reversed(bound):
            interp.unbind(name, bid)
        act.dead = True


@fsubr("PROG")
def f_prog(interp, forms):
    return _run_prog(interp, forms, loop=False)


@fsubr("BIND")
def f_bind(interp, forms):
    # "identical to PROG except that BIND does not bind that ATOM" (10.1.2):
    # a bare AGAIN/RETURN inside reaches the enclosing PROG (the 55:
    # <PROG () <BIND () <RETURN 5>> 10> is 5)
    return _run_prog(interp, forms, loop=False, bind_lprog=False)


@fsubr("REPEAT")
def f_repeat(interp, forms):
    return _run_prog(interp, forms, loop=True)


def resume_prog(interp, rec, inner):
    """Re-enter a saved PROG/REPEAT at its body index: a fresh activation
    stands in (the name, if any, is retargeted in place), the pending
    form's value arrives from the inner resume, and the construct's own
    GO/AGAIN/RETURN handling runs as normal."""

    _tag, body, cur, loop, actname, bound = rec
    act = Activation(actname)
    act._process = interp.__dict__.get("_current_process")
    act.funct = T.Atom("REPEAT" if loop else "PROG")
    act.hidden = True  # stands for the PROG's frame
    _fl = interp.__dict__.setdefault("_frames", [])
    act._below = _fl[-1] if _fl else _ev.process_bottom(interp)
    act.is_prog = True
    act.body = body
    if actname:
        try:
            interp.set_lval(actname, _act_atom(act))  # retarget the name
        except Exception:
            pass
    if any(nm == LPROG for nm, _b in bound):  # PROG/REPEAT (not BIND)
        try:
            interp.set_lval(LPROG, _act_atom(act))  # retarget LPROG too
        except Exception:
            pass
    interp.activations.append(act)
    try:
        first = True
        start = cur + 1
        while True:
            try:
                result = T.False_()
                if first:
                    result = inner()
                    first = False
                i = start
                start = 0
                while i < len(body):
                    f = body[i]
                    i += 1
                    if isinstance(f, T.Atom):
                        result = f
                        continue
                    result = _ev.evaluate(interp, f)
                if loop:
                    continue
                return result
            except GoTransfer as g:
                if g.activation is act:
                    start = g.index
                    continue
                raise
            except AgainTransfer as ag:
                if ag.activation is act:
                    continue
                raise
            except ReturnTransfer as rt:
                if rt.activation is act:
                    return rt.value
                raise
    finally:
        act.dead = True
        interp.activations.pop()
        for name, bid in reversed(bound):
            try:
                interp.unbind(name, bid)
            except Exception:
                pass


def resume_mapf(interp, rec, inner):
    """Re-enter a saved MAPF/MAPR: the pending element application's value
    arrives from the inner resume, then the walk and the finalizer run as
    in _do_map."""
    _tag, finalize, fn, views, results, by_rest, has_structs = rec
    results = list(results)
    try:
        try:
            results.append(inner())
        except MapRet as mr:
            results.extend(mr.values)
        if has_structs:
            views = [v.view(1) for v in views]
            while True:
                if any(_view_empty(v) for v in views):
                    break
                elems = list(views) if by_rest else [_view_first(v) for v in views]
                try:
                    results.append(_ev.apply_evaluated(interp, fn, elems))
                except MapRet as mr:
                    results.extend(mr.values)
                views = [v.view(1) for v in views]
        else:
            while True:
                try:
                    results.append(_ev.apply_evaluated(interp, fn, []))
                except MapRet as mr:
                    results.extend(mr.values)
                if len(results) > _accum_limit(interp):
                    raise MDLError("PDL-OVERFLOW", T.Fix(len(results)))
    except MapLeave as ml:
        return ml.value
    except MapStop as ms:
        results.extend(ms.values)
    if T.is_applicable(finalize):
        return _ev.apply_evaluated(interp, finalize, results)
    if T.is_false(finalize):
        return results[-1] if results else T.False_()
    raise MDLError("MAPF finalizer must be applicable or FALSE", finalize)


def _register_transparent():
    from .. import resume as _R

    for fn in (f_cond, f_and, f_or, f_prog, f_bind, f_repeat, s_mapf, s_mapr):
        _R.mark_transparent(fn)  # ... and its argcheck wrapper, if any


# (called at end-of-module: MAPF/MAPR are defined below)


# --- assignment SUBRs ------------------------------------------------------


def _atom_arg(o, who, err="NON-ATOMIC-ARGUMENT"):
    """The ATOM a value SUBR names.  MDL 55 (2026-08-16) is not uniform here:
    <SETG 5 1>, <LVAL 5>, <GVAL 5> and <VALUE 5> are NON-ATOMIC-ARGUMENT, but
    <SET 5 1> is FIRST-ARG-WRONG-TYPE SET."""
    if isinstance(o, T._Seq) and o.type_name == "ADECL" and o.items:
        # MIM attaches a DECL to the ATOM in place -- <SET HASH:FIX ...>,
        # ,ATM:ATOM -- and the ATOM is what these SUBRs are naming.  55/105
        # has no ADECL TYPE, so this cannot fire there.
        o = o.items[0]
    if not isinstance(o, T.Atom):
        e = MDLError(err, T.Atom(who))
        e._era_args = [T.Atom(err, "ERRORS"), T.Atom(who)]
        raise e
    return o


def _env_ok(obj):
    """Is *obj* an ENVIRONMENT, or something that stands for one (9.7.1)?

    NOT the same question as "can _env_ref resolve it": _env_ref answers None
    for a FRAME, which IS a legal environment -- <PROG ((ZJ 1)) <VALUE ZJ
    <FRAME>>> is 1 on the 55.  Conflating the two makes the check reject a
    legal call, which is exactly the over-strictness that dropped the compiler
    bar in round 22."""
    if getattr(obj, "_env_threshold", None) is not None:
        return True
    if getattr(obj, "_frame", None) is not None or getattr(obj, "_activation", None) is not None:
        return True
    return getattr(obj, "type_name", None) in ("ENVIRONMENT", "FRAME", "ACTIVATION", "PROCESS")


def _env_arg(interp, args, i, who):
    """Reject a non-ENVIRONMENT at position *i*, else return.

    9.7.1 gives SET/LVAL/VALUE/UNASSIGN/LLOC an optional ENVIRONMENT, and the
    55 REJECTS anything that is not one rather than ignoring it -- MDL 55
    (2026-08-17), each measured in its own PROG so nothing depends on order:
    <PROG ((ZA 1)) <SET ZA 2 0>> is SECOND-ARG-WRONG-TYPE SET, and LVAL /
    VALUE / UNASSIGN / LLOC answer the same for their own name.  Note SET's
    environment is its THIRD argument and the atom is still SECOND -- the
    banner does not track the position, the same per-SUBR irregularity
    rounds 13-22 found in the wrong-type atoms."""
    if not _env_ok(args[i]):
        e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom(who))
        e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom(who)]
        raise e


def _cur_binding_id(interp, name):
    """The id of NAME's innermost binding, the same identity PUT-DECL keys a
    per-binding DECL by (subrs/oblist._binding_id).  None when the atom has no
    local binding or its cell was never given an id."""
    stk = interp.lvals.get(name) or []
    if not stk:
        return None
    ids = interp.lval_ids.get(name) or []
    idx = len(stk) - 1
    return ids[idx] if 0 <= idx < len(ids) else None


@subr("SET")
def s_set(interp, args):
    a = _atom_arg(args[0], "SET", "FIRST-ARG-WRONG-TYPE")
    val = args[1]
    if len(args) > 2:  # 9.7.1: <SET atom value env>
        _env_arg(interp, args, 2, "SET")
    if interp.enforce_decl:  # DECL-CHECK on: honor the active
        from ..decl import matches  # FUNCTION's #DECL for this local

        # A local's #DECL is the one declared by the function whose body is running
        # now -- the TOP decl frame only.  Do NOT fall through to ancestor frames:
        # a callee that binds its own same-named local must not inherit a caller's
        # decl for it (ch9/14; the decl named the caller's binding, not this one).
        stack = getattr(interp, "_decl_stack", None)
        pat = None
        if stack and a.name in stack[-1]:
            pat = stack[-1][a.name]
        else:
            # 14.7.1: "the DECL of an ATOM is checked each time it is SET".
            # A DECL put on THIS BINDING by PUT-DECL counts, and at top level
            # there is no decl frame to hold it -- GET-DECL already answered
            # from _binding_decls there, but SET did not consult it, so
            # <PUT-DECL <LLOC Y> FIX> then <SET Y "s"> went through (fixed
            # 2026-09-10).  Global PUT-DECLs were already checked by SETG.
            put = getattr(interp, "_binding_decls", None)
            if put:
                bid = _cur_binding_id(interp, a.name)
                if bid is not None and bid in put:
                    pat = put[bid]
        if pat is not None and not matches(interp, val, pat):
            from ..decl import type_mismatch

            raise type_mismatch(a, pat, val, "SET")
    if getattr(interp, "_wmon_lval", False):  # ch21.8.9 WRITE monitor on an LVAL
        from .interrupts import monitor_setlval

        monitor_setlval(interp, _lkey(a), val)
    if len(args) > 2:  # 9.7.1: <SET atom val env>
        t, ow = _ev._env_ref(interp, args[2])
        if t is not None:
            return interp.set_in_env(a, val, t, owner=ow)
    return interp.set_lval(a, val)


@subr("EXPAND")
def s_expand(interp, args):
    """<EXPAND form> — the FIRST of a MACRO's two EVALs (ch17.2.1): if FORM is a
    macro application, return its expansion (the first EVAL, not the second);
    otherwise just evaluate FORM.  Done in a top-level environment so identical
    invocations expand identically."""
    form = args[0] if args else T.False_()
    # A FORM by TYPE, not by Python class: EVAL "dispatches on the TYPE, not
    # the Python class" (see eval._eval_as), and a LIST CHTYPEd to FORM is a
    # form.  MIMC builds one to expand -- PASS1's IFSYS handler ends
    #     <PMACRO <CHTYPE (IFSYS-MIMC !<REST .OBJ>) FORM> .AP>
    # -- and with the class test this fell through to plain EVAL, which ran
    # BOTH of a MACRO's EVALs (17.2.1) and evaluated the expansion instead of
    # returning it.
    if getattr(form, "type_name", None) == "FORM" and getattr(form, "items", None):
        fn = form.items[0]
        if isinstance(fn, T.Atom):
            try:
                fn = interp.gval(fn.name, fn.oblist)
            except Exception:
                fn = None
        if getattr(fn, "type_name", None) == "MACRO":
            # _expand_macro runs the first EVAL in the top-level environment
            # itself (17.2.2) -- top-level SETs stay visible, unlike the
            # older "empty every binding" stand-in
            return _ev._expand_macro(interp, fn, form.items[1:], form)
    return _ev.evaluate(interp, form)


@subr("SETG")
def s_setg(interp, args):
    a = _atom_arg(args[0], "SETG")
    val = args[1]
    # 14.5.1: SETG of a MANIFEST atom errors unless it was globally unassigned, the
    # old value is ==? the new, or .REDEFINE is non-FALSE.
    if (a.name, a.oblist) in getattr(interp, "_manifest", ()):
        from .pred import eq_exact

        redef = interp.lval("REDEFINE") if interp.assigned("REDEFINE") else None
        ok_redef = redef is not None and not T.is_false(redef)
        if not ok_redef and interp.gassigned(a.name, a.oblist):
            if not eq_exact(val, interp.gval(a.name, a.oblist)):
                raise MDLError("ALREADY-MANIFEST", a)
    if interp.enforce_decl:  # DECL-CHECK on: honor the GDECL
        from ..decl import matches

        pat = interp.gdecls.get((a.name, a.oblist))
        if pat is not None and not matches(interp, val, pat):
            from ..decl import type_mismatch

            raise type_mismatch(a, pat, val, "SETG")
    if interp._wmon:  # ch21.8.9 WRITE monitor
        from .interrupts import monitor_setg

        monitor_setg(interp, a.name, a.oblist, val)
    return interp.setg(a.name, val, a.oblist)


@subr("LVAL")
def s_lval(interp, args):
    a = _atom_arg(args[0], "LVAL")
    if getattr(interp, "_rmon_lval", False):  # ch21.8.9 READ monitor on an LVAL
        from .interrupts import monitor_lval

        monitor_lval(interp, _lkey(a))
    if len(args) > 1:  # 9.7.1: <LVAL atom env>
        _env_arg(interp, args, 1, "LVAL")
        t, ow = _ev._env_ref(interp, args[1])
        if t is not None:
            return interp.lval_in_env(a, t, owner=ow)
    return interp.lval(a)


@subr("GVAL")
def s_gval(interp, args):
    a = _atom_arg(args[0], "GVAL")
    if interp._rmon:  # ch21.8.9 READ monitor
        from .interrupts import monitor_gval

        monitor_gval(interp, a.name, a.oblist)
    try:
        return interp.gval(a.name, a.oblist)
    except Unbound:
        # ch4.1.2 dynamic loading: GVAL of an undefined INITIAL-OBLIST atom may be
        # a not-yet-loaded PACKAGE ENTRY -- load it and return the entry's value.
        if a.oblist is None:
            dl = getattr(interp, "_dyn_load", None)
            if dl is not None:
                v = dl(a.name)
                if v is not None:
                    return v
        raise


@subr("VALUE")
def s_value(interp, args):
    a = _atom_arg(args[0], "VALUE")
    if len(args) > 1:
        # <VALUE atom env> TYPE-checks the environment and then IGNORES it:
        # the 55 answers the innermost CURRENT local, not the environment's.
        # Measured 2026-08-17 with three discriminating forms --
        #   <PROG () <SETG ZN1 2> <PROG ((ZN1 1)) <VALUE ZN1 <FRAME>>>>   1
        #   <PROG ((ZN3 1)) <<FUNCTION ("BIND" E)
        #                      <PROG ((ZN3 9)) <VALUE ZN3 .E>>>>>         9
        #   ... and 9 again with a global in play
        # -- where pymdl answered 2, 1 and 2, having honoured the argument.
        # ASSIGNED?/BOUND?/LVAL DO honour theirs (they agree on both sides),
        # so this is VALUE's own rule and not a general one.
        _env_arg(interp, args, 1, "VALUE")
    if interp.assigned(a):
        return interp.lval(a)
    return interp.gval(a.name, a.oblist)


# --- non-local exits -------------------------------------------------------


def _target(interp, args, idx):
    if len(args) > idx and isinstance(args[idx], T.Atom) and hasattr(args[idx], "_activation"):
        return args[idx]._activation
    if (
        len(args) > idx
        and isinstance(args[idx], T.Fix)
        and getattr(args[idx], "type_name", None) in ("ACTIVATION", "FRAME")
    ):
        # a MACHINE activation (MAKACT's time,,TB stand-in): the transfer
        # targets a compiled frame, and the PDP-10 bridge's execute_rsubr
        # claims it by TB range.  Falling through to activations[-1] here
        # sent a compiled <AGAIN .APPLICATION> to the innermost INTERPRETED
        # body instead -- pass1's ATOM-FCN restarted COMPILE-FUNCTION
        # forever (74k identical PASS1 calls, the frozen-compile bug).
        return args[idx]
    # bare: the LVAL of LPROG\ !-INTERRUPTS -- bound by PROG/REPEAT to their
    # ACTIVATION, unbound by every FUNCTION application ("within the
    # current function"), so a RETURN with no PROG in this function is
    # NOT-IN-PROG (the 55: <DEFINE F () <RETURN 3>> <F> errors, and so does
    # the FUNCTION a MAPF applies inside an outer PROG)
    if interp.assigned(LPROG):
        act = getattr(interp.lval(LPROG), "_activation", None)
        if act is not None:
            return act
    raise MDLError("NOT-IN-PROG")


def _other_process(interp, act):
    """The RESUMABLE PROCESS whose stack *act* is on, when that is not the
    running one (20.8's cross-process transfer); else None."""
    owner = getattr(act, "_process", None)
    cur = interp.__dict__.get("_current_process")
    if (
        owner is not None
        and cur is not None
        and owner is not cur
        and getattr(owner, "state", None) == "RESUMABLE"
    ):
        return owner
    return None


@subr("RETURN")
def s_return(interp, args):
    value = args[0] if args else T.Atom("T")
    act = _target(interp, args, 1)
    owner = _other_process(interp, act)
    if owner is not None:
        from .process import transfer_into

        return transfer_into(interp, owner, ReturnTransfer(act, value))
    raise ReturnTransfer(act, value)


@subr("AGAIN")
def s_again(interp, args):
    act = _target(interp, args, 0)
    owner = _other_process(interp, act)
    if owner is not None:
        from .process import transfer_into

        return transfer_into(interp, owner, AgainTransfer(act))
    raise AgainTransfer(act)


def _in_map(interp, who):
    if not interp.assigned(LMAP):
        raise MDLError("NOT-IN-MAP-FUNCTION", T.Atom(who))


@subr("MAPLEAVE")
def s_mapleave(interp, args):
    _in_map(interp, "MAPLEAVE")
    raise MapLeave(args[0] if args else T.Atom("T"))


@subr("MAPSTOP")
def s_mapstop(interp, args):
    _in_map(interp, "MAPSTOP")
    raise MapStop(list(args))


@subr("MAPRET")
def s_mapret(interp, args):
    _in_map(interp, "MAPRET")
    raise MapRet(list(args))


# --- application -----------------------------------------------------------


@subr("EVAL")
def s_eval(interp, args):
    # 9.7: <EVAL obj env> evaluates obj in the given ENVIRONMENT -- LVALs resolve
    # as of env, while bindings made during the eval still shadow.
    #
    # EVAL is the one that does NOT say "too few": the 55 answers
    # WRONG-NUMBER-OF-ARGUMENTS EVAL to a bare <EVAL> (2026-08-16).
    if not args:
        e = MDLError("WRONG-NUMBER-OF-ARGUMENTS", T.Atom("EVAL"))
        e._era_args = [T.Atom("WRONG-NUMBER-OF-ARGUMENTS", "ERRORS"), T.Atom("EVAL")]
        raise e
    if len(args) > 1:
        t, ow = _ev._env_ref(interp, args[1])
        if t is None:
            # 9.7: the second argument IS an ENVIRONMENT (or a FRAME /
            # ACTIVATION / PROCESS standing for one).  The 55 (2026-08-16):
            # <EVAL 1 2> is SECOND-ARG-WRONG-TYPE EVAL, where pymdl ignored it
            e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("EVAL"))
            e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom("EVAL")]
            raise e
        if t is not None:
            interp._env_ctx.append((t, interp._now_seq(), ow))
            try:
                return _ev.evaluate(interp, args[0])
            finally:
                interp._env_ctx.pop()
    return _ev.evaluate(interp, args[0])


@subr("APPLY")
def s_apply(interp, args):
    return _ev.apply_evaluated(interp, args[0], args[1:])


def _elem(struct, i):
    if isinstance(struct, T.String):
        return T.Character(struct.value[i])
    return struct.items[i]


def _slen(struct):
    if isinstance(struct, T.String):
        return len(struct.value)
    items = getattr(struct, "items", None)  # _Seq, OBLIST, ... are mappable
    if items is not None:
        return len(items)
    raise MDLError("ARG-WRONG-TYPE", struct)  # appendix-4 canonical name


def _do_map(interp, args, by_rest):
    if len(args) < 2:
        raise MDLError("MAPF/MAPR needs a finalizer and a function")
    finalize, fn = args[0], args[1]
    structs = args[2:]
    results = []
    _rec = None
    if interp.__dict__.get("_resumable"):
        from .. import resume as _R

        _rec = _R.push(interp, ["mapf", finalize, fn, None, results, by_rest, bool(structs)])
    # 10.3.3: MAPLEAVE "finds the MAPF/R that should return in the current
    # binding of the ATOM LMAP\ !-INTERRUPTS" -- bound to this MAPF's FRAME
    # (the 55: <TYPE .LMAP\ !-INTERRUPTS> inside the mapped function is FRAME)
    _fr = interp.__dict__.get("_frames")
    _lmap_bid = interp.bind(LMAP, _frame_obj(_fr[-1]) if _fr else T.False_())
    try:
        if not structs:
            # function-driven iteration (MAPF): with NO structures, apply the
            # function to no arguments repeatedly; the function bounds the loop
            # itself via MAPSTOP / MAPLEAVE (MAPRET contributes values).
            while True:
                try:
                    results.append(_ev.apply_evaluated(interp, fn, []))
                except MapRet as mr:
                    results.extend(mr.values)
                if len(results) > _accum_limit(interp):  # see f_stackform
                    raise MDLError("PDL-OVERFLOW", T.Fix(len(results)))
        else:
            # era MAPF/MAPR walk POINTERS: apply, then advance each structure
            # by one REST from its CURRENT position (the interpreter RESTed
            # its saved pointers each cycle).  So a function that splices the
            # spine mid-map is honored -- ELMER's PASS-1 flushes glued forms
            # from the group while MAPR walks it -- and a circular LIST maps
            # forever (ch7.8), both exactly as real MDL.
            for s in structs:
                if not (isinstance(s, T.String) or hasattr(s, "view")):
                    # the mapper does not say ARG-WRONG-TYPE: it is stepping a
                    # SEGMENT over the argument, so an unsteppable one is
                    # ILLEGAL-SEGMENT.  MDL 55 (2026-08-16):
                    # <MAPF ,LIST ,LENGTH '(1) 0> is ILLEGAL-SEGMENT MAPF, and
                    # MAPR the same
                    who = "MAPR" if by_rest else "MAPF"
                    e = MDLError("ILLEGAL-SEGMENT", T.Atom(who))
                    e._era_args = [T.Atom("ILLEGAL-SEGMENT", "ERRORS"), T.Atom(who)]
                    raise e
            views = [s.view(0) if hasattr(s, "view") else s for s in structs]
            while True:
                if any(_view_empty(v) for v in views):
                    break
                if _rec is not None:
                    _rec[3] = list(views)  # this cycle's positions
                if by_rest:
                    elems = list(views)
                else:
                    elems = [_view_first(v) for v in views]
                try:
                    results.append(_ev.apply_evaluated(interp, fn, elems))
                except MapRet as mr:  # contribute 0+ values, continue
                    results.extend(mr.values)
                views = [v.view(1) for v in views]
    except MapLeave as ml:
        return ml.value
    except MapStop as ms:
        results.extend(ms.values)  # add, then force the finalizer
    finally:
        interp.unbind(LMAP, _lmap_bid)
        if _rec is not None:
            from .. import resume as _R

            _R.pop(interp, _rec)
    if T.is_applicable(finalize):
        return _ev.apply_evaluated(interp, finalize, results)
    if T.is_false(finalize):
        return results[-1] if results else T.False_()
    raise MDLError("MAPF finalizer must be applicable or FALSE", finalize)


def _rest_view(struct, i):
    return struct.view(i)  # shares storage (MAPR semantics)


def _view_empty(v):
    if isinstance(v, T.String):
        return len(v.value) == 0
    e = getattr(v, "_empty", None)  # cons LIST: O(1), mutation-aware
    if e is not None:
        return e()
    return v.length() == 0


def _view_first(v):
    if isinstance(v, T.String):
        return T.Character(v.value[0])
    return v.nth(1)


# --- GO / TAG (ch10.4) ------------------------------------------------------


def _innermost_prog(interp):
    for a in reversed(getattr(interp, "activations", [])):
        if getattr(a, "is_prog", False):
            return a
    raise MDLError("GO/TAG outside a PROG or REPEAT")


def _label_index(act, name):
    """Body position just after the top-level label ATOM ``name`` (a MEMQ)."""
    body = act.body or []
    for i, f in enumerate(body):
        if isinstance(f, T.Atom) and f.name == name:
            return i + 1
    raise MDLError("GO/TAG: no such label", T.Atom(name))


@subr("GO")
def s_go(interp, args):
    """<GO atom|tag> — resume the enclosing PROG/REPEAT just after the named label
    (ATOM: the immediately surrounding one; TAG: any still-legal one) (ch10.4)."""
    target = args[0]
    if isinstance(target, T.Tag):
        if target.activation.dead:
            raise MDLError("GO to a TAG whose PROG/REPEAT has returned")
        owner = _other_process(interp, target.activation)
        if owner is not None:  # 20.8: restarts that PROCESS
            from .process import transfer_into

            return transfer_into(interp, owner, GoTransfer(target.activation, target.index))
        raise GoTransfer(target.activation, target.index)
    if isinstance(target, T.Atom):
        act = _innermost_prog(interp)
        raise GoTransfer(act, _label_index(act, target.name))
    raise MDLError("GO needs an ATOM or TAG", target)


@subr("TAG")
def s_tag(interp, args):
    """<TAG atom> — a TAG for that label in the immediately surrounding PROG/
    REPEAT, usable with GO from within nested calls (ch10.4)."""
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError("TAG needs an ATOM", a)
    act = _innermost_prog(interp)
    return T.Tag(act, _label_index(act, a.name))


@fsubr("STACKFORM")
def f_stackform(interp, forms):
    """<STACKFORM function arg pred> (archaic, ch10.3.5) -- equivalent to
    <MAPF function <FUNCTION () <COND (pred arg) (T <MAPSTOP>)>>>."""
    function = _ev.evaluate(interp, forms[0])
    arg_form, pred_form = forms[1], forms[2]
    collected = []
    try:
        while not T.is_false(_ev.evaluate(interp, pred_form)):
            collected.append(_ev.evaluate(interp, arg_form))
            # A predicate that never goes FALSE is a bad INPUT, and the era
            # answers a bad input with an ERROR: MDL 55 runs in a fixed core
            # image, so an unbounded accumulation hits its storage ceiling
            # and lands the user at LISTENING-AT-LEVEL 2.  Unbounded here
            # cost 4.8 GB RSS and an OOM kill of the host (MDL 55 oracle,
            # 2026-08-12) -- a looping program should cost an error message,
            # not the session.
            if len(collected) > _accum_limit(interp):
                raise MDLError("PDL-OVERFLOW", T.Fix(len(collected)))
    except MapStop as ms:
        collected.extend(ms.values)
    except MapLeave as ml:
        return ml.value
    return _ev.apply_evaluated(interp, function, collected)


@subr("MAPF")
def s_mapf(interp, args):
    return _do_map(interp, args, by_rest=False)


@subr("MAPR")
def s_mapr(interp, args):
    return _do_map(interp, args, by_rest=True)


def _act_atom(act):
    a = T.Atom("ACTIVATION")
    a._activation = act
    a.type_name = "ACTIVATION"  # its own TYPE (ch9.8), though stored as an ATOM
    return a


# --- frames / stack introspection (ch16) -----------------------------------
# The control stack is interp._frames (eval._push_frame): a visible frame per
# pending EVAL of a structured object, per SUBR/FSUBR application and per
# ERROR/LISTEN level, plus each FUNCTION's Activation marked ``hidden`` (the
# era gives a FUNCTION application no frame of its own; its calling form's
# EVAL frame stands for it).  These expose that stack as MDL FRAME objects.


def _visible(act):
    """The frame a (possibly hidden) Activation stands for."""
    while act is not None and act.hidden:
        act = act._below
    return act


def _frame_obj(act):
    """Wrap an Activation as a FRAME object: an ATOM CHTYPEd to FRAME, named
    after the applied function so it PRINTs as ``#FRAME funcname`` (ch16)."""
    act = _visible(act)
    nm = act.funct.name if isinstance(act.funct, T.Atom) else "FRAME"
    a = T.Atom(nm)
    a._frame = act
    a.chtype("FRAME")
    return a


def _toplevel_frame(interp):
    """The synthetic bottom FRAME: its FUNCT is TOPLEVEL (ch16.3.3)."""
    act = getattr(interp, "_toplevel_act", None)
    if act is None:
        act = Activation()
        act._process = interp.__dict__.get("_current_process")
        act.funct = T.Atom("TOPLEVEL")
        act.args = T.Vector([]).chtype("TUPLE")
        # the stack BOTTOM: built lazily but it precedes every binding, so
        # its ENVIRONMENT threshold must be 0 (ch9.7 resolves by _seq)
        act._seq = 0
        interp._toplevel_act = act
    return act


def _listen_frame(interp):
    """The REP's own LISTEN frame, stacked just above TOPLEVEL.

    The era has one because the REP *is* an application of LISTEN, and manual
    16.3.3 defines the no-argument FRAME against it: "the topmost FRAME used
    in an application of ERROR or LISTEN, which was bound by the interpreter
    to the ATOM LERR" -- interr.mcr370's RETLIS is the mechanism, taking
    LERR's LVAL and walking OTBSAV for a frame whose FSAV is
    LISTEN/ERROR/ERROR%."""
    act = getattr(interp, "_listen_act", None)
    if act is None:
        act = Activation()
        act._process = interp.__dict__.get("_current_process")
        act.funct = T.Atom("LISTEN")
        act.args = T.Vector([]).chtype("TUPLE")
        act._below = _toplevel_frame(interp)  # <FRAME <FRAME>> reaches it
        act._seq = 0  # see _toplevel_frame
        interp._listen_act = act
    return act


def _top_frame(interp):
    """The FRAME the no-argument <FRAME> answers: the topmost ERROR/LISTEN
    level (LERR) -- an active ERROR if there is one, else the REP's LISTEN.

    NOT the innermost application frame: the era's <FRAME> is the REP/error
    level, so <ARGS <FRAME>> is empty even inside a call with arguments and
    <LVAL X <FRAME>> cannot see a local bound above it (MDL 55 oracle,
    2026-08-12; manual 16.3.3 and its own 16.3.4 example, where
    <FUNCT <FRAME>> answers ERROR and the caller of ERROR only appears at
    <FUNCT <FRAME <FRAME>>>)."""
    # era RETLIS (interr.mcr370) reads the LVAL of LERR\ -- era code retargets
    # error handling by SETting it (INQUIRE does: <SET LERR\ !-INTERRUPTS
    # <FRAME <FRAME <FRAME>>>> inside a PROG that rebinds it), so a live
    # binding wins over everything.
    # The era atom is `LERR\ ` ON INTERRUPTS, so its cell keys as
    # "LERR !-INTERRUPTS" (env._lkey) -- probing the bare pnames missed the
    # binding FRAMESP's AUX had just made and every frame walk started at the
    # REP's LISTEN instead.  The bare spellings stay as legacy fallbacks.
    for nm in (_lkey(T.Atom("LERR ", "INTERRUPTS")), "LERR ", "LERR"):
        if interp.assigned(nm):
            v = interp.lval(nm)
            # a FRAME, or an ACTIVATION standing for its construct's frame
            # (INQUIRE's <PROG LERR\ !-INTERRUPTS ...>, DEBUGR's BREAKR
            # "ACT" LERR\ !-INTERRUPTS)
            fr = getattr(v, "_frame", None) or getattr(v, "_activation", None)
            if fr is not None:
                return _visible(fr)
    errs = getattr(interp, "_error_frames", [])
    if errs:
        return errs[-1]
    return _listen_frame(interp)


def _frame_arg(interp, args, idx, who="FRAME"):
    """The (visible) frame named by args[idx] -- a FRAME, an ACTIVATION or an
    ENVIRONMENT (each stands for the frame of the construct that made it), or
    a PROCESS (its topmost frame) -- else the top.  Anything else is the
    era's WTYP1: FIRST-ARG-WRONG-TYPE (main.mcr342 OKFRT)."""
    if len(args) > idx:
        a = args[idx]
        if hasattr(a, "_frame"):
            return _visible(a._frame)
        if hasattr(a, "_activation"):
            return _visible(a._activation)
        if getattr(a, "_env_frame", None) is not None:
            return _visible(a._env_frame)
        if isinstance(a, T.Process):
            for act in reversed(_ev.frames_of(interp, a)):
                if getattr(act, "_process", None) is a and not act.dead and not act.hidden:
                    return act
            return _toplevel_frame(interp)
        raise MDLError("FIRST-ARG-WRONG-TYPE", T.Atom(who))
    return _visible(_top_frame(interp))


@subr("FRAME")
def s_frame(interp, args):
    """<FRAME [frame]> -- given a FRAME, the one stacked BEFORE it (a level
    deeper; past the bottom, the TOPLEVEL frame, is an error: main.mcr342's
    TOPLOSE, witnessed on the 55); with no argument, the topmost ERROR/LISTEN
    frame (LERR) (ch16.3.3).  Given a PROCESS, the topmost frame of THAT
    process's stack (ch20.8)."""
    if args and isinstance(args[0], T.Process):
        return _frame_obj(_frame_arg(interp, args, 0))
    if args:
        act = _frame_arg(interp, args, 0)
        if _ev.is_bottom(act):
            raise MDLError("TOP-LEVEL-FRAME", T.Atom("FRAME"))
        # follow the caller chain set at push (eval._push_frame); this works
        # even after act's own call returned and left the live _frames list.
        below = _visible(getattr(act, "_below", None))
        return _frame_obj(below if below is not None else _toplevel_frame(interp))
    return _frame_obj(_top_frame(interp))


@subr("ARGS")
def s_args(interp, args):
    """<ARGS frame> -- the argument TUPLE of that frame's call (ch16): a
    SUBR's evaluated arguments, an FSUBR's one LIST of raw forms, an EVAL's
    one object.  It is a view of the live argument list, so a PUT into it
    is what <RETRY frame> re-applies."""
    act = _frame_arg(interp, args, 0, "ARGS")
    return act.args if act.args is not None else T.Vector([]).chtype("TUPLE")


@subr("FUNCT")
def s_funct(interp, args):
    """<FUNCT frame> -- the ATOM whose value was applied in that frame (ch16)."""
    act = _frame_arg(interp, args, 0, "FUNCT")
    return act.funct if isinstance(act.funct, T.Atom) else T.False_()


_register_transparent()
