"""PACKAGE "DBMAIN" -- the pure-mapping-library user program (env-manual ch4.2.2).

On ITS the pure-mapping library was two big database files ("SAV" holding all
compiled code, "FIXUP" holding release-update information) maintained by a
demon; DBMAIN was the user program for listing, finding, and retrieving their
'files'.  pymdl's compiled-code base is the pymac library -- a set of
directories of pymac modules -- so DBMAIN's functions answer over that:

  * a 'file' is a pymac module: fn1 = its PACKAGE name, fn2 = "PYMAC";
  * a 'directory' is a pymac library directory;
  * the "SAV" data base is the pymac library.  The "FIXUP" data base held
    patches for new interpreter releases; pymac modules need none, so it is
    truthfully empty;
  * sizes are in 1024-byte blocks (SAV 'files' were 1024-word blocks); the
    location shown is the module's path (there is no single database file, so
    there are no block numbers);
  * free-storage figures are truthfully zero: a directory-backed base has no
    internal storage to fragment (FLIST, and STATUS's free words);
  * there is no maintainer demon: DELETE takes effect immediately.

Usable from MDL after <USE "DBMAIN">, or as the program:
  python -m pymdl.dbmain function arg ... ["output-file" function arg ...]
"""
import os
import re
import shutil

PACKAGE = "DBMAIN"
ENTRIES = ["CLISTF", "LISTF", "FLIST", "FIND-FILE", "SPEC-FIND",
           "DELETE", "GET-FILE", "STATUS"]
RENTRIES = []


def _era_dbs_present(interp):
    """True when the REAL pure-mapping-library pair -- MUDSAV;SAV FILE and
    MUDSAV;FIXUP FILE -- resolves under the file root (ch4.2)."""
    import pymdl.types as T
    from pymdl.subrs.system import _candidate_paths
    def exists(spec):
        return any(os.path.isfile(p)
                   for p in _candidate_paths(interp, [T.String(spec)]))
    return exists("MUDSAV;SAV FILE") and exists("MUDSAV;FIXUP FILE")


def _era_register(interp):
    """Era first (ch4.2.2): with the real databases reachable, the entries ARE
    the real DBMAIN function library (mdllib/newlf.mud) -- loaded on the
    DEFAULT oblist path so its functions land as plain globals, then bound as
    this PACKAGE's entries.  The pymac front answers only without them."""
    if not _era_dbs_present(interp):
        return False
    import pymdl.types as T
    from pymdl.mudbug import load_tool
    from pymdl.pymaclib import define_entry
    from pymdl.subrs.oblist import get_oblist
    interp.bind("OBLIST", T.List([get_oblist(interp, "INITIAL"),
                                  get_oblist(interp, "ROOT")]))
    try:
        load_tool(interp, "NEWLF")
    except Exception:
        return False
    finally:
        interp.unbind("OBLIST")
    vals = {name: interp.gvals.get((name, None)) for name in ENTRIES}
    if any(v is None for v in vals.values()):
        return False
    for name, v in vals.items():
        define_entry(interp, name, v)
    return True


def _catalog(interp):
    from pymdl.pymaclib import catalog
    return catalog(interp)


def _dirs(interp):
    from pymdl.pymaclib import _libraries
    return _libraries(interp)


def _db_of(args, idx):
    import pymdl.types as T
    if len(args) > idx and isinstance(args[idx], T.String):
        return args[idx].value.upper()
    return "SAV"                                 # the documented default


def _w(interp, s):
    out = getattr(interp, "out", None)
    if out is not None:
        out.write(s)


