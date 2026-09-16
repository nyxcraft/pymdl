"""Run MIMC -- MDL's MIM compiler -- under pymdl, and compile MDL to M-code.

MIMC is an MDL program, so pymdl can run it, exactly as it runs the PDP-10
compiler (``tools/era_compiler.py``).  It is the same compiler: 22 of its 41
modules share names AND hundreds of identical lines with ``mdl/compil`` --
PASS1, SYMANA, CARANA, STRANA, NOTANA, MAPANA, CODGEN, CARGEN, NOTGEN, NEWREP,
STRGEN, MMQGEN, LNQGEN, ALLR, BUILDL, MAPGEN, SUBRTY, BITSGEN, CHKDCL, COMPDEC,
CDRIVE, NPRINT.  What differs is the back end: MIMGEN emits M-code where the
PDP-10 compiler's ASSEM/COMCOD emit PDP-10 instructions.

Loading it has three requirements, each measured rather than assumed:

* THE DIALECT.  MIMC's sources are MIM, not 55/105; ``dialect.install`` gives
  the interpreter the differences they use (see dialect.py).

* <USE>, NOT AN ORDER.  MIMC's USE graph is CYCLIC -- CODGEN uses STRGEN uses
  CARGEN uses CODGEN, and BUILDL, MAPGEN and MIMGEN close further loops -- so
  no load order exists.  A topological sort loads 4 of the 23 packages; letting
  <USE> autoload from the search path, which is what the era's own mimc.mload
  does (``<MAPF ,LIST <FUNCTION (NM) <USE .NM> <DROP .NM>>>`` over PCKS), loads
  21.  So this sets L-SEARCH-PATH at the source directory and loads only
  COMPDEC and CDRIVE; USE pulls the rest.

* THE LIBRARY STAYS pymdl's.  mimc.mload stubs nine packages outright
  (ISTRUC COMSUB BITTST CBACK CONFOR CPRINT INFCMP CASE SPCGEN) -- MIMC names
  them but does not need them loaded -- and the mimlib packages it does use
  (NEWSTRUC, MSETG) pymdl already supplies in Python, which is the pymac peer
  doctrine: a Python implementation of a library routine is the peer of the
  era's compiled one.  Loading the era's own ``newstruc.mud`` over them FAILS
  (its DEFINEs use ADECL parameter lists) and takes MSETG with it, so the
  library is stubbed rather than staged.
"""

from __future__ import annotations

import os
import re

from ..env import MDLError
from ..printer import unparse
from . import dialect, mum

#: The vendored MDL tree.  MIMC's own 42 modules are mdl/mimc; mdl/mimlib holds
#: the few MIM library packages it calls that pymdl does not already supply --
#: LIST-HACKS's LREVERSE, which PEEP uses twice.  See mdl/mimc/CHANGES.md.
MDL_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mdl"))
SOURCE_ROOT = os.path.join(MDL_ROOT, "mimc")

#: <SETG L-SEARCH-PATH ...> for the load: both directories, source second-names
_SEARCH_PATH = '<SETG L-SEARCH-PATH (["MIMC" "MUD"] ["MIMLIB" "MUD"])>'


#: The nine mimc.mload stubs, plus the library packages pymdl supplies itself
#: or MIMC reaches only at run time.  A stub is an empty PACKAGE: it answers
#: <USE> without bringing anything in.
STUBS = (
    # mimc.mload's own <MAPF <> <FUNCTION (X) <PACKAGE .X> <ENDPACKAGE>> '(...)>
    "ISTRUC",
    "COMSUB",
    "BITTST",
    "CBACK",
    "CONFOR",
    "CPRINT",
    "INFCMP",
    "CASE",
    "SPCGEN",
    # mimlib: NEWSTRUC and MSETG are pymdl's prelude shims (registry.py);
    # the rest MIMC uses for output and timing, not for compiling
    "NEWSTRUC",
    "GC-DUMP",
    "SORTX",
    "ITIME",
    "TTY",
    "JCL",
)

