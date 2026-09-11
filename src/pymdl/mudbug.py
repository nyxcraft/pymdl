"""Loader for the vendored MUDBUG development tools (docs/mdl-environment ch3).

MUDBUG is the authentic MDL/MUDDLE development environment (debugger, tracer,
structure editor, pretty-printer, frame inspection, ...) from the PDP-10 ITS
``src/mudbug`` tree.  The sources are vendored, null-stripped, under
``src/pymdl/mdl/mudbug/``; each is a self-contained ``<PACKAGE ...>`` loaded over
the authentic package system (see pkgsys / npck).

These are *development tools*, not needed to run Zork; they are restored so the
ch3 documentation can be exercised against the real code.  ``load_tool`` loads a
tool's package into an interpreter (form by form, resiliently); use it then
``<USE "NAME">`` to bring its ENTRYs into scope.
"""

from __future__ import annotations

import os

from . import eval as _ev
from . import types as T
from .reader import _SKIP, Reader

_MUDBUG = os.path.join(os.path.dirname(__file__), "mdl", "mudbug")


def _tool_path(fname):
    """Where a tool's source lives.  A name containing "/" is relative to the
    PACKAGE root, so a tool can be served from the vendored ITS sources in
    `mdl/libmud/` instead of being copied into `mdl/mudbug/` -- one vendored copy
    of an era file, not two that can drift to different vintages."""
    if "/" in fname:
        return os.path.join(os.path.dirname(__file__), *fname.split("/"))
    return os.path.join(_MUDBUG, fname)


# vendored tool file -> the PACKAGE name it defines
TOOLS = {
    "TRACE": "trace.mud",
    "FINDATOM": "findatom.mud",
    "PP": "pprint.mud",
    "EDIT": "edit.mud",
    "DEBUGR": "debugr.mud",
    "DFL": "dfl.mud",
    "FRMSP": "frmsp.mud",
    "FR&": "frand.mud",
    "UNLINK": "unlink.mud",
    "ENV": "env.mud",
    "PINFO": "pinfo.mud",
    "CRITIC": "critic.mud",
    "GRLOAD": "grload.mud",
    "PURITY": "purity.mud",
    "CLEAN": "clean.mud",
    "UNASSM": "unassm.mud",
    # ch7.2 -- DDT debugging of binary code; vendored from 7005458/mudbug
    # rdb.ur&t39 (9006255's copy is byte-identical)
    "RDB": "rdb.mud",
    # env-manual 3.2/3.7: EDIT's own UC/UM sub-packages and the MONITOR
    # package -- vendored authentic sources (9006255/mprog2 monitr.56 and
    # emonit.udl001; 7005458/mudbug cursor.utt005)
    "CURSOR": "cursor.mud",
    "EMONIT": "emonit.mud",
    "MONITOR": "monitr.mud",
    "NLIB": "nlib.mud",
    # LUP IS THE ERA'S MDL (2026-09-10).  Until then a pymac (pymac/lup.py,
    # over a plain-text catalog library form of pymdl's own) answered <USE
    # "LUP"> and this entry was keyed NLUP, the file's own name, to keep out
    # of its way.  The era package is interpreted MDL that loads and runs
    # here (test_nlib: it WRITES real libraries; tools/build_mdllib.py builds
    # the system library with it), so the pymac was a second LUP over a
    # second library format, and it is gone.  Both keys reach the same file;
    # load_tool folds LUP onto NLUP so the deps and pre-setup below apply.
    # the VINTAGE-MATCHED source: mdl/libmud/nlup.72 is 9006255's (byte-identical
    # to 9006235's), the same tape the rest of the vendored libmud/ comes from.
    # mdl/mudbug/nlup.lup70 was 9006231's older version -- authentic, but a
    # different tape, and missing 72's binary-safe COPY-FILE (a "PRINTB" MODE
    # parameter; 70 copies a library file in TEXT mode).
    "NLUP": "mdl/libmud/nlup.72",
    "LUP": "mdl/libmud/nlup.72",
    # DBMAIN's function library (mdllib/newlf.mud.2, pure MDL): the §4.2.2
    # user functions over the REAL pure-mapping-library databases
    # (MUDSAV;SAV FILE / MUDSAV;FIXUP FILE); loading requires both under the
    # file root.  <USE "DBMAIN"> stays the pymac front.
    "NEWLF": "newlf.mud",
    # era JCL package survives compiled-only (mbprog/jcl.nbin); the stand-in
    # answers as an interactive job with no DDT command line
    "JCL": "jcl.mud",
    # MEND, the earlier stepper-debugger (mudbug/mend.ujmb22, J. Berman;
    # interpreted MDL).  PRISTINE now, machine-code REOPEN and all: the file
    # is the tape's, and the peer that lets its #CODE block go unbuilt is
    # bound in the pre-setup below.  This used to say "see mend.mud.orig",
    # which stopped being true when the edit was reverted and the .orig went.
    "MEND": "mend.mud",
    # the ch6 speed toolchain, all surviving as interpreted MDL:
    # ELMER the gluer (muddle/elmer.ubt149), PDUMP the group-purifier
    # (muddle/pdump.22), the GLUER driver (muddle/gluer.18), SUBRFY
    # (muddle/subrfy.ubtb75), and LIST-HACKS (mprog/lsthck.undr01)
    # the MDL assembler itself (mprog/assem.undr88, <PACKAGE "CODING">):
    # FILE-ASSEMBLE/ASSEMBLE and the ch7.1 source model, interpreted MDL
    "CODING": "coding.mud",
    # the OPCODE table CODING EXTERNALs (muddle/op.ubd047): every PDP-10
    # mnemonic as an OPCODE word on the OP oblist
    "OP": "op.mud",
    "GLUE": "glue.mud",
    "PDUMP": "pdump.mud",
    "GLUER": "gluer.mud",
    "SUBRFY": "subrfy.mud",
    "LIST-HACKS": "lsthck.mud",
    # the era TTY package survives as MDL assembler over ITS .CALLs
    # (mprog/tty.udl027); the stand-in answers as a glass console
    "TTY": "tty.mud",
}

