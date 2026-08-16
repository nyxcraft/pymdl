"""pymdl — an MDL (MUDDLE) interpreter in Python.

Phases 1-2: reader, type system, printer (round-trip), the evaluator, and the
core SUBR/FSUBR set.  Builtin breadth, DECL, and game loading come later.
"""
from . import types
from .reader import read, read_all, Reader, ReadError
from .printer import unparse, princ, set_print_limit
from .env import Interpreter, MDLError
from .eval import evaluate, apply_evaluated
from .subrs import register_all
from .subrs.system import seed_random
from .loader import load_source, LoadReport


def new_interpreter(send_wait_timeout=None, daemons=None,
                    demsig_strict=False) -> Interpreter:
    """A fresh interpreter with all built-in SUBR/FSUBRs installed.

    ``send_wait_timeout`` (seconds) is the host safety knob for <SEND-WAIT>:
    None (default) is faithful -- it blocks until the message is accepted
    (ch23.4.1) -- while a number bounds the wait, after which SEND-WAIT gives up
    and returns #FALSE.  Also settable later via ``interp.send_wait_timeout``.

    ``daemons`` is a name -> callback mapping for <DEMSIG name> (ch23.4.5): each
    callback is a Python callable(interp, name) or an MDL applicable, invoked when
    that daemon is signalled (DEMSIG then returns T).  Also mutable later via
    ``interp.daemons``.

    ``demsig_strict`` (dev aid): when True, <DEMSIG name> for an unregistered
    daemon raises a loud diagnostic instead of the faithful #FALSE, so missing
    host wiring is caught.  Also settable via ``interp.demsig_strict``.
    """
    import sys as _sys
    # our evaluator uses ~7 Python frames per MDL call; give the eval depth
    # guard (eval._MAX_DEPTH) headroom to fire as a clean MDLError before
    # CPython's RecursionError.
    if _sys.getrecursionlimit() < 12000:
        _sys.setrecursionlimit(12000)
    interp = Interpreter()
    interp.send_wait_timeout = send_wait_timeout
    interp.demsig_strict = demsig_strict
    if daemons:
        interp.daemons.update(daemons)
    register_all(interp)
    # version stamp: MDL 55 -- pymdl is the ITS-based emulation (superset of
    # ITS v55 + Tenex v105, LEANING ITS), so version gates like npck/grload's
    # <G? ,MUDDLE 100> take their ITS branches, and the boot's library flows
    # reach the vendored ITS system LIBMUD.  A flow wanting the Tenex
    # personality SETGs its own MUDDLE.  (The oblist-identity blocker this
    # flip once had is fixed in subrs/oblist.oblist_named_by -- see
    # docs/IDEA-mdl55-default-personality.md.)
    interp.setg("MUDDLE", types.Fix(55))
    # the standard OBLISTs, plus the game-vocabulary OBLISTs the constructors
    # reference via ,WORDS / ,ACTIONS / ... (the original created these in its
    # init/prelude, not in the game source).
    from .subrs.oblist import get_oblist, intern_builtins
    get_oblist(interp, "ROOT")
    get_oblist(interp, "INITIAL")
    intern_builtins(interp)             # SUBRs/FSUBRs live in ROOT (the path's end)
    # the reader's OBLIST path is the LVAL of OBLIST (.OBLIST): default user oblist
    # then ROOT; <BLOCK> rebinds it.  Bare atoms read during loading resolve along
    # this path (first match) or intern into its first oblist.
    interp.bind("OBLIST", types.List([get_oblist(interp, "INITIAL"),
                                      get_oblist(interp, "ROOT")]))
    for name in ("WORDS", "ACTIONS", "FLAG",
                 "DIRECTIONS", "BUZZ", "PREPOSITIONS", "PREPS", "ADJECTIVES"):
        interp.setg(name, get_oblist(interp, name))
    # FIND-ROOM/FIND-OBJ insert into ,ROOM-OBL / ,OBJECT-OBL; name those oblists
    # ROOMS / OBJECTS so the interned atoms carry the !-ROOMS / !-OBJECTS
    # trailers the source uses to reference room/object globals.
    interp.setg("ROOM-OBL", get_oblist(interp, "ROOMS"))
    interp.setg("OBJECT-OBL", get_oblist(interp, "OBJECTS"))
    # constructors do <GET <atom> OBLIST>; associate each named atom with its OBLIST.
    # Also the reverse, <GET oblist OBLIST> -> name ATOM, which L-OBL / L-PATH use
    # to report an atom's home OBLIST (ch15.2.2).
    from .subrs.assoc import putprop
    obl = types.Atom("OBLIST")
    for nm in ("INITIAL", "ROOT", "WORDS", "ACTIONS", "FLAG", "PACKAGE",
               "ROOMS", "OBJECTS"):
        ob = get_oblist(interp, nm)
        putprop(interp, types.Atom(nm), obl, ob)
        putprop(interp, ob, obl, types.Atom(nm))
    # TTY channels + I/O buffers (minimal structures; the primitives use stdio).
    # INCHAN is offset so <BACK ,INCHAN> works; both have room for field pokes.
    outchan = types.Vector([types.Fix(0) for _ in range(30)]).chtype("CHANNEL")
    # ch11.2.8.1: a console output CHANNEL carries the terminal's geometry --
    # slot 13 chars-per-line, slot 15 lines-per-page (MEND sizes its display
    # from ,OUTCHAN's; PP/DEBUGR wrap on 13).  Headless default: a glass tty.
    outchan.set(13, types.Fix(79))
    outchan.set(15, types.Fix(24))
    # INCHAN cells are sub-vectors: CONTIN does <PUT <1 <BACK ,INCHAN>> 6 ...>
    inchan = types.Vector([types.Vector([types.Fix(0) for _ in range(40)])
                           for _ in range(30)]).view(3).chtype("CHANNEL")
    interp.setg("OUTCHAN", outchan)
    interp.setg("INCHAN", inchan)
    inchan._echopair = outchan          # ch11.8.1: INCHAN echoes to OUTCHAN (as LISTEN does)
    # MDL's listener also binds OUTCHAN/INCHAN as LVALs (the current channels):
    # `.OUTCHAN` is read by tools (PPRINT/FINDATOM/...) and COLUMN's `<14 .OUTCHAN>`.
    # appendix 5: <SET OUTCHAN <SETG OUTCHAN ...>> -- the SAME channel object
    # in both cells (the 55: <==? .OUTCHAN ,OUTCHAN> is T), INCHAN alike
    interp.set_lval("OUTCHAN", outchan)
    interp.set_lval("INCHAN", inchan)
    interp.setg("INBUF", types.String(" " * 200))
    interp.setg("READER-STRING", types.String(""))
    # runtime globals normally initialised by the environment / first listen.
    # ,NULL is the ATOM whose PNAME is a single rubout, interned in ROOT (the
    # 55: <SPNAME ,NULL> is <ASCII 127>; PPRINT returns it, the game's CONTIN
    # returns it -- the listener echoes an invisible character)
    from .subrs.oblist import get_oblist as _gob
    _root = _gob(interp, "ROOT")
    _null = _root.table.get("\x7f")
    if _null is None:
        _null = _root.table["\x7f"] = types.Atom("\x7f", None)
    interp.setg("NULL", _null)
    interp.setg("TELL-FLAG", types.False_())
    interp.setg("PARSE-WON", types.False_())
    interp.setg("ALT-FLAG", types.False_())
    from .subrs.oblist import populate_errors, populate_decl_keywords
    populate_errors(interp)              # appendix-4 names in the ERRORS oblist
    populate_decl_keywords(interp)       # ANY/STRUCTURED/... shared from ROOT
    from .subrs.nlibdb import populate_subr_addresses
    populate_subr_addresses(interp)      # a SUBR's data part is its address
    from .subrs.process import _init as _proc_init
    _proc_init(interp)                   # THIS-PROCESS = <MAIN> (appendix-5)
    # appendix-5 initial settings.  pymdl models a superset of the v55 (ITS) and
    # v105 (Tenex/TOPS-20) initial states, so we install the version-specific ones
    # from BOTH: SNM (the working sub-name; pymdl serves files under
    # interp._file_root, so an empty sname means the root itself), the all-version
    # ^G/^S/^O "CHAR" quit handler <ON "CHAR" ,QUITTER 8 0 ,INCHAN> (QUITTER is a
    # benign no-op here), and the ITS-only "IPC" handler <ON "IPC" ,IPC-HANDLER 1>
    # (armed for real delivery by <IPC-ON>).  ACTIVATE-CHARS (Tenex/TOPS-20-only)
    # is already ^G^O^S from register_all.
    interp.setg("SNM", types.String(""))
    try:
        from .reader import Reader as _Rdr
        from . import eval as _ev0
        for _form in ('<ON "CHAR" ,QUITTER 8 0 ,INCHAN>', '<ON "IPC" ,IPC-HANDLER 1>'):
            _ev0.evaluate(interp, _Rdr(_form, interp).read())
    except Exception:
        pass
    # load the authentic MDL package system (PACKAGE/ENTRY/USE/...) over the
    # bootstrap Python builtins; falls back to the builtins if it can't load
    from .pkgsys import install_package_system
    install_package_system(interp)
    return interp


