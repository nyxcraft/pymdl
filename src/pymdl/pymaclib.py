"""A pymdl-native 'library' of pymac packages (docs/mdl-environment ch4).

Instead of the PDP-10 binary LIBMUD database (a hash-bucketed word-packed file),
a *library* here is simply a **directory of pymac modules** -- Python stand-ins
for compiled MDL PACKAGEs.  Each module declares its package with module-level
metadata and a ``register`` hook::

    PACKAGE  = "FOO"            # the PACKAGE it provides
    ENTRIES  = ["FOO", "BAR"]   # its <ENTRY> pnames
    RENTRIES = []               # optional <RENTRY> (ROOT) pnames
    def register(interp):       # install the entry definitions (the 'code')
        from pymdl.pymaclib import define_entry
        define_entry(interp, "FOO", lambda interp, args: ...)

The catalog (ENTRY/PACKAGE -> file maps that LIBMUD's two hash tables provide)
is built by reading that metadata with ``ast`` -- no module is imported until it
is actually loaded.  This backs the library API (``L-FILE``/``L-FIND``/``L-LISTE``
/...) and lets ``USE`` / the dynamic loader bring in a *compiled* (pymac) package
by name.  Libraries are the directories on ``interp._pymac_dirs``.
"""

from __future__ import annotations

import ast
import importlib.util
import os

from . import types as T

_META_NAMES = ("PACKAGE", "ENTRIES", "RENTRIES", "USES", "DATUM", "AUTOLOAD")


def _read_meta(path):
    """Read a pymac module's metadata literals without importing it."""
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError):
        return None
    meta = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in _META_NAMES
        ):
            try:
                meta[node.targets[0].id] = ast.literal_eval(node.value)
            except Exception:
                pass
    return meta if "PACKAGE" in meta else None


# the built-in system library directory (the LIBMUD analog): pymac packages
# shipped with pymdl itself (e.g. "DBMAIN", ch4.2.2) live here.  LUP is not
# one of them: <USE "LUP"> loads the era's own MDL (mudbug.TOOLS).
_SYS_PYMAC = os.path.join(os.path.dirname(__file__), "pymac")


def _libraries(interp):
    dirs = list(getattr(interp, "_pymac_dirs", None) or [])
    if os.path.isdir(_SYS_PYMAC) and _SYS_PYMAC not in dirs:
        dirs.append(_SYS_PYMAC)
    return dirs


def catalog(interp, refresh=False):
    """{package-name: {entries, rentries, path, library}} over the pymac dirs --
    the pymdl-native stand-in for LIBMUD's PACKAGE/ENTRY hash tables (cached)."""
    dirs = _libraries(interp)
    cached = interp.__dict__.get("_pymac_catalog")
    if cached is not None and not refresh and cached[0] == dirs:
        return cached[1]
    cat = {}
    for d in dirs:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for fn in names:
            if not fn.endswith(".py") or fn.startswith("_"):
                continue
            meta = _read_meta(os.path.join(d, fn))
            if not meta:
                continue
            cat.setdefault(
                meta["PACKAGE"],
                {
                    "entries": [str(e) for e in meta.get("ENTRIES", [])],
                    "rentries": [str(e) for e in meta.get("RENTRIES", [])],
                    "path": os.path.join(d, fn),
                    "library": os.path.basename(d.rstrip(os.sep)) or d,
                    "autoload": bool(meta.get("AUTOLOAD", True)),
                },
            )
    interp._pymac_catalog = (list(dirs), cat)
    return cat


def entry_index(interp):
    """{entry-pname: {package, ...}} derived from the pymac catalog (the index the
    dynamic loader uses -- pymac packages have runnable bodies)."""
    idx = {}
    for pkg, info in catalog(interp).items():
        if not info.get("autoload", True):
            continue  # explicit <USE> only (e.g. "COMPILE", like the
        for e in info["entries"] + info["rentries"]:  # real compiler MDL)
            idx.setdefault(e, set()).add(pkg)
    return idx


# --- datfile library (ch4.1.6): the on-disk LIBMUD `.dat` interface file -----
# A real `libmud.dat.NNN` is plain MDL text: per PACKAGE, its <ENTRY>/<USE> and
# its compile-time side effects (NEWTYPE/MANIFEST/GDECL) + each entry's
# RSUBR-ENTRY #DECL.  We parse it for the catalog and apply it for USE-DATFILE.

import re as _re

