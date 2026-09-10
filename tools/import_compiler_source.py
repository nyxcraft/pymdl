"""Import the era compiler's MDL SOURCE into src/pymdl/mdl/compil/.

The project rule (user, 2026-08-21): anything taken from the era enters the
tree as MDL source under src/, or as a pymac.  The compiler is MDL -- fifty
modules of it -- so it belongs in src/, on the ITS SNAME it lived on
(`PS:<COMPIL>`, hence `mdl/compil/`).  After this, building the era compiler
needs no archive: `tools/era_compiler.py` stages from src/ and only falls back
to `~/mdl-1971-1987` for anything not imported.

What lands here is what LOADS, not the raw tape file:

* a module the staging RECONSTRUCTS (spcgen, whose surviving revisions are two
  damaged halves) is written composed -- header, body, trailer -- so the file in
  src/ is the text the compiler actually reads;
* Provenance now lives in src/pymdl/mdl/MANIFEST.tsv, covering EVERY vendored
  MDL file and DERIVED by content-matching (tools/mdl_manifest.py).  Run that
  after importing.  This note used to say MANIFEST.tsv was written here.
* provenance matters because "which revision"
  is load-bearing for this corpus (MAPGEN UCR069 versus mapgen.mud.71 decides
  whether a value-returning MAPF can compile at all).

Run from the repo root:  PYTHONPATH=src python tools/import_compiler_source.py
"""

import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import era_compiler as EC

DEST = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "pymdl", "mdl", "compil"
)


def main():
    os.makedirs(DEST, exist_ok=True)
    rows, n = [], 0
    for module in EC.BUILD:
        if module in EC.REBUILD:
            src, header, trailer = EC.REBUILD[module]
            if not os.path.isfile(src):
                print("  MISSING (rebuild) %s" % module)
                continue
            text = header + open(src, encoding="latin-1", errors="replace").read() + trailer
            note = "composed: header + %s + trailer" % os.path.basename(src)
        else:
            src = EC._source_for(module)
            if src is None or not os.path.isfile(src):
                print("  MISSING %s" % module)
                continue
            text = open(src, encoding="latin-1", errors="replace").read()
            note = ""
        out = os.path.join(DEST, module + ".mud")
        with open(out, "w", encoding="latin-1") as fh:
            fh.write(text)
        rows.append(
            (
                module + ".mud",
                src.replace(os.path.expanduser("~"), "~"),
                hashlib.sha1(text.encode("latin-1")).hexdigest()[:12],
                note,
            )
        )
        n += 1

    # the converted helpers: MDL that stands in for a binary (see era_compiler)
    # (wofch and popwr2 are not here: their .mud files are assembler-source
    # RECONSTRUCTIONS of the pure-code block their fbins point into, and the
    # era atosq source is vendored beside the bootstrap as atosq.ucr005)
    for leaf, name in (
        ("atosq.nbin", "atosq"),
        ("nt.nbin", "nt"),
        ("mudref.nbin", "mudref"),
        ("assem.fbin", "assem"),
        ("primhk.nbin", "primhk"),
        ("connect-dir.nbin", "connect-dir"),
    ):
        text = EC._helper_source(leaf)
        if not text:
            continue
        out = os.path.join(DEST, name + ".mud")
        with open(out, "w", encoding="latin-1") as fh:
            fh.write(text)
        rows.append(
            (
                name + ".mud",
                "helper for " + leaf,
                hashlib.sha1(text.encode("latin-1")).hexdigest()[:12],
                "stands in for the era binary",
            )
        )
        n += 1

    # (the manifest is no longer written here: run tools/mdl_manifest.py,
    # which derives provenance for the whole tree by content-matching)


if __name__ == "__main__":
    sys.exit(main())
