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
<SETG L-ALWAYS-INQUIRE <>>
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


def _library_load(interp, libname, pkg, check=None):
    """A STRING element of L-SEARCH-PATH names a binary library (§4.1.1/4.1.8):
    look ``pkg`` up in that era ``.nlib`` database through the authentic LIB
    package and load it -- the recorded source file when it resolves under the
    file root, else the package's datfile record (entry stubs carrying the era
    DECLs).  With ``<SETG L-USE-DATFILE T>`` the datfile is preferred, per
    npck's USE-DATFILE.  The library file is ``"<libname> <L-LIBRARY-NAME>"``
    (default NLIB); a path element whose library file doesn't exist is skipped.

    The LIB package and the databases are ITS-shaped, so ,MUDDLE is held at 55
    around the tool load and the finds (the NLIB pre-setup personality),
    without disturbing the session's own personality."""
    if getattr(interp, "_in_library_load", False):
        return False          # loading the LIB reader itself USEs packages:
    interp._in_library_load = True    # those resolve the ordinary ways
    try:
        return _library_load_1(interp, libname, pkg, check)
    finally:
        interp._in_library_load = False


def _library_load_1(interp, libname, pkg, check):
    from .subrs.system import _candidate_paths
    from . import eval as _ev
    try:
        second = interp.gval("L-LIBRARY-NAME")
        second = second.value if isinstance(second, T.String) else "NLIB"
    except Exception:
        second = "NLIB"
    spec = T.String(libname + " " + second)
    if not any(os.path.isfile(p) for p in _candidate_paths(interp, [spec])):
        return False

    def _with_its(fn):
        prior = interp.gvals.get(("MUDDLE", None))
        interp.setg("MUDDLE", T.Fix(55))
        try:
            return fn()
        finally:
            if prior is not None:
                interp.gvals[("MUDDLE", None)] = prior

    # the §4.1.9 finds exist as catalog-backed builtins from boot; the era
    # database needs the AUTHENTIC LIB reader, whose load overrides them --
    # DB-OPEN!-LIB exists only once nlib.mud has loaded
    if interp.gvals.get(("DB-OPEN", "LIB")) is None:
        from . import mudbug
        try:
            _with_its(lambda: mudbug.load_tool(interp, "NLIB"))
        except Exception:
            return False
    pf = interp.gvals.get(("PACKAGE-FIND", "LIB"))
    if pf is None:
        return False
    try:
        fstr = _with_its(lambda: _ev.apply_evaluated(
            interp, pf, [T.String(pkg), spec]))
    except Exception:
        return False
    if not isinstance(fstr, T.String):
        return False                              # not in this library

    def from_file():
        for p in _candidate_paths(interp, [fstr]):
            if _try_load(interp, pkg, p, check):
                return True
        return False

    def from_datfile():
        from .subrs.nlibdb import s_datfile_load
        try:
            _with_its(lambda: s_datfile_load(interp, [T.String(pkg), spec]))
        except Exception:
            return False
        return _pkg_atom(interp, check or pkg) is not None

    try:
        prefer_dat = not _T_false(interp.gval("L-USE-DATFILE"))
    except Exception:
        prefer_dat = False
    order = (from_datfile, from_file) if prefer_dat else (from_file, from_datfile)
    return order[0]() or order[1]()


def _try_load(interp, name, path, check=None):
    """Load ``path`` if it exists; return True iff ``check`` (default ``name``;
    the TRANSLATEd name when a translation is active) is then defined."""
    if not os.path.isfile(path):
        return False
    try:
        _load_resilient(interp, path)
    except Exception:
        pass
    return _pkg_atom(interp, check or name) is not None


