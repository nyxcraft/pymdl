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
from pymdl.env import MDLError, Unbound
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
    (
        "<DEFINE FIB (N) <COND (<L? .N 2> .N) (T <+ <FIB <- .N 1>> <FIB <- .N 2>>>)>>",
        "FIB",
        ["<FIB 0>", "<FIB 1>", "<FIB 10>", "<FIB 15>"],
    ),
    (
        "<DEFINE SGN (N) <COND (<L? .N 0> -1) (<0? .N> 0) (T 1)>>",
        "SGN",
        ["<SGN -7>", "<SGN 0>", "<SGN 7>"],
    ),
    # a COND with no winning clause is #FALSE (), and a clause that is only a
    # test returns the test's own value
    ("<DEFINE NOWIN (N) <COND (<L? .N 0> 1)>>", "NOWIN", ["<NOWIN 5>", "<NOWIN -5>"]),
    ("<DEFINE TESTVAL (N) <COND (<+ .N 1>)>>", "TESTVAL", ["<TESTVAL 4>"]),
    # several body forms: value is the LAST
    ("<DEFINE LAST3 (N) <+ .N 1> <+ .N 2> <+ .N 3>>", "LAST3", ["<LAST3 10>"]),
    # a global read, and a string result
    ("<DEFINE GETG () ,MUDDLE>", "GETG", ["<GETG>"]),
    # --- increment 5: structure literals (7.5, element-wise) ---
    ("<DEFINE L1 (A) (1 .A <+ .A 1>)>", "L1", ["<L1 5>", "<L1 0>"]),
    ("<DEFINE V1 (A) [.A .A]>", "V1", ["<V1 7>"]),
    ("<DEFINE U1 (A) ![.A .A!]>", "U1", ["<U1 7>"]),
    ("<DEFINE E1 () ()>", "E1", ["<E1>"]),
    ("<DEFINE NEST (A) (1 [.A] ![.A!])>", "NEST", ["<NEST 3>"]),
    # a UVECTOR whose elements are uniform as WRITTEN but not once EVALuated:
    # the rule is shared with the interpreter (eval.uvector_from_values)
    ("<DEFINE UM (A B) ![.A .B!]>", "UM", ["<UM 1 2>", '<UM 1 "x">']),
    # what "the mappers" actually needed: a mapper call is an ordinary call,
    # and it was the LITERAL argument that was unsupported
    ("<DEFINE M1 (A) <MAPF ,LIST ,1? (1 0 .A)>>", "M1", ["<M1 1>", "<M1 0>"]),
    # --- increment 6: NTH/PUT/REST, and the INDEX APPLICATION ---
    # NTH, REST and PUT were already ordinary calls; what was missing was a
    # form whose head is a literal FIX
    ("<DEFINE N1 (L) <NTH .L 2>>", "N1", ["<N1 (1 2 3)>", "<N1 5>"]),
    ("<DEFINE R1 (L) <REST .L>>", "R1", ["<R1 (1 2 3)>", "<R1 ()>"]),
    ("<DEFINE P1 (L V) <PUT .L 2 .V>>", "P1", ["<P1 (1 2 3) 9>"]),
    # <2 .L> is NTH; <2 .L .V> is the PUT hack.  All four of round 46's error
    # banners are exercised here, and they differ from each other:
    #   <1 5>       FIRST-ARG-WRONG-TYPE NTH    (one arg: NTH blames itself)
    #   <2 (1)>     OUT-OF-BOUNDS NTH
    #   <2 5 9>     FIRST-ARG-WRONG-TYPE EVAL   (two args: the dispatcher)
    #   <2 (1) 9>   OUT-OF-BOUNDS PUT
    ("<DEFINE I1 (L) <2 .L>>", "I1", ["<I1 (1 2 3)>", "<I1 [9 8 7]>", "<I1 5>", "<I1 (1)>"]),
    ("<DEFINE I2 (L V) <2 .L .V>>", "I2", ["<I2 (1 2 3) 9>", "<I2 5 9>", "<I2 (1) 9>"]),
    ("<DEFINE I3 (L) <1 .L>>", "I3", ['<I3 "AB">', "<I3 ![4 5!]>"]),
    # --- increment 7: SEGMENT splicing ---
    ("<DEFINE S1 (L) (1 !.L)>", "S1", ["<S1 (2 3)>", "<S1 ()>", '<S1 "AB">', "<S1 5>"]),
    ("<DEFINE S2 (L) (!.L)>", "S2", ["<S2 (2 3)>"]),
    ("<DEFINE S3 (L) [!.L 2]>", "S3", ["<S3 (7 8)>"]),
    ("<DEFINE S4 (L) (1 !<REST .L>)>", "S4", ["<S4 (1 2 3)>"]),
    ("<DEFINE S5 (L) ![!.L!]>", "S5", ["<S5 ![4 5!]>"]),
    ("<DEFINE S6 (L) (!.L 9)>", "S6", ["<S6 (2 3)>"]),
    # a SEGMENT in an ARGUMENT list splices there too
    ("<DEFINE AD (L) <+ !.L>>", "AD", ["<AD (1 2 3)>", "<AD (1)>"]),
    ("<DEFINE CP (L) <LIST !.L>>", "CP", ["<CP (1 2)>"]),
    # --- increment 2: PROG/REPEAT/SET/RETURN/AGAIN ---
    (
        "<DEFINE SUMTO (N) <PROG ((I 0) (S 0)) <REPEAT () "
        "<COND (<==? .I .N> <RETURN .S>)> <SET S <+ .S .I>> <SET I <+ .I 1>>>>>",
        "SUMTO",
        ["<SUMTO 0>", "<SUMTO 1>", "<SUMTO 10>", "<SUMTO 100>"],
    ),
    # PROG's value is its last body form, with no RETURN involved
    (
        "<DEFINE PVAL (N) <PROG ((A 1)) <SET A <+ .A .N>> <* .A 2>>>",
        "PVAL",
        ["<PVAL 0>", "<PVAL 9>"],
    ),
    # AGAIN restarts the activation
    (
        "<DEFINE CNT (N) <PROG ((I 0)) <COND (<==? .I .N> .I) (T <SET I <+ .I 1>> <AGAIN>)>>>",
        "CNT",
        ["<CNT 0>", "<CNT 5>"],
    ),
    # RETURN in ARGUMENT position -- legal MDL, and why RETURN compiles to a
    # call that raises rather than a `raise` statement
    ("<DEFINE RARG () <PROG () <+ 1 <RETURN 9>>>>", "RARG", ["<RARG>"]),
    # a binding initialiser can read an earlier binding in the same list
    ("<DEFINE SEQB () <PROG ((A 2) (B <* .A 3>)) .B>>", "SEQB", ["<SEQB>"]),
    # nested activations: the inner RETURN must not exit the outer PROG
    ("<DEFINE NEST () <PROG ((X 0)) <SET X <PROG () <RETURN 5>>> <+ .X 1>>>", "NEST", ["<NEST>"]),
    # a bare-ATOM binding is bound to #FALSE ()
    ("<DEFINE BAREB () <PROG (A) .A>>", "BAREB", ["<BAREB>"]),
]


def _outcome(ip, call):
    """The value, or the canonical error name.  Error-tolerant so a case can
    include a call that MUST fail -- an error the compiled code raises at a
    different point, or not at all, is exactly the kind of difference worth
    catching, and a harness that only compares successes cannot see it."""
    try:
        return ev(ip, call)
    except MDLError as e:
        return "ERROR " + e.message


@pytest.mark.parametrize("defn,name,calls", CASES, ids=[c[1] for c in CASES])
def test_compiled_agrees_with_interpreted(defn, name, calls):
    interp_ip = _ip()
    pymdl.evaluate_str(defn, interp_ip)
    want = [_outcome(interp_ip, c) for c in calls]

    comp_ip = _ip()
    pymdl.evaluate_str(defn, comp_ip)
    rs = pycomp.compile_function(comp_ip, comp_ip.gval(name), name)
    comp_ip.setg(name, rs)  # so recursion reaches compiled code
    got = [_outcome(comp_ip, c) for c in calls]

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
    pymdl.evaluate_str("<DEFINE INNER (N) <+ .N 100>>", ip)  # redefine callee
    assert ev(ip, "<OUTER 1>") == "101"


# --- inlined arithmetic ----------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        "<A2 1 2>",  # the fast path itself
        "<A2 1 1.5>",  # a FLOAT operand -> delegate
        "<A2 34359738367 1>",  # out of the 36-bit range -> delegate
        '<A2 1 "Z">',  # not a number -> delegate
        "<A2 <CHTYPE 5 WORD> 1>",  # a RETYPED Fix is not a number (ch18.1)
    ],
)
def test_inlined_arithmetic_delegates_whatever_it_cannot_answer(call):
    """The fast path is total and error-free: it answers only when the result
    is certain and hands everything else to the real SUBR, so the error, the
    coercion and the overflow rule stay in one place."""
    interp_ip, comp_ip = _ip(), _ip()
    for ip in (interp_ip, comp_ip):
        pymdl.evaluate_str("<DEFINE A2 (X Y) <+ .X .Y>>", ip)
    comp_ip.setg("A2", pycomp.compile_function(comp_ip, comp_ip.gval("A2"), "A2"))

    def run(ip):
        try:
            return ev(ip, call)
        except MDLError as e:
            return "ERROR " + e.message

    assert run(comp_ip) == run(interp_ip)


def test_inlined_arithmetic_is_open_coded_not_late_bound():
    """A DIFFERENCE, pinned deliberately.  Redefining + is seen by interpreted
    code and NOT by the inlined fast path -- 999 against 3.

    That is era-correct: the era compiler emits an ADD instruction rather than
    a call, so open-coded arithmetic there does not see a redefinition either.
    It is recorded here so it stays a decision rather than
    becoming a surprise."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE A2 (X Y) <+ .X .Y>>", ip)
    ip.setg("A2", pycomp.compile_function(ip, ip.gval("A2"), "A2"))
    assert ev(ip, "<A2 1 2>") == "3"
    pymdl.evaluate_str("<SET REDEFINE T>", ip)
    pymdl.evaluate_str('<SETG + <PYCODE "lambda i, a: T.Fix(999)">>', ip)
    pymdl.evaluate_str("<DEFINE B2 (X Y) <+ .X .Y>>", ip)
    assert ev(ip, "<B2 1 2>") == "999"  # interpreted sees it
    assert ev(ip, "<A2 1 2>") == "3"  # open-coded does not


# --- inlined comparisons: THREE guards, not one ---------------------------


@pytest.mark.parametrize(
    "defn,name,calls",
    [
        # L? follows pred._nv: ANY Fix or Float whatever its type_name, raw value.
        # So a retyped WORD IS comparable here, though it is not a number to +.
        (
            "<DEFINE C2 (X Y) <L? .X .Y>>",
            "C2",
            ["<C2 1 2>", "<C2 2 1>", "<C2 1.5 2>", "<C2 <CHTYPE 5 WORD> 9>", '<C2 1 "Z">'],
        ),
        # ==? follows eq_exact's scalar rule, type_name INCLUDED, so a WORD is
        # never ==? to a FIX of the same value (the SUBR cites CUP's ADDIT for it)
        (
            "<DEFINE E2 (X Y) <==? .X .Y>>",
            "E2",
            ["<E2 1 1>", "<E2 1 2>", "<E2 <CHTYPE 5 WORD> 5>", '<E2 "A" "A">', "<E2 1.0 1.0>"],
        ),
        ("<DEFINE NE (X Y) <N==? .X .Y>>", "NE", ["<NE 1 2>", "<NE 1 1>"]),
        ("<DEFINE GE (X Y) <G=? .X .Y>>", "GE", ["<GE 2 2>", "<GE 1 2>"]),
    ],
)
def test_inlined_comparisons_match_the_interpreter(defn, name, calls):
    """The arithmetic and comparison SUBRs do NOT share a guard, and assuming
    they did would have been a quiet bug in either direction: <+ <CHTYPE 5
    WORD> 1> must ERROR while <L? <CHTYPE 5 WORD> 9> must answer T."""
    interp_ip, comp_ip = _ip(), _ip()
    for ip in (interp_ip, comp_ip):
        pymdl.evaluate_str(defn, ip)
    comp_ip.setg(name, pycomp.compile_function(comp_ip, comp_ip.gval(name), name))

    def run(ip, call):
        try:
            return ev(ip, call)
        except MDLError as e:
            return "ERROR " + e.message

    for call in calls:
        assert run(comp_ip, call) == run(interp_ip, call), call


def test_the_arithmetic_and_comparison_guards_really_differ():
    """The asymmetry itself, in one place, so it cannot be 'tidied' away."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE A (X Y) <+ .X .Y>>", ip)
    pymdl.evaluate_str("<DEFINE C (X Y) <L? .X .Y>>", ip)
    for nm in ("A", "C"):
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))
    with pytest.raises(MDLError):  # not a number (ch18.1)
        ev(ip, "<A <CHTYPE 5 WORD> 1>")
    assert ev(ip, "<C <CHTYPE 5 WORD> 9>") == "T"  # but IS comparable


def test_a_three_argument_add_is_not_inlined():
    """The fast path is two-argument only; <+ .A .B .C> keeps the SUBR, so the
    variadic fold stays in one implementation."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE A3 (X Y Z) <+ .X .Y .Z>>", ip)
    src = pycomp.python_source(ip, ip.gval("A3"), "A3").src
    assert "_add2(" not in src
    ip.setg("A3", pycomp.compile_function(ip, ip.gval("A3"), "A3"))
    assert ev(ip, "<A3 1 2 3>") == "6"


def test_cond_stops_at_the_first_winning_test():
    """A COND evaluates tests only until one wins.  Compiled as an if/elif
    chain this would be wrong AND unrepresentable; nested if/else keeps it."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE MARK () <SETG RAN T> T>", ip)
    pymdl.evaluate_str("<DEFINE F () <COND (T 1) (<MARK> 2)>>", ip)
    ip.setg("F", pycomp.compile_function(ip, ip.gval("F"), "F"))
    assert ev(ip, "<F>") == "1"
    assert ev(ip, "<GASSIGNED? RAN>") == "#FALSE ()"  # never evaluated


def test_arity_is_checked_like_a_subr():
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (N) <* .N 2>>", ip)
    ip.setg("DBL", pycomp.compile_function(ip, ip.gval("DBL"), "DBL"))
    for form, want in (
        ("<DBL>", "TOO-FEW-ARGUMENTS-SUPPLIED"),
        ("<DBL 1 2>", "TOO-MANY-ARGUMENTS-SUPPLIED"),
    ):
        with pytest.raises(MDLError) as e:
            ev(ip, form)
        assert e.value.message == want, form


# --- refusals: partial must be SAFE ---------------------------------------


