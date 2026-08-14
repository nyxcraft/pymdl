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
    assert ev("<FR&>") == '"FUNCT---ARGS"'
    assert "#FRAME LISTEN" in buf.getvalue()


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
    assert ev("<TYPE ,READST!-IDFL>") == "RSUBR"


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
        assert ev("<TYPE ,%s!-DEBUGR>" % entry) == "RSUBR"
