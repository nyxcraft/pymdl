"""The native compiler: MDL FUNCTION -> Python (pymdl/pycomp.py).

The tests that matter here are DIFFERENTIAL: compile a FUNCTION, run it and the
interpreted original on the same inputs, and require identical values.  That is
this project's method applied to a compiler -- and it is available because the
interpreter is right there, the same way the era compiler is available as a
second opinion for the machine-code path.

The other half is that being PARTIAL must be safe: anything outside the subset
raises `Unsupported` so the caller leaves the FUNCTION interpreted, which is
what ch5.1.1's compiler did (failures unchanged in the output, noted in the
RECORD file).  Several tests pin forms as *refused* rather than mis-compiled.
"""
import io

import pytest

import pymdl
from pymdl import pycomp
from pymdl.env import MDLError
from pymdl.printer import unparse


def _ip():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    return ip


def ev(ip, s):
    return unparse(pymdl.evaluate_str(s, ip))


# --- the differential core --------------------------------------------------

# (definition, name, [call forms...]) -- each call is run interpreted and
# compiled and the two values must agree
CASES = [
    ("<DEFINE ID (X) .X>", "ID", ["<ID 5>", '<ID "AB">', "<ID T>"]),
    ("<DEFINE ADD3 (A B C) <+ .A .B .C>>", "ADD3", ["<ADD3 1 2 3>", "<ADD3 0 0 0>"]),
    ("<DEFINE FIB (N) <COND (<L? .N 2> .N) (T <+ <FIB <- .N 1>> <FIB <- .N 2>>>)>>",
     "FIB", ["<FIB 0>", "<FIB 1>", "<FIB 10>", "<FIB 15>"]),
    ("<DEFINE SGN (N) <COND (<L? .N 0> -1) (<0? .N> 0) (T 1)>>",
     "SGN", ["<SGN -7>", "<SGN 0>", "<SGN 7>"]),
    # a COND with no winning clause is #FALSE (), and a clause that is only a
    # test returns the test's own value
    ("<DEFINE NOWIN (N) <COND (<L? .N 0> 1)>>", "NOWIN", ["<NOWIN 5>", "<NOWIN -5>"]),
    ("<DEFINE TESTVAL (N) <COND (<+ .N 1>)>>", "TESTVAL", ["<TESTVAL 4>"]),
    # several body forms: value is the LAST
    ("<DEFINE LAST3 (N) <+ .N 1> <+ .N 2> <+ .N 3>>", "LAST3", ["<LAST3 10>"]),
    # a global read, and a string result
    ("<DEFINE GETG () ,MUDDLE>", "GETG", ["<GETG>"]),
]


@pytest.mark.parametrize("defn,name,calls", CASES,
                         ids=[c[1] for c in CASES])
def test_compiled_agrees_with_interpreted(defn, name, calls):
    interp_ip = _ip()
    pymdl.evaluate_str(defn, interp_ip)
    want = [ev(interp_ip, c) for c in calls]

    comp_ip = _ip()
    pymdl.evaluate_str(defn, comp_ip)
    rs = pycomp.compile_function(comp_ip, comp_ip.gval(name), name)
    comp_ip.setg(name, rs)                 # so recursion reaches compiled code
    got = [ev(comp_ip, c) for c in calls]

    assert got == want, "%s: %s" % (name, list(zip(calls, want, got)))


# --- the RSUBR the back end gives us ---------------------------------------

def test_the_result_is_a_ch19_rsubr():
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (N) <* .N 2>>", ip)
    ip.setg("DBL", pycomp.compile_function(ip, ip.gval("DBL"), "DBL"))
    assert ev(ip, "<TYPE ,DBL>") == "RSUBR"
    assert ev(ip, "<APPLICABLE? ,DBL>") == "T"
    assert ev(ip, "<STRUCTURED? ,DBL>") == "T"
    assert ev(ip, "<DBL 21>") == "42"
    assert ev(ip, "<APPLY ,DBL 21>") == "42"
    assert ev(ip, "<MAPF ,LIST ,DBL (1 2 3)>") == "(2 4 6)"


