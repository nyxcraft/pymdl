"""PACKAGE "LUP" -- library maintenance (docs/mdl-environment ch4.1.10).

The pymdl-native library form is a plain-text catalog of package -> source-file
pointers (see pymaclib.library_catalog); like LIBMUD, a library "does not
contain the bodies of PACKAGEs ... [it] points to files which contain these".
These entries implement the documented LUP contracts over that form:

  <LUP-ACT lib>        activate (create if absent); mods go to a working copy,
                       and the copy doubles as the lock
  <LUP-DCT>            deactivate: rename the copy back over the original
  <LUP-ADD-PACK file [update?] [datfile?]>   add the PACKAGE found in *file*
  <LUP-ADD-DATUM name file [update?]>        add a DATUM pointer
  <LUP-DEL name>       delete a PACKAGE/DATUM from the active library
  <LUP-MOVE name file> repoint an entry at a moved file
  <LIB-GC lib>         compact/tidy a library file in place

An activated library's published state stays unchanged until LUP-DCT renames
the working copy back -- "PACKAGEs added to a library aren't available, even to
the person adding them, until the library is deactivated" -- and the working
copy existing IS the lock against concurrent activation.
"""
import os
import re
import shutil

PACKAGE = "LUP"
ENTRIES = ["LUP-ACT", "LUP-DCT", "LUP-ADD-PACK", "LUP-ADD-DATUM",
           "LUP-DEL", "LUP-MOVE", "LIB-GC"]
RENTRIES = []

_PKG_RE = re.compile(r'<(R?)PACKAGE\s+"([^"]+)"')
_ENTRY_RE = re.compile(r'<(R?)ENTRY\s+([^>]*)>')
_DATUM_RE = re.compile(r'<DATUM\s+"([^"]+)"\s+"([^"]+)"\s*>\n?')


def _block_re(name):
    return re.compile(r'<R?PACKAGE\s+"%s"\s*>.*?<ENDPACKAGE>\n?' % re.escape(name),
                      re.S)


def _datum_re(name):
    return re.compile(r'<DATUM\s+"%s"\s+"[^"]+"\s*>\n?' % re.escape(name))


def _err(msg, *irritants):
    from pymdl.env import MDLError
    raise MDLError(msg, *irritants)


def _default_lib(interp):
    root = getattr(interp, "_file_root", None) or "."
    return os.path.join(root, "libmud.cat")


def _active(interp, create=True):
    """The active library state {orig, work}; auto-activates the default library
    (the "LIBMUD" behavior) when none is active and *create* is set."""
    st = getattr(interp, "_lup", None)
    if st is None and create:
        st = _activate(interp, _default_lib(interp))
    if st is None:
        _err("LUP: no library is activated")
    return st


def _activate(interp, path):
    import pymdl.types as T
    work = path + ".act"
    if os.path.exists(work):
        _err("LUP: library is locked (activated elsewhere)", T.String(path))
    if os.path.isfile(path):
        shutil.copyfile(path, work)          # modify a copy; original stays live
    else:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        open(path, "w").close()              # "If the library doesn't exist, it
        open(work, "w").close()              #  is created."
    cats = interp.__dict__.setdefault("_lib_cats", [])
    if path not in cats:
        cats.append(path)                    # readers see the published original
    st = {"orig": path, "work": work}
    interp._lup = st
    return st


def _invalidate(interp):
    interp.__dict__.pop("_entry_index", None)
    interp.__dict__.pop("_pkg_sources", None)
    interp._lib_cat_gen = interp.__dict__.get("_lib_cat_gen", 0) + 1