@pytest.mark.parametrize(
    "defn,name",
    [
        ('<DEFINE F ("ARGS" N) .N>', "F"),  # "ARGS" wants the
        ('<DEFINE F ("CALL" C) .C>', "F"),  # UNEVALUATED rest, and
        ('<DEFINE F ("BIND" E) .E>', "F"),  # "CALL"/"BIND" the
        ("<DEFINE F ('N) .N>", "F"),  # a QUOTEd parameter
        # a computed head <.N> and an OFFSET head both lived here until
        # 2026-09-02; they now COMPILE (see
        # test_a_computed_head_compiles_with_interpreter_dispatch), verified
        # against the interpreter including <F ,+> -> 0, OFFSET read AND
        # write, and the TOO-FEW-ARGUMENTS banner for <.N> of nothing
        # `"NAME"`/`"ACT"` and BIND lived here until 2026-09-07 and now
        # COMPILE -- see test_name_activation_agrees_with_the_interpreter and
        # test_bind_agrees_with_the_interpreter, which check the transfer
        # semantics rather than just that something came back
        ("<DEFINE F (N) <PROG () <GO SOMEWHERE>>>", "F"),  # GO needs body labels
        ("<DEFINE F (N) <PROG ACT () <RETURN .N ACT>>>", "F"),  # named activation
        ("<DEFINE F (N) <RETURN .N>>", "F"),  # no compiled activation
    ],
)
def test_outside_the_subset_is_refused_not_miscompiled(defn, name):
    """Refusing is the era behaviour and the safety property: the caller leaves
    the FUNCTION interpreted rather than running something subtly different."""
    ip = _ip()
    pymdl.evaluate_str(defn, ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval(name), name)


def test_the_index_application_reuses_the_interpreters_own_dispatch():
    """The generated code calls `eval._apply_index` rather than repeating it.

    Round 46 measured four DIFFERENT banners for this one operation against the
    55, and they do not follow a single rule -- one argument lets NTH blame
    itself, two is eval.mcr111's PUT hack where the dispatcher catches a bad
    structure first, and OUT-OF-BOUNDS blames NTH or PUT but never the
    dispatcher.  Reimplementing that would have been four chances to be wrong,
    so this test pins the reuse as well as the results."""
    import inspect

    from pymdl import pycomp as _pc

    assert "_apply_index" in inspect.getsource(_pc._index)

    ip = _ip()
    pymdl.evaluate_str("<DEFINE I1 (L) <2 .L>>", ip)
    pymdl.evaluate_str("<DEFINE I2 (L V) <2 .L .V>>", ip)
    for nm in ("I1", "I2"):
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))

    def banner(call):
        with pytest.raises(MDLError) as ei:
            ev(ip, call)
        era = getattr(ei.value, "_era_args", None)
        assert era is not None, call
        return " ".join(unparse(a).replace("!-ERRORS", "") for a in era)

    assert banner("<I1 5>") == "FIRST-ARG-WRONG-TYPE NTH"
    assert banner("<I1 (1)>") == "OUT-OF-BOUNDS NTH"
    assert banner("<I2 5 9>") == "FIRST-ARG-WRONG-TYPE EVAL"
    assert banner("<I2 (1) 9>") == "OUT-OF-BOUNDS PUT"


def test_segment_splicing_shares_the_tail_as_7_6_requires():
    """The load-bearing property, and the reason `eval.list_from_parts` is
    SHARED with the compiler rather than reimplemented in it.

    7.6: "if .L is a LIST, <LIST !.L> makes a copy of .L whereas (!.L)
    doesn't."  So `(!.L)` IS `.L`, and a prefix is CONSED onto the existing
    list -- its REST is the original object, not a copy.  Values alone cannot
    show this; the tests are identity (==?)."""
    for defn, name, probe, want in (
        ("<DEFINE SH (L) (!.L)>", "SH", "<PROG () <SETG X (1 2)> <==? <SH ,X> ,X>>", "T"),
        (
            "<DEFINE PRE (L) (0 !.L)>",
            "PRE",
            "<PROG () <SETG X (1 2)> <==? <REST <PRE ,X>> ,X>>",
            "T",
        ),
        # ... and the LIST SUBR still copies, so this one must be FALSE
        (
            "<DEFINE CP2 (L) <LIST !.L>>",
            "CP2",
            "<PROG () <SETG X (1 2)> <==? <CP2 ,X> ,X>>",
            "#FALSE ()",
        ),
    ):
        ip = _ip()
        pymdl.evaluate_str(defn, ip)
        assert ev(ip, probe) == want, "interpreted " + name
        ip2 = _ip()
        pymdl.evaluate_str(defn, ip2)
        ip2.setg(name, pycomp.compile_function(ip2, ip2.gval(name), name))
        assert ev(ip2, probe) == want, "compiled " + name


def test_the_codgen_idiom_terminates_compiled():
    """The reason 7.6 matters at all: CODGEN's ADD:STACK grows a stack model
    with <SET STK (0 !.STK)> and STACK:L walks by REST until <==? .TO .FROM>,
    which only TERMINATES if the old list IS the new one's tail.  A compiler
    that copied instead of sharing would hang or miscount here, not merely
    return a different value.

    (GROW is a real SUBR -- ch7 -- so the helper is GROWSTK; 5.4's redefine
    gate is not decoration.)"""
    defn = "<DEFINE GROWSTK (STK) (0 !.STK)>"
    probe = (
        "<PROG ((STK (9)) (N 0)) <SET STK <GROWSTK .STK>> "
        "<SET STK <GROWSTK .STK>> <REPEAT () "
        "<COND (<==? .STK ()> <RETURN .N>)> <SET N <+ .N 1>> "
        "<SET STK <REST .STK>>>>"
    )
    ip = _ip()
    pymdl.evaluate_str(defn, ip)
    assert ev(ip, probe) == "3"
    ip2 = _ip()
    pymdl.evaluate_str(defn, ip2)
    ip2.setg("GROWSTK", pycomp.compile_function(ip2, ip2.gval("GROWSTK"), "GROWSTK"))
    assert ev(ip2, probe) == "3"


def test_the_sharing_rule_is_not_duplicated():
    import inspect

    from pymdl import eval as _ev
    from pymdl import pycomp as _pc

    assert callable(_ev.list_from_parts) and callable(_ev.splice_parts)
    assert "list_from_parts" in inspect.getsource(_pc._mklist)
    assert "splice_parts" in inspect.getsource(_pc._splice)


def test_a_retyped_structure_literal_defers_to_the_interpreter():
    """7.5: a structure of a custom TYPE is evaluated element-wise only if its
    TYPE has an EVALTYPE saying so, and otherwise evaluates to ITSELF.  That
    depends on runtime state -- so the LITERAL is emitted as a constant and its
    EVALuation is left to the interpreter, which decides the same way for
    compiled code as for interpreted.

    Both halves are pinned here, on ONE compiled function: inert first, then
    the same code after `<EVALTYPE GRITCH LIST>` makes the elements evaluate.
    The second half is what makes the promotion necessary -- `.A` is resolved
    by the INTERPRETER, so A cannot be a Python local."""
    ip = _ip()
    pymdl.evaluate_str("<NEWTYPE GRITCH LIST>", ip)
    pymdl.evaluate_str("<DEFINE G (A) #GRITCH (.A)>", ip)
    ip.setg("G", pycomp.compile_function(ip, ip.gval("G"), "G"))
    assert unparse(pymdl.evaluate_str("<G 5>", ip)) == "#GRITCH (.A)"
    pymdl.evaluate_str("<EVALTYPE GRITCH LIST>", ip)
    assert unparse(pymdl.evaluate_str("<G 5>", ip)) == "#GRITCH (5)"


def test_a_function_literal_reading_our_local_promotes_it_to_special():
    """ch5 makes an UNSPECIAL local a Python local, invisible to the
    interpreter -- and a FUNCTION literal's `.X` is resolved dynamically when
    MAPF applies it, in the interpreter.  Rather than refuse the whole
    FUNCTION, the compiler declares such a local SPECIAL, which is what an era
    programmer wrote `<SPECIAL X>` for.  Zork's INVENT is this exact shape."""
    ip = _ip()
    src = (
        "<DEFINE INV (L) <PROG ((ANY <>)) "
        "<MAPF <> <FUNCTION (X) <COND (<==? .X 3> <SET ANY T>)>> .L> .ANY>>"
    )
    pymdl.evaluate_str(src, ip)
    ip.setg("INV", pycomp.compile_function(ip, ip.gval("INV"), "INV"))
    assert unparse(pymdl.evaluate_str("<INV (1 2 3)>", ip)) == "T"
    assert unparse(pymdl.evaluate_str("<INV (1 2)>", ip)) == "#FALSE ()"


def test_the_uvector_uniformity_rule_is_not_duplicated():
    """The compiled literal goes through the interpreter's own
    `eval.uvector_from_values`, so the two cannot drift about WRNGUT."""
    import inspect

    from pymdl import eval as _ev
    from pymdl import pycomp as _pc

    assert callable(_ev.uvector_from_values)
    assert "uvector_from_values" in inspect.getsource(_pc._mkuv)


def test_a_non_function_is_refused():
    ip = _ip()
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, pymdl.evaluate_str("5", ip), "NOPE")


def _agrees(defn, calls, name, pre=None):
    """Compile `name` and check every call answers what the INTERPRETER answers.

    Two interpreters, not one: compiling in the same image the reference runs
    in would let a miscompile be measured against itself."""
    ip_i, ip_c = _ip(), _ip()
    for ip in (ip_i, ip_c):
        if pre:
            pymdl.evaluate_str(pre, ip)
        pymdl.evaluate_str(defn, ip)
    ip_c.setg(name, pycomp.compile_function(ip_c, ip_c.gval(name), name))
    for c in calls:
        assert ev(ip_c, c) == ev(ip_i, c), c


def test_name_activation_agrees_with_the_interpreter():
    """9.8: `"NAME" ACT` (alias `"ACT"`) in the argument list names the
    FUNCTION's own activation.  It is the SAME feature as the
    <FUNCTION ACT (args) ...> spelling, so it feeds the activation machinery
    that already existed rather than a second one.

    The third case is the one that matters: a RETURN raised inside a FUNCTION
    the INTERPRETER is applying (MAPF), which has to cross the interpreter and
    land in compiled code.  cdrive's COMPILE-GROUP is exactly that shape, and
    it is why three of the compiler's own functions could not be compiled."""
    _agrees(
        '<DEFINE A1 (X "NAME" A) <COND (<G? .X 0> <RETURN "pos" .A>)> "neg">',
        ["<A1 5>", "<A1 -5>"],
        "A1",
    )
    _agrees(
        '<DEFINE A2 (X "ACT" A) <COND (<G? .X 0> <RETURN "pos" .A>)> "neg">',
        ["<A2 5>", "<A2 -5>"],
        "A2",
    )
    _agrees(
        '<DEFINE A3 (L "NAME" A) '
        '<MAPF <> <FUNCTION (Y) <COND (<==? .Y 2> <RETURN "hit" .A>)>> .L> "miss">',
        ["<A3 (1 2 3)>", "<A3 (7 8)>"],
        "A3",
    )
    # AGAIN through the activation -- a loop with no PROG anywhere
    _agrees(
        '<DEFINE A4 (N "NAME" A "AUX" (C 0)) <SET C <+ .C 1>> <COND (<L? .C .N> <AGAIN .A>)> .C>',
        ["<A4 4>", "<A4 1>"],
        "A4",
    )
    # ordinary parameters may follow the activation
    _agrees(
        '<DEFINE A5 ("NAME" A X Y) <COND (<==? .X .Y> <RETURN "same" .A>)> "differ">',
        ["<A5 1 1>", "<A5 1 2>"],
        "A5",
    )


def test_bind_agrees_with_the_interpreter():
    """10.1.2: BIND is PROG except that it does not bind the activation, so a
    BARE RETURN or AGAIN inside reaches the ENCLOSING PROG.  B3 is the 55's own
    example.  Compiled, bare transfers resolve against the innermost pushed
    activation, so the whole of the difference is that BIND does not push."""
    _agrees("<DEFINE B1 () <BIND ((X 3)) <* .X 2>>>", ["<B1>"], "B1")
    # a BIND list is sequential: Y's initialiser sees X
    _agrees("<DEFINE B2 (N) <BIND ((X .N) (Y <* .X 2>)) <+ .X .Y>>>", ["<B2 5>"], "B2")
    _agrees("<DEFINE B3 () <PROG () <BIND () <RETURN 5>> 10>>", ["<B3>"], "B3")
    _agrees(
        '<DEFINE B4 ("AUX" (C 0)) <REPEAT () <BIND () <SET C <+ .C 1>> '
        "<COND (<L? .C 3> <AGAIN>)>> <RETURN .C>>>",
        ["<B4>"],
        "B4",
    )
    # a NAMED target still reaches past a BIND
    _agrees("<DEFINE B5 () <PROG P () <BIND ((Z 1)) <RETURN <+ .Z 6> .P>> 99>>", ["<B5>"], "B5")
    _agrees("<DEFINE B6 (X) <BIND ((X <* .X 10>)) .X>>", ["<B6 4>"], "B6")
    # a SPECIAL bound by BIND, read by an INTERPRETED callee
    _agrees(
        "<DEFINE B7 () <BIND ((V 7)) #DECL ((V) <SPECIAL FIX>) <RDV>>>",
        ["<B7>"],
        "B7",
        pre="<DEFINE RDV () .V>",
    )


def test_a_refused_function_still_works_interpreted():
    """The point of refusing: nothing is lost."""
    ip = _ip()
    # refused for its NAMED activation, and it still answers 2 interpreted --
    # which is the whole claim.  (A <GO> would be refused too, but would not
    # RUN, so it could not make this test's point.)
    pymdl.evaluate_str("<DEFINE F (N) <PROG ACT () <RETURN <+ .N 1> ACT>>>", ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("F"), "F")
    assert ev(ip, "<F 1>") == "2"


def test_a_local_stops_being_visible_after_its_prog():
    """MDL UNBINDS a PROG's locals on exit, so reading .A afterwards must NOT
    find the Python variable that still exists.  Popping the scope is what does
    that: the read compiles as a FREE one instead, and a free read of an unbound
    name gives the interpreter's own UNBOUND-VARIABLE.

    (This used to assert a REFUSAL.  Free reads compile now, so the check is the
    stronger one it should always have been -- the generated source must not
    mention the dead local, and the outcome must match interpreted.)"""
    i_ip, c_ip = _ip(), _ip()
    defn = "<DEFINE F () <PROG ((A 1)) .A> .A>"
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    src = pycomp.python_source(c_ip, c_ip.gval("F"), "F").src
    body_after_prog = src.rsplit("return", 1)[-1]
    assert "L_A" not in body_after_prog, src
    c_ip.setg("F", pycomp.compile_function(c_ip, c_ip.gval("F"), "F"))
    assert _outcome(c_ip, "<F>") == _outcome(i_ip, "<F>")
    assert "unbound" in _outcome(i_ip, "<F>").lower()