def _autoload(interp, name, check=None):
    """Find and load package ``name``'s source the proper way (ch2.3.2 / 4.1.1):
    the vendored MUDBUG tools via their dedicated loader; else a <name>.<ext> file
    located by L-SEARCH-PATH / L-SECOND-NAMES (or an explicit ``_package_dirs`` /
    the vendored tree), READ/EVALed so its <PACKAGE ...> defines it."""
    from . import mudbug, pymaclib
    if name.upper() in mudbug.TOOLS:              # documented dev tools (deps/pre-setup)
        try:
            mudbug.load_tool(interp, name)
        except Exception:
            pass
        return
    if name in pymaclib.catalog(interp):          # a pymac (compiled) PACKAGE
        try:
            pymaclib.load(interp, name)
        except Exception:
            pass
        if _pkg_atom(interp, name) is not None:
            return
    from . import pymaclib as _pl                 # library catalogs (LUP, §4.1.10):
    cat = _pl.library_catalog(interp).get(name)   # the library points at the file
    if cat and cat.get("file") and _try_load(interp, name, cat["file"]):
        return
    bases = (name.lower(), name, name.upper())
    # §4.1.1: the library search path IN ORDER -- STRING elements are binary
    # library databases (consulted via the authentic LIB reader), VECTOR
    # elements are source directories
    fr = getattr(interp, "_file_root", None)
    default_secs = _second_names(interp)
    try:
        elems = list(getattr(interp.gval("L-SEARCH-PATH"), "items", []))
    except Exception:
        elems = []
    for el in elems:
        if isinstance(el, T.String):
            if _library_load(interp, el.value, name, check):
                return
            continue
        if isinstance(el, T._Seq) and fr:         # a VECTOR directory spec
            items = list(getattr(el, "items", []))
            if not items:
                d, secs = fr, default_secs        # [] -> <SNAME> = the file root
            else:
                d0 = items[0]
                d = (os.path.join(fr, d0.value.lower())
                     if isinstance(d0, T.String) else fr)
                secs = [s.value.lower() for s in items[1:]
                        if isinstance(s, T.String)] or default_secs
            for base in bases:
                for ext in secs:
                    if _try_load(interp, name, os.path.join(d, base + "." + ext),
                                 check):
                        return
    for d in list(getattr(interp, "_package_dirs", None) or []) + [mudbug._MUDBUG]:
        for base in bases:
            for ext in _PKG_EXTS:
                if _try_load(interp, name, os.path.join(d, base + "." + ext), check):
                    return


# --- dynamic (implicit) loading, ch4.1.2 ----------------------------------
# When an undefined ATOM on the INITIAL OBLIST is applied (or GVAL'd), an
# ENTRY -> PACKAGE map says which PACKAGE provides it; we USE that PACKAGE and
# continue with the entry's value.  The real Library System reads this map from
# the binary library; with no binary library we derive it by scanning the
# package *sources* on the search path for their <PACKAGE>/<ENTRY> declarations.

import re as _re

_PKG_RE = _re.compile(r'<(R?)PACKAGE\s+"([^"]+)"')
_ENTRY_RE = _re.compile(r'<(R?)ENTRY\s+([^>]*)>')


