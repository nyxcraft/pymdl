"""Errors, the listener, and the ch16 control transfers.

ERROR/ERRET/RETRY/UNWIND/LISTEN/REP and OVERFLOW, with the machinery they
need: the error-level stack, the LISTENING-AT-LEVEL banner, frame resolution,
and the ch21.8.11 "ERROR" interrupt an error is offered to before it becomes
a listener.

Split out of `builtins2` (1589 lines, and a name that said nothing about what
was in it).  This group closes over 15 functions and one constant with a
single edge back -- `_fire_error_interrupt`, which builtins2's own error path
still calls -- so it comes out as a unit rather than by taste.
"""

from __future__ import annotations

from .. import eval as _ev
from .. import types as T
from ..env import MDLError
from ..printer import princ, unparse
from .registry import fsubr, subr


def _error_frames(interp):
    return interp.__dict__.setdefault("_error_frames", [])


def _resolve_frame(interp, obj):
    """An ERRET/RETRY frame argument -> the Activation it denotes (or None).
    Accepts a FRAME object (from FRAME/FUNCT/ARGS), an ACTIVATION, an
    ENVIRONMENT (the frame it was made at) or a PROCESS (its topmost frame)
    -- main.mcr342's OKFRT/CHPROC."""
    act = getattr(obj, "_frame", None) or getattr(obj, "_activation", None)
    if act is not None:
        return act
    if getattr(obj, "_env_frame", None) is not None:
        return obj._env_frame
    if isinstance(obj, T.Process):
        for act in reversed(_ev.frames_of(interp, obj)):
            if getattr(act, "_process", None) is obj and not act.dead and not act.hidden:
                return act
    return None


def _push_history(interp, name, item):
    """16.1: keep *item* most-recent-first in the LIST that is .name's LVAL, if it
    has one -- an in-place, fixed-length ring (its length, set by the user, is how
    much to keep).  Done before PRINT so ^S cannot defeat it."""
    if not interp.assigned(name):
        return
    lst = interp.lval(name)
    if getattr(lst, "type_name", None) != "LIST" or lst.length() == 0:
        return
    for k in range(lst.length(), 1, -1):  # shift down; oldest falls off
        lst.set(k, lst.nth(k - 1))
    lst.set(1, item)


def _listen_loop(interp, frame, unattended=None):
    """The READ-EVAL-PRINT body of one LISTEN/ERROR level: read forms from the
    current input, EVAL and PRINT each, until input is exhausted (return the last
    value) -- ERRET/RETRY unwind out via their transfer exceptions.

    16.1 niceties: keep recent inputs/outputs in .L-INS/.L-OUTS (when bound to
    LISTs) and always SET LAST-OUT to the last value EVAL returned."""
    from ..reader import Reader

    result = T.False_()
    while True:
        try:
            interp._reading_level = True  # console: ESC-activated forms
            try:
                line = interp._read_line()
            finally:
                interp._reading_level = False
        except SystemExit:
            # end of input: leave this level.  A level an INTERNAL error
            # opened, left unattended (no one typed an ERRET), re-raises
            # that error instead of quietly returning FALSE into the erring
            # call -- the batch behaviour a script without a listener gets.
            if unattended is not None:
                raise unattended
            return result
        r = Reader(line, interp)
        while not r.at_end():
            val = r.read()
            _push_history(interp, "L-INS", val)  # inputs (what READ returned)
            try:
                result = _ev.evaluate(interp, val)
            except MDLError as e:
                if getattr(e, "message", None) != "ERRET-TO-TOP-LEVEL":
                    raise
                # A bare <ERRET> stripped past every level to the REP's own
                # LISTEN.  The era's TOPLEVEL then calls LISTEN again, which
                # ANNOUNCES itself -- so the transcript shows the banner and no
                # value.  repl._eval_print has always done this for the level-1
                # driver; a nested level unwinding here reached the REP body
                # instead, and printed nothing at all.
                interp.out.write("LISTENING-AT-LEVEL 1 PROCESS 1\n")
                continue
            interp.set_lval("LAST-OUT", result)  # 16.1: always SET
            _push_history(interp, "L-OUTS", result)  # outputs (what EVAL returned)
            from .io import _render  # PRIN1 through PRINTTYPE

            interp.out.write(_render(interp, unparse, result) + "\n")


