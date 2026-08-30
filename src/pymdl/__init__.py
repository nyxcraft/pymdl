"""pymdl — an MDL (MUDDLE) interpreter in Python.

Phases 1-2: reader, type system, printer (round-trip), the evaluator, and the
core SUBR/FSUBR set.  Builtin breadth, DECL, and game loading come later.
"""

from . import types
from .env import Interpreter, MDLError
from .eval import apply_evaluated, evaluate
from .loader import LoadReport, load_source
from .printer import princ, set_print_limit, unparse
from .reader import Reader, ReadError, read, read_all
from .subrs import register_all
from .subrs.system import seed_random


def install_tty_channels(interp) -> None:
    """Give ``interp`` the era's console CHANNELs, as ,OUTCHAN/,INCHAN and
    as the matching LVALs.

    Extracted from new_interpreter so that OTHER constructors can have real
    channels too.  tests/mdlload._new_core_interpreter used a dummy
    30-slot zero VECTOR here, and an assembled era routine that writes with
    <*CALL SIOT> wrote into it and vanished -- June 1977 TELL assembled to a
    working RSUBR and printed nothing at all.  A CHANNEL is not a shape to
    approximate; the contents below are the 55's own.
    """

    # TTY channels + I/O buffers (minimal structures; the primitives use stdio).
    # INCHAN is offset so <BACK ,INCHAN> works; both have room for field pokes.
    # the era's shape (11.2.8): elements -1 (transcript LIST) and 0 (device
    # info) sit below the visible 1..19, so the object is a view at offset 2
    def _tty_chan(number, mode, device_info):
        """A terminal CHANNEL with the 55's own contents (11.2.8).  MDL 55,
        2026-08-16: ,OUTCHAN is
        [1 "PRINT" "INPUT" ">" "TTY" " " "INPUT" ">" "TTY" " " 65 <instr>
         80 3 24 17 967 10 ""] and ,INCHAN the same through element 10 with
        channel number 2 -- 19 elements, over a 21-element store whose two
        hidden cells are the transcript LIST (-1) and device info (0)."""
        st = [types.List([]), device_info] + [types.Fix(0) for _ in range(19)]
        ch = types.Vector(st).view(2).chtype("CHANNEL")
        ch.set(1, types.Fix(number))  # 0 only for internal/closed
        ch.set(2, types.String(mode))
        # ch11.2.8: the second name follows the SYSTEM's default -- ">" (the
        # newest version) on ITS, "MUD" on Tenex/TOPS-20.  MDL 105 itself
        # answers "MUD" in all four of the console channels' name slots
        # (2026-08-29).
        _fn2 = ">" if interp.os_name == "ITS" else "MUD"
        for i, part in ((3, "INPUT"), (4, _fn2), (5, "TTY"), (6, " ")):
            ch.set(i, types.String(part))  # the name arguments ...
            ch.set(i + 4, types.String(part))  # ... and the resolved names
        ch.set(18, types.Fix(10))  # radix for FIX conversion
        ch.set(19, types.String(""))  # buffer / internal sink
        return ch

    def _lose(v=0):
        return types.Fix(v).chtype("LOSE")  # an uninitialized era word

    # ch11.2.8: slot 1 is "the channel number (ITS) or JFN (Tenex and
    # Tops-20)".  The era's console JFNs are the standard TOPS-20 primary
    # ones -- MDL 105 answers 65 for OUTCHAN and 64 for INCHAN, i.e.
    # .PRIOU (0o101) and .PRIIN (0o100) -- where the ITS side numbers its
    # channels 1 and 2 (appendix 5).
    _its = interp.os_name == "ITS"
    outchan = _tty_chan(1 if _its else 0o101, "PRINT", _lose())
    # ch11.2.8.1: a console output CHANNEL carries the terminal's geometry --
    # slot 13 chars-per-line, slot 15 lines-per-page (MEND sizes its display
    # from ,OUTCHAN's; PP/DEBUGR wrap on 13).  Headless default: a glass tty.
    outchan.set(13, types.Fix(80))
    outchan.set(15, types.Fix(24))
    # INCHAN's element 0 is the device-information cell (11.2.8): on the 55 a
    # 31-element UVECTOR of LOSE words whose element 6 is #LOSE *33* -- which
    # is the 27 Zork's nrooms writes there, <PUT <1 <BACK ,INCHAN>> 6 #LOSE 27>
    _devinfo = types.Uvector([_lose() for _ in range(31)])
    _devinfo.set(6, _lose(27))
    inchan = _tty_chan(2 if _its else 0o100, "READ", _devinfo)
    # slot 16 of an INPUT channel is the "queue of buffers for input from a
    # terminal" -- a LIST (empty at rest on the 55), not a FIX
    inchan.set(16, types.List([]))
    interp.setg("OUTCHAN", outchan)
    interp.setg("INCHAN", inchan)
    inchan._echopair = outchan  # ch11.8.1: INCHAN echoes to OUTCHAN (as LISTEN does)
    # MDL's listener also binds OUTCHAN/INCHAN as LVALs (the current channels):
    # `.OUTCHAN` is read by tools (PPRINT/FINDATOM/...) and COLUMN's `<14 .OUTCHAN>`.
    # appendix 5: <SET OUTCHAN <SETG OUTCHAN ...>> -- the SAME channel object
    # in both cells (the 55: <==? .OUTCHAN ,OUTCHAN> is T), INCHAN alike
    interp.set_lval("OUTCHAN", outchan)
    interp.set_lval("INCHAN", inchan)


