#!/usr/bin/env python3
"""Load the era MDL compiler into pymdl and compile a FUNCTION with it.

The compiler is an MDL program (MDL Environment manual 5.3: GETORDER plus
COMPILE's three major and three minor passes), so pymdl can run it -- but its
sources are scattered across tape snapshots that disagree with each other, and
a few of its helpers survive only as compiled binaries.  This stages a workable
tree, loads it the way its own load file does, and hands it a function.

    python tools/era_compiler.py                 # stage, load, compile samples
    python tools/era_compiler.py --stage-only    # just build the tree
    python tools/era_compiler.py --root DIR      # stage somewhere specific

With the trees it needs absent it exits 0 with a note.

What the staging has to reconcile, each learned the hard way:

* Prefer a source that declares <PACKAGE ...>: only a package answers <USE>,
  and the snapshots disagree (~/muddle's confor.mud is a bare file of DEFINEs
  where another tree's CONFOR is a package).
* Stage a module under BOTH its declared name and the one the load file asks
  for.  symana.mud USEs "ADVMESS" while the load file says "ADVMES", and a USE
  that misses aborts the whole form, taking its siblings with it.
* Stage a file under every path a snapshot FLOADs it by (CLR;MUDREF NBIN vs
  PS:<COMPIL>MUDREF.NBIN), and at the root as well: CONNECT-DIR never runs
  here, so bare-name FLOADs resolve at <SNAME>, which stays "DSK".
* nt.nbin must be present -- BOPHAC FLOADs it as its first form and a failure
  there aborts the file, taking BEGIN-HACK with it -- even though pymdl's own
  IOPCS is then installed over its compiled OPCS.

And the load order:

* COMPDEC declares 320 ENTRYs; any module that interns one of those names
  first takes it, and the ENTRY is then refused, so COMPDEC must precede every
  compiler module.
* SYMANA sets ANALYZERS only <COND (<GASSIGNED? ARITH-ANA> ...)>, and
  ARITH-ANA is a CARANA entry, so the analyzers precede SYMANA.
* SBRNAM is an assembler source the load file never names (the era shipped a
  compiled SBRNAM.NBIN); it supplies HACK-NAME, and pymdl's assembler builds it.
"""

import argparse
import glob
import io
import os
import re
import shutil
import signal
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import pymdl
from pymdl import eval as _ev
from pymdl.env import MDLError
from pymdl.mudbug import load_tool
from pymdl.reader import Reader


# ERA MATERIAL IS NOT VENDORED INTO THE PACKAGE.  src/ holds Python and MDL:
# anything from the era is MDL source placed there, or a binary CONVERTED to a
# pymac -- never a copy of a tape.  That rule is about what pymdl SHIPS, and it
# still holds.
#
# The era FBINs this gate boots are a different thing: inputs, which nothing
# here can regenerate because MIT's compiler produced them.  They live in
# tests/data/era, mirroring the archive's layout, so the gate and the suite
# both run without a copy of the archive on the machine.  Preferred over the
# archive when present; the archive still answers for anything not vendored
# (the full sweep reaches wider than the tests do).
def _corpus_root():
    here = os.path.dirname(os.path.abspath(__file__))
    vendored = os.path.join(here, "..", "tests", "data", "era", "mdl")
    if os.path.isdir(vendored):
        return os.path.normpath(vendored)
    return os.path.expanduser("~/mdl-1971-1987/mdl")


def _muddle_root():
    here = os.path.dirname(os.path.abspath(__file__))
    vendored = os.path.join(here, "..", "tests", "data", "era", "muddle", "<mdl.comp>")
    if os.path.isdir(vendored):
        return os.path.normpath(vendored)
    return os.path.expanduser("~/muddle/<mdl.comp>")


CORPUS = os.environ.get("PYMDL_ERA_CORPUS", _corpus_root())
MUDDLE = os.environ.get("PYMDL_ERA_MUDDLE", _muddle_root())
LOADFILE = os.path.join(MUDDLE, "pcomp.load.13")

# the build's own modules, plus the helpers its prologue FLOADs
BUILD = """advmes allr backan bitana bitsgen bittst buildl cacs carana cargen
case cback cdrive chkdcl codgen comcod compdec comsub comtem confor cprint cup
infcmp istruc lnqgen mapana mapgen mapps1 mmqgen newrep notana notgen nprint
pass1 peeph spcgen strana strgen symana varana
newop bophac mudhak atosq prntyp ncomfi mudref subrty sbrnam eupdat""".split()
ALIAS = {"bitsgen": ("bitsgen", "bitsge")}
# ~/muddle's spcgen.mud.2 is damaged tape data -- its first form reads
# <SETG SPEC-GEN '    ,6H,6H,6H,6H,6H -- so SPEC-GEN and SPEC-PUT-GEN never get
# defined and CODGEN cannot build GENERATORS.  The corpus revision is intact but
# predates the package system, so take its body and give it the PACKAGE/ENTRY
# header the muddle revision carries: a working SPCGEN reconstructed from the
# two damaged halves.
# header and trailer are the muddle revision's own (its <ENTRY> names only
# SPEC-GEN; SPEC-PUT-GEN is added because CODGEN's dispatch needs it), and the
# ENDPACKAGE matters: the corpus body predates the package system and has none,
# so without it SPCGEN never closes and every module loaded afterwards defines
# into ISPCGEN.
REBUILD = {
    "spcgen": (
        os.path.join(CORPUS, "7445/compil/spcgen.mud.2"),
        '<PACKAGE "SPCGEN">\n<ENTRY SPEC-GEN SPEC-PUT-GEN>\n'
        '<USE "CODGEN" "CACS" "CHKDCL" "COMCOD" "COMPDEC" "STRGEN">\n',
        "\n<ENDPACKAGE>\n",
    )
}
TREES = [MUDDLE] + [
    os.path.join(CORPUS, t)
    for t in (
        "7005458/xcompi",
        "2100099/mdl/comp",
        "100159/mdl/comp",
        "7005401/compil",
        "7445/compil",
    )
]
# binaries the sources FLOAD, and the paths the snapshots ask for them by
BINARIES = (
    ("assem.fbin", "compil/assem.fbin"),
    ("atosq.nbin", "compil/atosq.nbin"),
    # mdllib's coding.mud FLOADs it by the CLR; path (its line 96), the
    # load file by PS:<COMPIL>; stage it under both or ATOSQ is created
    # on CODING's internal OBLIST and never assigned
    ("atosq.nbin", "clr/atosq.nbin"),
    ("connect-dir.nbin", "compil/connect-dir.nbin"),
    ("ops.vec", "compil/ops.vec"),
    ("ops.ovec", "compil/ops.ovec"),
    ("nt.nbin", "compil/nt.nbin"),
    # bophac.mud's FIRST form is <FLOAD "BTB;NT NBIN">, and a failure there
    # aborts the file -- taking BEGIN-HACK and END-HACK with it, which is why
    # both were absent from the image and counted "nothing to compile".  The
    # file was staged under compil/ only, so the BTB; directory never
    # resolved.  Stage it under both, as with atosq.nbin and mudref.nbin.
    ("nt.nbin", "btb/nt.nbin"),
    ("mudref.nbin", "clr/mudref.nbin"),
    ("mudref.nbin", "compil/mudref.nbin"),
    ("wofch.fbin", "compil/wofch.fbin"),
    ("popwr2.fbin", "compil/popwr2.fbin"),
    ("primhk.nbin", "compil/primhk.nbin"),
    ("pureq.nbin", "muddle/pureq.nbin"),
)
LIBRARY = ("macros", "datime", "timfcn", "dow", "now", "itime", "sortx")


# Some modules survive in revisions that differ in a way that decides whether
# the compiler works at all, and newest-by-name does not pick the good one.
# MAPGEN's PUSH-STRUCS reads .NEW after two CONDs that may or may not SET it.
# ~/muddle's mapgen.mud.71 does that read UNGUARDED; the mapgen.mud.5 lineage
# (1100482, 100332, mitdata7202) wraps it:
#     <COND (<ASSIGNED? NEW>
#            <COND (<TYPE? <DATTYP .NEW> AC> <PUT <DATTYP .NEW> ,ACPROT <>>)>
#            <SET TEM <MOVE:ARG .TEM .NEW>>)>
# (matching on "ASSIGNED? NEW" alone does NOT discriminate -- both revisions
# have that string, in the INNER COND)
# Compiling <MAPF <> <FUNCTION (X) .X> .L> (no collector, value used) reaches
# that read with NEW unset, so the unguarded copy cannot compile a
# value-returning MAPF at all.  The era's own peeph.record shows FIND-NOD --
# exactly that shape -- compiling in 45 words, so the guard is what it ran.
# The era's own compilation record (7005458/xcompi/mapgen.record) documents
# MAPGEN **UCR069**, and that is the revision to use: it declares
# <PACKAGE "MAPGEN"> with the full ENTRY/USE, defines every entry, and is the
# source whose per-function instruction counts the record gives us to check
# against.  ~/muddle's mapgen.mud.71 wins the default newest-first search and is
# NOT the same source -- it lacks UCR069's <(NSLOTS 0)> initialiser.  The
# mapgen.mud.5 lineage is a third variant: it guards the <MOVE:ARG .TEM .NEW>
# read but also drops that initialiser, so it trades one unassigned-variable
# failure for another.
SOURCE = {"mapgen": os.path.join(CORPUS, "7005458/xcompi/mapgen.ucr069")}


# The compiler's MDL lives IN THE TREE, on the ITS sname it lived on
# (PS:<COMPIL>).  tools/import_compiler_source.py put it there and
# src/pymdl/mdl/MANIFEST.tsv records each file's provenance and era date;
# the archive is only a fallback
# for anything not imported.  This is the project rule applied to the compiler:
# what we take from the era is MDL under src/, or a pymac.
_IN_TREE = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "pymdl", "mdl", "compil")
)
# the LIBRARY packages pymdl carries as its own source live in mprog/ --
# the era's home for MDL program sources, and on npck's default
# L-SEARCH-PATH.  They were in mdllib/ until that turned out to be a
# BUILD directory that the library build wipes.
_IN_TREE_LIB = os.path.join(os.path.dirname(_IN_TREE), "mprog")


# --- EC_ITS: build from the ITS-side revisions instead ----------------------
#
# The compiler MODULES are OS-neutral -- the only version tests in compil/ are
# seven <OR <==? ,MUDDLE 105> <==? ,MUDDLE 55>> in infcmp.mud, which accept
# BOTH -- so "ITS vs TOPS-20" here is a question about which REVISION of each
# file to read, not about different code.  46 of the 50 BUILD modules have an
# ITS-side source; backan, bitana and bitsgen do not, and keep the revision
# the tree already carries.  (compdec was long counted a fourth: it is on
# 7005401/compil, truncated to compde.ucr029 by ITS's six-character FN1.)
#
# EC_ITS names how many to switch, so the set can be BISECTED: "all", or a
# comma list of module names.  A wholesale swap is the largest vintage change
# this project has attempted, and vintage is what has bitten it -- MACROS from
# the wrong one read 14/14 while quietly going 48/49 clean -- so the switch
# exists to MEASURE the swap, not to assume it.
#
# MEASURED 2026-08-23, AGAINST A CORPUS THIS REPO NO LONGER REACHES:
# `EC_ITS=all` read 14/14 with 49/49 packages clean.  When the swap was first
# tried (2026-08-22) it read 0/14 with 12/49; what changed in between was not
# this switch but compil/ being re-imported from the coherent 1980-81 xcompi
# snapshot, taking the mixed vintages the swap had collided with along.
#
# RE-MEASURED 2026-08-24: that number cannot be reproduced from a checkout.
# Making the tests self-contained vendored the era BINARIES only -- the
# ITS-side revisions are SOURCE -- so `_its_source_for` resolves none of the
# 50 modules and every one falls back to the in-tree TOPS-20 revision.  The
# EC_ITS=all run and the default run were byte-identical, and it still
# printed 14/14.  `_check_its_resolved` now refuses that build outright.
#
# SETTLED 2026-08-24, with PYMDL_ERA_CORPUS pointed at ~/mdl-1971-1987/mdl
# and EC_ITS_FROM pinned so one COHERENT tape supplies every module (without
# the pin the search spans three tapes and mixes vintages, which this file
# already calls wrong for building a compiler).  Two tapes carry a compiler:
#
#   EC_ITS_FROM=7005401/compil   47/50 modules   ->  0/14, 12/49 packages
#   EC_ITS_FROM=7005458/xcompi   43/50 modules   ->  0/14, 49/49 packages
#
# THE FRAMING WAS WRONG.  "ITS vs TOPS-20" implied two rival source sets; in
# fact 41 of the 43 in-tree sources are BYTE-IDENTICAL to 7005458/xcompi.
# The default IS the ITS xcompi snapshot.  Only comcod and pass1 differ, and
# the seven modules xcompi lacks fall back to the tree anyway -- so the whole
# 14/14-to-0/14 collapse rides on two files.  Bisected with EC_ITS naming
# them individually:
#
#   EC_ITS=comcod         ->  0/14   COMPILE never becomes assigned
#   EC_ITS=pass1          -> 13/14   loses DBL, the anonymous-FUNCTION sample
#   EC_ITS=comcod,pass1   ->  0/14
#
# comcod differs by ONE TOKEN: xcompi's ENTRY line carries FUNNY-STACK, an
# atom the in-tree revision keeps internal to the package rather than
# exporting.  DIAGNOSED 2026-08-25, and it is not about COMPILE at all --
# that atom resolves identically in both builds.  The failure is
#
#   Unbound: undefined function / unassigned atom: FCN:INT:INITIAL
#
# and FCN:INT:INITIAL is assigned in both builds -- on a DIFFERENT OBLIST:
#
#   default     T (on COMCOD)     the package's ENTRY oblist
#   ITS comcod  T (on ICOMCOD)    the package's INTERNAL oblist
#
# cdrive calls <FCN:INT:INITIAL .NAME> through COMCOD's entries and finds an
# unassigned atom there.  Counting where every entry lands shows a clean
# cut at the added token:
#
#   default     87 entries -> COMCOD 79, unassigned 8          none internal
#   ITS comcod  88 entries -> COMCOD 43, ICOMCOD 35, ICUP 1, unassigned 9
#
# and in the second, everything from FUNNY-STACK (index 46 of 88) onward is
# the mis-homed part.  One extra name demotes half a package's entries to
# its internal oblist -- and the loader still reports "packages: 49/49
# clean", which is the part that should not be true whatever the cause.
#
# RULED 2026-08-25: pymdl is FAITHFUL here, and there is no engine bug.
# This build runs the era's OWN package system -- <TYPE ,ENTRY> is FUNCTION,
# not a pymdl FSUBR, because libmud/npck.26 is loaded -- and npck's DO-ENTRY
# reads:
#
#   <COND (<==? <OBLIST? .NAME> <1 .OBLIS>>     ; on the INTERNAL oblist
#          <INSERT <REMOVE .NAME> .OBL>)        ; -> move to the package one
#         (<NOT <==? <OBLIST? .NAME> .OBL>>     ; owned by neither
#          <ERROR ENTRY .NAME ALREADY-USED-ELSEWHERE!-ERRORS>)>
#
# The <ERROR> aborts the <REPEAT>, so every name AFTER the offending one is
# never moved and stays internal.  That is precisely the observed cut.
# FUNNY-STACK is already a ROOT atom by the time comcod loads, so the era's
# own rule fires.  pymdl's builtin ENTRY enforces the same rule and signals
# the same error when npck is absent, verified directly.
#
# So xcompi's comcod is incompatible with this tree's load order, and the
# earlier miniatures that "failed to reproduce" were testing a fresh atom,
# which lives on the internal oblist and moves correctly -- nothing was
# owned elsewhere.  Repro is one environment variable:
#
#   PYMDL_ERA_CORPUS=~/mdl-1971-1987/mdl EC_ITS=comcod \
#       EC_ITS_FROM=7005458/xcompi python tools/era_compiler.py
#
# AND THE RECIPE IS ALREADY THE ITS ONE -- re-measured 2026-08-28, and the
# first measurement OVERSTATED it.  The ITS tape carries its own
# 7005458/xcompi/pcomp.load (and a bpcomp.load sibling), and against the
# vendored pcomp.load.13 the BUILD SKELETON is identical: the same
# <LINK '<ERRET T> "" <ROOT>>, <PACKAGE "COMPDEC"> prologue shape, the same
# per-module USE flow -- and the ONE INPUT this driver actually takes from
# the recipe, the module order extracted from its <USE ...> forms, is
# IDENTICAL in both files (modulo ITS's six-character "BITSGE" for
# "BITSGEN"), so following the tape's file would change nothing about the
# build.  That is the exact sense in which the remaining TOPS-20isms are
# cosmetic, and it is measured now rather than asserted.
#
# The differences beyond SNAME and path spelling, for the record: the ITS
# prologue also FLOADs COMPIL;NEWCMP NBIN (7005401 carries compil/newcmp.nbin,
# 330 bytes, beside a newcmp.4 -- unreachable anyway: the engine's archive
# resolver serves only the CLR/BTB/MUDDLE snames); the ITS file has no
# CONNECT-DIR and a shorter support-USE list (no NOW, DFL, FINDATOM); it
# FLOADs XCOMPI;COMPDE FBIN alone where the vendored file adds BIGANA.FBIN
# (bpcomp.load adds CLR;BIGANA and BIGGEN); the interactive epilogues
# genuinely diverge (ITS checks UNAME against a login list, arms an
# 8-minute RUNTIMER and can LOGOUT; the vendored file reads PCOMP.PLAN);
# and the <DEFINE DC ...> USE-TOTAL exists only in the vendored file --
# which is where use_total() reads it, another reason the vendored file
# stays the LOADFILE.
#
# A TRAP, kept because it cost a false start: the compiler modules carry no
# OS conditionals, and the obvious grep for them LIES -- `ITS-CODE`, `ITS-GEN`
# and `ITS-ANA` are substrings of `GETBITS-CODE`, `PUTBITS-GEN` and
# `GETBITS-ANA`.  They are not the operating system.
#
# So: keep the in-tree revisions as the default.  Not habit -- they are the
# xcompi snapshot already, with the two files that break the build held at
# the revision that works.  compdec, incidentally, DOES have an ITS source
# (7005401/compil); only backan, bitana and bitsgen have none anywhere, so
# the "four modules" figure above is three.
_ITS_ROOTS = ("9006255", "7005458", "7005401")  # ITS tapes, newest first
_ITS_BIN = (".nbin", ".fbin", ".gbin", ".record", ".xbin", ".unassm", ".label")