_DAT_BLOCK = _re.compile(r'<PACKAGE\s+"([^"]+)"\s*>(.*?)<ENDPACKAGE>', _re.S)
_DAT_ENTRY = _re.compile(r"<(R?ENTRY)\s+([^>]*)>")


def datfile_packages(interp):
    """{package: {entries, rentries, inner}} parsed from interp._datfiles (plain
    MDL text); ``inner`` is the block body for USE-DATFILE to apply.  Cached."""
    dfs = list(getattr(interp, "_datfiles", None) or [])
    cached = interp.__dict__.get("_datfile_pkgs")
    if cached is not None and cached[0] == dfs:
        return cached[1]
    pkgs = {}
    for path in dfs:
        try:
            text = open(path, encoding="latin-1").read()
        except OSError:
            continue
        for m in _DAT_BLOCK.finditer(text):
            name, inner = m.group(1), m.group(2)
            ent, rent = [], []
            for em in _DAT_ENTRY.finditer(inner):
                (rent if em.group(1) == "RENTRY" else ent).extend(em.group(2).split())
            pkgs.setdefault(name, {"entries": ent, "rentries": rent, "inner": inner})
    interp._datfile_pkgs = (dfs, pkgs)
    return pkgs


# --- LUP library catalogs (ch4.1.10): package -> source-file pointers --------
# A *library* built by the "LUP" package is a plain-text catalog file of blocks
#   <PACKAGE "NAME"> <FILE "/path/to/source"> <ENTRY a b> <RENTRY c> <ENDPACKAGE>
#   <DATUM "NAME" "/path/to/file">
# -- like LIBMUD, it does not contain package bodies, it points at the files
# that do.  Active catalogs are the paths on ``interp._lib_cats``.

_CAT_BLOCK = _re.compile(r'<(R?)PACKAGE\s+"([^"]+)"\s*>(.*?)<ENDPACKAGE>', _re.S)
_CAT_FILE = _re.compile(r'<FILE\s+"([^"]+)"\s*>')
_CAT_DATUM = _re.compile(r'<DATUM\s+"([^"]+)"\s+"([^"]+)"\s*>')


def library_catalog(interp):
    """{name: {file, entries, rentries, rpackage, datum, library}} parsed from
    the catalog files on ``interp._lib_cats``.  Cached per path list + an
    explicit generation counter (bumped by the LUP writers when they publish);
    mtimes are not trusted -- some filesystems keep them across a rename."""
    cats = list(getattr(interp, "_lib_cats", None) or [])
    key = (tuple(cats), interp.__dict__.get("_lib_cat_gen", 0))
    cached = interp.__dict__.get("_lib_cat_cache")
    if cached is not None and cached[0] == key:
        return cached[1]
    out = {}
    for path in cats:
        try:
            text = open(path, encoding="latin-1").read()
        except OSError:
            continue
        for m in _CAT_BLOCK.finditer(text):
            fm = _CAT_FILE.search(m.group(3))
            ent, rent = [], []
            for em in _DAT_ENTRY.finditer(m.group(3)):
                (rent if em.group(1) == "RENTRY" else ent).extend(em.group(2).split())
            out[m.group(2)] = {
                "file": fm.group(1) if fm else None,
                "entries": ent,
                "rentries": rent,
                "rpackage": m.group(1) == "R",
                "datum": False,
                "library": path,
            }
        for m in _CAT_DATUM.finditer(text):
            out[m.group(1)] = {
                "file": m.group(2),
                "entries": [],
                "rentries": [],
                "rpackage": False,
                "datum": True,
                "library": path,
            }
    interp._lib_cat_cache = (key, out)
    return out


def all_packages(interp):
    """Merged library view for the L-* utilities: pymac packages (kind 'pymac',
    runnable) plus datfile packages (kind 'datfile', interface-only) plus LUP
    library-catalog packages (kind 'library', source pointers).  A pymac wins
    over a same-named datfile entry."""
    out = {}
    for name, info in datfile_packages(interp).items():
        out[name] = {
            "entries": info["entries"],
            "rentries": info["rentries"],
            "kind": "datfile",
            "path": None,
            "library": "LIBMUD",
        }
    for name, info in library_catalog(interp).items():  # LUP catalogs
        out[name] = {
            "entries": info["entries"],
            "rentries": info["rentries"],
            "kind": "library",
            "path": info["file"],
            "library": info["library"],
        }
    for name, info in catalog(interp).items():  # pymac overrides
        out[name] = dict(info, kind="pymac")
    return out