def test_an_inner_return_does_not_exit_the_outer_prog():
    """Each activation gets its own identity tag, and a transfer aimed at an
    INTERPRETED enclosing PROG passes through us untouched -- which is why the
    transfer classes are pycomp's own."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE NEST () <PROG ((X 0)) <SET X <PROG () <RETURN 5>>> <+ .X 1>>>", ip)
    want = ev(ip, "<NEST>")
    ip.setg("NEST", pycomp.compile_function(ip, ip.gval("NEST"), "NEST"))
    assert ev(ip, "<NEST>") == want == "6"


# --- the MDL-level entry point ---------------------------------------------


def test_pycompile_compiles_an_atom_in_place():
    """An ATOM compiles its GVAL and replaces it, answering the ATOM (DEFINE's
    shape).  Replacing it in place is what makes the compiled definition
    reachable by the late-bound recursive call inside itself."""
    ip = _ip()
    pymdl.evaluate_str(
        "<DEFINE FIB (N) <COND (<L? .N 2> .N) (T <+ <FIB <- .N 1>> <FIB <- .N 2>>>)>>", ip
    )
    assert ev(ip, "<FIB 10>") == "55"
    assert ev(ip, "<PYCOMPILE FIB>") == "FIB"
    assert ev(ip, "<TYPE ,FIB>") == "RSUBR"
    assert ev(ip, "<FIB 10>") == "55"  # same answer, compiled


def test_pycompile_of_a_function_binds_nothing():
    ip = _ip()
    assert ev(ip, "<TYPE <PYCOMPILE <FUNCTION (X) <+ .X 1>>>>") == "RSUBR"
    assert ev(ip, "<APPLY <PYCOMPILE <FUNCTION (X) <+ .X 1>>> 41>") == "42"


def test_pycompile_refuses_without_changing_anything():
    """ch5.1.1: failures stay unchanged in the output.  The reason comes back
    in the FALSE, and the FUNCTION still runs interpreted -- which is why a
    partial compiler is usable rather than dangerous."""
    ip = _ip()
    # refused for its explicit-activation RETURN, and still RUNS -- a <GO>
    # would be refused too but would not run, so it could not show the claim
    pymdl.evaluate_str("<DEFINE NOPE (N) <PROG ACT () <RETURN .N ACT>>>", ip)
    assert ev(ip, "<PYCOMPILE NOPE>") == '#FALSE ("RETURN with an explicit activation")'
    assert ev(ip, "<TYPE ,NOPE>") == "FUNCTION"
    assert ev(ip, "<NOPE 3>") == "3"


def test_pycompile_source_is_the_listing_before_and_after():
    """The era compiler produced an assembler listing; an already-compiled
    RSUBR answers the source it came from, which is when a listing is most
    wanted -- after the fact, looking at what ran."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (N) <* .N 2>>", ip)
    before = pymdl.evaluate_str("<PYCOMPILE-SOURCE DBL>", ip).value
    assert "def _compiled(interp, args):" in before
    pymdl.evaluate_str("<PYCOMPILE DBL>", ip)
    after = pymdl.evaluate_str("<PYCOMPILE-SOURCE DBL>", ip).value
    assert after == before
    assert ev(ip, "<DBL 21>") == "42"


def test_pycompile_source_reports_a_refusal_too():
    ip = _ip()
    pymdl.evaluate_str("<DEFINE NOPE (N) <PROG ACT () <RETURN .N ACT>>>", ip)
    assert ev(ip, "<PYCOMPILE-SOURCE NOPE>") == '#FALSE ("RETURN with an explicit activation")'


@pytest.mark.parametrize("form", ["<PYCOMPILE D2>", "<PYCOMPILE-SOURCE D2>"])
def test_pycompile_honours_allow_pycode(form):
    """It generates and execs Python, so it takes the same guard as PYCODE."""
    ip = _ip()
    ip.allow_pycode = False
    pymdl.evaluate_str("<DEFINE D2 (N) <* .N 2>>", ip)
    assert err_atom_pycomp(ip, form) == "PYCODE-DISABLED"


def err_atom_pycomp(ip, s):
    from pymdl.subrs.builtins2 import canonical_args

    with pytest.raises(MDLError) as ei:
        ev(ip, s)
    return unparse(canonical_args(ip, ei.value)[0]).replace("!-ERRORS", "")


def test_the_era_compile_interface_is_untouched():
    """PYCOMPILE is deliberately BESIDE <USE "COMPILE">, not instead of it.
    That package drives the era compiler -- real PDP-10 code for the in-process
    emulator, which is what the era-compiler bars measure -- so nothing here
    reroutes it."""
    from pymdl import pymaclib

    ip = _ip()
    cat = pymaclib.catalog(ip)
    assert "COMPILE" in cat
    assert cat["COMPILE"]["entries"] == [
        "COMPILE",
        "COMPILE-GROUP",
        "FILE-COMPILE",
        "FCOMP",
        "STATUS",
    ]
    assert cat["COMPILE"]["autoload"] is False  # explicit <USE> only


# --- coverage measured against the ERA compiler's own corpus ---------------


def _era_samples():
    import os
    import sys

    tools = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import era_compiler

    return era_compiler.SAMPLES


def test_every_era_compiler_sample_compiles_and_agrees():
    """The coverage bar, measured rather than asserted.

    `tools/era_compiler.py` keeps the 14 FUNCTIONs the ERA compiler is driven
    over -- what both compiler bars prove the authentic path on.  Running the
    NATIVE compiler over the same corpus is a coverage comparison against the
    real thing instead of against an opinion about which forms matter.

    All 14 compile and answer what the interpreter answers AND what the era
    compiler is expected to produce.  Reaching that needed three fixes worth
    naming: FSUBR calls refused at compile time (AND was being mis-compiled),
    AND/OR added as short-circuiting special forms, and #DECL ENFORCED rather
    than skipped -- every sample has one and pymdl's DECL-CHECK is on by
    default.
    """
    samples = _era_samples()
    assert len(samples) >= 14
    for name, defn, call, want in samples:
        interp_ip, comp_ip = _ip(), _ip()
        pymdl.evaluate_str(defn, interp_ip)
        pymdl.evaluate_str(defn, comp_ip)
        comp_ip.setg(name, pycomp.compile_function(comp_ip, comp_ip.gval(name), name))
        assert _outcome(interp_ip, call) == want, "interpreted " + name
        assert _outcome(comp_ip, call) == want, "compiled " + name


# --- the FSUBR rule --------------------------------------------------------


def test_and_or_short_circuit_compiled():
    """AND/OR are FSUBRs AND they short-circuit, so the generic call path was
    wrong twice over: it evaluated every argument, then handed an FSUBR
    evaluated values, which the engine refuses (APPLY-OR-STACKFORM-OF-FSUBR).
    Before this they compiled to code that raised at run time."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE A1 (X) <AND .X <SETG MARK T>>>", ip)
    ip.setg("A1", pycomp.compile_function(ip, ip.gval("A1"), "A1"))
    assert ev(ip, "<A1 <>>") == "#FALSE ()"
    assert ev(ip, "<GASSIGNED? MARK>") == "#FALSE ()"  # never evaluated
    assert ev(ip, "<A1 T>") == "T"
    assert ev(ip, "<GASSIGNED? MARK>") == "T"  # now it was
    # the empty and single cases
    pymdl.evaluate_str("<DEFINE A0 () <AND>>", ip)
    pymdl.evaluate_str("<DEFINE O0 () <OR>>", ip)
    for nm, want in (("A0", "T"), ("O0", "#FALSE ()")):
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))
        assert ev(ip, "<%s>" % nm) == want


def test_a_call_to_an_fsubr_is_refused_at_compile_time():
    ip = _ip()
    pymdl.evaluate_str("<DEFINE F (X) <GDECL (WW) .X>>", ip)
    with pytest.raises(pycomp.Unsupported) as e:
        pycomp.compile_function(ip, ip.gval("F"), "F")
    assert "FSUBR" in str(e.value)


def test_the_pure_fsubrs_are_compile_time_constants():
    """FUNCTION and QUOTE are FSUBRs but PURE -- control.f_function is
    `_make_function(forms)` with no interpreter state, and <QUOTE x> IS x -- so
    they compile to the very object the interpreter would build.  That is what
    took the era-sample corpus from 13/14 to 14/14 (DBL maps a FUNCTION
    literal)."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE DBL (L) <MAPF ,LIST <FUNCTION (X) <* 2 .X>> .L>>", ip)
    ip.setg("DBL", pycomp.compile_function(ip, ip.gval("DBL"), "DBL"))
    assert ev(ip, "<DBL '(1 2 3)>") == "(2 4 6)"
    pymdl.evaluate_str("<DEFINE Q () '<+ 1 2>>", ip)
    ip.setg("Q", pycomp.compile_function(ip, ip.gval("Q"), "Q"))
    assert ev(ip, "<Q>") == "<+ 1 2>"  # unevaluated, as QUOTE gives


# --- #DECL is enforced, not skipped ---------------------------------------


def test_decls_are_enforced_by_compiled_code():
    """Every era sample carries a #DECL and pymdl's DECL-CHECK is ON by
    default, so skipping them would give a different error or none.  That is
    the era's CAREFUL-OFF behaviour, which is a setting and not the default.

    The Pattern matcher and the error shape are the interpreter's, so the
    banner is identical -- checked here rather than assumed."""
    ip = _ip()
    defn = "<DEFINE AD (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>"
    pymdl.evaluate_str(defn, ip)

    def banner(ip_, call):
        with pytest.raises(MDLError) as ei:
            ev(ip_, call)
        era = getattr(ei.value, "_era_args", None)
        assert era is not None, call
        return " ".join(unparse(a).replace("!-ERRORS", "") for a in era)

    want = banner(ip, '<AD "q">')
    assert want.startswith("TYPE-MISMATCH")

    ip2 = _ip()
    pymdl.evaluate_str(defn, ip2)
    ip2.setg("AD", pycomp.compile_function(ip2, ip2.gval("AD"), "AD"))
    assert ev(ip2, "<AD 5>") == "6"
    assert banner(ip2, '<AD "q">') == want


def test_decl_checking_off_is_honoured_by_compiled_code():
    """14.7.1's gate is `when DECL checking is on`, and compiled code consults
    the same flag the interpreter does."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE AD (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>", ip)
    ip.setg("AD", pycomp.compile_function(ip, ip.gval("AD"), "AD"))
    ip.enforce_decl = False
    # no TYPE-MISMATCH now; the + SUBR is what complains
    with pytest.raises(MDLError) as e:
        ev(ip, '<AD "q">')
    assert e.value.message != "TYPE-MISMATCH"


# --- the argument list: "OPTIONAL" and "AUX" -------------------------------


def test_optional_and_aux_bind_like_the_interpreter():
    """The measured #1 blocker on real code: 210 of 1977 Zork's 355 FUNCTIONs
    refused on "AUX" alone, and another 33 on "OPTIONAL".

    The marker tables and the per-parameter split are the INTERPRETER's
    (`eval._MARKERS`, `_MARKER_ALIAS`, `_param_parts`), so "OPT"/"EXTRA" and
    the `(X init)` form cannot drift between the two implementations."""
    cases = [
        (
            '<DEFINE O1 (A "OPTIONAL" (B 10)) <+ .A .B>>',
            ["<O1 1>", "<O1 1 2>", "<O1>", "<O1 1 2 3>"],
        ),
        ('<DEFINE A1 (A "AUX" (C 5)) <+ .A .C>>', ["<A1 1>"]),
        # initialisers are SEQUENTIAL: each sees the ones to its left
        ('<DEFINE S1 (A "AUX" (B <* .A 2>) (C <+ .B 1>)) .C>', ["<S1 5>"]),
        # the aliases
        ('<DEFINE AL (A "OPT" (B 3) "EXTRA" (C 4)) <+ .A .B .C>>', ["<AL 1>", "<AL 1 9>"]),
        # an OPTIONAL with no initialiser, supplied and not
        ('<DEFINE U1 ("OPTIONAL" (X 2)) <+ .X 1>>', ["<U1>", "<U1 5>"]),
    ]
    for defn, calls in cases:
        i_ip, c_ip = _ip(), _ip()
        pymdl.evaluate_str(defn, i_ip)
        pymdl.evaluate_str(defn, c_ip)
        nm = defn.split()[1]
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
        for call in calls:
            assert _outcome(c_ip, call) == _outcome(i_ip, call), defn + " " + call


def test_a_bare_aux_variable_is_bound_but_unassigned():
    """`eval.py` binds a bare "AUX" parameter to the UNASSIGNED sentinel, not
    to #FALSE.  Binding it to #FALSE would turn an UNASSIGNED-VARIABLE error
    into a silently wrong value, so compiled code carries the sentinel and
    guards reads of exactly those locals."""
    i_ip, c_ip = _ip(), _ip()
    defn = '<DEFINE J ("AUX" X) .X>'
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    c_ip.setg("J", pycomp.compile_function(c_ip, c_ip.gval("J"), "J"))
    assert _outcome(i_ip, "<J>") == _outcome(c_ip, "<J>")
    with pytest.raises(MDLError):
        ev(c_ip, "<J>")
    # ...and it stops being unassigned once SET
    defn2 = '<DEFINE J2 ("AUX" X) <SET X 7> .X>'
    pymdl.evaluate_str(defn2, c_ip)
    c_ip.setg("J2", pycomp.compile_function(c_ip, c_ip.gval("J2"), "J2"))
    assert ev(c_ip, "<J2>") == "7"


def test_only_possibly_unassigned_locals_are_guarded():
    """The guard is emitted for the locals that can hold the sentinel and no
    others, so an ordinary parameter read stays a bare Python local."""
    ip = _ip()
    pymdl.evaluate_str('<DEFINE G1 (A "AUX" B (C 1)) <+ .A .C>>', ip)
    src = pycomp.python_source(ip, ip.gval("G1"), "G1").src
    assert "_ckasn(interp, L_B" not in src  # B is never read
    assert "L_C" in src and "_ckasn(interp, L_C" not in src  # C is initialised
    pymdl.evaluate_str('<DEFINE G2 ("AUX" B) .B>', ip)
    src2 = pycomp.python_source(ip, ip.gval("G2"), "G2").src
    assert "_ckasn(interp, L_B" in src2


# --- the OBLIST is part of a global's identity -----------------------------


def test_the_oblist_travels_with_a_global_read():
    """A bug the 14-sample bar could not have caught, found by playing the game:
    `,LOOK!-WORDS` was compiling to `interp.gval('LOOK')`.

    `s_gval` passes `a.oblist` because the trailer is part of the ATOM's
    IDENTITY.  Zork keeps its vocabulary, rooms and objects on their own
    oblists, so dropping it read the wrong global nearly everywhere -- and
    silently, when some unrelated atom of that pname happened to exist."""
    ip = _ip()
    pymdl.evaluate_str("<SETG MYOB <MOBLIST MYOB>>", ip)
    pymdl.evaluate_str("<SETG BAR!-MYOB 9>", ip)
    pymdl.evaluate_str("<SETG BAR 4>", ip)
    pymdl.evaluate_str("<DEFINE Q () ,BAR!-MYOB>", ip)
    pymdl.evaluate_str("<DEFINE R () ,BAR>", ip)
    for nm in ("Q", "R"):
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))
    assert ev(ip, "<Q>") == "9"
    assert ev(ip, "<R>") == "4"


def test_the_oblist_travels_with_a_call():
    """The same identity rule for the operator of a call."""
    ip = _ip()
    pymdl.evaluate_str("<SETG MYOB <MOBLIST MYOB>>", ip)
    pymdl.evaluate_str("<DEFINE FN!-MYOB () 11>", ip)
    pymdl.evaluate_str("<DEFINE FN () 22>", ip)
    pymdl.evaluate_str("<DEFINE CALLER () <FN!-MYOB>>", ip)
    ip.setg("CALLER", pycomp.compile_function(ip, ip.gval("CALLER"), "CALLER"))
    assert ev(ip, "<CALLER>") == "11"


# --- <> is the shared FALSE ------------------------------------------------


def test_the_empty_form_is_the_shared_false():
    """<> is how MDL writes FALSE and `_eval_form` answers T.EMPTY_FALSE for
    it, so the compiled constant has to be that very object or <==? <> <>>
    would stop being T."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE M () <>>", ip)
    pymdl.evaluate_str("<DEFINE M2 () <==? <> <>>>", ip)
    for nm in ("M", "M2"):
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))
    assert ev(ip, "<M>") == "#FALSE ()"
    assert ev(ip, "<M2>") == "T"