def _its_source_for(module):
    """The ITS-side revision of *module*, or None.

    EC_ITS_FROM names a single tape/directory to take them all from --
    "7005458/xcompi", say -- which is how a COHERENT vintage gets tried.  The
    default order searches several tapes and therefore mixes vintages, which
    is fine for measuring one module and wrong for building a compiler."""
    pin = os.environ.get("EC_ITS_FROM")
    if pin:
        # ITS FN1 is SIX characters, so a longer module name is TRUNCATED on
        # the tape: bitsgen is bitsge.ucr002 and compdec is compde.ucr029.
        # Searching by full name alone reports them absent, which is how both
        # came to be called "no ITS source anywhere".
        hits = [
            h
            for h in sorted(glob.glob(os.path.join(CORPUS, pin, module + ".*")))
            if not h.endswith(_ITS_BIN)
        ]
        if not hits and len(module) > 6:
            hits = [
                h
                for h in sorted(glob.glob(os.path.join(CORPUS, pin, module[:6] + ".*")))
                if not h.endswith(_ITS_BIN)
            ]
        # NEWEST, not first: a directory carries several revisions of a file
        # (cdrive.ucr011 beside cdrive.ucr012) and the era's own ">" second
        # name means exactly this -- highest version wins.
        return hits[-1] if hits else None
    for r in _ITS_ROOTS:
        for d in ("compil", "ncompi", "clr", "btb"):
            hits = [
                h
                for h in sorted(glob.glob(os.path.join(CORPUS, r, d, module + ".*")))
                if not h.endswith(_ITS_BIN)
            ]
            if hits:
                return hits[0]
    return None


# which modules EC_ITS actually resolved, filled in by `_source_for`.  A
# requested swap that silently resolves NOTHING falls back to the very
# revisions it was meant to replace and still reads 14/14 -- see
# `_check_its_resolved`.
_ITS_SEEN = {}

# the four with no ITS-side source anywhere; they keep the tree's revision
# and their absence is not a broken configuration
_ITS_ABSENT = ("backan", "bitana", "bitsgen", "compdec")


def _check_its_resolved():
    """Refuse to report on an EC_ITS build that never happened.

    Only BINARIES (.fbin/.nbin) are vendored under `tests/data/era/mdl`, and
    `_its_source_for` excludes those, so in a self-contained checkout EC_ITS
    resolves nothing at all and every module quietly falls back to the
    in-tree TOPS-20 revision.  The run then prints the same 14/14 the default
    prints -- byte-identical output, measured -- which reads as "the ITS
    build works" when it means "the ITS build never ran".  Fail loudly
    instead: a switch that cannot do anything must not report success.
    """
    if not os.environ.get("EC_ITS") or not _ITS_SEEN:
        return
    got = [m for m, v in _ITS_SEEN.items() if v]
    if got:
        return
    raise SystemExit(
        "EC_ITS is set but resolved an ITS source for 0 of %d modules, so "
        "this build is the DEFAULT one under another name.\n"
        "Only era BINARIES are vendored; the ITS-side SOURCES live outside "
        "the repo. Point CORPUS at a tree that carries them, or drop EC_ITS." % len(_ITS_SEEN)
    )


def _its_wanted(module):
    want = os.environ.get("EC_ITS", "")
    if not want:
        return False
    return want in ("1", "all") or module in want.split(",")


def _source_for(module):
    """Newest source for a module, preferring one that declares PACKAGE.

    The in-tree copy wins: it is the revision this project selected, already
    composed where the surviving tape revisions were damaged -- unless EC_ITS
    asks for the ITS-side revision of this module (see above)."""
    if _its_wanted(module):
        its = _its_source_for(module)
        _ITS_SEEN[module] = its
        if its:
            return its
    intree = os.path.join(_IN_TREE, module + ".mud")
    if os.path.isfile(intree):
        return intree
    pinned = SOURCE.get(module)
    if pinned and os.path.isfile(pinned):
        return pinned
    fallback = None
    for tree in TREES:
        hits = []
        for nm in ALIAS.get(module, (module,)):
            for pat in (nm + ".mud*", nm + ".ucr*", nm + ".[0-9]*"):
                hits += glob.glob(os.path.join(tree, pat))
        hits = [h for h in hits if not re.search(r"\.(nbin|fbin|gbin|record|unassm|label)", h)]

        if hits:
            best = max(hits)
            head = open(best, encoding="latin-1", errors="replace").read(400)
            if "<PACKAGE" in head:
                return best
            fallback = fallback or best
    return fallback


def _load_prntyp(ev):
    """FLOAD the printers, which the era's own recipe does and this did not.

    9006255/ncompi/pcomp.load:239   <FLOAD "COMPIL;PRNTYP">
    muddle <mdl.comp>/pcomp.load.13:143  <FLOAD "PS:<COMPIL>PRNTYP">

    -- both, at the end, after PEEPH.  PRNTYP defines SYMTAB-PRINT, AC-PRINT
    and DATUM-PRINT, the compiler's own structure printers.  Without the
    FLOAD those three atoms are simply absent, and the self-host counted them
    as "not in image": three functions filed under "nothing to compile" that
    are nothing of the kind.  Loaded, all three are FUNCTIONs and compile.
    """
    r = ev('<FLOAD "COMPIL;PRNTYP MUD">')
    if r.startswith(("MDLError", "Unbound", "TimeoutE")):
        return r
    return None


def _imply_source_when_no_emulator():
    """PYMDL_NO_PDP10 implies EC_SOURCE=all.  With the emulator off, an era
    binary cannot be loaded (its fixups) or run, so the helpers must come from
    the MDL stand-ins and assembler sources and the library from source; that
    is exactly the from-source configuration, and the pymac peers registered
    in load() (see _pymac_overrides there) carry what those would have run on
    the machine.  Set once, here, so every EC_SOURCE test below agrees."""
    if os.environ.get("PYMDL_NO_PDP10") and not os.environ.get("EC_SOURCE"):
        os.environ["EC_SOURCE"] = "all"


def stage(root):
    """Build the directory tree the compiler's own FLOADs and USEs expect."""
    _imply_source_when_no_emulator()
    shutil.rmtree(root, ignore_errors=True)
    for d in ("compil", "mdllib", "mudsav", "muddle", "clr", "mdl.comp", "btb"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    staged, missing = 0, []
    for module in BUILD:
        if module in REBUILD and not os.path.isfile(os.path.join(_IN_TREE, module + ".mud")):
            src, header, trailer = REBUILD[module]
            if os.path.isfile(src):
                body = header + open(src, encoding="latin-1", errors="replace").read() + trailer
                for leaf in (module + ".mud", module):
                    open(os.path.join(root, "compil", leaf), "w", encoding="latin-1").write(body)
                staged += 1
                continue
        path = _source_for(module)
        if path is None:
            missing.append(module)
            continue
        body = open(path, encoding="latin-1", errors="replace").read()
        # NOTE: the six source repairs that used to be applied HERE now live
        # IN THE FILES, in src/pymdl/mdl/compil/, each recorded in that
        # directory's CHANGES.md with its full diff against the archived
        # original and with whether it is a restoration or ours.  Rewriting
        # era source on the fly meant the file a reader opened was not the file
        # the compiler ran, which is a good way to be wrong for a long time.
        # ASSEMBLER SYMBOLS AND THE OP PACKAGE -- measured, not fixed here.
        # 18 modules make 147 !-OP references (comcod 36, strgen 23, istruc
        # 15, peeph 12 ...) and NONE of them <USE "OP">; only newop.mud, which
        # defines it.  The era did not need them to: its build was flattened
        # fbins with bare atoms and one OP.  Read through PACKAGE, a module
        # whose path lacks OP interns its own OP atom, and subrs/oblist.py
        # then forks a fresh oblist for the trailer -- that behaviour is
        # era-measured (MDL 55: QQQ!-ZOP with ZOP off the path is a NEW
        # oblist), so the fork is right and the missing path is the problem.
        #
        # The result: OP (542 atoms, INTGO a FUNCTION) sits beside
        # OP!-INITIAL, OP!-ICARGEN and OP!-ICODGEN, all near-empty, and the
        # assembler reports UNDEFINED SYMBOL INTGO / GETYP because the
        # generated code names the fork.  Even <GASSIGNED? INTGO!-OP> at top
        # level answers #FALSE: the trailer reaches OP!-INITIAL.
        #
        # Splicing "OP" into each module's USE list was tried and changes
        # nothing -- every module TRANSLATEs to CC, so USE splices the
        # registered package rather than putting its oblist on the path.  The
        # fix belongs in that machinery, not in a body rewrite, and it is
        # worth little: the RSUBRs still build, so this costs the odd
        # function whose code actually reaches the unresolved opcode (the
        # single "opcode 000" in the self-host), not a bucket.
        decl = re.search(r'<PACKAGE\s+"([A-Z0-9-]+)"', body)
        names = {module}
        if decl:
            names.add(decl.group(1).lower())
        for nm in names:  # under every name it is known by
            text = (
                body.replace('<PACKAGE "%s"' % decl.group(1), '<PACKAGE "%s"' % nm.upper(), 1)
                if decl
                else body
            )
            for leaf in (nm + ".mud", nm):
                open(os.path.join(root, "compil", leaf), "w", encoding="latin-1").write(text)
        staged += 1
    # SBRNAM is HACK-NAME, and pass1.mud:591 FLOADs "SBRNAM" "NBIN" in EVERY
    # mode -- but the era binary was copied only by stage_fbins, so a SOURCE
    # load found a zero-byte sbrnam.nbin, the FLOAD answered "DONE" having
    # defined nothing, and pymdl's native HACK-NAME stood.  That matters
    # because it is a SUBR where the era's is an RSUBR, and coding.mud:847
    # branches on exactly that:
    #
    #   <COND (<AND <GASSIGNED? .FCN> <TYPE? <SET TMP ,.FCN> FSUBR SUBR>>
    #          <ADD-TO-FIXUPS .FCN .COUNT .SWAP T>      ; WIN? -> the ATOSQ path
    #
    # so an MCALL to HACK-NAME took a path the era never took for it, and
    # ADD-TO-B-FIXUPS' unguarded <CHTYPE <ATOSQ ,.ITM> MUDREF> died
    # STORAGE-TYPES-DIFFER -- ATOSQ having correctly answered #FALSE, since
    # "HACK-NAME" is nine characters and SQUOZE encodes six.  Staging the
    # era's own binary here puts HACK-NAME back where PUREQ already is (an
    # RSUBR, staged from muddle/pureq.nbin below), and the branch is the
    # era's again.
    _sbrnam_src = os.path.join(CORPUS, "9000679", "compil", "sbrnam.nbin.1")
    if os.path.isfile(_sbrnam_src) and not os.environ.get("EC_SOURCE"):
        with (
            open(_sbrnam_src, "rb") as _f1,
            open(os.path.join(root, "compil", "sbrnam.nbin"), "wb") as _f2,
        ):
            _f2.write(_f1.read())
    for leaf, dest in BINARIES:
        _want = os.environ.get("EC_SOURCE", "")
        if _want and leaf in _NATIVE_HELPERS:
            continue  # pymdl has it natively
        if _want and leaf in _ASSEMBLED_HELPERS:
            continue  # assembled from the in-tree source at load time, see load()
        if leaf in ("ops.vec", "ops.ovec"):
            from pymdl.pymac import opstables

            opstables.write(
                os.path.join(root, dest), opstables.OPT if leaf == "ops.vec" else opstables.OOPT
            )
            continue
        if _want and (_want in ("1", "all") or leaf in _want.split(",")):
            # EC_SOURCE=1: stage the MDL SOURCE under the name the FLOAD asks
            # for, so the compiler's helpers are INTERPRETED instead of
            # emulated.  The loader decides binary-vs-text by CONTENT, not by
            # extension, so a source file named ASSEM.FBIN loads as source.
            src = _helper_source(leaf)
            if src is not None:
                open(os.path.join(root, dest), "w", encoding="latin-1").write(src)
                continue
        hits = sorted(glob.glob(os.path.join(CORPUS, "*", "*", leaf))) + sorted(
            glob.glob(os.path.join(CORPUS, "*", "*", leaf + ".*"))
        )
        if hits:
            shutil.copy(hits[0], os.path.join(root, dest))
    for lib in LIBRARY:
        if os.environ.get("EC_SOURCE"):
            # A LIBRARY package whose source is VINTAGE-MATCHED is staged as
            # source under the fbin name its FLOAD asks for; the loader decides
            # binary-vs-text by content.  Vintage matters more than "is it
            # MDL": macros.mud.2 is clean MDL and still cannot load, because it
            # opens <DEFINITIONS "MACROS"> and DEFINITIONS is an entry of the
            # LATER VAX npck, not of the 9006255 npck.26 this build uses.  The
            # same tape's own macros.ubkd02 opens <RPACKAGE "MACROS">, which
            # npck.26 does provide.
            _ls = _library_source(lib)
            if _ls is not None:
                with open(
                    os.path.join(root, "mdllib", lib + ".fbin"), "w", encoding="latin-1"
                ) as _fh:
                    _fh.write(_ls)
                continue
        hits = (
            glob.glob(os.path.join(CORPUS, "9006255", "*", lib + ".fbin*"))
            + glob.glob(os.path.join(CORPUS, "*", "mdllib", lib + ".fbin.*"))
            + glob.glob(os.path.join(CORPUS, "*", "mdllib", lib + ".nbin.*"))
        )
        if hits:
            ext = "fbin" if ".fbin" in hits[0] else "nbin"
            shutil.copy(hits[0], os.path.join(root, "mdllib", lib + "." + ext))
    # the assembler sources load() FILE-ASSEMBLEs under EC_SOURCE: the two
    # reconstructions and the era's own atosq source (see _ASSEMBLED_HELPERS).
    # Not modules, so not in BUILD; staged in every configuration so the
    # files a reader finds beside the compiler are the files it can build.
    for leaf in ("wofch.mud", "popwr2.mud", "atosq.ucr005"):
        _src = os.path.join(_IN_TREE, leaf)
        if os.path.isfile(_src):
            shutil.copy(_src, os.path.join(root, "compil", leaf))
    for leaf in ("ncomfi.mud", "prntyp.mud", "prntyp"):  # bare-name FLOADs
        src = os.path.join(root, "compil", leaf)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(root, leaf))
    # EC_NO_MUDSAV=1: leave the pure-mapping databases out, to find whether
    # COMPILATION needs them or only the PCODE references do.  sav.file holds
    # the PCODE blocks and fixup.file their ch19.9 fixup records; the only
    # PCODE reference left in the compiler's input is WOFCH.
    _mudsav = not os.environ.get("EC_NO_MUDSAV")
    fx = os.path.join(CORPUS, "9006255", "mudsav", "fixup.file")
    if _mudsav and os.path.exists(fx):  # the blocks' ch19.9 fixup records
        dfx = os.path.join(root, "mudsav", "fixup.file")
        if not os.path.exists(dfx):
            os.symlink(fx, dfx)
    sav = os.path.join(CORPUS, "9006255", "mudsav", "sav.file")
    if _mudsav and os.path.exists(sav):  # the PCODE blocks live here
        dst = os.path.join(root, "mudsav", "sav.file")
        if not os.path.exists(dst):
            os.symlink(sav, dst)
    # THE FULL SYMBOL TABLE, harvested from the era image itself.  The shipped
    # MUDSAV;SQUOZE TAB55 is the release's EXPORT -- 515 symbols -- but the
    # running interpreter's in-core table (mudsqu.mcr004's SQUPNT) held 5365,
    # and ts.mud55 carries it.  ATOSQ answers from that table, and the fixup
    # path CHTYPEs its answer unguarded, so every symbol the export pruned was
    # a STORAGE-TYPES-DIFFER in a compile here that would have succeeded on
    # the era.  Harvest the pairs out of the image and serve them as the site
    # SQUOZE TAB55 (the loader's "site file-root copy wins" path): the same
    # table the era's own ATOSQ searched, from the era's own bytes.
    #
    # The harvest self-checks or declines: the anchor (AGAIN) must be found,
    # and two known symbols must map to the SAME addresses the shipped export
    # gives them, or nothing is written.
    _img = os.path.expanduser("~/its/bin/mudsav/ts.mud55")
    if os.path.isfile(_img):
        try:
            from pymdl import its36 as _i36
            from pymdl import types as _T
            from pymdl.subrs.squoze import s_squoze as _sqz

            _tmp_ip = pymdl.new_interpreter()

            def _sq(nm):
                return _sqz(_tmp_ip, [_T.String(nm), _T.Fix(0), _T.Atom("T")]).value & 0xFFFFFFFF

            _w = _i36.decode(open(_img, "rb").read())
            _anchor = next(i for i, x in enumerate(_w) if (x & 0xFFFFFFFF) == _sq("AGAIN"))
            _CH = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"

            def _ok(i):
                v = _w[i] & 0xFFFFFFFF
                if not v:
                    return False
                for _ in range(6):
                    if _CH[v % 40] not in _CH:
                        return False
                    v //= 40
                return True

            _lo = _anchor
            while _lo - 2 >= 0 and _ok(_lo - 2):
                _lo -= 2
            _hi = _anchor
            while _hi + 2 < len(_w) and _ok(_hi + 2):
                _hi += 2
            pairs = _w[_lo : _hi + 2]
            check = {
                pairs[k] & 0xFFFFFFFF: pairs[k + 1] & 0o777777 for k in range(0, len(pairs), 2)
            }
            from pymdl.subrs.nlibdb import _squoze_table as _shipped

            ship = _squoze = _shipped(_tmp_ip)
            good = all(check.get(_sq(n)) == ship.get(_sq(n)) for n in ("AGAIN", "LENGTH", "FINIS"))
            if good and len(pairs) >= 2000:
                _md = os.path.join(root, "mudsav")
                os.makedirs(_md, exist_ok=True)
                with open(os.path.join(_md, "squoze.tab55"), "wb") as fh:
                    fh.write(_i36.encode(pairs))
        except (StopIteration, OSError) as _hex:
            import sys as _sys

            print("squoze-harvest declined: %s: %s" % (type(_hex).__name__, _hex), file=_sys.stderr)
    return staged, missing


