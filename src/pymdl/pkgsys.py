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

``mdl/libmud/npck.26`` is the library distribution's own file, vendored
verbatim (kept in-tree so pymdl is self-contained).  The tree mirrors the ITS
SNAME layout: on the era tape npck.26 and nl.2 live in ``LIBMUD;`` beside
libmud.dat and libmud.nlib, so they live together here too.
"""

from __future__ import annotations

import os

from . import types as T
from .subrs.registry import subr

_NPCK = os.path.join(os.path.dirname(__file__), "mdl", "libmud", "npck.26")
# PACKAGE "L", the library-utility package (Lebling ch4.1.8): library listing
# functions plus the library-INdependent L-OBL (an atom's home OBLIST) and
# L-PATH (the OBLISTs in the current path).  The listing functions need the
# on-disk binary library (PACKAGE "LIB"), which pymdl doesn't have, so they
# define but don't run; L-OBL / L-PATH work (they only need <GET oblist OBLIST>).
_NL = os.path.join(os.path.dirname(__file__), "mdl", "libmud", "nl.2")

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
        pkgob = interp.gval("PKG-OB")  # the source sets this up itself
    except Exception:
        return None
    atom = getattr(pkgob, "table", {}).get(name)
    if atom is not None and interp.gassigned(atom.name, atom.oblist):
        return atom
    return None


# package-source second-names we recognise on disk (pymdl vendors interpreted
# MDL source, so ".mud" and friends -- not the FBIN/NBIN of L-SECOND-NAMES)
_PKG_EXTS = ("mud", "mud1", "mud56", "muddle", "mudl")


def _prefer_source(interp):
    """PYMDL_PREFER_SOURCE=1 (implied by PYMDL_NO_PDP10): look for a PACKAGE's
    SOURCE before its compiled object file.

    npck sets L-SECOND-NAMES to `["FBIN" "GBIN" "NBIN" ">"]` on ITS -- compiled
    first, source last.  That is right for the era, where compiled code ran
    natively, and backwards here, where an .fbin has to be EMULATED and the
    source can simply be interpreted.

    This is tailoring, not bending: 4.1.1 makes L-SECOND-NAMES a settable
    VECTOR and shows the search mechanism being adjusted for local needs.  The
    era file is untouched; only its VALUE is reordered afterwards, and only when
    asked.  Measured effect: GLUE, PURITY, CLEAN and PDUMP load every form from
    source with no emulator at all."""

    if not (os.environ.get("PYMDL_PREFER_SOURCE") or os.environ.get("PYMDL_NO_PDP10")):
        return
    try:
        v = interp.gval("L-SECOND-NAMES")
    except Exception:
        return
    items = list(getattr(v, "items", []))
    if not items:
        return
    src, obj = [], []
    for it in items:
        val = getattr(it, "value", "")
        # ">" is the ITS source (highest version); "MUD" is the Tenex one
        (src if val in (">", "MUD", "<") else obj).append(it)
    if not src:
        return
    interp.setg("L-SECOND-NAMES", T.Vector(src + obj))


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
            continue  # library file: binary LIBMUD, deferred
        if isinstance(el, T._Seq):  # a VECTOR directory spec
            items = list(getattr(el, "items", []))
            if not items:  # [] -> <SNAME> = the file root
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
        return False  # loading the LIB reader itself USEs packages:
    interp._in_library_load = True  # those resolve the ordinary ways
    try:
        return _library_load_1(interp, libname, pkg, check)
    finally:
        interp._in_library_load = False


def _with_its(interp, fn):
    """Run ``fn`` with ,MUDDLE held at 55: the LIB package and the era
    databases are ITS-shaped; the session personality is restored after."""
    prior = interp.gvals.get(("MUDDLE", None))
    interp.setg("MUDDLE", T.Fix(55))
    try:
        return fn()
    finally:
        if prior is not None:
            interp.gvals[("MUDDLE", None)] = prior


def _era_lib_find(interp, which):
    """The authentic §4.1.9 find (``which`` = "PACKAGE-FIND"/"ENTRY-FIND"/
    "DEFER-FIND") from the era LIB reader, loading the NLIB tool on demand
    (DB-OPEN!-LIB is the tell -- the catalog-backed boot builtins answer for
    the pymac library, not the era databases).  None when unavailable."""
    if interp.gvals.get(("DB-OPEN", "LIB")) is None:
        from . import mudbug

        try:
            _with_its(interp, lambda: mudbug.load_tool(interp, "NLIB"))
        except Exception:
            return None
    return interp.gvals.get((which, "LIB"))


def _library_second_name(interp):
    try:
        second = interp.gval("L-LIBRARY-NAME")
        return second.value if isinstance(second, T.String) else "NLIB"
    except Exception:
        return "NLIB"


def _era_libname(name):
    """The library element in the ITS spec shape the (ITS-personality) LIB
    reader parses: the Tenex system element PS:<MDLLIB>LIBMUD reads as
    MDLLIB;LIBMUD (the reader rebuilds specs with channel defaults prepended,
    and a Tenex form loses its directory in that reparse)."""
    return "MDLLIB;LIBMUD" if name.upper().startswith("PS:<MDLLIB>") else name


def _element_specs(interp, libname):
    """The library file specs a STRING path element denotes, in search order.
    Usually one; the ITS system element (sname LIBMUD) resolves to the era
    system database with the administered MDLLIB library shadowed behind it
    in the same candidate list -- era DB-OPEN reads ONE file, so the
    administered library is served as its own spec after the era one (the
    Tenex path names it directly as PS:<MDLLIB>LIBMUD)."""
    from .subrs.channels import _parse_filespec

    second = _library_second_name(interp)
    spec = T.String(_era_libname(libname) + " " + second)
    yield spec
    p = _parse_filespec([spec])
    if p and (p[1] or "").upper() == "LIBMUD":
        yield T.String("MDLLIB;" + (p[2] or "LIBMUD") + " " + second)


def _path_library_specs(interp):
    """(libname, spec) for each library file an L-SEARCH-PATH STRING element
    denotes ("<libname> <L-LIBRARY-NAME>") that exists under the file root."""
    from .subrs.channels import _candidate_paths

    try:
        elems = list(getattr(interp.gval("L-SEARCH-PATH"), "items", []))
    except Exception:
        elems = []
    for el in elems:
        if isinstance(el, T.String):
            for spec in _element_specs(interp, el.value):
                if any(_isfile_fast(p) for p in _candidate_paths(interp, [spec])):
                    yield el.value, spec


def _library_load_1(interp, libname, pkg, check):
    for spec in _element_specs(interp, libname):
        if _library_load_spec(interp, spec, pkg, check):
            return True
    return False


def _library_load_spec(interp, spec, pkg, check):
    from . import eval as _ev
    from .subrs.channels import _candidate_paths

    if not any(_isfile_fast(p) for p in _candidate_paths(interp, [spec])):
        return False
    if _shipped_only(interp, spec) and pkg.upper() not in _shipped_manifest()[0]:
        return False  # manifest miss-probe: not in the shipped lib
    pf = _era_lib_find(interp, "PACKAGE-FIND")
    if pf is None:
        return False
    try:
        fstr = _with_its(interp, lambda: _ev.apply_evaluated(interp, pf, [T.String(pkg), spec]))
    except Exception:
        return False
    if not isinstance(fstr, T.String):
        return False  # not in this library

    def from_file():
        for p in _candidate_paths(interp, [fstr]):
            if _try_load(interp, pkg, p, check):
                return True
        return False

    try:
        prefer_dat = not _T_false(interp.gval("L-USE-DATFILE"))
    except Exception:
        prefer_dat = False
    if prefer_dat:  # explicit §4.1.6 preference: datfile first
        return _datfile_fallback(interp, pkg, spec, check) or from_file()
    if from_file():
        return True
    # the datfile is interface stubs only (entry DECLs, no bodies): a LAST
    # resort below the vendored substitutes (tools with their pre-setups,
    # the pymac catalog).  Defer it; _autoload drains when everything misses.
    pend = getattr(interp, "_datfile_pending", None)
    if pend is not None:
        pend.append((pkg, spec))
        return False
    return _datfile_fallback(interp, pkg, spec, check)


def _datfile_fallback(interp, pkg, spec, check):
    """Load *pkg* from the library's datfile record (entry stubs carrying the
    era DECLs) -- §4.1.6's interface file, used when no real source serves."""
    from .subrs.nlibdb import s_datfile_load

    try:
        _with_its(interp, lambda: s_datfile_load(interp, [T.String(pkg), spec]))
    except Exception:
        return False
    return _pkg_atom(interp, check or pkg) is not None