def new_interpreter(
    send_wait_timeout=None, daemons=None, demsig_strict=False, os_name=None
) -> Interpreter:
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
    import os as _os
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
    # WHICH OPERATING SYSTEM THIS MDL RUNS UNDER -- the v55/v105 personality
    # switch (os_name= here, or PYMDL_OS=its|tenex|tops20; default ITS, the
    # machine the era compiler's output was built for -- the OS analogue of
    # pdp10.Machine.cpu_ka).  THE ERA'S OWN TEST IS THE VERSION NUMBER:
    # grload SETGs TENEX? to <G? ,MUDDLE 100> and critic branches on it, so
    # MUDDLE = 55 vs 105 IS the switch as era code observes it, and no other
    # global flag exists to set.  The manual's documented splits (the vendored
    # May-1979 55/105 edition) hang off interp.os_name at their sites:
    #   ch11: FN2 default ">" vs version(Tenex)/generation(TOPS-20);
    #         "DSK: INPUT.MUD"-form default filespecs; CHANNEL slot 1 is a
    #         channel number (ITS) or a JFN; SAVE crash-protection by rename
    #         vs by version number; the EOF convention; NETS; OPEN of a
    #         socket number (Tenex/T20 only).
    #   ch21: ACTIVATE-CHARS is Tenex/T20-only (appendix 5's one marked
    #         line); the ITS-only interrupt classes (IPC, the slow-clock
    #         CLOCK, ITS-delivered signals); MPV-class interrupts go to the
    #         superior on Tenex/T20.
    #   ch23: XUNAME==UNAME and XJNAME==JNAME on Tenex/T20 (SETNM); LOGOUT
    #         is a ^C-equivalent there; <QUIT fix> passes the FIX to the
    #         superior on TOPS-20.
    #   ch01/app5: init file "MUDDLE INIT" (ITS) vs MUDDLE.INIT; the listen
    #         quit character is ^G on ITS and ^A on Tenex.
    # ROUND 1 (2026-08-28) installs the switch, the version stamp and the
    # boot-time splits, changing NOTHING in the default (ITS) personality;
    # the per-site splits land as the TOPS-20 oracle validates them.
    # (The oblist-identity blocker the version flip once had is fixed in
    # subrs/oblist.oblist_named_by.)
    _osn = (os_name or _os.environ.get("PYMDL_OS") or "ITS").upper().replace("-", "")
    if _osn not in ("ITS", "TENEX", "TOPS20"):
        raise ValueError("PYMDL_OS/os_name must be its, tenex or tops20, not %r" % _osn)
    interp.os_name = _osn
    interp.setg("MUDDLE", types.Fix(55 if _osn == "ITS" else 105))
    # the standard OBLISTs, plus the game-vocabulary OBLISTs the constructors
    # reference via ,WORDS / ,ACTIONS / ... (the original created these in its
    # init/prelude, not in the game source).
    from .subrs.oblist import get_oblist, intern_builtins

    get_oblist(interp, "ROOT")
    get_oblist(interp, "INITIAL")
    intern_builtins(interp)  # SUBRs/FSUBRs live in ROOT (the path's end)
    if interp.os_name == "ITS":
        # ACTIVATE-CHARS is a Tenex/TOPS-20 SUBR only (appendix 2's one
        # marked entry; appendix 5's one marked line): the v55 simply does
        # not have it, so the ITS personality unassigns what register_all
        # installed.  The atom stays interned -- an era program that names
        # it gets UNBOUND-VARIABLE, exactly as on the 55.
        for _k in [k for k in interp.gvals if k[0] == "ACTIVATE-CHARS"]:
            interp.gvals.pop(_k, None)
    # the reader's OBLIST path is the LVAL of OBLIST (.OBLIST): default user oblist
    # then ROOT; <BLOCK> rebinds it.  Bare atoms read during loading resolve along
    # this path (first match) or intern into its first oblist.
    interp.bind("OBLIST", types.List([get_oblist(interp, "INITIAL"), get_oblist(interp, "ROOT")]))
    # NOT pre-created: the game's own source makes these, with ITS bucket
    # counts -- np.168 does <SETG WORDS <OR <GET WORDS OBLIST> <MOBLIST WORDS
    # 23>>> and mazer <MOBLIST FLAG 17>.  Handing it a 13-bucket oblist first
    # wins the <OR> and silently changes them (and a fresh 55 has no such GVAL).
    # ,ROOM-OBL / ,OBJECT-OBL are the game's too (np.168: <SETG OBJECT-OBL <OR
    # <GET OBJECTS OBLIST> <MOBLIST OBJECTS 23>>>), so they are not boot state
    # either -- a fresh 55 answers #FALSE to <GASSIGNED? ROOM-OBL>.
    # constructors do <GET <atom> OBLIST>; associate each named atom with its OBLIST.
    # Also the reverse, <GET oblist OBLIST> -> name ATOM, which L-OBL / L-PATH use
    # to report an atom's home OBLIST (ch15.2.2).
    from .subrs.assoc import putprop

    obl = types.Atom("OBLIST")
    # RSUBRS is one of the 55's own boot OBLISTs (ch19: where compiled RSUBRs
    # intern their names) -- walking <ROOT> on the 55 for every ATOM with an
    # OBLIST property lists it, 13 buckets, alongside PACKAGE/RPACKAGE/USE-DATUM
    from .reader import _intern

    root_ob = get_oblist(interp, "ROOT")
    for nm in ("INITIAL", "ROOT", "PACKAGE", "RSUBRS"):
        ob = get_oblist(interp, nm)
        name_atom = _intern(root_ob, nm)  # the OBLIST's name lives on ROOT
        putprop(interp, name_atom, obl, ob)
        putprop(interp, ob, obl, name_atom)

    install_tty_channels(interp)
    # NOT pre-assigned: INBUF, READER-STRING, TELL-FLAG, PARSE-WON, ALT-FLAG.
    # The 55 answers <GASSIGNED? INBUF> #FALSE (2026-08-16) -- these are the
    # GAME's globals and the game's own load sets them
    # (zork/versions._new_core_interpreter, and the era source's own SETGs),
    # exactly as with the game-vocabulary OBLISTs the boot stopped pre-making.
    # A boot that assigns them answers T to a program testing whether it is
    # the first time through.
    #
    # ,NULL is the ATOM whose PNAME is a single rubout (the 55:
    # <SPNAME ,NULL> is <ASCII 127>; PPRINT returns it, the game's CONTIN
    # returns it -- the listener echoes an invisible character).  The atom is
    # made here; the assignment waits for the seam in _assign_null.
    from .subrs.oblist import get_oblist as _gob

    _root = _gob(interp, "ROOT")
    _null = _root.table.get("\x7f")
    if _null is None:
        _null = _root.table["\x7f"] = types.Atom("\x7f", None)
    from .subrs.oblist import populate_decl_keywords, populate_errors

    populate_errors(interp)  # appendix-4 names in the ERRORS oblist
    populate_decl_keywords(interp)  # ANY/STRUCTURED/... shared from ROOT
    from .subrs.nlibdb import populate_subr_addresses

    populate_subr_addresses(interp)  # a SUBR's data part is its address
    from .subrs.process import _init as _proc_init

    _proc_init(interp)  # THIS-PROCESS = <MAIN> (appendix-5)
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
        from . import eval as _ev0
        from .reader import Reader as _Rdr

        _forms = ['<ON "CHAR" ,QUITTER 8 0 ,INCHAN>']
        if interp.os_name == "ITS":
            # the "IPC" handler is ITS-only (ch21.10, appendix 5); a Tenex
            # or TOPS-20 MDL has no IPC device to arm
            _forms.append('<ON "IPC" ,IPC-HANDLER 1>')
        for _form in _forms:
            _ev0.evaluate(interp, _Rdr(_form, interp).read())
    except Exception:
        pass
    # load the authentic MDL package system (PACKAGE/ENTRY/USE/...) over the
    # bootstrap Python builtins; falls back to the builtins if it can't load
    from .pkgsys import install_package_system

    install_package_system(interp, after_npck=lambda ip: _assign_null(ip, _null))
    _intern_boot_globals(interp)
    _preload_environment(interp)
    return interp


