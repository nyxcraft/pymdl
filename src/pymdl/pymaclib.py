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

_META_NAMES = ("PACKAGE", "ENTRIES", "RENTRIES", "USES", "DATUM")


def _read_meta(path):
    """Read a pymac module's metadata literals without importing it."""
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError):
        return None
    meta = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in _META_NAMES):
            try:
                meta[node.targets[0].id] = ast.literal_eval(node.value)
            except Exception:
                pass
    return meta if "PACKAGE" in meta else None


def _libraries(interp):
    return list(getattr(interp, "_pymac_dirs", None) or [])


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
            cat.setdefault(meta["PACKAGE"], {
                "entries": [str(e) for e in meta.get("ENTRIES", [])],
                "rentries": [str(e) for e in meta.get("RENTRIES", [])],
                "path": os.path.join(d, fn),
                "library": os.path.basename(d.rstrip(os.sep)) or d,
            })
    interp._pymac_catalog = (list(dirs), cat)
    return cat


def entry_index(interp):
    """{entry-pname: {package, ...}} derived from the pymac catalog."""
    idx = {}
    for pkg, info in catalog(interp).items():
        for e in info["entries"] + info["rentries"]:
            idx.setdefault(e, set()).add(pkg)
    return idx


def define_entry(interp, name, value):
    """Bind ``name`` (resolved on the active PACKAGE's path) to ``value`` -- the
    pymac analog of defining an ENTRY.  A plain Python callable becomes a SUBR;
    a `types` object is bound as-is (e.g. a datum entry).  For use in register()."""
    from .reader import _oblist_path
    if not isinstance(value, T.Object):
        value = T.Subr(str(name), value)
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
        "_pymac_" + os.path.splitext(os.path.basename(path))[0], path)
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
    from .reader import Reader
    from .env import redefine_allowed
    mod = _import(info["path"])
    with redefine_allowed(interp):
        _ev.evaluate(interp, Reader('<PACKAGE "%s">' % pkgname, interp).read())
        try:
            if info["entries"]:
                _ev.evaluate(interp, Reader(
                    "<ENTRY %s>" % " ".join(info["entries"]), interp).read())
            if info["rentries"]:
                _ev.evaluate(interp, Reader(
                    "<RENTRY %s>" % " ".join(info["rentries"]), interp).read())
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
        load(interp, pkgname)                      # register() rebinds the entries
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
    call.  A name not in a pymac library (or already loaded) falls back to USE."""
    from . import eval as _ev
    from .reader import Reader
    from .env import redefine_allowed
    for arg in args:
        if not isinstance(arg, T.String):
            continue
        name = arg.value
        if name not in catalog(interp) or _pkg_defined(interp, name):
            _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())
            continue
        info = catalog(interp)[name]
        with redefine_allowed(interp):
            _ev.evaluate(interp, Reader('<PACKAGE "%s">' % name, interp).read())
            try:
                if info["entries"]:
                    _ev.evaluate(interp, Reader(
                        "<ENTRY %s>" % " ".join(info["entries"]), interp).read())
                for e in info["entries"]:
                    define_entry(interp, e, _make_defer_thunk(name, e))
            finally:
                _ev.evaluate(interp, Reader("<ENDPACKAGE>", interp).read())
        _ev.evaluate(interp, Reader('<USE "%s">' % name, interp).read())   # splice
    return T.Atom("T")


# --- the read-only library API (ch4.1.8) over the catalog ------------------
# These override the PACKAGE "L" / "PKG" versions, which need the binary library.

def _libname(interp):
    dirs = _libraries(interp)
    return os.path.basename(dirs[0].rstrip(os.sep)) if dirs else "LIBMUD"


def _w(interp, s):
    out = getattr(interp, "out", None)
    if out is not None:
        out.write(s)


def _l_file(interp, args):
    info = catalog(interp).get(args[0].value) if args else None
    return T.String(info["path"]) if info else T.False_([T.String("not in library")])


def _l_where(interp, args):
    info = catalog(interp).get(args[0].value) if args else None
    if not info:
        return T.False_([T.String("not in library")])
    d, f = os.path.split(info["path"])
    return T.Vector([T.String(f), T.String(d)])


def _l_find(interp, args):
    name = args[0].value if args else ""
    lib = _libname(interp)
    rows = [T.Vector([T.String(p), T.String(lib)])
            for p in sorted(entry_index(interp).get(name, ()))]
    return T.Uvector(rows)


def _l_listp(interp, args):
    cat = catalog(interp)
    for pkg in sorted(cat):
        _w(interp, pkg + "\n")
    return T.Fix(len(cat))


def _l_liste(interp, args):
    n = 0
    for pkg, info in sorted(catalog(interp).items()):
        for e in info["entries"]:
            _w(interp, e + "\n")
            n += 1
    return T.Fix(n)


def _l_listpe(interp, args):
    info = catalog(interp).get(args[0].value) if args else None
    if not info:
        return T.False_()
    for e in info["entries"]:
        _w(interp, e + "\n")
    return T.Fix(len(info["entries"]))


def _l_countp(interp, args):
    return T.Fix(len(catalog(interp)))


def _l_counte(interp, args):
    return T.Fix(sum(len(i["entries"]) for i in catalog(interp).values()))


_LIBRARY_API = {
    "L-FILE": _l_file, "L-WHERE": _l_where, "L-FIND": _l_find,
    "L-LISTP": _l_listp, "L-LISTE": _l_liste, "L-LISTPE": _l_listpe,
    "L-COUNTP": _l_countp, "L-COUNTE": _l_counte,
    "USE-DEFER": use_defer,                       # ch4.1.3 (catalog-backed, thunked)
}


def install_library_api(interp):
    """Replace the binary-library-dependent L-* utilities with catalog-backed
    Python SUBRs (ch4.1.8).  Binds each over every OBLIST that already holds the
    name (so a reference on any path resolves to ours), else the default OBLIST."""
    for name, fn in _LIBRARY_API.items():
        subr = T.Subr(name, fn)
        bound = False
        for ob in interp.oblists.values():
            a = getattr(ob, "table", {}).get(name)
            if a is not None:
                interp.setg(a.name, subr, a.oblist)
                bound = True
        if not bound:
            interp.setg(name, subr, None)