@subr("REP")
def s_rep(interp, args):
    """<REP> -- the READ-EVAL-PRINT loop of the current LISTEN level (16.1).
    LISTEN runs the loop via <APPLY <VALUE REP>>, so binding REP replaces it."""
    errs = _error_frames(interp)
    return _listen_loop(interp, errs[-1] if errs else None)


def _level_banner(interp, args, is_error):
    """The era's LISTEN/ERROR entry printing (main.mcr342 ER1..LEVPRT,
    witnessed on the 55): ``*ERROR*`` (ERROR only), then EACH argument on
    its own line -- an ATOM on the ERRORS OBLIST PRINCed (no trailer),
    anything else PRIN1ed -- then ``LISTENING-AT-LEVEL n PROCESS p``, with
    `` INT-LEVEL i`` appended while the interrupt level is non-zero."""
    from .io import _render
    from .oblist import get_oblist

    errs_ob = get_oblist(interp, "ERRORS")
    out = interp.out
    if is_error:
        out.write("\n*ERROR*\n")
    for a in args:
        if isinstance(a, T.Atom) and a.oblist == "ERRORS" and errs_ob.table.get(a.name) is a:
            out.write(princ(a) + "\n")
        else:
            # PRIN1 through the PATH-AWARE printer: an irritant ATOM gets the
            # 15.4 minimal trailer under the path in force at banner time --
            # the era prints ZZ!-TESTOB for the in-BLOCK unbound read
            # (measured 2026-08-31), while bare unparse, knowing no path,
            # falls back to the registry key and spelled ZZ!-TESTOB!-TESTOB.
            out.write(_render(interp, unparse, a) + "\n")


def _rebind_for_level(interp):
    """What ER1 binds before a level's REP loop: INCHAN/OUTCHAN back to the
    terminal channels when the LVALs are elsewhere (an error inside an
    FLOAD reads from you, not the file), and READ-TABLE to its GVAL if
    that is a VECTOR, else unbound (17.1: "ERROR and LISTEN rebind
    READ-TABLE to the GVAL ... else UNASSIGN it").  Returns the binding
    ids to undo."""
    from ..env import UNASSIGNED

    bound = []
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            tty = interp.gval(nm)
        except Exception:
            continue
        cur = interp.lval(nm) if interp.assigned(nm) else None
        if cur is not tty:
            bound.append((nm, interp.bind(nm, tty)))
    rt = None
    try:
        rt = interp.gval("READ-TABLE")
    except Exception:
        rt = None
    if getattr(rt, "type_name", None) == "VECTOR":
        bound.append(("READ-TABLE", interp.bind("READ-TABLE", rt)))
    elif interp.assigned("READ-TABLE"):
        bound.append(("READ-TABLE", interp.bind("READ-TABLE", UNASSIGNED)))
    return bound