_MANIFEST = None


def _shipped_manifest():
    """(package-names, entry-names) of the SHIPPED system library
    (mdl/mdllib/libmud.list, written by tools/build_mdllib.py).  A fast
    miss-probe only: hits go through the authentic LIB reader."""
    global _MANIFEST
    if _MANIFEST is None:
        from .subrs.channels import _MDLLIB

        pkgs, entries = set(), set()
        try:
            for line in open(os.path.join(_MDLLIB, "libmud.list")):
                parts = line.split()
                if len(parts) > 1 and parts[0] == "P":
                    pkgs.add(parts[1])
                elif len(parts) > 1 and parts[0] == "E":
                    entries.add(parts[1])
        except OSError:
            pass
        _MANIFEST = (pkgs, entries)
    return _MANIFEST


def _shipped_only(interp, spec):
    """True when *spec* resolves ONLY to the shipped system library -- the
    case the manifest may answer for, sparing the era-reader load on misses.
    A file-root library (a real site library) is never short-circuited."""
    from .subrs.channels import _MDLLIB, _candidate_paths

    existing = [p for p in _candidate_paths(interp, [spec]) if _isfile_fast(p)]
    return bool(existing) and all(os.path.dirname(os.path.abspath(p)) == _MDLLIB for p in existing)