class _Timeout(Exception):
    pass


def _alarm(sig, frame):
    raise _Timeout("timed out")


# module -> its ncompi fbin (9006255: the snapshot whose SAV/fixups/records
# are already staged).  Modules absent here (backan, cdrive, bitsgen, advmes,
# compdec) load from source in fbin mode too -- the era had COMPDE.FBIN and
# BIGANA.FBIN, which no snapshot preserves.
FBINS = {
    m: m + ".fbin"
    for m in """pass1 codgen symana chkdcl mapps1 cup mapana mapgen varana carana
            cback comsub cargen confor cprint comtem notana notgen strana
            strgen allr lnqgen mmqgen istruc infcmp bittst buildl spcgen cacs
            comcod nprint case peeph newrep""".split()
}
FBINS["bitana"] = "bits.fbin"  # bits.fbin SETGs BIT-ANA/GETBITS-ANA...
_NCOMPI = os.path.join(CORPUS, "9006255", "ncompi")


# --- EC_SOURCE: the compiler's binary helpers, from MDL source --------------
#
# pcomp.load.13 FLOADs eight binaries.  SIX have MDL source somewhere in the
# archive.  POPWR2 and WOFCH have none: their fbins are two-line pointers
# into one pure-code block (%<PCODE "WOFCH" 39> and 0), hand-written
# assembler -- JFFO, an IMUL replication constant -- whose source is lost
# (MIM's later cargen.mud:1070 re-implements POPWR2 in MDL; an earlier note
# here took that for the source).  compil/wofch.mud and popwr2.mud are that
# code read back into assembler source and checked by assembling it: see
# _ASSEMBLED_HELPERS and compil/CHANGES.md.  The block's third entry, SNAMES,
# is an ITS .CALL routine nothing loads.  BIGANA is a glued bundle of the
# analysis modules the next line of pcomp.load USEs by name.
#
# ATOSQ is the one helper whose surviving "source" is PDP-10 ASSEMBLY
# (atosq.mud.1 is <TITLE ATOSQ> / <PUSHJ P* IATOSQ> / <MOVSI A* ...>), so it
# cannot simply be interpreted.  It needs no pymac either: "atom to squoze" is
# <SPNAME> then <SQUOZE>, and both are pymdl builtins (SQUOZE is the radix-40
# encoder, SQUOTA the symbol lookup -- they were compiled code on ITS too).
# So the stand-in is ordinary MDL over the native primitives.
# nt.nbin exists only so BOPHAC's first FLOAD succeeds: its compiled OPCS is
# immediately replaced by pymdl's native IOPCS, put into the read table below.
# So all it needs to contribute is the NEWTYPE its own source opens with --
# BOPHAC PRINTTYPEs OPCODE!-OP on the next line and needs the type to exist.
_NT_MDL = "\t<NEWTYPE OPCODE!-OP WORD>\n"

# mudref.nbin, like nt.nbin, is a NEWTYPE plus a reader for that type
# (<TITLE MUDREFIN>).  pymdl supplies the printing side natively
# (MUDREF-PRINTER); the reader is only reached by input that actually contains
# MUDREF syntax, which compiling a FUNCTION does not.
_MUDREF_MDL = "\t<NEWTYPE MUDREF!-OP WORD>\n"

# The THIRD clause is the one the era's routine is actually FOR.  atosq.mud.1
# is a shell -- <DPUSH TP* (AB)> / <PUSHJ P* IATOSQ> / <JRST FINIS>, with
# IATOSQ itself just <PUSHJ P* ATOSQ> and a FALSE on the fail-return -- so the
# work is the INTERPRETER's ATOSQ, and mudsqu.mid.28:74 says what that is:
#
#     ; GIVEN LOCN OF SUBR RET SQUO NAME ARG AND VAL IN E
#     ATOSQ:  ... PUSHJ P,GETSQU / MOVE A,SQUPNT / CAMN E,1(A) / JRST ATOSQ1
#     ATOSQ1: MOVE E,(A)   ; the SQUOZE NAME word, and skip-return
#
# -- take a SUBR's ADDRESS, find it in the SQUOZE symbol table by that
# address, and answer the symbol's NAME word; no match is the fail-return,
# which is where the #FALSE comes from.  A stand-in that knew only ATOM and
# STRING therefore answered #FALSE for every SUBR, and comcod's
#
#     <SET ITM <CHTYPE <ATOSQ ,.ITM> MUDREF>>
#
# CHTYPEs that #FALSE to MUDREF: STORAGE-TYPES-DIFFER, which is what
# symana's ASCII-ANA, GVAL-ANA and SETG-ANA die of (`,.ITM` is #SUBR RETURN
# there).  Address-to-name is exactly HACK-NAME, which pymdl already serves
# natively for the same reason this file exists -- SBRNAM was assembly too.
#
# That stand-in used to be a literal here as well as a file in compil/, and
# _helper_source prefers the in-tree copy -- so the literal was shadowed and
# never loaded, and the SUBR clause above was fixed only in the copy that
# does not run.  EC_SOURCE was loading a three-clause ATOSQ the whole time.
# There is one copy now, compil/atosq.mud, and it carries the reasoning.
#
# The assembly cannot simply be assembled in its place: mdllib's CODING
# FLOADs CLR;ATOSQ NBIN at its line 96 while CODING -- the assembler -- is
# itself still loading.  (FILE-ASSEMBLE does handle the file otherwise: it
# answers (ATOSQ!-ISYMANA), and the nbin it writes matches the shipped era
# atosq.nbin on every SUBR measured.)  SBRNAM can take that path because
# pass1 FLOADs it long after the assembler is up; this one cannot, which is
# why the era shipped atosq.nbin next to atosq.mud.1 instead.

# Each entry is (glob-relative-to-an-archive-root, extractor) -- or
# (None, literal-MDL-text) for a native stand-in with no era source to read,
# or (None, None) for one that lives only as a file in compil/.
_HELPER_SOURCES = {
    "assem.fbin": ("<mdl.int>/assem.all.*", None),
    "atosq.nbin": (None, None),  # in-tree only: see atosq.mud (the bootstrap)
    "nt.nbin": (None, _NT_MDL),
    "mudref.nbin": (None, _MUDREF_MDL),
    "connect-dir.nbin": ("*/compil/connect-dir.mud.*", None),
    "primhk.nbin": ("*/compil/primhk.[0-9]*", None),
}
# Helpers whose in-tree files are MDL-ASSEMBLER source: wofch.mud and
# popwr2.mud are reconstructions of the pure-code block the two fbins point
# into (%<PCODE "WOFCH" 0> and 39), and atosq.ucr005 is the era's own
# assembly, verbatim.  Under EC_SOURCE they are not staged as files the
# FLOADs find; load() FILE-ASSEMBLEs them once CODING is up, and the words
# are the era's -- POPWR2 16/16, WOFCH's code 6/6, ATOSQ 20/20 against every
# shipped atosq/natosq binary (tests/test_assembler_reconstructions.py).
_ASSEMBLED_HELPERS = {"wofch.fbin", "popwr2.fbin"}
# Helpers pymdl already provides as BUILTINS.  Under EC_SOURCE they are not
# staged.  In the default configuration they ARE loaded, and the note that
# used to sit here -- "the native SUBR is in force anyway" -- was wrong:
# pureq.nbin's RSUBR took the ROOT GVAL, ran on the emulator, and answered T
# for EVERYTHING (a fresh list, a string, the FIX 5 -- measured 2026-09-09),
# because marshalled objects sit above the boundary its address compare
# uses.  So CUP's constant folding (cup.mud:573, <NOT <PUREQ .ELE>>) never
# ran here, while on the era it runs on every impure instruction.  Now the
# native is the apply-boundary peer (load(): _pymac_overrides) and folding
# runs -- which is what exposed REST-of-a-FORM not sharing its cells
# (subrs/struc._to_primtype, tests/test_rest_of_form_shares_cells.py).
_NATIVE_HELPERS = {"pureq.nbin", "sbrnam.nbin"}

# ops.vec / ops.ovec are now GENERATED from Python: pymdl.pymac.opstables holds
# the words and renders them into the itstar form BEGIN-HACK <READB>s, so the
# last era BINARIES the compiler needed are in the tree as Python rather than as
# copies of a tape.  The words round-trip exactly (the bytes do not -- encode
# writes canonical framing -- and it is the words BEGIN-HACK reads).
#
# The note below is kept because the inference it corrects is a tempting one:
# ops.vec / ops.ovec are pure DATA and LOAD-BEARING.  BOPHAC's BEGIN-HACK
# <READB>s each into an 836-word IUVECTOR bound to ,OPT and ,OOPT.  It looks as
# though the contents cannot matter -- pymdl's native IOPCS computes an opcode
# word from the mnemonic itself rather than consulting the tables, and no .mud
# module names ,OPT or ,OOPT -- but staging 836 ZERO words instead of the era
# tables takes the bar from 14 to 0.  Something reads them (the assembler path
# is the obvious suspect), so they are copied verbatim, and the inference that
# they were vestigial is recorded here as WRONG rather than repeated.
_OPS_WORDS = 836

# NOT substitutable, measured: mudref.mud.1 and nt.1 are ASSEMBLER sources, so
# interpreting them fails (STORAGE-TYPES-DIFFER as the backquote hack runs) --
# having "source" is not the same as having MDL.  Their binaries stand.


def _extract_define(text, name):
    """One <DEFINE NAME ...> out of a larger file, balanced on angle brackets --
    POPWR2 is seven lines inside cargen.mud, not a file of its own."""
    i = text.find("<DEFINE " + name + " ")
    if i < 0:
        i = text.find("<DEFINE " + name + "\n")
    if i < 0:
        return None
    depth, j = 0, i
    while j < len(text):
        if text[j] == "<":
            depth += 1
        elif text[j] == ">":
            depth -= 1
            if depth == 0:
                return text[i : j + 1] + "\n"
        j += 1
    return None


# LIBRARY packages whose MDL source is real MDL (not assembly, not an
# itstar-packed file that only LOOKS like text).  macros.mud.2 is the prize:
# 1MACROS is 17 of the 31 PCODE references the compiler's input carries.
# DATIME and TIMFCN survive only as ASSEMBLY (datime.xdl004 is <TITLE DATE> /
# <PUSHJ P* IDATE>) or as a binary (timfcn.abin), and they supply three of the
# four remaining PCODE blocks.  The compiler needs little from them -- cdrive.mud
# states the contract, `#DECL ((D1 D2 T1 T2) <LIST FIX FIX FIX>`, so <DATE> is
# (year month day), <RTIME> is (hours minutes seconds), DAYS only ever gets
# DIFFERENCED, and all three fall out of <DSKDATE> -- and it uses them only to
# print "Job done in: ...".
#
# TRIED AND REVERTED: MDL stand-ins for both, over those native primitives.
# They did remove 1DATIME and 5TIMFC from the PCODE references, and they broke
# the build somewhere else entirely -- `PACKAGE MACROS NOT-FOUND`, 48/49 clean.
# Replacing a package here is not just a matter of matching the entries the
# compiler CALLS; the USE graph around it matters too.  Left for a round that
# can chase that properly rather than guess.
# Vintage-matched sources only: same package system as npck.26.
_LIBRARY_SOURCES = {
    "macros": "9006255/mprog/macros.ubkd*",
    "timfcn": "9006255/mprog/timfcn.umss*",
}
# DATIME, ITIME, NOW and DOW are LIBRARY packages pymdl carries as its own
# source, under src/pymdl/mdl/mdllib -- the tree that mirrors ITS's library
# directory.  Three were assembly on the tapes (a clock wrapper each) and are
# stand-ins; NOW is the era's own MDL, verbatim.  Each file documents which it
# is and what it was derived from.  _library_source prefers them.