# tools that need another tool loaded first (LUP runs on the LIB package)
_PRE_TOOLS = {
    "NLUP": ("NLIB",),
    "CURSOR": ("PP", "EDIT"),  # <USE-TOTAL "EDIT">
    "EMONIT": ("PP", "EDIT", "MONITOR"),
    "SUBRFY": ("OP", "PURITY"),
}

# Atoms a tool RENTRYs to ROOT that pymdl pre-defines as placeholder builtins:
# clear them (from ROOT and the GVAL table) before loading so the package's
# ENTRY can re-home its own definition cleanly instead of hitting
# ALREADY-USED-ELSEWHERE.  FR& supplies the real abbreviating &/&1 (ch3.1.3),
# superseding the minimal builtins; <USE "PP"> means PP must be loaded first.
_PRE_CLEAR = {
    "FR&": ("&", "&1"),
    # the LIB package defines its own GET-NAME (a db-entry accessor);
    # the ROOT host builtin of that name must not poison its ENTRY
    "NLIB": ("GET-NAME",),
}

# MDL forms to evaluate before loading a tool, to provide environment state the
# package expects to already exist.  DEBUGR reads <GET ,INCHAN INTERRUPT> -- the
# input channel's interrupt IHEADER, which in MDL exists from when the channel
# was opened; create it (a "CHAR" interrupt on INCHAN) so the package finds it.
# pymdl's OPHACK/MUDHAK brackets live at I- names (see subrs/system.py) so era
# source that declares <ENTRY BEGIN-HACK BEGIN-MHACK> can own them; a tool that
# has no era OPHACK/MUDHAK of its own gets them aliased here
_HACK_ALIAS = tuple(
    "<OR <GASSIGNED? %s> <SETG %s ,I%s>>" % (n, n, n)
    for n in ("BEGIN-HACK", "END-HACK", "BEGIN-MHACK", "END-MHACK")
)