def _error_level(interp, args, is_error, unattended=None):
    """Enter a LISTEN level: a new FRAME on the control stack (FUNCT ERROR or
    LISTEN, ARGS the call's TUPLE), bound to LERR, running its REPL loop.  An
    <ERRET v> targeting this level returns v as the level's value; <RETRY> re-runs
    the loop.  ERROR (16.2) first PRINTs ``*ERROR*``; both PRINT their arguments.
    ``unattended`` is the internal error that opened the level, re-raised if
    the input runs out before anyone answers it."""
    from ..env import Activation, ErretTransfer, RetryTransfer
    from .control import _frame_obj

    stack = interp.__dict__.setdefault("_frames", [])
    errs = _error_frames(interp)
    # Levels are counted PER PROCESS, and the banner names the process (MDL
    # 55, 2026-08-31: an error inside a fresh process banners
    # LISTENING-AT-LEVEL 1 PROCESS 2 -- level ONE, because only MAIN has the
    # base REPL under it).  A global len(errs)+2 said L2.P1 for that.
    proc = interp.__dict__.get("_current_process")
    main = interp.__dict__.get("_main_process")
    is_main = proc is None or proc is main
    level = sum(1 for e2 in errs if getattr(e2, "_process", None) is proc) + (2 if is_main else 1)
    pnum = getattr(proc, "id", None) or 1
    own = False
    if stack and stack[-1]._argvals is args and not stack[-1].hidden:
        # called AS the SUBR ERROR/LISTEN: the level's frame IS the SUBR's
        # own application frame (era: one ``ERROR [FOO]`` above ``EVAL
        # [<ERROR FOO>]``), not a second one stacked on it
        act = stack[-1]
        own = True
    else:
        # an internal error, or ^G: a new ERROR frame above the frame that
        # detected it
        act = Activation()
        act.funct = T.Atom("ERROR" if is_error else "LISTEN")
        act.args = T.Vector(list(args)).chtype("TUPLE")
        act._below = stack[-1] if stack else None
        act._process = interp.__dict__.get("_current_process")
        stack.append(act)
    errs.append(act)
    rebound = _rebind_for_level(interp)

    def _announce():
        _level_banner(interp, args, is_error)
        b = "LISTENING-AT-LEVEL %d PROCESS %d" % (level, pnum)
        il = getattr(interp, "_int_level", 0)
        if il:
            b += " INT-LEVEL %d" % il
        interp.out.write(b + "\n")

    _announce()
    # ch16.3.3: the level's FRAME is bound to LERR!-INTERRUPTS ("last error").
    from .oblist import get_oblist

    iob = get_oblist(interp, "INTERRUPTS")
    # The atom's name ends in a SPACE: the manual writes it `LERR\ !-INTERRUPTS`
    # (16.3.3, and the default argument of both ERRET and FRAME in appendix 2),
    # and MDL 55 confirms it -- <TYPE .LERR\ !-INTERRUPTS> answers FRAME while
    # <TYPE .LERR> and <TYPE .LERR\ > are both UNBOUND-VARIABLE.  Binding plain
    # "LERR" got that exactly backwards: era code written to the manual could
    # not reach its own error frame.  RESIDUAL: pymdl's LVALs are keyed by NAME,
    # so `.LERR\ ` (the same name on the default oblist) still resolves here
    # where the era, keying by atom IDENTITY, leaves it unbound.
    _lerr = iob.table.setdefault("LERR ", T.Atom("LERR ", "INTERRUPTS"))
    interp.bind(_lerr, _frame_obj(act))
    try:
        while True:
            try:
                # 16.1: <APPLY <VALUE REP>> when a REP binding is applicable
                # (a user override); otherwise run the built-in REP loop.
                rep = None
                if interp.assigned("REP"):
                    rep = interp.lval("REP")
                else:
                    try:
                        rep = interp.gval("REP")
                    except Exception:
                        rep = None
                if (
                    rep is not None
                    and T.is_applicable(rep)
                    and not (isinstance(rep, T.Subr) and rep.fn is s_rep)
                ):
                    return _ev.apply_evaluated(interp, rep, [])
                return _listen_loop(interp, act, unattended)
            except RetryTransfer as rt:
                if rt.target is act:
                    # ch16.5's "re-run the frame" RE-SIGNALS, it does not
                    # re-evaluate the computation that erred: MDL 55
                    # (2026-08-31) prints the full *ERROR* banner again at the
                    # SAME level, and a <PRINC> marker inside the erring PROG
                    # does NOT reprint.  A retried LISTEN re-announces its
                    # LISTENING line the same way.
                    _announce()
                    continue  # re-run this level's loop
                raise
            except ErretTransfer as e:
                if e.target is act:
                    return e.value
                raise
    finally:
        interp.unbind(T.Atom("LERR ", "INTERRUPTS"))
        for nm, bid in reversed(rebound):
            interp.unbind(nm, bid)
        if errs and errs[-1] is act:
            errs.pop()
        else:
            try:
                errs.remove(act)
            except ValueError:
                pass
        if not own:  # (the SUBR frame's owner pops it)
            if stack and stack[-1] is act:
                stack.pop()
            else:
                try:
                    stack.remove(act)
                except ValueError:
                    pass
            act.dead = True


