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


@pytest.mark.xfail(
    strict=True,
    reason=(
        "LVALs are keyed by NAME, the era keys by atom IDENTITY.  pymdl's "
        "gvals are (name, oblist) pairs and agree with MDL 55, but env.lvals "
        "is a dict of bare-name stacks, so FOO and FOO!-INTERRUPTS -- two "
        "different ATOMs on the 55 -- share one local value cell.  Measured "
        "at an MDL 55 terminal 2026-08-30: <SET FOO 1> <SET FOO!-INTERRUPTS 2> "
        "then .FOO answers 1 and .FOO!-INTERRUPTS answers 2; pymdl answers 2 "
        "for both, so a bare read returns the OTHER atom's value.  Reading a "
        "name bound only under the other oblist is UNBOUND-VARIABLE there and "
        "succeeds here.  NOT FIXED because keying by identity means changing "
        "bind/lval/unbind/assigned and every call site, and the exposure in "
        "era code is nil: across the 109 vendored era files, zero bind or read "
        "a bare name that also appears trailer-qualified (scan mutation-tested "
        "against a planted positive first -- its earlier version's atom-"
        "character class wrongly included < and >, which excluded '.NAME>' and "
        "made every file look clean).  Where it DID bite is pymdl's own "
        'internals: LERR was bound as "LERR" instead of the era\'s "LERR " '
        "on INTERRUPTS, and name-keying made the wrong spelling resolve, which "
        "is why the manual's own spelling failed.  The rule that follows: an "
        "interpreter-internal binding for an atom that lives on a non-default "
        "oblist must use its full era name.  The era keeps these apart across a "
        "BLOCK too: after <BLOCK (,OB <ROOT>)> <SET ZZ 5> <ENDBLOCK>, MDL 55 "
        "answers .ZZ with UNBOUND-VARIABLE and .ZZ!-TESTOB with 5, where we "
        "answer 5 to both.  ATTEMPTED AND REVERTED the same day: keying by "
        "qualified name matched every measured row and broke 169 tests -- not, "
        "as I first wrote, because Atom.oblist is unstable (a package's "
        "parameter and its body reference do agree), but because several "
        "binders still passed a bare pname, plus one genuine "
        "ENVIRONMENT-threshold case where the qualified cell EXISTS and the "
        "lookup still misses.  See the note in env.lval."
    ),
)
def test_lval_is_keyed_by_atom_identity_not_name():
    # What MDL 55 answers.  When this xfail flips to XPASS, the binding model
    # was changed -- delete the mark, keep the assertions.
    ip = _ip()

    def ev(src):
        return unparse(evaluate(ip, Reader(src, ip).read()))

    ev("<SET FOO 1>")
    ev("<SET FOO!-INTERRUPTS 2>")
    assert ev(".FOO") == "1"  # pymdl says 2: the other atom's value
    assert ev(".FOO!-INTERRUPTS") == "2"
