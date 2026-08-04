"""Bindings and control flow for the evaluator (Phase 2).

MDL has two value cells per ATOM: a GVAL (global) and an LVAL (local).  Locals
are bound dynamically — a function/PROG/REPEAT pushes bindings that are visible
to everything it calls and are popped on exit.  We model that with a per-name
stack of values.

Form-head resolution uses GVAL-then-LVAL (manual ch.4); evaluating a bare ATOM
elsewhere uses LVAL only.
"""
from __future__ import annotations

import contextlib
import sys

from . import types as T


@contextlib.contextmanager
def redefine_allowed(interp):
    """Bind .REDEFINE to T for the duration, then restore.  System loaders use
    this so reloading source does not trip DEFINE's already-defined guard (5.4)
    -- exactly the switch the original MDL environment set when loading files.
    User-level DEFINE outside a load stays protected."""
    interp.bind("REDEFINE", T.Atom("T"))
    try:
        yield
    finally:
        interp.unbind("REDEFINE")


class MDLError(Exception):
    """An MDL-level ERROR (Phase 2: surfaced to the REPL, no LISTEN levels yet)."""
    def __init__(self, message, *irritants):
        super().__init__(message)
        self.message = message
        self.irritants = irritants


class Unbound(MDLError):
    pass


# Top-level compiler / assembler directives (MDL-environment manual ch5 / ch7).
# pymdl interprets MDL source directly -- there is no PDP-10 code generator -- so
# these have no analog and error when applied.  They are deliberately NOT interned
# on any oblist: the game corpus uses the *absence* of the COMPILE atom in <ROOT>
# (and GROUP-GLUE in INITIAL) as its compile-vs-interpret flag, e.g.
# `<COND (<NOT <LOOKUP "COMPILE" <ROOT>>> ...interpret-path...)>`.  Interning a
# COMPILE SUBR would flip that LOOKUP to true and drive the corpus down its
# compile-only branches.  So the recognition lives here, at the "unbound head"
# site, giving a clear diagnostic without ever putting the name where LOOKUP
# would find it.  Everything *under* a compile (switches, passes, GLUE, ...) is
# unreachable once the top directive errors, so it needs no stub.
_COMPILER_DIRECTIVES = frozenset((
    "COMPILE", "FILE-COMPILE", "FCOMP", "PCOMP", "NPCOMP", "COMBAT",   # ch5 drivers
    "FILE-ASSEMBLE", "ASSEMBLE", "ASSEM",                              # ch7 drivers
))
# The machinery *under* a compile -- the switches of §5.1.2 (DEBUG-COMPILE,
# HAIRY-ANALYSIS, GLUE, ...) and the internal passes -- are the compiler's own
# SPECIAL variables and functions, read as LVALs inside the compiler source
# itself (comfil.mud): they exist only when the compiler is loaded.  pymdl has no
# compiler, so they simply never exist; anything that referenced them would be
# reached only through a top-level driver, which errors first.  So there is no
# separate stub for them -- they are covered by the drivers above.


# Sentinel for an LVAL binding that exists but has no value yet -- an "AUX" or
# "OPTIONAL" parameter (or a PROG/REPEAT AUX) given no default.  In MDL such an
# atom is BOUND but UNASSIGNED: <ASSIGNED? X> is false and .X errors until SET.
UNASSIGNED = object()


# --- non-local control transfers -------------------------------------------

class _Transfer(Exception):
    """Base for RETURN/AGAIN/MAPLEAVE etc., matched to an activation."""
    def __init__(self, activation, value=None):
        self.activation = activation
        self.value = value


class ReturnTransfer(_Transfer):
    pass


class AgainTransfer(_Transfer):
    pass


class GoTransfer(Exception):
    """<GO atom|tag> -- resume the PROG/REPEAT with ``activation`` at body
    position ``index`` (ch10.4)."""
    def __init__(self, activation, index):
        self.activation = activation
        self.index = index


class ErretTransfer(Exception):
    """<ERRET value [frame]> -- strip the control stack to ``target`` (the
    Activation of an ERROR/LISTEN level) and make that level return ``value``
    (ch16.4)."""
    def __init__(self, target, value):
        self.target = target
        self.value = value


class RetryTransfer(Exception):
    """<RETRY [frame]> -- strip the stack to ``target`` and re-run that level
    (ch16.5)."""
    def __init__(self, target):
        self.target = target


class DismissTransfer(Exception):
    """<DISMISS value> (no activation) inside an interrupt handler: terminate the
    handler application NOW, yielding ``value`` (DISMISS-typed) as its result
    (ch21.7.3) -- it does not fall through to the rest of the handler body."""
    def __init__(self, value):
        self.value = value