def _entry_index(interp):
    """{entry-pname: {package-name, ...}} from scanning package sources on the
    search path (cached on the interp).  Approximate (regex over <ENTRY ...>),
    which is enough to resolve a console reference to its PACKAGE (ch4.1.2).
    Also builds ``interp._pkg_sources`` = {package: {file, rpackage, entries,
    rentries}} for the §4.1.9 finds and the ask-which display."""
    idx = interp.__dict__.get("_entry_index")
    if idx is not None:
        return idx
    idx = {}
    sources = {}
    from .mudbug import _MUDBUG, TOOLS
    files = set()
    for d, secs in _search_dirs(interp):
        exts = tuple("." + e for e in list(secs) + list(_PKG_EXTS))
        try:
            for fn in os.listdir(d):
                if fn.lower().endswith(exts):
                    files.add(os.path.join(d, fn))
        except OSError:
            pass
    for d in list(getattr(interp, "_package_dirs", None) or []) + [_MUDBUG]:
        exts = tuple("." + e for e in _PKG_EXTS)
        try:
            for fn in os.listdir(d):
                if fn.lower().endswith(exts):
                    files.add(os.path.join(d, fn))
        except OSError:
            pass
    for path in files:
        try:
            text = open(path, encoding="latin-1").read()
        except OSError:
            continue
        m = _PKG_RE.search(text)
        if not m:
            continue
        pkg = m.group(2)
        ent, rent = [], []
        for em in _ENTRY_RE.finditer(text):
            names = em.group(2).split()
            (rent if em.group(1) == "R" else ent).extend(names)
            for atom in names:
                idx.setdefault(atom, set()).add(pkg)
        sources[pkg] = {"file": path, "rpackage": m.group(1) == "R",
                        "entries": ent, "rentries": rent}
    # the vendored MUDBUG tools advertise their PACKAGE name as an entry too,
    # so a bare <TRACE ...> etc. dynamically loads the tool
    for tool, fname in TOOLS.items():
        idx.setdefault(tool, set()).add(tool)
        sources.setdefault(tool, {"file": os.path.join(_MUDBUG, fname),
                                  "rpackage": False, "entries": [tool],
                                  "rentries": []})
    # pymac (compiled) packages and LUP library catalogs contribute theirs too
    from . import pymaclib
    for entry, pkgs in pymaclib.entry_index(interp).items():
        idx.setdefault(entry, set()).update(pkgs)
    for name, info in pymaclib.library_catalog(interp).items():
        for e in info["entries"] + info["rentries"]:
            idx.setdefault(e, set()).add(name)
    interp._pkg_sources = sources
    interp._entry_index = idx
    return idx


def _resolve_on_path(interp, pname):
    """The value of the ATOM named *pname* reachable on the current .OBLIST path
    (after a USE has spliced a package in), or None."""
    from .reader import _oblist_path
    for ob in _oblist_path(interp):
        a = getattr(ob, "table", {}).get(pname)
        if a is not None:
            try:
                return interp.head_value(a.name, a.oblist)
            except Exception:
                pass
    return None


def _pkg_file_of(interp, pkg):
    """The file the library points at for *pkg* (for the ask-which display and
    the §4.1.9 finds), or the library name when only a datfile advertises it."""
    src = interp.__dict__.get("_pkg_sources", {}).get(pkg)
    if src:
        return src["file"]
    from . import pymaclib
    info = pymaclib.all_packages(interp).get(pkg)
    if info:
        return info.get("path") or info.get("library") or "LIBMUD"
    return "LIBMUD"


def _disp_choice(interp, pname, pkgs):
    """The ch4.1.2 ask-which dialog (npck's DISP-CHOICE, format preserved):
    display the candidate PACKAGEs and read a number; 0 (or end of input) means
    "none -- generate error".  Returns the chosen package name or None."""
    out = getattr(interp, "out", None)
    w = out.write if out is not None else (lambda s: None)
    w("\nTo get %s dynamically load\n0\tnone -- generate error\n" % pname)
    for n, pkg in enumerate(pkgs, 1):
        w("%d\t%s  from    %s\n" % (n, pkg, _pkg_file_of(interp, pkg)))
    while True:
        w("# to load?  ")
        try:
            line = interp._read_line().strip()
        except SystemExit:
            return None                       # input exhausted: none
        try:
            n = int(line)
        except ValueError:
            w("\n")
            continue                          # a non-FIX answer re-asks, as npck does
        if n == 0:
            return None
        if 1 <= n <= len(pkgs):
            return pkgs[n - 1]
        w("\n")


