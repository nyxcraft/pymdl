"""Derive src/pymdl/mdl/MANIFEST.tsv -- provenance for every vendored MDL file.

Provenance is DERIVED, not asserted: each file is matched by CONTENT against
the MDL archive (~/mdl-1971-1987) and the PDP-10 muddle tree (~/muddle), with
whitespace normalised and itstar-evacuated files decoded first.  A file that
matches nothing is pymdl's own -- a stand-in, an extract, or a conversion --
and keeps whatever note the previous manifest carried for it.

Two things this catches that a search by filename cannot:

  * the SIX-CHARACTER ITS name.  FN1 is six characters, so `bitsgen` is
    `bitsge.ucr002` on the tape and `compdec` is `compde.ucr030`; both were
    once recorded as having no ITS source at all.
  * a file that lives INSIDE another, like POPWR2's DEFINE inside cargen.mud.

mdl/mdllib is skipped: it is the library BUILD output (tools/build_mdllib.py),
every file in it a copy of a source that lives elsewhere.

  PYTHONPATH=src python tools/mdl_manifest.py [--check]

--check exits non-zero if the manifest is out of date, without writing.
"""

import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from pymdl import its36

ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "pymdl", "mdl")
)
MANIFEST = os.path.join(ROOT, "MANIFEST.tsv")
ARCHIVES = [
    ("", os.path.expanduser("~/mdl-1971-1987/mdl")),
    ("~/muddle/", os.path.expanduser("~/muddle")),
]
SKIP_DIRS = {"mdllib"}  # the library build output
BIN = (".nbin", ".fbin", ".gbin", ".xbin", ".record", ".sav54", ".fix54")
# ITS and TOPS-20 both append a version, so a binary can be "mudref.nbin.2".
# Matching on the bare extension alone lets those through -- and a 27-byte
# stand-in then "matches" inside one, which is a false provenance.
_VER = __import__("re").compile(r"\.\d+$")
MIN_SUBSTRING = 200  # below this, a substring match means nothing


def text_of(raw):
    """Decode a file for comparison: itstar-evacuated files become their words."""
    t = raw.decode("latin-1", "replace")
    if raw[:200] and max(raw[:200]) >= 0xF0:
        try:
            t = "".join(its36.ascii_word(w) for w in its36.decode(raw))
        except Exception:
            pass
    return t


# ITS terminates a text file with ^C, and whether the padding survived
# depends on how a given copy was evacuated -- ours kept it, the archive's
# did not.  That is a file-format artifact, not a difference in content, and
# leaving it in reported two VERBATIM era files as UNRECORDED.  Stripped only
# at the END, and only NUL/ETX/whitespace: a ^C in the middle of a file is
# real data and must still separate two texts that differ.
_PAD = "\x00\x03 \t\r\n\x0c"


def norm(t):
    return " ".join(t.rstrip(_PAD).split())


def index():
    """{normalised text: [provenance]} plus the raw texts, for substring hunts."""
    exact, texts = {}, []
    for prefix, base in ARCHIVES:
        if not os.path.isdir(base):
            continue
        for dp, _, fs in os.walk(base):
            if ".git" in dp:
                continue
            for f in fs:
                if _VER.sub("", f).endswith(BIN):
                    continue
                p = os.path.join(dp, f)
                try:
                    raw = open(p, "rb").read()
                except OSError:
                    continue
                if not raw or len(raw) > 400_000:
                    continue
                rel = prefix + os.path.relpath(p, base)
                n = norm(text_of(raw))
                exact.setdefault(n, []).append(rel)
                texts.append((rel, n))
    return exact, texts


def _stamp_key(stamp):
    """Sort key for a tree.txt timestamp: oldest first, undated last."""
    import datetime

    for fmt in ("%b %d %Y", "%b %d %H:%M"):
        try:
            return (0, datetime.datetime.strptime(" ".join(stamp.split()), fmt))
        except (ValueError, TypeError):
            pass
    return (1, datetime.datetime.max)


def pick(rels, dates, prior=None):
    """Which tape to NAME when several carry byte-identical content.

    PROVENANCE IS STICKY.  This used to be whichever os.walk reached first,
    which is not a decision at all -- when an unrelated normalisation change
    merged more files onto one key, eupdat and newop silently moved from
    7005401 to 100332.  Provenance that shifts because you fixed something
    else is not provenance.

    So an attribution already in the manifest is KEPT as long as the file it
    names still carries identical content.  Only a file with no recorded
    attribution gets a fresh one, and that pick is deterministic: oldest tape
    stamp first, ties broken on the path so directory order cannot decide.

    Ordering alone is not enough to be stable, which is worth stating plainly
    -- many tapes carry the same file with the SAME stamp, so "oldest" falls
    through to a lexicographic tape id, which means nothing.  Choosing that
    for 30-odd already-settled files would have been the same silent
    reattribution in bulk.
    """
    if prior and prior in rels:
        return prior
    return sorted(rels, key=lambda r: (_stamp_key(dates.get(r, "")), r))[0]