#: mimc.mload's PCKS -- the compiler proper.  Only the first two are loaded
#: by hand; USE reaches the rest.
PACKAGES = (
    "COMPDEC",
    "CDRIVE",
    "PASS1",
    "SYMANA",
    "CARANA",
    "STRANA",
    "NOTANA",
    "MAPANA",
    "CODGEN",
    "CARGEN",
    "ADVMESS",
    "NOTGEN",
    "NEWREP",
    "STRGEN",
    "MMQGEN",
    "LNQGEN",
    "ALLR",
    "BUILDL",
    "MAPGEN",
    "MIMGEN",
    "COMFIL",
    "SUBRTY",
    "BITSGEN",
)

#: Files loaded by name rather than reached by <USE>, in this order.
#:
#: root-stuff.mud interns M-code's vocabulary (DEAD, TYPE-CODE, IFSYS,
#: RECORD-TYPE, =, the T$ type names) into ROOT before any module reads it.
#:
#: macros.mud is an <RPACKAGE>, so its ENTRYs -- DO CASE INC DEC CHOP IF
#: IF-NOT PRIMTYPE? -- land in ROOT and NOTHING USEs it; on the era it was
#: simply already loaded in the MDL that ran MIMC.  It is what defines CASE,
#: which mim.txt calls a built-in ("CASE is now built-in") but which MIMC
#: carries as its own <DEFMAC CASE ('PRED 'EXPR "ARGS" CASES ...)> -- so the
#: dialect does not implement CASE, MIMC's own macro does.  Ten of its
#: modules use it, SYMANA and PASS1 in their dispatch loops.
#: NOT rot32.mud, though it belongs in this list and the day it can go in is
#: worth having written down.  It defines <DEFMAC ROT32!- ...>, which expands
#: into <IFSYS ("UNIX" <ROT .A .B>) ("TOPS20" ...five instructions...)> -- and
#: with it loaded MIMC gets both arms exactly right and then cannot BRACKET
#: them: PASS1's IFSYS-MIMC builds <FORM CALL!- IFSYS "TOPS20"> using ROOT's
#: CALL, while the handler that compiles one is hung on MIM-OBL's,
#:     <PUTPROP `CALL PAPPLY-OBJECT ,P-CALL>            pass1.mud:1695
#: (`` ` `` is COMPDEC's backquote reader, which interns into MIM-OBL alone),
#: so the two are different ATOMs and the form compiles to nothing.  Until
#: that is understood, loading the file turns a function that compiles into
#: one that does not, which is a worse place to be.  ~/mdl106.changes 65.
_FILES = ("root-stuff.mud", "macros.mud")

#: loaded by hand, in this order; <USE> brings in everything else
_ROOTS = ("COMPDEC", "CDRIVE")

#: mimc.mload's own prologue, kept in its order and shape.  The bare ATOMs
#: inside <BLOCK (<ROOT>)> intern names the modules expect to find in ROOT
#: rather than in their own package OBLIST; ,MIM is the flag COMPDEC reads to
#: decide it is generating M-code (<COND (<NOT ,MIM> ...PDP-10 CHANNEL DECL...)>).
#: The era's MSETC.MSUBR FLOAD is dropped: MULTI-SET is compiled MIM code, and
#: nothing in the load path calls it.
_PROLOGUE = """
<BLOCK (<ROOT>)>
<COND (<NOT <GASSIGNED? ITUPLE>> <SETG ITUPLE ITUPLE>)>
<COND (<NOT <GASSIGNED? TUPLE>> <SETG TUPLE TUPLE>)>
STACK
MULTI-SET MULTI
FGETBITS
FPUTBITS
<SETG MIM T>
<ENDBLOCK>
<SET REDEFINE T>
<BLOCK (<ROOT>)>
UNSPECIAL
ELSE
CALL
ALT-DECL
T$UNBOUND
<ENDBLOCK>
"""