def _tool_for_file(path):
    """The MUDBUG tool key when *path* is a vendored tool source (under the
    shipped library or the mudbug tree) -- such files load through
    load_tool so their pre-setup/pre-clear runs, exactly as a direct USE of
    the tool would."""
    from . import mudbug
    from .subrs.channels import _MDLLIB

    d = os.path.dirname(os.path.abspath(path))
    if d not in (os.path.abspath(_MDLLIB), os.path.abspath(mudbug._MUDBUG)):
        return None
    base = os.path.basename(path).lower()
    for tool, fname in mudbug.TOOLS.items():
        if fname == base or os.path.abspath(mudbug._tool_path(fname)) == os.path.abspath(path):
            return tool
    return None


def _try_load(interp, name, path, check=None):
    """Load ``path`` if it exists; return True iff ``check`` (default ``name``;
    the TRANSLATEd name when a translation is active) is then defined."""
    if not _isfile_fast(path):
        return False
    if path.endswith(".pym"):
        # a pymac 'binary': Python is this machine's compiled code, the peer
        # of an era FBIN -- the library records it, the pymac loader maps it in
        from . import pymaclib

        try:
            pymaclib.load(interp, name)
        except Exception:
            pass
        return _pkg_atom(interp, check or name) is not None
    tool = _tool_for_file(path)
    if tool is not None:
        from . import mudbug

        try:
            mudbug.load_tool(interp, tool)
        except Exception:
            pass
        return _pkg_atom(interp, check or name) is not None
    if getattr(interp, "_nonpackage_load", 0):
        # 4.1.5's TRANSLATE-to-FALSE: load the file with its package framing
        # skipped, so its ATOMs intern in <1 .OBLIST>
        _load_without_package_framing(interp, path)
        return True
    try:
        _load_resilient(interp, path)
    except Exception:
        pass
    return _pkg_atom(interp, check or name) is not None


_PKG_FRAMING = (
    "PACKAGE",
    "RPACKAGE",
    "ENTRY",
    "RENTRY",
    "ENDPACKAGE",
    "USE-TOTAL",
    "IN-COLLECTION",
    "END-COLLECTION",
)