def ours():
    for dp, dirs, fs in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in sorted(fs):
            if f == "MANIFEST.tsv":
                continue
            p = os.path.join(dp, f)
            yield os.path.relpath(p, ROOT).replace(os.sep, "/"), p


# Fragments THIS tool generates and appends to a note.  They must be stripped
# when an old note is reused, or each run re-appends to the last run's text and
# a stale claim sticks forever: popwr2 kept "MODIFIED HERE" from a run whose
# threshold no longer applies to it.  Generated text is recomputed, never
# inherited.
_GENERATED = re.compile(
    r"(?:; )?MODIFIED HERE, not byte-equal \([0-9.]+% of that file\)"
    r"(?: -- see compil/CHANGES\.md)?|(?: -- see compil/CHANGES\.md)"
)


def _ungenerated(note):
    return _GENERATED.sub("", note or "").strip().rstrip(";").strip()


def old_notes():
    notes = {}
    for path in (MANIFEST, os.path.join(ROOT, "compil", "MANIFEST.tsv")):
        if not os.path.isfile(path):
            continue
        # only the OLD per-directory manifest listed bare filenames meaning
        # compil/<name>.  Applying that prefix to the main manifest too files
        # every TOP-LEVEL entry under compil/, so inquire.mud was looked up as
        # compil/inquire.mud, found nothing, and was reattributed as if it had
        # never been recorded.
        bare_means_compil = path != MANIFEST
        for line in open(path, encoding="latin-1"):
            f = line.rstrip("\n").split("\t")
            if len(f) >= 4 and f[0] != "file":
                if len(f) >= 5:  # new layout: prov, date, sha, note
                    f = [f[0], f[1], f[3], f[4]]
                # Never inherit a NON-provenance from an earlier run: this
                # tool reads its own output, so carrying "pymdl's own"
                # forward would make an unproven claim self-perpetuating.
                if f[1] in ("pymdl's own", "UNRECORDED", "pymdl STAND-IN"):
                    continue
                key = f[0] if ("/" in f[0] or not bare_means_compil) else "compil/" + f[0]
                notes.setdefault(key, (f[1], _ungenerated(f[3])))
    return notes


