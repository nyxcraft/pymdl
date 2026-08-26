"""Version-agnostic loader infrastructure + dispatch to per-version Python.

Strategy: build a *core-only* interpreter (the genuine MDL interpreter SUBRs, no
high-level "prim" shims), install that version's pymac assembly routines, then
load every high-level source file in dependency order.  prim.1/defs.1/etc.
provide MSETG/NEWSTRUC/FLAGWORD/PSETG from authentic source rather than Python.

The dated source mixes high-level forms with hand-assembled <TITLE> routines, so
we read RESILIENTLY: parse form by form and skip a form that won't parse (the
assembly bodies) instead of failing the whole file.

This module holds the shared pieces (ASM_OPS, read_resilient, _load_source_file,
_new_core_interpreter) and a bootstrap that imports each version's own Python
from ``src/zork/<version>/py/`` (load.py, pymac/, bible.py, scrmbl.py).
"""

from __future__ import annotations

import os
import sys

from pymdl import eval as _ev
from pymdl import types as T
from pymdl.reader import Reader, ReadError
from pymdl.subrs.registry import register_all

# the version dirs (archive) or the single flat tree (suite) sit beside this file
ZORK_ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_VERSION = "zork-1978-04-02"


def version_py_dir(version=DEFAULT_VERSION):
    """The ``py/`` directory of co-located Python.

    Two layouts.  The ARCHIVE keeps one directory per version, so the answer is
    ``<root>/<version>/py``.  The test suite carries ONE Zork and no version
    directory at all, so the answer is ``<root>/py`` -- and asking for any
    version gets it, because there is only the one and pretending otherwise
    would just fail further away."""
    versioned = os.path.join(ZORK_ROOT, version, "py")
    if os.path.isdir(versioned):
        return versioned
    flat = os.path.join(ZORK_ROOT, "py")
    if os.path.isdir(flat):
        return flat
    return versioned  # let the caller fail with the real path