def evaluate_str(text: str, interp: Interpreter | None = None):
    """Read and evaluate every object in ``text``; return the last value.

    Reads interp-aware and one-form-at-a-time (read one, evaluate it, then read
    the next), so read-time ``%``/``%%`` see the globals an earlier form defined
    -- MDL's load order (ch17.1.1)."""
    from .reader import _SKIP
    from .env import RestoreTransfer
    from . import types as T
    interp = interp or new_interpreter()
    r = Reader(text, interp)
    result = None
    while not r.at_end():
        obj = r.read()
        if obj is not _SKIP:                 # a top-level %%form contributes nothing
            try:
                result = evaluate(interp, obj)
            except RestoreTransfer:
                # <RESTORE> completed: the transfer's value is "RESTORED" --
                # the restored world's <SAVE> returning again (11.6.2); the
                # rest of THIS text belongs to the discarded world's input
                # stream, so keep reading it against the new state
                result = T.String("RESTORED")
    return result


__all__ = [
    "types",
    "read", "read_all", "Reader", "ReadError",
    "unparse", "princ", "set_print_limit",
    "Interpreter", "MDLError", "evaluate", "apply_evaluated",
    "register_all", "new_interpreter", "evaluate_str", "seed_random",
    "load_source", "LoadReport",
]