def _load_without_package_framing(interp, path):
    """FLOAD *path*, skipping its <PACKAGE>/<ENTRY>/<ENDPACKAGE> forms: the
    file's definitions land in the ambient environment (4.1.5)."""
    from . import eval as _ev
    from .reader import _SKIP, Reader

    with open(path, encoding="latin-1") as f:
        text = f.read().replace("\x00", "")
    r = Reader(text, interp)
    while True:
        try:
            r._skip_ws()
        except Exception:
            break
        if r.i >= len(text):
            break
        try:
            obj = r.read()
        except Exception:
            break
        if obj is _SKIP:
            continue
        head = None
        if isinstance(obj, T.Form) and getattr(obj, "items", None):
            head = getattr(obj.items[0], "name", None)
        if head in _PKG_FRAMING:
            continue
        try:
            _ev.evaluate(interp, obj)
        except Exception:
            pass


def _autoload(interp, name, check=None):
    """Find and load package ``name`` (ch2.3.2 / 4.1.1) -- the search proper
    (_autoload_1), then, only when EVERYTHING misses, any library datfile
    records the path offered (interface stubs are the very last resort)."""
    prior = getattr(interp, "_datfile_pending", None)
    interp._datfile_pending = pending = []
    try:
        _autoload_1(interp, name, check)
    finally:
        interp._datfile_pending = prior
    if _pkg_atom(interp, check or name) is None:
        for pkg, spec in pending:
            if _datfile_fallback(interp, pkg, spec, check):
                return