def test_the_generated_source_is_kept_for_inspection():
    """The era compiler produced an assembler LISTING; keeping the Python is
    the same courtesy, and it is how a mis-compile gets diagnosed."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (N) <* .N 2>>", ip)
    rs = pycomp.compile_function(ip, ip.gval("DBL"), "DBL")
    src = getattr(rs, "_pycomp_source", "")
    assert "def _compiled(interp, args):" in src
    assert "L_N = args[0]" in src


# --- semantics that are choices, so they get pinned ------------------------

def test_calls_stay_late_bound():
    """The era's UNLINKED mode: the callee is looked up when the call runs, so
    redefining it takes effect -- as it does in interpreted code."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE INNER (N) <+ .N 1>>", ip)
    pymdl.evaluate_str("<DEFINE OUTER (N) <INNER .N>>", ip)
    ip.setg("OUTER", pycomp.compile_function(ip, ip.gval("OUTER"), "OUTER"))
    assert ev(ip, "<OUTER 1>") == "2"
    # 5.4's redefine gate is real: DEFINE over an existing GVAL errors unless
    # .REDEFINE is non-FALSE, so a test that redefines has to say so
    pymdl.evaluate_str("<SET REDEFINE T>", ip)
    pymdl.evaluate_str("<DEFINE INNER (N) <+ .N 100>>", ip)   # redefine callee
    assert ev(ip, "<OUTER 1>") == "101"


def test_cond_stops_at_the_first_winning_test():
    """A COND evaluates tests only until one wins.  Compiled as an if/elif
    chain this would be wrong AND unrepresentable; nested if/else keeps it."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE MARK () <SETG RAN T> T>", ip)
    pymdl.evaluate_str("<DEFINE F () <COND (T 1) (<MARK> 2)>>", ip)
    ip.setg("F", pycomp.compile_function(ip, ip.gval("F"), "F"))
    assert ev(ip, "<F>") == "1"
    assert ev(ip, "<GASSIGNED? RAN>") == "#FALSE ()"      # never evaluated


def test_arity_is_checked_like_a_subr():
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (N) <* .N 2>>", ip)
    ip.setg("DBL", pycomp.compile_function(ip, ip.gval("DBL"), "DBL"))
    for form, want in (("<DBL>", "TOO-FEW-ARGUMENTS-SUPPLIED"),
                       ("<DBL 1 2>", "TOO-MANY-ARGUMENTS-SUPPLIED")):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == want, form


# --- refusals: partial must be SAFE ---------------------------------------

@pytest.mark.parametrize("defn,name", [
    ('<DEFINE F ("OPTIONAL" (N 1)) .N>', "F"),          # argument-list marker
    ("<DEFINE F (N) <PROG () .N>>", "F"),               # PROG: not yet
    ("<DEFINE F (N) <SET X .N> .X>", "F"),              # a local it did not bind
    ("<DEFINE F (N) (1 2 3)>", "F"),                    # structure literal
    ("<DEFINE F (N) <.N>>", "F"),                       # computed head
])
def test_outside_the_subset_is_refused_not_miscompiled(defn, name):
    """Refusing is the era behaviour and the safety property: the caller leaves
    the FUNCTION interpreted rather than running something subtly different."""
    ip = _ip()
    pymdl.evaluate_str(defn, ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval(name), name)


def test_a_non_function_is_refused():
    ip = _ip()
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, pymdl.evaluate_str("5", ip), "NOPE")


def test_a_refused_function_still_works_interpreted():
    """The point of refusing: nothing is lost."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE F (N) <PROG () <+ .N 1>>>", ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("F"), "F")
    assert ev(ip, "<F 1>") == "2"
