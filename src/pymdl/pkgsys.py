"""The authentic MDL package system, loaded from the real library source.

Rather than approximate PACKAGE/ENTRY/USE in Python, we load the genuine
interpreted-MDL definitions from the MDL library distribution
(``libmud/npck.26`` -- Lebling's "The MDL Programming Environment", ch4: the
package/library system).  These DEFINEs override the bootstrap Python builtins,
giving faithful semantics -- in particular the internal/external OBLIST split
(an ATOM declared with <ENTRY> is visible to USErs; a package-internal ATOM is
not), which the Python approximation didn't reproduce.

We provide the surrounding scaffolding the source expects (the PKG-OB/COL-OB
master oblists, the L-* control globals, NULL-OBLIST) and a lenient FIND/LOAD:
pymdl has no on-disk library to load from, so FIND/LOAD resolves an
already-defined package and otherwise returns T (a no-op USE), instead of the
real source's file search.

``mdl/npck.mud`` is a vendored, null-stripped copy of the library distribution's
``libmud/npck.26`` (kept in-tree so pymdl is self-contained).
"""
from __future__ import annotations

import os

from . import types as T
from .subrs.registry import subr  # noqa: F401  (kept for parity / future use)

_NPCK = os.path.join(os.path.dirname(__file__), "mdl", "npck.mud")
# PACKAGE "L", the library-utility package (Lebling ch4.1.8): library listing
# functions plus the library-INdependent L-OBL (an atom's home OBLIST) and
# L-PATH (the OBLISTs in the current path).  The listing functions need the
# on-disk binary library (PACKAGE "LIB"), which pymdl doesn't have, so they
# define but don't run; L-OBL / L-PATH work (they only need <GET oblist OBLIST>).
_NL = os.path.join(os.path.dirname(__file__), "libmud", "nl.2")

_SCAFFOLD = """
<SETG L-TRANSLATIONS ()>  <SETG L-SEARCH-PATH ()>  <SETG L-USE-DATFILE <>>
<SETG L-ALWAYS-DATFILE <>>  <SETG L-NOISY <>>  <SETG L-NO-DEFER <>>
<SETG PKG-OB <MOBLIST PACKAGES 1>>  <SETG COL-OB <MOBLIST COLLECTIONS 1>>
<SETG NULL-OBLIST <MOBLIST NULLOB 1>>
"""


def _translate_name(interp, name: str) -> str | None:
    """Apply any <TRANSLATE old new> in effect (ch4.1.5): map ``name`` through the
    L-TRANSLATIONS pair-list.  Returns the translated name, the name unchanged, or
    None if it translates to a FALSE (meaning "load as a non-package")."""
    try:
        items = list(getattr(interp.gval("L-TRANSLATIONS"), "items", []))
    except Exception:
        return name
    for k in range(0, len(items) - 1, 2):
        frm = items[k]
        if isinstance(frm, T.String) and frm.value == name:
            to = items[k + 1]
            return to.value if isinstance(to, T.String) else None
    return name


def _pkg_atom(interp, name):
    """The ATOM naming package ``name`` on PKG-OB if it is currently defined
    (its GVAL is the entry OBLIST), else None."""
    try:
        pkgob = interp.gval("PKG-OB")             # the source sets this up itself
    except Exception:
        return None
    atom = getattr(pkgob, "table", {}).get(name)
    if atom is not None and interp.gassigned(atom.name, atom.oblist):
        return atom
    return None


# package-source second-names we recognise on disk (pymdl vendors interpreted
# MDL source, so ".mud" and friends -- not the FBIN/NBIN of L-SECOND-NAMES)
_PKG_EXTS = ("mud", "mud1", "mud56", "muddle", "mudl")


def _second_names(interp):
    """L-SECOND-NAMES (a VECTOR of STRING second-names, §4.1.1) lowercased into
    file extensions; falls back to pymdl's source extensions."""
    try:
        v = interp.gval("L-SECOND-NAMES")
        names = [s.value.lower() for s in getattr(v, "items", []) if isinstance(s, T.String)]
    except Exception:
        names = []
    return names or list(_PKG_EXTS)


