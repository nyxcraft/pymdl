"""The in-process PDP-10: machine-code RSUBRs execute from MDL
(docs/IDEA-inprocess-pdp10-rsubrs.md; ch7/ch19)."""
import io
import os

import pytest

import pymdl
from pymdl import types as T
from pymdl.printer import unparse

_CORPUS_7005458 = os.path.expanduser("~/mdl-1971-1987/mdl/7005458")


def test_hand_built_code_executes():
    # corpus-free: a hand-assembled RSUBR under the MDL calling convention
    # (argument block via AB, type word in A / value in B, return via the
    # FINIS service at the release symbol table's own address).
    from pymdl.pdp10 import execute_rsubr, _symbol_addresses, TFIX
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    finis = _symbol_addresses(ip)["FINIS"]
    code_words = [
        0o200100000001 | (0o11 << 18),      # MOVE B,1(AB)  ; arg value word
        0o271100000001,                     # ADDI B,1
        0o205040000000 | TFIX,              # MOVSI A,TFIX  ; type word
        0o254000000000 | finis,             # JRST FINIS
    ]
    code = T.Uvector([T.Fix(w) for w in code_words]).chtype("CODE")
    rsubr = T.Vector([code, T.Atom("ADD1"), T.False_()]).chtype("RSUBR")
    r = execute_rsubr(ip, rsubr, [T.Fix(41)])
    assert r.type_name == "FIX" and r.value == 42


@pytest.mark.skipif(not os.path.isdir(_CORPUS_7005458),
                    reason="1981 MIT corpus not present")
def test_assembled_hasher_executes_and_matches_builtin(tmp_path):
    # The loop closed: FILE-ASSEMBLE (the real assembler, interpreted)
    # produces machine code from muddle/hasher.ujil05, and APPLYing the
    # RSUBR runs that code on the in-process PDP-10 -- string marshalled to
    # [TCHSTR,,count][byte pointer] words, FINIS/MPOPJ trapped at the
    # release symbol addresses -- and the result equals the engine's own
    # IHASHER (reimplemented independently from the same source) on every
    # input.
    import shutil
    from pymdl.mudbug import load_tool
    for d in ("muddle", "mudsav"):
        (tmp_path / d).mkdir()
    shutil.copy(os.path.join(_CORPUS_7005458, "muddle", "hasher.ujil05"),
                tmp_path / "muddle" / "hasher.ujil05")
    shutil.copy(os.path.join(_CORPUS_7005458, "mudsav", "squoze.tab55"),
                tmp_path / "mudsav" / "squoze.tab55")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "CODING")
    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)
    unparse(ev('<USE "CODING">'))
    unparse(ev('<SET MESSAGE-CHANNEL <>>'))
    ev('<FILE-ASSEMBLE "MUDDLE;HASHER UJIL05" "MUDDLE;HASHER NBIN" T>')
    assert unparse(ev('<TYPE ,HASHER>')) == "RSUBR"
    for s in ("", "A", "FOO", "HELLO", "OBLIST", "ZORK-BLAST-12345",
              "SUPERCALIFRAGILISTIC-EXPIALIDOCIOUS", "X" * 100):
        got = unparse(ev('<CHTYPE <HASHER "%s"> FIX>' % s))
        want = unparse(ev('<CHTYPE <IHASHER "%s"> FIX>' % s))
        assert got == want, "hash of %r: emulated %s != builtin %s" % (s, got, want)
    # the era return convention: TYPE WORD in A
    assert unparse(ev('<TYPE <HASHER "FOO">>')) == "WORD"


_LIBRM4 = os.path.expanduser("~/mdl-1971-1987/mdl/9006255")


@pytest.mark.skipif(not os.path.isdir(_LIBRM4),
                    reason="librm4 corpus not present")
def test_era_compiled_rsubr_executes():
    # The MDL compiler's OWN output runs: librm4/s-to-6.nbin (compiled for
    # MUDDLE 55 -- its fixup vector's version word -- so its FINIS/MPOPJ
    # addresses are exactly our symbol table's).  GROUP-LOAD the NBIN and
    # APPLY: the ASCII->sixbit conversion (ILDB/IDPB through byte pointers
    # held in ACCUMULATORS, lowercase folding, the clamp to 6) executes on
    # the in-process PDP-10 and matches the sixbit encoding bit for bit.
    from pymdl.mudbug import load_tool
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4
    load_tool(ip, "GRLOAD")
    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)
    unparse(ev('<USE "GRLOAD">'))
    unparse(ev('<SET KEEP-FIXUPS T>'))
    unparse(ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6!- >'))
    def sixbit(s):
        w = 0
        for k, c in enumerate(s.upper()[:6].ljust(6)):
            w |= ((ord(c) - 0o40) & 0o77) << (30 - 6 * k)
        return w - (1 << 36) if w & (1 << 35) else w
    for s in ("ABC", "FOO", "MUDDLE", "A", "", "ZORK12", "hello"):
        got = unparse(ev('<S-TO-6!-  "%s">' % s))
        assert got == str(sixbit(s)), \
            "S-TO-6 of %r: %s != %s" % (s, got, sixbit(s))
