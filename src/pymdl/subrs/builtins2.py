"""Additional standard MDL builtins needed at run time (Phase 5).

Bit-field ops (BITS/GETBITS/PUTBITS), TUPLE, error/control (ERROR/ERRET/UNWIND),
and a batch of system/IO operations that the game bodies call.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from ..printer import unparse, princ
from .. import eval as _ev
from .registry import subr, fsubr
from .arith import wrap_fix, _MASK36


# --- bit fields ------------------------------------------------------------

def word_val(o):
    """The 36-bit pattern of any PRIMTYPE WORD object (FIX/WORD/BITS/CHARACTER
    -- and SUBR/FSUBR, whose data part is the ADDRESS of their routine).

    CODING's item dispatch relies on the last of those: for an assigned ATOM it
    takes <SET PART ,.TA>, checks <PRIMTYPE .PART> is WORD, and ORs the result
    into the instruction -- so the era assembles <MCALL 3 APPLY> by ORing the
    APPLY routine's address in.  pymdl's SUBRs are Python objects; they carry
    their release-symbol address in ``word`` (see populate_subr_addresses)."""
    if isinstance(o, T.Character):
        return ord(o.ch) & _MASK36
    if isinstance(o, T.Float):                # PRIMTYPE WORD: its bits (18.1)
        w = getattr(o, "_word", None)
        return (w if w is not None else T.float_to_word(o.value)) & _MASK36
    v = getattr(o, "value", None)
    if isinstance(v, int):
        return v & _MASK36
    w = getattr(o, "word", None)
    if isinstance(w, int):
        return w & _MASK36
    raise MDLError("expected a PRIMTYPE WORD", o)


def make_word(v):
    """A fresh object of TYPE WORD holding the low 36 bits of v."""
    return T.Fix(wrap_fix(v & _MASK36)).chtype("WORD")


@subr("BITS")
def s_bits(interp, args):
    """<BITS width right-edge> -> a BITS (ch18.2): a PDP-10 byte pointer, PRIMTYPE
    WORD, with size S=width (bits 6-11) and position P=right-edge (bits 0-5, i.e.
    the high 6 bits in MDL's right-to-left numbering)."""
    if not (isinstance(args[0], T.Fix) and args[0].type_name == "FIX"):
        raise MDLError("FIRST-ARG-WRONG-TYPE", args[0])       # 18.2: FIXes only
    if len(args) > 1 and not (isinstance(args[1], T.Fix)
                              and args[1].type_name == "FIX"):
        raise MDLError("SECOND-ARG-WRONG-TYPE", args[1])
    width = args[0].value
    pos = args[1].value if len(args) > 1 else 0
    bp = ((pos & 0o77) << 30) | ((width & 0o77) << 24)
    return T.Fix(wrap_fix(bp)).chtype("BITS")


def _wp(bitsobj):
    """(width, position) of a BITS byte pointer (or a legacy [width pos] vector)."""
    if isinstance(bitsobj, T._Seq) and bitsobj.length() >= 2:
        return bitsobj.nth(1).value, bitsobj.nth(2).value
    v = getattr(bitsobj, "value", None)
    if isinstance(v, int):
        if getattr(bitsobj, "type_name", None) == "BITS":
            return (v >> 24) & 0o77, (v >> 30) & 0o77
        return v, 0                      # a bare FIX width, position 0
    raise MDLError("expected a BITS object", bitsobj)


@subr("GETBITS")
def s_getbits(interp, args):
    val = word_val(args[0])
    width, pos = _wp(args[1])
    mask = (1 << width) - 1
    return make_word((val >> pos) & mask)


@subr("PUTBITS")
def s_putbits(interp, args):
    val = word_val(args[0])
    width, pos = _wp(args[1])
    new = word_val(args[2]) if len(args) > 2 else 0
    mask = (1 << width) - 1
    val = (val & ~(mask << pos)) | ((new & mask) << pos)
    # 18.1: the result of the manipulation is of the same TYPE as the original
    # (DFL stores <PUTBITS fix ...> where its DECLs require a FIX).
    tn = getattr(args[0], "type_name", "WORD")
    if tn == "FIX":
        return T.Fix(val - (1 << 36) if val & (1 << 35) else val)
    if tn == "CHARACTER":
        return T.Character(chr(val & 0x7f))
    w = make_word(val)
    if tn != "WORD":
        w.type_name = tn                       # fresh object: in-place retype is fine
    return w


# --- TUPLE -----------------------------------------------------------------

@subr("TUPLE")
def s_tuple(interp, args):
    """The era's is a DUMMY: eval.mcr111:1294 "DUMMY TUPLE AND ITUPLE" is
    ENTRY / ERRUUO NOT-IN-AUX-LIST, unconditionally.  The real construction
    happens in the binder (eval._eval_param_init) when the call is the whole
    OPTIONAL/AUX initialiser -- manual 9.2.2, oracle row 2026-08-12."""
    raise MDLError("NOT-IN-ARG-LIST", T.Atom("TUPLE"))


# --- errors / frames / LISTEN levels (ch16) --------------------------------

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
            if getattr(act, "_process", None) is obj and not act.dead \
                    and not act.hidden:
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
    for k in range(lst.length(), 1, -1):           # shift down; oldest falls off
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
            interp._reading_level = True         # console: ESC-activated forms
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
            _push_history(interp, "L-INS", val)    # inputs (what READ returned)
            result = _ev.evaluate(interp, val)
            interp.set_lval("LAST-OUT", result)    # 16.1: always SET
            _push_history(interp, "L-OUTS", result)  # outputs (what EVAL returned)
            from .io import _render                # PRIN1 through PRINTTYPE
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
    from .oblist import get_oblist
    errs_ob = get_oblist(interp, "ERRORS")
    out = interp.out
    if is_error:
        out.write("\n*ERROR*\n")
    for a in args:
        if isinstance(a, T.Atom) and a.oblist == "ERRORS" \
                and errs_ob.table.get(a.name) is a:
            out.write(princ(a) + "\n")
        else:
            out.write(unparse(a) + "\n")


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
    level = len(errs) + 2                           # the base REPL is level 1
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
    _level_banner(interp, args, is_error)
    banner = "LISTENING-AT-LEVEL %d PROCESS 1" % level
    il = getattr(interp, "_int_level", 0)
    if il:
        banner += " INT-LEVEL %d" % il
    interp.out.write(banner + "\n")
    # ch16.3.3: the level's FRAME is bound to LERR!-INTERRUPTS ("last error").
    from .oblist import get_oblist
    iob = get_oblist(interp, "INTERRUPTS")
    iob.table.setdefault("LERR", T.Atom("LERR", "INTERRUPTS"))
    interp.bind("LERR", _frame_obj(act))            # LVALs are name-keyed: .LERR
                                                    # and .LERR!-INTERRUPTS both hit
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
                if rep is not None and T.is_applicable(rep) \
                        and not (isinstance(rep, T.Subr) and rep.fn is s_rep):
                    return _ev.apply_evaluated(interp, rep, [])
                return _listen_loop(interp, act, unattended)
            except RetryTransfer as rt:
                if rt.target is act:
                    continue                        # re-run this level's loop
                raise
            except ErretTransfer as e:
                if e.target is act:
                    return e.value
                raise
    finally:
        interp.unbind("LERR")
        for nm, bid in reversed(rebound):
            interp.unbind(nm, bid)
        if errs and errs[-1] is act:
            errs.pop()
        else:
            try:
                errs.remove(act)
            except ValueError:
                pass
        if not own:                                 # (the SUBR frame's owner pops it)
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
    from ..env import Activation, ErretTransfer
    from .control import _frame_obj
    act = Activation()
    act.funct = T.Atom("ERROR")
    act.args = T.Vector(list(args)).chtype("TUPLE")
    errs = _error_frames(interp)
    stack = interp.__dict__.setdefault("_frames", [])
    act._below = stack[-1] if stack else None       # the frame that errored
    act._process = interp.__dict__.get("_current_process")
    stack.append(act)
    errs.append(act)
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
        return _NO_HANDLE                           # no handler took care of it
    except ErretTransfer as e:
        if e.target is act:
            return e.value                          # handled: ERRET from the error
        raise
    finally:
        interp._int_level = prior_level
        if errs and errs[-1] is act:
            errs.pop()
        if stack and stack[-1] is act:
            stack.pop()
        act.dead = True


# canonical appendix-4 names for the interpreter's internal (English-message)
# errors -- matched by prefix; messages that already ARE canonical names pass
# through directly (checked against errnames.ERROR_NAMES)
_CANON_PREFIX = (
    ("arithmetic on non-number", "ARG-WRONG-TYPE"),
    ("comparison on non-number", "ARG-WRONG-TYPE"),
    ("division by zero", "OVERFLOW"),
    ("MOD by zero", "OVERFLOW"),
    ("not applicable", "NON-APPLICABLE-TYPE"),
    ("too few arguments", "TOO-FEW-ARGUMENTS-SUPPLIED"),
    ("too many arguments", "TOO-MANY-ARGUMENTS-SUPPLIED"),
    ("index must be a FIX", "ARG-WRONG-TYPE"),
    ("SEGMENT did not evaluate to a structure", "ARG-WRONG-TYPE"),
    ("expected a PRIMTYPE WORD", "ARG-WRONG-TYPE"),
    ("bit operation needs a PRIMTYPE WORD", "ARG-WRONG-TYPE"),
    # appendix 4: the interpreter-shaped internals, by their era atoms
    ("locative points to an unbound", "UNBOUND-VARIABLE"),
    ("LLOC of an unbound", "UNBOUND-VARIABLE"),
    ("locative points to a vanished", "UNASSIGNED-VARIABLE"),
    ("evaluation too deep", "PDL-OVERFLOW-BUFFER-EXHAUSTED"),
    ("evaluation aborted", "PDL-OVERFLOW-BUFFER-EXHAUSTED"),
    ("GO/TAG: no such label", "NON-EXISTENT-TAG"),
    ("GO to a TAG whose", "NON-EXISTENT-TAG"),
    ("GO/TAG outside", "NOT-IN-PROG"),
    ("no activation for RETURN/AGAIN", "NOT-IN-PROG"),
    ("DECL violation", "DECL-VIOLATION"),
    ("CHTYPE: not a type", "BAD-TYPE-NAME"),
    ("TYPEPRIM: unknown type", "TYPE-UNDEFINED"),
    ("INSERT: PNAME already", "ATOM-ALREADY-THERE"),
    ("COND clause", "BAD-CLAUSE"),
    ("PROG/REPEAT needs a binding", "BAD-ARGUMENT-LIST"),
    ("bad PROG binding", "BAD-ARGUMENT-LIST"),
    ("apply: FUNCTION needs", "BAD-ARGUMENT-LIST"),
    ("unsupported FUNCTION parameter", "MEANINGLESS-PARAMETER-DECLARATION"),
    ("MOD needs 2", "WRONG-NUMBER-OF-ARGUMENTS"),
    ("SUBSTITUTE: one TYPE", "SUBSTITUTE-TYPE-FOR-TYPE"),
    ("RESTORE: SAVE file is from a different release", "MUDDLE-VERSIONS-DIFFER"),
    ("PUT into STRING needs", "ARG-WRONG-TYPE"),
    ("STRING needs STRINGs", "ARG-WRONG-TYPE"),
    ("ARITHMETIC-OVERFLOW", "OVERFLOW"),
    ("RESUME: no resumer", "NO-PROCESS-TO-RESUME"),
    ("no frame before TOPLEVEL", "TOP-LEVEL-FRAME"),
    ("LINK: already INSERTed", "ON-AN-OBLIST-ALREADY"),
    ("INSERT: ATOM is already", "ON-AN-OBLIST-ALREADY"),
    ("LINK: no current OBLIST", "BAD-OBLIST-OR-LIST-THEREOF"),
    ("SUBSTITUTE: STRING/BYTES", "CANT-SUBSTITUTE-WITH-STRING-OR-TUPLE-AND-OTHER"),
    ("TYPE-C/TYPE-W: primtype", "BAD-PRIMTYPEC"),
    ("ALREADY-MANIFEST", "ATTEMPT-TO-CHANGE-MANIFEST-VARIABLE"),
    ("expected a BITS object", "ARG-WRONG-TYPE"),
    ("MAPF finalizer must be applicable", "NON-APPLICABLE-TYPE"),
    ("HASHER: argument must be", "ARG-WRONG-TYPE"),
    ("PDP-10 division by zero", "OVERFLOW"),
    ("DB-ACCESS: DATA-BASE has no CHANNEL", "BAD-CHANNEL"),
    ("DB-ACCESS: channel not open", "CHANNEL-CLOSED"),
    ("DB-ACCESS: address past end", "ARGUMENT-OUT-OF-RANGE"),
    ("CILVAL: B is not", "ARG-WRONG-TYPE"),
    ("CIGVAL: B is not", "ARG-WRONG-TYPE"),
    ("PYCODE expression must yield", "ARG-WRONG-TYPE"),
)

# pymdl's OWN error-naming atoms (the superset: this machine's conditions
# get canonical atoms in ERRORS exactly as new era code added its own --
# ch16.6's model.  Names in errnames.PYMDL_ERROR_NAMES).
_PYMDL_CANON = (
    ("1STEP of a DEAD", "DEAD-PROCESS"),
    ("RESUME of a DEAD", "DEAD-PROCESS"),
    ("SUICIDE into a DEAD", "DEAD-PROCESS"),
    ("SUICIDE: MAIN cannot die", "ATTEMPT-TO-SUICIDE-TO-MAIN"),
    ("GLOC: ATOM has no GVAL slot", "NO-GVAL-SLOT"),
    ("HANG: no interrupt source", "WOULD-HANG-FOREVER"),
    ("READ/WRITE interrupt cannot be queued", "INTERRUPT-NOT-QUEUEABLE"),
    ("PURIFY: ", "CANT-PURIFY"),
    ("PYCODE compile error", "PYCODE-COMPILE-ERROR"),
    ("ERROR in compiled code", "ERROR-IN-COMPILED-CODE"),
    ("PDP-10 execution exceeded", "INSTRUCTION-BUDGET-EXCEEDED"),
    ("PDP-10 execution ended abnormally", "ABNORMAL-MACHINE-EXIT"),
    ("PDP-10 opcode", "UNIMPLEMENTED-INSTRUCTION"),
    ("PDP-10 bridge: cannot unmarshal", "UNRENDERABLE-TYPE-CODE"),
    ("PDP-10 bridge: cannot marshal", "UNRENDERABLE-TYPE-CODE"),
    ("MCALL", "UNBRIDGED-INTERPRETER-ENTRY"),
    ("RCALL to unbridged", "UNBRIDGED-INTERPRETER-ENTRY"),
    ("PYCODE is disabled", "PYCODE-DISABLED"),
    ("DATFILE-LOAD: the LIB package", "LIB-NOT-LOADED"),
    ("GRLOAD entry not found", "ENTRY-NOT-FOUND"),
    ("USE-DEFER: entry undefined", "ENTRY-NOT-FOUND"),
    ("datfile entry has no pymac", "NO-PYMAC-IMPLEMENTATION"),
    ("DEMSIG: no daemon", "NO-DAEMON"),
)


def canonical_args(interp, e, frame=None):
    """An internal MDLError as era ERROR arguments: the canonical error-naming
    ATOM (interned in ERRORS) first when the message maps to one, then the
    irritants.  Unbound-variable errors carry the era irritant shape --
    (UNASSIGNED-VARIABLE atom GVAL), (UNBOUND-VARIABLE atom LVAL|VALUE).

    With the FRAME the error was detected at (16.2: a Subroutine "calls
    ERROR with ... an ATOM whose PNAME describes the problem ... [and] the
    ATOM that names the SUBR or FSUBR"), a canonically-named error takes the
    era's two-argument shape -- ``ARG-WRONG-TYPE +``, ``OUT-OF-BOUNDS NTH``,
    ``TOO-FEW-ARGUMENTS-SUPPLIED EVAL`` (all witnessed on the 55) -- with
    pymdl's own irritants kept only for its own (uncanonical) messages, and
    for DECL violations, whose irritants ARE the era's."""
    from ..reader import _intern
    from .oblist import get_oblist
    errs_ob = get_oblist(interp, "ERRORS")
    raw = getattr(e, "_era_args", None)
    if raw is not None:                      # the SUBR spelled its own ERROR call
        return [_intern(errs_ob, a.name) if isinstance(a, T.Atom)
                and a.oblist == "ERRORS" else a for a in raw]
    era = getattr(e, "era", None)
    if era is not None:
        nm, var, obl, mode = era
        return [_intern(errs_ob, nm), T.Atom(var, obl), T.Atom(mode)]
    msg = getattr(e, "message", "") or ""
    from ..errnames import ERROR_NAMES
    name = msg if msg in ERROR_NAMES else next(
        (cn for pfx, cn in _CANON_PREFIX if msg.startswith(pfx)), None)
    if name is None and (" needs" in msg or " need " in msg):
        # the pervasive internal shape "<WHAT> need(s) <a TYPE...>": the
        # era atom is ARG-WRONG-TYPE (appendix 4)
        name = "ARG-WRONG-TYPE"
    if name is None:
        # pymdl-native conditions carry pymdl's own error atoms (16.6:
        # new code adds new names to ERRORS)
        name = next((cn for pfx, cn in _PYMDL_CANON if msg.startswith(pfx)),
                    None)
    irritants = list(getattr(e, "irritants", ()))
    if name is None:
        return [T.String(msg)] + irritants
    first = _intern(errs_ob, name)
    funct = getattr(frame, "funct", None) if frame is not None else None
    if isinstance(funct, T.Atom) and name != "DECL-VIOLATION" \
            and not getattr(e, "_keep_irritants", False):
        return [first, funct]
    return [first] + irritants


def offer_internal_error(interp, e):
    """Appendix 4: offer an interpreter-raised error to the "ERROR" interrupt
    the way an explicit <ERROR ...> is offered -- canonical name first, era
    irritant shapes for variables (what npck's L-HANDLER dynamic loading and
    library tools like LUP-ERROR-HANDLER dispatch on).  Returns the handled
    value or _NO_HANDLE."""
    return _fire_error_interrupt(interp, canonical_args(interp, e))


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
    e._offered = True                # the interrupt already saw this error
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
    if len(args) > 1:                               # explicit target frame
        tgt = args[1]
        act = _resolve_frame(interp, tgt)
        if act is not None:
            # ch20.8: ERRET to a FRAME of ANOTHER (suspended) PROCESS transfers
            # control into that process, delivering value at its wake-up point --
            # how DEBUGR's MAIN-LOOP resumes the stepped process via its TLF.
            owner = getattr(act, "_process", None)
            cur = interp.__dict__.get("_current_process")
            if (owner is not None and cur is not None and owner is not cur
                    and owner.state == "RESUMABLE"):
                from .process import _switch, transfer_into
                from .. import eval as _ev2
                top = None
                for f in reversed(_ev2.frames_of(interp, owner)):
                    if not f.dead and not f.hidden:
                        top = f
                        break
                if top is act or top is None or (
                        act.funct is _ev2._EVAL_ATOM
                        and getattr(owner, "stepping_by", None) is not None):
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
                raise MDLError("TOP-LEVEL-FRAME", T.Atom("ERRET"))   # TOPLOS
            if act.dead:                            # CHFSWP's validity check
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
    if not args:                                    # drop to the bottom level
        if errs:
            raise ErretTransfer(errs[0], value)
    elif errs:                                      # default: innermost level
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
    from ..env import RetryTransfer, ErretTransfer
    from .control import _top_frame, _visible
    if args:
        if not hasattr(args[0], "_frame"):          # era: TYPE FRAME only
            raise MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("RETRY"))
        ef = args[0]._frame
    else:
        ef = _visible(_top_frame(interp))           # LERR (16.5)
    if ef is getattr(interp, "_listen_act", None) or _ev.is_bottom(ef):
        # RESTAR: re-enter the top level (the REP's LISTEN returns and
        # TOPLEVEL calls it again)
        raise ErretTransfer(getattr(interp, "_listen_act", None) or ef,
                            T.False_())
    if ef.dead:                                     # CHFSWP's validity check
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


