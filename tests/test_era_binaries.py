"""ch19 -- era binaries run: the vendored helper NBINs and the compiled tools.

The 2026-08-14 census (docs/IDEA-ch19-close.md) found the substitution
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

_CORPUS = os.path.expanduser("~/mdl-1971-1987/mdl/7005458")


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
_HELPER_ROOTS = [os.path.expanduser("~/mdl-1971-1987/mdl/" + t)
                 for t in ("9006255", "9006260", "7005401")]


@pytest.mark.skipif(not all(os.path.isdir(d) for d in _HELPER_ROOTS),
                    reason="era archive not present")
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


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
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


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
def test_compiled_edit_loads():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<FLOAD "MUDBUG;EDIT NBIN">')
    assert ev("<APPLICABLE? ,EDIT>") == "T"


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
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


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
def test_caltop_stops_mdl_level_not_machine_level():
    # CCHUTY bridged: caltop's residual failure is ordinary MDL load
    # logic (an out-of-range structure op in its environment), NOT an
    # unimplemented instruction/service
    from pymdl.env import MDLError
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = os.path.expanduser("~/mdl-1971-1987/mdl/9006255")
    with pytest.raises(MDLError) as ei:
        pymdl.evaluate_str('<FLOAD "LIBRM1;CALTOP FBIN">', ip)
    assert "not implemented" not in str(ei.value)
    assert "no OS bridge" not in str(ei.value)


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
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


_ARCHIVE = os.path.expanduser("~/mdl-1971-1987/mdl")

# Vendored era MDL -> the tape file it must still BE.  Not a provenance note:
# a test, because three of these were quietly edited to work around something
# missing on OUR side, and an edited corpus file hides which is which.  What is
# missing is ours to supply -- a peer binding (mudbug's REOPEN), a documented
# erratum (mudbug._ERRATA), or an honest gap.md entry (MAT's /X).
_VENDORED = {
    "mdl/mudbug/mend.mud":   "7005458/mudbug/mend.ujmb22",
    "mdl/mudbug/pprint.mud": "7005458/mudbug/pprint.36",
    "mdl/mdllib/now.mud":    "9006255/mprog/now.ujfh09",
    "mdl/mat.mud":           "5609/mdllib/mat.mud.1",
    "mdl/compil/connect-dir.mud": "9000679/compil/connect-dir.mud.2",
    "mdl/compil/assem.mud":  "2100099/mdl/int/assem.all.7",
    "mdl/compil/primhk.mud": "7005401/compil/primhk.1",
    # subrfy.mud is deliberately absent: no file in the archive matches it,
    # even whitespace-normalised, so there is nothing to pin it to.  Its own
    # erratum (mudbug._ERRATA) fails loudly if the text drifts under it, which
    # is the check that matters here.
}


@pytest.mark.skipif(not os.path.isdir(_ARCHIVE), reason="era archive not present")
def test_vendored_era_sources_are_still_the_tape():
    from pymdl import its36
    import pymdl as _p
    pkg = os.path.dirname(os.path.abspath(_p.__file__))
    bad = []
    for rel, tape in _VENDORED.items():
        ours = open(os.path.join(pkg, rel), encoding="latin-1").read()
        raw = open(os.path.join(_ARCHIVE, tape), "rb").read()
        theirs = raw.decode("latin-1")
        if raw[:200] and max(raw[:200]) >= 0xf0:        # itstar-evacuated
            theirs = "".join(its36.ascii_word(w) for w in its36.decode(raw))
        # our copies may carry a provenance banner ahead of the era text, and
        # line endings differ; nothing else may
        o, t = ours.replace("\r", ""), theirs.replace("\r", "")
        if t not in o:
            bad.append("%s is no longer %s" % (rel, tape))
    assert not bad, bad


@pytest.mark.skipif(not os.path.isdir(_ARCHIVE), reason="era archive not present")
def test_mdl_manifest_is_current():
    """Every vendored MDL file's provenance is DERIVED, not asserted, and the
    manifest says so for all of them -- tools/mdl_manifest.py content-matches
    the tree against the archive.  Checked here so a file cannot be imported,
    or quietly edited, without its row moving with it."""
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONPATH=os.path.join(root, "src"))
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "mdl_manifest.py"),
                        "--check"], cwd=root, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