@subr("LISTEN")
def s_listen(interp, args):
    """<LISTEN ...> -- enter a new READ-EVAL-PRINT level (ch16.1); returns the
    value an <ERRET> hands it, or its last result when input ends."""
    return _error_level(interp, args, is_error=False)


_NO_HANDLE = object()


def _fire_error_interrupt(interp, args):
    """ch21.8.11: an error first offers itself to the "ERROR" interrupt.  Handlers
    are applied to (FRAME-of-the-error, TUPLE-of-args); one that "takes care of
    it" does <INT-LEVEL 0> then <ERRET value frame> to return from the error.
    Returns the handled value, or _NO_HANDLE to fall into the normal ERROR.  Not
    fired if INT-LEVEL is already >= the interrupt's priority (cannot be queued)."""
    from .interrupts import _find_ih, _handlers, _is

    ih = _find_ih(interp, T.String("ERROR"))
    if not _is(ih, "IHEADER") or ih.nth(2).value != 0:
        return _NO_HANDLE
    if ih.nth(4).value <= getattr(interp, "_int_level", 0):
        return _NO_HANDLE
    handlers = _handlers(ih)
    if not handlers:
        return _NO_HANDLE
    from ..env import Activation, ErretTransfer, ReturnTransfer
    from .control import _frame_obj

    act = Activation()
    act.funct = T.Atom("ERROR")
    act.args = T.Vector(list(args)).chtype("TUPLE")
    stack = interp.__dict__.setdefault("_frames", [])
    act._below = stack[-1] if stack else None  # the frame that errored
    act._process = interp.__dict__.get("_current_process")
    stack.append(act)
    # NOT an error LEVEL: 21.8.11 offers the error to the handler BEFORE it
    # becomes a listener, so `.LERR\ !-INTERRUPTS` while a handler runs is
    # still the REP's own LISTEN -- MDL 55 (2026-08-31) answers
    # <FUNCT .LERR\ !-INTERRUPTS> with LISTEN inside a handler.  Pushing this
    # frame on the error-level stack made .LERR point at the handler, so a
    # bare <ERRET v> "took care of" the error and resumed the computation
    # with v, where the era strips to the REP's LISTEN and re-announces
    # level 1 (the value is the LISTEN's, and is swallowed).  A handler that
    # really means to recover names the error's FRAME -- its own first
    # argument -- and <ERRET 99 <1 .A>> does resume, answering 99.
    frame = _frame_obj(act)
    # a handler runs AT the interrupt's level (ch21.6): its own errors can't
    # re-fire the "ERROR" interrupt (the priority check above blocks them)
    prior_level = getattr(interp, "_int_level", 0)
    interp._int_level = ih.nth(4).value
    try:
        for h in handlers:
            # ch21.8.11: applied to the error's FRAME and the ERROR's own
            # arguments SPREAD -- a handler's ("TUPLE" JUNK) collects them,
            # so <1 .JUNK> is the error-naming atom
            r = _ev.apply_evaluated(interp, h.nth(3), [frame] + list(args))
            if getattr(r, "type_name", None) == "DISMISS":
                break
        return _NO_HANDLE  # no handler took care of it
    except (ErretTransfer, ReturnTransfer) as e:
        # ErretTransfer names its target `target`; the _Transfer family
        # (ReturnTransfer) names it `activation`
        if (getattr(e, "target", None) or getattr(e, "activation", None)) is act:
            # handled: the handler named the error's own FRAME and returned a
            # value through it.  BOTH transfer flavours arrive here now that
            # this frame is not on the error-level stack -- <ERRET v .FRM>
            # still makes an ErretTransfer, while <DISMISS v .FRM 0> asks
            # whether the target is a live error level and, finding it is not,
            # makes a ReturnTransfer.  Either way the meaning is the era's:
            # return v from the error (21.8.11 / 21.7.3).
            return e.value
        raise
    finally:
        interp._int_level = prior_level
        if stack and stack[-1] is act:
            stack.pop()
        act.dead = True