_PRE_SETUP = {
    "DEBUGR": ('<EVENT "CHAR" 0 ,INCHAN>',),
    # the glue-bits flag/indicator is the ROOT atom GLUE (subrfy's
    # own <BLOCK (<ROOT>)> <SET GLUE T> is the witness): intern it
    # there BEFORE elmer loads, so the package's reads, the NBIN
    # loader's <PUT rsubr GLUE bits>, and a user's <SET GLUE T>
    # all resolve to ONE atom
    "GLUE": ('<OR <LOOKUP "GLUE" <ROOT>> <INSERT "GLUE" <ROOT>>>',),
    # the assembler reads interpreter internals off the MUDDLE oblist; the
    # release-55 values from mudsav/squoze.tab55 ($TLOSE = the type-table base
    # 0o700000, NUMPRI = 82 primitive types, GLOTOP = 890 the top of the
    # global vector).  Each is <SQUOTA <SQUOZE name 0 T>> from that table.
    #
    # GLOTOP was added when Zork's DECEMBER tell.mud would not assemble:
    # it walks to ,OUTCHAN's cell as <ADD C* GLOTOP 1>, and without the
    # symbol the assembly stops with "expected a PRIMTYPE WORD".  June's
    # tell.3 never reaches for it, which is why the assembler looked complete.
    "CODING": (
        "<OR <GASSIGNED? $TLOSE!-MUDDLE> <SETG $TLOSE!-MUDDLE 229376>>",
        "<OR <GASSIGNED? NUMPRI!-MUDDLE> <SETG NUMPRI!-MUDDLE 82>>",
        "<OR <GASSIGNED? GLOTOP!-MUDDLE> <SETG GLOTOP!-MUDDLE 890>>",
    ),
    # PDUMP writes SAVnn/FIXnn onto MUDTMP and checks names against
    # the site SAV database -- the ITS-shaped pipeline (secret.34)
    "PDUMP": ("<SETG MUDDLE 55>",) + _HACK_ALIAS,
    "SUBRFY": _HACK_ALIAS,
    "UNASSM": _HACK_ALIAS,
    "PURITY": _HACK_ALIAS,
    "GLUER": _HACK_ALIAS,
    # MEND2 hooks <GET <LVAL INCHAN proc> INTERRUPT> the same way.
    #
    # REOPEN is MEND's own: <SETG REOPEN %<FIXUP!-RSUBRS '[#CODE
    # ![...]]>>, an ITS .CALL that reopens a channel in place with a
    # new mode word (MEND puts the console in display output mode).
    # That read-time construction cannot be built here, so the SETG
    # fails and leaves whatever REOPEN is already bound -- which is
    # the hook: bind the peer FIRST and the era file needs no edit.
    # mend.mud USED to be edited to remove the #CODE block, and that
    # is the wrong direction -- what is missing is ours to supply,
    # not the corpus's to work around.  The peer keeps the contract
    # its DECL states, return the CHANNEL, and leaves the mode to
    # the host console.
    "MEND": (
        '<EVENT "CHAR" 0 ,INCHAN>',
        '<OR <GASSIGNED? REOPEN> <SETG REOPEN <FUNCTION (CH "OPTIONAL" MODE) #DECL ((VALUE) <OR FALSE CHANNEL> (CH) <OR FALSE CHANNEL> (MODE) <PRIMTYPE WORD>) .CH>>>',  # noqa: E501
    ),
    # nlib expects the version FIX and the library second-name; don't
    # clobber values a host already set
    # the library-maintenance code is ITS-shaped (lock-file names,
    # rename-while-open, the 0o4000000 not-found status).  The SETG
    # is belt-and-braces now: boot's MUDDLE has been 55 since the
    # ITS personality became the default, and this comment used to
    # say it was the Tenex 105.
    "NLUP": ("<SETG MUDDLE 55>", '<OR <GASSIGNED? L-DATFILE-NAME> <SETG L-DATFILE-NAME "DAT">>'),
    # ITS personality: 1024-word directory pages, MUDSAV/MUDTMP dirs
    "NEWLF": ("<SETG MUDDLE 55>",),
    # same ITS personality as LUP: the library sources build and
    # parse ITS "SNM;FN1 FN2" specs
    "NLIB": (
        "<SETG MUDDLE 55>",
        '<OR <GASSIGNED? L-LIBRARY-NAME> <SETG L-LIBRARY-NAME "NLIB">>',
        # the DECL indicator must be the canonical ROOT atom, so
        # <PUT DEFINF DECL pattern> inside the package lands where
        # the named-DECL lookup (ch14) reads it
        '<OR <LOOKUP "DECL" <ROOT>> <INSERT "DECL" <ROOT>>>',
    ),
}

