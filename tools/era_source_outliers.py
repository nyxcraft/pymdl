"""Where is OUR compiler source the odd one out?

era_source_audit.py compares SIGNATURES against MIT's shipped binaries and
finds six disagreements.  Signatures are the shallow half: STORE-SAVED-ACS,
whose missing <PUT .PTR ,CSTORED-SLOT T> silently miscompiled every
one-argument MAPF with a free SET, has the SAME signature in every revision.
The difference is in the body.

So compare bodies, and report only the cases that carry real weight: a
function where EVERY archived revision agrees with every other and OURS is
alone in disagreeing.  That filter is what makes the output short enough to
read -- revisions differ from each other constantly, and a difference that
only one tape has says nothing.  "Ours alone against a unanimous archive" is
the shape STORE-SAVED-ACS had.

Bodies are compared with whitespace normalised, so reindentation and the
tapes' varying line breaks do not register.  Comments are NOT stripped: an
era comment is part of the revision's evidence, and stripping them hid a
difference more than once in this project's history.

  python tools/era_source_outliers.py                 every module
  python tools/era_source_outliers.py newrep cacs     just these

Needs the archive; point PYMDL_ERA_CORPUS at it, or keep the default
~/mdl-1971-1987/mdl.  This is a research tool, not a test: nothing under
tests/ reads outside the repo.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CDIR = os.path.join(ROOT, "src", "pymdl", "mdl", "compil")
ARCHIVE = os.environ.get("PYMDL_ERA_CORPUS", os.path.expanduser("~/mdl-1971-1987/mdl"))

# the tapes that carry compiler sources, deepest first so a name collision
# resolves to the tree that actually holds a compiler
TAPES = [
    "100159/mdl/comp",
    "100332/compil",
    "1100482/compil",
    "2100099/mdl/comp",
    "7005401/compil",
    "7005458/xcompi",
    "7445/compil",
    "9002206/compil",
    "9002216/compil",
    "9004499/compil",
    "mitdata7202/compil",
]

_NAME = r"[A-Z0-9?!\-*=&:.+]+"
_DEFINE = re.compile(r"<DEFINE\s+(?:<ENTRY\s+)?(" + _NAME + r")>?\s*(?:" + _NAME + r"\s+)?\(")


def _balanced(txt, start):
    """The end offset of the <DEFINE ...> form beginning at `start`.

    Slicing "from this DEFINE to the next" instead is WRONG and produces false
    positives that look exactly like real findings: the <SETG SS-SYM-SLOT 1>
    run that follows cacs' SAVE-STATE in most tapes -- but sits elsewhere in
    ours -- got glued onto SAVE-STATE's body and reported it as a 1-vs-8
    outlier, in the one function this project has spent the most rounds on."""
    depth = 0
    i, n = start, len(txt)
    while i < n:
        c = txt[i]
        if c == '"':  # a STRING: no brackets count inside
            i += 1
            while i < n and txt[i] != '"':
                i += 2 if txt[i] == "\\" else 1
        elif c == "!" and i + 1 < n and txt[i + 1] == "\\":
            i += 2  # !\c -- a character literal
        elif c == "\\":
            i += 1  # \c -- an escaped constituent
        elif c in "<([{":
            depth += 1
        elif c in ">)]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def bodies(path):
    """{name: normalised body} for every DEFINE in one source file."""
    txt = open(path, encoding="latin-1", errors="replace").read()
    out = {}
    for m in _DEFINE.finditer(txt):
        out.setdefault(m.group(1), " ".join(txt[m.start() : _balanced(txt, m.start())].split()))
    return out


def revisions_of(module):
    """[(tape, path)] for every archived revision of one module, newest
    revision per tape (files are NAME.mud.N, NAME.ucrNNN, or bare NAME.mud).

    ITS truncates a first filename to SIX characters, so a module whose name
    is longer is stored under the stub: compdec is compde.ucr029, bitsgen is
    bitsge.ucr001.  Matching the full name only reported those two -- and
    compdec holds every OFFSET the compiler indexes SYMTABs and NODEs with --
    as having no archived source at all, when they have several."""
    names = {module}
    if len(module) > 6:
        names.add(module[:6])
    found = []
    for tape in TAPES:
        d = os.path.join(ARCHIVE, tape)
        if not os.path.isdir(d):
            continue
        best = None
        for f in os.listdir(d):
            for nm in names:
                m = re.match(re.escape(nm) + r"\.(?:mud|ucr)\.?(\d*)$", f, re.I)
                if m and (best is None or int(m.group(1) or 0) >= best[0]):
                    best = (int(m.group(1) or 0), f)
        if best:
            found.append((tape, os.path.join(d, best[1])))
    return found


def main():
    want = [a.lower() for a in sys.argv[1:]]
    mods = sorted(f[:-4] for f in os.listdir(CDIR) if f.endswith(".mud"))
    if want:
        mods = [m for m in mods if m in want]
    total_out = 0
    print(
        "%-9s %-5s %s"
        % ("module", "tapes", "functions where OURS is alone against a unanimous archive")
    )
    for mod in mods:
        revs = revisions_of(mod)
        if len(revs) < 2:  # one tape cannot be unanimous about anything
            continue
        ours = bodies(os.path.join(CDIR, mod + ".mud"))
        theirs = [(t, bodies(p)) for t, p in revs]
        outliers = []
        for nm, ourbody in sorted(ours.items()):
            have = [(t, b[nm]) for t, b in theirs if nm in b]
            if len(have) < 2:
                continue
            variants = {}
            for t, b in have:
                variants.setdefault(b, []).append(t)
            # 7005458/xcompi IS our own lineage, so it votes with us -- a
            # "unanimous archive" filter would have said nothing at all about
            # STORE-SAVED-ACS, whose split is ours+xcompi against ten tapes.
            # Report by MAJORITY instead, and print the vote.
            ranked = sorted(variants.items(), key=lambda kv: -len(kv[1]))
            top_n = len(ranked[0][1])
            ours_n = len(variants.get(ourbody, []))
            if ours_n < top_n:
                outliers.append((nm, ours_n, top_n))
        if outliers:
            total_out += len(outliers)
            print("%-9s %-5d %s" % (mod, len(revs), " ".join("%s(%d-vs-%d)" % t for t in outliers)))
    print("\n%d function(s) where our source is in the MINORITY, written as" % total_out)
    print("(tapes agreeing with us - tapes in the largest rival variant).")
    print()
    print("A ROW HERE IS A LEAD, NOT A FINDING.  Our tree is a coherent 1980-81")
    print("snapshot and the archive spans a decade, so being in the minority is")
    print("usually just being LATER -- most of these are ordinary revision")
    print("history and nothing is wrong with them.  What earns a row attention")
    print("is a lopsided split (1-vs-10) on a function some measured failure")
    print("already implicates.  That is how STORE-SAVED-ACS was found, and")
    print("promoting a row to a finding without a measurement has cost this")
    print("project whole rounds before.")


if __name__ == "__main__":
    main()