@subr("ERROR")
def s_error(interp, args):
    """<ERROR ...> -- signal an error.  It first fires the "ERROR" interrupt
    (ch21.8.11); a handler may <INT-LEVEL 0> + <ERRET> to recover, whose value is
    returned.  Otherwise, with ``interp.interactive_errors`` it PRINTs ``*ERROR*``
    and enters a resumable LISTEN level (ch16.2); else (batch/default) it raises
    an MDLError."""
    handled = _fire_error_interrupt(interp, args)
    if handled is not _NO_HANDLE:
        return handled
    if getattr(interp, "interactive_errors", False):
        return _error_level(interp, args, is_error=True)
    msg = " ".join(princ(a) if isinstance(a, T.String) else unparse(a) for a in args)
    e = MDLError(msg or "ERROR", *args)
    e._offered = True  # the interrupt already saw this error
    raise e


@subr("OVERFLOW")
def s_overflow(interp, args):
    """<OVERFLOW false-or-any> — enable/disable arithmetic over/underflow errors;
    returns the previous state (with no argument, the current state).  Initial
    state is enabled (ch16.9).

    DOCUMENTED EXCEPTION: pymdl's FIX arithmetic is exact 36-bit two's-complement
    WRAPPING (the flag words the game builds rely on bits up through the sign
    bit), so +/-/*//  never actually signal overflow.  This toggle tracks state
    faithfully but has no enforcement effect."""
    prev = getattr(interp, "_overflow", True)
    if args:
        interp._overflow = not T.is_false(args[0])
    return T.Atom("T") if prev else T.False_()