def _preload_environment(interp) -> None:
    """Load PP and EDIT and put their oblists on the read path, as the 55's own
    image has them.

    `ts.mud55` is a SAVEd environment, not a bare interpreter: MDL 55
    (2026-08-16) answers `<LENGTH .OBLIST>` 4, and
    `<MAPF ,LIST <FUNCTION (O) <GET .O OBLIST>> .OBLIST>`
    `(INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE)` with bucket counts
    `(151 317 19 19)`.  pymdl used to boot bare and autoload both on demand,
    which left `.OBLIST` 2 long and ROOT 24 atoms short of the image's 455.

    Costs about 0.2s of a 0.6s boot.  Resilient: a failure here leaves a
    working bare interpreter rather than no interpreter, and the on-demand
    autoload (pkgsys._dynamic_load) still covers PPRINT/EDIT if it does."""
    try:
        from . import eval as _ev1
        from .mudbug import load_tool
        from .reader import Reader as _Rdr

        out, interp.out = getattr(interp, "out", None), None  # no /PP /FR& at boot
        try:
            for tool in ("PP", "EDIT"):
                load_tool(interp, tool)
            _ev1.evaluate(interp, _Rdr('<USE "PP" "EDIT">', interp).read())
        finally:
            interp.out = out
    except Exception:
        pass