def _dynamic_load(interp, pname):
    """ch4.1.2: an undefined INITIAL-OBLIST reference to *pname* -- find the
    PACKAGE that ENTRYs it, USE it, and return the entry's value (or None if no
    such package, or dynamic loading is disabled by L-NO-MAGIC).  More than one
    candidate PACKAGE (or L-ALWAYS-INQUIRE, §4.1.7) asks the user which."""
    try:
        if not _T_false(interp.gval("L-NO-MAGIC")):
            return None
    except Exception:
        pass                                          # unset => magic on (default)
    pkgs = sorted(_entry_index(interp).get(pname) or ())
    if not pkgs:
        return None
    inquire = False
    try:
        inquire = not _T_false(interp.gval("L-ALWAYS-INQUIRE"))
    except Exception:
        pass
    if len(pkgs) > 1 or inquire:
        pkg = _disp_choice(interp, pname, pkgs)
        if pkg is None:
            return None                                # "0  none -- generate error"
    else:
        pkg = pkgs[0]
    from . import eval as _ev
    from .reader import Reader
    try:
        _ev.evaluate(interp, Reader('<USE "%s">' % pkg, interp).read())
    except Exception:
        return None
    return _resolve_on_path(interp, pname)


def _T_false(o):
    return isinstance(o, T.False_)


def _find_load(interp, args):
    """FIND/LOAD: return an already-defined package's ATOM (so USE splices its
    OBLIST); otherwise locate and load its source from disk and return the now-
    defined ATOM (ch2.3.2 -- USE loads an undefined package).  Only if no source
    can be found does it fall back to T (USE then does nothing).  A TRANSLATE'd
    name is honored so <USE old> finds the package loaded as new."""
    if not args or not isinstance(args[0], T.String):
        return T.Atom("T")
    requested = args[0].value
    name = _translate_name(interp, requested)
    if name is None:                              # translated to FALSE: non-package
        return T.Atom("T")
    a = _pkg_atom(interp, name)
    if a is not None:
        return a
    # a TRANSLATE (§4.1.5) "does not change the searching and loading procedure,
    # only the names" -- search under the REQUESTED name; the loaded file's own
    # <PACKAGE ...> applies the translation and registers the translated name.
    _autoload(interp, requested, check=name)
    a = _pkg_atom(interp, name)
    if a is not None:
        _noisy(interp, requested, name)           # §4.1.7 L-NOISY: announce the load
    # faithful: a package that can't be found is FALSE, so USE signals
    # PACKAGE name NOT-FOUND (npck USE) rather than silently doing nothing.
    return a if a is not None else T.False_()


def _noisy(interp, requested, loaded):
    """§4.1.7: with ,L-NOISY true (the initial state), print the name of a
    PACKAGE whenever it is loaded -- npck's format: /NAME (with =translation
    when a TRANSLATE is in effect)."""
    try:
        noisy = not _T_false(interp.gval("L-NOISY"))
    except Exception:
        noisy = True
    if not noisy:
        return
    out = getattr(interp, "out", None)
    if out is None:
        return
    out.write("/" + requested)
    if loaded != requested:
        out.write("=" + (loaded if loaded else "<>"))
    out.write(" ")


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
        # a lenient FIND/LOAD (no on-disk library) and ensure USE got defined.
        # npck's own FIND/LOAD is an IPKG internal (now that its <BLOCK
        # (<MOBLIST IPKG!-PKG!-PACKAGE 23> ...)> parses) -- override it at
        # every atom it landed on, so USE calls the shim
        shim = T.Subr("FIND/LOAD", _find_load)
        for key in [k for k in interp.gvals if k[0] == "FIND/LOAD"]:
            interp.gvals[key] = shim
        interp.gvals[("FIND/LOAD", None)] = shim
        # ch4.1.2 dynamic loader: eval/GVAL call this on an undefined INITIAL atom
        interp._dyn_load = lambda pname: _dynamic_load(interp, pname)
        ok = isinstance(interp.gvals.get(("USE", None)), T.Function)
        # the standard library-utility PACKAGE "L" (L-OBL / L-PATH and friends)
        if ok:
            _load_resilient(interp, _NL)
            # back the read-only L-* utilities with the pymac-library catalog
            # (ch4.1.8), replacing the binary-library-dependent versions
            from . import pymaclib
            pymaclib.install_library_api(interp)
        return ok
    except Exception:
        return False