# files a tool FLOADs from era directories, vendored: loaded (resiliently)
# before the tool so its tables exist ('BTB;NEW VECS' -> UNASSM's opcode vectors)
_PRE_FILES = {
    "UNASSM": ("newvecs.mud",),
    "NLIB": ("nlibma.mud",),
}  # the LIB package's DEFMACs load first

# pymac OVERRIDES for helper FLOADs: evaluated INSTEAD of the era binary,
# in the SAME reader context (the names intern on the package's own
# oblists).  The era helper NBINs are vendored under their ITS SNAMEs
# (mdl/muddle/, mdl/clr/ -- served by the
# CLR;/BTB;/MUDDLE; filespec fallback) and RUN on the in-process PDP-10,
# so an entry here needs a diagnosis.  SUBRFY's two (bisected 2026-08-14
# against its end-to-end flow; the era SUBRAD serves since the CORBLK
# self-page bridge -- the transform completes and answers identically):
# - CLR;BYTER: the on-disk survivor (9006260) is a later vintage than
#   1975 subrfy expects -- the era load leaves the flow indexing out of
#   range; ISBYTER encodes the old shape.
# - BTB;LOC: with the era LOC the flow dies on arithmetic-on-non-number;
#   ILOC serves the location semantics the transform needs.
# GLUE/PDUMP's CLR;NBYTER (bisected against the secret.34 fbin pipeline):
# with the era NBYTER the glue flow dies PUT/RESTing a non-structure --
# its byte-pointer answer shape predates what glue.mud expects -- and
# GROUP-GLUE reaches BOTH packages' byters, so both override.  Everything
# else era serves: RAND, ROTATE, RGLOCS, HASHER, PUREQ, REPUT run live.
_FLOAD_SHIMS = {
    "SUBRFY": {"CLR;BYTER NBIN": "<SETG BYTER ,ISBYTER>", "BTB;LOC NBIN": "<SETG LOC ,ILOC>"},
    "GLUE": {"CLR;NBYTER NBIN": "<SETG BYTER ,IBYTER>"},
    "PDUMP": {"CLR;NBYTER NBIN": "<SETG BYTER ,IBYTER>"},
}