# --- parsing / printing ----------------------------------------------------

def _lookup_arg(args):
    # <PARSE string radix look-up ...> (15.7.2): the 3rd arg is an OBLIST or a LIST
    # of OBLISTs in which to look up / intern ATOMs, instead of .OBLIST.
    from .oblist import Oblist
    if len(args) > 2:
        a = args[2]
        if isinstance(a, Oblist):
            return a
        if isinstance(a, T.List) and any(isinstance(x, Oblist) for x in a.items):
            return a
    return None


def _parse_table_arg(args):
    # <PARSE string radix look-up parse-table look-ahead> -- the 4th arg is the
    # parse-table VECTOR (ch17.1.3.3); accept any VECTOR among the extra args.
    for a in args[3:4]:
        if isinstance(a, T._Seq):
            return a
    return None


def _parse_text(interp, args):
    """Resolve the source text for PARSE/LPARSE (ch17.1.3.3).  With a leading
    STRING it is parsed and PARSE-STRING is rebound to it for the call; with no
    STRING the local value of PARSE-STRING is used (and re-SET to the REST by the
    caller).  A trailing look-ahead CHARACTER (5th arg) is logically prepended.
    Returns (text, string_form) or (None, ...) if there is nothing to parse."""
    string_form = bool(args) and isinstance(args[0], T.String)
    if string_form:
        text = args[0].value
    else:
        try:
            ps = interp.lval("PARSE-STRING")
        except Exception:
            return None, string_form
        text = ps.value if isinstance(ps, T.String) else princ(ps)
    if len(args) > 4 and isinstance(args[4], T.Character):
        text = args[4].ch + text                  # look-ahead char prepended
    return text, string_form


