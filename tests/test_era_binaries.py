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
    ip._file_root = str(tmp_path)         # an EMPTY root: the vendored
    return ip, lambda s: unparse(pymdl.evaluate_str(s, ip))   # nbins serve


def test_vendored_era_helpers_run(tmp_path):
    # the deshimmed helpers, loaded from mdl/nbin/ and executed for real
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


@pytest.mark.xfail(reason="the compiled frame printer indents one tab too "
                          "far: <FR&> prints '0  LISTEN^I^I[]' where the "
                          "55 prints one tab (cat -A on the live image). "
                          "Appears only with PP loaded, which the boot "
                          "does since 2026-08-17; the same printer run "
                          "INTERPRETED prints one tab. Mechanism NOT "
                          "identified -- pymdl's channel side is sound "
                          "(one console object, column traces "
                          "0/1/3/9/16/24/26, and every CHANNEL the "
                          "compiled code unmarshals is that object). "
                          "docs/mdl-environment/gap.md", strict=True)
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
    assert "0  LISTEN\t[]" in buf.getvalue()
    # at an error level: the live chain, exactly the 55's
    ip.interactive_errors = True
    ip.out = buf = io.StringIO()
    ip.input_lines = ["<FR&>", "<ERRET 7>"]
    ev("<DEFINE G (X) <* 3 <+ .X 1>>>")
    assert ev("<G a>") == "21"                  # the + returns 7, * 3
    rows = [l for l in buf.getvalue().splitlines() if l[:1].isdigit()]
    assert rows == [
        "0  ERROR\t[ARG-WRONG-TYPE!-ERRORS +]",
        "1  +\t[a 1]",
        "2  EVAL\t[<+ .X 1>]",
        "3  EVAL\t[<* 3 <+ .X 1>>]",
        "4  EVAL\t[<G a>]",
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