# MDL forms to evaluate AFTER loading a tool.  DFL's text source (dfl.mud) is only
# the interpreted part of the package; the file comment "Contains READST" refers to
# a compiled RSUBR that lived in dfl.fbin and is absent from the text.  READST is
# just a buffered read (fill the buffer from the channel, return the count) --
# supply it on DFL's own OBLIST (the !-IDFL trailer; <ENDPACKAGE> has run) so
# DO-DFL/COPY-TO-CHR can call it, exactly as our pymac stand-ins cover other
# compiled RSUBRs.
_POST_SETUP = {
    "DFL": (
        "<OR <AND <GASSIGNED? READST!-IDFL>"
        " <APPLICABLE? ,READST!-IDFL>>"
        " <DEFINE READST!-IDFL (BUF CHN)"
        " <READSTRING .BUF .CHN>>>",
    ),
    # SQUOTA was an interpreter SUBR (squoze -> symbol address);
    # ours serves MUDSAV;SQUOZE TAB55 when reachable
    # MESSAGE-CHANNEL: the vendored assem.undr88 initialises it to the STRING
    # "TTY:", which ASSEMBLE's own DECL (<OR CHANNEL FALSE>) refuses when the
    # assembler runs interpreted -- the era ran it compiled, unchecked, and
    # its FILE-ASSEMBLE converts a "TTY:" passed as an ARGUMENT to ,OUTCHAN
    # ("CRETIN TOPS-20 MUDDLE").  The era's own documentation of the package
    # (7005458/mudman/assem.info, line 26) says what the default IS:
    # "Initially MESSAGE-CHANNEL!-CODING is what .OUTCHAN was when loaded."
    # So make it that.
    "CODING": ("<SETG SQUOTA!-IC ,ISQUOTA>", "<SET MESSAGE-CHANNEL!-CODING ,OUTCHAN>"),
    # the ch6 tools FLOAD hand-crafted helper RSUBRs (MUDDLE;RAND,
    # MUDDLE;ROTATE, MUDDLE;RGLOCS, CLR;NBYTER, BTB;LOC): the
    # vendored era NBINs load and RUN on the in-process PDP-10,
    # so each wiring is a FALLBACK -- the builtin serves only
    # when the era load left the atom without an applicable
    "GLUE": (
        "<OR <AND <GASSIGNED? RAND!-IGLUE> <APPLICABLE? ,RAND!-IGLUE>> <SETG RAND!-IGLUE ,RANDOM>>",
        "<OR <AND <GASSIGNED? HASHER> <APPLICABLE? ,HASHER>> <SETG HASHER ,IHASHER>>",
        "<OR <AND <GASSIGNED? FIXMUNG!-IGLUE>"
        " <APPLICABLE? ,FIXMUNG!-IGLUE>>"
        " <SETG FIXMUNG!-IGLUE ,IFIXMUNG>>",
        "<OR <AND <GASSIGNED? MAKE-CODE!-IGLUE>"
        " <APPLICABLE? ,MAKE-CODE!-IGLUE>>"
        " <SETG MAKE-CODE!-IGLUE ,IMAKE-CODE>>",
        "<OR <AND <GASSIGNED? ROTATE!-IGLUE>"
        " <APPLICABLE? ,ROTATE!-IGLUE>>"
        " <SETG ROTATE!-IGLUE <FUNCTION (W) <ROT .W 1>>>>",
        "<OR <AND <GASSIGNED? RGLOC-CHTYPE!-IGLUE>"
        " <APPLICABLE? ,RGLOC-CHTYPE!-IGLUE>>"
        " <SETG RGLOC-CHTYPE!-IGLUE ,RGLOC-CHTYPE>>",
    ),
    "PDUMP": (
        "<OR <AND <GASSIGNED? BYTER!-IPDUMP>"
        " <APPLICABLE? ,BYTER!-IPDUMP>>"
        " <SETG BYTER!-IPDUMP ,IBYTER>>",
        "<OR <AND <GASSIGNED? SUBUV!-IPDUMP>"
        " <APPLICABLE? ,SUBUV!-IPDUMP>>"
        " <SETG SUBUV!-IPDUMP ,SUBUV>>",
    ),
    "SUBRFY": (
        "<OR <AND <GASSIGNED? BYTER!-ISUBRFY>"
        " <APPLICABLE? ,BYTER!-ISUBRFY>>"
        " <SETG BYTER!-ISUBRFY ,ISBYTER>>",
    ),
    # UNASSM's OUTPUT-MUDREF came from an era FLOAD; the builtin
    # MUDREF-PRINTER supplies the PRINTTYPE it installs.
    "UNASSM": ("<PRINTTYPE MUDREF!-IUNASSM ,MUDREF-PRINTER>",),
    # RDB's two hand assemblies (ch7.2) are builtins over the
    # persistent Machine: ADR = the loaded block base (what the
    # executing PC agrees with), SYM-TO-DDT = symbol insertion
    # into the mini-DDT (the era's .BREAK 0500 per pair)
    "RDB": ("<SETG ADR!-RDB ,IADR>", "<SETG SYM-TO-DDT!-IRDB ,ISYMDDT>"),
    # the LIB assembly crufties (CORBLK paging, byte-pointer string
    # ops, the hash) are builtins under their INTERNAL-ENTRY names;
    # wire the package's entry atoms to them
    "NLIB": (
        "<SETG DB-BUF-INIT!-ILIB ,IDBINIT>",
        "<SETG DB-ACCESS!-LIB ,IACCESS>",
        "<SETG DB-BUF-FLUSH!-ILIB ,IFLUSH>",
        "<SETG MAKE-STRING!-LIB ,IMAKST>",
        "<SETG ATOM=?!-LIB ,IATM>",
        "<SETG HASH-NAME!-LIB ,IHASH>",
        "<SETG CRDATE!-LIB ,ICR>",
    ),
}