# Files whose origin is known but NOT derivable by matching: each is pymdl's
# own work over an era artifact, and each says so in its own header.  Curated
# rather than guessed, and deliberately short -- anything not here and not
# matched stays UNRECORDED, which is a truthful state and a piece of work to
# do, not a blank to fill.
CURATED = {
    # this project's own record of how compil/ differs from the tapes -- not
    # era material, and listing it as "provenance unrecorded" invited the
    # reading that it was a vendored file nobody had identified
    "compil/CHANGES.md": (
        "pymdl's own",
        "the record of every difference between this directory and the archived "
        "originals, with the diffs; not era material",
    ),
    # the same record for the two MIM directories.  Both are byte-identical
    # copies throughout, so theirs says where the files came from and what
    # dialect they are written in, rather than listing diffs there are none of
    "mimc/CHANGES.md": (
        "pymdl's own",
        "the record of what is in this directory, where it came from and what "
        "MIM dialect it needs; not era material",
    ),
    "mimlib/CHANGES.md": (
        "pymdl's own",
        "the record of which MIM library modules are vendored and why the rest "
        "are not; not era material",
    ),
    "matxgp.mud": (
        "pymdl's own, for ch8.2.1's /X and /F",
        "the vendored mat.mud is the ONLY mat source in the archive and has "
        "neither switch -- nor /D /R /W, and it has an undocumented /N where "
        "the manual gives /W -- so the manual describes a later revision; "
        "these are added beside it, never inside it",
    ),
    "compil/wofch.mud": (
        "pymdl's own, over 9006255/ncompi/wofch.fbin",
        "MDL-assembler source RECONSTRUCTED from the pure-code block that fbin "
        'points into (%<PCODE "WOFCH" 0>; no source on any tape): FILE-ASSEMBLE '
        "makes the block's five instructions and literal word for word (6/6), "
        "and the block's one-word trailer -- no global-symbol record, which no "
        "revision of the assembler we hold emits from a <TITLE> -- is not "
        "reproduced.  It REPLICATES the character across all five 7-bit bytes",
    ),
    "compil/popwr2.mud": (
        "pymdl's own, over 9006255/ncompi/popwr2.fbin",
        "MDL-assembler source RECONSTRUCTED from words 39-54 of the same block "
        '(%<PCODE "WOFCH" 39>): FILE-ASSEMBLE reproduces all sixteen, code, '
        "literal and symbol record (16/16).  MIM's later MDL definition of it "
        "(muddle mim/development/mim/mimc/cargen.mud:1070) was this file "
        "until 2026-09-09; it differs from the block on X=0 only",
    ),
    "mprog/itime.mud": (
        "9006255/mprog2/itime.udl037, part VERBATIM",
        "LTIME, ZONE, ZONELIST and BTIME are the era's MDL unchanged; its one "
        "<TITLE ITIME> assembly block is rewritten in MDL",
    ),
    "compil/atosq.mud": (
        "pymdl's own, for PS:<COMPIL>ATOSQ.NBIN",
        "the BOOTSTRAP under EC_SOURCE: coding.mud's line 96 FLOADs ATOSQ while "
        "the assembler is itself loading, and the assembler needs an ATOSQ to "
        "assemble anything.  Once CODING is up, era_compiler assembles the "
        "vendored era source atosq.ucr005 and the era's own twenty words "
        "replace this.  MDL over the native primitives; its SUBR clause goes "
        "through HACK-NAME and SUBR-LABEL",
    ),
    "compil/mudref.mud": (
        "pymdl's own, for PS:<COMPIL>MUDREF.NBIN",
        "the era file is a NEWTYPE plus a reader for it (<TITLE MUDREFIN>); "
        "pymdl supplies the printing side natively, so only the NEWTYPE is "
        "needed for the compiler's FLOAD to succeed",
    ),
    "compil/nt.mud": (
        "pymdl's own, for PS:<COMPIL>NT.NBIN",
        "exists so BOPHAC's first FLOAD succeeds; its compiled OPCS is "
        "immediately replaced by pymdl's native IOPCS, so all it must "
        "contribute is the <NEWTYPE OPCODE!-OP WORD> its source opens with",
    ),
    "compil/ops.vec.txt": (
        "7005401/btb/ops.vec",
        "that binary's WORDS, transcribed to octal and verified word-identical "
        'to it.  Its ITS home is BTB; -- what BOPHAC\'s <BEGIN-HACK "BTB"> '
        "reads -- and PS:<COMPIL>OPS.VEC on the TOPS-20 side, which is the "
        "recipe we build from, so the text sits in compil/.  pymdl keeps no "
        "binaries; pymac/opstables.py renders the itstar form back when BOPHAC "
        "must open a file",
    ),
    "compil/ops.ovec.txt": (
        "7005401/btb/ops.ovec",
        "the companion table, word-identical, same treatment",
    ),
    "mudsav/squoze.tab55.txt": (
        "7005458/mudsav/squoze.tab55",
        "that binary's words in octal, word-identical (9006255's copy is the "
        "same file).  It sits beside ddt.syms55, which describes the same link "
        "and has always been text here; pymac/syms55.py reads it and renders "
        "the era form",
    ),
    "mudsav/ddt.syms55": (
        "MIT's dumped release-55 image",
        "extracted with pdp10-das from mdl55/dsk/mudsav/ts.mud55, per the "
        "file's own header; not a tape file",
    ),
}


def era_dates():
    """{archive-relative path: original tape timestamp}, from the archive's
    own tree.txt -- "showing the original file timestamps as extracted from
    the tape image".  The vintage of a vendored file is the thing you most
    want when judging whether a set of them belongs together, and it is the
    one fact the filesystem cannot tell you: every file here carries its
    checkout date, not its 1980 one."""
    import re

    path = os.path.expanduser("~/mdl-1971-1987/tree.txt")
    out = {}
    if not os.path.isfile(path):
        return out
    stack = []
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        m = re.search(r"[\u251c\u2514]\u2500\u2500 ", line)
        if not m:
            continue
        depth = len(line[: m.start()]) // 4  # nesting is 4 chars per level
        rest = line[m.end() :]
        dt = re.match(r"\[([^\]]+)\]\s+(.*)$", rest)
        stamp, name = (dt.group(1).strip(), dt.group(2)) if dt else ("", rest)
        del stack[depth:]  # any depth, not just tape/dir
        stack.append(name)
        out["/".join(stack)] = stamp
    return out


def near(rel, n, texts):
    """The closest archive file, for one that matches nothing exactly.

    Vendored files are not always byte-equal to a tape: a provenance banner may
    precede the era text, or the file may be a composite.  Saying "pymdl's own"
    for those would be a FALSE claim -- they are era-derived and the manifest
    has to say so, with the difference stated rather than hidden."""
    import difflib

    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    cands = [
        (r, t) for r, t in texts if os.path.basename(r).lower().split(".")[0] in (stem, stem[:6])
    ]
    best, ratio = None, 0.0
    for r, t in cands:
        q = difflib.SequenceMatcher(None, n, t).quick_ratio()
        if q > ratio:
            best, ratio = r, q
    if best and ratio >= 0.80:
        real = difflib.SequenceMatcher(None, n, dict(texts)[best]).ratio()
        if real >= 0.80:
            return best, "era-derived, NOT byte-equal (%.1f%% of that file)" % (real * 100)
    return None, ""