class MapLeave(Exception):
    def __init__(self, value):
        self.value = value


class MapStop(Exception):
    def __init__(self, values):
        self.values = values


class MapRet(Exception):
    """<MAPRET v ...> -- this MAPF/MAPR iteration contributes these values
    (zero or more) to the result instead of the loop-fn's single return, then
    the loop continues (ch.10.3.1)."""
    def __init__(self, values):
        self.values = values


class Activation:
    """A target for RETURN/AGAIN — one per PROG/REPEAT/FUNCTION entry.

    For FUNCTION entries it also records the call as a FRAME (ch16): ``funct``
    (the applied ATOM) and ``args`` (the argument TUPLE).  PROG/REPEAT entries
    set ``is_prog`` and keep their ``body`` (for GO/TAG, ch10.4); ``dead`` marks
    a frame whose call has returned (so TAGs/ACTIVATIONs into it go illegal)."""
    __slots__ = ("name", "funct", "args", "is_prog", "body", "dead", "_below",
                 "_seq", "_process")
    _counter = 0

    def __init__(self, name=None):
        self.name = name
        self.funct = None
        self.args = None
        self.is_prog = False
        self.body = None
        self.dead = False
        self._below = None      # caller's Activation (FRAME control-stack chain)
        self._process = None    # the PROCESS whose stack this frame is on (ch20.8)
        # monotonic creation order: a callee's frame is created after its caller's,
        # so caller._seq < callee._seq.  ENVIRONMENT resolution (ch9.7) uses this to
        # tell "which binding was visible at a given call-time environment".
        Activation._counter += 1
        self._seq = Activation._counter