def _search_dirs(interp):
    """(directory, [second-names]) pairs from L-SEARCH-PATH (§4.1.1), mapping the
    ITS/Tenex dir specs onto the filesystem under the file root:
      ``[]``            -> the <SNAME> directory (the file root);
      ``[dir ...]``     -> <root>/<dir> (FALSE = <SNAME>), the rest overriding
                           L-SECOND-NAMES.
    A bare ``"file"`` element names a binary library file -- there is no on-disk
    LIBMUD here, so it is skipped (the ch4.1.8 deferral)."""
    fr = getattr(interp, "_file_root", None)
    if not fr:
        return
    default_secs = _second_names(interp)
    try:
        elems = list(getattr(interp.gval("L-SEARCH-PATH"), "items", []))
    except Exception:
        elems = []
    for el in elems:
        if isinstance(el, T.String):
            continue                              # library file: binary LIBMUD, deferred
        if isinstance(el, T._Seq):                # a VECTOR directory spec
            items = list(getattr(el, "items", []))
            if not items:                         # [] -> <SNAME> = the file root
                yield fr, default_secs
                continue
            d0 = items[0]
            d = os.path.join(fr, d0.value.lower()) if isinstance(d0, T.String) else fr
            secs = [s.value.lower() for s in items[1:] if isinstance(s, T.String)]
            yield d, (secs or default_secs)


def _try_load(interp, name, path):
    """Load ``path`` if it exists; return True iff ``name`` is then defined."""
    if not os.path.isfile(path):
        return False
    try:
        _load_resilient(interp, path)
    except Exception:
        pass
    return _pkg_atom(interp, name) is not None


def _autoload(interp, name):
    """Find and load package ``name``'s source the proper way (ch2.3.2 / 4.1.1):
    the vendored MUDBUG tools via their dedicated loader; else a <name>.<ext> file
    located by L-SEARCH-PATH / L-SECOND-NAMES (or an explicit ``_package_dirs`` /
    the vendored tree), READ/EVALed so its <PACKAGE ...> defines it."""
    from . import mudbug
    if name.upper() in mudbug.TOOLS:              # documented dev tools (deps/pre-setup)
        try:
            mudbug.load_tool(interp, name)
        except Exception:
            pass
        return
    bases = (name.lower(), name, name.upper())
    for d, secs in _search_dirs(interp):          # §4.1.1 library search path
        for base in bases:
            for ext in secs:
                if _try_load(interp, name, os.path.join(d, base + "." + ext)):
                    return
    for d in list(getattr(interp, "_package_dirs", None) or []) + [mudbug._MUDBUG]:
        for base in bases:
            for ext in _PKG_EXTS:
                if _try_load(interp, name, os.path.join(d, base + "." + ext)):
                    return


def _find_load(interp, args):
    """FIND/LOAD: return an already-defined package's ATOM (so USE splices its
    OBLIST); otherwise locate and load its source from disk and return the now-
    defined ATOM (ch2.3.2 -- USE loads an undefined package).  Only if no source
    can be found does it fall back to T (USE then does nothing).  A TRANSLATE'd
    name is honored so <USE old> finds the package loaded as new."""
    if not args or not isinstance(args[0], T.String):
        return T.Atom("T")
    name = _translate_name(interp, args[0].value)
    if name is None:                              # translated to FALSE: non-package
        return T.Atom("T")
    a = _pkg_atom(interp, name)
    if a is not None:
        return a
    _autoload(interp, name)                       # not loaded: load it the proper way
    a = _pkg_atom(interp, name)
    # faithful: a package that can't be found is FALSE, so USE signals
    # PACKAGE name NOT-FOUND (npck USE) rather than silently doing nothing.
    return a if a is not None else T.False_()


def _load_resilient(interp, path):
    """Read ``path`` form by form and evaluate each, skipping a form that won't
    parse or evaluate (the compiled/assembler header, or forms that need the
    absent file-loading machinery)."""
    from . import eval as _ev
    from .reader import Reader, _SKIP
    from .env import redefine_allowed
    with open(path, encoding="latin-1") as f:
        text = f.read().replace("\x00", "")
    r = Reader(text, interp)
    n = len(text)
    with redefine_allowed(interp):                    # system load: .REDEFINE T (5.4)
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
        try:
            _ev.evaluate(interp, obj)
        except Exception:
            pass                              # header / file-machinery forms


def install_package_system(interp) -> bool:
    """Load the authentic PACKAGE/ENTRY/USE/... over the bootstrap builtins.
    Returns True on success; on any failure leaves the Python builtins in place."""
    try:
        from . import eval as _ev
        from . import read_all
        from .env import redefine_allowed
        # scaffolding the source references
        with redefine_allowed(interp):                # system load: .REDEFINE T (5.4)
            for form in read_all(_SCAFFOLD):
                _ev.evaluate(interp, form)
        # load the real package definitions
        _load_resilient(interp, _NPCK)
        # a lenient FIND/LOAD (no on-disk library) and ensure USE got defined
        interp.gvals[("FIND/LOAD", None)] = T.Subr("FIND/LOAD", _find_load)
        ok = isinstance(interp.gvals.get(("USE", None)), T.Function)
        # the standard library-utility PACKAGE "L" (L-OBL / L-PATH and friends)
        if ok:
            _load_resilient(interp, _NL)
        return ok
    except Exception:
        return False
