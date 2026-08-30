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
_COMPILER_DIRECTIVES = frozenset(
    (
        "COMPILE",
        "FILE-COMPILE",
        "FCOMP",
        "PCOMP",
        "NPCOMP",
        "COMBAT",  # ch5 drivers
        "FILE-ASSEMBLE",
        "ASSEMBLE",
        "ASSEM",  # ch7 drivers
    )
)
# The machinery *under* a compile -- the switches of §5.1.2 (DEBUG-COMPILE,
# HAIRY-ANALYSIS, GLUE, ...) and the internal passes -- are the compiler's own
# SPECIAL variables and functions, read as LVALs inside the compiler source
# itself (comfil.mud): they exist only when the compiler is loaded.  pymdl has no
# compiler, so they simply never exist; anything that referenced them would be
# reached only through a top-level driver, which errors first.  So there is no
# separate stub for them -- they are covered by the drivers above.


# the FSUBR applications whose frames own bindings (SPECIAL-CHECK's "same
# invocation" test walks to the nearest of these or a FUNCTION's activation)
_BINDER_FRAMES = frozenset(("PROG", "REPEAT", "BIND"))


# Sentinel for an LVAL binding that exists but has no value yet -- an "AUX" or
# "OPTIONAL" parameter (or a PROG/REPEAT AUX) given no default.  In MDL such an
# atom is BOUND but UNASSIGNED: <ASSIGNED? X> is false and .X errors until SET.
UNASSIGNED = object()

_MISSING = object()  # "no entry", distinct from an UNBOUND cell


def gunbound() -> T.Object:
    """The contents of an allocated-but-unassigned GVAL cell: the era's
    all-ones word, which PRINTs as `#UNBOUND *777777777777*` (MDL 55,
    2026-08-16, via `<IN <GLOC x>>` after a bare <GDECL>)."""
    return T.Fix(-1).chtype("UNBOUND")


def is_gunbound(v) -> bool:
    return getattr(v, "type_name", None) == "UNBOUND"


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


class RestoreTransfer(Exception):
    """<RESTORE> never returns (11.6.2): the current program is the discarded
    world's, so it unwinds entirely; the top-level driver completes the
    transfer, yielding "RESTORED" -- the value the saved world's <SAVE> is
    defined to return again."""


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


#: "no owner constraint" sentinel for the env-arg binding resolvers (ch20.8)
ANY_OWNER = object()


# the frame-creation clock: caller._seq < callee._seq (ENVIRONMENT thresholds,
# ch9.7).  A one-cell list is the cheapest mutable counter on the hot path.
_SEQ = [0]


class Frame:
    """A control-stack FRAME record (ch16) -- the hot-path base of Activation
    (every SUBR/FSUBR application and pending EVAL pushes one)."""

    __slots__ = ("funct", "_args", "_argvals", "dead", "hidden", "_below", "_seq", "_process")

    def __init__(self):
        self.funct = None
        self._args = None
        self._argvals = None
        self.dead = False
        self.hidden = False
        self._below = None  # caller's frame (FRAME control-stack chain)
        self._process = None  # the PROCESS whose stack this frame is on (ch20.8)
        _SEQ[0] += 1
        self._seq = _SEQ[0]

    @property
    def args(self):
        a = self._args
        if a is None and self._argvals is not None:
            a = T.Vector().chtype("TUPLE")  # a TUPLE VIEW of the live list
            a.store = self._argvals
            self._args = a
        return a

    @args.setter
    def args(self, value):
        self._args = value


class Activation(Frame):
    """A target for RETURN/AGAIN -- one per PROG/REPEAT/FUNCTION entry -- and
    the control-stack FRAME record (ch16).

    The era's control stack (main.mcr342 / eval.mcr111, witnessed on the 55
    image 2026-08-15) has a FRAME for every MCALL: each pending EVAL of a
    structured object (``EVAL [<form>]``), each SUBR/FSUBR application
    (``+ [A 1]``, ``COND [((...))]``), and each ERROR/LISTEN level; a FUNCTION
    application has NO frame of its own (EVAL applies it inline), so the
    frame that stands for it is the ``EVAL [<F 1>]`` of its calling form.
    pymdl keeps a FUNCTION's Activation on the frame list for the binding/
    ENVIRONMENT machinery but marks it ``hidden``: the FRAME walk skips it.

    ``funct`` is the applied ATOM, ``args`` the argument TUPLE (built lazily
    from ``_argvals`` -- the live argument list, so a PUT into <ARGS f> is
    what a RETRY re-applies).  PROG/REPEAT entries set ``is_prog`` and keep
    their ``body`` (GO/TAG, ch10.4); ``dead`` marks a frame whose call has
    returned (TAGs/ACTIVATIONs/FRAMEs into it go illegal)."""

    __slots__ = ("name", "is_prog", "body", "_decls")

    def __init__(self, name=None):
        Frame.__init__(self)
        self.name = name
        self.is_prog = False
        self.body = None
        self._decls = None  # the call's parsed #DECL (SPECIAL-CHECK, 14.7.2)