@subr("PARSE")
def s_parse(interp, args):
    from ..reader import Reader, _SKIP
    text, string_form = _parse_text(interp, args)
    if text is None:
        return T.False_()
    radix = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 10
    lookup = _lookup_arg(args)
    if lookup is not None:
        interp.bind("OBLIST", lookup)             # 15.7.2: intern on this OBLIST path
    if string_form:
        interp.bind("PARSE-STRING", args[0])      # rebound within the call (17.1.3.3)
    try:
        # eval_pct: % / %% evaluate at parse time, in the current dynamic
        # environment (ch17.1.1 / the ch17.2.1 PARSE+% macro idiom).  PARSE
        # consults PARSE-TABLE (or an explicit parse-table arg) for macro-chars.
        # eof_closes: MDL 55's reader closes open structures at end of
        # input (<PARSE "("> is (), oracle-verified); and NOTHING to parse
        # is the era's CAN'T-PARSE error (reader.mcr342:299 NOPRS -- the
        # entry NXTCHes and complains on EOF), not a soft FALSE.
        r = Reader(text, interp, eval_pct=True, table_atom="PARSE-TABLE",
                   read_table=_parse_table_arg(args), radix=radix,
                   eof_closes=True)
        if r.at_end():                            # nothing left to parse
            if not string_form:
                interp.set_lval("PARSE-STRING", T.String(""))
            raise MDLError("CAN'T-PARSE", args[0] if args else None)
        me = r._macro_entry(r.s[r.i]) if interp is not None else None
        from_macro = me is not None and me[0] == "apply"
        try:
            obj = r.read()
        except Exception:
            return T.False_()
        # not building a structure: a SPLICE from a read-macro yields its first
        # element (or nothing, if empty) -- elements after the first are ignored
        if from_macro and getattr(obj, "type_name", None) == "SPLICE":
            obj = obj.items[0] if obj.items else T.False_()
        if not string_form:                       # SET PARSE-STRING to the REST
            interp.set_lval("PARSE-STRING", T.String(text[r.i:]))
        return T.False_() if obj is _SKIP else obj   # bare %%: no object
    finally:
        if string_form:
            interp.unbind("PARSE-STRING")
        if lookup is not None:
            interp.unbind("OBLIST")