def define_entry(interp, name, value):
    """Bind ``name`` (resolved on the active PACKAGE's path) to ``value`` -- the
    pymac analog of defining an ENTRY.

    A plain Python callable becomes an RSUBR, because that is what the era
    made of code it ASSEMBLED and loaded.  coding.mud, the era's own
    assembler, ends by building

        <RSUBR [<CHTYPE <UVECTOR ...> CODE> !.IMPS !.MCS !.PQS]>

    and gives sub-entries as RSUBR-ENTRY.  A SUBR was something else
    entirely: a primitive MIDAS-assembled INTO the interpreter, not loadable
    and not a package.  pymac is the analog of the first, so it was the wrong
    shape -- an era program could tell, since an RSUBR is PRIMTYPE VECTOR and
    answers LENGTH, NTH and <TYPE? x RSUBR> where a SUBR refuses.

    A `types` object is bound AS-IS, which is also how a genuine primitive
    stand-in keeps its SUBR: pass `T.Subr(...)` explicitly.  None of the nine
    pymac packages currently needs that -- SORT is the only documented
    primitive among their names and no package declares it as an entry.
    """
    from .reader import _oblist_path

    if not isinstance(value, T.Object):
        from .subrs.embed import _as_rsubr

        value = _as_rsubr(value, str(name), interp)
    tag = None
    for ob in _oblist_path(interp):
        a = getattr(ob, "table", {}).get(name)
        if a is not None:
            tag = a.oblist
            break
    interp.setg(name, value, tag)
    return name


def _import(path):
    spec = importlib.util.spec_from_file_location(
        "_pymac_" + os.path.splitext(os.path.basename(path))[0], path
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load(interp, pkgname):
    """Load the pymac PACKAGE ``pkgname`` (the ch4.2 'map in the code' analog):
    frame it like a PACKAGE, declare its ENTRYs/RENTRYs, then run its register()
    to install the definitions.  Returns True iff the package becomes defined."""
    info = catalog(interp).get(pkgname)
    if info is None:
        return False
    from . import eval as _ev
    from .env import redefine_allowed
    from .reader import Reader

    mod = _import(info["path"])
    with redefine_allowed(interp):
        _ev.evaluate(interp, Reader('<PACKAGE "%s">' % pkgname, interp).read())
        try:
            if info["entries"]:
                _ev.evaluate(
                    interp, Reader("<ENTRY %s>" % " ".join(info["entries"]), interp).read()
                )
            if info["rentries"]:
                _ev.evaluate(
                    interp, Reader("<RENTRY %s>" % " ".join(info["rentries"]), interp).read()
                )
            reg = getattr(mod, "register", None)
            if reg is not None:
                reg(interp)
        finally:
            _ev.evaluate(interp, Reader("<ENDPACKAGE>", interp).read())
    return True


# --- USE-DEFER (ch4.1.3): load a pymac PACKAGE only on first reference -------


def _pkg_defined(interp, name):
    from .pkgsys import _pkg_atom

    return _pkg_atom(interp, name) is not None


def _make_defer_thunk(pkgname, entry):
    """A stand-in bound to a deferred ENTRY: on first call it loads the real
    PACKAGE (whose register() rebinds the entries) and dispatches to it."""

    def _thunk(interp, args):
        load(interp, pkgname)  # register() rebinds the entries
        real = _resolve(interp, entry)
        if real is None or getattr(real, "fn", None) is _thunk:
            from .env import MDLError

            raise MDLError("USE-DEFER: entry undefined after load", T.String(entry))
        from . import eval as _ev

        return _ev.apply_evaluated(interp, real, list(args))

    return _thunk


def _resolve(interp, pname):
    from .reader import _oblist_path

    for ob in _oblist_path(interp):
        a = getattr(ob, "table", {}).get(pname)
        if a is not None:
            try:
                return interp.head_value(a.name, a.oblist)
            except Exception:
                pass
    return None


def use_defer(interp, args):
    """<USE-DEFER name ...> (ch4.1.3): make a PACKAGE's ENTRYs available without
    loading its body -- each entry is a thunk that loads the PACKAGE on first
    call.  A name not in a pymac library (or already loaded) falls back to USE.
    With ,L-NO-DEFER true, works exactly like USE (§4.1.7)."""
    from . import eval as _ev
    from .env import redefine_allowed
    from .reader import Reader

    try:
        no_defer = not isinstance(interp.gval("L-NO-DEFER"), T.False_)
    except Exception:
        no_defer = False
    result = T.Atom("T")
    for arg in args:
        if not isinstance(arg, T.String):
            continue
        name = arg.value
        # §4.1.3: the PACKAGE "must be in one of the currently active
        # libraries" -- DEFER-FIND over the era libraries on L-SEARCH-PATH is
        # the authoritative entry list; the pymac catalog stands in when no
        # library answers
        entries = None
        if not no_defer and not _pkg_defined(interp, name):
            from .pkgsys import _era_defer_find

            era = _era_defer_find(interp, name)
            if era is not None:
                entries = era[0]
            elif name in catalog(interp):
                entries = catalog(interp)[name]["entries"]
        if entries is None:
            if not no_defer and not _pkg_defined(interp, name):
                # 4.1.3: "the PACKAGE must be in one of the currently active
                # libraries; it may not simply be a file as in the case of
                # USE" -- the 55: *ERROR* PACKAGE "NOSUCHPKG" NOT-FOUND
                # USE-DEFER
                from .env import MDLError
                from .reader import _intern
                from .subrs.oblist import get_oblist

                e = MDLError("NOT-FOUND", arg)
                e._era_args = [
                    T.Atom("PACKAGE"),
                    arg,
                    _intern(get_oblist(interp, "ERRORS"), "NOT-FOUND"),
                    T.Atom("USE-DEFER"),
                ]
                raise e
            result = _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())
            continue
        # a name that already has a default binding (a pymdl-registered
        # builtin era MDL didn't have) needs no stub -- it is already
        # applicable, and the strict authentic ENTRY would refuse it
        entries = [e for e in entries if (e, None) not in interp.gvals]
        with redefine_allowed(interp):
            _ev.evaluate(interp, Reader('<PACKAGE "%s">' % name, interp).read())
            try:
                if entries:
                    _ev.evaluate(interp, Reader("<ENTRY %s>" % " ".join(entries), interp).read())
                for e in entries:
                    define_entry(interp, e, _make_defer_thunk(name, e))
            finally:
                _ev.evaluate(interp, Reader("<ENDPACKAGE>", interp).read())
        _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())  # splice
    return result if no_defer else T.Atom("T")


