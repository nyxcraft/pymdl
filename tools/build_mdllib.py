"""Build pymdl's shipped system library (PS:<MDLLIB> / LIBMUD;) the era way.

The vendored tool packages are administered into a REAL era library --
libmud.nlib + libmud.dat -- by the AUTHENTIC LUP (libmud/nlup.72,
load_tool("NLUP")), one activate->add->commit session per package, exactly
the §4.1.10 maintenance workflow.  The artifacts (plus the package sources
the library points at, and a `libmud.list` manifest used only as a fast
miss-probe) install into src/pymdl/mdl/mdllib/, which _candidate_paths
serves as the system library directory.

A package LUP-ADD-PACK refuses to load-bless (FLOADs in the file, errors
during loading, won't channel-READ) is administered via the AUTHENTIC
DO-ADD instead -- the maintainer's direct add, an exported LUP entry.  So
are the pymac packages, recorded as .pym 'binaries': Python is this
machine's compiled code, the peer of era assembly.

Run from the repo root:  PYTHONPATH=src python tools/build_mdllib.py
"""

import io
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pymdl
from pymdl.mudbug import _MUDBUG, _PRE_CLEAR, TOOLS, load_tool
from pymdl.subrs.channels import _MPROG

# the library system itself never goes in its own library: NLIB/NLUP load
# through the careful tool loader (personality pre-setup), NEWLF declares no
# PACKAGE
EXCLUDE = {"NLIB", "NLUP", "LUP", "NEWLF"}  # LUP and NLUP name the same era file

# pymdl-only boot scaffolding era MDL never had; cleared in the BUILD
# interpreter so the authentic (strict) ENTRY machinery sees a clean world
SCAFFOLDING = ("NULL", "TELL-FLAG", "PARSE-WON", "ALT-FLAG")


def _declared(path):
    """(package-name, [entry names]) declared by an MDL package file."""
    text = open(path, encoding="latin-1").read()
    m = re.search(r'<R?PACKAGE\s+"([^"]+)"', text)
    if not m:
        return None, []
    e = []
    for em in re.finditer(r"<R?ENTRY\s+([^>]*)>", text):
        e.extend(em.group(1).split())
    return m.group(1), e


def candidates():
    """(tool, package, filename, source-dir) for everything to administer.

    Two sources, and the distinction matters: MUDBUG holds the era DEBUG TOOLS,
    while MPROG holds pymdl's own library packages -- DATIME, ITIME, NOW, DOW,
    LSRTNS.  Both are SOURCE directories.  The library directory is neither: it
    is this build's OUTPUT, holding the installed copy of each package, which
    is what ch4.1.10 prescribes ("the PACKAGE's object file should be copied to
    the appropriate library directory ... and the library pointed at that
    copy").  Anything that lives ONLY in the library directory is therefore
    deleted by the next build -- which is exactly what happened to those five
    packages when they were first added there by hand."""
    out, ents = [], {}
    for tool, fname in sorted(TOOLS.items()):
        if tool in EXCLUDE:
            continue
        pkg, e = _declared(os.path.join(_MUDBUG, fname))
        if pkg is None:
            continue
        out.append((tool, pkg, fname, _MUDBUG))
        ents[pkg] = e
    for fname in sorted(os.listdir(_MPROG)):
        if not fname.endswith(".mud"):
            continue
        pkg, e = _declared(os.path.join(_MPROG, fname))
        if pkg is None:
            continue
        out.append((pkg, pkg, fname, _MPROG))
        ents[pkg] = e
    return out, ents


def build(staging):
    lib = os.path.join(staging, "mdllib")
    os.makedirs(lib)
    chosen, ents = candidates()
    clear = set(SCAFFOLDING)
    for tool, pkg, fname, srcdir in chosen:
        clear.update(ents[pkg])
        clear.update(_PRE_CLEAR.get(tool, ()))
        shutil.copy(os.path.join(srcdir, fname), os.path.join(lib, fname))
    added, refused = [], []
    for tool, pkg, fname, srcdir in chosen:
        ip = pymdl.new_interpreter()
        ip.out = io.StringIO()
        ip._file_root = staging
        load_tool(ip, "NLUP")
        root = ip.oblists["ROOT"]
        for nm in clear:
            if (nm, None) in ip.gvals:
                ip.gvals.pop((nm, None), None)
                root.table.pop(nm, None)

        def ev(s):
            ip.out = io.StringIO()
            return pymdl.unparse(pymdl.evaluate_str(s, ip))

        try:
            ev("<SETG L-NOISY <>>")
            assert ev('<LUP-ACT "MDLLIB;LIBMUD">') == "T"
            fn1, fn2 = fname.split(".", 1)
            # with the DEVICE, as the era's records carry it: L-FILE on the 1976
            # LIBMUD answers "DSK:MUDBUG;PPRINT FBIN", and a device-less spec
            # comes back from the same reader as ":MDLLIB;PPRINT MUD"
            r = ev('<LUP-ADD-PACK "DSK:MDLLIB;%s %s">' % (fn1.upper(), fn2.upper()))
            if r.startswith("#FALSE"):
                refused.append((pkg, fname, r))
                continue
            assert ev("<LUP-DCT>") == '"DONE"'
            added.append((pkg, fname))
        except Exception as e:
            refused.append((pkg, fname, str(e)[:70]))
    return lib, added, refused, ents