class Interpreter:
    def __init__(self):
        self.gvals: dict[str, T.Object] = {}
        self.lvals: dict[str, list] = {}  # name -> stack of values
        # parallel to lvals: the FUNCTION Activation that created each binding,
        # so <BOUND? atom frame> / <LLOC atom frame> can ask which binding is
        # visible at a given FRAME (ch16 / FRLVAL).  Best-effort (debug only).
        self.lval_frames: dict[str, list] = {}
        self.lval_ids: dict[str, list] = {}  # per-binding ids for precise unbind
        # parallel to lvals: the PROCESS that made each binding (ch20).  Consulted
        # only once a second PROCESS exists (_multiproc) -- one process's bindings
        # are invisible to another except via the 20.8 env-arg SUBRs.
        self.lval_procs: dict[str, list] = {}
        self._multiproc = False  # True once a non-MAIN PROCESS exists
        self.activations: list = []  # PROG/REPEAT/FUNCTION targets
        self._env_ctx: list = []  # active <EVAL form env> contexts (ch9.7)
        self.newtypes: dict[str, str] = {}  # NEWTYPE name -> primtype
        self._templates: dict = {}  # TEMPLATE TYPE name -> parsed field specs (ch6.6)
        self.assocs: dict = {}  # (item-key, indicator-key) -> value
        self.gdecls: dict = {}  # (atom-name, oblist) -> global DECL pattern
        self.oblists: dict = {}  # oblist name -> {atom-name: Atom}
        self.out = sys.stdout  # current output channel (TTY)
        self.input_lines: list = []  # queued input lines (scripted play)
        # characters <TYI> opened from a line source and has not served yet
        # (11.7.7's "input buffer" for a console: RESET empties it)
        self._tyi_chars = ""
        self.input_reader = None  # or a callable () -> str for stdin
        self.scripted = False  # scripted play ends when queue empties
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
        self._any_stepping = 0  # >0 when a PROCESS is 1STEP'd (ch20.7.6)
        self._int_armed = 0  # >0 when interrupt timers are armed (ch21.8)
        self._int_tick = 0  # eval-poll throttle counter
        self._rmon = {}  # ch21.8.9 READ monitors (slot-key -> IHEADER)
        # --- state that was read with getattr(interp, ..., default) only ---
        #
        # Declaring it here is the point: an attribute that exists ONLY as a
        # `getattr(interp, "_x", D)` default is invisible -- you cannot learn
        # what an interpreter holds without grepping the tree -- and nothing
        # stops two call sites choosing DIFFERENT defaults for the same name.
        #
        # Which is not hypothetical.  `_jname` was read as "MDL" by <JNAME>
        # and <XJNAME> (system.py, uppercased) and as "mdl" by IPC (ipc.py,
        # not uppercased), so a default IPC channel could not match a channel
        # named by <JNAME> -- `<JNAME>` said "MDL" and IPC used "mdl".  MDL 55
        # answers "MAIN" for both JNAME and XJNAME, i.e. the era's job name is
        # one uppercase string, not two spellings.  One declaration, one value.
        self._jname = "MDL"  # <JNAME>/<XJNAME> and IPC's job name
        # "___0", the ITS form for a job that has NOT LOGGED IN.  ITS gives
        # such a job the uname `___nnn` (nnn its number) and `.CALL LOGIN`
        # replaces it -- which pymdl models, and which its own LOGIN test
        # quotes: "The uname for the job tree is changed from ___nnn".  Under
        # apsim the era answers "APSIM" because that job IS logged in, so the
        # faithful answer is environmental, and this is the pre-login value.
        #
        # It used to be "player", which is a ZORK notion of a user: the engine
        # had adopted it to suit the game, along with the game's own <GXUNAME>
        # (a tell.mud assembler routine, in neither appendix 2 nor release 55)
        # hardcoded to the same string.  Those live in the game's pymac now,
        # so this is the interpreter's own answer again.
        self._uname = "___0"  # <UNAME>/<XUNAME>, pre-LOGIN
        # A LIST.  The reads default to () but a write does
        # __dict__.setdefault("_int_timers", []) and then assigns into it, so
        # the effective default was mutable.  Declaring the READ default broke
        # timer arming with "'tuple' object does not support item assignment"
        # -- the same mistake as _gc_pending, made first and caught later.
        self._int_timers = []  # armed interrupt timers (ch21.8)
        self._channels = []  # open CHANNELs, for <CHANNELS>/cleanup
        self._decl_stack = []  # active #DECL scopes, for the checker

        # --- ch22 garbage-collector parameters and accounting ---------------
        # BLOAT (22.6) sets the first six; BLOAT-STAT (22.7) reports them.
        # They were read as getattr(interp, "_gc_min", 8192) and the like, so
        # the real GC configuration of this interpreter existed only as
        # literals scattered across system.py.  (This comment was itself
        # mangled by the regex that did the replacing -- a sed over source
        # edits comments too, which is worth remembering for the next batch.)
        self._gc_min = 8192  # words BLOAT guarantees free
        self._gc_plcl = 64  # spare top-level LVAL slots
        self._gc_pglb = 64  # spare global-vector slots
        self._gc_ptyp = 32  # spare TYPE-vector slots
        self._gc_dstk = 4096  # control-stack words
        self._gc_imp = 0  # IMMOVABLE storage: pymdl has none, and
        # BLOAT-STAT says 0 rather than inventing
        # the era's initial size
        self._gc_user_count = 0  # explicit <GC> calls, excluded from the
        # pressure-cause counters as the era does
        self._gc_reclaimed_total = 0  # words the real collector has reclaimed
        self._gc_explicit = False  # inside an explicit <GC>
        # A LIST, not None: the READERS use getattr(..., None) but a WRITER
        # does __dict__.setdefault("_gc_pending", []).append(...), so the
        # effective default was always a list.  Declaring it None from the
        # read side alone broke that append immediately -- the inventory has
        # to look at the WRITES too.
        self._gc_pending = []  # deferred collections
        self._gc_cb = None  # <GC-MON> callback
        self._gc_mon_cb = None
        self._gc_acct_cb = None
        # None until a collection's "start" phase fires.  It was read as
        # getattr(interp, "_gc_t0", _time.monotonic()) -- a COMPUTED default
        # meaning "if no start was recorded, elapsed is ~0".  Said plainly at
        # the read site instead, which is the last getattr-invented default in
        # the engine.
        self._gc_t0 = None  # monotonic clock at the last GC start

        # --- BLOAT-STAT's own running figures (ch22.7) ----------------------
        # Two of these had COMPUTED defaults -- getattr(interp,
        # "_stat_blocks", blocks) means "if there is no previous reading, call
        # the current one previous, so the first delta is 0".  A constant
        # cannot express that, so they are None and the reader asks.  Written
        # out, the first-call case is now visible instead of hiding inside a
        # getattr argument.
        self._stat_blocks = None  # allocated blocks at the last BLOAT-STAT
        self._stat_hiwater = None  # high-water mark of the same
        self._stat_cum = None  # words used since MDL began (USEFRE)
        self._stat_cum_blocks = 0  # the pair _stat_cum is differenced from
        self._stat_cum_reclaimed = 0
        self._stat_tp_hi = 0  # deepest the control stack has gone
        self._stat_p_hi = 0  # deepest the internal (Python) stack has

        # --- the rest of what an interpreter holds --------------------------
        # Declared from each attribute's OBSERVED default, and where a writer
        # MUTATES the value, from what the writer needs.  Getting that backwards
        # broke two earlier batches: _int_timers and _gc_pending were declared
        # () and None from the read side while a setdefault(name, []) writer
        # mutated them.
        #
        # host / job identity and I/O
        self._xuname = None  # <XUNAME> when set apart from <UNAME>
        # the directory OPEN serves files under.  None = NO file serving (READ
        # opens answer #FALSE unless the shipped system library resolves them;
        # PRINT opens buffer to nowhere).  repl.py roots it at the process cwd,
        # mudinq.py honors $PYMDL_FILE_ROOT; an embedder driving Interpreter
        # directly must set it itself.
        self._file_root = None
        self._tty_fd = None  # the pty when one is attached
        self._tty_session = False
        self._active_reader = None  # the reader driving a nested READ
        self._active_chars = None  # ACTIVATE-CHARS set, if any
        self._ipc = None  # the IPC endpoint (ch23)
        self._aborting = False  # unwinding after an abort
        self._depth = 0  # evaluate() nesting, read directly on the hot path
        self._in_handler = 0  # >0 inside an interrupt handler
        self._int_queue = []  # queued interrupts (a WRITER appends)
        self._overflow = True  # arithmetic overflow reported (ch18)
        # DECL / type machinery
        self._binding_decls = {}  # per-BINDING #DECL patterns.  A writer
        # lazily made this with hasattr(); the
        # declaration makes that branch dead, and
        # the dict is there either way
        self._deep_newtypes = False
        self._type_codes = {}  # NEWTYPE -> era type code (a WRITER sets)
        self._loc_objs = {}  # LOCD/LOCL targets (a WRITER sets)
        self._special_check = False  # 14.7.2 compiled-binding simulation
        self._special_mode = None  # <SPECIAL-MODE>
        self._rsubr_link = T.Atom("T")  # <RSUBR-LINK>, on by default
        self._gc_mon = T.False_()  # <GC-MON>
        # library / package loading
        self._lib_cats = []  # library catalogues (a WRITER appends)
        self._package_dirs = None
        self._pymac_dirs = None
        self._pkg_stack = []  # open PACKAGEs (a WRITER appends)
        self._nonpackage_load = 0  # >0 while loading outside any package
        self._datfiles = None
        self._lup = None  # the library-update package
        self._ddt = None  # the superior DDT (ch7.2)
        # SAVE / RESTORE and the resumable evaluator
        self._resumable = False
        # WHICH OPERATING SYSTEM this MDL runs under (new_interpreter's
        # os_name= / PYMDL_OS overrides it).  The default lives HERE, not
        # only in new_interpreter, because install_tty_channels and the
        # channel code are reached by OTHER constructors too -- a bare
        # Interpreter() built by a test harness has no new_interpreter to
        # set it, and reading it as a plain attribute then raised
        # AttributeError (2026-08-29).
        self.os_name = "ITS"
        # hot-path attributes, pre-initialized so eval.py reads them as plain
        # attributes instead of __dict__.get probes (bench_mdl: ~16 dict.gets
        # per MDL apply, a solid slice of them these six; empty/None/False are
        # falsy exactly like the missing key was)
        self._evaltypes = {}
        self._applytypes = {}
        self._in_sysfn = False
        self._hookframe = None
        self._frames = []
        self._current_process = None
        self._rstack = []  # resumable call records (a WRITER appends)
        self._opaque = 0  # >0 inside code a SAVE cannot resume
        self._park_saves = False
        self._saves = {}  # parked worlds by name (a WRITER sets)
        # the PDP-10 compatibility layer
        self._pdp10_m = None  # the one persistent Machine, built lazily
        self._pdp10_budget = 5_000_000  # instruction budget per entry
        # the compile-everything harness
        self._no_pycompile_hook = False
        # interrupt-monitor LVAL flags (ch21.8.9)
        self._rmon_lval = False
        self._wmon_lval = False
        self._wmon = {}  # ch21.8.9 WRITE monitors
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

        gv = {k: v for k, v in self.gvals.items() if not isinstance(v, (T.Subr, T.Fsubr))}
        oblists = {nm: dict(ob.table) for nm, ob in self.oblists.items()}
        # capture the RANDOM generator state (RHI,RLOW) so a restored world resumes
        # the same sequence -- ch11.6: RESTORE replaces the *entire* state (§3.5).
        state = (
            gv,
            self.lvals,
            dict(self.assocs),
            oblists,
            getattr(self, "_rand", None),
            dict(self.gdecls),
        )
        return copy.deepcopy(state)

    def snapshot_with_records(self, records):
        """The ch11.6.2 resumable snapshot: the world AND the pending
        control-stack records, deepcopied as ONE graph so the records'
        forms/values share identity with the snapshot's."""
        import copy

        gv = {k: v for k, v in self.gvals.items() if not isinstance(v, (T.Subr, T.Fsubr))}
        oblists = {nm: dict(ob.table) for nm, ob in self.oblists.items()}
        state = (
            gv,
            self.lvals,
            dict(self.assocs),
            oblists,
            getattr(self, "_rand", None),
            dict(self.gdecls),
        )
        return copy.deepcopy((state, records))

    def restore(self, snap):
        import copy

        gv, lvals, assocs, oblists, rand, gdecls = copy.deepcopy(snap)
        self.gdecls = gdecls
        # keep builtins, replace the game GVALs

        for k in [k for k, v in self.gvals.items() if not isinstance(v, (T.Subr, T.Fsubr))]:
            del self.gvals[k]
        self.gvals.update(gv)
        self.lvals = lvals
        self.lval_procs = {}  # re-tagged lazily; missing = MAIN
        self.lval_ids = {}  # snapshot ids are dead; top-pop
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
        # Whatever <TYI> opened and did not finish belongs to this read: TYI
        # serves one CHARACTER at a time out of a source that hands out lines
        # (see subrs/io.s_tyi), so the rest of that line is still owed here.
        # A remainder that is ONLY the terminator is not a line -- the CR that
        # activated a character read is not itself input -- so that falls
        # through to a fresh line, which is what a terminal would do.
        #
        # A MULTI-character remainder does survive, so a driver answering a
        # character prompt with "no" leaves "o" for the next read.  Measured
        # against the era rather than argued about: it does not bite, because
        # 1977 Zork's RDCOM does <RESET ,INCHAN> every turn and discards
        # exactly that remainder -- the same input discipline that makes the
        # June image refuse a piped script.  Verified across the 06-12, 06-14,
        # 07-01 and 12-15 trees, every answer form, by the zork-player session.
        # The interlock is worth knowing about: a generation whose RDCOM did
        # NOT reset would expose the leftover, and this is where it would come
        # from.
        # _after_input already fired when the line was opened; do not re-fire.
        if self._tyi_chars:
            rest, self._tyi_chars = self._tyi_chars, ""
            if rest.rstrip("\n"):
                return rest[:-1] if rest.endswith("\n") else rest
        if self.input_lines:
            return self._after_input(self.input_lines.pop(0))
        if getattr(self, "_tty_fd", None) is not None:
            # a live character-mode terminal (repl.tty_session): read the line
            # through MDL's own editing -- rubout/^@/^D/^L, TTYECHO-honoring
            # echo via the ECHOPAIRing (manual 1.2, ch11.8).  A nested
            # LISTEN/ERROR level reads ESC-activated forms instead (16.1).
            from .repl import tty_read_form, tty_readline

            if self.__dict__.get("_reading_level"):
                try:
                    return self._after_input(tty_read_form(self))
                except EOFError:
                    raise SystemExit(0)
            if self._int_armed:
                from .subrs.interrupts import on_input_block, on_input_unblock

                on_input_block(self)
                try:
                    line = tty_readline(self)
                except EOFError:
                    raise SystemExit(0)
                finally:
                    on_input_unblock(self)
                return self._after_input(line)
            try:
                return self._after_input(tty_readline(self))
            except EOFError:
                raise SystemExit(0)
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
        raise SystemExit(0)  # end of scripted input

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
        v = self.gvals.get(key, _MISSING)
        if v is _MISSING or is_gunbound(v):
            e = Unbound(f"GVAL of unassigned atom: {name}")
            e.era = ("UNASSIGNED-VARIABLE", name, oblist, "GVAL")
            raise e
        return v

    def gassigned(self, name: str, oblist=None) -> bool:
        v = self.gvals.get((name, oblist), _MISSING)
        return v is not _MISSING and not is_gunbound(v)

    def gbound(self, name: str, oblist=None) -> bool:
        """Whether the ATOM has a global value CELL, assigned or not.  <GDECL>
        makes one without assigning it -- MDL 55 (2026-08-16):
        `<PROG () <GDECL (X) FIX> <GBOUND? X>>` is T while <GASSIGNED? X> is
        #FALSE (), <GLOC X> answers a LOCD, and <IN <GLOC X>> is the cell's
        `#UNBOUND *777777777777*`."""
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

    def _env_index(self, name, threshold, eval_start=None, owner=ANY_OWNER):
        stk = self.lvals.get(name)
        if not stk:
            return -1
        frames = self.lval_frames.get(name)
        for i in range(len(stk) - 1, -1, -1):
            fs = self._fseq(frames[i] if frames and i < len(frames) else None)
            in_env = fs <= threshold and (
                owner is ANY_OWNER
                or not self._multiproc
                or self._owner_ok(self._binding_owner(name, i), owner)
            )
            if in_env or (eval_start is not None and fs > eval_start):
                return i
        return -1

    def _now_seq(self):
        return _SEQ[0]

    # -- per-PROCESS binding visibility (ch20) ------------------------------
    def _cur_proc(self):
        return self.__dict__.get("_current_process")

    def _owner_ok(self, owner, proc):
        """Is a binding made by `owner` visible to `proc`?  None stands for
        MAIN on either side (made before the process machinery existed)."""
        if owner is proc:
            return True
        main = self.__dict__.get("_main_process")
        if owner is None:
            return proc is None or proc is main
        return owner is main and proc is None

    def _binding_owner(self, name, i):
        owners = self.lval_procs.get(name)
        return owners[i] if owners and i < len(owners) else None

    def _proc_index(self, name, proc):
        """Topmost binding of `name` visible to `proc`, or -1."""
        stk = self.lvals.get(name)
        if not stk:
            return -1
        for i in range(len(stk) - 1, -1, -1):
            if self._owner_ok(self._binding_owner(name, i), proc):
                return i
        return -1

    def _push_owner(self, name, proc):
        owners = self.lval_procs.setdefault(name, [])
        stk = self.lvals.get(name) or []
        while len(owners) < len(stk) - 1:  # pad legacy entries: None = MAIN
            owners.append(None)
        owners.append(proc)

    def _binder_frame(self):
        """The innermost frame that BINDS: a FUNCTION's (hidden) Activation
        or a PROG/REPEAT/BIND application frame -- skipping the EVAL and
        SUBR frames stacked above it (ch16 control stack)."""
        fr = self.__dict__.get("_frames")
        if not fr:
            return None
        for act in reversed(fr):
            if act.hidden:
                return act
            f = act.funct
            if f is not None and getattr(f, "name", None) in _BINDER_FRAMES:
                return act
        return None

    def _specialty_ok(self, name, i):
        """14.7.2 SPECIAL checking: a compiled FUNCTION could only see its own
        bindings (stack slots) and SPECIAL ones (value cells), so under
        SPECIAL-CHECK a dynamic reference -- one that resolves to a binding made
        by a DIFFERENT function invocation (or at top level) -- requires the
        binding to be SPECIAL: declared so in its binder's #DECL, or by the
        SPECIAL-MODE default."""
        frames = self.lval_frames.get(name)
        F = frames[i] if frames and i < len(frames) else None
        cur = self._binder_frame()
        if F is cur:
            return True  # same invocation (or both top level): lexical
        pat = None
        decls = getattr(F, "_decls", None) if F is not None else None
        if decls:
            pat = decls.get(name)
        if isinstance(pat, T.Form) and pat.items and isinstance(pat.items[0], T.Atom):
            h = pat.items[0].name
            if h == "SPECIAL":
                return True
            if h == "UNSPECIAL":
                return False
        sm = self.__dict__.get("_special_mode")
        return sm is not None and getattr(sm, "name", "") == "SPECIAL"

    # -- locals (dynamic) ---------------------------------------------------
    def _no_lval(self, name, bound):
        """The error for an LVAL that cannot be read.  ch9.1 keeps the two
        states apart -- BOUND? "returns T if its argument is currently bound via
        an argument LIST or has ever been SET", while ASSIGNED? "will return
        #FALSE () if its argument is EITHER unassigned OR unbound" -- and
        appendix 4 names them separately.  An "AUX"/"OPTIONAL" variable with no
        default is BOUND and UNASSIGNED, so reading it is UNASSIGNED-VARIABLE,
        not UNBOUND-VARIABLE; MAPGEN's PUSH-STRUCS reaches exactly that state."""
        kind = "unassigned" if bound else "unbound"
        e = Unbound(f"LVAL of {kind} atom: {name}")
        e.era = ("UNASSIGNED-VARIABLE" if bound else "UNBOUND-VARIABLE", name, None, "LVAL")
        return e

    def lval(self, name: str) -> T.Object:
        """The local value of *name*.

        KEYED BY NAME, WHERE THE ERA KEYS BY ATOM IDENTITY.  `gvals` are
        (name, oblist) pairs and match MDL 55; `lvals` is a dict of bare-name
        stacks, so FOO and FOO!-INTERRUPTS -- two different ATOMs on the 55 --
        share one local value cell.  Measured 2026-08-30: after <SET FOO 1>
        and <SET FOO!-INTERRUPTS 2>, the era answers .FOO 1 and
        .FOO!-INTERRUPTS 2; here both answer 2, so a bare read can return the
        other atom's value, and a name bound only under the other oblist reads
        as bound where the era says UNBOUND-VARIABLE.
        (tests/test_control_bindings.py holds the era's answers as a strict
        xfail; era-code exposure is nil -- 0 sites in 109 vendored files.)

        THE ERA GETS THIS RIGHT, and the same probe shows it across a BLOCK.
        MDL 55, after <BLOCK (,OB <ROOT>)> <SET ZZ 5> <ENDBLOCK>:

            .ZZ          *ERROR* UNBOUND-VARIABLE ZZ LVAL     (we answer 5)
            .ZZ!-TESTOB  5                                    (we answer 5)

        Leaving the block, bare ZZ is a DIFFERENT atom and is unbound, while
        the qualified one still holds its value.  We conflate them.

        ATTEMPTED AND REVERTED, 2026-08-30: keying the cell by the atom's
        QUALIFIED name ("FOO", "FOO!-INTERRUPTS") -- a string, so snapshots and
        monitors stay untouched -- made every measured row match, and broke 169
        tests.  MY FIRST DIAGNOSIS OF THAT WAS WRONG, and is corrected here: I
        wrote that `Atom.oblist` is not a stable identity, but a package's
        parameter atom and its body reference DO agree (both ITESTPKG for
        <PACKAGE "TESTPKG"> <DEFINE FOO (X) <+ .X 1>>), so identity keying is
        sound for the code that failed.  Instrumenting the misses in a
        throwaway worktree splits them in two:

          FL!-IPKG missing while FL is bound -- a BINDER not yet converted to
            pass its atom.  Ordinary incompleteness; the closure captures, the
            PROG/REPEAT list and LPROG were three such, and there are more.
          20X!-ILIB missing while 20X!-ILIB IS a key in lvals -- the cell
            exists and the lookup still fails, so this one is about
            ENVIRONMENT-threshold visibility (_env_index), not about keys.
            Conflation hid it: one merged stack always had a visible top.

        CARRIED FURTHER, 2026-08-30, and parked with the map drawn.  Converting
        the binders is DONE and it works: SET/LVAL/VALUE, ASSIGNED?/BOUND?, the
        FUNCTION parameter binder (eval._param_parts hands back the ATOM), the
        PROG/REPEAT binding list, BOTH closure-capture branches (the GVAL branch
        replays as a LOCAL, so it needs the key too), the activation name (an
        `_actatom` slot beside `name`, which stays a string for FRAME display),
        LERR and LPROG.  With those, `tools/build_mdllib.py` runs clean.

        What remains is three separable jobs, not one:

          1. pycomp.  Its codegen consumed the parameter name as a str
             (`_pyname` iterates it) and binds by that name, so compiled code
             and the interpreter now key differently -- ~50 of the failures,
             all mechanical.
          2. DECL enforcement, SPECIAL-CHECK (14.7.2) and mudbug's FRAMES walk
             read the same names, and want checking one at a time.
          3. The ENVIRONMENT threshold rule in `_env_index`.  `eval_start` is
             captured BEFORE the eval (control.py's `_now_seq()`), so `fs >
             eval_start` is right as written and relaxing it to `>=` is a mask,
             not a fix -- it makes the build pass, which is exactly why it is
             tempting.  Under conflation the binding landed one frame deeper;
             why it now lands ON the eval frame is the open question, and it
             wants an era measurement rather than an inequality tweak.

        Count, for whoever picks this up: 169 failures at the first attempt,
        125 after the binder conversion and the `>=` diagnostic.  The fix is
        real and reachable; it is a multi-round arc, not an afternoon.

        The live consequence is for pymdl's OWN internals, not era code: bind
        an interpreter atom that lives on a non-default oblist under its FULL
        era name, or name-keying will make the wrong spelling resolve.  That is
        what went wrong with LERR (era name "LERR ", trailing space, on
        INTERRUPTS), bound here as "LERR" until it was measured.
        """
        if self._env_ctx:  # inside <EVAL form env>
            t, es, ow = self._env_ctx[-1]
            i = self._env_index(name, t, es, owner=ow)
            if i >= 0 and self.lvals[name][i] is not UNASSIGNED:
                return self.lvals[name][i]
            raise self._no_lval(name, i >= 0)
        stk = self.lvals.get(name)
        if self._multiproc:  # ch20: only our own bindings visible
            i = self._proc_index(name, self._cur_proc())
            if i < 0 or stk[i] is UNASSIGNED:
                raise self._no_lval(name, i >= 0)
            if self.__dict__.get("_special_check") and not self._specialty_ok(name, i):
                raise MDLError(f"SPECIAL-CHECK: dynamic reference to UNSPECIAL {name} (14.7.2)")
            return stk[i]
        if not stk or stk[-1] is UNASSIGNED:
            raise self._no_lval(name, bool(stk))
        if self.__dict__.get("_special_check") and not self._specialty_ok(name, len(stk) - 1):
            raise MDLError(f"SPECIAL-CHECK: dynamic reference to UNSPECIAL {name} (14.7.2)")
        return stk[-1]

    def assigned_dynamic(self, name: str) -> bool:
        """The PDP-10 services' view: the CURRENT dynamic binding, ignoring
        any suspended <EVAL form env> context on _env_ctx.  Era CASSQ/CILVAL
        read the atom's live value cell -- compiled SYMANA's PROGCHK asked
        <ASSIGNED? PNOD> with the binding up and got NO because a suspended
        interp evaluation's env threshold filtered it out."""
        stk = self.lvals.get(name)
        if self._multiproc:
            i = self._proc_index(name, self._cur_proc())
            return i >= 0 and stk[i] is not UNASSIGNED
        return bool(stk) and stk[-1] is not UNASSIGNED

    def lval_dynamic(self, name: str) -> T.Object:
        """CILVAL's read: the current dynamic binding, _env_ctx ignored."""
        stk = self.lvals.get(name)
        if self._multiproc:
            i = self._proc_index(name, self._cur_proc())
            if i < 0 or stk[i] is UNASSIGNED:
                raise self._no_lval(name, i >= 0)
            return stk[i]
        if not stk or stk[-1] is UNASSIGNED:
            raise self._no_lval(name, bool(stk))
        return stk[-1]

    def assigned(self, name: str) -> bool:
        # bound AND has a value: an "AUX"/"OPTIONAL" var with no default is bound
        # but UNASSIGNED, so <ASSIGNED? X> is false until it is SET (ch.5/9).
        if self._env_ctx:
            t, es, ow = self._env_ctx[-1]
            i = self._env_index(name, t, es, owner=ow)
            return i >= 0 and self.lvals[name][i] is not UNASSIGNED
        stk = self.lvals.get(name)
        if self._multiproc:
            i = self._proc_index(name, self._cur_proc())
            return i >= 0 and stk[i] is not UNASSIGNED
        return bool(stk) and stk[-1] is not UNASSIGNED

    # env-arg variants (<LVAL a E>, <SET a v E>, ...): threshold-only resolution.
    def lval_in_env(self, name, threshold, owner=ANY_OWNER):
        i = self._env_index(name, threshold, owner=owner)
        if i < 0 or self.lvals[name][i] is UNASSIGNED:
            raise self._no_lval(name, i >= 0)
        return self.lvals[name][i]

    def set_in_env(self, name, value, threshold, owner=ANY_OWNER):
        i = self._env_index(name, threshold, owner=owner)
        if i < 0:
            if self._multiproc and owner is not ANY_OWNER:
                # unbound in that world: a cell local to the TARGET process
                stk = self.lvals.setdefault(name, [])
                stk.append(value)
                self.lval_frames.setdefault(name, []).append(None)
                self._push_owner(name, owner)
                self._push_lval_id(name, len(stk), None)
                return value
            return self.set_lval(name, value)  # not bound in E: lenient top-level SET
        self.lvals[name][i] = value
        return value

    def assigned_in_env(self, name, threshold, owner=ANY_OWNER):
        i = self._env_index(name, threshold, owner=owner)
        return i >= 0 and self.lvals[name][i] is not UNASSIGNED

    def bound_in_env(self, name, threshold, owner=ANY_OWNER):
        return self._env_index(name, threshold, owner=owner) >= 0

    def unbind_in_env(self, name, threshold, owner=ANY_OWNER):
        i = self._env_index(name, threshold, owner=owner)
        if i >= 0:
            self.lvals[name][i] = UNASSIGNED

    def set_lval(self, name: str, value: T.Object) -> T.Object:
        stk = self.lvals.get(name)
        if stk:
            if self._multiproc:
                proc = self._cur_proc()
                i = self._proc_index(name, proc)
                if i >= 0:
                    stk[i] = value  # our own binding
                else:  # none of ours: a process-local cell
                    stk.append(value)
                    self.lval_frames.setdefault(name, []).append(None)
                    self._push_owner(name, proc)
                    self._push_lval_id(name, len(stk), None)
                return value
            stk[-1] = value  # replace in place; binding frame unchanged
        else:
            self.lvals[name] = [value]  # lenient top-level SET (no frame)
            self.lval_frames[name] = [None]
            self.lval_procs[name] = [self._cur_proc()]
            self.lval_ids[name] = [None]
        return value

    def bind(self, name: str, value: T.Object):
        """Push a binding; returns an id for PRECISE unbinding.  The era
        keeps interpreter bindings and compiled SPECBINDs on separate
        stacks, so a CLOSURE's capture-unbind can never take a SPECBIND
        made after it.  Our single per-name stack conflates them: an
        unbind by NAME pops whatever is newest -- which took the
        machine's PNOD binding out from under SYMANA's PROGCHK.  Callers
        that interleave with machine bindings unbind by id instead."""
        stk = self.lvals.setdefault(name, [])
        stk.append(value)
        frames = self.__dict__.get("_frames")
        self.lval_frames.setdefault(name, []).append(frames[-1] if frames else None)
        self._push_owner(name, self._cur_proc())
        bid = self._bind_seq = self.__dict__.get("_bind_seq", 0) + 1
        self._push_lval_id(name, len(stk), bid)
        return bid

    def _push_lval_id(self, name, depth, bid):
        """Keep lval_ids POSITIONALLY aligned with the lvals stack: pad the
        front with None for entries pushed before id-tracking (snapshot
        restores, legacy pushes), then append this binding's id."""
        ids = self.lval_ids.setdefault(name, [])
        if len(ids) < depth - 1:
            ids[0:0] = [None] * (depth - 1 - len(ids))
        ids.append(bid)

    def unbind(self, name: str, bid=None) -> None:
        stk = self.lvals.get(name)
        if not stk:
            return
        ids = self.lval_ids.setdefault(name, [])
        if len(ids) < len(stk):
            ids[0:0] = [None] * (len(stk) - len(ids))
        i = len(stk) - 1
        if bid is not None and bid in ids:
            i = ids.index(bid)
        fr = self.lval_frames.get(name)
        if fr and len(fr) > i:
            del fr[i]
        ow = self.lval_procs.get(name)
        if ow and len(ow) >= len(stk) and len(ow) > i:
            del ow[i]
        if len(ids) > i:
            del ids[i]
        del stk[i]

    # -- form-head value: GVAL then LVAL ------------------------------------
    def head_value(self, name: str, oblist=None) -> T.Object:
        key = (name, oblist)
        if key in self.gvals:
            return self.gvals[key]
        stk = self.lvals.get(name)
        if stk:
            if self._env_ctx:  # form evaluated in an ENVIRONMENT
                t, es, ow = self._env_ctx[-1]
                i = self._env_index(name, t, es, owner=ow)
                if i >= 0:
                    return self.lvals[name][i]
            elif self._multiproc:
                i = self._proc_index(name, self._cur_proc())
                if i >= 0:
                    return stk[i]
            else:
                return stk[-1]
        if name in _COMPILER_DIRECTIVES:
            raise Unbound(
                f"{name}: pymdl has no code-generating compiler/assembler -- it "
                f"interprets MDL source directly (MDL-environment manual ch5/ch7). "
                f'<USE "COMPILE"> loads the ch5.1.1 interface (COMPILE / '
                f"FILE-COMPILE / FCOMP / STATUS) producing RSUBRs whose code is "
                f"the interpreted FUNCTION.  Either way the corpus's `<LOOKUP "
                f'"COMPILE" <ROOT>>` compile-mode gate correctly stays #FALSE.'
            )
        raise Unbound(f"undefined function / unassigned atom: {name}")
