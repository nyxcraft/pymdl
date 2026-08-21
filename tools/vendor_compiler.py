#!/usr/bin/env python3
"""Vendor the era compiler's input set into the repo.

Copies, byte-exact, every external file tools/era_compiler.py resolves --
the ~/muddle/<mdl.comp> source tree whole, and each corpus file the staging
picks (fbins, pinned revisions, support binaries, the mudsav pure-code
database) -- into tests/data/pdp10/compiler/, laid out as a mirror of the
corpus so era_compiler's own search logic works against it unchanged:

    compiler/muddle/...            <- ~/muddle/<mdl.comp> (whole tree)
    compiler/<tape>/<dir>/<file>   <- ~/mdl-1971-1987/mdl/<tape>/<dir>/<file>

Writes compiler/MANIFEST.tsv (vendored path, origin, md5) as the
provenance record.  Idempotent: reruns refresh the tree.
"""
import glob
import hashlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import era_compiler as EC                                  # noqa: E402

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
VENDOR = os.path.join(REPO, "tests", "data", "pdp10", "compiler")
EXT_CORPUS = os.path.expanduser("~/mdl-1971-1987/mdl")
EXT_MUDDLE = os.path.expanduser("~/muddle/<mdl.comp>")

manifest = []


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def vend(origin, rel):
    """Copy origin -> VENDOR/rel, recording provenance."""
    dst = os.path.join(VENDOR, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(origin, dst)
    manifest.append((rel, origin.replace(os.path.expanduser("~"), "~"), md5(dst)))


def main():
    if not (os.path.isdir(EXT_CORPUS) and os.path.isdir(EXT_MUDDLE)):
        print("external corpus/source trees not present; nothing to vendor")
        return 1
    shutil.rmtree(VENDOR, ignore_errors=True)

    # 1. the ~/muddle/<mdl.comp> source tree, whole (pcomp.load.13 included)
    for f in sorted(os.listdir(EXT_MUDDLE)):
        p = os.path.join(EXT_MUDDLE, f)
        if os.path.isfile(p):
            vend(p, os.path.join("muddle", f))

    # 2. the ncompi snapshot, whole (the compiler's own binaries)
    ncompi = os.path.join(EXT_CORPUS, "9006255", "ncompi")
    for f in sorted(os.listdir(ncompi)):
        p = os.path.join(ncompi, f)
        if os.path.isfile(p):
            vend(p, os.path.join("9006255", "ncompi", f))

    # 3. the mudsav pure-code database the compiled blocks map from
    for f in ("sav.file", "fixup.file"):
        vend(os.path.join(EXT_CORPUS, "9006255", "mudsav", f),
             os.path.join("9006255", "mudsav", f))

    # 4. pinned single files era_compiler names outright
    singles = [
        os.path.join(EXT_CORPUS, "7005401", "compil", "prcod.nbin"),
        os.path.join(EXT_CORPUS, "7445", "compil", "spcgen.mud.2"),
        os.path.join(EXT_CORPUS, "7005458", "xcompi", "mapgen.ucr069"),
        os.path.join(EXT_CORPUS, "9000679", "compil", "sbrnam.nbin.1"),
    ]
    for p in singles:
        vend(p, os.path.relpath(p, EXT_CORPUS))

    # 5. every module source the staging resolves (most land in muddle/,
    #    already vendored; corpus-resolved ones get their tape paths)
    for module in EC.BUILD:
        if module in EC.REBUILD:
            continue                        # its source is a pinned single
        p = EC._source_for(module)
        if p is None:
            continue
        if p.startswith(EXT_MUDDLE):
            continue                        # covered by the whole-tree copy
        if p.startswith(EXT_CORPUS):
            vend(p, os.path.relpath(p, EXT_CORPUS))

    # 6. support binaries and library packages, by era_compiler's own globs
    for leaf, _dest in EC.BINARIES:
        hits = (sorted(glob.glob(os.path.join(EXT_CORPUS, "*", "*", leaf))) +
                sorted(glob.glob(os.path.join(EXT_CORPUS, "*", "*", leaf + ".*"))))
        if hits:
            vend(hits[0], os.path.relpath(hits[0], EXT_CORPUS))
    for lib in EC.LIBRARY:
        hits = (glob.glob(os.path.join(EXT_CORPUS, "9006255", "*", lib + ".fbin*")) +
                glob.glob(os.path.join(EXT_CORPUS, "*", "mdllib", lib + ".fbin.*")) +
                glob.glob(os.path.join(EXT_CORPUS, "*", "mdllib", lib + ".nbin.*")))
        if hits:
            vend(hits[0], os.path.relpath(hits[0], EXT_CORPUS))

    seen = set()
    rows = [r for r in manifest if not (r[0] in seen or seen.add(r[0]))]
    with open(os.path.join(VENDOR, "MANIFEST.tsv"), "w") as f:
        f.write("vendored\torigin\tmd5\n")
        for rel, origin, h in sorted(rows):
            f.write("%s\t%s\t%s\n" % (rel, origin, h))
    total = sum(os.path.getsize(os.path.join(VENDOR, r[0])) for r in rows)
    print("vendored %d files, %.1f MB, into %s" % (len(rows), total / 1e6, VENDOR))
    return 0


if __name__ == "__main__":
    sys.exit(main())
