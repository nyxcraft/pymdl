"""Round 4 of the fix arc: the INTERRUPTS bindings, BIND, NOT-IN-PROG,
THIS-PROCESS, cross-process transfers, CHTYPE among the stack types, the
"GC" occurrence, OFF's NOT-HANDLED -- as the MDL 55 image has them
(witnessed 2026-08-15)."""

import io

import pytest

from pymdl import new_interpreter, unparse
from pymdl.env import MDLError
from pymdl.eval import evaluate
from pymdl.reader import Reader


def _ip():
    ip = new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(evaluate(ip, Reader(s, ip).read()))


def test_lprog_is_bound_by_prog_and_repeat_not_by_bind():
    ip = _ip()
    assert ev(ip, "<PROG () <TYPE .LPROG\\ !-INTERRUPTS>>") == "ACTIVATION"
    assert ev(ip, "<REPEAT () <RETURN <TYPE .LPROG\\ !-INTERRUPTS>>>") == "ACTIVATION"
    assert ev(ip, "<PROG () <BIND () <TYPE .LPROG\\ !-INTERRUPTS>>>") == "ACTIVATION"
    assert ev(ip, "<PROG () <BIND () <RETURN 5>> 10>") == "5"  # BIND is transparent


@pytest.mark.no_pycompile
# a compiled PROG does not bind LPROG, so a bare <RETURN> in an interpreted
# callee cannot find it -- round 50's divergence, tested as a decision in
# tests/test_pycomp.py.
def test_bare_return_again_only_within_the_current_function():
    ip = _ip()
    for f in ("<RETURN 5>", "<AGAIN>"):
        with pytest.raises(MDLError) as ei:
            ev(ip, f)
        assert ei.value.message == "NOT-IN-PROG"
    ev(ip, "<DEFINE F () <RETURN 3>>")
    with pytest.raises(MDLError):  # the 55: NOT-IN-PROG RETURN
        ev(ip, "<F>")
    ev(ip, "<DEFINE F3 ACT () <RETURN 3>>")
    with pytest.raises(MDLError):  # a named activation is not implicit
        ev(ip, "<F3>")
    ev(ip, "<DEFINE F4 ACT () <RETURN 3 .ACT>>")
    assert ev(ip, "<F4>") == "3"
    with pytest.raises(MDLError):  # not the outer PROG's, either
        ev(ip, "<PROG () <MAPF <> <FUNCTION (X) <RETURN 7>> (1)> 8>")
    ev(ip, "<DEFINE F2 () <ASSIGNED? LPROG\\ !-INTERRUPTS>>")
    assert ev(ip, "<PROG () <F2>>") == "#FALSE ()"  # the binder unassigns it
    assert ev(ip, "<PROG () <REPEAT () <RETURN 1>> <RETURN 2>>") == "2"


def test_lmap_is_the_mapf_frame_and_mapleave_needs_it():
    ip = _ip()
    assert ev(ip, "<MAPF ,LIST <FUNCTION (X) <TYPE .LMAP\\ !-INTERRUPTS>> (1)>") == "(FRAME)"
    assert (
        ev(ip, "<MAPF ,LIST <FUNCTION (X) <COND (<==? .X 2> <MAPLEAVE .X>) (.X)>> (1 2 3)>") == "2"
    )
    with pytest.raises(MDLError) as ei:
        ev(ip, "<MAPLEAVE 3>")
    assert ei.value.message == "NOT-IN-MAP-FUNCTION"


def test_this_process_in_a_new_process():
    ip = _ip()
    ev(ip, "<SETG P2 <PROCESS #FUNCTION ((X) <RESUME <TYPE .THIS-PROCESS> <MAIN>>)>>")
    assert ev(ip, "<RESUME 0 ,P2>") == "PROCESS"


def test_transfers_into_another_process_restart_it():
    # the 55: <RETURN 99 .A2> with .A2 P2's PROG activation restarts P2,
    # whose <RESUME 77 <MAIN>> is the RETURN's value; ERRET alike (78)
    ip = _ip()
    assert (
        ev(
            ip,
            "<PROG () <SETG P3 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>>"
            " <RESUME 77 <MAIN>>>>> <SET A2 <RESUME 0 ,P3>> <RETURN 99 .A2>>",
        )
        == "77"
    )
    assert ev(ip, "<STATE ,P3>") == "RESUMABLE"
    assert (
        ev(
            ip,
            "<PROG () <SETG P4 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>>"
            " <RESUME 78 <MAIN>>>>> <SET A3 <RESUME 0 ,P4>> <ERRET 99 .A3>>",
        )
        == "78"
    )