def _library_source(lib):
    """MDL source for a LIBRARY package, or None to fall back to its fbin."""
    own = os.path.join(_IN_TREE_LIB, lib + ".mud")
    if os.path.exists(own):
        return open(own, encoding="latin-1").read()
    pat = _LIBRARY_SOURCES.get(lib)
    if pat is None:
        return None
    hits = sorted(glob.glob(os.path.join(CORPUS, pat)))
    if not hits:
        return None
    return open(hits[-1], encoding="latin-1", errors="replace").read()


def _helper_source(leaf):
    """The MDL source standing in for binary helper *leaf*, or None.

    Prefers the in-tree copy, for the same reason as _source_for."""
    spec = _HELPER_SOURCES.get(leaf)
    if spec is None:
        return None
    stem = {
        "atosq.nbin": "atosq",
        "nt.nbin": "nt",
        "mudref.nbin": "mudref",
        "assem.fbin": "assem",
        "primhk.nbin": "primhk",
        "connect-dir.nbin": "connect-dir",
    }.get(leaf)
    if stem:
        intree = os.path.join(_IN_TREE, stem + ".mud")
        if os.path.isfile(intree):
            return open(intree, encoding="latin-1").read()
    pattern, extract = spec
    if pattern is None:  # a native stand-in, not a file
        return extract
    roots = [
        os.path.dirname(MUDDLE),
        CORPUS,
        os.path.expanduser("~/muddle"),
        os.path.expanduser("~/mdl-1971-1987/mdl"),
    ]
    for r in roots:
        hits = sorted(glob.glob(os.path.join(r, pattern)))
        if not hits:
            continue
        text = open(hits[-1], encoding="latin-1").read().replace("\x00", "")
        if extract:
            text = _extract_define(text, extract)
        if text:
            return text
    return None


def stage_fbins(root):
    """FBIN mode: overwrite each staged module with a WRAPPED fbin -- the
    source's own PACKAGE/ENTRY/USE header (the metadata the era's library
    records carried around a binary body), then the fbin text, then
    <ENDPACKAGE>.  The existing load sequence then pulls BINARIES in
    pcomp.load.13's own order, which rounds 71-79 measured to be the only
    order with a warrant.  Returns the count wrapped.

    Round 86: EVERY module loads inside ONE <PACKAGE "CC" "ICC" 13 157> --
    the era's own per-module protocol.  ncompi's 1comp.load/2comp.load
    fload exactly these fbins RAW (fbins carry no package forms) inside
    that single package, re-opened per fload, so every cross-module
    internal reference -- varana's ACTIV? read by symana's compiled ANA,
    subrty's TEMPLATES read by everyone -- is the same atom on ICC by
    construction.  Per-module internal oblists made them silently
    different atoms (round 85's GVAL-of-unassigned-ACTIV? frontier), and
    per-module packages sharing an internal NAME cannot fix it either:
    the package system interns the internal-name atom per-package (the
    era's own PEEP!-ICC!-CC!-PACKAGE naming shows where it lands).
    Source-staged modules -- our fallback where the era MAPF would have
    found an fbin -- join the same package with their PACKAGE/ENTRY/USE/
    ENDPACKAGE forms stripped: one namespace makes the visibility they
    declared moot.  pcomp.load.13's USE-per-name flow still floads each
    staged file; its package-existence checks become recorded no-ops."""
    # the library USE rides INSIDE the package, as 1comp.load's own
    # <USE "DOW"> <USE "DATIME"> <USE "TIMFCN"> do: PACKAGE re-binds
    # .OBLIST to [ICC CC INITIAL ROOT], so an ambient USE never reaches a
    # wrapped file's read path -- IF-NOT read in cdrive must find MACROS'
    # entry atom, not intern a fresh one on ICC
    # Each module opens a package NAMED AFTER ITSELF with the SHARED "ICC"
    # internal oblist (the engine PACKAGE honors the explicit internal
    # name): the name REGISTERS -- so npck USE stops wholesale-refloading
    # modules every time any file USEs them, which re-clobbered ownership
    # (fcompil's USE re-read all of pass1) -- while every internal still
    # unifies on ICC, the round-86 CC lesson.
    LIBUSE = '<USE "MACROS" "DOW" "DATIME" "TIMFCN">\n'

    def CCHDR(nm):
        return ('<PACKAGE "%s" "ICC" 13 157>\n' % nm) + LIBUSE

    # rawmode (the 2026-08-12 experiment): the era's 1comp MAPF LOADed the
    # fbins at TOP LEVEL -- npck PACKAGE paths are (IOBL OBL ROOT), never
    # PKG-OB -- so module atoms interned on INITIAL, and the fbins' bare
    # RVECTOR names (cup's "OP") resolved ambient.  Raw staging drops the
    # CC wrapper everywhere and the tree loads the era's own way.
    raw = bool(os.environ.get("EC_RAW"))
    CC = "" if raw else CCHDR("CC")
    # EC_RAW_EXCEPT=cup,newrep -- wrap every module BUT these, so the named
    # ones stay OUR MDL SOURCE inside an otherwise all-binary build.  That is
    # the only bisection that separates the two remaining explanations for
    # PRE-ALLOC-VAR.  Measured: raw compiles ZV3 (54 words) where source
    # dies TOO-FEW-ARGUMENTS-SUPPLIED, and the two configurations differ in
    # EXECUTION PATH, not just in code -- raw runs MIT's machine code on
    # pdp10.py, source runs MDL through eval.py.  Adding our modules back one
    # at a time says which of them (if any) carries the difference; if none
    # does, the difference is the interpreter, not the source.
    _except = {
        m.strip().lower() for m in os.environ.get("EC_RAW_EXCEPT", "").split(",") if m.strip()
    }
    wrapped = 0
    for mod, leaf in sorted(FBINS.items()):
        if mod.lower() in _except:
            continue
        fb = os.path.join(_NCOMPI, leaf)
        mud = os.path.join(root, "compil", mod + ".mud")
        if not (os.path.isfile(fb) and os.path.isfile(mud)):
            continue
        body = open(fb, encoding="latin-1", errors="replace").read()
        text = CC + body + ("" if raw else "\n<ENDPACKAGE>\n")
        for leaf2 in (mod + ".mud", mod):
            open(os.path.join(root, "compil", leaf2), "w", encoding="latin-1").write(text)
        wrapped += 1
    # source-staged modules join the same package, package forms stripped
    cdir = os.path.join(root, "compil")
    # the LIBRARY packages never lived in the era's COMPIL; -- staged
    # copies there get CC-wrapped and USE then autoloads the wrapper,
    # whose reads intern every atom on ICC (DAYS!-ICC shadowed
    # DAYS!-TIMFCN and cdrive's compile died on the unassigned twin).
    # Remove them so USE resolves to mdllib, the era's own path.
    for f in list(os.listdir(cdir)):
        if f.split(".")[0].lower() in LIBRARY:
            fp = os.path.join(cdir, f)
            if os.path.isfile(fp):
                os.remove(fp)
    mods = {f2.split(".")[0].upper() for f2 in os.listdir(cdir)}
    for f in sorted(os.listdir(cdir)):
        p = os.path.join(cdir, f)
        stem = f.split(".")[0]
        # Skip the modules that were actually WRAPPED as binaries -- not every
        # module that HAS a binary.  A module held back by EC_RAW_EXCEPT is
        # still in FBINS, so the old test skipped it here and left its
        # <PACKAGE>/<ENTRY>/<USE> wrapper standing while every other module
        # went flat.  Its <USE>s then resolved to nothing, its internal names
        # interned fresh on its own oblist, and the load died on them:
        # EC_RAW_EXCEPT=comcod gave "LVAL of unbound atom: IND!-ICOMCOD",
        # strgen IND!-ISTRGEN, codgen IND!-ICODGEN, cargen VERBOSE.  That made
        # the one switch built for bisecting raw-mode faults unusable, and
        # blocked era_tape_diff --raw for the same reason.
        if not os.path.isfile(p) or (stem in FBINS and stem.lower() not in _except):
            continue
        try:
            src = open(p, encoding="latin-1", errors="replace").read()
        except OSError:
            continue
        if not re.match(r'\s*<PACKAGE\s+"', src) or '"ICC"' in src[:80]:
            continue
        src = re.sub(r"<PACKAGE\s+\"[A-Z0-9-]+\"\s*>", "", src, count=1)
        # header ENTRY forms only -- column 0, plain atom lists.  The
        # <DEFINE <ENTRY COMPILE> ...> idiom nests an ENTRY form mid-line
        # (cdrive.mud), and eating THAT leaves a nameless DEFINE.
        src = re.sub(r"(?m)^<[R]?ENTRY\b[^<>]*>", "", src)
        if raw:
            # at top level there is no package to receive the idiom's ENTRY
            src = re.sub(r"<ENTRY\s+([A-Z0-9?:\-]+)>", r"\1", src)
        # same BLOCK-ROOT rule as the root drivers: ncomfi/prntyp are ALSO
        # staged into compil/ under both names, and the autoload chain reads
        # those copies -- a surviving <BLOCK (<ROOT>)> prologue interns
        # COMPILE on ROOT and blocks cdrive's ENTRY
        src = re.sub(r"<BLOCK \(<ROOT>\)>[\s\S]*?<ENDBLOCK>", "", src, count=1)

        # USE lists carry two kinds of names: staged compiler modules,
        # whose visibility one namespace makes moot, and LIBRARY packages
        # (TIMFCN, DOW, and the autoload chain that reaches mdllib's
        # macros.fbin, the only definer of IF-NOT).  The era kept library
        # USEs at CC level (1comp.load's <USE "DOW"> <USE "DATIME">
        # <USE "TIMFCN">); drop only the module names.
        def _use_fix(mm):
            keep = [q for q in re.findall(r'"([A-Z0-9-]+)"', mm.group(0)) if q not in mods]
            if keep:
                return "<USE %s>" % " ".join('"%s"' % q for q in keep)
            return ""

        src = re.sub(r"<USE\s+(?:\"[A-Z0-9-]+\"\s*)+>", _use_fix, src, count=1)
        src = re.sub(r"<ENDPACKAGE\s*>", "", src)
        open(p, "w", encoding="latin-1").write(CC + src + ("" if raw else "\n<ENDPACKAGE>\n"))
    # the root drivers load LAST, and their <USE "COMPDEC"> under CC finds
    # no such package -- npck then RE-floads compdec.mud, whose interpreted
    # MESSAGE re-clobbers comcod.fbin's compiled one (the parent every
    # comcod RSUBR-ENTRY names).  Give them the same treatment: package
    # forms stripped, module USEs filtered, wrapped in CC.  The era's own
    # encomf ran packageless at root, so this is a return to form.
    for leaf in ("ncomfi.mud", "prntyp.mud", "prntyp"):
        p = os.path.join(root, leaf)
        if not os.path.isfile(p):
            continue
        src = open(p, encoding="latin-1", errors="replace").read()
        if CC and src.startswith(CC):
            continue
        src = re.sub(r"<PACKAGE\s+\"[A-Z0-9-]+\"\s*>", "", src, count=1)
        src = re.sub(r"(?m)^<[R]?ENTRY\b[^<>]*>", "", src)
        # the drivers' <BLOCK (<ROOT>)> ... <ENDBLOCK> prologue pins COMPILE/
        # STATUS to ROOT at READ time -- under one CC namespace that is moot,
        # and the ROOT intern it creates blocks cdrive's <DEFINE <ENTRY
        # COMPILE>> whenever the driver is read early (the deep-always
        # autoload exposed exactly that)
        src = re.sub(r"<BLOCK \(<ROOT>\)>[\s\S]*?<ENDBLOCK>", "", src, count=1)

        def _use_fix2(mm):
            keep = [q for q in re.findall(r'"([A-Z0-9-]+)"', mm.group(0)) if q not in mods]
            if keep:
                return "<USE %s>" % " ".join('"%s"' % q for q in keep)
            return ""

        src = re.sub(r"<USE\s+(?:\"[A-Z0-9-]+\"\s*)+>", _use_fix2, src)
        src = re.sub(r"<ENDPACKAGE\s*>", "", src)
        open(p, "w", encoding="latin-1").write(CC + src + ("" if raw else "\n<ENDPACKAGE>\n"))
    # nested floads inside era binaries: case.fbin floads COMPIL;PRCOD NBIN;
    # fcompil.mud floads COMFIL.MUD, and ncompi carries comfil.fbin.  Both
    # reads happen INSIDE the CC package, exactly where the era read them,
    # so they stage raw -- no wrapper.
    #
    # PRCOD provenance: nine of the ten surviving prcod.nbin copies (9000679
    # and siblings -- the "byte-identical" set) descend from one damaged
    # master with BIT 35 (the low bit) OF EVERY WORD ZEROED: PUSH TP,1(AB)/
    # ASH A,1/MOVSI A,1 collapse to their y=0 forms, the TYPVEC squoze in the
    # fixup record stops resolving, and the MPOPJ fixup loc slides off the
    # JRST onto the MOVSI before it -- leaving a stale release-52 JRST 742630
    # in the code, which happens to equal release 55's STACKF+0o57 (mid
    # APTYPE dispatch table).  7005401's copy is the intact original: its
    # words match primhk.1's assembler source and its fixup locations land on
    # the actual reference sites.  Stage that one; fall back to the rotted
    # lineage only if 7005401 is absent.
    _corpus = os.path.dirname(_NCOMPI)
    _prcod = os.path.join(os.path.dirname(_corpus), "7005401", "compil", "prcod.nbin")
    if not os.path.isfile(_prcod):
        _prcod = os.path.join(os.path.dirname(_corpus), "9000679", "compil", "prcod.nbin.1")
    if os.path.isfile(_prcod):
        with open(_prcod, "rb") as fsrc, open(os.path.join(cdir, "prcod.nbin"), "wb") as fdst:
            fdst.write(fsrc.read())
    _comfil = os.path.join(_NCOMPI, "comfil.fbin")
    if os.path.isfile(_comfil):
        _cf = open(_comfil, "rb").read()
        # fcompil's <FLOAD "COMFIL.MUD"> resolves in the CURRENT sname
        # (COMPIL;), root kept too for the encomf-at-root shape
        for _dst in (os.path.join(root, "comfil.mud"), os.path.join(cdir, "comfil.mud")):
            with open(_dst, "wb") as fdst:
                fdst.write(_cf)
    # comfil.fbin in turn floads NCOMPI;GETORD FBIN and NCOMPI;SNMSET FBIN,
    # both in ncompi itself
    _ncdir = os.path.join(root, "ncompi")
    if not os.path.isdir(_ncdir):
        os.makedirs(_ncdir)
    for _leaf in ("getord.fbin", "snmset.fbin"):
        _src = os.path.join(_NCOMPI, _leaf)
        if os.path.isfile(_src):
            with open(_src, "rb") as fsrc, open(os.path.join(_ncdir, _leaf), "wb") as fdst:
                fdst.write(fsrc.read())
    # pass1.fbin floads SBRNAM NBIN from COMPIL; -- same sibling snapshot,
    # byte-identical across the corpus copies checked.  Under EC_SOURCE it is
    # not staged at all: SBRNAM is HACK-NAME, and pymdl now serves that
    # natively, so the era binary has nothing left to contribute.
    _sbrnam = os.path.join(os.path.dirname(_corpus), "9000679", "compil", "sbrnam.nbin.1")
    if os.path.isfile(_sbrnam) and not os.environ.get("EC_SOURCE"):
        with open(_sbrnam, "rb") as fsrc, open(os.path.join(cdir, "sbrnam.nbin"), "wb") as fdst:
            fdst.write(fsrc.read())
    # the mode marker: load() switches to the era's own 1comp/2comp order,
    # under which every compiled definition lands AFTER its interpreted
    # source-fallback shadow
    open(os.path.join(root, "ccmode"), "w").write("RAW\n" if raw else "CC\n")
    return wrapped