@subr("LPARSE")
def s_lparse(interp, args):
    from ..reader import Reader
    text, string_form = _parse_text(interp, args)
    if text is None:
        return T.List([])
    radix = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 10
    lookup = _lookup_arg(args)
    if lookup is not None:
        interp.bind("OBLIST", lookup)             # 15.7.2: intern on this OBLIST path
    if string_form:
        interp.bind("PARSE-STRING", args[0])      # rebound within the call (17.1.3.3)
    try:
        out = Reader(text, interp, eval_pct=True, table_atom="PARSE-TABLE",
                     read_table=_parse_table_arg(args), radix=radix).read_all()
        if not string_form:                       # whole STRING consumed
            interp.set_lval("PARSE-STRING", T.String(""))
        return T.List(out)
    finally:
        if string_form:
            interp.unbind("PARSE-STRING")
        if lookup is not None:
            interp.unbind("OBLIST")


@subr("UNPARSE")
def s_unparse(interp, args):
    # the radix is CHECKED: MDL 55 (2026-08-16) answers SECOND-ARG-WRONG-TYPE
    # UNPARSE to <UNPARSE 1 "A">, where pymdl ignored it and printed anyway
    if len(args) > 1 and not isinstance(args[1], T.Fix):
        e = MDLError("SECOND-ARG-WRONG-TYPE", T.Atom("UNPARSE"))
        e._era_args = [T.Atom("SECOND-ARG-WRONG-TYPE", "ERRORS"), T.Atom("UNPARSE")]
        raise e
    radix = args[1].value if len(args) > 1 else 10
    # UNPARSE is "the STRING PRINT would have produced", so a TYPE's custom
    # PRINTTYPE ``how`` runs here too -- MDL 55 answers "ZAP" for an UNPARSE
    # of a type whose PRINTTYPE PRINCs ZAP (oracle, 2026-08-12).  Arming it is
    # what the PRINT family already does; the INTERNAL unparse path (error
    # text, round-trip) stays structural by leaving _PRINT_INTERP unset.
    from .io import _render
    return T.String(_render(interp, lambda o: unparse(o, radix), args[0]))


@subr("IMAGE")
def s_image(interp, args):
    """<IMAGE fix-or-char [channel]> (11.1.2.4) -- output the character
    without any conversion, on ``channel`` (default .OUTCHAN)."""
    from .io import _emit, _chan_arg
    a = args[0]
    if isinstance(a, T.Fix):
        c = chr(a.value & 0x7f)
    elif isinstance(a, T.Character):
        c = a.ch
    else:
        raise MDLError("FIRST-ARG-WRONG-TYPE", a)
    _emit(interp, c, _chan_arg(args, 1), display=True)   # image: no ^-conversion
    return a


# --- type machinery extras -------------------------------------------------