# --- the CLOSED rule: what may be handed back to the interpreter -----------


def test_a_closed_fsubr_call_is_interpreted_in_place():
    """An FSUBR evaluates its arguments itself, in the caller's environment.
    The only thing a compiled caller cannot supply is its own locals -- so a
    form naming none of them evaluates identically interpreted, and the
    compiler hands the original FORM back rather than refusing.

    This is what lets 1977 Zork's TELL compile: 174 of the 181 FSUBR refusals
    measured on the game were TELL alone."""
    ip = _ip()
    pymdl.evaluate_str("<SETG W 3>", ip)
    # AND/OR/COND/UNWIND are special-formed by now; GDECL is not, and the
    # POINT is the generic path, not the example -- any plain FSUBR does
    pymdl.evaluate_str("<DEFINE C1 () <GDECL (WW) FIX>>", ip)
    ip.setg("C1", pycomp.compile_function(ip, ip.gval("C1"), "C1"))
    src = ip.gval("C1")._pycomp_source
    assert "_evalform" in src
    assert ev(ip, "<C1>") == "T"


def test_an_fsubr_call_reading_a_local_is_refused():
    """...and when the form DOES name one of our locals, it must be refused:
    interpreting it in place would resolve that name against the interpreter's
    bindings, which never received the Python local."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE C2 (X) <GDECL (WW) .X>>", ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("C2"), "C2")


def test_a_function_literal_reading_a_local_makes_it_special():
    """Zork's INVENT shape, and the divergence that the whole-game differential
    caught: it binds ANY, then MAPFs a <FUNCTION (X) ... <SET ANY T>>.

    A FUNCTION literal is applied LATER, so its `.ANY` resolves dynamically --
    against bindings that a compiled caller's Python local is not among.  This
    used to be refused (the UNSPECIAL-locals divergence, ch5); the compiler now
    declares such a local SPECIAL instead, which puts it on the control stack
    where the interpreter resolves it, so the literal and the compiled body
    agree.  That is the era's own remedy -- it is what `<SPECIAL ANY>` in the
    #DECL would have done -- applied by the compiler because it can see which
    locals need it."""
    ip = _ip()
    pymdl.evaluate_str(
        '<DEFINE IV ("AUX" (ANY <>)) <MAPF <> <FUNCTION (X) <SET ANY T>> (1 2)> .ANY>', ip
    )
    ip.setg("IV", pycomp.compile_function(ip, ip.gval("IV"), "IV"))
    assert ev(ip, "<IV>") == "T"
    # and the binding is UNWOUND: the SPECIAL does not outlive the call
    assert ev(ip, "<BOUND? ANY>") == "#FALSE ()"
    # a literal that reads NOTHING of ours still compiles
    pymdl.evaluate_str("<DEFINE IV2 (L) <MAPF ,LIST <FUNCTION (X) <* 2 .X>> .L>>", ip)
    ip.setg("IV2", pycomp.compile_function(ip, ip.gval("IV2"), "IV2"))
    assert ev(ip, "<IV2 '(1 2)>") == "(2 4)"


def test_set_of_a_computed_atom_compiles():
    """`<SET <form> v>` -- the name is computed, so the assignment is made at
    run time.  The exact mirror of the computed LVAL (`.<form>`), which pycomp
    had all along; the SET half was simply never written, and 6 MDLLIB
    FUNCTIONs refused for want of it (QUOTER, MCREATE, MPOP, MREPL, CUREDIT,
    ABUNCH).

    Asked of the ERA compiler before it was built (tools/era_refusals.py,
    probe SETCOMP): the era compiled the shape and kept the interpreted
    answer, so this was our limitation rather than a semantic it shared.

    Every case is asserted against the INTERPRETED answer of the same source,
    error included."""
    ip = _ip()
    # the library's own shape: a callee assigns a variable it was handed
    pymdl.evaluate_str("<DEFINE PSG (A) <SET .A 5>>", ip)
    assert ev(ip, "<PROG ((QQ 0)) <PSG QQ> .QQ>") == "5"
    ip.setg("PSG", pycomp.compile_function(ip, ip.gval("PSG"), "PSG"))
    assert ev(ip, "<PROG ((QQ 0)) <PSG QQ> .QQ>") == "5"
    # ch10: a SET's value is the value set
    assert ev(ip, "<PROG ((QQ 0)) <PSG QQ>>") == "5"
    # the name is READ EACH CALL, not frozen when the function was compiled
    assert ev(ip, "<PROG ((M 0) (N 0)) <PSG M> <PSG N> (.M .N)>") == "(5 5)"
    # a non-ATOM gets the interpreter's own banner, because the assignment
    # goes through the SUBR rather than through a second copy of its checks
    pymdl.evaluate_str("<DEFINE PB () <SET 5 1>>", ip)
    ip.setg("PB", pycomp.compile_function(ip, ip.gval("PB"), "PB"))
    with pytest.raises(MDLError) as e:
        pymdl.evaluate_str("<PB>", ip)
    assert e.value.message == "FIRST-ARG-WRONG-TYPE"


def test_unwind_compiles_and_runs_its_cleanup_only_on_an_exit():
    """<UNWIND normal cleanup> (16.6): the cleanup runs ONLY on a non-local
    exit out of `normal`, and is skipped on a normal return.

    An FSUBR, which the generic call path cannot take -- but a Python
    try/except IS this shape, and the bare `raise` after the cleanup is the
    rest of the semantic.  Matched to the interpreter's own errctl.f_unwind,
    BaseException included: compiled code running cleanups on a different set
    of exits than the interpreter would be a divergence in exactly the
    construct whose job is to be dependable.

    What got PRINTED is asserted, not just the value -- it is the only
    evidence a cleanup ran at all, and a version that ran the cleanup always
    would pass a value-only test on every one of these cases.

    The era compiler was asked first (era_refusals.py, probe FSUBRU) and
    compiled the shape keeping the answer.  Taking that measurement needed
    the emulator to service IUNWIN/POPUNW/UNWIN2; until it did, this bucket
    looked like an emulator limit rather than ours."""
    ip = _ip()

    def run(call):
        import io as _io

        ip.out = _io.StringIO()
        try:
            val = unparse(pymdl.evaluate_str(call, ip))
        except MDLError as e:
            val = e.message
        return val, ip.out.getvalue()

    def both(defn, call):
        atom = pymdl.evaluate_str(defn, ip)
        interpreted = run(call)
        ip.setg(atom.name, pycomp.compile_function(ip, ip.gval(atom.name, atom.oblist), atom.name))
        return interpreted, run(call)

    # a normal return: the value, and the cleanup does NOT run
    i, c = both('<DEFINE PU (C) <UNWIND <+ .C 1> <PRINC "CLEAN">>>', "<PU 2>")
    assert i == c == ("3", "")
    # an exit through it: the cleanup runs AND the error still gets out
    i, c = both('<DEFINE PE (L) <UNWIND <NTH .L 9> <PRINC "CLEAN">>>', "<PE '(1 2)>")
    assert i == c == ("OUT-OF-BOUNDS", "CLEAN")
    # nested: innermost cleanup first
    i, c = both(
        '<DEFINE PN (L) <UNWIND <UNWIND <NTH .L 9> <PRINC "IN">> <PRINC "OUT">>>',
        "<PN '(1 2)>",
    )
    assert i == c == ("OUT-OF-BOUNDS", "INOUT")
    # argcheck gives UNWIND two forms and the second is not optional here
    pymdl.evaluate_str("<DEFINE PA (L) <UNWIND <LENGTH .L>>>", ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("PA"), "PA")


def test_dynamic_transfers_and_sequential_special_binding():
    """The last coverage round, three mechanisms:

    DYNAMIC TRANSFER TARGETS.  `<RETURN <> .KSTAR>` where KSTAR is an
    activation an INTERPRETED caller bound (GETKSTAR1, MEDIT, PCOMP,
    CTRL-F-HANDLER, IRERROR): resolved at run time and raised through the
    interpreter's own RETURN/AGAIN, unwinding through our frames to wherever
    it belongs.

    SEQUENTIAL SPECIAL BINDING.  Each SPECIAL is pushed AS ITS PARAMETER IS
    BOUND, the interpreter's 9.2 order, so a later initialiser that reads an
    earlier SPECIAL through the interpreter works: EDIT's
    `(WHERE <LLOC EDIT-ITEM>)`, FILE-ASSEMBLE's `<ASSIGNED? OUTFIL>` in a
    later default, GROUP-DUMP's `<ASSIGNED? NM>` in an AUX initialiser (the
    arglist is scanned for promotion too, not just the body).

    PROG/REPEAT ACTIVATION PUBLICATION.  MEND1 stores its loop activation in
    a <SPECIAL ACTIVATION> so other functions can AGAIN into the debugger's
    loop; the same _pubact machinery the FUNCTION level uses, one level down,
    dying with the loop."""
    ip = _ip()
    # dynamic RETURN to a free activation bound by an interpreted caller
    pymdl.evaluate_str("<DEFINE CALLER () <PROG KSTAR () <* 3 <GK>>>>", ip)
    pymdl.evaluate_str("<DEFINE GK () <RETURN 7 .KSTAR> 0>", ip)
    ip.setg("GK", pycomp.compile_function(ip, ip.gval("GK"), "GK"))
    assert ev(ip, "<CALLER>") == "7"  # NOT 21: the transfer skips the *3
    # dynamic AGAIN, the CTRL-F-HANDLER shape
    pymdl.evaluate_str(
        '<DEFINE DRIVER ("AUX" (N 0)) <PROG THIS-LEVEL () <SET N <+ .N 1>> '
        "<COND (<L? .N 3> <CF>)> .N>>",
        ip,
    )
    pymdl.evaluate_str("<DEFINE CF () <AGAIN .THIS-LEVEL>>", ip)
    ip.setg("CF", pycomp.compile_function(ip, ip.gval("CF"), "CF"))
    assert ev(ip, "<DRIVER>") == "3"
    # an unbound target gives the interpreter's own banner
    pymdl.evaluate_str("<DEFINE UB () <RETURN 1 .NOSUCH> 0>", ip)
    ip.setg("UB", pycomp.compile_function(ip, ip.gval("UB"), "UB"))
    with pytest.raises(Unbound):
        pymdl.evaluate_str("<UB>", ip)
    # a binding SUBR in a LATER INITIALISER, assigned and not
    pymdl.evaluate_str(
        '<DEFINE GD ("OPTIONAL" NM "AUX" (NAM <COND (<ASSIGNED? NM> .NM) (T 0)>)) .NAM>',
        ip,
    )
    ip.setg("GD", pycomp.compile_function(ip, ip.gval("GD"), "GD"))
    assert ev(ip, "<GD 5>") == "5"
    assert ev(ip, "<GD>") == "0"
    # LLOC of a SPECIAL bound two entries up, read AND written through
    pymdl.evaluate_str(
        '<DEFINE E2 ("AUX" (X 3) (W <LLOC X>)) #DECL ((X) <SPECIAL FIX>) <SETLOC .W 9> .X>',
        ip,
    )
    ip.setg("E2", pycomp.compile_function(ip, ip.gval("E2"), "E2"))
    assert ev(ip, "<E2>") == "9"
    # MEND1's shape: the loop activation stored in a SPECIAL, a callee
    # AGAINing into the compiled loop.  ,N is RESET before each run -- an
    # earlier probe left it stale across the interpreted and compiled runs
    # and reported a divergence that was the probe's own.
    pymdl.evaluate_str('<DEFINE STEP ("AUX" (RL .REP-LOOP)) <COND (<L? ,N 3> <AGAIN .RL>)>>', ip)
    pymdl.evaluate_str(
        '<DEFINE M1 ("AUX" (REP-LOOP <>)) #DECL ((REP-LOOP) <SPECIAL ANY>) '
        "<REPEAT LOOP () <SET REP-LOOP .LOOP> <SETG N <+ ,N 1>> <STEP> <RETURN ,N>>>",
        ip,
    )
    pymdl.evaluate_str("<SETG N 0>", ip)
    assert ev(ip, "<M1>") == "3"
    ip.setg("M1", pycomp.compile_function(ip, ip.gval("M1"), "M1"))
    pymdl.evaluate_str("<SETG N 0>", ip)
    assert ev(ip, "<M1>") == "3"
    # a stored PROG activation DIES with its loop
    pymdl.evaluate_str("<SETG KP <>>", ip)
    pymdl.evaluate_str(
        "<DEFINE PD () <REPEAT UP ((I 0)) <SETG KP .UP> <RETURN 1>> <LEGAL? ,KP>>", ip
    )
    ip.setg("PD", pycomp.compile_function(ip, ip.gval("PD"), "PD"))
    assert ev(ip, "<PD>") == "#FALSE ()"
    assert ev(ip, "<LEGAL? ,KP>") == "#FALSE ()"


def test_a_literal_can_return_to_a_published_function_activation():
    """FEATURE?'s shape, 11 MDLLIB refusals: a FUNCTION literal, applied later
    by MAPF *in the interpreter*, does `<RETURN T .F>` to the compiled
    FUNCTION's own named activation.

    The activation is PUBLISHED: a real interpreter ACTIVATION bound under the
    name (pycomp._pubact), so the interpreted literal's RETURN resolves `.F`
    and raises the interpreter's own transfer, which the compiled wrapper
    catches.  Compiled `<RETURN v .F>` sites still resolve statically."""
    ip = _ip()
    pymdl.evaluate_str(
        '<DEFINE PF F ("TUPLE" FOO) <MAPF <> <FUNCTION (X) '
        "<COND (<==? .X 3> <RETURN T .F>)>> .FOO> <>>",
        ip,
    )
    ip.setg("PF", pycomp.compile_function(ip, ip.gval("PF"), "PF"))
    assert ev(ip, "<PF 1 2 3>") == "T"
    assert ev(ip, "<PF 1 2>") == "#FALSE ()"
    # AGAIN through the published activation re-enters the body
    pymdl.evaluate_str(
        '<DEFINE PG G ("AUX" (N 0)) <SET N <+ .N 1>> <MAPF <> <FUNCTION (X) '
        "<COND (<AND <==? .X 1> <L? .N 3>> <AGAIN .G>)>> (1)> .N>",
        ip,
    )
    ip.setg("PG", pycomp.compile_function(ip, ip.gval("PG"), "PG"))
    assert ev(ip, "<PG>") == "3"
    # the activation as a VALUE handed to an interpreted callee
    pymdl.evaluate_str("<DEFINE THROWER (A) <RETURN 77 .A>>", ip)
    pymdl.evaluate_str("<DEFINE PH H () <THROWER .H> 5>", ip)
    ip.setg("PH", pycomp.compile_function(ip, ip.gval("PH"), "PH"))
    assert ev(ip, "<PH>") == "77"
    # a stored activation DIES with the call (16.2's LEGAL?), as interpreted
    pymdl.evaluate_str("<SETG KEEP <>>", ip)
    pymdl.evaluate_str(
        "<DEFINE PD D () <MAPF <> <FUNCTION (X) <SETG KEEP .D>> (1)> <LEGAL? ,KEEP>>", ip
    )
    ip.setg("PD", pycomp.compile_function(ip, ip.gval("PD"), "PD"))
    assert ev(ip, "<PD>") == "T"
    assert ev(ip, "<LEGAL? ,KEEP>") == "#FALSE ()"
    # static and published transfers coexisting on one activation
    pymdl.evaluate_str(
        "<DEFINE PM M (X) <COND (<==? .X 1> <RETURN 9 .M>)> <MAPF <> <FUNCTION (Y) "
        "<COND (<==? .Y .X> <RETURN 8 .M>)>> (5)> 0>",
        ip,
    )
    ip.setg("PM", pycomp.compile_function(ip, ip.gval("PM"), "PM"))
    assert ev(ip, "<PM 1>") == "9"
    assert ev(ip, "<PM 5>") == "8"
    assert ev(ip, "<PM 2>") == "0"


def test_a_literal_bare_return_behaves_as_interpreted_not_as_intended():
    """MEASURED before it was allowed: a FUNCTION application HIDES LPROG, so
    a literal's bare `<RETURN 99>` is NOT-IN-PROG interpreted even with the
    binder's PROG right there -- the transfer never reaches the enclosing
    scope, compiled or not.  That is what makes compiling the enclosing
    function SAFE (critic.mud's BAD-DECL?): the literal's behaviour is the
    interpreter's own in both worlds, wrong-looking as it is.

    A QUOTEd form's bare RETURN still refuses -- EVAL hides nothing, so
    interpreted-us would supply an LPROG the compiled body does not."""
    ip = _ip()
    pymdl.evaluate_str(
        "<DEFINE BD (L) <PROG () <MAPF <> <FUNCTION (X) <COND (<==? .X 2> <RETURN 99>)>> .L> 5>>",
        ip,
    )
    with pytest.raises(MDLError) as e:
        pymdl.evaluate_str("<BD (1 2)>", ip)  # interpreted FIRST: the answer to match
    assert e.value.message == "NOT-IN-PROG"
    ip.setg("BD", pycomp.compile_function(ip, ip.gval("BD"), "BD"))
    with pytest.raises(MDLError) as e:
        pymdl.evaluate_str("<BD (1 2)>", ip)
    assert e.value.message == "NOT-IN-PROG"
    assert ev(ip, "<BD (1 3)>") == "5"
    # a bare RETURN the literal's OWN PROG resolves works in both worlds
    pymdl.evaluate_str(
        "<DEFINE OP (L) <MAPF ,LIST <FUNCTION (X) <PROG () "
        "<COND (<==? .X 2> <RETURN 9>)> .X>> .L>>",
        ip,
    )
    ip.setg("OP", pycomp.compile_function(ip, ip.gval("OP"), "OP"))
    assert ev(ip, "<OP (1 2 3)>") == "(1 9 3)"
    # QUOTEd: still refused
    pymdl.evaluate_str("<DEFINE QR (L) <PROG () <EVAL '<RETURN 9>> 5>>", ip)
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("QR"), "QR")
    # an inner named REPEAT read by a literal is PUBLISHED too (the same
    # _pubact machinery, at PROG level), so this COMPILES now -- pinned as
    # refused until 2026-09-02
    pymdl.evaluate_str(
        "<DEFINE IT (L) <REPEAT UP ((I 0)) <MAPF <> <FUNCTION (X) <RETURN .X .UP>> .L>>>",
        ip,
    )
    ip.setg("IT", pycomp.compile_function(ip, ip.gval("IT"), "IT"))
    assert ev(ip, "<IT (7)>") == "7"
    # a FREE activation name: the transfer unwinds THROUGH the compiled frame
    pymdl.evaluate_str("<DEFINE CALLER () <PROG OUTER () <MID>>>", ip)
    pymdl.evaluate_str("<DEFINE MID () <MAPF <> <FUNCTION (X) <RETURN 42 .OUTER>> (1)>>", ip)
    ip.setg("MID", pycomp.compile_function(ip, ip.gval("MID"), "MID"))
    assert ev(ip, "<CALLER>") == "42"
    # ...even when the compiled frame it unwinds through has a PUBLISHED
    # activation of its own: MID2's wrapper must pass a transfer aimed at
    # CALLER2's activation onward, not claim it.  Found by mutation -- a
    # wrapper that claimed EVERY ReturnTransfer answered 42 from MID2 (so
    # CALLER2 printed 42 too) and every earlier case still passed.
    pymdl.evaluate_str("<DEFINE CALLER2 () <PROG OUTER2 () <* 2 <MID2>>>>", ip)
    pymdl.evaluate_str(
        "<DEFINE MID2 M2 () <MAPF <> <FUNCTION (X) <RETURN 42 .OUTER2>> (1)> <RETURN 5 .M2>>",
        ip,
    )
    ip.setg("MID2", pycomp.compile_function(ip, ip.gval("MID2"), "MID2"))
    assert ev(ip, "<CALLER2>") == "42"  # NOT 84: the transfer skips MID2


def test_a_computed_head_compiles_with_interpreter_dispatch():
    """`<.N .ML>` -- the head is worked out at RUN TIME (mend.mud's
    MON-LIST-GC renumbers a monitor VECTOR exactly this way).

    The head expression is compiled; the ARGUMENT FORMS are handed to the
    interpreter's own `eval.apply` UNEVALUATED, because the evaluation
    discipline depends on what the head turns out to be -- a SUBR evaluates
    them, a FIX indexes, an APPLYTYPE does whatever it registered.  Which is
    why the arg forms' locals get the SPECIAL promotion a FUNCTION literal's
    do, and why the OUT-OF-BOUNDS banner below is the interpreter's own.

    Era-verified first (era_refusals.py, probe COMPHEAD): DONE, same answer."""
    ip = _ip()
    # MON-LIST-GC's own shape: an LVAL index into a local structure
    pymdl.evaluate_str('<DEFINE P1 ("AUX" (N 2) (ML \'![10 20 30])) <.N .ML>>', ip)
    ip.setg("P1", pycomp.compile_function(ip, ip.gval("P1"), "P1"))
    assert ev(ip, "<P1>") == "20"
    # a head computed from a structure, applied to a local
    pymdl.evaluate_str("<DEFINE P2 (F X) <<1 .F> .X 1>>", ip)
    ip.setg("P2", pycomp.compile_function(ip, ip.gval("P2"), "P2"))
    assert ev(ip, "<P2 (,+) 5>") == "6"
    assert ev(ip, "<P2 (,-) 5>") == "4"
    # THE LOAD-BEARING CASE, found by mutation: pre-evaluating the argument
    # forms passed every test above (a SUBR head and a FIX head evaluate them
    # anyway).  Only a QUOTEd-parameter FUNCTION reached through the computed
    # head tells the two designs apart -- it must receive the FORM, and a
    # version of _applyhead that pre-evaluated handed it 3 instead.
    pymdl.evaluate_str("<SETG QF <FUNCTION ('A) .A>>", ip)
    pymdl.evaluate_str("<DEFINE P5 (F) <<1 .F> <+ 1 2>>>", ip)
    ip.setg("P5", pycomp.compile_function(ip, ip.gval("P5"), "P5"))
    assert ev(ip, "<P5 (,QF)>") == "<+ 1 2>"
    # the banner is the interpreter's, not a re-implementation's
    pymdl.evaluate_str('<DEFINE P3 ("AUX" (N 9) (ML \'(1 2))) <.N .ML>>', ip)
    ip.setg("P3", pycomp.compile_function(ip, ip.gval("P3"), "P3"))
    with pytest.raises(MDLError) as e:
        pymdl.evaluate_str("<P3>", ip)
    assert e.value.message == "OUT-OF-BOUNDS"


def test_a_named_function_activation_compiles():
    """10.2: an ATOM before the argument list names the FUNCTION's own
    activation, so a RETURN or AGAIN anywhere in the body can target the
    FUNCTION itself -- `<DEFINE CONVERT-RSUBR EXIT (...)>` with `<RETURN <>
    .EXIT>`, MINIT, UNLINK, the whole "RETURN outside a compiled PROG" bucket.

    The tag is registered BY NAME and is deliberately NOT pushed onto `tags`.
    A first version pushed it, which made a BARE <RETURN v> in the body
    resolve to it as tags[-1] -- and `<DEFINE FB ACT (X) <RETURN 9>>` then
    answered 9 where this interpreter says NOT-IN-PROG.  The unnamed case is
    asserted here for that reason."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE PN EXIT (X) <COND (<==? .X 1> <RETURN 99 .EXIT>)> 5>", ip)
    ip.setg("PN", pycomp.compile_function(ip, ip.gval("PN"), "PN"))
    assert ev(ip, "<PN 1>") == "99"
    assert ev(ip, "<PN 2>") == "5"
    pymdl.evaluate_str(
        '<DEFINE PA ACT ("AUX" (N 0)) <SET N <+ .N 1>> <COND (<L? .N 3> <AGAIN .ACT>)> .N>',
        ip,
    )
    ip.setg("PA", pycomp.compile_function(ip, ip.gval("PA"), "PA"))
    assert ev(ip, "<PA>") == "3"
    # an inner REPEAT, and an inner PROG, each returning past itself
    pymdl.evaluate_str(
        "<DEFINE PX EXIT () <REPEAT ((I 0)) <COND (<==? .I 2> <RETURN 42 .EXIT>)> "
        "<SET I <+ .I 1>>> 7>",
        ip,
    )
    ip.setg("PX", pycomp.compile_function(ip, ip.gval("PX"), "PX"))
    assert ev(ip, "<PX>") == "42"
    pymdl.evaluate_str("<DEFINE PW EXIT () <PROG () <RETURN 3 .EXIT>> 5>", ip)
    ip.setg("PW", pycomp.compile_function(ip, ip.gval("PW"), "PW"))
    assert ev(ip, "<PW>") == "3"
    # UNNAMED: the interpreter refuses it, so the compiler must too
    pymdl.evaluate_str("<DEFINE PB (X) <COND (<==? .X 1> <RETURN 99>)> 5>", ip)
    with pytest.raises(MDLError) as e:
        pymdl.evaluate_str("<PB 1>", ip)
    assert e.value.message == "NOT-IN-PROG"
    with pytest.raises(pycomp.Unsupported):
        pycomp.compile_function(ip, ip.gval("PB"), "PB")