def _record_skip(interp, fname, start, obj, exc):
    """Record a skipped form where the rest of the engine already looks for them.

    load_tool is resilient on purpose, but resilience DISPLACES a diagnosis: a
    missing SUBR is skipped here and surfaces a thousand lines later as
    somebody else's type error.  That is what happened with the core-only
    assembler -- coding.mud's compiler-absent branch does two REMOVEs and then
    <EXTERNAL "OP">, EXTERNAL was unbound without the package system, the form
    raised AFTER the REMOVEs had committed, so OP never loaded and the failure
    finally appeared as <CHTYPE .WORD OPCODE> -> "CHTYPE: not a type" around
    line 1078 (diagnosed by the zork-player session, which had to read the
    `first_err` in a report nothing surfaces).

    The returned report is still there, but a skip now also lands in
    interp._tool_skips, and PYMDL_LOAD_DEBUG names them as they happen -- so a
    missing SUBR is visible where it happens instead of only in a report that
    nothing surfaces.

    A SEPARATE list from _load_skips, on purpose.  The first version of this
    appended to _load_skips and broke the era-compiler gate, which asserts
    against an ALLOWED_SKIPS allowlist that "the resilient loader skipped a
    form it is not known to skip".  That assertion is strong precisely because
    a skip there is a SIGNAL; a tool load skipping an assembly body is by
    design (this module's own docstring says so -- TITLE, DPUSH, PUSHJ, JRST,
    INTERNAL-ENTRY in nlib.mud).  Pouring the second kind into the first would
    have meant adding a whole expected category to the allowlist and making
    the check weaker, which is the opposite of what surfacing these is for.
    """
    import os as _os

    items = getattr(obj, "items", None)
    interp.__dict__.setdefault("_tool_skips", []).append(
        (
            _os.path.basename(str(fname)),
            start,
            (getattr(items[0], "name", "") if items else ""),
            str(getattr(exc, "message", exc))[:120],
        )
    )
    if _os.environ.get("PYMDL_LOAD_DEBUG"):
        print(
            "  [tool-skip] %s @%d <%s ...>: %s"
            % (
                _os.path.basename(str(fname)),
                start,
                (getattr(items[0], "name", "") if items else ""),
                str(getattr(exc, "message", exc))[:90],
            )
        )