class MimcError(Exception):
    """MIMC would not load, or would not compile."""


def _forms(interp, text):
    from ..reader import Reader

    rd = Reader(text, interp)
    while not rd.at_end():
        out = []
        rd._read_element(out)  # a read macro may splice several
        yield from out


def _run(interp, text, path=None):
    """Evaluate every top-level form, stopping at the first error.  Returns
    (forms-evaluated, message-or-None); the message names the form."""
    from .. import eval as _ev

    n = 0
    for obj in _forms(interp, text):
        try:
            _ev.evaluate(interp, obj)
            n += 1
        except MDLError as e:
            return n, f"{e} || {unparse(obj)[:100]}"
        except Exception as e:  # a pymdl gap, not an MDL error
            return n, f"{type(e).__name__}: {str(e)[:60]} || {unparse(obj)[:80]}"
    return n, None


def _load_file(interp, path):
    with open(path, encoding="latin-1") as f:
        return _run(interp, f.read(), path)


def loaded_packages(interp, names=PACKAGES):
    """Which of *names* this interpreter has."""
    from ..pkgsys import _pkg_atom

    return [n for n in names if _pkg_atom(interp, n) is not None]


def load(interp=None, root=None, verbose=False):
    """Load MIMC into *interp* (a fresh interpreter by default) and return
    ``(interp, report)``.  The report is a dict: ``packages`` loaded,
    ``missing``, and ``errors`` keyed by package."""
    import pymdl

    root = root or SOURCE_ROOT
    if not os.path.isdir(root):
        raise MimcError(f"MIMC sources not found at {root}")
    if interp is None:
        interp = pymdl.new_interpreter()
    dialect.install(interp)
    # MUM's own runtime, where MIMC calls into it: CHKDCL's GC-PRIMTYPE reads
    # ,M$$TYPE-INFO!-INTERNAL, MUM's table of every TYPE, and MUM's core did
    # not survive as source (see mum.py).  This also fixes the interpreter's
    # TYPE codes to MIM's encoding, which is the one the machine uses.
    mum.install(interp)
    # <SNAME> for the search path, which names mimc/ and mimlib/ under it:
    # USE tries name.lower() + each second name, so "COMPDEC" finds
    # mimc/compdec.mud and "LIST-HACKS" mimlib/list-hacks.mud, with no staging.
    interp._file_root = os.path.dirname(root)
    errors = {}
    n, err = _run(interp, _SEARCH_PATH + ' <SETG L-SECOND-NAMES ["MUD"]>')
    if err:
        raise MimcError(f"search path: {err}")
    # REDEFINE: USE reloads a package another module already interned into
    # (ch14.5.1's own escape), which the cyclic graph guarantees
    n, err = _run(interp, _PROLOGUE)
    if err:
        raise MimcError(f"prologue: {err}")
    for fname in _FILES:
        n, err = _load_file(interp, os.path.join(root, fname))
        if verbose:
            print(f"  {fname:14} {n:4} forms  {'ok' if not err else err[:90]}")
        if err:
            raise MimcError(f"{fname}: {err}")
    for s in STUBS:
        _run(interp, f'<PACKAGE "{s}"><ENDPACKAGE>')
    for name in _ROOTS:
        path = os.path.join(root, name.lower() + ".mud")
        n, err = _load_file(interp, path)
        if verbose:
            print(f"  {name:10} {n:4} forms  {'ok' if not err else err[:90]}")
        if err:
            errors[name] = err
    # DONT-FLUSH-ME is a COMPDEC ENTRY that NO surviving source ever SETGs,
    # and CODGEN reads its global -- the era's own compiled codgen.mima has
    # <GVAL '^ZDONT-FLUSH-ME = TEMP32> in it, so the environment that ran MIMC
    # had a value.  It is the last clause of
    #     <OR <AND ...side effects...> <GETPROP .ND DONT-FLUSH-ME>
    #         ,DONT-FLUSH-ME>   ->  <GEN .ND FLUSHED>
    # so a true value stops every node being flushed: a debugging switch, and
    # FALSE is the setting that compiles normally.  COMPDEC defaults its
    # sibling switch the same way, <SETG DEATH <>> (compdec.mud:316).
    # INFERRED, not found: if a load file with the era's own value turns up,
    # this is the line to correct.
    # <USE> puts COMPDEC's OBLIST on the read path, so the bare name is the
    # ENTRY CODGEN reads (a !-COMPDEC trailer makes a DIFFERENT atom).
    _run(interp, '<USE "COMPDEC"> <SETG DONT-FLUSH-ME <>>')
    # The era ran its compilers with DECL checking OFF, and they rely on it --
    # our PDP-10 loader does the same (tools/era_compiler.py) and eval.py's
    # _apply_index carries the note: CODGEN applies DATTYP, <OFFSET 1 DATUM>,
    # to SUBRTY's raw AC-assignment lists.  MIMC says so itself: every one of
    # its surviving COMBAT plans begins <SET CAREFUL!-COMPDEC!-PACKAGE <>>.
    _run(interp, "<DECL-CHECK <>>")
    have = loaded_packages(interp)
    return interp, {
        "packages": have,
        "missing": [p for p in PACKAGES if p not in have],
        "errors": errors,
    }