@subr("ERRET")
def s_erret(interp, args):
    """<ERRET value [frame]> -- strip the control stack to ``frame`` (default: the
    innermost ERROR/LISTEN level) and make it return ``value`` (ch16.4).  An
    explicit FRAME wrapping an ACTIVATION returns from that activation instead.
    With no arguments, drop to the lowest level."""
    from ..env import ErretTransfer, ReturnTransfer

    value = args[0] if args else T.False_()
    errs = _error_frames(interp)
    if len(args) > 1:  # explicit target frame
        tgt = args[1]
        act = _resolve_frame(interp, tgt)
        if act is not None:
            # ch20.8: ERRET to a FRAME of ANOTHER (suspended) PROCESS transfers
            # control into that process, delivering value at its wake-up point --
            # how DEBUGR's MAIN-LOOP resumes the stepped process via its TLF.
            owner = getattr(act, "_process", None)
            cur = interp.__dict__.get("_current_process")
            if (
                owner is not None
                and cur is not None
                and owner is not cur
                and owner.state == "RESUMABLE"
            ):
                from .. import eval as _ev2
                from .process import _switch, transfer_into

                top = None
                for f in reversed(_ev2.frames_of(interp, owner)):
                    if not f.dead and not f.hidden:
                        top = f
                        break
                if (
                    top is act
                    or top is None
                    or (
                        act.funct is _ev2._EVAL_ATOM
                        and getattr(owner, "stepping_by", None) is not None
                    )
                ):
                    # its topmost frame is where it sleeps (the RESUME): the
                    # value arrives as that RESUME's -- how DEBUGR's MAIN-LOOP
                    # resumes the stepped process via its TLF, the EVAL frame
                    # of a 1STEP break (its break IS a RESUME in the era)
                    return _switch(interp, owner, value)
                # deeper: restart the process by making THAT frame return
                # (20.8; the 55: <ERRET 99 .A3> into P3's PROG resumes P3)
                if hasattr(tgt, "_activation") and not hasattr(tgt, "_frame"):
                    return transfer_into(interp, owner, ReturnTransfer(act, value))
                return transfer_into(interp, owner, ErretTransfer(act, value))
            if _ev.is_bottom(act):
                raise MDLError("TOP-LEVEL-FRAME", T.Atom("ERRET"))  # TOPLOS
            if act.dead:  # CHFSWP's validity check
                raise MDLError("FRAME-NO-LONGER-EXISTS", T.Atom("ERRET"))
            # The REP's own LISTEN frame: strip to the REP level (16.4: the
            # stack is stripped to frame, THEN any is returned -- ERRET never
            # returns in place; the LISTEN returns and TOPLEVEL re-enters it).
            if act is getattr(interp, "_listen_act", None):
                raise ErretTransfer(act, value)
            # an ACTIVATION returns from its construct (a non-local RETURN);
            # a FRAME -- an ERROR/LISTEN level, a SUBR/FSUBR application or a
            # pending EVAL -- makes THAT call return value (its owner catches)
            if hasattr(tgt, "_activation") and not hasattr(tgt, "_frame"):
                raise ReturnTransfer(act, value)
            raise ErretTransfer(act, value)
        raise MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("ERRET"))
    if not args:
        # "drop to the lowest level" is RESTAR, not "return FALSE from the
        # outermost error level": MDL 55 at a terminal answers a bare <ERRET>
        # with `LISTENING-AT-LEVEL 1 PROCESS 1` and no value, because the REP's
        # LISTEN returns and TOPLEVEL calls it again (the same re-entry RETRY
        # takes below).  Targeting errs[0] instead made the level RETURN, so
        # #FALSE () was printed where the era re-announces the level -- ten of
        # sixteen probes in tools/mdl55_errhandler.py, all one fact.  Falling
        # through to the _listen_frame target at the bottom of this function
        # is that re-entry; <ERRET value> keeps returning into its level.
        pass
    elif errs:  # default: innermost level
        raise ErretTransfer(errs[-1], value)
    # no error level: the default frame is the REP's LISTEN (16.3.3/16.4) and
    # ERRET STRIPS THE STACK to it before returning -- it never returns in
    # place (manual 16.4: "causes the control stack to be stripped down to
    # the level of frame, and THEN returns any"; MDL 55 unwinds to
    # LISTENING-AT-LEVEL 1).  The transfer is caught at the outermost EVAL
    # and surfaced as an MDL refusal, never a Python traceback.
    from .control import _listen_frame

    raise ErretTransfer(_listen_frame(interp), value)


@subr("RETRY")
def s_retry(interp, args):
    """<RETRY [frame]> -- strip the stack to ``frame`` (default: the innermost
    ERROR/LISTEN level) and re-run it (ch16.5)."""
    from ..env import ErretTransfer, RetryTransfer
    from .control import _top_frame, _visible

    if args:
        if not hasattr(args[0], "_frame"):  # era: TYPE FRAME only
            raise MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("RETRY"))
        ef = args[0]._frame
    else:
        ef = _visible(_top_frame(interp))  # LERR (16.5)
    if ef is getattr(interp, "_listen_act", None) or _ev.is_bottom(ef):
        # RESTAR: re-enter the top level (the REP's LISTEN returns and
        # TOPLEVEL calls it again)
        raise ErretTransfer(getattr(interp, "_listen_act", None) or ef, T.False_())
    if ef.dead:  # CHFSWP's validity check
        raise MDLError("FRAME-NO-LONGER-EXISTS", T.Atom("RETRY"))
    raise RetryTransfer(ef)


@fsubr("UNWIND")
def f_unwind(interp, forms):
    """<UNWIND normal cleanup> -- run cleanup ONLY on a non-local exit below
    this frame (ch16.6); on a normal return of `normal`, the cleanup is skipped."""
    try:
        return _ev.evaluate(interp, forms[0])
    except BaseException:
        if len(forms) > 1:
            _ev.evaluate(interp, forms[1])
        raise