def load_tool(interp, name: str) -> dict:
    """Load the vendored MUDBUG tool ``name`` (a PACKAGE) into ``interp``.

    Reads the package source form by form and evaluates each, skipping a form
    that won't parse or evaluate (assembly bodies / machinery we lack).  Returns
    a report dict ``{ok, total, first_err}``.  Follow with ``<USE name>`` to make
    the tool's ENTRYs available."""
    if name.upper() == "LUP":  # the package's name; NLUP is the file's
        name = "NLUP"
        if "NLUP" in interp.__dict__.get("_tools_loaded", set()):
            # already in: an autoload of one of its entries after an explicit
            # load_tool("NLUP") must not evaluate the file a second time
            return {"ok": 0, "total": 0, "first_err": None}
    fname = TOOLS.get(name.upper())
    if fname is None:
        raise ValueError(f"unknown MUDBUG tool: {name}")
    for pre in _PRE_TOOLS.get(name.upper(), ()):  # prerequisite packages
        if not interp.__dict__.setdefault("_tools_loaded", set()) >= {pre}:
            load_tool(interp, pre)
    interp.__dict__.setdefault("_tools_loaded", set()).add(name.upper())
    for atom in _PRE_CLEAR.get(name.upper(), ()):  # let the package re-home its own
        interp.gvals.pop((atom, None), None)
        root = getattr(interp, "oblists", {}).get("ROOT")
        if root is not None:
            root.table.pop(atom, None)
    for pf in _PRE_FILES.get(name.upper(), ()):  # vendored era FLOADs
        from .pkgsys import _load_resilient

        try:
            _load_resilient(interp, _tool_path(pf))
        except Exception:
            pass
    for form in _PRE_SETUP.get(name.upper(), ()):  # environment state the tool expects
        try:
            _ev.evaluate(interp, Reader(form, interp).read())
        except Exception:
            pass
    path = _tool_path(fname)
    text = open(path, encoding="latin-1").read().replace("\x00", "")
    r = Reader(text, interp)
    n = len(text)
    ok = total = 0
    first = None
    from .env import redefine_allowed

    with redefine_allowed(interp):  # system load: .REDEFINE T (5.4)
        while True:
            try:
                r._skip_ws()
            except Exception:
                break
            if r.i >= n:
                break
            start = r.i
            try:
                obj = r.read()
            except Exception:
                nxt = text.find("\n<", start + 1)
                if nxt < 0:
                    break
                r.i = nxt + 1
                continue
            if obj is _SKIP:
                continue
            total += 1
            shim = None
            if (
                isinstance(obj, T.Form)
                and obj.items
                and getattr(obj.items[0], "name", "") == "FLOAD"
                and len(obj.items) > 1
                and isinstance(obj.items[1], T.String)
            ):
                shim = _FLOAD_SHIMS.get(name.upper(), {}).get(obj.items[1].value)
            if shim is not None:
                # a pymac override: this tool's flow needs the builtin peer,
                # not the on-disk era binary (see the per-entry diagnoses) --
                # evaluate the substitute INSTEAD of the FLOAD
                try:
                    _ev.evaluate(interp, Reader(shim, interp).read())
                    ok += 1
                except Exception as e:
                    if first is None:
                        first = f"{type(e).__name__}: {str(getattr(e, 'message', e))[:60]}"
                    _record_skip(interp, fname, start, obj, e)
                continue
            try:
                _ev.evaluate(interp, obj)
                ok += 1
            except Exception as e:
                if first is None:
                    first = f"{type(e).__name__}: {str(getattr(e, 'message', e))[:60]}"
                _record_skip(interp, fname, start, obj, e)
    post = _POST_SETUP.get(name.upper(), ())
    if post:
        # supply compiled-only helpers.  These host forms name the tool's
        # internal atoms by short trailers (SQUOTA!-IC, RAND!-IGLUE); READ
        # resolves a trailer's oblist NAME along .OBLIST (15.3), and IC lives
        # on the CODING oblist, CODING on PACKAGE -- neither on the path
        # after ENDPACKAGE.  Read them with every oblist appended to the
        # path (after the real one, so bare names still resolve normally).
        path = list(getattr(interp.lval("OBLIST"), "items", ()))
        extra = [ob for ob in interp.oblists.values() if ob not in path]
        interp.bind("OBLIST", T.List(path + extra))
        try:
            for form in post:
                try:
                    _ev.evaluate(interp, Reader(form, interp).read())
                except Exception:
                    pass
        finally:
            interp.unbind("OBLIST")
    return {"ok": ok, "total": total, "first_err": first}