def _register_how(interp, args, table_name, undo_names, who):
    """The shared body of EVALTYPE/APPLYTYPE/PRINTTYPE (ch6.4.4).  ``how`` is
    a TYPE (an ATOM: "treat type just like the TYPE given as how" -- it must
    be a valid TYPE, BAD-TYPE-NAME, of the same TYPEPRIM, STORAGE-TYPES-
    DIFFER: both witnessed on the 55, 2026-08-15) or an applicable; the
    named SUBR (EVAL / APPLY / PRINT) or the type itself means "no special
    treatment".  With no how: the current registration, else #FALSE."""
    from .type_ops import _typeprim_of
    if not args or not isinstance(args[0], T.Atom):
        raise MDLError("FIRST-ARG-WRONG-TYPE", T.Atom(who))
    tn = args[0].name
    if _typeprim_of(interp, tn) is None:
        raise MDLError("BAD-TYPE-NAME", T.Atom(who))
    table = interp.__dict__.setdefault(table_name, {})
    if len(args) < 2:
        return table.get(tn, T.False_())
    how = args[1]
    if isinstance(how, T.Atom):
        hp = _typeprim_of(interp, how.name)
        if hp is None:
            raise MDLError("BAD-TYPE-NAME", T.Atom(who))
        if hp != _typeprim_of(interp, tn):
            raise MDLError("STORAGE-TYPES-DIFFER", T.Atom(who))
        if how.name == tn:
            table.pop(tn, None)
        else:
            table[tn] = how
    elif isinstance(how, T.Subr) and how.name in undo_names:
        table.pop(tn, None)
    elif T.is_applicable(how):
        table[tn] = how
    else:
        # NOT an error.  The 55 stores whatever it is given and lets the
        # consequences arrive later (2026-08-17): <EVALTYPE LIST 0> answers
        # LIST, and on a fresh type <EVALTYPE ZNQ2 0> then <EVALTYPE ZNQ2>
        # reads back 0 -- after which <EVAL <CHTYPE '(1) ZNQ2>> dies with
        # OUT-OF-BOUNDS NTH, the era using that 0 as a type code.  pymdl
        # raised SECOND-ARG-WRONG-TYPE here, refusing a call the era takes.
        table[tn] = how
    return args[0]


@subr("EVALTYPE")
def s_evaltype(interp, args):
    """<EVALTYPE type [how]> (ch6.4.4): declare how a TYPE is EVALuated -- as
    another TYPE of the same TYPEPRIM (``<EVALTYPE GRITCH LIST>``: element-
    wise, the result keeping TYPE GRITCH; ``<EVALTYPE LIST FORM>``: Lisp), or
    by an applicable given the object.  The SUBR EVAL means "no special
    treatment".  With only ``type``, the current ``how`` or #FALSE."""
    return _register_how(interp, args, "_evaltypes", ("EVAL",), "EVALTYPE")


@subr("APPLYTYPE")
def s_applytype(interp, args):
    """<APPLYTYPE type [how]> (ch6.4.4): declare how a TYPE is applied -- as
    another TYPE (``<APPLYTYPE MYFIX FIX>``: NTH/PUT), or by an applicable
    called with the object then its arguments (TRACE's TFUNCTION -> TRACER).
    The SUBR APPLY means "no special treatment"."""
    return _register_how(interp, args, "_applytypes", ("APPLY",), "APPLYTYPE")


def _is_ref_to(v, old):
    """Is *v* a pointer to *old*'s datum (the miniature-GC's match, ch22.9.1)?
    Structures: same backing store at the same offset, same TYPE (the ==?
    pointer test).  ATOMs are interned-unique per name+oblist, so any atom
    object of the same name/oblist/TYPE is the same MDL atom (pymdl compares
    structurally, as ==? does).  WORD immediates (FIX/FLOAT/CHARACTER) are
    values, not pointers -- never a match, so substituting FIXes repoints
    nothing, exactly as on real MDL."""
    if isinstance(old, (T.Fix, T.Float, T.Character)):
        return False
    if v is old:
        return True
    if isinstance(old, T.Atom):
        return (isinstance(v, T.Atom)
                and not getattr(v, "uninterned", False)
                and not getattr(old, "uninterned", False)
                and v.type_name == old.type_name
                and v.name == old.name and v.oblist == old.oblist)
    if (isinstance(old, (T._Seq, T.String)) and type(v) is type(old)):
        return (v.store is old.store and v.offset == old.offset
                and v.type_name == old.type_name)
    return False


def _substitute_sweep(interp, new, old):
    """The ch22.9.1 miniature garbage collection: repoint every reference to
    *old* in the MDL-visible heap at *new*.  Roots per ch22.4's accessible set:
    GVALs, LVAL binding stacks, OBLIST tables, associations, global DECLs, and
    the FRAMEs' argument TUPLEs; then everything reachable through structure
    stores.  References inside PURIFYed storage are left alone (pure space is
    read-only).  In-flight interpreter state is swept separately by
    _substitute_python_sweep."""
    seen_stores, seen = set(), set()
    work = []

    def note(v):
        if v is not None and id(v) not in seen:
            seen.add(id(v))
            work.append(v)

    def scan_list(cells):
        if id(cells) in seen_stores:
            return
        seen_stores.add(id(cells))
        writable = id(cells) not in T._PURE_STORES
        for k, v in enumerate(cells):
            if writable and _is_ref_to(v, old):
                cells[k] = new
            else:
                note(v)

    for key, v in list(interp.gvals.items()):
        if _is_ref_to(v, old):
            interp.gvals[key] = new
        else:
            note(v)
    for stk in interp.lvals.values():
        scan_list(stk)
    for ob in getattr(interp, "oblists", {}).values():
        for k, v in list(ob.table.items()):
            if _is_ref_to(v, old):
                ob.table[k] = new
            else:
                note(v)
    for a in list(getattr(interp, "assocs", {}).values()):
        for attr in ("item", "indicator", "value"):
            v = getattr(a, attr, None)
            if _is_ref_to(v, old):
                setattr(a, attr, new)
            else:
                note(v)
    for pat in getattr(interp, "gdecls", {}).values():
        note(pat)
    for act in list(interp.activations) + list(interp.__dict__.get("_frames", [])):
        note(getattr(act, "args", None))

    while work:
        v = work.pop()
        if not isinstance(v, (T._Seq, T.String)):
            continue
        if isinstance(v, T._ConsList):           # walk the spine incl. PUTREST links
            node, hops = v, 0
            while isinstance(node, T._ConsList) and not node._empty():
                scan_list(node.store)             # deduped by store identity
                node = node._rest()
                hops += 1
                if hops > T._CYCLE_CAP:
                    break
        elif not isinstance(v, T.String):        # STRING stores hold chars only
            scan_list(v.store)


@subr("SUBSTITUTE")
def s_substitute(interp, args):
    """<SUBSTITUTE new old> -> old (ch22.9.1), after a miniature garbage
    collection that repoints every reference to *old* in the MDL-visible heap
    at *new* (the atom-fixup / RSUBR-unlink mechanism; *old* is left garbage
    unless the caller holds the returned value).  Restrictions: neither argument
    may be of PRIMTYPE STRING/BYTES/LOCD or live on the control stack unless
    both share a PRIMTYPE, and one TYPE name cannot be substituted for another."""
    if len(args) < 2:
        return args[0] if args else T.False_()
    new, old = args[0], args[1]
    if new is not old:
        pn, po = getattr(new, "primtype", None), getattr(old, "primtype", None)
        if pn != po:
            restricted = ("STRING", "BYTES", "LOCD")
            on_stack = (getattr(new, "_activation", None) is not None
                        or getattr(old, "_activation", None) is not None)
            if pn in restricted or po in restricted or on_stack:
                raise MDLError("SUBSTITUTE: STRING/BYTES/LOCD/stack argument "
                               "needs matching PRIMTYPEs", new, old)
        if isinstance(new, T.Atom) and isinstance(old, T.Atom):
            from .type_ops import _typeprim_of
            if _typeprim_of(interp, new.name) is not None \
                    and _typeprim_of(interp, old.name) is not None:
                # 22.9.1: built-in TYPE names too (the 55: <SUBSTITUTE FIX
                # FLOAT> is SUBSTITUTE-TYPE-FOR-TYPE)
                raise MDLError("SUBSTITUTE-TYPE-FOR-TYPE", new, old)
        _substitute_sweep(interp, new, old)
        _substitute_python_sweep(new, old, skip_codes={
            s_substitute.fn.__code__ if hasattr(s_substitute, "fn")
            else s_substitute.__code__,
            _substitute_python_sweep.__code__})
        keep = _substitute_morph(new, old)
        return keep
    return old