# --- USE-DATFILE (ch4.1.6): load a package's interface/side-effects only ----


def _form_head(f):
    return (
        f.items[0].name
        if (isinstance(f, T.Form) and f.items and isinstance(f.items[0], T.Atom))
        else None
    )


def _setg_target(f):
    return (
        f.items[1].name
        if (len(getattr(f, "items", ())) > 1 and isinstance(f.items[1], T.Atom))
        else None
    )


def _is_deferred_body(f):
    """True if a <SETG entry %<RSUBR-ENTRY ...>> form sets a *function* body (the
    deferred, machine-code part).  Data entries (OFFSET/constant SETGs) are not."""
    val = f.items[2] if len(getattr(f, "items", ())) > 2 else None
    return (
        isinstance(val, T.ReadEval)
        and isinstance(val.obj, T.Form)
        and val.obj.items
        and isinstance(val.obj.items[0], T.Atom)
        and val.obj.items[0].name in ("RSUBR-ENTRY", "RSUBR")
    )


def _make_datfile_thunk(pkgname, entry):
    """A deferred datfile entry: its compiled body isn't runnable, so on call it
    loads a pymac implementation of the package if one exists, else errors."""

    def _thunk(interp, args):
        if catalog(interp).get(pkgname):  # a pymac body exists
            load(interp, pkgname)
            real = _resolve(interp, entry)
            if real is not None and getattr(real, "fn", None) is not _thunk:
                from . import eval as _ev

                return _ev.apply_evaluated(interp, real, list(args))
        from .env import MDLError

        raise MDLError("datfile entry has no pymac implementation", T.String(entry))

    return _thunk