def import_version_module(modname, version=DEFAULT_VERSION):
    """Import a module from a version's ``py/`` dir (e.g. 'load', 'bible',
    'scrmbl').  The dir name has hyphens (not a dotted path) and several versions
    name their loader 'load.py', so we load it by file path under a
    version-qualified module name to avoid collisions; the dir is also added to
    sys.path so the module's plain sibling imports (``import pymac``) resolve."""
    pydir = version_py_dir(version)
    if pydir not in sys.path:
        sys.path.insert(0, pydir)
    qual = "_zorkver_" + version.replace("-", "_") + "_" + modname
    if qual in sys.modules:
        return sys.modules[qual]
    import importlib.util

    spec = importlib.util.spec_from_file_location(qual, os.path.join(pydir, modname + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[qual] = mod
    spec.loader.exec_module(mod)
    return mod


def get_loader(version=DEFAULT_VERSION):
    """The active per-version loader module (``py/load.py``)."""
    return import_version_module("load", version)


# --- back-compat / convenience shims delegating to the active version loader ---
def load_via_load1(version=DEFAULT_VERSION, verbose=True):
    return get_loader(version).load_via_load1(verbose=verbose)


def load_1978_04(verbose=True):
    return get_loader().load_1978_04(verbose=verbose)


def zork_1977():
    """The canonical 1977 game: load_zork, play.

    The name of the version is kept because it is a FACT about which Zork this
    is -- 1977-12-15 -- even though the suite's copy no longer sits in a
    directory named for it.  In the archive that name still selects; here it
    falls through to the single flat tree."""
    return import_version_module("load", "zork-1977-12-15")


# PDP-10 / MDL-assembler opcodes & pseudo-ops.  A top-level form whose head is
# one of these is an assembly instruction (part of a <TITLE>'d routine), not
# game code -- skip it; the routine is supplied by a pymac.  Ambiguous heads
# that are ALSO high-level MDL (OR/SETG/COND/STRING) are deliberately excluded.
# NOTE: pymdl.loader.load_source is the blessed resilient loader now, and this
# table plus _load_source_file could migrate onto it.  Deliberately not done:
# it touches the heavily-tested game load, and the host-loader request that
# produced load_source explicitly left this migration out of scope.  The
# residual is here rather than in a report, because this is the file it is
# about.
ASM_OPS = frozenset(
    """
TITLE DECLARE INTERNAL-ENTRY ENTRY MQUOTE PQUOTE RGLOC GLOC SIXBIT ASCII
TYPE-WORD TYPE-CODE STIW MCALL DPUSH
MOVE MOVEM MOVEI MOVES MOVSI MOVNI MOVNS MOVN HRLI HRRI HRRZ HRLZ HRRZS HLRZ
HLRES HRROI HLLZS
PUSH POP PUSHJ POPJ ADD ADDI ADDM SUB SUBM SUBI IMUL IMULI IDIV IDIVI
ASH ASHC LSH ROT EXCH BLT DPB LDB ILDB IDPB IBP SETZ SETZM SETZB SETOM SETOB
SETO ANDI ANDM ANDCM IORI IORM XORI XORM
JRST JFCL JUMP JUMPE JUMPN JUMPL JUMPG JUMPLE JUMPGE JUMPA
SKIPE SKIPN SKIPL SKIPG SKIPLE SKIPGE SKIPA AOS SOS AOJ AOJN SOJ SOJG AOBJN
AOBJP CAI CAIA CAIE CAIN CAIL CAILE CAIG CAIGE CAME CAMN CAML CAMG CAMLE CAMGE
TLNN TLNE TLZ TRNN TRNE TRZ TRO TLO HALT CALLI JSYS SUBM CAIA
AOJA AOJN AOJG AOJL AOJE AOJGE AOJLE SOJA SOJN SOJL SOJG SOJE SOJGE SOJLE
GETYP PUTYP GTYP MAKNUM HRLM HRRM HLLM HLRM DMOVE DMOVEM SETCM SETCA SETCB
EQVI ORCAI TDZA TDO TDNN TDNE TLC TLCN ANDCAM ANDCB IORB XORB HRLOI GETUO
HRR HRL HLL HLR SUB-ENTRY HRRE HRLE PUTUO HLRE MOVM MOVMS HRLZI HRRZI TSC TDC ANDCA END BLKI BLKO CONO CONI DATAI DATAO
""".split()
)


def read_resilient(text, interp=None):
    """Yield top-level forms, skipping any that won't parse (assembly bodies).

    On a ReadError we advance to the next line that begins a top-level form
    (``\\n<``) and resume, counting the skip.  When ``interp`` is given, the
    Reader honors an active <BLOCK> read path (read and eval interleave here, so
    a <BLOCK> form affects the forms read after it)."""
    r = Reader(text, interp)
    n = len(text)
    skipped = 0
    while True:
        try:
            r._skip_ws()
        except Exception:
            pass
        if r.i >= n:
            break
        start = r.i
        try:
            yield ("form", r.read())
        except (ReadError, Exception):
            skipped += 1
            nxt = text.find("\n<", start + 1)
            if nxt < 0:
                break
            r.i = nxt + 1
    yield ("skipped", skipped)


def _load_source_file(interp, path):
    """Evaluate one high-level source file, skipping assembly forms (head in
    ASM_OPS) and recording <TITLE>'d routine names.  Returns
    (ok, total, asm, first_err)."""
    text = open(path, encoding="latin-1").read()
    ok = total = asm = 0
    first = None
    from pymdl.env import redefine_allowed

    with redefine_allowed(interp):  # system load: .REDEFINE T (5.4)
        for kind, val in read_resilient(text, interp):
            if kind == "skipped":
                continue
            head = (
                val.items[0].name
                if isinstance(val, T.Form) and val.items and isinstance(val.items[0], T.Atom)
                else None
            )
            if head in ASM_OPS:  # an assembly instruction
                asm += 1
                if head == "TITLE" and len(val.items) > 1 and isinstance(val.items[1], T.Atom):
                    rname = val.items[1].name
                    have = isinstance(interp.gvals.get((rname, None)), (T.Subr, T.Fsubr))
                    interp.__dict__.setdefault("_asm_routines", {})[rname] = have
                continue  # skip; supplied by a pymac
            total += 1
            try:
                _ev.evaluate(interp, val)
                ok += 1
            except Exception as e:
                if first is None:
                    first = f"{type(e).__name__}: {str(getattr(e, 'message', e))[:50]}"
    # autodetect a Python sidecar (<path>.py) for new code; no-op for authentic
    # game files, which have none (mirrors the per-version pymac side-load)
    from pymdl.subrs.embed import load_sidecar

    load_sidecar(interp, path)
    return ok, total, asm, first


def _new_core_interpreter():
    """A fresh interpreter with ONLY core MDL SUBRs (no prim shims) + the same
    runtime oblists/globals new_interpreter sets up."""
    import sys as _sys

    if _sys.getrecursionlimit() < 12000:
        _sys.setrecursionlimit(12000)
    from pymdl import install_tty_channels
    from pymdl.env import Interpreter
    from pymdl.pkgsys import install_package_system
    from pymdl.subrs.assoc import putprop
    from pymdl.subrs.oblist import get_oblist

    interp = Interpreter()
    register_all(interp, core_only=True)
    interp.setg("MUDDLE", T.Fix(105))
    get_oblist(interp, "ROOT")
    get_oblist(interp, "INITIAL")
    from pymdl.subrs.oblist import intern_builtins

    intern_builtins(interp)  # SUBRs/FSUBRs live in ROOT (the path's end)
    # the reader's OBLIST path is the LVAL of OBLIST (.OBLIST); <BLOCK> rebinds it
    interp.bind("OBLIST", T.List([get_oblist(interp, "INITIAL"), get_oblist(interp, "ROOT")]))
    for name in (
        "WORDS",
        "ACTIONS",
        "FLAG",
        "DIRECTIONS",
        "BUZZ",
        "PREPOSITIONS",
        "PREPS",
        "ADJECTIVES",
    ):
        interp.setg(name, get_oblist(interp, name))
    interp.setg("ROOM-OBL", get_oblist(interp, "ROOMS"))
    interp.setg("OBJECT-OBL", get_oblist(interp, "OBJECTS"))
    obl = T.Atom("OBLIST")
    for nm in ("INITIAL", "ROOT", "WORDS", "ACTIONS", "FLAG", "PACKAGE", "ROOMS", "OBJECTS"):
        putprop(interp, T.Atom(nm), obl, get_oblist(interp, nm))
    # The REAL console channels, the same ones new_interpreter builds.  These
    # used to be stand-ins -- OUTCHAN a 30-slot zero VECTOR, INCHAN a vector of
    # vectors -- which satisfied slot pokes and <14 .OUTCHAN> and nothing else.
    # An assembled era routine writes with <*CALL SIOT>, which wrote into the
    # stand-in and vanished: June 1977's tell.3 assembled to a working RSUBR
    # and printed absolutely nothing.  A CHANNEL is not a shape to approximate.
    install_tty_channels(interp)
    # The AUTHENTIC package system, AFTER ,MUDDLE and the channels -- which is
    # the order new_interpreter uses, and it matters: npck reads both while it
    # loads, and installing it first cost three skipped forms ("GVAL of
    # unassigned atom: MUDDLE", "... OUTCHAN").  Without this the primitive
    # <USE> from subrs/oblist is what runs, and its docstring says what that
    # means: "an unknown package name yields a fresh empty OBLIST".  So
    # <USE "OP"> fabricated an empty oblist instead of loading op.mud, none of
    # op.mud's NEWTYPEs (MUDREF/ADDRESS/OPCODE) ever ran, and the era assembler
    # died on <CHTYPE ... OPCODE> -- which is why a core-only interpreter could
    # not FILE-ASSEMBLE anything.  The precise chain: coding.mud's
    # compiler-absent branch does two REMOVEs and then <EXTERNAL "OP">, and
    # EXTERNAL is one of the SUBRs the package system supplies.
    _o, interp.out = getattr(interp, "out", None), None
    try:
        install_package_system(interp)
    finally:
        interp.out = _o
    interp.setg("INBUF", T.String(" " * 200))
    interp.setg("READER-STRING", T.String(""))
    for g in ("NULL", "TELL-FLAG", "PARSE-WON", "ALT-FLAG"):
        interp.setg(g, T.False_())
    from pymdl.subrs.oblist import populate_errors

    populate_errors(interp)  # appendix-4 names in the ERRORS oblist
    from pymdl.subrs.process import _init as _proc_init

    _proc_init(interp)  # THIS-PROCESS = <MAIN> (appendix-5)
    return interp


if __name__ == "__main__":
    interp, rep = load_1978_04()
    tot_ok = sum(r[1] for r in rep)
    tot = sum(r[2] for r in rep)
    tot_asm = sum(r[3] for r in rep)
    print(
        f"\n1978-04: {tot_ok}/{tot} high-level forms loaded from authentic "
        f"source ({100 * tot_ok // max(1, tot)}%); {tot_asm} assembly forms skipped"
    )
    routines = getattr(interp, "_asm_routines", {})
    have = [n for n, h in routines.items() if h]
    miss = [n for n, h in routines.items() if not h]
    print(f"assembly routines named by <TITLE>: {len(routines)} -- pymac present: {sorted(have)}")
    if miss:
        print(f"  *** MISSING pymac for: {sorted(miss)}")
