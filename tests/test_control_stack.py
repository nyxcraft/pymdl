"""The ch16 control stack, as the MDL 55 image has it (witnessed 2026-08-15,
docs/reports/2026-08-15-fresh-gap-analysis.md): a FRAME per pending EVAL of
a structured object, per SUBR/FSUBR application and per ERROR/LISTEN level;
no frame of its own for a FUNCTION application; internally-detected errors
enter a level-2 LISTEN with the stack live, and ERRET's value becomes the
erring call's value."""
import io

import pytest

from pymdl import new_interpreter, unparse
from pymdl.env import MDLError
from pymdl.eval import evaluate
from pymdl.reader import Reader


def _ip():
    ip = new_interpreter()
    ip.interactive_errors = True
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(evaluate(ip, Reader(s, ip).read()))


WALK = ("<DEFINE WALK () <REPEAT ((F <FRAME>)) <PRINT <FUNCT .F>>"
        " <PRIN1 <ARGS .F>> <SET F <FRAME .F>>>>")


def _walk_rows(ip):
    """The FUNCT/ARGS rows WALK printed at the last error level."""
    text = ip.out.getvalue()
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith(("*ERROR*", "LISTENING")) \
                and " " in line and line.split(" ", 1)[1].startswith("#TUPLE"):
            rows.append(line.replace("#TUPLE ", ""))
    return rows


def test_frame_chain_at_an_internal_error_matches_the_55():
    # era: ERROR [ARG-WRONG-TYPE!-ERRORS +] / + [A 1] / EVAL [<+ .X 1>] /
    #      EVAL [<* 3 <+ .X 1>>] / EVAL [<G A>] / LISTEN [] / TOPLEVEL []
    #      then *ERROR* TOP-LEVEL-FRAME FRAME
    ip = _ip()
    ev(ip, WALK)
    ev(ip, "<DEFINE G (X) <* 3 <+ .X 1>>>")
    ip.input_lines = ["<WALK>", "<ERRET 1>", "<ERRET 4>"]
    with pytest.raises(MDLError):          # the walk's own bottom error, unattended
        ev(ip, "<G a>")
    rows = _walk_rows(ip)
    assert rows[:7] == [
        "ERROR [ARG-WRONG-TYPE!-ERRORS +]",
        "+ [a 1]",
        "EVAL [<+ .X 1>]",
        "EVAL [<* 3 <+ .X 1>>]",
        "EVAL [<G a>]",
        "LISTEN []",
        "TOPLEVEL []",
    ]
    assert "TOP-LEVEL-FRAME" in ip.out.getvalue()


def test_a_function_application_has_no_frame_of_its_own():
    # era: <F 1> with F = <ERROR FOO> -> ERROR [FOO] / EVAL [<ERROR FOO>] /
    #      EVAL [<F 1>] / LISTEN [] / TOPLEVEL []
    ip = _ip()
    ev(ip, WALK)
    ev(ip, "<DEFINE F (X) <ERROR FOO>>")
    ip.input_lines = ["<WALK>", "<ERRET 1>", "<ERRET 1>"]
    with pytest.raises(MDLError):
        ev(ip, "<F 1>")
    assert _walk_rows(ip)[:5] == [
        "ERROR [FOO]", "EVAL [<ERROR FOO>]", "EVAL [<F 1>]", "LISTEN []",
        "TOPLEVEL []"]


def test_fsubr_and_list_literal_frames():
    # era: + [1 A] / EVAL [<+ 1 A>] / COND [((<+ 1 A> 2))] / EVAL [<COND ...>]
    ip = _ip()
    ev(ip, WALK)
    ip.input_lines = ["<WALK>", "<ERRET 1>", "<ERRET 1>"]
    with pytest.raises(MDLError):
        ev(ip, "<COND (<+ 1 a> 2)>")
    assert _walk_rows(ip)[1:4] == [
        "+ [1 a]", "EVAL [<+ 1 a>]", "COND [((<+ 1 a> 2))]"]
    ip = _ip()
    ev(ip, WALK)
    ip.input_lines = ["<WALK>", "<ERRET 1>", "<ERRET 1>"]
    with pytest.raises(MDLError):
        ev(ip, "(1 <+ a 1>)")
    assert _walk_rows(ip)[1:4] == [
        "+ [a 1]", "EVAL [<+ a 1>]", "EVAL [(1 <+ a 1>)]"]


