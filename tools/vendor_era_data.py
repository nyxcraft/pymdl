#!/usr/bin/env python3
"""Build (or check) tests/data/era -- the era artifacts the suite loads.

The suite reads era FBINs, NBINs, SAVEs, the release-55 symbol table and the
interpreter image.  It used to read them out of ~/mdl-1971-1987, which meant
every one of those tests SKIPPED on a machine without the archive: the suite
reported green while testing a fraction of what it claims.  So the inputs are
vendored, mirroring the archive's layout, and this is what puts them there.

Two kinds of thing live under tests/data/era:

  COPIES.   Era binaries, byte for byte.  Nothing here can regenerate them --
            MIT's compiler emitted them in 1976-81 -- so a copy is the only
            way to have them, exactly as tests/data/dfl.fbin always was.

  EXTRACTS. The pure-code databases.  MUDSAV;SAV FILE is 11 MB and its FIXUP
            partner is 3 MB, and the era compiler's FBINs reference SEVEN
            blocks between them.  Copying 14 MB to read 100 KB of it is not
            worth doing, so this builds a database holding just those blocks,
            with pymdl.ndem -- the maintainer demon -- writing it the way the
            era's demon wrote the original.

    --build    (re)make tests/data/era from the archive
    --verify   check every vendored file still matches the archive

--build REFRESHES what is already vendored; it does not discover what a new
test will want.  To add an artifact, copy it into tests/data/era under the
archive's own relative path and re-run --build to pick up its manifest row.
(The list of pure-code blocks is different -- see PCODE_NAMES below.)

--verify is the honest half.  Vendoring moves a copy into the repo, where it
can drift or be quietly edited; the tape is the authority, and this is what
asks it.  It needs the archive, so it is skipped when there is none.
"""

import argparse
import hashlib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

DEST = os.path.normpath(os.path.join(HERE, "..", "tests", "data", "era"))
MANIFEST = os.path.join(DEST, "MANIFEST.tsv")

# vendored subtree -> where it came from
ROOTS = [
    ("mdl", os.path.expanduser("~/mdl-1971-1987/mdl")),
    ("muddle", os.path.expanduser("~/muddle")),
    ("zsystem", os.path.expanduser("~/zsystem/src/zsystem")),
]

# The pure-code blocks the era compiler's FBINs name.  Every FBIN begins
# <PCODE "file"> (ch4.2.4) naming the SAV 'file' its code lives in, so this
# list is just those forms, collected from BOTH stagings: the gate's own
# (tools/era_compiler.py, which uses MDL source for most modules and leaves
# only a few helpers purified) and the <USE "COMPILE"> boot in
# pymdl.pymac.compile, which stages the whole compiler as era binaries and
# therefore wants all 44 of them.  Getting this list from one staging and
# not the other is exactly how the first attempt failed.
PCODE_NAMES = [
    "11MAPG",
    "1ASSEM",
    "1CARGEN",
    "1CONFOR",
    "1CUP",
    "1DATIME",
    "1ISTRUC",
    "1ITIME",
    "1MACROS",
    "1MMQGEN",
    "1NEWREP",
    "1NMAPAN",
    "1NMAPPS",
    "1NOTANA",
    "1SPCGEN",
    "1STRANA",
    "2BITS",
    "2BITTST",
    "2BUILDL",
    "2CARANA",
    "2CASE",
    "2CBACK",
    "2CHKDCL",
    "2COMTEM",
    "2LNQGEN",
    "2NOTGEN",
    "2PASS1",
    "2PEEPH",
    "3ALLR",
    "3CACS",
    "3COMFI",
    "3COMSUB",
    "3CPRINT",
    "3INFCMP",
    "3STRGEN",
    "5TIMFC",
    "CODGEN",
    "COMCOD",
    "GETORD",
    "ITIME",
    "NPRINT",
    "SYMANA",
    "VARANA",
    "WOFCH",
]

# (vendored path, archive path, BLOCK SIZE).  The two databases do not use
# the same one: ndem's SAV_BLOCK is 1024 words and FIX_BLOCK is 256, and a
# directory entry's length field counts blocks of ITS OWN file's size.
# Extracting the fixup file at 1024 yields records that read as garbage, and
# a garbage fixup record does not fail -- it gets APPLIED, and the pure code
# it was meant to relocate turns into zeros that the emulator then tries to
# execute ("opcode 000 not implemented").
# (vendored path, archive path, block size, blocks to take).  The compiler
# databases take PCODE_NAMES; 9006231's FIXUP file is here for one 'file',
# DRAGIT, so that GET-FILE can still be shown reproducing it byte for byte
# against the demon's own recovery copy in 9006231/mudrst (ch4.2.1) without
# an 11 MB library to pull it out of.
DBS = [
    ("mdl/9006255/mudsav/sav.file", "9006255/mudsav/sav.file", 1024, PCODE_NAMES),
    ("mdl/9006255/mudsav/fixup.file", "9006255/mudsav/fixup.file", 256, PCODE_NAMES),
    ("mdl/9006231/mudsav/fixup.file", "9006231/mudsav/fixup.file", 256, ["DRAGIT"]),
]