def register(interp):
    import pymdl.types as T
    from pymdl.pymaclib import define_entry

    def lup_act(interp, args):
        if not args or not isinstance(args[0], T.String):
            _err("LUP-ACT needs a library STRING")
        _activate(interp, args[0].value)
        return T.Atom("T")

    def lup_dct(interp, args):
        st = getattr(interp, "_lup", None)
        if st is None:
            return T.False_()
        os.replace(st["work"], st["orig"])   # publish: rename back over original
        interp._lup = None
        _invalidate(interp)
        return T.Atom("T")

    def lup_add_pack(interp, args):
        if not args or not isinstance(args[0], T.String):
            _err("LUP-ADD-PACK needs a package-file STRING")
        path = os.path.abspath(args[0].value)
        update = len(args) > 1 and not T.is_false(args[1])
        try:
            text = open(path, encoding="latin-1").read()
        except OSError:
            _err("LUP-ADD-PACK: cannot read file", args[0])
        m = _PKG_RE.search(text)
        if not m:                            # "or complain if it can't"
            _err("LUP-ADD-PACK: no PACKAGE statement in file", args[0])
        rpkg, name = m.group(1), m.group(2)
        ent, rent = [], []
        for em in _ENTRY_RE.finditer(text):
            (rent if em.group(1) == "R" else ent).extend(em.group(2).split())
        st = _active(interp)
        cat = open(st["work"], encoding="latin-1").read()
        if _block_re(name).search(cat) or _datum_re(name).search(cat):
            if not update:                   # updating "is not otherwise allowed"
                return T.False_([T.String("already in library"), T.String(name)])
            cat = _block_re(name).sub("", cat)
            cat = _datum_re(name).sub("", cat)
        block = '<%sPACKAGE "%s"> <FILE "%s">' % (rpkg, name, path)
        if ent:
            block += ' <ENTRY %s>' % " ".join(ent)
        if rent:
            block += ' <RENTRY %s>' % " ".join(rent)
        block += ' <ENDPACKAGE>\n'
        open(st["work"], "w", encoding="latin-1").write(cat + block)
        return T.Atom("T")

    def lup_add_datum(interp, args):
        if len(args) < 2 or not isinstance(args[0], T.String) \
                or not isinstance(args[1], T.String):
            _err("LUP-ADD-DATUM needs: name file")
        name, path = args[0].value, os.path.abspath(args[1].value)
        update = len(args) > 2 and not T.is_false(args[2])
        st = _active(interp)
        cat = open(st["work"], encoding="latin-1").read()
        if _block_re(name).search(cat) or _datum_re(name).search(cat):
            if not update:
                return T.False_([T.String("already in library"), T.String(name)])
            cat = _block_re(name).sub("", cat)
            cat = _datum_re(name).sub("", cat)
        open(st["work"], "w", encoding="latin-1").write(
            cat + '<DATUM "%s" "%s">\n' % (name, path))
        return T.Atom("T")

    def lup_del(interp, args):
        if not args or not isinstance(args[0], T.String):
            _err("LUP-DEL needs a name STRING")
        name = args[0].value
        st = _active(interp)
        cat = open(st["work"], encoding="latin-1").read()
        new = _block_re(name).sub("", cat)
        new = _datum_re(name).sub("", new)
        if new == cat:
            return T.False_([T.String("not in library"), args[0]])
        open(st["work"], "w", encoding="latin-1").write(new)
        return T.Atom("T")                   # file body untouched, per the manual

    def lup_move(interp, args):
        if len(args) < 2 or not isinstance(args[0], T.String) \
                or not isinstance(args[1], T.String):
            _err("LUP-MOVE needs: name file")
        name, path = args[0].value, os.path.abspath(args[1].value)
        st = _active(interp)
        cat = open(st["work"], encoding="latin-1").read()
        bm = _block_re(name).search(cat)
        if bm:
            blk = re.sub(r'<FILE\s+"[^"]+"\s*>', '<FILE "%s">' % path, bm.group(0))
            open(st["work"], "w", encoding="latin-1").write(
                cat[:bm.start()] + blk + cat[bm.end():])
            return T.Atom("T")
        dm = _datum_re(name).search(cat)
        if dm:
            open(st["work"], "w", encoding="latin-1").write(
                cat[:dm.start()] + '<DATUM "%s" "%s">\n' % (name, path)
                + cat[dm.end():])
            return T.Atom("T")
        return T.False_([T.String("not in library"), args[0]])

    def lib_gc(interp, args):
        """Compact a library file: one block per name (last wins), sorted."""
        path = (args[0].value if args and isinstance(args[0], T.String)
                else _default_lib(interp))
        if not os.path.isfile(path):
            return T.False_([T.String("no such library"), T.String(path)])
        text = open(path, encoding="latin-1").read()
        blocks = {}
        for m in re.finditer(r'<R?PACKAGE\s+"([^"]+)"\s*>.*?<ENDPACKAGE>', text, re.S):
            blocks[m.group(1)] = m.group(0)
        for m in _DATUM_RE.finditer(text):
            blocks[m.group(1)] = m.group(0).rstrip("\n")
        open(path, "w", encoding="latin-1").write(
            "".join(blocks[k].rstrip("\n") + "\n" for k in sorted(blocks)))
        _invalidate(interp)
        return T.Atom("T")

    for nm, fn in (("LUP-ACT", lup_act), ("LUP-DCT", lup_dct),
                   ("LUP-ADD-PACK", lup_add_pack), ("LUP-ADD-DATUM", lup_add_datum),
                   ("LUP-DEL", lup_del), ("LUP-MOVE", lup_move),
                   ("LIB-GC", lib_gc)):
        define_entry(interp, nm, fn)