def _substitute_python_sweep(new, old, skip_codes):
    """The in-flight half of the ch22.9.1 mini-GC: the era collector swept
    the interpreter's own stacks, so a SUBSTITUTE reached values a suspended
    computation was holding mid-expression.  Here that state lives in Python
    containers and call frames; the host's collector enumerates them.  Lists,
    dicts (values), closure cells, and sets sweep on any Python; live-frame
    LOCALS need the PEP 667 write-through proxy -- Python 3.13+ -- and are
    skipped quietly on older hosts (run pymdl on 3.13 for the full sweep).
    Frames belonging to the SUBSTITUTE machinery itself are excluded so the
    returned *old* survives."""
    import gc
    import types
    for ref in gc.get_referrers(old):
        if isinstance(ref, list):
            for i, x in enumerate(ref):
                if x is old:
                    ref[i] = new
        elif isinstance(ref, dict):
            for k, v in list(ref.items()):
                if v is old:
                    ref[k] = new
        elif isinstance(ref, types.FrameType):
            if ref.f_code in skip_codes:
                continue
            try:
                fl = ref.f_locals
                for k, v in list(fl.items()):
                    if v is old:
                        fl[k] = new          # sticks on 3.13+ (PEP 667)
            except Exception:
                pass
        elif isinstance(ref, types.CellType):
            try:
                if ref.cell_contents is old:
                    ref.cell_contents = new
            except ValueError:
                pass
        elif isinstance(ref, set):
            if any(x is old for x in ref):
                ref.discard(old)
                ref.add(new)


def _substitute_morph(new, old):
    """The identity morph: any reference the sweeps could NOT reach (a tuple,
    a pre-3.13 frame local) still holds *old* -- so *old* itself becomes a
    content-clone of *new* (sharing new's attribute dict: future mutations
    show through), and a preserved copy of the ORIGINAL old is returned,
    honoring the manual's 'returns old as a favor' contract.  Same-class
    pairs only (the atom-for-atom case SUBSTITUTE exists for); across
    classes the sweeps have already done everything reachable."""
    keep = old
    if type(new) is type(old):
        keep = object.__new__(type(old))
        keep.__dict__ = dict(old.__dict__)
        old.__dict__ = new.__dict__
    return keep


@subr("SPECIAL")
def s_special(interp, args):
    return args[0] if args else T.False_()


@subr("UNSPECIAL")
def s_unspecial(interp, args):
    # the complementary specialty declaration; like SPECIAL, no runtime effect in
    # the interpreter (all bindings are dynamic) -- it matters only to a compiler.
    return args[0] if args else T.False_()


@subr("SPECIAL-CHECK")
def s_special_check(interp, args):
    """<SPECIAL-CHECK false-or-any> — turn run-time SPECIAL checking on/off
    (initially off); returns the previous setting (ch14.7.2).  No-op in effect:
    the interpreter binds everything dynamically, so SPECIAL is always satisfied."""
    prev = getattr(interp, "_special_check", False)
    if args:
        interp._special_check = not T.is_false(args[0])
    return T.Atom("T") if prev else T.False_()


@subr("SPECIAL-MODE")
def s_special_mode(interp, args):
    """<SPECIAL-MODE specialty:atom> — set the default specialty for undeclared
    ATOMs (initially UNSPECIAL); returns the previous default (ch14.7.2)."""
    prev = getattr(interp, "_special_mode", None) or T.Atom("UNSPECIAL")
    if args and isinstance(args[0], T.Atom):
        interp._special_mode = args[0]
    return prev


@subr("SNAME")
def s_sname(interp, args):
    """<SNAME [string]> -- the default file directory (11.1.1): with an
    argument it is <SETG SNM string> and returns it; with none it is ,SNM
    (the 55: <SNAME "SUB"> then ,SNM is "SUB")."""
    if args and isinstance(args[0], T.String):
        interp.setg("SNM", args[0])
        return args[0]
    if interp.gassigned("SNM", None):
        return interp.gval("SNM")
    return T.String("")


# --- system / time / files (stubs sufficient for play) ---------------------

@subr("DSKDATE")
def s_dskdate(interp, args):
    """<DSKDATE> -- the current date-time as an ITS disk-date word.

    Was a stub returning 0, which decoded to month 0: 1977 Zork's
    REMARKABLY-DISGUSTING-CODE does `<NTH ,MONTHS <GETBITS .N <BITS 4 23>>>`
    and got OUT-OF-BOUNDS, so `,VERS` was never set and the `version` command
    faulted.

    The encoding is `nlibdb._era_date`, already used by CRDATE/TDSKDATE -- the
    same layout PDSKDATE decodes (year-1900 in <BITS 7 27>, month <BITS 4 23>,
    day <BITS 5 18>, 2*seconds-since-midnight in <BITS 18 0>) -- so there is one
    disk-date encoder here, not two that could disagree."""
    import os
    import time
    from .nlibdb import _era_date
    pinned = interp.__dict__.get("_dskdate")
    if pinned is None:
        # a process-wide pin, so a whole test session is reproducible without
        # every harness having to remember (tests/conftest.py sets it)
        env = os.environ.get("PYMDL_DSKDATE")
        if env:
            pinned = int(env)
    if pinned is not None:
        return T.Fix(pinned)
    return T.Fix(_era_date(time.time()))


def pin_dskdate(interp, when=None):
    """Freeze <DSKDATE> so a session is REPRODUCIBLE.

    1977 Zork's START does `<RANDOM <CHTYPE <DSKDATE> FIX>>` -- it seeds the RNG
    from the clock -- so a faithful DSKDATE makes play differ run to run, as it
    did in 1977.  pymdl's previous reproducibility was an ARTIFACT of DSKDATE
    being stubbed to 0, i.e. a constant seed.

    Harnesses that need to compare two runs (the compiled-vs-interpreted
    differential, the scripted playthrough) pin the clock instead of relying on
    that artifact.  `when` is epoch seconds; the default is a fixed date, not
    `time.time()`, so calling this always gives the same stream.

    The sibling knob for the generator itself is `system.seed_random`."""
    from .nlibdb import _era_date
    interp._dskdate = _era_date(1_500_000_000 if when is None else when)
    return interp