def load(root, verbose=True):
    """Load the compiler; returns the interpreter."""
    _imply_source_when_no_emulator()
    signal.signal(signal.SIGALRM, _alarm)
    ip = pymdl.new_interpreter()
    # The LIBRARY set above includes DATIME, which survives only as ASSEMBLY
    # (<TITLE DATE> / <PUSHJ P* IDATE>) and whose <DATE>/<RTIME>/DAYS "all
    # fall out of <DSKDATE>".  pymdl substitutes that assembly in Python, and
    # since 2026-08-31 the interpreter no longer volunteers <DSKDATE> -- it is
    # TAA's name, not MDL's, and an assigned GVAL of it shadows a file's own
    # forward-referenced label in ASSEM.  The driver that loads the library is
    # the right place to supply the library's substrate, which is where the
    # era got it too (TAA;TELLB / LIBMUD, alongside the packages).
    #
    # Only the two INTERNAL substrates, though, not DSKDATE itself.  Measured
    # 2026-09-08: ecomp.55save has no DSKDATE (<GASSIGNED? DSKDATE> is false)
    # and compiles a call to it as an external MCALL by name, 12 words
    # (era_oracle case DT1).  With DSKDATE assigned here as a pymdl SUBR,
    # coding.mud took the SUBR path and ATOSQ had no era label to answer, so
    # every function calling it -- mdllib's DATE, RTIME:SEC, FIX-DATE, ITIME
    # -- died STORAGE-TYPES-DIFFER on <CHTYPE #FALSE MUDREF>.
    #
    # EXCEPT under EC_SOURCE, where DATIME itself is interpreted from
    # mdllib source and its DATE/RTIME call <DSKDATE> outright: that build
    # needs the library's substrate the way the era's TELLB supplied it, or
    # the "Job done in:" printout dies UNBOUND DSKDATE on every compile
    # (the gate's from-source configuration, 0/14, measured).
    from pymdl.subrs.registry import register_era_shims

    register_era_shims(ip, names=None if os.environ.get("EC_SOURCE") else ("IDSKDATE", "TDSKDATE"))
    # This SESSION is the compiler.  Under the PYMDL_PYCOMPILE_ALL harness the
    # DEFINE hook would compile the era compiler's own source-staged FUNCTIONs
    # -- and every function fed to it -- before the compiler under test ever
    # saw them.  Set at creation, because the boot below is where most of
    # those DEFINEs run; a flag set after load() came too late and the session
    # died inside its own compiled MDL ("LVAL of unbound atom: FCN").
    ip._no_pycompile_hook = True
    if os.path.isfile(os.path.join(root, "ccmode")):
        # FBIN mode renders NEWTYPE vectors deep, and the choice must be
        # fixed BEFORE the persistent machine first builds
        ip._deep_newtypes = True
    ip.out = io.StringIO()
    ip._file_root = root
    load_tool(ip, "OP")
    load_tool(ip, "CODING")

    def ev(text, secs=180):
        ip.out = io.StringIO()
        try:
            signal.alarm(secs)
            return pymdl.unparse(_ev.evaluate(ip, Reader(text, ip).read()))
        except Exception as exc:
            return "%s: %s" % (type(exc).__name__, str(exc)[:70])
        finally:
            signal.alarm(0)

    ev('<SETG L-SEARCH-PATH (["COMPIL"] ["MDLLIB"])>')
    ev("<SET MESSAGE-CHANNEL <>>")
    _mk = os.path.join(root, "ccmode")
    rawmode = os.path.isfile(_mk) and open(_mk).read().startswith("RAW")
    if rawmode:
        # the era's fbins AND its own sources spell bare package names --
        # bophac.mud's top-level <PRINTTYPE OPCODE!-OP ...>, cup's RVECTOR
        # "OP" -- so the write-time path had the PACKAGE oblist visible.
        # READ resolves a trailer's oblist NAME along .OBLIST (15.3; the 55
        # makes X!-ZOP at top level a NEW oblist when ZOP is not on the
        # path), so the append must precede the first such read: appended
        # at the END of the ambient path it resolves existing names without
        # ever capturing fresh interns; raw mode has no per-file rebinds,
        # so one append covers every load.
        ev("<SET OBLIST (!.OBLIST <GET PACKAGE OBLIST>)>")
    # pcomp.load.13's prologue settings.  These are not decoration: the era ran
    # its compiler in this configuration and its code reads them unguarded.
    for _form in (
        "<OR <ASSIGNED? PURE!-> <SET PURE!- T>>",
        "<SETG EXPERIMENTAL T>",
        "<SET TEMPLATE-DATA T>",
        "<COND (<NOT <ASSIGNED? SILENT!->> <SET SILENT!- <>>)>",
        "<SETG L-NOISY <>>",
        "<SETG L-NO-DEFER T>",
        # SUBRTY's table names all 189 SUBRs by GVAL, and one of them
        # is ,MULTI-SECTION!- -- TOPS-20 extended addressing, which
        # does not exist on ITS.  The era's own comp105.load.21 line
        # 60 handles exactly this: <COND (<NOT <GASSIGNED?
        # MULTI-SECTION>> <SETG MULTI-SECTION ,TIME>)>, binding the
        # ATOM to another SUBR so the reference resolves.  Without it
        # subrty.mud stops mid-table and SUBRS/TEMPLATES never get
        # set, which is what a compiled <STRING .A .B> then trips on.
        "<COND (<NOT <GASSIGNED? MULTI-SECTION!->> <SETG MULTI-SECTION!- ,TIME>)>",
        # RECONSTRUCTION, not a replay: CODGEN, VARANA, COMCOD and
        # MAPGEN all compare against the marker ATOM FUNNY-STACK --
        # VARANA does <PUT .FCN ,ACS '(FUNNY-STACK)> and CODGEN then
        # tests <MEMBER .ACST '![(STACK) (FUNNY-STACK)!]> -- but no
        # <ENTRY> in any snapshot declares it and VARANA does not USE
        # CODGEN, so each package interns its own and the test can
        # never match.  ROOT is the only OBLIST on all four paths, so
        # the era's environment must have reached it there.  Its
        # sibling STACK *is* a COMPDEC entry, which is what the
        # comparison expects of both.
        '<INSERT "FUNNY-STACK" <ROOT>>',
        # Same pattern, same evidence: ASTATE (the arithmetic
        # analyzers' state table) is SETGd by CARANA and read by
        # MAPANA's analyzer at <NTH ,ASTATE .STATE>; neither USEs the
        # other, no <ENTRY> anywhere names it, and BOTH era fbins
        # (carana.fbin.3, mapana.fbin.2) reference it BARE -- so in
        # the era the two resolved to one atom, and ROOT is the only
        # OBLIST on both paths.
        '<INSERT "ASTATE" <ROOT>>',
    ):
        ev(_form)
    for f in ("NEWOP", "BOPHAC", "MUDHAK"):
        ev('<FLOAD "PS:<COMPIL>%s.MUD">' % f)
    ev('<BEGIN-HACK "BTB">')
    # pcomp.load.13 line 16, and it is not optional: BEGIN-MHACK installs the
    # '|' read macro (MUDREFIN), which is how |FINIS / |MPOPJ in an emitted
    # instruction read as a MUDREF the assembler resolves by fixup.  Without it
    # they read as ATOMs literally named "|FINIS", and every compiled function
    # ends in ASSEMBLY ERROR -- UNDEFINED SYMBOL |FINIS.
    ev("<BEGIN-MHACK>")
    # pymdl's backquote macro is a peer of NT.NBIN's compiled OPCS
    ev('<PUT ,READ-TABLE <+ <ASCII !"`> 1> ,IOPCS>')
    if verbose:
        print("backquote  : %s %s" % (ev("<TYPE <QUOTE `A>>"), ev("<CHTYPE <QUOTE `A> FIX>")))
    order = []
    for m in re.finditer(
        r'<USE\s+((?:"[A-Z0-9-]+"\s*)+)>', open(LOADFILE, encoding="latin-1").read()
    ):
        for nm in re.findall(r'"([A-Z0-9-]+)"', m.group(1)):
            if nm not in order:
                order.append(nm)
    if os.path.isfile(_mk):
        # FBIN/CC mode: the era's own per-module order, 1comp.load's MAPF
        # list then 2comp.load's, in OUR module names (NCHKDCL->CHKDCL,
        # BITS->BITANA, ECDRIV->CDRIVE, ENPRIN->NPRINT), remainder after.
        # COMPDEC leads (the read-time macro base); every compiled
        # definition then lands after any interpreted source shadow --
        # comcod's compiled MESSAGE must own the shared atom, because every
        # comcod RSUBR-ENTRY names it as parent.
        era = [
            "COMPDEC",
            "PASS1",
            "CHKDCL",
            "MAPPS1",
            "CUP",
            "MAPANA",
            "MAPGEN",
            "VARANA",
            "CARANA",
            "NEWREP",
            "CBACK",
            "COMSUB",
            "CARGEN",
            "CONFOR",
            "CDRIVE",
            "CPRINT",
            "COMTEM",
            "NOTANA",
            "NOTGEN",
            "STRANA",
            "STRGEN",
            "ALLR",
            "LNQGEN",
            "MMQGEN",
            "ISTRUC",
            "INFCMP",
            "BITTST",
            "BITANA",
            "BUILDL",
            "SPCGEN",
            "ADVMES",
            "CASE",
            "SYMANA",
            "CODGEN",
            "CACS",
            "COMCOD",
            "NPRINT",
            "PEEPH",
        ]
        # MEASURED, and left alone deliberately.  The two MAPF lists above are
        # a DIFFERENT module split from this corpus, so NEWREP, BITTST,
        # BITSGEN, BUILDL, SPCGEN, BACKAN, CBACK, COMSUB, ADVMES and CASE are
        # named by neither and land in the remainder -- AFTER CODGEN, whose
        # tail builds the GENERATORS dispatch over every generator there is
        # and says so itself by guarding the form with <GASSIGNED? ARITH-GEN>.
        # So that table is built with holes where the late modules' generators
        # belong, and only survives because <GLOC atom T> leaves a readable
        # #FALSE in the slot (see subrs/spec_subrs.py's GLOC, which wants to
        # stop doing that and cannot yet).
        #
        # Moving the remainder to just before CODGEN does fix the holes -- the
        # "GVAL of unassigned atom: PROG-REP-GEN" then "... BIT-TEST-GEN"
        # failures walk forward and stop -- but it is not free:
        #
        #     as it stands                14/14 samples, dispatch has holes
        #     remainder before CODGEN     13/14  (VSUM: NTH-REST-PUT-OUT-OF-RANGE)
        #     that, plus a correct GLOC   10/14  (CNTDN LSTSUM VSUM: opcode 00)
        #
        # A complete dispatch that loses a sample is not obviously better than
        # an incomplete one that keeps it, and the opcode-00 trio says the
        # ordering moves atom ownership somewhere this has not accounted for.
        # Recorded rather than guessed at.
        #
        # Narrowed further.  Moving only the two modules whose generators
        # CODGEN actually asked for keeps every sample:
        #
        #     NEWREP, BITTST early     14/14, and the hole walks to CASE-GEN
        #     ... plus CASE            13/14  (VSUM again)
        #
        # but the walked-to hole is now a hard FLOAD error rather than a
        # silent #FALSE, which the gate rejects on its own terms -- so this
        # is not a free improvement either, it just moves where the damage
        # shows.  And VSUM compiles perfectly well ON ITS OWN in that image:
        # the failure only appears after earlier samples have been compiled,
        # so it is sequence, not shape.
        #
        # The root is a VINTAGE MISMATCH, and it is worth naming so nobody
        # re-derives it.  These MAPF lists are 7005458/ncompi's, and the
        # sources being staged are muddle's and 9006255's -- a different
        # module SPLIT.  CASE is the proof: case.mud defines CASE-GEN, which
        # CODGEN's dispatch names, and the CASE MODULE appears in neither
        # 1comp.load nor 2comp.load (the "CASE" in both files is an atom in a
        # REMOVE/INSERT list, not a module).  Whatever defined CASE-GEN in the
        # era this recipe came from, it was not a module called CASE.  So no
        # ordering of OUR modules is the era's order, and the holes cannot be
        # closed by permuting this list.
        #
        # LANDED.  The recipe is 9006255/ncompi's own pcomp.load -- the SAME
        # VINTAGE as the fbins staged here -- and its MAPF is the list below:
        #
        #   PASS1 CHKDCL MAPPS1 CUP MAPANA MAPGEN VARANA CARANA NEWREP CBACK
        #   COMSUB CARGEN CONFOR CDRIVE CPRINT COMTEM NOTANA NOTGEN STRANA
        #   STRGEN ALLR LNQGEN MMQGEN ISTRUC INFCMP BITTST BITS BUILDL SPCGEN
        #   ADVMES CASE SYMANA CODGEN CACS COMCOD NPRINT      (PEEPH after)
        #
        # NEWREP 9th, BITTST 26th, CASE 31st -- every one of them BEFORE
        # CODGEN at 33rd, which is exactly what the GENERATORS dispatch needs.
        # (1comp.load and 2comp.load, used here, are a different split and
        # name none of the three; 9006255's copies of those two are identical
        # to 7005458's, so they were never the recipe for this vintage.)
        #
        # Installed it does what it should: every "GVAL of unassigned atom"
        # FLOAD failure disappears -- PROG-REP-GEN, BIT-TEST-GEN, CASE-GEN --
        # and the GENERATORS dispatch is built WHOLE for the first time.
        # It cost one sample (VSUM) while the marshal-heap reclamation of
        # 383c738 was in the tree; that reclamation turned out to be unsound
        # for its own reasons and came out in b8e34b2, and with it gone this
        # is 14/14.  The two were never related except that both were found
        # by pulling the same thread.
        #
        # And the modules should not need ordering at all, because the era did
        # not order them.  codgen.mud carries its own dependency list:
        #
        #   <USE "CACS" "CHKDCL" "COMCOD" "COMPDEC" "STRGEN" "MAPGEN" "MMQGEN"
        #        "BUILDL" "BITSGEN" "LNQGEN" "ISTRUC" "CARGEN" "NOTGEN"
        #        "COMSUB" "BITTST" "CBACK" "ALLR" "CUP" "SUBRTY" "NEWREP"
        #        "CPRINT" "INFCMP" "CASE" "SPCGEN">
        #
        # -- NEWREP, BITTST, CASE, SPCGEN, every generator the dispatch names,
        # each pulled in by autoload before the tail of the file runs.  The
        # file solves its own ordering, which is why no load recipe has to.
        #
        # This staging switches that off deliberately, a few lines below:
        # every module TRANSLATEs to CC so USE finds the package already
        # registered and SPLICES rather than re-FLOADing it, because a real
        # USE re-read all of pass1 and re-clobbered atom ownership.  Having
        # given up demand loading, it needs an order -- and there isn't a
        # correct one to be had.  So the way out is not a better list: it is
        # making USE load-if-absent while still splicing what is present.
        # That is also what would let GLOC stop writing a readable #FALSE.
        order = [nm for nm in era if nm in order] + [nm for nm in order if nm not in era]
        # every module name TRANSLATEs to CC: USE then finds the package
        # registered and SPLICES instead of wholesale-refloading the module
        # file (fcompil's USE re-read all of pass1, re-clobbering ownership);
        # the loading itself is explicit FLOADs in era order -- 1comp.load's
        # own MAPF shape
        # the libraries FIRST, one by one (a multi-name USE dies whole if
        # one member errors, and inside a resilient fload the failure is
        # silent -- IF-NOT then never gets its macro)
        for _lib in ("MACROS", "DOW", "DATIME", "TIMFCN"):
            _r = ev('<USE "%s">' % _lib)
            if verbose and _r.startswith(("MDLError", "Unbound")):
                print("   lib %-8s %s" % (_lib, _r[:60]))
        # translate ONLY the staged CC modules: translating a LIBRARY name
        # (TIMFCN et al. ride the loadfile's USE lists into `order`) makes
        # npck's TRANSLATE? answer "CC" for it, FIND/LOAD then skips the
        # package's own oblist, and every later <USE "TIMFCN"> is a no-op
        # splice -- cdrive carries timfcn source inline and its DAYS read
        # interned on ICC, shadowing DAYS!-TIMFCN for the whole compile.
        staged = [
            nm for nm in order if os.path.isfile(os.path.join(root, "compil", nm.lower() + ".mud"))
        ]
        # EC_ITS_LOAD: the ITS arrangement.  The ITS module sources are BARE
        # BODIES -- only 1 of the 46 declares a <PACKAGE> -- because on ITS
        # every module lives inside ONE package, opened by ncompi/pcomp.load
        # as <PACKAGE "CC" "ICC" 13 157> and closed after the last FLOAD.
        # TRANSLATE is meaningless for them (there is no package to rename);
        # instead the package is opened here and the bodies loaded into it.
        #
        # Note what ncompi/pcomp.load actually does: it FLOADs ONE glued
        # binary, COMPIL;NEWCMP NBIN, inside that package.  It is the USE
        # recipe, not the BUILD recipe, and the .ucr sources are what NEWCMP
        # was built FROM.  So this loads them in the order the TOPS-20 side
        # gives us, which is the part still to be earned.
        its_load = bool(os.environ.get("EC_ITS_LOAD"))
        if its_load:
            # MEASURED 2026-08-25, the first time this switch was reachable
            # (it sat behind the ccmode branch EC_RAW never armed): 0/14 with
            # the sources this tree carries, and the reason is structural, not
            # a bug to chase.  All four dispatch tables DO build, on ICC,
            # which is the authentic ITS shape -- but COMPILE lands on ICC
            # too, so `,COMPILE` reads a different atom and answers #FALSE.
            #
            # The CC arrangement wants BARE BODIES: on ITS every module lives
            # inside the one package the load file opens, and cdrive's
            # <ENTRY COMPILE> then puts COMPILE on CC where a caller reaches
            # it.  AND IT CANNOT GET THEM HERE.  This branch is behind the
            # `ccmode` marker, which only stage_fbins writes -- and
            # stage_fbins replaces each module source with a `'<PCODE "NAME">`
            # stub pointing into the pure-code database.  So in the only mode
            # that reaches this switch there are no MDL bodies to load into
            # the package at all, which is why it read 0/14 with all four
            # dispatch tables built (on ICC, the authentic shape) and COMPILE
            # stranded on ICC where `,COMPILE` answers #FALSE.
            #
            # Refuse rather than produce a number.  The bare bodies are
            # 7005401/compil's .ucr files, outside this repo, and a pinned
            # build from them measures 0/14 on its own account.
            _stub = [
                nm
                for nm in staged
                if open(
                    os.path.join(root, "compil", nm.lower() + ".mud"),
                    encoding="latin-1",
                    errors="replace",
                )
                .read()
                .lstrip()
                .startswith("'<PCODE")
            ]
            if _stub:
                raise SystemExit(
                    "EC_ITS_LOAD wants BARE-BODY module sources to load into "
                    '<PACKAGE "CC" "ICC">, but %d of %d staged modules are '
                    "'<PCODE ...> stubs (%s...).\n"
                    "This switch sits behind the ccmode marker that only "
                    "stage_fbins writes, and stage_fbins is what replaced the "
                    "sources -- so the two cannot be combined as wired.  "
                    "Staging ITS bare bodies (7005401/compil's .ucr files) is "
                    "what it would need." % (len(_stub), len(staged), " ".join(_stub[:4]))
                )
            ev('<PACKAGE "CC" "ICC" 13 157>')
        elif not rawmode:
            for _nm in staged:
                ev('<TRANSLATE "%s" "CC">' % _nm)
        # REDEFINE T for the module floads: our order loads COMPDEC's
        # interpreted MANIFESTs before the fbins (the source-staged modules
        # need its read-time macros), so pass1.fbin's own SETGs of the same
        # constants hit ALREADY-MANIFEST -- structures re-read are never ==?.
        # The era's 1comp MAPF never pre-loaded COMPDEC, so it never faced
        # the collision; REDEFINE is ch14.5.1's own escape, last-load wins
        # exactly as the era's fbin values were the only ones.
        ev("<SET REDEFINE T>")
        for _nm in staged:
            _r = ev('<FLOAD "COMPIL;%s MUD">' % _nm, 600)
            if verbose and _r.startswith(("MDLError", "Unbound", "TimeoutE")):
                print("   fload %-8s %s" % (_nm, _r[:60]))
            if os.environ.get("EC_CKPT"):
                print("   ckpt  %-8s assigned=%s" % (_nm, ev("<GASSIGNED? %s>" % _nm)[:20]))
        if its_load:
            ev("<ENDPACKAGE>")
        ev("<SET REDEFINE <>>")
        # bpcomp.load's own top-level library USE -- macros.fbin is the only
        # definer of IF-NOT/IF, and under CC nothing else pulls the chain in
        ev('<USE "MACROS" "DOW" "DATIME" "TIMFCN">')
    elif "PASS1" in order:  # COMPDEC first, analyzers before SYMANA
        at = order.index("PASS1")
        # CODGEN builds GENERATORS <COND (<GASSIGNED? ARITH-GEN> ...)> exactly
        # as SYMANA builds ANALYZERS from ARITH-ANA, so the generator modules
        # have to precede CODGEN just as the analyzers precede SYMANA
        # NOTE the successive insert(at, ...) makes the FINAL order the
        # REVERSE of this tuple's -- BACKAN..CBACK first, COMPDEC last just
        # before PASS1.  Round 86 tried "correcting" it with reversed() and
        # source mode went 0/14: the inverted order is the one the source
        # route actually needs.  Left exactly as measured.
        for early in (
            "COMPDEC",
            "CHKDCL",
            "SUBRTY",
            "CARANA",
            "VARANA",
            "MAPANA",
            "NOTANA",
            "STRANA",
            "CACS",
            "CARGEN",
            "STRGEN",
            "MAPGEN",
            "NOTGEN",
            "SPCGEN",
            "LNQGEN",
            "MMQGEN",
            "BITSGEN",
            "BUILDL",
            "COMCOD",
            "ISTRUC",
            "CASE",
            "COMSUB",
            "CBACK",
            "BACKAN",
        ):
            if early in order and order.index(early) > at:
                order.remove(early)
                order.insert(at, early)
    if rawmode:
        order = []
    # <USE> LINKS a package that the load file already FLOADed, so this
    # measures the linking step and nothing else.  It used to print "N/N
    # clean", which reads as a verdict on the load: an <ERROR> raised while
    # FLOADing a module -- npck's DO-ENTRY signalling ALREADY-USED-ELSEWHERE,
    # say -- never reaches here, and the line said clean anyway.  The
    # mis-homed count below is what covers that phase.
    _load_prntyp(ev)
    bad = [(nm, ev('<USE "%s">' % nm)) for nm in order]
    bad = [(nm, r) for nm, r in bad if r.startswith(("MDLError", "Unbound"))]
    if verbose:
        print("packages   : %d/%d USE clean" % (len(order) - len(bad), len(order)))
        for nm, err in bad[: 999 if os.environ.get("EC_VERBOSE") else 5]:
            print("   %-9s %s" % (nm, err[:60]))
    # both era load shapes end module loading exactly this way (pcomp.load.13
    # and ncompi's 1comp/2comp.load): COMPILE and COMPILE-GROUP move to ROOT,
    # which is where NCOMFI's <BLOCK (<ROOT>)> reads them.  Idempotent -- an
    # atom already there just errors into the ev() string.
    for _nm in ("COMPILE", "COMPILE-GROUP"):
        ev("<INSERT <REMOVE %s> <ROOT>>" % _nm)
    ev('<FLOAD "NCOMFI.MUD">')
    # SYMANA's ANALYZERS and CODGEN's GENERATORS are both built
    # <COND (<GASSIGNED? ARITH-ANA/ARITH-GEN> ...)>, and those come from CARANA
    # and CARGEN -- which USE the very modules that need the tables, so on the
    # first pass the conditional is false.  Re-run those two files now that
    # everything is assigned; the era's own eupdat/nnupda do the same job.
    # The load file's own <DC> is <USE-TOTAL ...> over every module: USE-TOTAL
    # links a package's INTERNAL oblist as well as its entries, which is what
    # eupdat.mud needs -- the dispatch targets it names (SUBR-ANA on ISYMANA,
    # DEFAULT-GEN on ICODGEN) are internal, not entries.
    m = re.search(r'<USE-TOTAL((?:\s+"[A-Z0-9-]+")+)', open(LOADFILE, encoding="latin-1").read())
    if m:
        ev("<USE-TOTAL%s>" % m.group(1), 300)
    # eupdat.mud exists for exactly this: it SETGs ANALYZERS and GENERATORS
    # (and friends) once every analyzer and generator is loaded and visible.
    # CODGEN's own <COND (<GASSIGNED? ARITH-GEN> ...)> cannot fire on the first
    # pass, because CARGEN (which defines ARITH-GEN) USEs CODGEN.
    ev("<SET REDEFINE T>")
    # Re-run the two files whose dispatch tables are conditional, now that
    # every analyzer and generator is loaded and USE-TOTAL has made the
    # internals visible.  Their OWN forms are the right ones for THIS
    # configuration: eupdat.mud's GENERATORS names SPEC-PUT-GEN, which only the
    # corpus revision of spcgen.mud defines (the packaged one here does not),
    # and mobyg.mud -- where it also lives -- is a developer's script, not a
    # module pcomp.load builds.
    # eupdat.mud exists for exactly this: it SETGs ANALYZERS and GENERATORS
    # (and friends) once every analyzer and generator is loaded and visible.
    # CODGEN's own <COND (<GASSIGNED? ARITH-GEN> ...)> cannot fire on the first
    # pass, because CARGEN (which defines ARITH-GEN) USEs CODGEN.
    ev("<SET REDEFINE T>")
    # Re-run the two files whose dispatch tables are conditional, now that
    # every analyzer and generator is loaded and USE-TOTAL has made the
    # internals visible.  Their OWN forms are the right ones for THIS
    # configuration: eupdat.mud's GENERATORS names SPEC-PUT-GEN, which only the
    # corpus revision of spcgen.mud defines (the packaged one here does not),
    # and mobyg.mud -- where it also lives -- is a developer's script, not a
    # module pcomp.load builds.
    # Twice: the first pass assigns generators that the dispatch form itself
    # names, so the SETG only succeeds on the second.  (The era's environment
    # reached the same state by keeping the compiler loaded across edits.)
    for _pass in (1, 2):
        for again in ("SYMANA", "CODGEN"):
            ev('<FLOAD "COMPIL;%s MUD">' % again, 300)
    ev('<USE "CODING">')
    # pcomp.load.13 SETGs this INSIDE <PACKAGE "CODING" "IC">, so it must be the
    # atom CODING's own ,ONLY-FAST-OUTPUT reads -- set it after the USE, on
    # whichever OBLIST holds it.  ADD-TO-B-FIXUPS opens with <OR
    # ,ONLY-FAST-OUTPUT <CER "BINARY FIXUPS BEING MISUSED">>, and every |FINIS
    # in compiled output arrives as a binary fixup, so an unset flag makes the
    # assembler reject its own compiler's code.
    ev("<SETG ONLY-FAST-OUTPUT T>")
    # unconditionally: coding.mud opens with <OR <GASSIGNED? ONLY-FAST-OUTPUT>
    # <SETG ONLY-FAST-OUTPUT <>>>, so by the time CODING is loaded the flag is
    # already assigned FALSE.  The load file's SETG comes AFTER that load and
    # overwrites it; a set-only-if-unassigned pass would leave the FALSE alone.
    for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
        _a = getattr(_ob, "table", {}).get("ONLY-FAST-OUTPUT")
        if _a is not None:
            ip.setg(_a.name, pymdl.types.Atom("T"), _a.oblist)
    # SBRNAM is assembled at the END of this function, not here.  Here it
    # FAILS -- MDLError: TYPE-MISMATCH, swallowed by the resilient ev() -- and
    # the failure was invisible: pymdl's native HACK-NAME simply stood, and
    # nothing in the load said otherwise.  See the call site for what that
    # cost.
    # pcomp.load.13 lines 61-62, inside its <PACKAGE "COMPDEC"> block (which is
    # also where its <SETG DEATH T> lives).  POPWR2 is a purified RSUBR --
    # <SETG POPWR2 %<RSUBR '[%<PCODE "WOFCH" 39> POPWR2 #DECL ("VALUE" <OR FIX
    # FALSE> FIX)]>> -- so its code comes out of WOFCH's SAV database and runs
    # as era machine code.  CARGEN asks it whether a QUOTE-CODE multiplier is a
    # power of two (and takes the answer as the shift count); BITSGEN asks the
    # same of a mask + 1.  Bind onto COMPDEC's ENTRY ATOM, as above.
    if not os.environ.get("EC_SOURCE"):
        for _f in ("WOFCH", "POPWR2"):
            ev('<FLOAD "COMPIL;%s FBIN">' % _f)
    # (under EC_SOURCE no fbin is staged: the two are ASSEMBLED from the
    # in-tree sources at the END of this function, beside SBRNAM -- a
    # FILE-ASSEMBLE here answers TYPE-MISMATCH, as SBRNAM's did -- and bound
    # onto these same atoms there)
    _pw = ip.gvals.get(("POPWR2", None))
    if _pw is not None:
        for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
            _a = getattr(_ob, "table", {}).get("POPWR2")
            if _a is not None and not ip.gassigned(_a.name, _a.oblist):
                ip.setg(_a.name, _pw, _a.oblist)
    # pcomp.load.13 line 140 FLOADs PS:<COMPIL>PRIMHK.NBIN, which supplies
    # PRIM-CODE (and CONVERT-SAT) -- assembler source that indexes the
    # interpreter's TYPVEC through TVP.  pymdl's peer of that file is the pymac
    # PRIMHK; bind COMPDEC's ENTRY ATOMs to its entries, the way HACK-NAME is
    # bound above.  The compiler reaches PRIM-CODE compiling LENGTH/REST over a
    # structure.  These must NOT be ROOT SUBRs: PRIM-CODE is one of the 320
    # names in COMPDEC's single <ENTRY> form, and an ENTRY for a name already
    # interned elsewhere is refused -- taking every entry after it down with it
    # (ADDRESS:C among them).
    from pymdl.pymac import primhk as _primhk

    for _nm, _impl in (("PRIM-CODE", _primhk.prim_code), ("CONVERT-SAT", _primhk.convert_sat)):
        for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
            _a = getattr(_ob, "table", {}).get(_nm)
            if _a is not None and not ip.gassigned(_a.name, _a.oblist):
                ip.setg(_a.name, pymdl.types.Subr(_nm, _impl), _a.oblist)
    # ... and as apply-boundary overrides: case.fbin's nested PRCOD.NBIN read
    # captures the NBIN's RSUBR OBJECT in reference vectors, so compiled call
    # sites reach the machine code without ever consulting the GVAL.  The
    # override map is what eval's RSUBR apply consults; the pymac peer IS
    # this machine's code for the era assembler file (see pymac/primhk.py).
    ip._pymac_overrides = {"PRIM-CODE": _primhk.prim_code, "CONVERT-SAT": _primhk.convert_sat}
    # THE REST OF THE MACHINE CODE IN THE TREE, the same way (2026-09-09).
    # Every RSUBR the compiler's load leaves behind that is not the compiler's
    # own output has this machine's code beside it: WOFCH and POPWR2 (the
    # pure-code block, pymac/wofch.py), ATOSQ (the era's assembly shell over
    # the interpreter's routine, pymac/atosq.py), HACK-NAME and PUREQ (the
    # native SUBRs sbrnam.nbin and pureq.nbin stand for), CONNECT-DIR
    # (pymac/connect_dir.py, which nothing calls).  Applied by NAME at the
    # RSUBR apply boundary, so it does not matter whether the GVAL holds the
    # era fbin, the assembled reconstruction or a nbin's machine code --
    # PYMDL_NO_PDP10 never enters the emulator for any of them, and the era
    # words stay where they are for the tests that hold the peers against
    # them.  The pymac is preferred in every configuration, as PRIM-CODE is.
    from pymdl.pymac import atosq as _atosq
    from pymdl.pymac import connect_dir as _cdir
    from pymdl.pymac import wofch as _wofch
    from pymdl.subrs.squoze import s_hack_name as _hack_name
    from pymdl.subrs.storage import s_pureq as _pureq

    # EC_NO_PYMAC_PEERS=1 leaves them out, and EC_PYMAC_PEERS=A,B registers
    # only those -- for measuring what each one changes.
    _peers = {
        "WOFCH": _wofch.wofch,
        "POPWR2": _wofch.popwr2,
        "ATOSQ": _atosq.atosq,
        "HACK-NAME": _hack_name,
        "PUREQ": _pureq,
        "CONNECT-DIR": _cdir.connect_dir,
    }
    if os.environ.get("EC_PYMAC_PEERS"):
        _peers = {k: v for k, v in _peers.items() if k in os.environ["EC_PYMAC_PEERS"].split(",")}
    if not os.environ.get("EC_NO_PYMAC_PEERS"):
        ip._pymac_overrides.update(_peers)
    # THE OP FORKS, bound the same way.  newop.mud line 17 declares the
    # ASSEMBLER's pseudo-ops -- "defined in the assembler (CODING)": PSEUDO
    # MQUOTE DECLARE SUB-ENTRY GETYP MCALL ACALL TYPE-CODE, then SYMDEF
    # TYPE-WORD ENTER INTGO VARIABLE ADDR HERE -- on the OP oblist, and 18
    # modules make 147 !-OP references without <USE "OP">.  Read through
    # PACKAGE, a module whose path lacks OP interns its OWN OP atom and
    # subrs/oblist.py forks a fresh oblist for the trailer.  That fork is
    # ERA-MEASURED behaviour and right (MDL 55: QQQ!-ZOP with ZOP off the
    # path IS a new oblist); the missing path is the problem.  Measured, the
    # image holds GETYP!-OP as a FUNCTION beside GETYP!-OP!-ICARGEN and
    # GETYP!-OP!-ICODGEN unassigned, and INTGO likewise.
    #
    # What it costs is not theoretical.  Generated code that names a fork
    # assembles to "ASSEMBLY ERROR -- UNDEFINED SYMBOL GETYP USED AT 5", and
    # the assembler leaves a HOLE where the instruction belongs -- the word
    # 000013777777, right half all ones.  COMPILE still answers an RSUBR, so
    # nothing looks wrong until something CALLS it, and then the emulator
    # halts on "opcode 000".  cdrive's TIME-STR1 is exactly that function: it
    # formats the "Job done in:" line, so the compiler calls it immediately
    # after compiling it.  Its sibling TIMEST1, same file, no !-OP reference
    # in its generated code, compiles to 116 words whose only non-opcode word
    # is the constant pool at the end.
    #
    # Splicing "OP" into each module's USE list was tried and changes
    # nothing: every module TRANSLATEs to CC, so USE splices the registered
    # package rather than putting its oblist on the path.  Bind the forks
    # instead, exactly as HACK-NAME and PRIM-CODE are bound above -- an
    # unassigned atom on an OP!- fork takes the OP oblist's own value.
    # ...but NOT every fork atom, and this cost 35 functions for a day.  As
    # first written the loop bound whatever it found, which is exactly three
    # atoms: GETYP on OP!-ICODGEN and OP!-ICARGEN, and INTGO on OP!-ICODGEN.
    # GETYP is the one TIME-STR1 needed ("UNDEFINED SYMBOL GETYP").  INTGO is
    # NOT used the same way: codgen emits it QUOTED, as a pseudo-op FORM for
    # the assembler to consume --
    #
    #     codgen.mud:952   <AND <L? .RQRG 0> <EMIT '<INTGO!-OP>>>
    #     codgen.mud:110   <COND (.AC-HACK <EMIT '<INTGO!-OP!-PACKAGE>>)>
    #
    # -- and binding the atom to CODING's INTGO FUNCTION makes that emitted
    # form APPLICABLE, which sends the assembler down the wrong branch.  It
    # does not fail where it is bound; it fails in compiles that reach the
    # emitted form, as NON-APPLICABLE-TYPE somewhere else entirely.
    #
    # MEASURED, one binding at a time, on chkdcl's 54 functions:
    #
    #     neither bound       53/54     (the state before this block existed)
    #     GETYP only          53/54     and TIME-STR1 still compiles and runs
    #     INTGO only          18/54     35 lost to NON-APPLICABLE-TYPE
    #     both (as written)   18/54
    #
    # Bisected to the commit with tools/era_selfhost.py over exported trees:
    # good at db2120b, bad at 97cd3f1, which is where the block landed.  A
    # regression this size sat unnoticed because the bar is expensive and the
    # 14-sample gate does not reach chkdcl.
    #
    # RE-MEASURED 2026-09-07 on the 47-case byte oracle, which is a minute
    # rather than twelve, and the tradeoff is sharper than chkdcl showed:
    #
    #     INTGO excluded (as written)   40 of 47 IDENTICAL to MDL 55
    #     INTGO bound on the forks      13 of 47, and AR7 now dies
    #                                   NON-APPLICABLE-TYPE instead of compiling
    #
    # BUT NEITHER STATE IS RIGHT, and the exclusion has a price that was not
    # known when it was written.  <DEFINE AR7 ("TUPLE" TU) <LENGTH .TU>> --
    # any "TUPLE" argument list -- reaches codgen.mud:952, the ONLY site that
    # emits INTGO, because it fires only when RQRG < 0.  With the fork copy
    # unassigned the assembler says
    #
    #     ASSEMBLY ERROR -- UNDEFINED SYMBOL INTGO USED AT 2
    #
    # and leaves a HOLE: MDL 55 puts SKIPGE INTFLG / JSR LCKINT at words 2-3,
    # we put ONE ZERO WORD, every later address shifts by one, and calling the
    # result dies "PDP-10 opcode 000 not implemented".  32 words vs our 31.
    #
    # *** SOLVED 2026-09-08.  IT WAS NEITHER THE BINDING NOR THE ASSEMBLER. ***
    #
    # EXP-MAC (cup.mud:556) walks the code list before the assembler and
    # expands any FORM whose head atom is GASSIGNED -- with one exception,
    # written as an EMPTY COND arm:
    #
    #     (<==? .FRST PSEUDO!-OP!-PACKAGE> <EVAL <2 .ELE>>)
    #     (<==? <GET <OBLIST? .FRST> OBLIST> OP!-PACKAGE>)     <-- do nothing
    #     (<==? .FRST TITLE>)
    #     (<GASSIGNED? .FRST> ... <EVAL .ELE> ... splice ...)
    #
    # A head on the OP PACKAGE OBLIST IS LEFT ALONE, so the ASSEMBLER expands
    # it.  That is how <INTGO!-OP> is meant to survive to DO-ASSEMB.
    #
    # Our OP!-ICODGEN fork defeats the guard.  Measured:
    #
    #     real OP        <GET oblist OBLIST>  ->  OP!-PACKAGE   guard MATCHES
    #     OP!-ICODGEN    <GET oblist OBLIST>  ->  OP!-ICODGEN   guard MISSES
    #
    # which explains BOTH failures at once, and why they looked contradictory:
    #
    #   INTGO unbound   the guard misses, but GASSIGNED? is false too, so
    #                   EXP-MAC leaves it alone by accident -- and the
    #                   assembler then finds the fork atom UNASSIGNED and
    #                   leaves a HOLE.  That is AR7 (and TP1, TP2, TP4).
    #   INTGO bound     the guard misses and GASSIGNED? is true, so EXP-MAC
    #                   expands it EARLY, in the wrong place, and everything
    #                   downstream is wrong.  That is the 13-of-95.
    #
    # So the fix is both halves together: make the forks ANSWER OP!-PACKAGE,
    # and bind INTGO on them like every other OP name.  Then EXP-MAC skips it
    # (as the era intends) and the assembler expands it (as the era intends).
    #
    # The eliminations that got here are worth keeping, since each cost a run:
    # appending OP to the ambient path does nothing (<PACKAGE> rebinds
    # .OBLIST per module); <USE "OP"> in codgen is far too broad (3 of 144);
    # applying INTGO was always correct (TYPE=SPLICE with the right contents);
    # SPLICE evaluation matches MDL 55; and `!` of an empty literal matches it
    # too -- (1 !()) is (1 ()) on BOTH, while (1 !,EL) splices nothing on both.
    _OP_FORK_NEVER = ()  # see above: INTGO is bound now, with the OBLIST fix
    _op_ob = getattr(ip, "oblists", {}).get("OP")
    if _op_ob is not None:
        _op_tab = getattr(_op_ob, "table", {})
        for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
            if not _onm.startswith("OP!-"):
                continue
            for _nm, _a in list(getattr(_ob, "table", {}).items()):
                if _nm in _OP_FORK_NEVER or ip.gassigned(_a.name, _a.oblist):
                    continue
                _src = _op_tab.get(_nm)
                if _src is None:
                    continue
                _v = ip.gvals.get((_nm, _src.oblist))
                if _v is not None:
                    ip.setg(_a.name, _v, _a.oblist)
        # ...and make each fork ANSWER OP!-PACKAGE, which is what EXP-MAC's
        # guard actually tests.  Binding the names without this expands them
        # in the wrong pass; this without the names leaves the assembler a
        # hole.  Both, or neither.
        try:
            ip.setg("EC-OPOB", _op_ob)
            _opname = ev("<GET ,EC-OPOB OBLIST>")
            for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
                if _onm.startswith("OP!-"):
                    ip.setg("EC-OPFORK", _ob)
                    ev("<PUT ,EC-OPFORK OBLIST <GET ,EC-OPOB OBLIST>>")
        except Exception:
            pass
    ev("<DECL-CHECK <>>")  # the era ran its compiler this way
    # the load file sets this inside its <PACKAGE "COMPDEC"> prologue, which we
    # do not replay verbatim; without it the driver stops on an unassigned DEATH
    for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
        _a = getattr(_ob, "table", {}).get("DEATH")
        if _a is not None and not ip.gassigned(_a.name, _a.oblist):
            ip.setg(_a.name, pymdl.types.Atom("T"), _a.oblist)
    # LAST: re-run the two files whose dispatch tables are conditional.  It has
    # to be last -- the path CODING/SBRNAM leave behind is the one under which
    # codgen's <SETG GENERATORS <DISPATCH ...>> resolves every generator it
    # names.  Their own forms are right for THIS configuration; eupdat.mud's
    # GENERATORS names SPEC-PUT-GEN from a different one.
    # REDEFINE T again for these: in fbin mode the files are the fbins,
    # whose re-SETGs of MANIFEST constants abort the whole fload EARLY --
    # before the <SETG GENERATORS <DISPATCH ...>> near the END of codgen,
    # leaving the first load's FALSE in place (the trap: compiled CODE-GEN
    # bounds-checks ,GENERATORS through its GLOTOP cell and reads 0).
    ev("<SET REDEFINE T>")
    for again in ("SYMANA", "CODGEN"):
        ev('<FLOAD "COMPIL;%s MUD">' % again, 300)
    ev("<SET REDEFINE <>>")
    # pcomp.load.13 ends by ASKING the operator:
    #
    #     <PROG () <PRINC "Peep Hole optimizer enabled?">
    #              <SET PEEP!-PEEPH!-PACKAGE <ERROR>> ...>
    #
    # a bare <ERROR> drops to a listener where the person types the answer, so
    # there is no recorded default -- this is a choice, not a reconstruction.
    # Answer no: comcod's ASSEM? reads .PEEP unguarded (unlike .CSOURCE beside
    # it, which it guards with ASSIGNED?), so it must be bound either way, and
    # a peephole pass can only rewrite correct code, never supply it.
    # EC_PEEP=1 answers YES instead.  Which is right is not a matter of
    # taste: ecomp.55save -- the byte oracle -- prints "Peephole 0% 14/14"
    # on every compile, so the image we diff against HAS it enabled, and a
    # word-level comparison against it has to match the configuration.
    _peep = "T" if os.environ.get("EC_PEEP") else "<>"
    ev("<SET PEEP!-PEEPH!-PACKAGE %s>" % _peep)
    # comcod's compiled ASSEM? reads bare .PEEP from its RVECTOR -- in raw
    # mode that atom is INITIAL's (in wrapped mode ICC's), NOT the
    # PEEPH-package one above; answer the operator's "no" on the atom the
    # reader actually resolves, or the peephole pass runs unbidden (the
    # 2PEEPH+3673 write in the circular-splice journal was exactly that)
    ev("<SET PEEP %s>" % _peep)
    # DEBUGSW must be UNASSIGNED, and in raw mode our staging leaves it
    # assigned.  compdec.mud's MESSAGE is
    #
    #     <AND <GASSIGNED? DEBUGSW> <ERROR .SEVERITY .STR>>
    #
    # -- it tests ASSIGNMENT where symana.mud:1158 tests the VALUE too
    # (`<AND <GASSIGNED? DEBUGSW> ,DEBUGSW ...>`), which is the correct idiom
    # and evidently the intent: signal only while DEBUGGING.  So an assigned
    # DEBUGSW makes MESSAGE signal an ERROR for every NOTE and WARNING, and
    # MESSAGE aborts the compile only for severity ERROR or INCONSISTANCY --
    # so those compiles die where the era would have printed a note and
    # carried on.
    #
    # Measured: the SOURCE configuration leaves DEBUGSW unassigned, raw mode
    # has it ASSIGNED with the value #FALSE -- debugging OFF, which is exactly
    # the case MESSAGE gets wrong.  It is assigned because raw staging loads
    # the fbins at top level and interning COMPDEC's ENTRY gives it a value.
    # That is OUR staging's doing, not the era's, so undo it here rather than
    # patch the era's MESSAGE.
    #
    # Worth 5 of 40 on a sampled MDLLIB sweep: 8/40 compiled with DEBUGSW
    # assigned, 13/40 without.
    # `ev` returns the UNPARSED STRING, not an object -- so this compares
    # against "T".  The first version of this tested `types.is_false(...)` on
    # that string and quietly did nothing, inside a bare `except: pass` that
    # hid the fact; the switch stayed on and the measurement stayed wrong.
    # Ask GBOUND?, not GASSIGNED?.  What has to go is the CELL: compiled
    # MESSAGE (comcod.fbin) reads it inline rather than calling GASSIGNED?,
    # so a cell holding anything at all -- including the readable #FALSE that
    # <RGLOC DEBUGSW T> leaves -- reads as "debugging on" and every WARNING
    # becomes a signalled ERROR.  GUNASSIGN removes the cell, which is what
    # this wants; GASSIGNED? stopped being the right question once it learned
    # to tell a GLOC placeholder from an assigned value.
    if ev("<GBOUND? DEBUGSW>") == "T":
        got = ev("<GUNASSIGN DEBUGSW>")
        if ev("<GBOUND? DEBUGSW>") == "T":
            raise MDLError("era_compiler: DEBUGSW would not unassign (%s)" % got)
    # SBRNAM, LAST.  It is HACK-NAME, and the type it arrives as decides which
    # branch the compiler takes for every call to it.  coding.mud:847 --
    #
    #   <COND (<AND <GASSIGNED? .FCN> <TYPE? <SET TMP ,.FCN> FSUBR SUBR>>
    #          <ADD-TO-FIXUPS .FCN .COUNT .SWAP T>)      ; WIN? -> the ATOSQ path
    #
    # -- takes the ATOSQ path only for an interpreter SUBR.  On the era SBRNAM
    # was an RSUBR, so HACK-NAME failed that test and was linked the RSUBR way.
    # pymdl serves it natively as a SUBR, the test passes, and ATOSQ is asked
    # for a squoze name it cannot have: radix-40 packs SIX characters and
    # "HACK-NAME" is nine, so ATOSQ correctly answers #FALSE and
    # ADD-TO-B-FIXUPS' unguarded <CHTYPE <ATOSQ ,.ITM> MUDREF> dies
    # STORAGE-TYPES-DIFFER.  Measured with one-line controls: <HACK-NAME .X>
    # would not compile, while <SPNAME .X> (six) and <NTH .X 1> (three) both
    # did -- so it is the NAME LENGTH, through the SUBR branch, not the callee.
    #
    # Assembling our vendored era sbrnam.mud puts an RSUBR back in its place,
    # and then <HACK-NAME .X> compiles.  It has to happen HERE: the same call
    # up beside <USE "CODING"> answers TYPE-MISMATCH, and the resilient ev()
    # swallowed that for as long as this file has existed.
    # Apply CODING's FILE-ASSEMBLE by ATOM.  Reading the form instead finds
    # pymdl's builtin of that name -- the one that answers "pymdl has no
    # code-generating compiler/assembler" -- because the builtin shadows the
    # package's on the reader's path even after <USE "CODING">.  That is the
    # same trap ATOSQ's measurement hit, and it is why an <FILE-ASSEMBLE ...>
    # written as a form looks like it runs and does nothing.
    _fa = None
    for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
        _a = getattr(_ob, "table", {}).get("FILE-ASSEMBLE")
        if _a is None or ("FILE-ASSEMBLE", _a.oblist) not in ip.gvals:
            continue
        _fa = ip.gvals[("FILE-ASSEMBLE", _a.oblist)]
        if _onm != "ROOT":
            break
    if _fa is not None:
        try:
            _ev.apply_evaluated(
                ip,
                _fa,
                [
                    pymdl.types.String("COMPIL;SBRNAM MUD"),
                    pymdl.types.String("COMPIL;SBRNAM NBIN"),
                    pymdl.types.Atom("T"),
                ],
            )
        except Exception:  # resilient, as everything in this prologue is
            pass
    if _fa is not None and os.environ.get("EC_SOURCE"):
        # THE ASSEMBLED HELPERS (2026-09-09).  wofch.mud and popwr2.mud are
        # reconstructions of the pure-code block their fbins point into, and
        # atosq.ucr005 is the era's own assembly source, verbatim; each
        # assembles to the era's words (tests/test_assembler_reconstructions).
        # Same site and same by-ATOM apply as SBRNAM, for the same reasons.
        # The default path, so the TITLE atoms land on INITIAL where the
        # binding below looks; then POPWR2 and WOFCH go onto every atom of
        # the name still unassigned (COMPDEC's ENTRY atom, which cargen and
        # bitsgen call), and the era's ATOSQ replaces the MDL bootstrap
        # compil/atosq.mud wherever coding.mud's own FLOAD put it (IC).
        ev("<BLOCK (<MOBLIST INITIAL> <ROOT>)>")
        for _f, _ext in (("WOFCH", "MUD"), ("POPWR2", "MUD"), ("ATOSQ", "UCR005")):
            try:
                _ev.apply_evaluated(
                    ip,
                    _fa,
                    [
                        pymdl.types.String("COMPIL;%s %s" % (_f, _ext)),
                        pymdl.types.String("COMPIL;%s NBIN" % _f),
                        pymdl.types.Atom("T"),
                    ],
                )
            except Exception as _exc:  # resilient, and SAID when asked
                if verbose or os.environ.get("EC_VERBOSE"):
                    print("assembled  : %-6s FAILED %s" % (_f, str(_exc)[:60]))
        ev("<ENDBLOCK>")
        for _f in ("WOFCH", "POPWR2", "ATOSQ"):
            _new = ip.gvals.get((_f, None))
            if getattr(_new, "type_name", None) != "RSUBR":
                continue
            for _onm, _ob in list(getattr(ip, "oblists", {}).items()):
                _a = getattr(_ob, "table", {}).get(_f)
                if _a is None or _a.oblist is None:
                    continue
                _cur = ip.gvals.get((_f, _a.oblist))
                _boot = _f == "ATOSQ" and getattr(_cur, "type_name", None) == "FUNCTION"
                if _cur is None or _boot:
                    ip.setg(_a.name, _new, _a.oblist)
    hack = next((v for (nm, _ob), v in list(ip.gvals.items()) if nm == "HACK-NAME"), None)
    if hack is not None:  # the assembly named it on one OBLIST
        for _onm, ob in list(getattr(ip, "oblists", {}).items()):
            a = getattr(ob, "table", {}).get("HACK-NAME")
            if a is not None and not ip.gassigned(a.name, a.oblist):
                ip.setg(a.name, hack, a.oblist)
    # THE ERA'S POST-LOAD STATE, measured on ecomp.55save (2026-09-09): a bare
    # | reads as an ATOM at top level (<TYPE '|> -> ATOM), and pcomp.load's
    # DUMP-COMP does <UNASSIGN <GUNASSIGN READ-TABLE>> before it FSAVEs -- the
    # ` and | hacks are for READING the compiler's sources, not for running
    # the compiler, and the saved image does not carry them.  Ours kept the
    # read table, so mudbug/edit.mud's <RENTRY ... | ...> read a MUDREF here
    # and an ATOM there.  Same state now, once every source is in.
    ev("<COND (<GASSIGNED? READ-TABLE> <GUNASSIGN READ-TABLE>)>")
    ev("<COND (<ASSIGNED? READ-TABLE> <UNASSIGN READ-TABLE>)>")
    # THE ERA'S TOP-LEVEL OBLIST PATH, measured on ecomp.55save (2026-09-09):
    # .OBLIST is (INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE), length 4.  Ours
    # ended 13 deep at ISYMANA: an FLOAD that errors out of a file leaves the
    # file's <PACKAGE> OBLIST binding in place -- MDL 55 does the same, so
    # that is not an engine fault (measured with a BLOCK-leaking file and an
    # ERROR-inside-FLOAD file: 4 -> 3 on both) -- and the SYMANA/CODGEN
    # "again" passes re-enter open packages on top of that.  Every module's
    # own atoms were read through its package binding, so only what is read
    # AFTER the build is affected: mudbug/coding.mud's <TITLE ...> read
    # .NAMED on ISYMANA instead of coding's own oblist, and DO-ASSEMB died
    # LVAL-of-unbound-NAMED.  Pop the leaked bindings and set the era's path.
    while len(ip.lvals.get("OBLIST", [])) > 1:
        ip.unbind("OBLIST")
    _path = ["<MOBLIST INITIAL>", "<ROOT>"]
    for _pk in ("PP", "EDIT"):
        if ev("<GETPROP %s!-PACKAGE OBLIST>" % _pk) not in ("#FALSE ()",):
            _path.append("<GETPROP %s!-PACKAGE OBLIST>" % _pk)
    ev("<SET OBLIST (%s)>" % " ".join(_path))
    return ip, ev