def use_datfile(interp, args):
    """<USE-DATFILE name ...> (ch4.1.6): bring in a PACKAGE's interface from the
    library datfile -- apply its compile-time side effects (NEWTYPE/MANIFEST/
    GDECL/...) and declare its ENTRYs deferred (the body is loaded from a pymac
    on first call).  A pymac package is just USE-DEFERed; an unknown name falls
    back to USE."""
    from . import eval as _ev
    from .env import redefine_allowed
    from .reader import Reader

    for arg in args:
        if not isinstance(arg, T.String):
            continue
        name = arg.value
        if name in catalog(interp):  # has a pymac body -> defer it
            use_defer(interp, [arg])
            continue
        dat = datfile_packages(interp).get(name)
        if dat is None:  # not in a datfile -> plain USE
            _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())
            continue
        entries = set(dat["entries"]) | set(dat["rentries"])
        with redefine_allowed(interp):
            _ev.evaluate(interp, Reader('<PACKAGE "%s">' % name, interp).read())
            try:
                # eval_pct=False: keep %<RSUBR-ENTRY ...> as a deferred ReadEval so
                # we can spot (and thunk) function entries; data %<OFFSET ...> still
                # resolves when its SETG is evaluated (eval.py handles ReadEval).
                for f in Reader(dat["inner"], interp, eval_pct=False).read_all():
                    head = _form_head(f)
                    if head in ("ENTRY", "RENTRY"):
                        _ev.evaluate(interp, f)  # declare the entries
                    elif head == "USE":
                        pass  # deps: not auto-pulled (v1)
                    elif head == "SETG" and _setg_target(f) in entries and _is_deferred_body(f):
                        define_entry(
                            interp,
                            _setg_target(f),  # function -> defer
                            _make_datfile_thunk(name, _setg_target(f)),
                        )
                    else:
                        try:
                            _ev.evaluate(interp, f)  # NEWTYPE/MANIFEST/GDECL/const
                        except Exception:
                            pass
            finally:
                _ev.evaluate(interp, Reader("<ENDPACKAGE>", interp).read())
        _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())  # splice
    return T.Atom("T")


# --- the read-only library API (ch4.1.8) over the catalog ------------------
# These override the PACKAGE "L" / "PKG" versions, which need the binary library.


def _libname(interp):
    # the host-configured library's name; the built-in system dir (always
    # present) keeps the public-library name, LIBMUD
    dirs = list(getattr(interp, "_pymac_dirs", None) or [])
    return os.path.basename(dirs[0].rstrip(os.sep)) if dirs else "LIBMUD"


def _w(interp, s):
    out = getattr(interp, "out", None)
    if out is not None:
        out.write(s)


def _l_file(interp, args):
    info = all_packages(interp).get(args[0].value) if args else None
    if not info:
        return T.False_([T.String("not in library")])
    return T.String(info["path"] or info["library"])


def _l_where(interp, args):
    info = all_packages(interp).get(args[0].value) if args else None
    if not info:
        return T.False_([T.String("not in library")])
    d, f = os.path.split(info["path"] or info["library"])
    return T.Vector([T.String(f), T.String(d)])


def _l_find(interp, args):
    name = args[0].value if args else ""
    lib = _libname(interp)
    pkgs = {
        p for p, i in all_packages(interp).items() if name in i["entries"] or name in i["rentries"]
    }
    rows = [T.Vector([T.String(p), T.String(lib)]) for p in sorted(pkgs)]
    return T.Uvector(rows)


def _l_listp(interp, args):
    pkgs = all_packages(interp)
    for pkg in sorted(pkgs):
        _w(interp, pkg + "\n")
    return T.Fix(len(pkgs))


def _all_entries(info):
    """A package's ENTRYs and RENTRYs alike: an RPACKAGE's root entries are
    library entries too (the era catalog lists TEMHLP's)."""
    return list(info["entries"]) + list(info["rentries"])


def _l_liste(interp, args):
    n = 0
    for pkg, info in sorted(all_packages(interp).items()):
        for e in _all_entries(info):
            _w(interp, e + "\n")
            n += 1
    return T.Fix(n)


def _l_listpe(interp, args):
    info = all_packages(interp).get(args[0].value) if args else None
    if not info:
        return T.False_()
    for e in _all_entries(info):
        _w(interp, e + "\n")
    return T.Fix(len(_all_entries(info)))


def _l_countp(interp, args):
    return T.Fix(len(all_packages(interp)))


def _l_counte(interp, args):
    return T.Fix(sum(len(_all_entries(i)) for i in all_packages(interp).values()))


def _l_load(interp, args):
    """<L-LOAD name library> (ch4.1.8) -- load the named PACKAGE or DATUM body
    from the libraries (as per L-SEARCH-PATH / the catalogs); "DONE" on success
    (LOAD's value), #FALSE if it can't be found."""
    if not args or not isinstance(args[0], T.String):
        return T.False_()
    name = args[0].value
    from . import pkgsys

    if pkgsys._pkg_atom(interp, name) is not None:
        return T.String("DONE")  # already loaded
    info = library_catalog(interp).get(name)
    if info and info.get("datum") and info.get("file"):
        try:
            pkgsys._load_resilient(interp, info["file"])  # a DATUM: load the body
            return T.String("DONE")
        except Exception:
            return T.False_()
    pkgsys._autoload(interp, name)
    return T.String("DONE") if pkgsys._pkg_atom(interp, name) is not None else T.False_()