def test_manual_16_4_transcript():
    # <* 3 <+ a 1>>$ -> *ERROR* ARG-WRONG-TYPE + LISTENING-AT-LEVEL 2 PROCESS 1
    # <ARGS <FRAME <FRAME>>>$ -> [a 1]; <ERRET 5>$ -> 15
    ip = _ip()
    ip.input_lines = ["<FUNCT <FRAME>>", "<ARGS <FRAME <FRAME>>>",
                      "<FUNCT <FRAME <FRAME>>>", "<ERRET 5>"]
    assert ev(ip, "<* 3 <+ a 1>>") == "15"
    out = ip.out.getvalue()
    assert "\n*ERROR*\nARG-WRONG-TYPE\n+\nLISTENING-AT-LEVEL 2 PROCESS 1\n" in out
    assert "\nERROR\n" in out and "[a 1]" in out and "\n+\n" in out


def test_retry_reapplies_a_subr_frame_with_its_live_args():
    ip = _ip()
    ip.input_lines = ["<PUT <ARGS <FRAME <FRAME>>> 1 10>", "<RETRY <FRAME <FRAME>>>"]
    assert ev(ip, "<* 3 <+ a 1>>") == "33"


def test_retry_of_an_eval_frame_reevaluates_the_form():
    ip = _ip()
    ev(ip, "<SETG N 0>")
    ev(ip, "<DEFINE BUMP () <SETG N <+ ,N 1>> <COND (<L? ,N 3> <+ 1 a>) (T ,N)>>")
    # RETRY of EVAL [<BUMP>] -- six frames down: ERROR, +, EVAL [<+ 1 a>],
    # COND [(...)], EVAL [<COND ...>], EVAL [<BUMP>] -- re-runs BUMP until it
    # stops erring
    ip.input_lines = ["<RETRY <FRAME <FRAME <FRAME <FRAME <FRAME <FRAME>>>>>>>"] * 2
    assert ev(ip, "<BUMP>") == "3"


def test_listen_prints_its_arguments_and_the_banner_shape():
    ip = _ip()
    ip.input_lines = ["<ERRET 9>"]
    assert ev(ip, '<LISTEN "HELLO" FOO>') == "9"
    assert ip.out.getvalue().startswith('"HELLO"\nFOO\nLISTENING-AT-LEVEL 2 PROCESS 1\n')


def test_error_banner_one_argument_per_line_errors_atoms_bare():
    ip = _ip()
    ip.input_lines = ["<ERRET 1>"]
    ev(ip, '<ERROR ARG-WRONG-TYPE!-ERRORS FOO "bar" 3>')
    assert ip.out.getvalue().startswith(
        '\n*ERROR*\nARG-WRONG-TYPE\nFOO\n"bar"\n3\nLISTENING-AT-LEVEL 2 PROCESS 1\n')


def test_int_level_suffix_on_the_banner():
    ip = _ip()
    ip.input_lines = ["<ERRET 1>"]
    ev(ip, "<PROG () <INT-LEVEL 3> <LISTEN>>")
    assert "LISTENING-AT-LEVEL 2 PROCESS 1 INT-LEVEL 3\n" in ip.out.getvalue()


def test_frame_past_the_bottom_is_an_error():
    ip = new_interpreter()
    with pytest.raises(MDLError) as ei:
        ev(ip, "<FRAME <FRAME <FRAME>>>")
    assert ei.value.message == "TOP-LEVEL-FRAME"