def test_a_bound_outchan_is_special_because_princ_reads_it_implicitly(tmp_path):
    """A FUNCTION that BINDS OUTCHAN redirects every unqualified <PRINC> in its
    dynamic extent -- the I/O SUBRs read `,OUTCHAN` themselves, so no form
    NAMES it and the promotion scan cannot see it.  Left UNSPECIAL, the
    compiled body writes to the AMBIENT channel instead of the one it bound.

    libmud's WRITE-PACKAGE is exactly this shape, and the failure had no error
    anywhere near the cause: it ran to completion, wrote NOTHING to the
    library, and a later <USE> answered PACKAGE NOT-FOUND."""
    ip = _ip()
    ip._file_root = str(tmp_path)
    pymdl.evaluate_str('<DEFINE W (OUTCHAN) <PRINC "written"> <CLOSE .OUTCHAN> T>', ip)
    ip.setg("W", pycomp.compile_function(ip, ip.gval("W"), "W"))
    assert ev(ip, '<W <OPEN "PRINT" "OUT" "TXT" "DSK">>') == "T"
    assert (tmp_path / "out.txt").read_text() == "written"


def test_a_named_prog_or_repeat_activation_compiles():
    """10.2: an ATOM before the binding list NAMES the activation, so a RETURN
    or AGAIN can target THAT loop rather than the innermost one.

    pdump.mud's BINSRCH is the shape and the reason: an inner `<REPEAT ()>`
    whose `<RETURN <> .UP>` exits the OUTER one.  pycomp read the name as the
    binding list and refused with "binding list" -- a message about something
    that was not there.  The era compiler was asked first (era_refusals.py,
    probe NAMEDREP): DONE, answer matching interpreted.

    Resolved STATICALLY -- compiled code publishes no ACTIVATION object, so
    the only activations it can name are ones it made itself.  Which is also
    why `.UP` as a VALUE is still refused: there is a Python object() behind
    it, not an MDL ACTIVATION, and handing that out would be a lie."""
    ip = _ip()
    # a RETURN naming its own loop
    pymdl.evaluate_str(
        "<DEFINE PNR (N) <REPEAT UP ((I 0)) <COND (<==? .I .N> <RETURN .I .UP>)> "
        "<SET I <+ .I 1>>>>",
        ip,
    )
    ip.setg("PNR", pycomp.compile_function(ip, ip.gval("PNR"), "PNR"))
    assert ev(ip, "<PNR 3>") == "3"
    assert ev(ip, "<PNR 0>") == "0"
    # BINSRCH's actual shape: an INNER loop returning to the OUTER activation
    pymdl.evaluate_str(
        "<DEFINE PN2 (N) <REPEAT UP ((I 0)) <REPEAT ((J 0)) "
        "<COND (<==? .I .N> <RETURN .I .UP>)> <RETURN .J>> <SET I <+ .I 1>>>>",
        ip,
    )
    ip.setg("PN2", pycomp.compile_function(ip, ip.gval("PN2"), "PN2"))
    assert ev(ip, "<PN2 4>") == "4"
    # AGAIN naming an activation, on a PROG rather than a REPEAT
    pymdl.evaluate_str(
        "<DEFINE PNA () <PROG TOP ((N 0)) <SET N <+ .N 1>> <COND (<L? .N 3> <AGAIN .TOP>)> .N>>",
        ip,
    )
    ip.setg("PNA", pycomp.compile_function(ip, ip.gval("PNA"), "PNA"))
    assert ev(ip, "<PNA>") == "3"
    # an inner activation of the SAME NAME shadows the outer, as interpreted
    pymdl.evaluate_str(
        "<DEFINE PSH () <REPEAT UP ((I 0)) <REPEAT UP ((J 0)) <RETURN 9 .UP>> <RETURN .I .UP>>>",
        ip,
    )
    assert ev(ip, "<PSH>") == "0"  # interpreted: the INNER UP is returned from
    ip.setg("PSH", pycomp.compile_function(ip, ip.gval("PSH"), "PSH"))
    assert ev(ip, "<PSH>") == "0"
    # the activation IS a value now: reading `.UP` publishes it and the
    # binding holds a REAL ACTIVATION (pinned as refused until 2026-09-02,
    # when PROG-level publication landed)
    pymdl.evaluate_str("<DEFINE PAV () <PROG UP () <TYPE .UP>>>", ip)
    ip.setg("PAV", pycomp.compile_function(ip, ip.gval("PAV"), "PAV"))
    assert ev(ip, "<PAV>") == "ACTIVATION"