@subr("GXUNAME")
def s_gxuname(interp, args):
    return T.String("player")


@subr("FILE-LENGTH")
def s_file_length(interp, args):
    ch = args[0] if args else None
    store = getattr(ch, "_era_store", None)
    if store is not None:
        return T.Fix(len(store))              # era write channel: words
    words = getattr(ch, "_era_words", None)
    if words is not None:
        # era file words only count on a BINARY channel; the same file opened
        # in a text mode (nlup's OPEN-DAT-FILE "READ") measures in characters
        # (LIB-STAT: "The data file is <FILE-LENGTH>/5 words long")
        mode = ch.nth(2)
        if not (isinstance(mode, T.String) and not mode.value.endswith("B")):
            return T.Fix(len(words))          # era read channel: words
    data = getattr(ch, "_filedata", None)
    if data is not None:
        # 11.7.5: a "READ" channel's length is in CHARACTERS, "rounded up to
        # a multiple of five" (five per PDP-10 word; the 55's answers are)
        n = len(data)
        mode = ch.nth(2)
        if isinstance(mode, T.String) and not mode.value.endswith("B"):
            n = -(-n // 5) * 5
        return T.Fix(n)
    wbuf = getattr(ch, "_wbuf", None)
    return T.Fix(len(wbuf) if wbuf is not None else 0)


@subr("ACCESS")
def s_access(interp, args):
    """<ACCESS channel n> — seek to byte n (random access; RECORD positions the
    log for append)."""
    ch = args[0] if args else None
    n = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    if getattr(ch, "_era_store", None) is not None:
        ch._wordpos = n                       # era write channel: word position
    elif getattr(ch, "_wbuf", None) is not None:
        ch._wpos = n
    elif getattr(ch, "_filedata", None) is not None:
        mode = ch.nth(2)
        if (getattr(ch, "_era_words", None) is not None
                and isinstance(mode, T.String) and mode.value.endswith("B")):
            ch._filepos = n * 5               # era binary: ACCESS counts words
        else:
            ch._filepos = n
    from .io import _sync_access
    if ch is not None:
        _sync_access(ch)                     # slot 17: the access pointer (ch11)
    return ch if ch is not None else T.Fix(0)


@subr("CHANNEL")
def s_channel(interp, args):
    """<CHANNEL mode spec...> -- a CHANNEL created WITHOUT opening (ch11.2.1):
    the mode and file names are parsed into the mode/name slots exactly as OPEN
    records them -- so <7 ch>/<9 ch>/<10 ch> answer (GROUP-DUMP derives its
    group name and output spec this way) -- but no file is touched."""
    import os
    from .system import _channel, _set_channel_names, _candidate_paths
    ch = _channel(0)
    if args and isinstance(args[0], T.String):
        ch.set(2, args[0])                      # slot 2: the mode STRING
    strs = [a for a in args[1:] if isinstance(a, T.String)]
    if strs:
        cands = _candidate_paths(interp, strs)
        path = next((c for c in cands if os.path.isfile(c)),
                    cands[0] if cands else None)
        _set_channel_names(interp, ch, strs, path)
    return ch


def _save_path(interp, args):
    """A filesystem path for a file-backed SAVE, or None for memory-only.  Uses
    the OPEN file spec (name1 name2 dev snm) under the file root, with a .save
    extension; pymdl-native pickle, not a PDP-10 address-space image (ch11.6)."""
    if getattr(interp, "_file_root", None) is None:
        return None
    from .system import _candidate_paths
    cands = _candidate_paths(interp, args)
    if not cands:
        return None
    p = cands[0]                     # "MUDDLE SAVE" resolves to muddle.save
    return p if p.endswith(".save") else p + ".save"


@subr("FSAVE")      # old programs call FSAVE; the manual (11.6.1) calls it an alias for SAVE
@subr("SAVE")
def s_save(interp, args):
    """<SAVE [filespec] [gc?]> -> snapshot the whole state; return "SAVED".
    Kept in memory under the name, and (when a file root is configured) also
    written to a file -- THIS machine's address-space image (a pymdl pickle),
    with the release number as its very first, ASCII-readable part, exactly
    the layout ch11.6 describes for era files.  All filespec arguments are
    optional, "MUDDLE SAVE" by default (11.6.1); a FALSE *gc?* is accepted
    and moot -- there is no collection to skip."""
    strs = [a for a in args if isinstance(a, T.String)]
    if not strs:
        strs = [T.String("MUDDLE SAVE")]
    name = strs[0].value
    snap = interp.snapshot()
    interp.__dict__.setdefault("_saves", {})[name] = snap
    path = _save_path(interp, strs)
    if path is not None:
        import pickle, os
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        rel = interp.gval("MUDDLE").value
        from .. import resume as _R
        payload = (rel, snap)
        if _R.serializable(interp):
            try:
                # ch11.6.2 ACROSS REBOOTS: the pending control stack is
                # fully described by the resumable-frame records -- pickle
                # them in ONE graph with the world (resume.py)
                payload = (rel, ("R1",
                                 interp.snapshot_with_records(
                                     _R.capture(interp))))
            except Exception:
                payload = (rel, snap)     # records didn't copy: plain save
        elif _R.enabled(interp):
            why = _R.unsafe_reason(interp)
            if why and why != "NO PENDING PROGRAM":
                # say so NOW, at save time -- not at some future failed
                # restore: this save resumes only via the parked world
                out = getattr(interp, "out", None)
                if out is not None:
                    out.write("SAVE: NOT RESUMABLE ACROSS REBOOT (%s)\n"
                              % why)
                # ...and CARRY the reason, so the restore can say so too.
                # A plain snapshot restoring to top level is correct for a
                # save taken AT top level ("NO PENDING PROGRAM") and is a
                # stated divergence for this one; only the file knows which,
                # because by restore time the pending program is long gone.
                payload = (rel, ("T1", snap, why))
        # 11.6.1 ITS crash safety: write under the era's own scratch name
        # (_MUDS_ >) and rename only when complete; a write failure is an
        # ERROR, not a silent "SAVED" over a missing file
        tmp = os.path.join(os.path.dirname(path) or ".", "_muds_")
        try:
            with open(tmp, "wb") as f:
                f.write(("%d\n" % rel).encode())       # READ-able release head
                pickle.dump(payload, f)
            os.replace(tmp, path)
        except OSError as e:
            raise MDLError("SAVE: cannot write %s: %s" % (path, e))
        if getattr(interp, "_park_saves", False):
            # ch11.6.2 mid-program resumption: fork a PARKED WORLD holding
            # the live control stack; a later session's RESTORE adopts it
            # and this very call returns "RESTORED" there (parked.py)
            from ..parked import park_after_save
            return T.String(park_after_save(interp, path))
    return T.String("SAVED")      # MDL SAVE returns "SAVED" (the game checks this)


from ..resume import mark_transparent as _mark_transparent
_mark_transparent(s_save)         # SAVE is the resume point, not an opacity


def _post_restore(interp):
    """The two 11.6.2 conformance touches after a world restore.

    - Channel state comes back BY VALUE (read data and pending write
      buffers are in the snapshot; no OS handle ever lives on a CHANNEL),
      so restored channels simply work -- but the manual promises a
      terminal message when a file that was open at SAVE time no longer
      exists, so say so.
    - If <VALUE SNM> is the null STRING, ask the OS for the working
      directory and SNAME it (the "public SAVE file" mechanism)."""
    import os
    seen, work = set(), []
    for src in (interp.gvals, interp.lvals):
        try:
            work.extend(v[-1][1] if isinstance(v, list) and v and
                        isinstance(v[-1], tuple) else v
                        for v in src.values())
        except Exception:
            pass
    msgs = []
    while work:
        o = work.pop()
        if id(o) in seen or o is None:
            continue
        seen.add(id(o))
        if len(seen) > 200000:
            break
        if getattr(o, "type_name", None) == "CHANNEL":
            rp = getattr(o, "_rpath", None)
            try:
                is_open = getattr(o.nth(1), "value", 0) != 0
            except Exception:
                is_open = False
            if is_open and rp and not os.path.exists(rp):
                msgs.append(rp)
        items = getattr(o, "items", None)
        if items is not None and not isinstance(o, T.String):
            try:
                work.extend(items)
            except Exception:
                pass
    out = getattr(interp, "out", None)
    if out is not None:
        for rp in sorted(set(msgs)):
            out.write("FILE %s NO LONGER EXISTS\n" % rp)
    try:
        snm = interp.lval("SNM") if interp.assigned("SNM") \
            else interp.gval("SNM")
        if isinstance(snm, T.String) and snm.value == "":
            interp.setg("SNM", T.String(os.getcwd()))
    except Exception:
        pass


@subr("RESTORE")
def s_restore(interp, args):
    """<RESTORE [filespec]> -- replace the entire current state with the SAVEd
    one (memory snapshot first, then the SAVE file) and NEVER return (11.6.2):
    the running program belongs to the discarded world, so evaluation unwinds
    entirely, and the top-level driver yields "RESTORED" -- the saved <SAVE>
    returning again.  The release number (,MUDDLE) is checked against the
    file's, per ch11.6.  An error (no such snapshot, wrong release) is the one
    way RESTORE returns.

    (The manual's mid-program resumption -- continuing the saved program from
    inside its SAVE call -- needs the saved control stack.  Instrumented
    positions carry it in the file (the "R1" payload) and resume exactly;
    opaque ones carry it in a LIVE PARKED WORLD, which does not survive a
    reboot.  When neither is available the world is restored and the program
    is not, and this says so rather than presenting a top-level listener as
    though the program had resumed.)"""
    from ..env import RestoreTransfer
    strs = [a for a in args if isinstance(a, T.String)]
    if not strs:
        strs = [T.String("MUDDLE SAVE")]      # same defaults as SAVE (11.6.2)
    name = strs[0].value
    saves = getattr(interp, "_saves", {})
    if name in saves:
        interp.restore(saves[name])
        raise RestoreTransfer()
    path = _save_path(interp, strs)
    if path is not None:
        import os
        # a live PARKED WORLD for this save resumes the program inside its
        # SAVE call (ch11.6.2); adopt() never returns on success.  A dead
        # park (reboot) falls through to the snapshot -- top level.
        from ..parked import adopt
        adopt(path)
        if os.path.isfile(path):
            import pickle
            with open(path, "rb") as f:
                head = f.read(16)
                nl = head.find(b"\n")
                if nl > 0 and head[:nl].isdigit():     # release head + pickle
                    f.seek(nl + 1)
                else:                                  # older headerless save
                    f.seek(0)
                rel, snap = pickle.load(f)
            cur = interp.gval("MUDDLE").value
            if rel != cur and {rel, cur} != {55, 105}:
                # ch11.6 release check -- but 55 and 105 are BOTH this
                # engine's personalities (the ITS default and the Tenex
                # one), and the snapshot carries its own ,MUDDLE: a save
                # from either restores in either
                raise MDLError("RESTORE: SAVE file is from a different release")
            if isinstance(snap, tuple) and len(snap) == 2 and snap[0] == "R1":
                # a RESUMABLE save (ch11.6.2): restore the world, then
                # rebuild the saved recursion -- the pending SAVE call
                # returns "RESTORED" where it stood and the program runs
                # on from there before the session returns to top level
                state, records = snap[1]
                interp.restore(state)
                _post_restore(interp)
                from .. import resume as _R
                _R.resume(interp, records)
                raise RestoreTransfer()
            if isinstance(snap, tuple) and len(snap) == 3 and snap[0] == "T1":
                # A save taken with opaque code active, whose parked world is
                # gone (adopt() above would not have returned otherwise).  The
                # world comes back; the program does not.  SAVE warned when it
                # wrote this, but that was a previous boot and possibly a
                # previous person, so say it again HERE, where it is no longer
                # a risk but the thing that just happened.
                interp.restore(snap[1])
                _post_restore(interp)
                out = getattr(interp, "out", None)
                if out is not None:
                    out.write("RESTORE: PROGRAM NOT RESUMED (%s); "
                              "AT TOP LEVEL\n" % snap[2])
                raise RestoreTransfer()
            interp.restore(snap)
            _post_restore(interp)
            raise RestoreTransfer()
    raise MDLError("FILE-NOT-FOUND", *args)


# --- byte-strings (ch18) ---------------------------------------------------

@subr("BYTES")
def s_bytes(interp, args):
    """<BYTES size byte ...> — a byte-string of SIZE-bit FIX bytes (masked)."""
    size = args[0].value if args and isinstance(args[0], T.Fix) else 8
    mask = (1 << size) - 1
    elems = [T.Fix((a.value if isinstance(a, T.Fix) else 0) & mask) for a in args[1:]]
    return T.Bytes(elems, size)


@subr("IBYTES")
def s_ibytes(interp, args):
    """<IBYTES size length [element]> — a byte-string of LENGTH SIZE-bit bytes,
    each ELEMENT (default 0)."""
    size = args[0].value
    length = args[1].value
    mask = (1 << size) - 1
    if len(args) < 3:
        return T.Bytes([T.Fix(0) for _ in range(length)], size)
    # 7.7: like ILIST/IVECTOR, an expression element is EVALuated once per
    # byte (the 55: <IBYTES 3 9 '<SET A <+ .A 1>>> is #3 {1 2 3 4 5 6 7 0 1})
    from .struc import _ielems
    vals = _ielems(interp, [args[1], args[2]])
    return T.Bytes([T.Fix((v.value if isinstance(v, T.Fix) else 0) & mask)
                    for v in vals], size)


@subr("BYTE-SIZE")
def s_byte_size(interp, args):
    """<BYTE-SIZE byte-string> — the bit-width of each byte."""
    return T.Fix(getattr(args[0], "byte_size", 8))