def main():
    check = "--check" in sys.argv
    exact, texts = index()
    notes = old_notes()
    dates = era_dates()
    rows = []
    for rel, path in ours():
        raw = open(path, "rb").read()
        n = norm(text_of(raw))
        sha = hashlib.sha1(raw).hexdigest()[:12]
        cand = exact.get(n)
        was = (notes.get(rel) or (None,))[0]
        prov = pick(cand, dates, was) if cand else None
        note = ""
        if prov is None:
            inside = [r for r, t in texts if n and n in t] if len(n) >= MIN_SUBSTRING else []
            if inside:
                prov, note = (pick(inside, dates, was), "EXTRACT: this text lives inside that file")
        if prov is None:  # ARCHIVE TEXT INSIDE OURS: a
            # vendored file may be the era source VERBATIM with a pymdl
            # provenance banner prepended -- mprog/now.mud is exactly that.
            stem = os.path.splitext(os.path.basename(rel))[0].lower()
            holds = [
                (r, t)
                for r, t in texts
                if t
                and len(t) >= MIN_SUBSTRING
                and t in n
                and os.path.basename(r).lower().split(".")[0] in (stem, stem[:6])
            ]
            if holds:
                holds.sort(key=lambda rt: -len(rt[1]))
                prov = holds[0][0]
                note = "the era source VERBATIM, with a pymdl provenance banner ahead of it"
        if prov is None:  # NEAR match, by name then content
            prov, note = near(rel, n, texts)
        old = notes.get(rel)
        if prov is None and rel in CURATED:
            prov, note = CURATED[rel]
        if prov is None:
            # Nothing matched.  Say WHICH kind of nothing: most of these
            # announce themselves in their own first lines ("stand-in for the
            # era TTY package ..."), and a file that does not is an
            # unrecorded provenance, not a pymdl original by default.
            head = text_of(raw)[:1500].lower()
            if any(k in head for k in ("stand-in", "stand in", "stands in")):
                prov = "pymdl STAND-IN"
                note = note or "no era source: the file's own header says what it stands in for"
            else:
                prov = old[0] if old else "UNRECORDED"
                note = note or (
                    old[1]
                    if old
                    else "no match in the MDL archive or ~/muddle -- provenance unrecorded"
                )
        elif old and old[1] and not note:
            note = old[1]
        # A VENDORED FILE THAT NO LONGER MATCHES ITS PROVENANCE MUST SAY SO.
        # Without this the fallback path kept the previous row verbatim -- old
        # provenance, empty note -- so editing an era file in place left the
        # manifest claiming it was still that tape's text.  That is the one
        # claim this file exists to make, so it is checked here rather than
        # left to whichever branch happened to resolve the provenance.
        if (
            cand is None
            and rel.startswith("compil/")
            and "byte-equal" in note
            and "CHANGES.md" not in note
        ):
            note += " -- see compil/CHANGES.md"
        if cand is None and prov and not prov.startswith(("pymdl", "UNRECORDED")):
            src = dict(texts).get(prov)
            if src is not None and "byte-equal" not in note:
                import difflib as _dl

                pct = _dl.SequenceMatcher(None, n, src).ratio() * 100
                # Only claim MODIFICATION when the file really is that file
                # with edits.  A transcription or an extract scores 0.2% and
                # is not "modified" in any useful sense -- ops.vec.txt is a
                # BINARY rendered to octal, and saying it was modified from
                # the binary is worse than saying nothing.  Their own notes
                # already state the relationship.
                if pct >= 80.0:
                    mark = "MODIFIED HERE, not byte-equal (%.1f%% of that file)" % pct
                    if rel.startswith("compil/"):
                        mark += " -- see compil/CHANGES.md"
                    note = (note + "; " + mark) if note else mark
        rows.append("\t".join([rel, prov, dates.get(prov, ""), sha, note]))
    out = (
        "\t".join(["file", "provenance", "era-date", "sha1-12", "note"])
        + "\n"
        + "\n".join(sorted(rows))
        + "\n"
    )
    if check:
        cur = open(MANIFEST, encoding="latin-1").read() if os.path.isfile(MANIFEST) else ""
        if cur != out:
            print("MANIFEST.tsv is out of date; run tools/mdl_manifest.py")
            return 1
        print("MANIFEST.tsv is up to date (%d files)" % len(rows))
        return 0
    open(MANIFEST, "w", encoding="latin-1").write(out)
    print("wrote %s (%d files)" % (MANIFEST, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