def compile_function(interp, name):
    """``<COMPILE name>`` -- MIMC's own entry point (CDRIVE).  Returns the
    M-code it produced, as the LIST of instructions MIMC builds.

    *name* may be a STRING/str to read (so ``"FOO"`` works), or an ATOM
    already interned -- which is how a module's own functions have to be
    reached, since they live on its INTERNAL oblist and a ``!-IHASH`` trailer
    written here would intern a DIFFERENT atom of that name.
    """
    from .. import eval as _ev
    from .. import types as T

    if isinstance(name, T.Atom):
        return _ev.evaluate(interp, T.Form([T.Atom("COMPILE", "CDRIVE"), name]))
    for obj in _forms(interp, f"<COMPILE {name}>"):
        return _ev.evaluate(interp, obj)
    raise MimcError("no form")


def functions_of(interp, oblist_name):
    """Every ATOM on *oblist_name* whose GVAL is a FUNCTION, in name order --
    the functions of one loaded module, ready for compile_function."""
    from .. import types as T

    ob = getattr(interp, "oblists", {}).get(oblist_name)
    if ob is None:
        return []
    out = []
    for atom in getattr(ob, "table", {}).values():
        v = interp.gvals.get((atom.name, atom.oblist))
        if isinstance(v, T.Function) and v.type_name == "FUNCTION":
            out.append(atom)
    return sorted(out, key=lambda a: a.name)


#: the OBLIST trailers MIMC's own reading path puts on M-code names
_TRAILER = re.compile(r"!-(?:MIM-OBL|TMPS|IDEATH|COMPDEC|ICOMPDEC)\b")


def mima_text(code, qualified=False):
    """The M-code MIMC just built, in the line-per-instruction shape its own
    ``R`` writes to a .mima file (mimc.mload):

        <MAPF <> <FUNCTION (Z) <COND (<TYPE? .Z ATOM> <PRIN1 .Z .CH>)
                                     (ELSE <PRINC "\\t" .CH> <PRIN1 .Z .CH>)>
                               <CRLF .CH>> .Y>

    -- an ATOM (a label) at the left margin, everything else indented one tab.
    ``qualified`` keeps the ``!-MIM-OBL`` / ``!-TMPS`` trailers that say which
    OBLIST each name was interned on; the era's own files carry bare names
    (its MIM-OBL was the reading path), so the default strips them, which is
    also what makes the output comparable with an archived .mima.
    """
    from .. import types as T

    out = []
    for z in getattr(code, "items", code):
        s = unparse(z)
        if not qualified:
            s = _TRAILER.sub("", s)
        out.append(s if isinstance(z, T.Atom) else "\t" + s)
    return "\n".join(out)
