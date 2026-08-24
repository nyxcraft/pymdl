"""ch19 -- era binaries run: the vendored helper NBINs and the compiled tools.

The 2026-08-14 census found the substitution
shims largely vestigial: the era helper binaries load and run on the
in-process PDP-10.  These tests pin that -- the vendored mdl/nbin/ files
serve through the CLR;/BTB;/MUDDLE; filespec fallback, and a real
compiled tool (MUDBUG;FR& NBIN, the 1975 frame printer) runs end to end
over the bridged FRAME/ARGS/FUNCT/FLATSIZE internals.
"""
import io
import os

import pytest

import pymdl
from pymdl.printer import unparse
from eradata import ARCHIVE

_CORPUS = os.path.join(ARCHIVE, "7005458")


def _session(tmp_path):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)         # an EMPTY root: PYMDL_PDP10_DATA
    return ip, lambda s: unparse(pymdl.evaluate_str(s, ip))   # supplies them


# The helpers are spread over several tapes -- MUDDLE; on 9006255, CLR; on
# 9006260 and 7005401 -- so this needs a root that carries them all.  They used
# to be vendored into the package, which made the test unconditional; era
# material is no longer copied into the tree at all (a Python MDL ships Python
# and MDL), so the test asks an archive for them and skips when there is none.
_HELPER_ROOTS = [os.path.join(ARCHIVE, t)
                 for t in ("9006255", "9006260", "7005401")]


def test_era_helpers_run_from_an_archive(tmp_path, monkeypatch):
    # the deshimmed helpers, loaded from an era archive and executed for real
    monkeypatch.setenv("PYMDL_PDP10_DATA", os.pathsep.join(_HELPER_ROOTS))
    ip, ev = _session(tmp_path)
    ev('<FLOAD "MUDDLE;ROTATE NBIN">')
    assert ev("<ROTATE 1>") == "#WORD *000000000002*"
    ev('<FLOAD "MUDDLE;RAND NBIN">')
    assert ev("<TYPE <RAND 10>>") in ("FIX", "WORD")
    ev('<FLOAD "MUDDLE;HASHER NBIN">')
    assert ev('<TYPE <HASHER "FOO" 7>>') == "WORD"
    ev('<FLOAD "MUDDLE;PUREQ NBIN">')
    assert ev('<PUREQ "ABC">') in ("T", "#FALSE ()")
    ev('<FLOAD "CLR;BYTER NBIN">')
    assert ev("<APPLICABLE? ,BYTER>") == "T"


@pytest.mark.no_pycompile
# the era frame printer renders the frame CHAIN; compiling the functions under
# it changes the chain it renders, not whether it runs.
def test_compiled_frame_printer_runs():
    # MUDBUG;FR& NBIN -- compiled MDL walking the frame chain and printing
    # through the channel machinery, over the CFRAME/CARGS/CFUNCT/CIFLTZ
    # services the witness itself named (via ddt.syms55) as they were hit
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<FLOAD "MUDBUG;FR& NBIN">')
    assert ev("<APPLICABLE? ,FR&>") == "T"
    ip.out = buf = io.StringIO()
    # at the REP: one row (LISTEN []), then FRTYPE meets TOPLEVEL and
    # returns that atom (frmsp.mud) -- the walk ends at the bottom frame
    assert ev("<FR&>") == "TOPLEVEL"
    # ONE tab, as the 55 prints it ("0  LISTEN^I[]", cat -A on the live
    # image).  pymdl printed two until round 35: a CHANNEL was marshalled as
    # an OPAQUE HANDLE, so this binary's <MOVE AC2, 33(AC1)> / <CAIL AC2, 15>
    # read heap garbage where slot 14 (the column) belongs, and even once
    # rendered the slots went stale between outermost-entry refreshes.
    assert "0  LISTEN\t[]" in buf.getvalue()
    assert "0  LISTEN\t\t[]" not in buf.getvalue()
    # at an error level: the live chain, exactly the 55's
    ip.interactive_errors = True
    ip.out = buf = io.StringIO()
    ip.input_lines = ["<FR&>", "<ERRET 7>"]
    ev("<DEFINE G (X) <* 3 <+ .X 1>>>")
    assert ev("<G a>") == "21"                  # the + returns 7, * 3
    rows = [l for l in buf.getvalue().splitlines() if l[:1].isdigit()]
    # TWO tabs where the name is short enough that the first lands ON column
    # 8, one where it does not -- the binary's own <CAIL AC2, 15> rule.  The
    # 55 prints exactly this (cat -A on the live image, 2026-08-17):
    #   0  ERROR^I[...]   1  +^I^I[A 1]   2  EVAL^I^I[...]   5  LISTEN^I[]
    # This list said one tab everywhere, which was pymdl's own INDENT-TO
    # stand-in before PP was loaded at boot.  (`a` not `A`: the apsim
    # terminal upcases its input, pymdl's listener does not.)
    assert rows == [
        "0  ERROR\t[ARG-WRONG-TYPE!-ERRORS +]",
        "1  +\t\t[a 1]",
        "2  EVAL\t\t[<+ .X 1>]",
        "3  EVAL\t\t[<* 3 <+ .X 1>>]",
        "4  EVAL\t\t[<G a>]",
        "5  LISTEN\t[]",
    ]