class Interpreter:
    def __init__(self):
        self.gvals: dict[str, T.Object] = {}
        self.lvals: dict[str, list] = {}     # name -> stack of values
        # parallel to lvals: the FUNCTION Activation that created each binding,
        # so <BOUND? atom frame> / <LLOC atom frame> can ask which binding is
        # visible at a given FRAME (ch16 / FRLVAL).  Best-effort (debug only).
        self.lval_frames: dict[str, list] = {}
        self.activations: list = []          # PROG/REPEAT/FUNCTION targets
        self._env_ctx: list = []             # active <EVAL form env> contexts (ch9.7)
        self.newtypes: dict[str, str] = {}   # NEWTYPE name -> primtype
        self._templates: dict = {}           # TEMPLATE TYPE name -> parsed field specs (ch6.6)
        self.assocs: dict = {}               # (item-key, indicator-key) -> value
        self.gdecls: dict = {}               # (atom-name, oblist) -> global DECL pattern
        self.oblists: dict = {}              # oblist name -> {atom-name: Atom}
        self.out = sys.stdout                # current output channel (TTY)
        self.input_lines: list = []          # queued input lines (scripted play)
        self.input_reader = None             # or a callable () -> str for stdin
        self.scripted = False                # scripted play ends when queue empties
        # DOCUMENTED EXCEPTION (ch14.7.1): the manual starts with DECL-CHECK ON.
        # DECL checking is ON by default, matching MDL's documented initial state
        # ("In an initial MDL DECL checking is on" -- ch14.7.1).  The checker now
        # implements faithful MDL semantics -- minimum-length positional patterns
        # (ch14.2) and full [REST] checking, as the era interpreter did -- and all
        # three Zork sources (12-15 / 01-28 / 04-02) load clean under it.
        # <DECL-CHECK <>> turns enforcement off; clearing interp.decl_deep opts
        # into first-period-only (shallow) REST checking.
        self.enforce_decl = True
        self.decl_deep = True
        self._any_stepping = 0               # >0 when a PROCESS is 1STEP'd (ch20.7.6)
        self._int_armed = 0                  # >0 when interrupt timers are armed (ch21.8)
        self._int_tick = 0                   # eval-poll throttle counter
        self._rmon = {}                      # ch21.8.9 READ monitors (slot-key -> IHEADER)
        self._wmon = {}                      # ch21.8.9 WRITE monitors
        # host safety knob: max seconds <SEND-WAIT> blocks before giving up
        # (#FALSE).  None = faithful (ch23.4.1 "hangs until someone wants it").
        self.send_wait_timeout = None
        # host-registered system daemons for <DEMSIG name> (ch23.4.5): name(str)
        # -> a Python callable(interp, name) or an MDL applicable.  Empty by
        # default (no daemons -> DEMSIG returns #FALSE, as on a bare system).
        self.daemons = {}
        # dev knob: when True, <DEMSIG name> for an UNregistered daemon raises a
        # loud diagnostic (so missing host wiring is caught) instead of the
        # faithful #FALSE -- the documented contract real code relies on
        # (RJS's <OR <DEMSIG> fallback>).  Off by default.
        self.demsig_strict = False

    # -- SAVE/RESTORE: snapshot the mutable game state ----------------------
    # The whole MDL heap would be saved by the real interpreter; we snapshot the
    # parts that change during play (GVALs that aren't builtins, dynamic LVAL
    # bindings, ASSOCIATIONs, the OBLIST tables, RNG state) as one deepcopy so
    # shared/cyclic structure (rooms<->exits, object lists) is preserved.
    def snapshot(self):
        import copy
        from . import types as T
        gv = {k: v for k, v in self.gvals.items()
              if not isinstance(v, (T.Subr, T.Fsubr))}
        oblists = {nm: dict(ob.table) for nm, ob in self.oblists.items()}
        # capture the RANDOM generator state (RHI,RLOW) so a restored world resumes
        # the same sequence -- ch11.6: RESTORE replaces the *entire* state (§3.5).
        state = (gv, self.lvals, dict(self.assocs), oblists,
                 getattr(self, "_rand", None), dict(self.gdecls))
        return copy.deepcopy(state)

    def restore(self, snap):
        import copy
        gv, lvals, assocs, oblists, rand, gdecls = copy.deepcopy(snap)
        self.gdecls = gdecls
        # keep builtins, replace the game GVALs
        from . import types as T
        for k in [k for k, v in self.gvals.items()
                  if not isinstance(v, (T.Subr, T.Fsubr))]:
            del self.gvals[k]
        self.gvals.update(gv)
        self.lvals = lvals
        self.assocs = assocs
        for nm, table in oblists.items():
            self.oblists[nm].table = table
        # RANDOM generator state (RHI, RLOW); a saved None means "not yet used at
        # SAVE time" -> reset so the next <RANDOM> restarts from the default seed.
        if rand is not None:
            self._rand = list(rand)
        else:
            self.__dict__.pop("_rand", None)

    def _read_line(self) -> str:
        if self.input_lines:
            return self._after_input(self.input_lines.pop(0))
        if self.input_reader is not None:
            # a real blocking terminal read -> "BLOCKED"/"UNBLOCKED" (ch21.8.7-8)
            if self._int_armed:
                from .subrs.interrupts import on_input_block, on_input_unblock
                on_input_block(self)
                try:
                    line = self.input_reader()
                except EOFError:
                    raise SystemExit(0)
                finally:
                    on_input_unblock(self)
                return self._after_input(line)
            try:
                return self.input_reader()
            except EOFError:
                raise SystemExit(0)
        raise SystemExit(0)                  # end of scripted input

    def _after_input(self, line):
        # fire "CHAR" for active characters and strip them from the stream (ch21.8.1)
        if getattr(self, "_char_armed", False):
            from .subrs.interrupts import on_input_chars
            return on_input_chars(self, line)
        return line

    # -- globals (keyed by (name, oblist) so vocabulary atoms interned in the
    #    WORDS/ACTIONS/... OBLISTs don't collide with same-named default-oblist
    #    functions/constructors -- e.g. the direction word EXIT vs the EXIT
    #    constructor) --------------------------------------------------------
    def setg(self, name: str, value: T.Object, oblist=None) -> T.Object:
        self.gvals[(name, oblist)] = value
        return value

    def gval(self, name: str, oblist=None) -> T.Object:
        key = (name, oblist)
        if key not in self.gvals:
            raise Unbound(f"GVAL of unassigned atom: {name}")
        return self.gvals[key]

    def gassigned(self, name: str, oblist=None) -> bool:
        return (name, oblist) in self.gvals

    # -- ENVIRONMENT resolution (ch9.7) -------------------------------------
    # An ENVIRONMENT is a threshold on Activation._seq: a binding "belongs to" env
    # E if the frame that made it has _seq <= E's threshold.  For a direct env-arg
    # op (<LVAL a E>) that is the whole rule.  While <EVAL form E> is running, an
    # entry is on _env_ctx = (threshold, eval_start); a binding is then visible if
    # it is in E's world (_seq <= threshold) OR was made during the eval
    # (_seq > eval_start) -- so nested calls' own params still shadow correctly.
    @staticmethod
    def _fseq(fr):
        return fr._seq if fr is not None else 0

    def _env_index(self, name, threshold, eval_start=None):
        stk = self.lvals.get(name)
        if not stk:
            return -1
        frames = self.lval_frames.get(name)
        for i in range(len(stk) - 1, -1, -1):
            fs = self._fseq(frames[i] if frames and i < len(frames) else None)
            if fs <= threshold or (eval_start is not None and fs > eval_start):
                return i
        return -1

    def _now_seq(self):
        return Activation._counter

    # -- locals (dynamic) ---------------------------------------------------
    def lval(self, name: str) -> T.Object:
        if self._env_ctx:                        # inside <EVAL form env>
            t, es = self._env_ctx[-1]
            i = self._env_index(name, t, es)
            if i >= 0 and self.lvals[name][i] is not UNASSIGNED:
                return self.lvals[name][i]
            raise Unbound(f"LVAL of unbound atom: {name}")
        stk = self.lvals.get(name)
        if not stk or stk[-1] is UNASSIGNED:
            raise Unbound(f"LVAL of unbound atom: {name}")
        return stk[-1]

    def assigned(self, name: str) -> bool:
        # bound AND has a value: an "AUX"/"OPTIONAL" var with no default is bound
        # but UNASSIGNED, so <ASSIGNED? X> is false until it is SET (ch.5/9).
        if self._env_ctx:
            t, es = self._env_ctx[-1]
            i = self._env_index(name, t, es)
            return i >= 0 and self.lvals[name][i] is not UNASSIGNED
        stk = self.lvals.get(name)
        return bool(stk) and stk[-1] is not UNASSIGNED

    # env-arg variants (<LVAL a E>, <SET a v E>, ...): threshold-only resolution.
    def lval_in_env(self, name, threshold):
        i = self._env_index(name, threshold)
        if i < 0 or self.lvals[name][i] is UNASSIGNED:
            raise Unbound(f"LVAL of unbound atom: {name}")
        return self.lvals[name][i]

    def set_in_env(self, name, value, threshold):
        i = self._env_index(name, threshold)
        if i < 0:
            return self.set_lval(name, value)    # not bound in E: lenient top-level SET
        self.lvals[name][i] = value
        return value

    def assigned_in_env(self, name, threshold):
        i = self._env_index(name, threshold)
        return i >= 0 and self.lvals[name][i] is not UNASSIGNED

    def bound_in_env(self, name, threshold):
        return self._env_index(name, threshold) >= 0

    def unbind_in_env(self, name, threshold):
        i = self._env_index(name, threshold)
        if i >= 0:
            self.lvals[name][i] = UNASSIGNED

    def set_lval(self, name: str, value: T.Object) -> T.Object:
        stk = self.lvals.get(name)
        if stk:
            stk[-1] = value                  # replace in place; binding frame unchanged
        else:
            self.lvals[name] = [value]       # lenient top-level SET (no frame)
            self.lval_frames[name] = [None]
        return value

    def bind(self, name: str, value: T.Object) -> None:
        self.lvals.setdefault(name, []).append(value)
        frames = self.__dict__.get("_frames")
        self.lval_frames.setdefault(name, []).append(frames[-1] if frames else None)

    def unbind(self, name: str) -> None:
        fr = self.lval_frames.get(name)
        if fr:
            fr.pop()
        stk = self.lvals.get(name)
        if stk:
            stk.pop()

    # -- form-head value: GVAL then LVAL ------------------------------------
    def head_value(self, name: str, oblist=None) -> T.Object:
        key = (name, oblist)
        if key in self.gvals:
            return self.gvals[key]
        stk = self.lvals.get(name)
        if stk:
            if self._env_ctx:                    # form evaluated in an ENVIRONMENT
                t, es = self._env_ctx[-1]
                i = self._env_index(name, t, es)
                if i >= 0:
                    return self.lvals[name][i]
            else:
                return stk[-1]
        if name in _COMPILER_DIRECTIVES:
            raise Unbound(
                f"{name}: pymdl has no code-generating compiler/assembler -- it "
                f"interprets MDL source directly (MDL-environment manual ch5/ch7). "
                f"<USE \"COMPILE\"> loads the ch5.1.1 interface (COMPILE / "
                f"FILE-COMPILE / FCOMP / STATUS) producing RSUBRs whose code is "
                f"the interpreted FUNCTION.  Either way the corpus's `<LOOKUP "
                f"\"COMPILE\" <ROOT>>` compile-mode gate correctly stays #FALSE.")
        raise Unbound(f"undefined function / unassigned atom: {name}")