def test_frame_args_funct_want_a_frame():
    ip = new_interpreter()
    for f in ("<FUNCT 1>", "<ARGS 1>", '<FRAME "x">'):
        with pytest.raises(MDLError) as ei:
            ev(ip, f)
        assert ei.value.message == "FIRST-ARG-WRONG-TYPE"


def test_erret_and_retry_refuse_a_dead_frame():
    ip = _ip()
    ip.input_lines = ["<SETG SAVED <FRAME <FRAME>>>", "<ERRET 1>"]
    ev(ip, "<+ 1 a>")
    with pytest.raises(MDLError) as ei:
        ev(ip, "<ERRET 5 ,SAVED>")
    assert ei.value.message == "FRAME-NO-LONGER-EXISTS"
    with pytest.raises(MDLError) as ei:
        ev(ip, "<RETRY ,SAVED>")
    assert ei.value.message == "FRAME-NO-LONGER-EXISTS"


def test_unbound_application_errs_at_the_eval_frame_with_value():
    # era: <PROG () <FOO 1>> -> UNBOUND-VARIABLE FOO VALUE; the frame below
    # ERROR is EVAL [<FOO 1>]
    ip = _ip()
    ip.input_lines = ["<ARGS <FRAME <FRAME>>>", "<FUNCT <FRAME <FRAME>>>",
                      "<ERRET 0>"]
    assert ev(ip, "<PROG () <FOO 1>>") == "0"
    out = ip.out.getvalue()
    assert "\n*ERROR*\nUNBOUND-VARIABLE\nFOO\nVALUE\n" in out
    assert "[<FOO 1>]\nEVAL\n" in out


def test_mapf_element_errors_take_erret_values_one_by_one():
    ip = _ip()
    ip.input_lines = ["<ERRET 3>", "<ERRET 4>"]
    assert ev(ip, "<MAPF ,LIST <FUNCTION (Y) <+ .Y a>> (1 2)>") == "(3 4)"


def test_unattended_internal_error_level_reraises_in_batch():
    # with levels on but no one answering (input exhausted), the error is
    # what a script gets -- not a silent FALSE into the erring call
    ip = _ip()
    with pytest.raises(MDLError):
        ev(ip, "<+ 1 a>")


def test_batch_mode_unchanged():
    ip = new_interpreter()
    with pytest.raises(MDLError):
        ev(ip, "<+ 1 a>")
    assert ev(ip, "<+ 1 2>") == "3"


def test_levels_rebind_read_table_to_its_gval_or_unassign_it():
    # 17.1: "ERROR and LISTEN rebind READ-TABLE to the GVAL ... else UNASSIGN
    # it" (main.mcr342 ER1); the binding comes back when the level exits
    ip = _ip()
    ev(ip, "<SET READ-TABLE <IVECTOR 256 0>>")
    ip.input_lines = ["<ASSIGNED? READ-TABLE>", "<ERRET 0>"]
    ev(ip, "<LISTEN>")
    assert ip.out.getvalue().splitlines()[-1] == "#FALSE ()"
    assert ev(ip, "<ASSIGNED? READ-TABLE>") == "T"
    ev(ip, "<SETG READ-TABLE <IVECTOR 256 0>>")
    ip.input_lines = ["<==? .READ-TABLE ,READ-TABLE>", "<ERRET 0>"]
    ev(ip, "<LISTEN>")
    assert ip.out.getvalue().splitlines()[-1] == "T"


def test_levels_rebind_inchan_outchan_to_the_terminal():
    ip = _ip()
    ev(ip, '<SET OUTCHAN <OPEN "PRINT" "INT:" <FUNCTION (C) <>>>>')
    assert ev(ip, "<==? .OUTCHAN ,OUTCHAN>") == "#FALSE ()"
    ip.input_lines = ["<==? .OUTCHAN ,OUTCHAN>", "<ERRET 0>"]
    ev(ip, "<LISTEN>")
    assert ip.out.getvalue().splitlines()[-1] == "T"