def test_lval_and_set_in_another_environment_compile():
    """9.7.1's `<LVAL atom env>` and `<SET atom value env>`: read and write a
    binding in ANOTHER environment -- a FRAME, an ACTIVATION, or a PROCESS
    (20.9).  mend.mud reads and sets a halted process's variables that way
    (`<LVAL HALT ,MEND-PROCESS>`), debugr.mud reads its resumer's.

    Both refused with "LVAL/SET of a non-ATOM", which named the wrong thing:
    the atom is right there, it was the ENV argument that was unhandled.  The
    era compiler was asked first (era_refusals.py, probe LVALENV) and compiled
    it with the interpreted answer.

    The oblist case is the one worth having: the ATOM is emitted as a
    CONSTANT, not rebuilt from its pname, because two atoms sharing a pname on
    different oblists are DIFFERENT VARIABLES (env._lkey) -- and the library's
    own case is `QUICK-RUN!-IEDIT`, not `QUICK-RUN`."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE RD (E) <LVAL QQQ .E>>", ip)
    pymdl.evaluate_str("<DEFINE HOLD A (QQQ) <RD .A>>", ip)
    assert ev(ip, "<HOLD 7>") == "7"
    ip.setg("RD", pycomp.compile_function(ip, ip.gval("RD"), "RD"))
    assert ev(ip, "<HOLD 7>") == "7"
    # the WRITE half, and a SET's value is the value set
    pymdl.evaluate_str("<DEFINE WR (E) <SET QQQ 99 .E>>", ip)
    pymdl.evaluate_str("<DEFINE HOLD2 A (QQQ) <WR .A> .QQQ>", ip)
    assert ev(ip, "<HOLD2 0>") == "99"
    ip.setg("WR", pycomp.compile_function(ip, ip.gval("WR"), "WR"))
    assert ev(ip, "<HOLD2 0>") == "99"
    # a name on ANOTHER OBLIST is another variable, and stays so compiled
    pymdl.evaluate_str("<SETG OB <MOBLIST FOO>>", ip)
    pymdl.evaluate_str("<DEFINE RDQ (E) <LVAL QR!-FOO .E>>", ip)
    pymdl.evaluate_str("<DEFINE HOLDQ A (QR!-FOO) <RDQ .A>>", ip)
    ip.setg("RDQ", pycomp.compile_function(ip, ip.gval("RDQ"), "RDQ"))
    assert ev(ip, "<HOLDQ 42>") == "42"
    pymdl.evaluate_str("<DEFINE RDBARE (E) <LVAL QR .E>>", ip)
    ip.setg("RDBARE", pycomp.compile_function(ip, ip.gval("RDBARE"), "RDBARE"))
    pymdl.evaluate_str("<DEFINE HOLDB A (QR!-FOO) <RDBARE .A>>", ip)
    with pytest.raises(Unbound):
        pymdl.evaluate_str("<HOLDB 42>", ip)


def test_naming_a_local_to_a_binding_subr_makes_it_special():
    """<ASSIGNED? X>, <BOUND? X>, <UNASSIGN X> and friends address a variable BY
    NAME through the interpreter's binding stacks.  A compiled local is a Python
    local and is on no stack, so <ASSIGNED? X> answered #FALSE where interpreted
    it answers T -- caught by the differential harness, not by inspection.

    Same invisibility as a FUNCTION literal's `.X`, so the same remedy: the
    compiler declares such a local SPECIAL, which puts it on the stack these
    SUBRs read.  Each case is asserted against the INTERPRETED answer, and the
    UNASSIGNED one is the load-bearing half -- promotion has to bind it
    unassigned, not merely bind it."""
    ip = _ip()
    for defn, call, want in (
        ('<DEFINE B1 ("OPTIONAL" X) <ASSIGNED? X>>', "<B1>", "#FALSE ()"),
        ('<DEFINE B1B ("OPTIONAL" X) <ASSIGNED? X>>', "<B1B 1>", "T"),
        ("<DEFINE B2 (N) <BOUND? N>>", "<B2 1>", "T"),
        ('<DEFINE B3 ("AUX" (X 1)) <UNASSIGN X> <ASSIGNED? X>>', "<B3>", "#FALSE ()"),
    ):
        nm = defn.split()[1]
        pymdl.evaluate_str(defn, ip)
        assert ev(ip, call) == want  # interpreted first: the answer to match
        ip.setg(nm, pycomp.compile_function(ip, ip.gval(nm), nm))
        assert ev(ip, call) == want
    # ... and none of those bindings outlived their call
    assert ev(ip, "<BOUND? X>") == "#FALSE ()"
    # a binding SUBR naming something we do NOT bind is fine
    pymdl.evaluate_str("<DEFINE B4 () <GASSIGNED? NOPE>>", ip)
    ip.setg("B4", pycomp.compile_function(ip, ip.gval("B4"), "B4"))
    assert ev(ip, "<B4>") == "#FALSE ()"


# --- a #DECL inside a PROG/REPEAT body -------------------------------------


def test_a_prog_body_decl_is_a_declaration_not_a_value():
    """A DECL object in a PROG body is a DECLARATION, as `control._run_prog`
    treats it.  Compiling it as a value sent it to `structure()`, which refused
    it as a "retyped LIST literal" -- so 7 of Zork's FUNCTIONs refused for a
    reason naming the wrong thing entirely."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE PD (N) <PROG ((X .N)) #DECL ((X) FIX) <+ .X 1>>>", ip)
    ip.setg("PD", pycomp.compile_function(ip, ip.gval("PD"), "PD"))
    assert ev(ip, "<PD 4>") == "5"


def test_a_prog_binding_is_not_decl_checked_but_a_set_is():
    """The asymmetry, measured against the interpreter rather than assumed:

        <PROG (SLEN) #DECL ((SLEN) FIX) 1>            -> 1, no error
        <PROG ((X 1)) #DECL ((X) FIX) <SET X "a">>    -> TYPE-MISMATCH

    Checking the BINDING at entry (my first attempt) broke Zork's LEX, which
    binds a bare SLEN DECLed FIX -- caught by the whole-game differential."""
    cases = [
        "<DEFINE B1 () <PROG (SLEN) #DECL ((SLEN) FIX) 1>>",
        '<DEFINE B2 () <PROG ((X 1)) #DECL ((X) FIX) <SET X "a"> .X>>',
        "<DEFINE B3 () <PROG ((X 1)) #DECL ((X) FIX) <SET X 2> .X>>",
        # the FUNCTION's own #DECL governs a SET of a parameter too
        '<DEFINE B4 (N) #DECL ((N) FIX) <SET N "a"> .N>',
    ]
    for defn in cases:
        nm = defn.split()[1]
        i_ip, c_ip = _ip(), _ip()
        pymdl.evaluate_str(defn, i_ip)
        pymdl.evaluate_str(defn, c_ip)
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
        assert _outcome(c_ip, "<%s>" % nm) == _outcome(i_ip, "<%s>" % nm), defn


# --- ,.X : a GVAL whose ATOM is computed -----------------------------------


def test_a_computed_gval_reads_the_atom_at_run_time():
    """`,.FN` is <GVAL <LVAL FN>>.  Zork's DA and FIND-ROOM look a global up by
    a name they were handed."""
    i_ip, c_ip = _ip(), _ip()
    defn = "<DEFINE CG (A) ,.A>"
    for ip in (i_ip, c_ip):
        pymdl.evaluate_str("<SETG TARGET 42>", ip)
        pymdl.evaluate_str(defn, ip)
    c_ip.setg("CG", pycomp.compile_function(c_ip, c_ip.gval("CG"), "CG"))
    assert ev(c_ip, "<CG TARGET>") == "42"
    # a non-ATOM gets the SUBR's own banner, not a Python error
    assert _outcome(c_ip, "<CG 5>") == _outcome(i_ip, "<CG 5>")


# --- the "TUPLE" argument-list marker --------------------------------------

TUPLE_CASES = [
    ('<DEFINE TP (A "TUPLE" T) <LENGTH .T>>', "TP", ["<TP 1>", "<TP 1 2 3>", "<TP>"]),
    ('<DEFINE TS ("TUPLE" T) <+ !.T>>', "TS", ["<TS 1 2 3>", "<TS>"]),
    # OPTIONAL absorbs first, then "TUPLE" takes what is left
    (
        '<DEFINE TO (A "OPTIONAL" (B 9) "TUPLE" T) (.A .B <LENGTH .T>)>',
        "TO",
        ["<TO 1>", "<TO 1 2>", "<TO 1 2 3 4>"],
    ),
    ('<DEFINE TT ("TUPLE" T) <TYPE .T>>', "TT", ["<TT 1 2>"]),
    ('<DEFINE TL ("TUPLE" T) <LEGAL? .T>>', "TL", ["<TL 1 2>"]),
    # "TUPLE" then "AUX"
    ('<DEFINE TA ("TUPLE" T "AUX" (N 3)) <+ <LENGTH .T> .N>>', "TA", ["<TA 1 2>"]),
]


@pytest.mark.parametrize("defn,name,calls", TUPLE_CASES, ids=[c[1] for c in TUPLE_CASES])
def test_tuple_parameter_agrees_with_interpreted(defn, name, calls):
    """9.2's "TUPLE": the remaining arguments as a TUPLE.  Built through the
    interpreter's own `eval._stack_tuple`, so 9.2.1's storage rule is shared --
    the TUPLE is a VIEW of tuple-stack words, and the compiled body runs under
    a try/finally that pops the stack pointer and marks its activation dead."""
    i_ip, c_ip = _ip(), _ip()
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    c_ip.setg(name, pycomp.compile_function(c_ip, c_ip.gval(name), name))
    for call in calls:
        assert _outcome(c_ip, call) == _outcome(i_ip, call), call


# --- FREE variables: read and written through the binding stack ------------


def test_a_free_lval_reads_the_dynamic_binding():
    """A variable this FUNCTION does not bind has no Python local to be, so it
    is read at run time from the interpreter's binding stack -- which is what
    interpreted code does, and what the era compiler does for a SPECIAL.

    Refusing these was over-strict, and the cost showed only on a corpus
    WRITTEN to be compiled: 131 of mdllib's 386 FUNCTIONs refused on this alone
    (.OBLIST, .OUTCHAN, .FAMILY), against 4 in Zork."""
    i_ip, c_ip = _ip(), _ip()
    defn = "<DEFINE FR () .FREEV>"
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    c_ip.setg("FR", pycomp.compile_function(c_ip, c_ip.gval("FR"), "FR"))
    for call in ("<PROG ((FREEV 7)) <FR>>", "<FR>"):
        assert _outcome(c_ip, call) == _outcome(i_ip, call), call


def test_a_free_set_assigns_the_dynamic_binding():
    i_ip, c_ip = _ip(), _ip()
    defn = "<DEFINE FW () <SET FREEW 3>>"
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    c_ip.setg("FW", pycomp.compile_function(c_ip, c_ip.gval("FW"), "FW"))
    call = "<PROG ((FREEW 0)) <FW> .FREEW>"
    assert _outcome(c_ip, call) == _outcome(i_ip, call) == "3"


def test_a_compiled_binders_local_is_still_invisible_to_a_free_read():
    """The boundary, pinned as a DECISION rather than left as a surprise.

    ch5: an UNSPECIAL local is "available only to the RSUBR in which [it is]
    declared".  So when the BINDER is compiled, its parameter is a Python local
    and a free `.XV` elsewhere does not find it -- interpreted gives 5, compiled
    gives UNBOUND-VARIABLE.  Era-correct.

    Worth stating precisely: the divergence comes from compiling the BINDER, not
    the reader.  An interpreted reader would fail the same way against a
    compiled binder, so compiling free reads adds no new exposure -- it is the
    same ch5 rule seen from the other side."""
    i_ip, c_ip = _ip(), _ip()
    for ip in (i_ip, c_ip):
        pymdl.evaluate_str("<DEFINE G () .XV>", ip)
        pymdl.evaluate_str("<DEFINE F (XV) <G>>", ip)
    for nm in ("G", "F"):
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
    assert _outcome(i_ip, "<F 5>") == "5"
    assert _outcome(c_ip, "<F 5>") == "ERROR LVAL of unbound atom: XV"


def test_a_computed_lval_reads_the_atom_at_run_time():
    """`.<form>` -- the mirror of the `,.X` computed GVAL.  9 of mdllib's
    refusals, and nothing to do with SPECIAL."""
    i_ip, c_ip = _ip(), _ip()
    defn = "<DEFINE CL (A) .<1 .A>>"
    pymdl.evaluate_str(defn, i_ip)
    pymdl.evaluate_str(defn, c_ip)
    c_ip.setg("CL", pycomp.compile_function(c_ip, c_ip.gval("CL"), "CL"))
    for call in ("<PROG ((Q 9)) <CL (Q)>>", "<CL (5)>"):
        assert _outcome(c_ip, call) == _outcome(i_ip, call), call
    # the non-ATOM case is the SUBR's own banner, not a Python error
    assert "NON-ATOMIC-ARGUMENT" in _outcome(i_ip, "<CL (5)>")


# --- SPECIAL: the one kind of local that IS published ----------------------


def test_a_special_local_is_bound_on_the_control_stack():
    """ch5: "SPECIAL variables are bound on the control stack, just as all
    variables are in interpreted code" -- which is what makes them visible to a
    callee.  An UNSPECIAL local stays a Python local and is not.

    Not academic: mdllib's purity.mud DECLares `(CHN) <SPECIAL <OR CHANNEL
    FALSE>>` precisely so its callees can read `.CHN`, and compiling CHN as a
    Python local made the library's own tests fail with "LVAL of unassigned
    atom: CHN"."""
    i_ip, c_ip = _ip(), _ip()
    defs = [
        "<DEFINE G () .XV>",
        "<DEFINE FS (XV) #DECL ((XV) <SPECIAL FIX>) <G>>",
        "<DEFINE FU (XV) #DECL ((XV) FIX) <G>>",
    ]
    for ip in (i_ip, c_ip):
        for d in defs:
            pymdl.evaluate_str(d, ip)
    for nm in ("G", "FS", "FU"):
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
    # SPECIAL: the callee sees it, compiled exactly as interpreted
    assert _outcome(c_ip, "<FS 5>") == _outcome(i_ip, "<FS 5>") == "5"
    # UNSPECIAL: it does not -- ch5's rule, and era-correct
    assert _outcome(i_ip, "<FU 5>") == "5"
    assert "unbound" in _outcome(c_ip, "<FU 5>").lower()