# --- the internal library search functions (ch4.1.9), catalog-backed --------


def _find_view(interp, library):
    """The packages the *library* argument selects: a specific LUP catalog when
    the STRING names one (by path or basename), else the whole merged view (the
    single conceptual LIBMUD).  Adds the source-scan packages (with files)."""
    if library:
        for path in list(getattr(interp, "_lib_cats", None) or []):
            if library in (path, os.path.basename(path)):
                return {
                    n: {
                        "entries": i["entries"],
                        "rentries": i["rentries"],
                        "kind": "library",
                        "path": i["file"],
                        "library": path,
                        "rpackage": i["rpackage"],
                    }
                    for n, i in library_catalog(interp).items()
                    if i["library"] == path
                }
    out = {}
    for n, i in all_packages(interp).items():
        out[n] = dict(i, rpackage=i.get("rpackage", False))
    from . import pkgsys

    pkgsys._entry_index(interp)  # ensure _pkg_sources is built
    for n, s in interp.__dict__.get("_pkg_sources", {}).items():
        out.setdefault(
            n,
            {
                "entries": s["entries"],
                "rentries": s["rentries"],
                "kind": "source",
                "path": s["file"],
                "library": "LIBMUD",
                "rpackage": s["rpackage"],
            },
        )
    return out


def _file_of(info):
    return info.get("path") or info.get("library") or "LIBMUD"


def _package_find(interp, args):
    """<PACKAGE-FIND package library> -> the name of the file containing the
    PACKAGE (or DATUM), else #FALSE (ch4.1.9)."""
    name = args[0].value if args and isinstance(args[0], T.String) else ""
    lib = args[1].value if len(args) > 1 and isinstance(args[1], T.String) else ""
    info = _find_view(interp, lib).get(name)
    return T.String(_file_of(info)) if info else T.False_()


def _entry_find(interp, args):
    """<ENTRY-FIND entry library> -> #FALSE, or a LIST of 4-element groups
    [package file-name rpackage? rentry?] per PACKAGE containing the entry
    (ch4.1.9)."""
    e = args[0] if args else T.String("")
    name = e.value if isinstance(e, T.String) else getattr(e, "name", "")
    lib = args[1].value if len(args) > 1 and isinstance(args[1], T.String) else ""
    rows = []
    for pkg, info in sorted(_find_view(interp, lib).items()):
        rent = name in info["rentries"]
        if name in info["entries"] or rent:
            rows += [
                T.String(pkg),
                T.String(_file_of(info)),
                T.Atom("T") if info.get("rpackage") else T.False_(),
                T.Atom("T") if rent else T.False_(),
            ]
    return T.List(rows) if rows else T.False_()


def _defer_find(interp, args):
    """<DEFER-FIND package library> -> #FALSE, or the VECTOR
    [rpackage? name file-name entries rentries] describing the PACKAGE --
    everything the library knows about it (ch4.1.9)."""
    name = args[0].value if args and isinstance(args[0], T.String) else ""
    lib = args[1].value if len(args) > 1 and isinstance(args[1], T.String) else ""
    info = _find_view(interp, lib).get(name)
    if not info:
        return T.False_()
    return T.Vector(
        [
            T.Atom("T") if info.get("rpackage") else T.False_(),
            T.String(name),
            T.String(_file_of(info)),
            T.List([T.String(e) for e in info["entries"]]),
            T.List([T.String(e) for e in info["rentries"]]),
        ]
    )


def _era_bridged(fn, era):
    """A ch4.1.9 find that keeps BOTH worlds reachable at one name: the
    catalog-backed *fn* answers for registered LUP catalogs; the displaced
    era LIB Function *era* answers for anything else -- a named library
    file (a real .nlib database), or no library at all (the era reader's
    currently-open db, which lup's duplicate checks depend on)."""

    def bridge(interp, args):
        lib = args[1].value if len(args) > 1 and isinstance(args[1], T.String) else ""
        cats = [(p, os.path.basename(p)) for p in list(getattr(interp, "_lib_cats", None) or [])]
        if lib and any(lib in pair for pair in cats):
            return fn(interp, args)
        from . import eval as _ev

        try:
            return _ev.apply_evaluated(interp, era, list(args))
        except Exception:
            return T.False_()

    return bridge