def test_chtype_among_the_stack_types():
    ip = _ip()
    assert ev(ip, "<TYPE <CHTYPE <FRAME> ENVIRONMENT>>") == "ENVIRONMENT"
    assert ev(ip, "<PROG A () <TYPE <CHTYPE .A FRAME>>>") == "FRAME"
    assert ev(ip, "<PROG A () <TYPE <CHTYPE .A ENVIRONMENT>>>") == "ENVIRONMENT"
    with pytest.raises(MDLError) as ei:  # the 55: CANT-CHTYPE-INTO
        ev(ip, "<CHTYPE <FRAME> ACTIVATION>")
    assert ei.value.message == "CANT-CHTYPE-INTO"


def test_gc_occurs_just_after_a_garbage_collection():
    # 21.8.4: "GC occurs just after every garbage collection".  pymdl surfaces
    # PYTHON's collector as that interrupt, so a spontaneous generational
    # collection between the <ON> and the <GC> fires the handler an extra time
    # and the count is 2 -- which is faithful (a collection really happened)
    # but not what this test is asking.  Automatic collection is off for the
    # window so the only collection is the explicit one.
    import gc as _gc

    ip = _ip()
    ev(ip, "<SETG GCFLAG 0>")
    was_enabled = _gc.isenabled()
    _gc.disable()  # BEFORE the handler goes on: a
    try:  # collection between <ON> and disable
        ev(
            ip,
            '<ON "GC" #FUNCTION (("TUPLE" TT) '  # would be counted,
            "<SETG GCFLAG <+ ,GCFLAG 1>>) 1>",
        )  # and under a full
        ev(ip, "<SETG GCFLAG 0>")  # suite it sometimes was -- this test
        ev(ip, "<GC>")  # passed alone and failed in company
        assert ev(ip, ",GCFLAG") == "1"
    finally:
        if was_enabled:
            _gc.enable()


def test_off_with_nothing_to_turn_off_is_not_handled():
    ip = _ip()
    ip.interactive_errors = True
    ip.input_lines = ["<ERRET 0>"]
    ev(ip, '<OFF "QUUX">')
    assert '\n*ERROR*\n"QUUX"\nNOT-HANDLED\nOFF\n' in ip.out.getvalue()
    ev(ip, '<EVENT "FOO" 3>')
    ev(ip, '<OFF "FOO">')
    ip.out = io.StringIO()
    ip.input_lines = ["<ERRET 0>"]
    ev(ip, '<OFF "FOO">')
    assert '\n*ERROR*\nFOO!-INTERRUPTS\n"FOO"\nNOT-HANDLED\nOFF\n' in ip.out.getvalue()


def test_lloc_resolves_in_the_environment_it_is_given():
    # 12.1.1: "<LLOC atom env>" -- the locative is to the binding visible in
    # env, the same rule <LVAL atom env> follows (9.7.1), not to whatever the
    # caller has bound now.  MDL 55 (2026-08-16), with <SET G1 7> and
    #   <DEFINE OU6 ("BIND" E) <PROG ((G1 9)) <IN <LLOC G1 .E>>>>
    # <OU6> = 7 and <PROG ((G1 5)) <OU6>> = 5, while the same FUNCTION without
    # the env argument answers its own PROG's 9.
    ip = _ip()
    ev(ip, "<SET G1 7>")
    ev(ip, '<DEFINE OU6 ("BIND" E) <PROG ((G1 9)) <IN <LLOC G1 .E>>>>')
    ev(ip, '<DEFINE OU9 ("BIND" E) <PROG ((G1 9)) <IN <LLOC G1>>>>')
    assert ev(ip, "<OU6>") == "7"
    assert ev(ip, "<PROG ((G1 5)) <OU6>>") == "5"
    assert ev(ip, "<PROG ((G1 5)) <OU9>>") == "9"


def test_lval_is_keyed_by_atom_identity_not_name():
    # What MDL 55 answers -- <SET FOO 1> <SET FOO!-INTERRUPTS 2> leaves two
    # separate variables, because two atoms sharing a PNAME on different
    # OBLISTs are different atoms.  This was a strict xfail from 2026-08-30
    # until the lval-identity branch made env key local cells by the atom's
    # qualified name (env._lkey); the mark came off the day the branch went
    # green, exactly as its reason said it would.  The full account -- five
    # era measurements, the frame-attribution keystone, the harnesses that
    # were leaning on the conflation -- is in env.lval's docstring and the
    # branch's commit messages.
    ip = _ip()

    def ev(src):
        return unparse(evaluate(ip, Reader(src, ip).read()))

    ev("<SET FOO 1>")
    ev("<SET FOO!-INTERRUPTS 2>")
    assert ev(".FOO") == "1"  # pymdl says 2: the other atom's value
    assert ev(".FOO!-INTERRUPTS") == "2"