def assigned(ip, name):
    """Is NAME assigned, on whichever OBLIST holds it?

    Reading the bare name after a long load answers about whichever atom the
    current OBLIST path yields, not the one a package assigned -- that probe
    lied repeatedly during this work.  Ask the atom on its own OBLIST."""
    for onm, ob in list(getattr(ip, "oblists", {}).items()):
        a = getattr(ob, "table", {}).get(name)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return "T (on %s)" % onm
    return "#FALSE ()"


def mishomed(ip, root):
    """Entries a package DECLARED but that ended up on its INTERNAL oblist.

    A package's `<ENTRY a b c>` promises those atoms live on the package
    oblist, where a USEr can reach them.  When one lands on the INTERNAL
    oblist instead, the package still loads without error and the loader
    still calls it clean -- the caller just finds an unassigned atom much
    later, in code that has nothing to do with the package.

    That is not hypothetical: xcompi's comcod adds one name to an 88-entry
    list and 36 of them are demoted, while the load reports 49/49 clean.
    So this is reported beside that count, and 0 is part of the bar.

    An entry that is simply UNASSIGNED is NOT counted: eight of comcod's are,
    in the build that works, and the era's own sources declare entries they
    never define.  Only an entry that IS assigned, on the internal oblist, is
    the failure -- that is the one a USEr cannot see.
    """
    import glob as _g
    import re as _re

    out = []
    for path in sorted(_g.glob(os.path.join(root, "*", "*.mud"))):
        src = open(path, encoding="latin-1", errors="replace").read()
        pk = _re.search(r'<R?PACKAGE\s+"([^"]+)"', src)
        en = _re.search(r"<R?ENTRY\b(.*?)>", src, _re.S)
        if not pk or not en:
            continue
        pkg, internal = pk.group(1), "I" + pk.group(1)

        def on(obname, name):
            ob = getattr(ip, "oblists", {}).get(obname)
            a = getattr(ob, "table", {}).get(name) if ob is not None else None
            return a is not None and ip.gassigned(a.name, a.oblist)

        for name in en.group(1).split():
            # ASK THE TWO OBLISTS THAT MATTER, in that order.  Walking every
            # oblist and taking the first hit makes the answer depend on dict
            # order, which is not a decision -- the same trap the manifest's
            # provenance pick had.
            if on(pkg, name):
                continue  # where the ENTRY promised it
            if on(internal, name):
                out.append((pkg, name))
    return out


