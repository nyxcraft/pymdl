"""ch7.2 -- debugging binary code: the RDB package over the mini-DDT.

The era rdb.mud (vendored, 7005458/mudbug rdb.ur&t39) is pure MDL over
three OS boundaries pymdl serves natively: VALRET of DDT command strings
(the mini-DDT parses exactly the shapes rdb emits), SYM-TO-DDT symbol
insertion (builtin), and FREEZE/ADR over the persistent Machine's stable
code bases.  These tests drive the documented surface end to end on a
toy RSUBR assembled by the authentic era assembler with a symbol table.
"""
import io
import os

import pytest

import pymdl
from pymdl import types as T
from pymdl.printer import unparse
from pymdl.mudbug import load_tool

_TOY = """<TITLE TOY>
<DECLARE ("VALUE" FIX)>
START
<MOVSI A* <TYPE-CODE FIX>>
<MOVEI B* 42>
LAST
<JRST FINIS>
<END>
"""


def _session(tmp_path):
    (tmp_path / "toy.mud").write_text(_TOY)
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "CODING")
    load_tool(ip, "RDB")
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "CODING">')
    ev('<USE "RDB">')
    # §7.1: ASSEMBLE from a CHANNEL, symbols argument true (MAKE-SYM-TABLE)
    ev('<ASSEMBLE <OPEN "READ" "toy.mud"> .OBLIST ,OUTCHAN <> T>')
    return ip, ev


def _script(ip, text):
    ch = T.Vector([T.Fix(0) for _ in range(20)]).chtype("CHANNEL")
    ch._filedata = text
    ch._filepos = 0
    ip.set_lval("INCHAN", ch)


def test_rbreak_stops_at_first_instruction(tmp_path):
    ip, ev = _session(tmp_path)
    assert ev("<TOY>") == "42"                      # sanity: runs unbroken
    assert ev("<RBREAK TOY>") == '"BROKEN"'
    d = ip._ddt
    assert len(d.breaks) == 1
    pos = next(iter(d.breaks))
    # RFREEZE passed the symbols up: the RSUBR name and both locals
    assert d.syms["TOY"] == pos
    assert d.syms["START"] == pos                   # label on the first word
    assert d.syms["LAST"] == pos + 2
    # the stop: examine the break address, single-step, proceed
    _script(ip, "%o/\n\x0e\n$P\n" % pos)
    ip.out = buf = io.StringIO()
    assert ev("<TOY>") == "42"                      # $P: the call completes
    out = buf.getvalue()
    assert "$B  TOY>>" in out                       # symbolic stop at the break
    assert "TOY/   205040000001" in out             # examine: MOVSI A,TFIX
    assert "TOY+1/   201100000052" in out           # ^N stepped to MOVEI B,42


def test_runbreak_clears_the_breakpoint(tmp_path):
    ip, ev = _session(tmp_path)
    assert ev("<RBREAK TOY>") == '"BROKEN"'
    assert ip._ddt.breaks
    assert ev("<RUNBREAK TOY>") == '"UNBROKEN"'
    assert not ip._ddt.breaks
    assert ev("<TOY>") == "42"                      # runs straight through


def test_rfreeze_and_adr(tmp_path):
    ip, ev = _session(tmp_path)
    assert ev("<RFREEZE TOY>") == '"FROZEN"'
    assert ev("<RFREEZE TOY>") == '"FROZEN"'        # already frozen: same answer
    pos = ip._ddt.syms["TOY"]
    # ADR of the (frozen) code answers the address the symbols were passed at
    assert ev("<ADR <1 ,TOY>>") == str(pos)
    # freezing alone sets no breakpoint
    assert not ip._ddt.breaks
    assert ev("<TOY>") == "42"


def test_ddt_deposit_patches_the_live_code(tmp_path):
    # the reason RDB exists: change the running machine code at a stop.
    # Step past the break, deposit MOVEI B,43(oct 53) over MOVEI B,42(oct 52),
    # proceed -- the call returns the patched value.
    ip, ev = _session(tmp_path)
    ev("<RBREAK TOY>")
    pos = next(iter(ip._ddt.breaks))
    _script(ip, "%o/ 201100000053\n$P\n" % (pos + 1))
    ip.out = io.StringIO()
    assert ev("<TOY>") == "43"


def test_valret_without_a_superior_stays_false():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    assert unparse(pymdl.evaluate_str('<VALRET "FOO">', ip)) == "#FALSE ()"


def test_ddt_knows_the_interpreter_local_labels():
    # the labels the era's in-core DDT knew (mdl/mudsav/ddt.syms55 -- MIT's
    # own dumped image, the SAME link squoze.tab55 describes): exported
    # globals AND module locals.  APLDIS -- an eval.mcr internal, invisible
    # to squoze.tab55 -- renders; and 742630, the address the prcod.nbin
    # bitrot diagnosis could only call STACKF+57, has its true local name:
    # APTYPE, the apply-dispatch table itself.
    from pymdl.ddt import ensure_ddt
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    d = ensure_ddt(ip)
    assert d.syms["FINIS"] == 0o703120              # agrees with the assembler
    assert d.syms["STACKF"] == 0o742551
    assert d.render(0o742577) == "APLDIS"           # a LOCAL label
    assert d.render(0o742630) == "APTYPE"           # the famous dispatch table
