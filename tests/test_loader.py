"""pymdl.load_source — resilient, assembler-aware source loading.

The engine handles <TITLE>..<END> assembly blocks and resilient skipping so host
loaders don't carry an opcode table or a bracket state machine of their own.
"""
import pymdl
from pymdl import load_source, new_interpreter, unparse, evaluate_str
from eradata import ZSYSTEM


def _ev(i, s):
    return unparse(evaluate_str(s, i))


def test_skips_title_end_block_without_opcode_table():
    # the <TITLE>..<END> brackets delimit the assembly; no mnemonic table needed.
    i = new_interpreter()
    src = """
<DEFINE A () 1>
<TITLE DSOPEN>
<HLRZ C* AB>
<GTJFN>
<END>
<DEFINE B () 2>
"""
    r = load_source(i, src)
    assert r.routines == ["DSOPEN"]      # routine name surfaced
    assert r.asm == 4                    # TITLE + 2 opcodes + END
    assert _ev(i, "<A>") == "1" and _ev(i, "<B>") == "2"   # both sides loaded


def test_multiple_titles_one_end():
    # an assembly block may hold several <TITLE>s before a single closing <END>
    # (as zac.mud does); every routine name must still be recorded.
    i = new_interpreter()
    src = """
<TITLE DSOPEN>
<HLRZ A B>
<TITLE DSCLOSE>
<CLOSF>
<TITLE DSPRINT>
<SOUT>
<END>
<DEFINE OK () 9>
"""
    r = load_source(i, src)
    assert r.routines == ["DSOPEN", "DSCLOSE", "DSPRINT"]
    assert _ev(i, "<OK>") == "9"


def test_stray_assembly_form_is_skipped_resiliently():
    # an assembly form OUTSIDE a block just fails to evaluate and is skipped,
    # so the loader keeps going -- again without any opcode table.
    i = new_interpreter()
    src = "<DEFINE A () 1>\n<HLRZ STRAY GARBAGE>\n<DEFINE B () 2>"
    r = load_source(i, src)
    assert r.ok == 2 and r.total == 3            # the stray form counted, skipped
    assert _ev(i, "<A>") == "1" and _ev(i, "<B>") == "2"


def test_binds_redefine_during_load():
    # a system load re-DEFINEs freely (5.4): the loader binds .REDEFINE, and the
    # binding is gone afterward (interactive DEFINE stays guarded).
    i = new_interpreter()
    r = load_source(i, "<DEFINE A () 1>\n<DEFINE A () 2>")
    assert r.ok == 2 and _ev(i, "<A>") == "2"    # redefine took effect
    from pymdl.env import MDLError
    import pytest
    with pytest.raises(MDLError):                # guard restored after the load
        evaluate_str("<DEFINE A () 3>", i)
    # redefine=False keeps the guard active during the load itself
    j = new_interpreter()
    rj = load_source(j, "<DEFINE C () 1>\n<DEFINE C () 2>", redefine=False)
    assert rj.ok == 1 and _ev(j, "<C>") == "1"   # second DEFINE skipped (errored)


def test_skip_heads_drops_without_counting():
    # host policy: skip named heads (e.g. PACKAGE/USE) silently, uncounted.
    i = new_interpreter()
    src = "<PACKAGE \"X\">\n<DEFINE A () 1>\n<ENDPACKAGE>"
    r = load_source(i, src, skip_heads=frozenset(["PACKAGE", "ENDPACKAGE"]))
    assert r.total == 1 and r.ok == 1            # only the DEFINE counted
    assert _ev(i, "<A>") == "1"


def test_fload_evaluates_read_eval_at_read_time():
    # fload=True evaluates % (read-eval) at read time, so a later %,FOO sees an
    # earlier form's effect; fload=False defers it.
    i = new_interpreter()
    src = "<SETG FOO 7>\n%,FOO"
    r = load_source(i, src, fload=True)
    assert unparse(r.last) == "7"                # %,FOO spliced 7 at read time


def test_loads_real_zac_assembly_file():
    # the actual ZAC disk-stream module: 4 hand-assembled routines, one <END>.
    import os
    zac = os.path.join(ZSYSTEM, "mdl", "zac.mud.18")
    if not os.path.isfile(zac):
        import pytest
        pytest.skip("zsystem zac.mud not present")
    i = new_interpreter()
    r = load_source(i, open(zac, encoding="latin-1").read())
    assert r.routines == ["DSOPEN", "DSCLOSE", "DSPRINT", "DSREAD"]