def compile_function(ip, ev, name, source, verbose=True):
    """Define a FUNCTION and hand it to the era COMPILE; report what came back."""
    atom = _ev.evaluate(ip, Reader(source, ip).read())
    fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(300)
        result = pymdl.unparse(_ev.apply_evaluated(ip, fn, [atom]))
    except Exception as exc:
        result = "%s: %s" % (type(exc).__name__, str(exc)[:80])
    finally:
        signal.alarm(0)
    out = " ".join(ip.out.getvalue().split())
    value = ip.gval(atom.name, atom.oblist)
    if verbose:
        print("  %-7s %-42s TYPE=%s" % (name, result[:42], getattr(value, "type_name", "?")))
        if out:
            print("          %s" % out[:96])
    return result, value


SAMPLES = (
    ("ONE", "<DEFINE ONE () #DECL ((VALUE) FIX) 1>", "<ONE>", "1"),
    ("IDFIX", "<DEFINE IDFIX (X) #DECL ((VALUE) FIX (X) FIX) .X>", "<IDFIX 5>", "5"),
    ("ADD1", "<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>", "<ADD1 5>", "6"),
    ("SQ", "<DEFINE SQ (X) #DECL ((VALUE) FIX (X) FIX) <* .X .X>>", "<SQ 7>", "49"),
    (
        "MAX2",
        "<DEFINE MAX2 (X Y) #DECL ((VALUE) FIX (X Y) FIX) <COND (<G? .X .Y> .X) (ELSE .Y)>>",
        "<MAX2 3 9>",
        "9",
    ),
    (
        "CNTDN",
        "<DEFINE CNTDN (N) #DECL ((VALUE) FIX (N) FIX) "
        "<REPEAT ((I .N) (C 0)) <COND (<L? .I 1> <RETURN .C>)> "
        "<SET C <+ .C .I>> <SET I <- .I 1>>>>",
        "<CNTDN 4>",
        "10",
    ),
    (
        "FACT",
        "<DEFINE FACT (N) #DECL ((VALUE) FIX (N) FIX) "
        "<COND (<L? .N 2> 1) (ELSE <* .N <FACT <- .N 1>>>)>>",
        "<FACT 5>",
        "120",
    ),
    (
        "STRLEN",
        "<DEFINE STRLEN (S) #DECL ((VALUE) FIX (S) STRING) <LENGTH .S>>",
        '<STRLEN "hello">',
        "5",
    ),
    (
        "FIRST",
        "<DEFINE FIRST (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) <1 .L>>",
        "<FIRST '(9 8)>",
        "9",
    ),
    (
        "LSTSUM",
        "<DEFINE LSTSUM (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) "
        "<REPEAT ((P .L) (S 0)) <COND (<EMPTY? .P> <RETURN .S>)> "
        "<SET S <+ .S <1 .P>>> <SET P <REST .P>>>>",
        "<LSTSUM '(1 2 3 4)>",
        "10",
    ),
    (
        "VSUM",
        "<DEFINE VSUM (V) #DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>) "
        "<REPEAT ((I 1) (S 0) (N <LENGTH .V>)) "
        "<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> "
        "<SET I <+ .I 1>>>>",
        "<VSUM [1 2 3]>",
        "6",
    ),
    (
        "KIND",
        "<DEFINE KIND (X) #DECL ((VALUE) STRING) "
        '<COND (<TYPE? .X FIX> "fix") (<TYPE? .X STRING> "str") '
        '(ELSE "other")>>',
        '<KIND "q">',
        '"str"',
    ),
    (
        "JOIN",
        "<DEFINE JOIN (A B) #DECL ((VALUE) STRING (A B) STRING) <STRING .A .B>>",
        '<JOIN "ab" "cd">',
        '"abcd"',
    ),
    (
        "DBL",
        "<DEFINE DBL (L) #DECL ((VALUE) LIST (L) <LIST [REST FIX]>) "
        "<MAPF ,LIST <FUNCTION (X) #DECL ((X) FIX) <* 2 .X>> .L>>",
        "<DBL '(1 2 3)>",
        "(2 4 6)",
    ),
)