def do_adds(staging, records):
    """Administer packages via the AUTHENTIC DO-ADD (an exported LUP entry --
    the maintainer's direct add), for package bodies LUP-ADD-PACK cannot
    load-bless: the pymac packages (Python is this machine's compiled code,
    the peer of era assembly) and the tool files LUP refuses to FLOAD.
    ``records`` = [(pkg, entries, rentries, filespec)]."""
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = staging
    load_tool(ip, "NLUP")

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.unparse(pymdl.evaluate_str(s, ip))

    ev("<SETG L-NOISY <>>")
    ev('<USE "LUP">')  # CUR-UPD is on the entry OBLIST
    assert ev('<LUP-ACT "MDLLIB;LIBMUD">') == "T"
    # session state DO-ADD reads, normally set by LOAD-PACKAGE's INIT-LUP-PS
    ev("<SETG CUR-TYPE <>>")  # a PACKAGE add, not a DATUM
    for pkg, entries, rentries, filespec in records:
        r = ev(
            '<DO-ADD "%s" (%s) (%s) () () <CRDATE <OPEN "READ" "%s">> '
            '"%s" ,CUR-UPD <>>' % (pkg, " ".join(entries), " ".join(rentries), filespec, filespec)
        )
        if r.startswith(("RAISED", "#FALSE")):
            raise SystemExit("DO-ADD %s failed: %s" % (pkg, r))
    assert ev("<LUP-DCT>") == '"DONE"'


def pymac_records(staging):
    """(pkg, entries, rentries, filespec) for every pymac package, with its
    Python source shipped beside the library as the ``.pym`` 'binary'."""
    from pymdl import pymaclib

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    lib = os.path.join(staging, "mdllib")
    out = []
    for name, info in sorted(pymaclib.catalog(ip).items()):
        base = os.path.splitext(os.path.basename(info["path"]))[0]
        shutil.copy(info["path"], os.path.join(lib, base + ".pym"))
        out.append((name, info["entries"], info["rentries"], "DSK:MDLLIB;%s PYM" % base.upper()))
    return out


def main():
    staging = tempfile.mkdtemp()
    # isolate the build from any INSTALLED library: while building, the
    # system-library directory IS the staging one, so the resolver can't
    # see (or touch) a previously shipped artifact
    from pymdl.subrs import channels as _channels
    from pymdl.subrs import system as _system

    _system._MDLLIB = os.path.join(staging, "mdllib")
    # ... and the resolver's own copy of the name: _candidate_paths reads
    # channels._MDLLIB, so overriding system's alone left "MDLLIB;LIBMUD"
    # pointing at the INSTALLED library, and every build appended to the last
    # one's database (PACKAGE-ALREADY-EXISTS on each add; a LUP that had
    # stopped being a pymac still answered ENTRY-FIND from it, twice).
    _channels._MDLLIB = os.path.join(staging, "mdllib")
    dest = os.path.join(os.path.dirname(__file__), "..", "src", "pymdl", "mdl", "mdllib")
    dest = os.path.abspath(dest)
    # and no installed library exists while building: a build output is
    # rebuilt from nothing, never grown
    shutil.rmtree(dest, ignore_errors=True)
    lib, added, refused, ents = build(staging)
    # the pymac packages: compiled-substrate peers, administered via DO-ADD
    pyms = pymac_records(staging)
    do_adds(staging, pyms)
    # the tool files the authentic LUP refuses to load-bless: administered
    # via DO-ADD too, their sources served from the system directory
    do_adds(
        staging,
        [
            (
                pkg,
                [e for e in ents[pkg] if e.isprintable() and " " not in e],
                [],
                "DSK:MDLLIB;%s %s" % tuple(fname.upper().split(".", 1)),
            )
            for pkg, fname, _ in refused
        ],
    )
    os.makedirs(dest)
    for f in ("libmud.nlib", "libmud.dat"):
        shutil.copy(os.path.join(lib, f), os.path.join(dest, f))
    manifest = []
    all_pkgs = (
        [(pkg, fname, ents[pkg]) for pkg, fname in added]
        + [(pkg, fname, ents[pkg]) for pkg, fname, _ in refused]
        + [(pkg, None, e) for pkg, e, _r, _f in pyms]
    )
    for base in sorted(os.listdir(lib)):
        if base.endswith((".mud", ".pym")):
            shutil.copy(os.path.join(lib, base), os.path.join(dest, base))
    for pkg, fname, entries in all_pkgs:
        manifest.append("P %s" % pkg)
        for e in entries:
            if e.isprintable() and " " not in e:
                manifest.append("E %s %s" % (e, pkg))
    open(os.path.join(dest, "libmud.list"), "w").write("\n".join(manifest) + "\n")
    print("administered:", " ".join(sorted(p for p, _, _ in all_pkgs)))
    for pkg, fname, why in refused:
        print("via DO-ADD %-8s (%s): %s" % (pkg, fname, why))
    print("installed:", dest)


if __name__ == "__main__":
    main()