def _autoload_1(interp, name, check=None):
    """The search proper (ch2.3.2 / 4.1.1):
    the L-SEARCH-PATH IN ORDER first, exactly as era USE does -- STRING
    elements are binary library databases (consulted via the authentic LIB
    reader), VECTOR elements are source directories.  Only when the path
    yields nothing do the vendored substitutes serve: the MUDBUG tools (with
    their deps/pre-setup), the pymac (compiled) catalog, the LUP text
    catalog, and finally explicit ``_package_dirs`` / the vendored tree."""
    from . import mudbug, pymaclib

    # PREFER THE PYMAC.  A pymac is this machine's COMPILED code -- the peer of
    # an era FBIN, not a shim (the pymac peer doctrine) -- so preferring it is
    # the same instinct that puts "FBIN" first in L-SECOND-NAMES: take the
    # compiled form when there is one.  Here it is also the pure-Python one,
    # which an .fbin can never be: an .fbin has to be EMULATED.
    #
    # Ahead of the search path, so a mounted era corpus no longer shadows it.
    # The era archaeology entry point is unaffected -- load_tool("NLUP") reaches
    # the authentic package directly and does not come through here.
    if name in pymaclib.catalog(interp):
        try:
            pymaclib.load(interp, name)
        except Exception:
            pass
        if _pkg_atom(interp, name) is not None:
            return
    bases = (name.lower(), name, name.upper())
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
        if isinstance(el, T._Seq) and fr:  # a VECTOR directory spec
            items = list(getattr(el, "items", []))
            if not items:
                d, secs = fr, default_secs  # [] -> <SNAME> = the file root
            else:
                d0 = items[0]
                d = os.path.join(fr, d0.value.lower()) if isinstance(d0, T.String) else fr
                secs = [
                    s.value.lower() for s in items[1:] if isinstance(s, T.String)
                ] or default_secs
            for base in bases:
                for ext in secs:
                    if ext == ">":
                        # the ITS "newest version" second name: any extension,
                        # highest numeric version first, then source names --
                        # era "LSRTNS >" found "lsrtns 20"; here it finds
                        # lsrtns.mud/lsrtns.20 alike.  Ties are broken by
                        # source extension, then by name, never by the order
                        # the directory happens to list: on btrfs "twoway.fbin"
                        # listed before "twoway.mud", and the tie went to the
                        # object file.
                        import glob as _g

                        def _vkey(pp):
                            e = pp.rsplit(".", 1)[-1]
                            if e.isdigit():
                                return (0, -int(e), pp)
                            return (1 if e.lower() in _PKG_EXTS else 2, 0, pp)

                        for pp in sorted(_g.glob(os.path.join(d, base + ".*")), key=_vkey):
                            if _try_load(interp, name, pp, check):
                                return
                        continue
                    if _try_load(interp, name, os.path.join(d, base + "." + ext), check):
                        return
    if name.upper() in mudbug.TOOLS:  # documented dev tools (deps/pre-setup)
        try:
            mudbug.load_tool(interp, name)
        except Exception:
            pass
        return
    if name in pymaclib.catalog(interp):  # a pymac (compiled) PACKAGE
        try:
            pymaclib.load(interp, name)
        except Exception:
            pass
        if _pkg_atom(interp, name) is not None:
            return
    from . import pymaclib as _pl  # library catalogs (LUP, §4.1.10):

    cat = _pl.library_catalog(interp).get(name)  # the library points at the file
    if cat and cat.get("file") and _try_load(interp, name, cat["file"]):
        return
    # ... and the SHIPPED SYSTEM LIBRARY's own sources, beside the MUDBUG tree.
    # This is the last thing tried before the datfile drain, and it has to be
    # tried before it: a library INDEX holds POINTERS (ch4), so when the
    # purified group behind them is absent -- as it is here, pymdl having no
    # sav.file -- the index's answer is a set of entry STUBS that die on the
    # first call (<USE "DATIME"> then <DATE> gave GVAL of unassigned atom).
    # Where the tree carries the package's own MDL, that runs.  Not a
    # preference over the era: on ITS the group WAS there, and with it missing
    # the era would have found no package and gone on down the path, which is
    # what this makes pymdl do.
    # _MDLLIB is the LIBRARY directory -- a BUILD output: tools/build_mdllib.py
    # copies each package's file there and points the library at the copy, as
    # ch4.1.10 says to ("the PACKAGE's object file should be copied to the
    # appropriate library directory ... and the library pointed at that copy").
    # _MPROG is where the SOURCES of pymdl's own library packages live, which
    # is the era's home for them too -- MPROG; is on npck's default
    # L-SEARCH-PATH, as ["DSK" "MPROG" ">"].  Searching it means a checkout
    # with no library BUILT still finds them.
    from .subrs.channels import _MDLLIB, _MPROG

    # ...and the root of the vendored MDL tree, where the loose programs live:
    # MAT (the 1982 cross-reference lister, 5609/mdllib) and INQUIRE (1976
    # MPROG2) are packages a user USEs, and nothing else reached them
    for d in list(getattr(interp, "_package_dirs", None) or []) + [
        mudbug._MUDBUG,
        _MDLLIB,
        _MPROG,
        os.path.dirname(_MPROG),
    ]:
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
_ENTRY_RE = _re.compile(r"<(R?)ENTRY\s+([^>]*)>")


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
    # the tools served from elsewhere than the MUDBUG directory (LUP is
    # libmud/nlup.72, the era file under its ITS name): their <ENTRY>s index
    # too, so a bare <LUP-ACT ...> autoloads the era package as <TRACE ...>
    # autoloads TRACE.  _tool_for_file recognises the path, so the load goes
    # through load_tool and its deps and pre-setup.
    from .mudbug import _tool_path

    for fname in TOOLS.values():
        if "/" in fname:
            files.add(_tool_path(fname))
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
        sources[pkg] = {
            "file": path,
            "rpackage": m.group(1) == "R",
            "entries": ent,
            "rentries": rent,
        }
    # the vendored MUDBUG tools advertise their PACKAGE name as an entry too,
    # so a bare <TRACE ...> etc. dynamically loads the tool
    from . import mudbug as _mb

    for tool, fname in TOOLS.items():
        idx.setdefault(tool, set()).add(tool)
        sources.setdefault(
            tool,
            {
                "file": _mb._tool_path(fname),  # slash-form entries live under mdl/
                "rpackage": False,
                "entries": [tool],
                "rentries": [],
            },
        )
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
            return None  # input exhausted: none
        try:
            n = int(line)
        except ValueError:
            w("\n")
            continue  # a non-FIX answer re-asks, as npck does
        if n == 0:
            return None
        if 1 <= n <= len(pkgs):
            return pkgs[n - 1]
        w("\n")