def _blocks(path):
    try:
        return max(1, (os.path.getsize(path) + 1023) // 1024)
    except OSError:
        return 0


def _files(interp, db):
    """[(fn1, fn2, size-in-blocks, path)] -- the 'files' of a data base."""
    if db != "SAV":
        return []                                # FIXUP: truthfully empty
    return [(name, "PYMAC", _blocks(info["path"]), info["path"])
            for name, info in sorted(_catalog(interp).items())]


def register(interp):
    if _era_register(interp):
        return
    import pymdl.types as T

    def clistf(interp, args):
        """<CLISTF [db]> -- list every 'file': fn1 fn2 size location."""
        db = _db_of(args, 0)
        rows = _files(interp, db)
        for fn1, fn2, size, path in rows:
            _w(interp, "%s %s %d %s\n" % (fn1, fn2, size, path))
        return T.Fix(len(rows))

    def listf(interp, args):
        """<LISTF [db] [directories]> -- list per 'directory' (a library dir);
        directories: a FIX, a LIST of FIXes, or ALL (the default)."""
        db = _db_of(args, 0)
        dirs = _dirs(interp)
        which = range(len(dirs))
        if len(args) > 1:
            sel = args[1]
            if isinstance(sel, T.Fix):
                which = [sel.value - 1]
            elif isinstance(sel, T._Seq):
                which = [e.value - 1 for e in sel.items if isinstance(e, T.Fix)]
        n = 0
        for k in which:
            if not (0 <= k < len(dirs)):
                continue
            _w(interp, "Directory %d: %s\n" % (k + 1, dirs[k]))
            for fn1, fn2, size, path in _files(interp, db):
                if os.path.dirname(path) == dirs[k]:
                    _w(interp, "  %s %s %d %s\n" % (fn1, fn2, size, path))
                    n += 1
        return T.Fix(n)

    def flist(interp, args):
        """<FLIST [db]> -- free areas of database storage: none exist (the base
        is a directory of files, with no internal storage to fragment)."""
        _w(interp, "Total free storage: 0\n")
        return T.Fix(0)

    def _parse_spec(interp, args):
        """A 'file' spec "dir fn1 [fn2]" (ch4.2.2.2) -> (db, fn1) or None."""
        if not args or not isinstance(args[0], T.String):
            return None
        parts = args[0].value.split()
        if len(parts) >= 2 and parts[0].upper() in ("SAV", "FIXUP"):
            return parts[0].upper(), parts[1]
        return "SAV", parts[0] if parts else None

    def find_file(interp, args):
        """<FIND-FILE "dir fn1 fn2" [db]> -- print the 'file' info, else #FALSE."""
        spec = _parse_spec(interp, args)
        if spec is None:
            return T.False_()
        db, fn1 = spec
        for name, fn2, size, path in _files(interp, db):
            if name == fn1:
                _w(interp, "%s %s %d %s\n" % (name, fn2, size, path))
                return T.Atom("T")
        return T.False_()

    def spec_find(interp, args):
        """<SPEC-FIND fn1 [db]> -- all 'files' with the same basic name,
        disregarding leading digits (ch4.2.2.2)."""
        if not args or not isinstance(args[0], T.String):
            return T.False_()
        want = args[0].value.upper()
        db = _db_of(args, 1)
        n = 0
        for name, fn2, size, path in _files(interp, db):
            if re.sub(r"^\d+", "", name.upper()) == re.sub(r"^\d+", "", want):
                _w(interp, "%s %s %d %s\n" % (name, fn2, size, path))
                n += 1
        return T.Fix(n) if n else T.False_()

    def delete(interp, args):
        """<DELETE "dir fn1" [db]> -- delete a 'file' from the base.  There is
        no maintainer demon here, so the deletion is immediate."""
        spec = _parse_spec(interp, args)
        if spec is None:
            return T.False_()
        db, fn1 = spec
        for name, _fn2, _size, path in _files(interp, db):
            if name == fn1:
                os.unlink(path)
                interp.__dict__.pop("_pymac_catalog", None)
                interp.__dict__.pop("_entry_index", None)
                _w(interp, "%s deleted\n" % name)
                return T.Atom("T")
        return T.False_()

    def get_file(interp, args):
        """<GET-FILE "dir fn1" output [db]> -- copy a 'file' out of the base."""
        spec = _parse_spec(interp, args)
        if spec is None or len(args) < 2 or not isinstance(args[1], T.String):
            return T.False_()
        db, fn1 = spec
        for name, _fn2, _size, path in _files(interp, db):
            if name == fn1:
                shutil.copyfile(path, args[1].value)
                return T.Atom("T")
        return T.False_()

    def status(interp, args):
        """<STATUS> -- per data base: number of 'files' and free storage."""
        for db in ("SAV", "FIXUP"):
            _w(interp, "%s: %d files, 0 free\n" % (db, len(_files(interp, db))))
        return T.Atom("T")

    from pymdl.pymaclib import define_entry
    for nm, fn in (("CLISTF", clistf), ("LISTF", listf), ("FLIST", flist),
                   ("FIND-FILE", find_file), ("SPEC-FIND", spec_find),
                   ("DELETE", delete), ("GET-FILE", get_file),
                   ("STATUS", status)):
        define_entry(interp, nm, fn)