def _assign_null(interp, null_atom) -> None:
    """Assign ,NULL -- the ATOM whose PNAME is a single rubout (the 55:
    <SPNAME ,NULL> is <ASCII 127>; PPRINT returns it, the game's CONTIN returns
    it, and the listener echoes an invisible character).

    BETWEEN npck and nl.2, because the era's order is the behaviour, and this
    is the seam it runs through.

    npck line 456 is `<SETG NULL-OBLIST <MOBLIST NULL 1>>`, inside its
    <BLOCK (<MOBLIST IPKG!-PKG!-PACKAGE 23> ...)>.  Nothing has defined NULL
    when that runs, so the era's read interns it in IPKG and the OBLIST
    association lands THERE; ROOT's NULL arrives later, from the PP package's
    ENTRY list, with no association -- which is why the 55 answers
    <GETPROP NULL OBLIST> #FALSE.  Assigning ,NULL before npck made its read
    resolve to the global instead (a known global resolves in the default
    namespace whenever ROOT is on the path), and the top-level NULL came out
    naming an OBLIST.

    nl.2 needs the other side of the same seam: <L-PATH> ends `,NULL`, so by
    then NULL must be the assigned global -- in the era because PP is loaded
    by that point, here because this runs first."""
    interp.setg("NULL", null_atom)


# Boot globals whose ATOM the 55 has interned in ROOT.  pymdl keys a GVAL by
# (pname, oblist), so a <SETG> can leave a global assigned with its atom in no
# oblist at all -- and the 55 has no such thing: measured on the image,
# <GET <OBLIST? INCHAN> OBLIST> (and OUTCHAN/SNM/THIS-PROCESS/NULL-OBLIST/
# L-NOISY/NULL) is ROOT where pymdl answered #FALSE.
#
# It is not only a printed difference.  npck's DO-ENTRY moves an ENTRY name
# from the package oblist to <2 .OBLIST> and errors when the name is interned
# anywhere ELSE -- and an atom in NO oblist fails both tests, so <USE "PP">
# stopped with ENTRY NULL ALREADY-USED-ELSEWHERE.  In the interactive listener
# (which turns an error into a nested LISTEN rather than a Python exception the
# resilient loader can skip) that left PPRINT undefined at level 2.
_BOOT_ROOT_GLOBALS = (
    "INCHAN",
    "OUTCHAN",
    "NULL",
    "NULL-OBLIST",
    "SNM",
    "THIS-PROCESS",
    # the §4.1 loader switches, set by pkgsys's scaffold
    "L-ALWAYS-INQUIRE",
    "L-NO-DEFER",
    "L-NOISY",
    "L-SEARCH-PATH",
    "L-TRANSLATIONS",
    "L-USE-DATFILE",
)