def test_a_special_local_is_unbound_again_on_exit():
    """The binding is pushed on entry and popped in a finally, BY ID, so it
    cannot outlive the call or take a later binding out from under someone."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE FS (XV) #DECL ((XV) <SPECIAL FIX>) .XV>", ip)
    ip.setg("FS", pycomp.compile_function(ip, ip.gval("FS"), "FS"))
    assert ev(ip, "<FS 5>") == "5"
    assert ev(ip, "<BOUND? XV>") == "#FALSE ()"  # gone again
    # and it unwinds even when the body errors
    pymdl.evaluate_str('<DEFINE FE (XV) #DECL ((XV) <SPECIAL FIX>) <+ .XV "x">>', ip)
    ip.setg("FE", pycomp.compile_function(ip, ip.gval("FE"), "FE"))
    with pytest.raises(MDLError):
        ev(ip, "<FE 5>")
    assert ev(ip, "<BOUND? XV>") == "#FALSE ()"


def test_a_special_local_may_be_named_by_the_forms_that_need_it():
    """Because a SPECIAL local is on the stack, the refusals that exist for
    UNSPECIAL ones do not apply to it: <ASSIGNED? X> answers about the real
    binding, and an FSUBR argument naming it is closed."""
    ip = _ip()
    pymdl.evaluate_str("<DEFINE SA (XV) #DECL ((XV) <SPECIAL FIX>) <ASSIGNED? XV>>", ip)
    ip.setg("SA", pycomp.compile_function(ip, ip.gval("SA"), "SA"))
    assert ev(ip, "<SA 5>") == "T"


def test_a_bare_return_answers_t():
    """<PROG () <RETURN>> is T, not #FALSE (the 55: <TYPE ...> -> ATOM).

    Emitting FALSE was a real mis-compile and an expensive one to SEE: it
    surfaced far from the cause, as 23 TYPE-MISMATCHes across the suite, because
    npck.mud's ENDPACKAGE ends two COND arms with a bare <RETURN> under a
    `(VALUE) ATOM` DECL.  Found only by RUNNING compiled code
    (PYMDL_PYCOMPILE_ALL), not by any coverage measure."""
    i_ip, c_ip = _ip(), _ip()
    for defn in (
        "<DEFINE BR () <PROG () <RETURN>>>",
        "<DEFINE BR2 () <REPEAT () <RETURN>>>",
        # and still the given value when there is one
        "<DEFINE BR3 () <PROG () <RETURN 9>>>",
    ):
        nm = defn.split()[1]
        pymdl.evaluate_str(defn, i_ip)
        pymdl.evaluate_str(defn, c_ip)
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
        assert _outcome(c_ip, "<%s>" % nm) == _outcome(i_ip, "<%s>" % nm), defn
    assert ev(i_ip, "<BR>") == "T"
    assert ev(i_ip, "<TYPE <BR>>") == "ATOM"


def test_an_argument_is_compiled_exactly_once():
    """Compiling an argument EMITS its side effects, so it must happen once.

    `call()` asked `arglist()` for the argument list and then rebuilt the
    per-argument expressions with a second pass, so EVERY call with a
    non-spliced argument list emitted its arguments twice.  Pure arguments only
    duplicated work; a `<SET>` in argument position RAN TWICE.

    That is what made mdllib's COB loop forever: its
    `<NOT <SET FOO <OBLIST? .FOO>>>` advanced the oblist chain two steps per
    iteration, so it stepped over the ROOT that ends the walk.  Found by running
    compiled code, not by any value comparison -- the Zork differential stayed
    byte-identical throughout, because a doubled PURE call answers the same."""
    i_ip, c_ip = _ip(), _ip()
    cases = [
        # a SET consumed by a one-argument call
        ("<DEFINE ONCE () <PROG ((N 0)) <NOT <SET N <+ .N 1>>> .N>>", "ONCE", "1"),
        # two side-effecting arguments, and their ORDER
        (
            "<DEFINE ONCE2 () <PROG ((N 0)) <+ <SET N <+ .N 1>> <SET N <+ .N 10>>> .N>>",
            "ONCE2",
            "11",
        ),
        # the inlined two-argument path is the one that took the second pass
        ("<DEFINE ONCE3 () <PROG ((N 0)) <+ <SET N <+ .N 1>> 5> .N>>", "ONCE3", "1"),
    ]
    for defn, nm, want in cases:
        pymdl.evaluate_str(defn, i_ip)
        pymdl.evaluate_str(defn, c_ip)
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
        assert _outcome(i_ip, "<%s>" % nm) == want, defn
        assert _outcome(c_ip, "<%s>" % nm) == want, defn
    # and the generated source ASSIGNS the local once, not twice -- the shape
    # of the bug, so a regression shows up here even if the value survived
    import re

    src = c_ip.gval("ONCE3")._pycomp_source
    assigns = [ln for ln in src.splitlines() if re.match(r"\s*L_N\w*\s*=", ln)]
    assert len(assigns) == 2, assigns  # the binding, then the one SET


def test_a_special_prog_binding_is_on_the_control_stack():
    """ch5's rule applies to a PROG's own bindings, not just a FUNCTION's
    parameters.  mdllib's COB does

        <PROG ((OBLIST ())) #DECL ((OBLIST) <SPECIAL ANY>) <UNPARSE ...>>

    where rebinding OBLIST is the entire point of the PROG."""
    i_ip, c_ip = _ip(), _ip()
    defs = [
        "<DEFINE SEE () .PV>",
        "<DEFINE PS () <PROG ((PV 7)) #DECL ((PV) <SPECIAL FIX>) <SEE>>>",
        "<DEFINE PU () <PROG ((PV 7)) #DECL ((PV) FIX) <SEE>>>",
    ]
    for ip in (i_ip, c_ip):
        for d in defs:
            pymdl.evaluate_str(d, ip)
    for nm in ("SEE", "PS", "PU"):
        c_ip.setg(nm, pycomp.compile_function(c_ip, c_ip.gval(nm), nm))
    assert _outcome(c_ip, "<PS>") == _outcome(i_ip, "<PS>") == "7"
    assert _outcome(i_ip, "<PU>") == "7"  # UNSPECIAL: era-correct
    assert "unbound" in _outcome(c_ip, "<PU>").lower()
    assert ev(c_ip, "<BOUND? PV>") == "#FALSE ()"  # unbound again after


def test_type_p_of_an_unassigned_global_does_not_signal_compiled():
    """`<TYPE? ,X t>` compiled reads the type word, as the era's did.

    This was once a witnessed gap.  Disassembling the era's PPRINT with the era's
    own UNASSM showed `MOVE A,[RGLOC]` / `GETYP O,(A)` / `CAIN O,<type>`:
    the value cell's TYPE is read and the value never materialises, so an
    unassigned global cannot signal -- it reads as "not that type".  pycomp
    emitted an ordinary GVAL and signalled in both modes, which is why era
    code written against the compiled behaviour (PPRINT's FRAMES, on a
    `,FUNF` that nothing in the archive SETGs) failed under it.

    Interpreted it still signals.  That asymmetry IS the era's, and it is
    the reason FRAMES ran compiled and dies interpreted.
    """
    import io

    import pytest

    import pymdl
    from pymdl.printer import unparse as up

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev("<GDECL (FUNF) ANY>")
    with pytest.raises(Exception):  # interpreted: signals
        pymdl.evaluate_str("<TYPE? ,FUNF FSUBR>", ip)
    ev("<DEFINE TP () <COND (<TYPE? ,FUNF FSUBR> 1) (T 2)>>")
    assert ev("<PYCOMPILE TP>") == "TP"
    assert ev("<TP>") == "2"  # compiled: falls through
    # and it still ANSWERS, rather than always being false
    ev("<SETG G 5>")
    ev("<DEFINE TQ () <TYPE? ,G FIX>>")
    ev("<PYCOMPILE TQ>")
    assert ev("<TQ>") == "FIX"
    ev("<DEFINE TR () <TYPE? ,G STRING LIST>>")
    ev("<PYCOMPILE TR>")
    assert ev("<TR>") == "#FALSE ()"


def test_a_compiled_function_survives_a_save():
    """A SAVE pickles the world, and a compiled FUNCTION is part of it.

    pycomp's code slot is a Python function `exec`'d into a private namespace,
    which pickle cannot reach by module lookup, so a SAVE taken with any
    compiled FUNCTION alive died outright: "Can't pickle <function
    _compiled>".  That was 8 failures on the compile-everything bar, all of
    the SAVE/RESTORE tests.

    It never needed to be pickled.  The generated source and its constant and
    #DECL tables ARE the RSUBR -- that is exactly what lets an object file
    carry one (`rsubr_from_source`) -- so the SUBR travels as its recipe and
    is rebuilt on the way in.  The rebuilt one is a real RSUBR and runs.
    """
    import io
    import pickle

    import pymdl
    from pymdl.printer import unparse as up

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev("<DEFINE ADD1C (X) #DECL ((VALUE X) FIX) <+ .X 1>>")
    assert ev("<PYCOMPILE ADD1C>") == "ADD1C"
    assert ev("<TYPE ,ADD1C>") == "RSUBR"
    rs = ip.gvals[("ADD1C", None)]
    back = pickle.loads(pickle.dumps(rs))  # what SAVE does
    assert back.type_name == "RSUBR"
    # the code slot came back AS ITSELF: a PYCODE, not a bare SUBR.  SAVE
    # rebuilds it from the recipe, and the rebuild must restore the type too
    assert back.items[0].type_name == "PYCODE"
    ip.gvals[("ROUNDTRIP", None)] = back
    assert ev("<ROUNDTRIP 41>") == "42"  # ...and it RUNS
    assert ev("<ADD1C 41>") == "42"  # original still fine
    # the recipe is what travelled, not the function object
    assert getattr(rs.items[0], "_pycomp_recipe", None) is not None


def test_a_compiled_call_follows_an_ENTRY_that_rehomes_the_callee(monkeypatch):
    """`<ENTRY ...>` re-homes an atom, and a package puts its ENTRY AFTER the
    DEFINEs that use it.

    So a callee compiled inside a package is compiled against the package's
    INTERNAL oblist, and moves to the package's own oblist a few forms later.
    pycomp used to freeze the (name, oblist) pair at compile time and look
    there forever: RDB's compiled IRFREEZE asked for ('RUNBREAK', 'IRDB')
    while RUNBREAK had become ('RUNBREAK', 'RDB'), and four tests died on an
    atom that was plainly assigned.

    Interpreted code does not have the problem because the FORM holds the
    ATOM and reads its oblist when the call happens.  Compiled code carries
    the atom now and does the same.  The name alone would not do -- ,LOOK and
    ,LOOK!-WORDS are different atoms -- so it is the ATOM that travels, not
    the string.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev('<PACKAGE "TSTRH">')
    ev("<DEFINE HLPR () 42>")
    ev("<DEFINE CLLR () <HLPR>>")  # compiled here, against ITSTRH
    ev("<ENTRY CLLR HLPR>")  # ...and re-homed here
    ev("<ENDPACKAGE>")
    ev('<USE "TSTRH">')
    assert ev("<TYPE ,CLLR!-TSTRH!-PACKAGE>") == "RSUBR"
    assert ev("<CLLR!-TSTRH!-PACKAGE>") == "42"  # the call finds the callee


def test_a_macro_call_is_expanded_at_compile_time(monkeypatch):
    """ch17.2: a MACRO is a COMPILE-TIME device.

    Compiled as an ordinary application, a macro is called with EVALUATED
    arguments and its expansion is never evaluated -- a different program,
    and a silent one.  LUP's LENHACK is what found it: a DEFMAC with quoted
    parameters that reads and writes a length field, so compiled GC-ALLOC
    never wrote the field back, and LIB-GC rebuilt the 1976 library wrong --
    302 packages / 2491 entries became 368 / 1009 -- without erroring
    anywhere.  Bisecting the compile set named GC-ALLOC; tracing its calls
    showed the allocation pointer standing still.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    # a macro that WRITES through its quoted argument, as LENHACK does
    ev("<DEFMAC BUMP ('V) <FORM SET .V <FORM + <FORM LVAL .V> 1>>>")
    ev("<DEFINE USES-IT (N) <PROG () <BUMP N> <BUMP N> .N>>")
    assert ev("<TYPE ,USES-IT>") == "RSUBR"
    assert ev("<USES-IT 5>") == "7"  # expanded: two real SETs
    src = getattr(ip.gvals[("USES-IT", None)], "_pycomp_source", "")
    assert "BUMP" not in src  # ...expanded away, not called


def test_SET_yields_the_value_it_set_not_a_later_read():
    """ch10: a SET's value is what it just set, at that moment.

    Returning the VARIABLE instead reads it again later, which differs as
    soon as one expression sets it twice.  The manual's 17.2.2 example is
    exactly that shape once DOUBLE expands:
    `<+ <SET Y <+ 1 .Y>> <SET Y <+ 1 .Y>>>` is 2 + 3, not 3 + 3.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev("<DEFINE TWICE (Y) <+ <SET Y <+ 1 .Y>> <SET Y <+ 1 .Y>>>>")
    assert ev("<TWICE 1>") == "5"  # interpreted
    assert ev("<PYCOMPILE TWICE>") == "TWICE"
    assert ev("<TWICE 1>") == "5"  # ...and compiled


def test_a_compiled_functions_arity_error_names_the_applier(monkeypatch):
    """ch: an arity error blames the APPLIER, and compiling must not change it.

    MDL 55 (2026-08-16) names only two: EVAL when a FORM was being evaluated,
    APPLY for every path through the era's APPLY.  Interpreted, eval's
    _dispatch_error does that.  Compiled, the check lives in the generated
    prologue -- which cannot know which path reached it -- so it named the
    FUNCTION and carried no era arguments at all.

    The dispatcher refuses the call first now, as it always has for
    interpreted FUNCTIONs.  Two things were wrong and both are fixed here: the
    missing era arguments, and `apply` dropping `call_form` when it delegated
    to an RSUBR's code slot, which made every compiled arity error say APPLY.
    """
    import io

    import pytest

    import pymdl
    from pymdl.env import MDLError
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def blame(form):
        with pytest.raises(MDLError) as e:
            pymdl.evaluate_str(form, ip)
        return e.value.message, [a.name for a in getattr(e.value, "_era_args", [])]

    ip.out = io.StringIO()
    assert up(pymdl.evaluate_str("<DEFINE ZA () 1>", ip)) == "ZA"
    assert up(pymdl.evaluate_str("<TYPE ,ZA>", ip)) == "RSUBR"  # compiled
    msg, args = blame("<ZA 5>")
    assert msg == "TOO-MANY-ARGUMENTS-SUPPLIED"
    assert args == ["TOO-MANY-ARGUMENTS-SUPPLIED", "EVAL"]
    pymdl.evaluate_str("<DEFINE ZB (A) 1>", ip)
    msg, args = blame("<ZB>")
    assert args == ["TOO-FEW-ARGUMENTS-SUPPLIED", "EVAL"]
    # ...and APPLY still says APPLY
    msg, args = blame("<APPLY ,ZA 5>")
    assert args == ["TOO-MANY-ARGUMENTS-SUPPLIED", "APPLY"]