def test_compiled_edit_loads():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<FLOAD "MUDBUG;EDIT NBIN">')
    assert ev("<APPLICABLE? ,EDIT>") == "T"


def test_dfl_nbin_loads_its_cruft():
    # dfl.cruft is ordinary NBIN-mechanism binary behind a .cruft name:
    # the content sniff (0o36x word-marker lead byte) decodes it, and the
    # nested FLOAD serves the ERA compiled READST
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    assert ev('<FLOAD "MUDBUG;DFL NBIN">') == '"DONE"'
    assert ev("<TYPE ,READST!-IDFL!-DFL!-PACKAGE>") == "RSUBR"


def test_sweep_named_services_registered():
    # the 2026-08-14 corpus sweep (749 unique binaries; the report) named
    # three services, bridged same day: MAKENV/CIRMV (MUDDLE;DOCTOR NBIN,
    # which now loads through its code and comes up live) and CCHUTY
    # (LIBRM1;CALTOP FBIN, now past the machine level)
    import pymdl.pdp10 as P
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    m = P._machine_for(ip)
    for name in ("MAKENV", "CIRMV", "CCHUTY"):
        addr = m._syms[name]
        assert addr in m.services, name


def test_caltop_stops_mdl_level_not_machine_level():
    # CCHUTY bridged: caltop's residual failure is ordinary MDL load
    # logic (an out-of-range structure op in its environment), NOT an
    # unimplemented instruction/service
    from pymdl.env import MDLError
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = os.path.join(ARCHIVE, "9006255")
    with pytest.raises(MDLError) as ei:
        pymdl.evaluate_str('<FLOAD "LIBRM1;CALTOP FBIN">', ip)
    assert "not implemented" not in str(ei.value)
    assert "no OS bridge" not in str(ei.value)


def test_compiled_debugr_loads():
    # the "hollow load" theory is dead: the entries live on the DEBUGR
    # oblist and all three are real RSUBRs
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    assert ev('<FLOAD "MUDBUG;DEBUGR NBIN">') == '"DONE"'
    for entry in ("DEBUG", "HELP", "REPAIR"):
        assert ev("<TYPE ,%s!-DEBUGR!-PACKAGE>" % entry) == "RSUBR"


# THE REAL ARCHIVE, deliberately -- not the vendored tests/data/era copy.
# The two tests below compare what we ship against what the tape says, so
# pointing them at our own copy would leave them comparing a file with
# itself: green, and worth nothing.  They skip when there is no archive.
# The manifests are the pin.  src/pymdl/mdl/MANIFEST.tsv and
# tests/data/era/MANIFEST.tsv each record a sha1 per file, written when the
# file was taken from the tape and content-matched against it.  That
# comparison has HAPPENED; what these tests defend is the copy afterwards --
# a file quietly edited in the tree, or a row that stopped describing it.
#
# There used to be three tests here that re-read ~/mdl-1971-1987 to compare
# every vendored file against its original.  They needed an archive on the
# machine, which is the dependency this tree just finished shedding, and they
# were checking something the manifest already records.
#
# tools/vendor_era_data.py --verify and tools/mdl_manifest.py --check still
# do the full tape comparison for anyone holding an archive.  They are tools
# now, run when a new artifact is vendored, not gates on every test run.
# (root, manifest, directories that hold BUILD OUTPUT rather than vendored
# material).  mdl/mdllib is the library the setup step builds -- gitignored,
# every file in it a copy of a source that lives elsewhere -- so it has no
# provenance to record and tools/mdl_manifest.py skips it for the same reason.
_MANIFESTS = [("src/pymdl/mdl", "MANIFEST.tsv", ("mdllib",)),
              ("tests/data/era", "MANIFEST.tsv", ())]


def _rows(root, name):
    """(relpath, sha) for every row of a manifest, skipping comments."""
    path = os.path.join(root, name)
    out = []
    header = None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if header is None:
            header = cells
            continue
        row = dict(zip(header, cells))
        out.append((row["file"], row["sha1-12"]))
    return out


@pytest.mark.parametrize("rel,name,built", _MANIFESTS)
def test_manifest_describes_every_file_and_every_file_matches(
        rel, name, built):
    """No file drifts from its row, and no file is missing a row.

    Both directions matter.  A changed file with a stale sha is a quiet edit
    to era material; a file with NO row is era material that arrived without
    provenance, which is how a tree stops being able to say where it came
    from.
    """
    import hashlib
    root = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), rel)
    rows = _rows(root, name)
    assert rows, "%s/%s is empty" % (rel, name)
    listed = {}
    bad = []
    for f, sha in rows:
        full = os.path.join(root, f)
        if not os.path.isfile(full):
            bad.append("%s: in the manifest, not in the tree" % f)
            continue
        listed[os.path.normpath(full)] = True
        got = hashlib.sha1(open(full, "rb").read()).hexdigest()[:len(sha)]
        if got != sha:
            bad.append("%s: sha %s, manifest says %s" % (f, got, sha))
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in built]
        for fn in files:
            if fn == name or fn.endswith(".pyc"):
                continue
            full = os.path.normpath(os.path.join(dirpath, fn))
            if full not in listed:
                bad.append("%s: in the tree, no manifest row"
                           % os.path.relpath(full, root))
    assert not bad, "\n".join(sorted(bad))