def run_compiled(ip, name, call, want, verbose=True):
    """Call what the era compiler produced.  Compiling to an RSUBR is only half
    the claim -- the other half is that pymdl's emulator runs the PDP-10 code it
    emitted and gets the right answer."""
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        got = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
    except Exception as exc:
        got = "%s: %s" % (type(exc).__name__, str(exc)[:60])
    finally:
        signal.alarm(0)
    if verbose:
        print("  %-7s %-30s -> %-24s %s" % ("", call, got, "OK" if got == want else "want " + want))
    return got == want


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="/tmp/pymdl-era-compiler")
    ap.add_argument("--stage-only", action="store_true")
    args = ap.parse_args()
    if not os.path.isdir(MUDDLE) or not os.path.isfile(LOADFILE):
        print("era compiler sources not present (%s); nothing to do" % MUDDLE)
        return 0
    staged, missing = stage(args.root)
    _check_its_resolved()
    # EC_RAW's machinery is stage_fbins, and this driver never called it -- so
    # EC_RAW=1 read the environment variable nowhere (it is read only INSIDE
    # stage_fbins) and produced output byte-identical to the default once GC
    # counts are normalised.  The gate advertised four configurations and ran
    # two.  pymac/compile.py had it right all along: stage, then stage_fbins
    # unless we are building from source.
    wrapped = 0
    if os.environ.get("EC_RAW") and not os.environ.get("EC_SOURCE"):
        wrapped = stage_fbins(args.root)
    print(
        "staged     : %d/%d modules into %s%s"
        % (staged, len(BUILD), args.root, "" if not wrapped else "  (+%d fbins wrapped)" % wrapped)
    )
    if missing:
        print("   no source: %s" % " ".join(missing))
    if args.stage_only:
        return 0
    ip, ev = load(args.root)
    mis = mishomed(ip, args.root)
    print(
        "entries    : %d mis-homed%s"
        % (
            len(mis),
            ""
            if not mis
            else "  "
            + " ".join("%s!-I%s" % (n, pk) for pk, n in mis[:6])
            + (" ..." if len(mis) > 6 else ""),
        )
    )
    # Forms the RESILIENT loader skipped.  It is resilient on purpose -- an
    # assembler header or an FLOAD of absent machinery should not stop a load
    # -- but a skip is a loss, and these were visible only under
    # PYMDL_LOAD_DEBUG, which nothing sets.  That is how comcod's <ENTRY ...>
    # ALREADY-USED-ELSEWHERE stayed hidden for a round while this driver
    # printed a clean load.  Counted here, and named, so a NEW one shows.
    skips = ip.__dict__.get("_load_skips", [])
    print("load-skips : %d" % len(skips))
    for fn, at, head, msg in skips:
        print("   %-12s @%-6d <%s ...> %s" % (fn, at, head, msg[:70]))
    for q in ("ALLACS", "LVARTBL", "ANALYZERS", "GENERATORS"):
        print("  %-11s %s" % (q, assigned(ip, q)))
    for name, src, call, want in SAMPLES:
        _, value = compile_function(ip, ev, name, src)
        if getattr(value, "type_name", None) == "RSUBR":
            run_compiled(ip, name, call, want)
    return 0


if __name__ == "__main__":
    sys.exit(main())