def _era_entry_find(interp, pname):
    """§4.1.2: ENTRY-FIND over the current libraries -- the PACKAGEs (with
    their recorded files) containing an ENTRY named *pname*, in path order.
    Empty when no era library on L-SEARCH-PATH answers."""
    if getattr(interp, "_in_library_load", False):
        return []
    out, seen = [], set()
    interp._in_library_load = True
    try:
        from . import eval as _ev

        for libname, spec in _path_library_specs(interp):
            if _shipped_only(interp, spec) and pname.upper() not in _shipped_manifest()[1]:
                continue  # manifest miss-probe
            ef = _era_lib_find(interp, "ENTRY-FIND")
            if ef is None:
                return []
            try:
                r = _with_its(
                    interp, lambda: _ev.apply_evaluated(interp, ef, [T.String(pname), spec])
                )
            except Exception:
                continue
            items = list(getattr(r, "items", []))  # groups of four (§4.1.9)
            for k in range(0, len(items) - 3, 4):
                pkg, fname = items[k], items[k + 1]
                if isinstance(pkg, T.String) and pkg.value not in seen:
                    seen.add(pkg.value)
                    out.append((pkg.value, fname.value if isinstance(fname, T.String) else None))
    finally:
        interp._in_library_load = False
    return out


def _era_defer_find(interp, pkg):
    """§4.1.3/§4.1.9: DEFER-FIND over the current libraries -- (entries,
    rentries) pname lists for *pkg* from the first era library that knows it,
    or None.  USE-DEFER requires the package to be IN a current library."""
    if getattr(interp, "_in_library_load", False):
        return None
    interp._in_library_load = True
    try:
        from . import eval as _ev

        for libname, spec in _path_library_specs(interp):
            if _shipped_only(interp, spec) and pkg.upper() not in _shipped_manifest()[0]:
                continue  # manifest miss-probe
            df = _era_lib_find(interp, "DEFER-FIND")
            if df is None:
                return None
            try:
                r = _with_its(
                    interp, lambda: _ev.apply_evaluated(interp, df, [T.String(pkg), spec])
                )
            except Exception:
                continue
            items = list(getattr(r, "items", []))
            if len(items) >= 5:
                # [rpackage? name file entries rentries] per §4.1.9 -- but the
                # authentic nlib fills the two lists in the opposite order for
                # plain-ENTRY packages, so take both as the deferable names
                ents = [
                    s.value
                    for s in list(getattr(items[3], "items", []))
                    + list(getattr(items[4], "items", []))
                    if isinstance(s, T.String)
                ]
                return ents, []
    finally:
        interp._in_library_load = False
    return None


def _dynamic_load(interp, pname):
    """ch4.1.2: an undefined INITIAL-OBLIST reference to *pname* -- find the
    PACKAGE that ENTRYs it, USE it, and return the entry's value (or None if no
    such package, or dynamic loading is disabled by L-NO-MAGIC).  More than one
    candidate PACKAGE (or L-ALWAYS-INQUIRE, §4.1.7) asks the user which.

    The entry->package question goes to the CURRENT LIBRARIES first, through
    the authentic ENTRY-FIND (§4.1.2 "determines if there are any PACKAGEs in
    the current libraries which contain an ENTRY with the same name"); the
    scanned source/catalog index answers only when no library does."""
    try:
        if not _T_false(interp.gval("L-NO-MAGIC")):
            return None
    except Exception:
        pass  # unset => magic on (default)
    era = _era_entry_find(interp, pname)
    if era:
        pkgs = [p for p, _ in era]
        interp.__dict__.setdefault("_pkg_sources", {}).update(
            {
                p: {"file": f, "rpackage": False, "entries": [pname], "rentries": []}
                for p, f in era
                if f
            }
        )
    else:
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
            return None  # "0  none -- generate error"
    else:
        pkg = pkgs[0]
    from . import eval as _ev
    from .reader import Reader

    try:
        _ev.evaluate(interp, Reader('<USE "%s">' % pkg, interp).read())
    except Exception:
        return None
    # era L-HANDLER epilogue: <SUBSTITUTE <LOOKUP pn pkg-oblist> <REMOVE atm>>
    # -- the erring INITIAL atom is REMOVEd and replaced heap-wide by the
    # package's entry atom (ch22.9.1), so every existing reference -- the
    # erring FORM included -- and every later READ resolve to the entry.
    from .reader import _oblist_path

    new_atom = None
    for ob in _oblist_path(interp) or []:
        if getattr(ob, "name", None) == "INITIAL":
            continue
        a = ob.find(pname) if hasattr(ob, "find") else None
        if a is not None:
            new_atom = a
            break
    if isinstance(new_atom, T.Atom):
        ini = interp.oblists.get("INITIAL")
        old = ini.table.get(pname) if ini is not None else None
        if isinstance(old, T.Atom) and old is not new_atom:
            ini.table.pop(pname, None)  # <REMOVE atm>
            old._homeless = True
            from .subrs.builtins2 import s_substitute

            try:
                s_substitute(interp, [new_atom, old])
            except Exception:
                pass
    return _resolve_on_path(interp, pname)