# ch4.1.8: "All of the functions below except L-PATH and L-OBL accept an
# optional STRING argument, a library specification.  If it is defaulted, they
# operate on the public library."  The index is where that argument sits.
# L-WHERE is NOT here: its optional argument is a search PATH (nl.2 defaults it
# to ,L-SEARCH-PATH), not a library spec.  L-LOAD is not here either -- it
# LOADS, and which library it loads from is L-SEARCH-PATH's business.
_LIB_ARG_INDEX = {
    "L-LISTE": 0,
    "L-COUNTE": 0,
    "L-LISTP": 0,
    "L-COUNTP": 0,
    "L-LISTPE": 1,
    "L-FILE": 1,
    "L-FIND": 1,
}


def _era_db_names(interp, lib, which):
    """Every package or entry name in a real .nlib, or None.

    nl.2's own loop, driven from here: `<DB-OPEN .LN>`, then `<NEXT-PACKAGE
    .DB>` / `<NEXT-ENTRY .DB>` until it answers FALSE, then `<DB-CLOSE .DB>`.

    Driven from HERE rather than by applying nl.2's L-COUNTP and friends,
    which would be the obvious move and does not work: nl.2 opens
    `<USE "LIB" "PKG" "SORTX">`, and under this personality that USE does not
    bind, so every one of those functions dies "undefined function DB-OPEN"
    no matter what order it is loaded in.  The reader underneath it is fine --
    DB-OPEN!-LIB, NEXT-PACKAGE!-IL, NEXT-ENTRY!-IL are all there -- so this
    calls the reader and skips the wrapper.
    """
    from . import eval as _ev
    from .pkgsys import _era_lib_find

    _era_lib_find(interp, "PACKAGE-FIND")  # loads the LIB reader on demand
    # nl.2 opens `<USE "LIB" "PKG" "SORTX">`, but it is loaded during boot,
    # BEFORE the reader exists, so that USE binds nothing and its own helpers
    # (NEXT-PACKAGE!-IL, which calls DB-FLEN) are left referring to atoms with
    # no value.  Bind LIB's entries onto the oblists those atoms live on now
    # that the reader IS loaded -- which is what the USE would have done had
    # the order allowed it.
    for (nm, ob), v in list(interp.gvals.items()):
        if ob == "LIB":
            for target in ("L", "IL"):
                interp.gvals.setdefault((nm, target), v)
    g = interp.gvals.get
    dbopen, dbclose, step = (g(("DB-OPEN", "LIB")), g(("DB-CLOSE", "LIB")), g((which, "IL")))
    if not (dbopen and dbclose and step):
        return None
    try:
        db = _ev.apply_evaluated(interp, dbopen, [T.String(lib)])
    except Exception:
        return None
    if db is None or isinstance(db, T.False_):
        return None
    out = []
    try:
        while True:
            x = _ev.apply_evaluated(interp, step, [db])
            if x is None or isinstance(x, T.False_):
                break
            out.append(getattr(x, "value", None) or str(x))
    finally:
        try:
            _ev.apply_evaluated(interp, dbclose, [db])
        except Exception:
            pass
    return out


def _era_find(interp, name):
    """The ERA ch4.1.9 find, loading the LIB reader on demand.

    Not the installed one: `install_library_api` bridges those to the era
    reader only if the reader is ALREADY loaded when it runs, and at boot it
    is not, so the installed PACKAGE-FIND answers from the catalog whatever
    library it is handed.  Asking for the era Function directly is what makes
    a library argument reach a real database.
    """
    from .pkgsys import _era_lib_find

    return _era_lib_find(interp, name)