# Atoms the 55's ROOT holds that pymdl made only as VALUES.  The same class as
# _BOOT_ROOT_GLOBALS -- pymdl can hand back an ATOM without interning it, which
# MDL cannot -- but found by DIFFING the two ROOTs rather than by chasing a
# banner, which only became possible once PP and EDIT load on both sides
# (round 31).  Measured 2026-08-17: <GET <OBLIST? RUNNING> OBLIST> is ROOT on
# the image and INITIAL here, and so for all 45.
#
# They are the process states STATE answers, the DECL keywords, the reader's
# tables, the loader/GLUE names, and COMMENT/TENEX?/Z.  Interning changes what
# a bare READ resolves to -- round 12's lesson, where pre-creating the game's
# vocabulary OBLISTs won an <OR> the game meant to win itself -- so the three
# gates, not the list, are the argument that it is safe.
_BOOT_ROOT_ATOMS = (
    "AGC-FLAG",
    "BLOCKED",
    "BOOLEAN",
    "BREAKER",
    "BYTES1",
    "CALLER",
    "COMMENT",
    "CORE-BLOCK",
    "DEAD",
    "DEV",
    "ELSE",
    "EVAL-WHEN",
    "EXPFLOAD",
    "EXPSPLICE",
    "FEATURE?",
    "FEATURES",
    "GLUE",
    "GROUP-DUMP",
    "GROUP-LOAD",
    "INTERNAL-RSUBR",
    "INTERNAL-RSUBR-TABLE",
    "INTERNAL-TYPE",
    "INTERRUPT-HANDLER",
    "KEEP-FIXUPS",
    "L-INS",
    "L-OUTS",
    "LAST-OUT",
    "NM1",
    "NM2",
    "OPT",
    "OPTIONAL",
    "PAGE-FIND",
    "PAGE-GIVE",
    "PARSE-STRING",
    "PARSE-TABLE",
    "PGLUE",
    "PURE-PAGE-LOADER",
    "READ-TABLE",
    "REDEFINE",
    "RESUMABLE",
    "RUNABLE",
    "RUNNING",
    "TENEX?",
    "TO",
    "Z",
)


def _intern_boot_globals(interp) -> None:
    """Give each `_BOOT_ROOT_GLOBALS` name its ROOT atom, as the 55 has.  ROOT is
    a default oblist, so the atom's oblist tag stays None and the existing
    (pname, None) GVAL keeps resolving to it."""
    from .reader import _intern
    from .subrs.oblist import get_oblist

    root_ob = get_oblist(interp, "ROOT")
    for name in _BOOT_ROOT_GLOBALS + _BOOT_ROOT_ATOMS:
        _intern(root_ob, name)


def evaluate_str(text: str, interp: Interpreter | None = None):
    """Read and evaluate every object in ``text``; return the last value.

    Reads interp-aware and one-form-at-a-time (read one, evaluate it, then read
    the next), so read-time ``%``/``%%`` see the globals an earlier form defined
    -- MDL's load order (ch17.1.1)."""
    from . import types as T
    from .env import RestoreTransfer
    from .reader import _SKIP

    interp = interp or new_interpreter()
    r = Reader(text, interp)
    result = None
    while not r.at_end():
        obj = r.read()
        if obj is not _SKIP:  # a top-level %%form contributes nothing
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
    "read",
    "read_all",
    "Reader",
    "ReadError",
    "unparse",
    "princ",
    "set_print_limit",
    "Interpreter",
    "MDLError",
    "evaluate",
    "apply_evaluated",
    "register_all",
    "new_interpreter",
    "evaluate_str",
    "seed_random",
    "load_source",
    "LoadReport",
]