def _T_false(o):
    return isinstance(o, T.False_)


_DIR_MEMO: dict = {}  # abs dir -> (mtime_ns, frozenset of names)


def _isfile_fast(path):
    """os.path.isfile through a per-directory listing keyed on the DIRECTORY's
    mtime.  Package probing asks about many names in few directories -- every
    USE probes each search-path element for several extensions -- so one stat
    of the directory answers all of them, where isfile stats every candidate.
    Creating or deleting a file updates the directory's mtime, so the cache
    invalidates itself; the tests that write a .mud and immediately USE it
    stay correct.  Sampled at 2.7%% of an era-compiler load in isfile alone.
    """
    d, name = os.path.split(os.path.abspath(path))
    try:
        mt = os.stat(d).st_mtime_ns
    except OSError:
        return False
    c = _DIR_MEMO.get(d)
    if c is None or c[0] != mt:
        try:
            names = frozenset(os.listdir(d))
        except OSError:
            names = frozenset()
        _DIR_MEMO[d] = c = (mt, names)
    if name not in c[1]:
        return False
    return os.path.isfile(path)  # it exists; make sure it is a FILE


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
    if name is None:
        # 4.1.5: "If new is FALSE ... its ATOMs will appear on the DEFAULT
        # OBLIST or <1 .OBLIST>" -- the file is still LOADED, just without
        # package oblists: FLOAD it with the PACKAGE/ENTRY forms neutered
        return _load_as_non_package(interp, requested)
    a = _pkg_atom(interp, name)
    if a is not None:
        return a
    # a TRANSLATE (§4.1.5) "does not change the searching and loading procedure,
    # only the names" -- search under the REQUESTED name; the loaded file's own
    # <PACKAGE ...> applies the translation and registers the translated name.
    _autoload(interp, requested, check=name)
    a = _pkg_atom(interp, name)
    if a is not None:
        _noisy(interp, requested, name)  # §4.1.7 L-NOISY: announce the load
    # faithful: a package that can't be found is FALSE, so USE signals
    # PACKAGE name NOT-FOUND (npck USE) rather than silently doing nothing.
    return a if a is not None else T.False_()