def test_a_compiled_SET_is_decl_checked_by_the_functions_own_decl(monkeypatch):
    """The active FUNCTION's #DECL governs a SET, however the name is bound.

    Two shapes compiled code let through, both TYPE-MISMATCH interpreted:

      an inner PROG binds the name and has no #DECL of its own.  pycomp asked
      the BINDING scope for a declaration, so the PROG hid the FUNCTION's.

      the function does not bind the name at all -- a free SET of a declared
      name.  That path went out through _setfree, which never consulted the
      table.

    The opposite direction is a different rule and still holds: a CALLER's
    #DECL must not reach into a callee's own same-named local
    (tests/test_spec_subrs.py).  That is across FRAMES; this is within one
    function.
    """
    import io

    import pytest

    import pymdl
    from pymdl.env import MDLError
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    ev("<DECL-CHECK T>")
    ev('<DEFINE ZG () #DECL ((Y) FIX) <PROG ((Y 1)) <SET Y "bad"> .Y>>')
    assert ev("<TYPE ,ZG>") == "RSUBR"
    with pytest.raises(MDLError):
        ev("<ZG>")  # inner PROG binds it, outer declares it
    ev('<DEFINE ZH () #DECL ((L) FIX) <SET L "x">>')
    with pytest.raises(MDLError):
        ev("<ZH>")  # free SET of a declared name
    ev("<DEFINE ZOK () #DECL ((Y) FIX) <PROG ((Y 1)) <SET Y 7> .Y>>")
    assert ev("<ZOK>") == "7"  # and a legal one is untouched
    # an undeclared local is never constrained
    ev('<DEFINE ZU () <PROG ((Z 1)) <SET Z "any"> .Z>>')
    assert ev("<ZU>") == '"any"'


def test_a_caller_of_an_unevaluating_callee_is_refused(monkeypatch):
    """A callee that wants its arguments UNEVALUATED cannot have a compiled
    caller, for the reason an FSUBR cannot.

    An `"ARGS"` parameter takes the caller's argument list ITSELF, sharing the
    caller's FORM -- which is how `<PUT .A 1 99>` rewrites the call site, and
    the era's own MEANINGLESS-PARAMETER-DECLARATION for `<APPLY <FUNCTION
    ("ARGS" A) .A> 1 2>` says what happens when you hand one evaluated
    arguments instead.  Compiled code has only evaluated arguments to give.

    pycomp already refused to COMPILE such a function; it compiled its CALLERS
    happily, and they then failed at run time on the era's own error.  A
    refusal leaves the caller interpreted, which is the ch5.1.1 contract.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    ev('<DEFINE ZINC ("ARGS" A) <PUT .A 1 99> 0>')
    ev('<DEFINE ZASH (X "AUX" B) <SET B 5> <ZINC B> .B>')
    assert ev("<TYPE ,ZASH>") == "FUNCTION"  # refused, not compiled
    assert ev("<ZASH 1>") == "5"
    assert "<ZINC 99>" in ev(",ZASH")  # the caller's spine was shared
    # the QUOTEd-parameter half -- which a missing import once hid entirely
    ev("<DEFINE ZQP ('F) .F>")
    ev("<DEFINE ZQC (N) <ZQP <+ .N 1>>>")
    assert ev("<TYPE ,ZQC>") == "FUNCTION"
    assert ev("<ZQC 1>") == "<+ .N 1>"  # the FORM, unevaluated


def test_a_segment_argument_still_reaches_a_compiled_function(monkeypatch):
    """A SEGMENT is ONE form and splices into MANY arguments.

    The dispatcher's arity check for compiled FUNCTIONs first counted argument
    FORMS, which refused `<F !.L>` outright -- one form, three arguments -- with
    TOO-FEW-ARGUMENTS-SUPPLIED.  It counts the evaluated arguments now.  The
    compiled bar caught this within one run of being introduced, on a test that
    had never failed before.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    ev("<DEFINE ZSUM3 (A B C) <+ .A <+ .B .C>>>")
    assert ev("<TYPE ,ZSUM3>") == "RSUBR"
    ev("<SET L '(1 2 3)>")
    assert ev("<ZSUM3 !.L>") == "6"  # one form, three arguments
    assert ev("<ZSUM3 1 !'(2 3)>") == "6"  # mixed


def test_compiled_code_polls_interrupts_like_the_eras_INTGO(monkeypatch):
    """Compiled code must reach a "well-defined point" (ch21.7.1) too.

    The interpreter polls interrupts inside `evaluate`.  Compiled control flow
    does not go through `evaluate`, so a compiled REPEAT is a Python `while`
    that never yields: an armed timer or an arriving IPC message waits until
    the loop ends, which for a busy computation is forever.  test_mudinq
    caught it -- an inquiry aimed at a target running <BUSY 20000> was never
    answered once BUSY was compiled.

    The era had the same problem and the same answer.  Disassembling MIT's own
    compiled UNRELATE (7005458/muddle/subrfy.nbin) shows `<INTGO>` immediately
    after the prologue and again at the top of its loop.  pycomp emits it in
    both places.
    """
    import io

    import pymdl
    from pymdl import eval as _ev
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev("<DEFINE ZBUSY (N) <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN .I>)> <SET I <+ .I 1>>>>")
    assert ev("<TYPE ,ZBUSY>") == "RSUBR"
    src = ip.gvals[("ZBUSY", None)]._pycomp_source
    assert src.count("_intgo(interp)") == 2  # prologue and loop top

    polled = []
    monkeypatch.setattr(_ev, "_int_poll", lambda i: polled.append(1))
    ip._int_armed = True
    ip._int_tick = 0
    assert ev("<ZBUSY 500>") == "501"
    assert polled, "a compiled loop never reached a poll point"
    # ...and nothing polls when no source is armed
    polled.clear()
    ip._int_armed = False
    ev("<ZBUSY 500>")
    assert not polled


def test_COMPILE_sees_through_the_harness_transformation(monkeypatch):
    """The PYMDL_PYCOMPILE_ALL harness must be transparent to the compiler.

    Under the hook every DEFINE is compiled on the spot, so `<COMPILE FOO>` --
    and FILE-COMPILE's walk over a group -- found an RSUBR where a FUNCTION
    belonged, and both drivers refused their own input "not a FUNCTION".
    Three seams, three fixes:

      the DEFINE-hook RSUBR carries its source FUNCTION (`_pycomp_fn`), and
      `python_source` and the era driver's type check unwrap it;

      FILE-COMPILE's scratch interpreter opts out of the hook -- its whole
      point is to hand the compiler genuine FUNCTIONs;

      the era-compiler SESSION opts out at creation (tools/era_compiler.py),
      because its boot is where its own source-staged DEFINEs run -- a flag
      set after load() came too late, and the session died inside its own
      compiled MDL.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    ev("<DEFINE ZSQ (X) <* .X .X>>")
    rs = ip.gvals[("ZSQ", None)]
    assert rs.type_name == "RSUBR"  # the hook compiled it
    kept = getattr(rs, "_pycomp_fn", None)
    assert getattr(kept, "type_name", None) == "FUNCTION"
    # python_source accepts the RSUBR by unwrapping to the kept FUNCTION
    from pymdl import pycomp

    r = pycomp.python_source(ip, rs, "ZSQ")
    assert "def _compiled" in r.src
    # and the scratch/session interpreters are exempt from the hook
    j = pymdl.new_interpreter()
    j.out = io.StringIO()
    j._no_pycompile_hook = True
    pymdl.evaluate_str("<DEFINE ZF (X) .X>", j)
    assert j.gvals[("ZF", None)].type_name == "FUNCTION"


def test_a_forward_referenced_macro_is_not_evaluated_twice(monkeypatch):
    """A late-bound callee that turns out to be a MACRO runs its arguments once.

    The known-at-compile-time macro is inlined (ch17.2).  This is the other
    case: the callee is UNDEFINED when the caller compiles -- PPRINT defines
    FORM-PPRINT five hundred lines after FORMS calls it -- so the call
    compiles late-bound, and at run time the fetched value is a MACRO.

    Handing it the already-evaluated arguments as its "raw" forms evaluates
    them AGAIN when the expansion runs.  That is how FILE-TEMPLATE broke with
    only FORMS compiled: FORM-PPRINT spliced the VALUE `<USE "TEMHLP">` into
    a PROG binding init, the init re-ran the USE, and USE's return value --
    the atom USE -- became NORMFORM's argument, dying `<1 USE>` three frames
    away.  Each value now travels inside a QUOTE, so nothing runs twice.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: up(pymdl.evaluate_str(s, ip))
    # the caller compiles FIRST, while ZM is undefined
    ev("<DEFINE ZCALLER (X) <ZM <ZBUMP .X>>>")
    assert ev("<TYPE ,ZCALLER>") == "RSUBR"
    # a side-effecting argument counts the evaluations
    ev("<SET N 0>")
    ev("<DEFINE ZBUMP (V) <SET N <+ .N 1>> .V>")
    # ...and the callee arrives later, as a MACRO with a quoted parameter
    ev("<DEFMAC ZM ('F) <FORM PROG ((Y .F)) '<+ .Y 100>>>")
    assert ev("<ZCALLER 7>") == "107"
    assert ev(".N") == "1"  # evaluated exactly once


def test_group_dump_refuses_a_natively_compiled_rsubr(tmp_path):
    """ch19.8's dump carries code WORDS; a Python callable has none.

    GROUP-DUMP used to write the file anyway.  The code slot printed as
    `#SUBR SQ` -- a NAME -- and a fresh interpreter FLOADing it died
    `READ-ERROR-IN-FLOAD ... #SUBR: PRIMTYPE of object`, at load time, far
    from the dump that caused it.  Silent corruption discovered by whoever
    tried to use the file.

    It refuses at the dump now, where the cause is, and names the path that
    works: FILE-COMPILE's object file carries the generated source and its
    constants and reloads into a working RSUBR.

    Printing one to a terminal is untouched -- `,SQ` is still readable, which
    is what a person wants.  What is refused is writing it to a FILE.
    """
    import io

    import pytest

    import pymdl
    from pymdl.env import MDLError
    from pymdl.mudbug import load_tool
    from pymdl.printer import unparse as up

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "GRLOAD")

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    ev('<USE "GRLOAD">')
    (tmp_path / "g.mud").write_text("<DEFINE SQ (X) <* .X .X>>\n")
    ev('<GROUP-LOAD "G MUD" GG>')
    ev("<PYCOMPILE SQ>")
    assert ev("<TYPE ,SQ>") == "RSUBR"
    assert "#RSUBR" in ev(",SQ")  # the terminal is fine
    with pytest.raises(MDLError) as e:
        ev('<GROUP-DUMP "G NBIN" GG>')
    assert "NATIVELY" in str(e.value) and "FILE-COMPILE" in str(e.value)
    assert not (tmp_path / "g.nbin").exists() or "#SUBR" not in (tmp_path / "g.nbin").read_text(
        errors="replace"
    )


def test_a_pycomp_code_slot_has_its_own_type():
    """The code slot is PYCODE, not SUBR -- pymdl's third code flavour.

    The era has two: CODE, a UVECTOR of PDP-10 words, and PCODE, an opaque
    WORD into a purified SAV.  A pycomp slot is a Python callable, so it is
    neither, and calling it SUBR made `<1 ,SQ>` indistinguishable from
    `,PRINT` -- which is why the dump path used to sniff a private attribute
    to tell them apart.  PRIMTYPE WORD, like SUBR and PCODE: opaque, not
    indexable.  Still APPLICABLE, because it is still the code.
    """
    import io

    import pymdl
    from pymdl.printer import unparse as up

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    ev("<DEFINE SQ (X) <* .X .X>>")
    ev("<PYCOMPILE SQ>")
    assert ev("<TYPE ,SQ>") == "RSUBR"
    assert ev("<TYPE <1 ,SQ>>") == "PYCODE"
    assert ev("<TYPE ,PRINT>") == "SUBR"  # no longer the same answer
    assert ev("<PRIMTYPE <1 ,SQ>>") == "WORD"
    assert ev("<TYPEPRIM PYCODE>") == "WORD"
    assert ev("<APPLICABLE? <1 ,SQ>>") == "T"
    assert ev("<<1 ,SQ> 7>") == "49"  # applying the slot works
    assert ev("<SQ 6>") == "36"


def test_pycompile_record_makes_partial_compilation_measurable():
    # env-manual 5.1.1: FILE-COMPILE "maintains a RECORD file which contains
    # all of the messages, warnings and error messages produced by the
    # compiler", and a FUNCTION that did not compile is "left unchanged in the
    # output file".  pymdl had the second half without the first -- a refusal
    # answered #FALSE (reason) and the reason went nowhere -- so "deliberately
    # partial" was a claim with no number behind it.  This is the number.
    import pymdl
    from pymdl import unparse
    from pymdl.eval import evaluate
    from pymdl.reader import Reader

    ip = pymdl.new_interpreter()

    def ev(s):
        return unparse(evaluate(ip, Reader(s, ip).read()))

    ev("<DEFINE SQ2 (X) <* .X .X>>")
    ev("<DEFINE ADD2 (A B) <+ .A .B>>")
    ev("<DEFINE QP ('X) .X>")  # a QUOTEd parameter: outside the subset
    for f in ("SQ2", "ADD2", "QP"):
        ev("<PYCOMPILE %s>" % f)

    # the RECORD is a LIST of [name T] / [name reason], oldest first
    assert ev("<LENGTH <PYCOMPILE-RECORD>>") == "3"
    assert ev("<1 <1 <PYCOMPILE-RECORD>>>") == "SQ2"
    assert ev("<2 <1 <PYCOMPILE-RECORD>>>") == "T"
    # ...and a refusal carries WHY, which is the half that was missing
    assert ev("<1 <3 <PYCOMPILE-RECORD>>>") == "QP"
    assert "QUOTE" in ev("<2 <3 <PYCOMPILE-RECORD>>>")

    # coverage, computed the way a caller would: refused vs total
    refused = ev(
        "<LENGTH <MAPF ,LIST"
        " <FUNCTION (E) <COND (<TYPE? <2 .E> STRING> .E) (<MAPRET>)>>"
        " <PYCOMPILE-RECORD>>>"
    )
    assert refused == "1"

    # a non-FALSE argument empties it, so a caller can measure ONE load
    # rather than the session so far
    assert ev("<LENGTH <PYCOMPILE-RECORD T>>") == "3"
    assert ev("<LENGTH <PYCOMPILE-RECORD>>") == "0"