def _sha(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def _archive_path(rel):
    top = rel.split("/")[0]
    for name, root in ROOTS:
        if top == name:
            return os.path.join(root, rel[len(name) + 1 :])
    raise SystemExit("unmapped: " + rel)


def _extract(src_db, names, dst, unit):
    """A database holding only *names*, written by the maintainer demon."""
    from pymdl import ndem

    src = ndem._Db(src_db, unit)
    if os.path.exists(dst):
        os.remove(dst)
    ndem.create(dst)
    out = ndem._Db(dst, unit)
    got = []
    for nm in names:
        key = ndem._sixbit(nm)
        hit = None
        for p in src.dir_pages():
            for n, info in src._pairs(p * 1024):
                if n == key:
                    hit = (info >> 28, (info >> 18) & 0o1777, info & 0o777777)
        if hit is None:
            continue
        nblocks, version, block = hit
        words = src.ws[block * unit : (block + nblocks) * unit]
        at = out.alloc(nblocks)
        out.write_blocks(at, words)
        out.insert(nm, version, nblocks, at)
        got.append(nm)
    out.save()
    return got


def _vendored_files():
    for dirpath, _dirs, files in os.walk(DEST):
        for f in sorted(files):
            if f == "MANIFEST.tsv":
                continue
            full = os.path.join(dirpath, f)
            yield os.path.relpath(full, DEST).replace(os.sep, "/"), full


def build():
    # copies: everything already vendored except the databases, refreshed
    db_rels = {rel for rel, _, _, _ in DBS}
    for rel, full in list(_vendored_files()):
        if rel in db_rels:
            continue
        src = _archive_path(rel)
        if not os.path.exists(src):
            print("MISSING IN ARCHIVE: " + rel)
            continue
        shutil.copy2(src, full)
    # extracts
    for rel, arch, unit, names in DBS:
        dst = os.path.join(DEST, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        got = _extract(os.path.join(ROOTS[0][1], arch), names, dst, unit)
        print("extracted %d blocks into %s" % (len(got), rel))
    write_manifest()
    return 0


def write_manifest():
    db_rels = {rel: (arch, names) for rel, arch, _, names in DBS}
    rows = []
    for rel, full in _vendored_files():
        if rel in db_rels:
            note = "extracted blocks: " + ",".join(db_rels[rel][1])
            rows.append((rel, "mdl/" + db_rels[rel][0], _sha(full), note))
        else:
            rows.append((rel, rel, _sha(full), "copy"))
    with open(MANIFEST, "w") as fh:
        fh.write("# era artifacts vendored for the test suite.\n")
        fh.write("# source paths are relative to ~/mdl-1971-1987 (mdl/...),\n")
        fh.write("# ~/muddle (muddle/...) and zsystem/src/zsystem (zsystem/...).\n")
        fh.write("file\tsource\tsha1-12\tnote\n")
        for r in sorted(rows):
            fh.write("\t".join(r) + "\n")
    print("manifest: %d rows" % len(rows))


def verify():
    """Every vendored file is still what the archive says it is."""
    bad = []
    db_rels = {rel: (arch, unit, names) for rel, arch, unit, names in DBS}
    for rel, full in _vendored_files():
        if rel in db_rels:
            # rebuild the extract and compare bytes
            import tempfile

            tmp = tempfile.NamedTemporaryFile(suffix=".file", delete=False)
            tmp.close()
            _extract(
                os.path.join(ROOTS[0][1], db_rels[rel][0]),
                db_rels[rel][2],
                tmp.name,
                db_rels[rel][1],
            )
            same = open(tmp.name, "rb").read() == open(full, "rb").read()
            os.unlink(tmp.name)
            if not same:
                bad.append(
                    "%s does not match blocks %s of %s"
                    % (rel, ",".join(db_rels[rel][2]), db_rels[rel][0])
                )
            continue
        src = _archive_path(rel)
        if not os.path.exists(src):
            bad.append("%s: no longer in the archive (%s)" % (rel, src))
        elif _sha(src) != _sha(full):
            bad.append("%s differs from %s" % (rel, src))
    for b in bad:
        print("DRIFT: " + b)
    print("%d files checked, %d drifted" % (len(list(_vendored_files())), len(bad)))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    if a.build:
        return build()
    return verify()


if __name__ == "__main__":
    raise SystemExit(main())