def _load_as_non_package(interp, requested):
    """Load package file ``requested`` with no package oblists (4.1.5's
    TRANSLATE-to-FALSE): its <PACKAGE>/<ENTRY>/<RENTRY>/<ENDPACKAGE> forms
    become no-ops, so every ATOM it reads interns in <1 .OBLIST>."""
    interp._nonpackage_load = getattr(interp, "_nonpackage_load", 0) + 1
    try:
        _autoload(interp, requested)
    finally:
        interp._nonpackage_load -= 1
    _noisy(interp, requested, requested)
    return T.Atom("T")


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
    from .env import redefine_allowed
    from .reader import _SKIP, Reader

    with open(path, encoding="latin-1") as f:
        text = f.read().replace("\x00", "")
    r = Reader(text, interp)
    n = len(text)
    # the FUNCTIONs defined here stand for era code that was COMPILED (the
    # LIBMUD npck fbin): DEFINE marks them so an EVALTYPE/APPLYTYPE laid on a
    # built-in TYPE by user code (<EVALTYPE ATOM ,LVAL>) does not reach into
    # them -- compiled code carries no EVAL dispatch (pymac-peer doctrine)
    interp._sys_load = getattr(interp, "_sys_load", 0) + 1
    try:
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
                try:
                    _ev.evaluate(interp, obj)
                except Exception as exc:
                    # by design resilient (assembler headers, file machinery) --
                    # but silent skips have hidden real losses (timfcn's DAYS), and an
                    # env var nobody sets is not a report.  RECORD every skip on the
                    # interpreter so a caller can count and inspect them without
                    # re-running under PYMDL_LOAD_DEBUG: an <ENTRY> that signalled
                    # ALREADY-USED-ELSEWHERE vanished here for a whole round, while
                    # the era-compiler driver called the load clean.
                    items = getattr(obj, "items", None)
                    interp.__dict__.setdefault("_load_skips", []).append(
                        (
                            os.path.basename(path),
                            start,
                            (getattr(items[0], "name", "") if items else ""),
                            str(exc)[:120],
                        )
                    )
                    if os.environ.get("PYMDL_LOAD_DEBUG"):
                        head = ""
                        items = getattr(obj, "items", None)
                        if items:
                            head = getattr(items[0], "name", "")
                        print(
                            "  [load-skip] %s @%d <%s ...>: %s"
                            % (os.path.basename(path), start, head, str(exc)[:80])
                        )
    finally:
        interp._sys_load -= 1


def install_package_system(interp, after_npck=None) -> bool:
    """Load the authentic PACKAGE/ENTRY/USE/... over the bootstrap builtins.
    Returns True on success; on any failure leaves the Python builtins in place.

    ``after_npck`` runs between npck and the library-utility package -- the one
    point in the boot where the era's own order matters (see _assign_null in
    __init__): npck must see NULL undefined, and nl.2 must see it defined."""
    try:
        from . import eval as _ev
        from . import read_all
        from .env import redefine_allowed

        # scaffolding the source references
        with redefine_allowed(interp):  # system load: .REDEFINE T (5.4)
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
        # Did npck really define USE?  Ask that, not "is it a Python
        # T.Function": with PYMDL_PYCOMPILE_ALL, DEFINE compiles USE and it
        # becomes an RSUBR, this gate went FALSE, and nl.2 was silently
        # skipped -- the whole PACKAGE "L" absent, L-LISTP and friends
        # unassigned, and L-LOAD left as npck's MDL FUNCTION.  That was
        # recorded as the largest cluster of compiled-code divergences and
        # diagnosed as a compiler bug in USE's oblist splicing; it was this
        # line.  What matters here is that USE is APPLICABLE.
        _use = interp.gvals.get(("USE", None))
        ok = _use is not None and T.is_applicable(_use)
        _prefer_source(interp)
        if after_npck is not None:
            after_npck(interp)
        # the standard library-utility PACKAGE "L" (L-OBL / L-PATH and friends)
        if ok:
            _load_resilient(interp, _NL)
            # back the read-only L-* utilities with the pymac-library catalog
            # (ch4.1.8), replacing the binary-library-dependent versions
            from . import pymaclib

            pymaclib.install_library_api(interp)
            # nl's <USE "LIB" "PKG" "SORTX"> can pull the ERA library world in
            # (under the ITS personality the path reaches the vendored system
            # LIBMUD, which carries LIB and SORTX), and that load re-SETGs
            # FIND/LOAD with npck's own -- which ERRORS when the path
            # exhausts instead of falling to the vendored substitutes.
            # Re-install the shim over every atom it landed on, as above.
            for key in [k for k in interp.gvals if k[0] == "FIND/LOAD"]:
                interp.gvals[key] = shim
            interp.gvals[("FIND/LOAD", None)] = shim
        return ok
    except Exception:
        return False