def _era_lib_bridged(fn, name, idx):
    """A ch4.1.8 utility that answers over the library it was GIVEN.

    DEFAULTED, it stays the catalog: the public library of THIS installation
    is its compiled-code base, which is the DBMAIN doctrine and the right
    default.  GIVEN a library, the answer has to come from that library --
    these used to ignore the argument entirely, once a witnessed gap:
    pointed at the era's own 257-package index, L-LISTP printed the same nine
    names it prints for every other library, because it was reading the pymac
    catalog either way.

    A registered LUP catalog still answers from the catalog, since that IS
    its library.
    """

    def bridge(interp, args):
        lib = args[idx].value if len(args) > idx and isinstance(args[idx], T.String) else ""
        if not lib:
            return fn(interp, args)
        cats = [(p, os.path.basename(p)) for p in list(getattr(interp, "_lib_cats", None) or [])]
        if any(lib in pair for pair in cats):
            return fn(interp, args)
        if name in ("L-LISTP", "L-COUNTP", "L-LISTE", "L-COUNTE"):
            which = "NEXT-PACKAGE" if name in ("L-LISTP", "L-COUNTP") else "NEXT-ENTRY"
            names = _era_db_names(interp, lib, which)
            if names is None:
                return T.False_([T.String("cannot read library")])
            if name.startswith("L-LIST"):
                for n in sorted(names):
                    _w(interp, n + "\n")
            return T.Fix(len(names))
        # the rest are single lookups, and the ch4.1.9 finds already read a
        # named database: reuse them rather than opening one again here
        if name == "L-FIND":
            ef = _era_find(interp, "ENTRY-FIND")
            from . import eval as _ev

            r = _ev.apply_evaluated(interp, ef, list(args)) if ef else None
            if r is None or isinstance(r, T.False_):
                return T.Uvector([])
            pkg = getattr(r, "value", None)
            if pkg is None and getattr(r, "items", None):
                pkg = getattr(r.items[0], "value", None)
            return T.Uvector([T.Vector([T.String(pkg or ""), T.String(lib)])])
        pf = _era_find(interp, "PACKAGE-FIND" if name == "L-FILE" else "DEFER-FIND")
        from . import eval as _ev

        r = _ev.apply_evaluated(interp, pf, list(args)) if pf else None
        if r is None or isinstance(r, T.False_):
            return T.False_([T.String("not in library")])
        if name == "L-FILE":
            return r if isinstance(r, T.String) else T.String(str(r))
        for label, k in (("Entries:", 3), ("Rentries:", 4)):
            items = getattr(r, "items", None)
            if items and len(items) > k and getattr(items[k], "items", None):
                _w(interp, label + "\n")
                for e in items[k].items:
                    _w(interp, "%s\n" % getattr(e, "name", getattr(e, "value", e)))
        return T.Atom("T")

    return bridge


_LIBRARY_API = {
    "L-FILE": _l_file,
    "L-WHERE": _l_where,
    "L-FIND": _l_find,
    "L-LISTP": _l_listp,
    "L-LISTE": _l_liste,
    "L-LISTPE": _l_listpe,
    "L-COUNTP": _l_countp,
    "L-COUNTE": _l_counte,
    "USE-DEFER": use_defer,  # ch4.1.3 (catalog-backed, thunked)
    "USE-DATFILE": use_datfile,  # ch4.1.6 (datfile interface + defer)
    "PACKAGE-FIND": _package_find,  # ch4.1.9 (catalog-backed)
    "ENTRY-FIND": _entry_find,  # ch4.1.9
    "DEFER-FIND": _defer_find,  # ch4.1.9
    "L-LOAD": _l_load,  # ch4.1.8 (catalog-backed)
}


def install_library_api(interp):
    """Replace the binary-library-dependent L-* utilities with catalog-backed
    Python SUBRs (ch4.1.8).  Binds each over every OBLIST that already holds the
    name (so a reference on any path resolves to ours), else the default OBLIST."""
    _ERA_FINDS = ("PACKAGE-FIND", "ENTRY-FIND", "DEFER-FIND")
    for name, fn in _LIBRARY_API.items():
        if name in _ERA_FINDS:
            # the era LIB reader may already be loaded (the ITS boot
            # cascade): its finds search the real .nlib databases; ours
            # only know the catalogs.  The library ARGUMENT selects the
            # database, so bridge: a registered LUP catalog answers from
            # the catalogs, anything else (a library file, or none = the
            # reader's currently-open db) goes to the era reader.
            era = next(
                (v for k, v in interp.gvals.items() if k[0] == name and isinstance(v, T.Function)),
                None,
            )
            if era is not None:
                fn = _era_bridged(fn, era)
        elif name in _LIB_ARG_INDEX:
            # same bridge, one axis over: the ch4.1.8 utilities take the
            # library as an argument too, and must honour it.  Installed
            # unconditionally, NOT only when nl.2 supplied an era version of
            # this name -- L-FIND is not one of nl.2's ENTRYs at all, so
            # gating on that left the one function most likely to be asked
            # about another library still reading the catalog.
            fn = _era_lib_bridged(fn, name, _LIB_ARG_INDEX[name])
        subr = T.Subr(name, fn)
        for ob in interp.oblists.values():
            a = getattr(ob, "table", {}).get(name)
            if a is not None:
                interp.setg(a.name, subr, a.oblist)
        # and the default namespace: npck's finds live on LIB!-PACKAGE (its
        # <BLOCK (<MOBLIST LIB!-PACKAGE 17> <ROOT>)> now parses), but hosts
        # and the pymac front call them bare
        interp.setg(name, subr, None)
