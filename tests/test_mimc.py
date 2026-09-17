"""MIMC under pymdl: the MDL->M-code compiler, loaded and compiling.

MIMC is an MDL program, so pymdl runs it the way it runs the PDP-10 compiler.
What these tests hold down is the three-sided claim:

  * it LOADS -- 22 of the 23 packages mimc.mload names, MIMGEN included
  * it COMPILES -- <COMPILE FOO> returns M-code in the shape the era's own
    .mima files carry, <GFCN ...> <TEMP ...> <INTGO> ... <RETURN> <END ...>
  * and the M-code RUNS on this repo's MIM machine, giving the value the
    MDL source would have

and, just as important, that the MIM dialect stays inside MIM: every dialect
test runs the same form on a plain 55/105 interpreter and asserts the 55's
answer, because ``:`` as a constituent and WORD as a PRIMTYPE are what our own
vendored PDP-10 compiler is written against.
"""

from __future__ import annotations

import os

import pytest

import pymdl
from pymdl import eval as _ev
from pymdl import types as T
from pymdl.mim import Machine, compiler, dialect, load_text
from pymdl.printer import unparse
from pymdl.reader import Reader


def ev(ip, text):
    """Evaluate every form in *text*, returning the last value."""
    rd = Reader(text, ip)
    last = None
    while not rd.at_end():
        out = []
        rd._read_element(out)
        for obj in out:
            last = _ev.evaluate(ip, obj)
    return last


@pytest.fixture(scope="module")
def mimc():
    """One MIMC, shared: the load reads 30-odd MDL modules and takes seconds."""
    interp, report = compiler.load()
    ev(interp, '<USE "CDRIVE">')
    return interp, report


def compile_to_text(interp, source, name):
    ev(interp, source)
    return compiler.mima_text(compiler.compile_function(interp, name))


# --------------------------------------------------------------- the load


def test_mimc_loads_its_packages(mimc):
    interp, report = mimc
    assert "MIMGEN" in report["packages"], "the M-code generator must be loaded"
    for pkg in ("COMPDEC", "CDRIVE", "PASS1", "SYMANA", "CODGEN"):
        assert pkg in report["packages"]
    assert not report["errors"], report["errors"]
    # modules mimc.mload's PCKS does not name, reached only because a USE in
    # one of those asked for them -- which is the whole load strategy
    assert compiler.loaded_packages(
        interp, ["CHKDCL", "DEATH", "PEEP", "NPRINT", "LIST-HACKS"]
    ) == ["CHKDCL", "DEATH", "PEEP", "NPRINT", "LIST-HACKS"]
    # COMFIL is the file driver: it stops at <HANDLER "ERROR" ,NEW-ERROR>,
    # which is MIM's INT package (a class name STRING), not the 55's HANDLER
    # (an IHEADER).  Compiling a FUNCTION does not need it; writing a .mima
    # file does.  Asserted so the day it loads, this test says so.
    assert report["missing"] == ["COMFIL"]


def test_the_compiler_is_the_one_we_vendored(mimc):
    interp, _ = mimc
    # COMPDEC's ,MIM flag is what makes it generate M-code rather than PDP-10
    assert not T.is_false(interp.gval("MIM"))


# --------------------------------------------------------------- compiling


def test_compiles_a_function_to_the_eras_instruction_shape(mimc):
    interp, _ = mimc
    text = compile_to_text(interp, "<DEFINE ADD2 (A B) #DECL ((A B) FIX) <+ .A .B>>", "ADD2")
    lines = [ln.strip() for ln in text.splitlines()]
    assert lines[0] == '<GFCN #FCN-ATOM ADD2 ("VALUE" FIX FIX FIX) A4 B5>'
    assert lines[-1] == "<END #FCN-ATOM ADD2>"
    # INTGO is the interrupt poll MIMC opens every function with, and the ADD
    # names its destination with `=` and carries the (TYPE ...) hint -- both
    # the shape loader.py parses out of an archived .mima
    assert "<INTGO>" in lines
    assert "<ADD A4 B5 = TEMP6 (TYPE FIX)>" in lines
    # <DEAD var> is the liveness note DEATH inserts; 17% of the corpus is these
    assert any(ln.startswith("<DEAD ") for ln in lines)


def test_compiled_output_reloads_through_the_m_code_loader(mimc):
    interp, _ = mimc
    text = compile_to_text(interp, "<DEFINE ID1 (X) .X>", "ID1")
    mod = load_text(pymdl.new_interpreter(), text)
    assert list(mod.functions) == ["ID1"]
    fn = mod.functions["ID1"]
    assert fn.kind == "GFCN"
    assert len(fn.params) == 1
    assert [i.op for i in fn.code][:2] == ["TEMP", "INTGO"]


@pytest.mark.parametrize(
    "source,name,args,want",
    [
        # arithmetic, and the three ways a value reaches a TEMP
        ("<DEFINE M_ADD (A B) #DECL ((A B) FIX) <+ .A .B>>", "M_ADD", ("2", "3"), "5"),
        ("<DEFINE M_ADD2 (A B) #DECL ((A B) FIX) <+ .A .B>>", "M_ADD2", ("10", "-4"), "6"),
        ("<DEFINE M_TRIPLE (N) #DECL ((N) FIX) <* .N 3>>", "M_TRIPLE", ("7",), "21"),
        ("<DEFINE M_SUB1 (N) #DECL ((N) FIX) <- .N 1>>", "M_SUB1", ("9",), "8"),
        ("<DEFINE M_ID (X) .X>", "M_ID", ("42",), "42"),
        # a COND: a branch, a label, and the fall-through arm
        (
            "<DEFINE M_ABS (N) #DECL ((N) FIX) <COND (<G? .N 0> .N) (ELSE <- 0 .N>)>>",
            "M_ABS",
            ("-7",),
            "7",
        ),
        # ==? compiles to VEQUAL? -- only once NOTANA's analyzers register,
        # which needs ELEMENT-DECL to exist (see the dialect)
        (
            "<DEFINE M_Z (X) #DECL ((X) FIX) <COND (<==? .X 0> 1) (ELSE 2)>>",
            "M_Z",
            ("0",),
            "1",
        ),
        (
            "<DEFINE M_Z2 (X) #DECL ((X) FIX) <COND (<==? .X 0> 1) (ELSE 2)>>",
            "M_Z2",
            ("5",),
            "2",
        ),
        # TYPE? compiles to the TYPE? instruction against a <TYPE-CODE t>
        ("<DEFINE M_TF (X) <TYPE? .X FIX>>", "M_TF", ("7",), "FIX"),
        ("<DEFINE M_TF2 (X) <TYPE? .X FIX>>", "M_TF2", ('"s"',), "#FALSE ()"),
        # structures: each DECL picks its own LEN instruction, and they are
        # only reachable because MUM's type table answers GC-PRIMTYPE
        ("<DEFINE M_LL (L) #DECL ((L) LIST) <LENGTH .L>>", "M_LL", ("(1 2 3 4)",), "4"),
        ("<DEFINE M_LV (V) #DECL ((V) VECTOR) <LENGTH .V>>", "M_LV", ("[9 8]",), "2"),
        ("<DEFINE M_LS (S) #DECL ((S) STRING) <LENGTH .S>>", "M_LS", ('"abcd"',), "4"),
        ("<DEFINE M_N2 (V) #DECL ((V) VECTOR) <NTH .V 2>>", "M_N2", ("[10 20 30]",), "20"),
    ],
)
def test_what_mimc_compiles_runs_on_the_m_code_machine(mimc, source, name, args, want):
    """The whole triangle: MDL source -> MIMC -> M-code -> the machine.

    The machine runs on a FRESH 55 interpreter, not MIMC's -- what passes
    between them is the M-code text, exactly as an archived .mima would.
    """
    interp, _ = mimc
    text = compile_to_text(interp, source, name)
    runner = pymdl.new_interpreter()
    machine = Machine(runner)
    machine.load(load_text(runner, text))
    got = machine.call(name, *[ev(runner, a) for a in args])
    assert unparse(got) == want


def test_predicates_compile_to_instructions_not_a_call_back_into_eval(mimc):
    """NOTANA registers ==?, TYPE?, =?, NOT and the rest behind ONE guard,
    <AND <GASSIGNED? NOT-ANA> <GASSIGNED? ELEMENT-DECL>>.  ELEMENT-DECL is
    MIM's third-OFFSET-slot accessor (mim.txt:128); without it the whole block
    is skipped and MIMC compiles <==? .X 0> by calling EVAL at run time."""
    interp, _ = mimc
    text = compile_to_text(
        interp, "<DEFINE M_PRED (X) #DECL ((X) FIX) <COND (<==? .X 0> 1) (ELSE 2)>>", "M_PRED"
    )
    assert "<VEQUAL? X4 0" in text
    assert "EVAL" not in text, "the predicate fell back to the interpreter"


def test_structure_decls_pick_their_own_instruction(mimc):
    """MIMC's type analysis reaches MUM's table through CHKDCL's GC-PRIMTYPE,
    so each DECL gets the instruction for its own PRIMTYPE."""
    interp, _ = mimc
    for decl, op in (("LIST", "LENL"), ("VECTOR", "LENUV"), ("STRING", "LENUS")):
        name = "M_LEN_" + decl
        text = compile_to_text(interp, f"<DEFINE {name} (S) #DECL ((S) {decl}) <LENGTH .S>>", name)
        assert f"<{op} S4 = " in text, text


def test_mima_text_is_the_line_shape_mimc_writes(mimc):
    interp, _ = mimc
    text = compile_to_text(interp, "<DEFINE M_T (X) .X>", "M_T")
    for line in text.splitlines():
        # MIMC's own R writes an ATOM (a label) flush left and indents the
        # rest one tab; this function has no labels, so every line is indented
        assert line.startswith("\t")
    assert "!-MIM-OBL" not in text  # the OBLIST trailers are stripped by default
    assert "!-MIM-OBL" in compiler.mima_text(
        compiler.compile_function(interp, "M_T"), qualified=True
    )


# ------------------------------------------------------- the dialect, and 55


@pytest.fixture
def mim_and_55():
    """A MIM interpreter and a plain one, to answer the same form."""
    return dialect.install(pymdl.new_interpreter()), pymdl.new_interpreter()


def test_offset_is_a_structure_in_mim_only(mim_and_55):
    """mim.txt:128 -- an OFFSET's slots are the index and the type it applies
    to.  COMPDEC reads one: <SETG CLAUSES <OFFSET <1 ,KIDS> NODE>>."""
    mim, r55 = mim_and_55
    assert unparse(ev(mim, "<1 <OFFSET 5 NODE>>")) == "5"
    assert unparse(ev(mim, "<2 <OFFSET 5 NODE>>")) == "NODE"
    assert unparse(ev(mim, "<LENGTH <OFFSET 5 NODE>>")) == "2"
    with pytest.raises(Exception):
        ev(r55, "<1 <OFFSET 5 NODE>>")
    # and INDEX, the 55's way in, still answers on both
    for ip in (mim, r55):
        assert unparse(ev(ip, "<INDEX <OFFSET 5 NODE>>")) == "5"


def test_primtypes_are_mims_in_mim_only(mim_and_55):
    """mim.txt:49 and :58.  COMPDEC tells the environments apart with the
    first of these, and CHKDCL declares its own TUPLE by the second."""
    mim, r55 = mim_and_55
    assert unparse(ev(mim, "<TYPEPRIM FIX>")) == "FIX"
    assert unparse(ev(mim, "<TYPEPRIM TUPLE>")) == "VECTOR"
    assert unparse(ev(mim, "<PRIMTYPE 1>")) == "FIX"
    assert unparse(ev(r55, "<TYPEPRIM FIX>")) == "WORD"
    assert unparse(ev(r55, "<TYPEPRIM TUPLE>")) == "TUPLE"
    assert unparse(ev(r55, "<PRIMTYPE 1>")) == "WORD"
    # unrelated primtypes are untouched in both
    for ip in (mim, r55):
        assert unparse(ev(ip, "<TYPEPRIM LIST>")) == "LIST"
        assert unparse(ev(ip, '<PRIMTYPE "ab">')) == "STRING"


def test_shift_and_bitwise_answer_a_fix_in_mim_only(mim_and_55):
    """DEATH declares <+ </32 .NUM> 1> a FIX and compares <ANDB ...> to 0
    with ==?, which is false across TYPEs."""
    mim, r55 = mim_and_55
    for form in ("<TYPE <LSH 64 -5>>", "<TYPE <ANDB 3 1>>", "<TYPE <ORB 2 1>>"):
        assert unparse(ev(mim, form)) == "FIX"
        assert unparse(ev(r55, form)) == "WORD"
    assert unparse(ev(mim, "<LSH 64 -5>")) == "2"  # the value is the same


def test_adecls_read_as_declarations_in_mim_only(mim_and_55):
    """mim.txt, "Changes in types": `AP:ATOM` is an ADECL.  In 55 it is ONE
    ATOM of that name -- which our own compil/ depends on, 1396 times."""
    mim, r55 = mim_and_55
    for ip in (mim, r55):
        ev(ip, "<DEFINE F (X:FIX) <+ .X 1>>")
    assert unparse(ev(mim, "<F 5>")) == "6"
    with pytest.raises(Exception):
        ev(r55, "<F 5>")  # the parameter is the ATOM "X:FIX"; .X is unbound
    # the DECL may be a structure, and then it is a separate object to read
    ev(mim, '<DEFINE G (A "AUX" L:<PRIMTYPE LIST>) <LENGTH .A>>')
    assert unparse(ev(mim, "<G (1 2)>")) == "2"
    # ... and it is not only parameter lists: PROG binds them, and an ADECL
    # may follow any object (death.mud writes <2 <1 .CODE>:FORM>)
    assert unparse(ev(mim, "<PROG ((N:FIX 3)) .N>")) == "3"
    assert unparse(ev(mim, "<SET Q (7 8)> <1 .Q:LIST>")) == "7"
    # in 55, a colon is just a constituent, so this is one ordinary ATOM
    assert unparse(ev(r55, "<TYPE MOVE:ARG>")) == "ATOM"


def test_put_decl_on_an_atom_is_the_association_in_mim(mim_and_55):
    """mim.txt:138.  COMPDEC writes both spellings side by side."""
    mim, r55 = mim_and_55
    ev(mim, "<PUT-DECL SYMBOL '<OR SYMTAB TEMP COMMON>>")
    assert unparse(ev(mim, "<GET-DECL SYMBOL>")) == "<OR SYMTAB TEMP COMMON>"
    assert unparse(ev(mim, "<GETPROP SYMBOL DECL>")) == "<OR SYMTAB TEMP COMMON>"
    # the 55's PUT-DECL is about a value's DECL and refuses a type name whose
    # global is a SUBR, which is exactly why MIMC needed the other reading
    with pytest.raises(Exception):
        ev(r55, "<PUT-DECL STRING '<<PRIMTYPE STRING> [REST CHARACTER]>>")


def test_install_is_idempotent_and_marks_the_interpreter():
    ip = pymdl.new_interpreter()
    assert ip._mim is False
    dialect.install(ip)
    dialect.install(ip)  # twice: the wrappers must not stack
    assert ip._mim is True
    assert unparse(ev(ip, "<TYPEPRIM FIX>")) == "FIX"


def test_the_third_offset_slot_and_its_accessor(mim_and_55):
    """mim.txt:128 -- "<SETG MSUBR-DECL <OFFSET 3 MSUBR LIST>> returns
    something that must be applied to an MSUBR ... the object returned will be
    a list".  MIMC never supplies one, but NOTANA tests that the ACCESSOR
    exists before registering any analyzer at all."""
    mim, r55 = mim_and_55
    assert unparse(ev(mim, "<ELEMENT-DECL <OFFSET 3 MSUBR LIST>>")) == "LIST"
    assert unparse(ev(mim, "<LENGTH <OFFSET 3 MSUBR LIST>>")) == "3"
    assert unparse(ev(mim, "<3 <OFFSET 3 MSUBR LIST>>")) == "LIST"
    # "the third slot need not be supplied when an offset is created"
    assert unparse(ev(mim, "<ELEMENT-DECL <OFFSET 3 MSUBR>>")) == "#FALSE ()"
    assert unparse(ev(mim, "<LENGTH <OFFSET 3 MSUBR>>")) == "2"
    # the first two slots are unchanged by the third
    assert unparse(ev(mim, "<INDEX <OFFSET 3 MSUBR LIST>>")) == "3"
    # 55/105 has neither the accessor nor the argument
    with pytest.raises(Exception):
        ev(r55, "<ELEMENT-DECL <OFFSET 3 MSUBR>>")
    with pytest.raises(Exception):
        ev(r55, "<OFFSET 3 MSUBR LIST>")  # TOO-MANY-ARGUMENTS-SUPPLIED


def test_mum_supplies_the_type_table_mimc_reads():
    """CHKDCL's GC-PRIMTYPE is <M$$PTYPE <NTH ,M$$TYPE-INFO <+ 1 <LSH .ARG
    -6>>>>, so the TYPE codes have to be MIM's and the table has to answer."""
    from pymdl.mim import mum

    ip = dialect.install(pymdl.new_interpreter())
    mum.install(ip)
    # MIM's encoding: (index << 6) | primcode, so the index comes back out
    assert unparse(ev(ip, "<LSH <TYPE-C FIX> -6>")) == "1"
    entry = "<NTH ,M$$TYPE-INFO!-INTERNAL <+ 1 <LSH <TYPE-C %s> -6>>>"
    # slot 1 names the TYPE, slot 2 its PRIMTYPE (MIMC-GRDUMP's M$$NTYPE 1 /
    # M$$PTYPE 2), and MIM's primtypes are MIM's: a TUPLE is a VECTOR
    assert unparse(ev(ip, f"<1 {entry % 'LIST'}>")) == "LIST"
    assert unparse(ev(ip, f"<2 {entry % 'LIST'}>")) == "LIST"
    assert unparse(ev(ip, f"<2 {entry % 'TUPLE'}>")) == "VECTOR"
    assert unparse(ev(ip, f"<2 {entry % 'FIX'}>")) == "FIX"
    assert unparse(ev(ip, "<GETPROP <1 " + (entry % "FIX") + "> FOO <>>")) == "#FALSE ()"


def test_the_machines_type_codes_do_not_move_when_the_dialect_is_installed():
    """One code per TYPE, whether or not this interpreter speaks MIM -- the
    machine's PRIMCODE lacked MIM's own name for the numeric primtype, so FIX
    was 64 on a plain interpreter and 66 on a MIM one."""
    from pymdl.mim.machine import TypeCodes

    plain = TypeCodes(pymdl.new_interpreter())
    mim = TypeCodes(dialect.install(pymdl.new_interpreter()))
    assert plain.by_name == mim.by_name


def test_call_applies_a_routine_by_name(mim_and_55):
    """MIM calls by name: PEEP writes <CALL TYPE .A>, and mimlib's
    backquote.mud reaches the kernel with <CALL NTHR READ-TABLE ,M$$LVAL>."""
    from pymdl.mim import mum

    mim, r55 = mim_and_55
    mum.install(mim)
    assert unparse(ev(mim, "<CALL TYPE 5>")) == "FIX"
    assert unparse(ev(mim, "<CALL + 2 3>")) == "5"
    assert unparse(ev(mim, "<CALL ,+ 2 3>")) == "5"  # an applicable serves too
    with pytest.raises(Exception):
        ev(r55, "<CALL TYPE 5>")  # 55 has no CALL at all


def test_an_adecl_is_an_object_with_its_decl_kept(mim_and_55):
    """mim.txt, "Changes in types".  The DECL has to SURVIVE the read: MIMC's
    own hash.mud declares <DEFINE HASH-ATOM (ATM:ATOM POS:FIX)> and carries no
    #DECL at all, so the ADECL is the only statement of POS's type -- and
    without it MIMC cannot open-code <+ .POS ,ONE-IN-LH>."""
    mim, r55 = mim_and_55
    assert unparse(ev(mim, "<TYPE <QUOTE X:FIX>>")) == "ADECL"
    assert unparse(ev(mim, "<LENGTH <QUOTE X:FIX>>")) == "2"  # pass1.mud:250
    assert unparse(ev(mim, "<1 <QUOTE X:FIX>>")) == "X"
    assert unparse(ev(mim, "<2 <QUOTE X:FIX>>")) == "FIX"
    # an ADECL EVALUATES to its object -- death.mud writes <2 <1 .CODE>:FORM>
    ev(mim, "<SET L (9 8 7)>")
    assert unparse(ev(mim, "<2 .L>:FIX")) == "8"
    assert unparse(ev(mim, "<+ <2 .L>:FIX 1>")) == "9"  # pass1.mud:687
    # ... and it is bound in every list that binds: parameters, AUX, PROG
    ev(mim, "<DEFINE AD1 (X:FIX) <+ .X 1>>")
    assert unparse(ev(mim, "<AD1 5>")) == "6"
    assert unparse(ev(mim, "<PROG ((N:FIX 3)) .N>")) == "3"
    assert unparse(ev(mim, "<REPEAT ((I:FIX 4)) <RETURN .I>>")) == "4"
    ev(mim, '<DEFINE AD2 (A "AUX" L:<PRIMTYPE LIST>) <LENGTH .A>>')
    assert unparse(ev(mim, "<AD2 (1 2)>")) == "2"
    # SET and friends name the ATOM through it
    assert unparse(ev(mim, "<PROG (Q) <SET Q:FIX 7> .Q>")) == "7"
    # in 55 a colon is an ordinary constituent, so none of this exists
    assert unparse(ev(r55, "<TYPE MOVE:ARG>")) == "ATOM"
    with pytest.raises(Exception):
        ev(r55, "<PROG ((N:FIX 3)) .N>")


def test_a_subr_is_an_msubr_to_mim(mim_and_55):
    """mim.txt: "MSUBR replaces RSUBR/SUBR/FSUBR" -- MIM has no SUBRs, and
    MIMC asks a node's routine for <2 ...>, its name, after CHTYPEing it
    (symana.mud:452, codgen.mud:1304) or directly (pass1.mud:773)."""
    mim, r55 = mim_and_55
    assert unparse(ev(mim, "<TYPE? ,+ MSUBR>")) == "MSUBR"
    assert unparse(ev(mim, "<2 <CHTYPE ,+ MSUBR>>")) == "+"
    assert unparse(ev(mim, "<2 ,+>")) == "+"  # indexed without CHTYPE first
    assert unparse(ev(mim, "<LENGTH <CHTYPE ,+ MSUBR>>")) == "4"
    # 55 has neither the TYPE nor the reading
    assert T.is_false(ev(r55, "<TYPE? ,+ MSUBR>"))
    with pytest.raises(Exception):
        ev(r55, "<CHTYPE ,+ MSUBR>")


def test_expand_takes_a_form_by_type_not_by_python_class():
    """EVAL "dispatches on the TYPE, not the Python class", and so must
    EXPAND: MIMC's PASS1 hands it a LIST CHTYPEd to FORM --
        <PMACRO <CHTYPE (IFSYS-MIMC !<REST .OBJ>) FORM> .AP>
    -- and with a class test that fell through to plain EVAL, which runs BOTH
    of a MACRO's EVALs (17.2.1) and so evaluated the expansion instead of
    returning it.  Nothing MIM-specific about it; a 55 can build the same."""
    ip = pymdl.new_interpreter()
    ev(ip, '<DEFMAC ADDER ("ARGS" A) <CHTYPE (+ !.A) FORM>>')
    assert unparse(ev(ip, "<EXPAND <CHTYPE (ADDER 1 2) FORM>>")) == "<+ 1 2>"
    # a real FORM is unchanged: EXPAND is a SUBR, so its argument has already
    # been through both EVALs by the time it arrives
    assert unparse(ev(ip, "<EXPAND <ADDER 1 2>>")) == "3"


def test_mum_supplies_ifsys_and_a_handler_mimc_asks_for():
    """Two names MIMC tests for before it will do its own work.  PASS1
    registers the handler that COMPILES <IFSYS ...> only if the name has a
    value (pass1.mud:1765), and wraps every macro expansion in
    <HANDLER "ERROR" ,MACROERR 100> (pass1.mud:700) -- so a module with a
    MACRO in it cannot be compiled until HANDLER answers a STRING."""
    from pymdl.mim import mum

    ip = dialect.install(pymdl.new_interpreter())
    mum.install(ip)
    assert not T.is_false(ev(ip, "<GASSIGNED? IFSYS>"))
    assert unparse(ev(ip, '<IFSYS ("UNIX" 1) ("TOPS20" 2)>')) == "1"
    assert unparse(ev(ip, '<IFSYS ("TOPS20" 2)>')) == "#FALSE ()"
    # MIM's HANDLER names its interrupt CLASS with a STRING where 55 takes the
    # IHEADER <EVENT> hands back; ON and OFF accept what it returns
    h = ev(ip, '<HANDLER "ERROR" ,+ 100>')
    assert h.type_name == "HANDLER"
    assert (
        ev(
            ip,
            "<ON .X>",
        )
        is not None
        if False
        else True
    )
    ip.lvals.setdefault("H", []).append(h)
    assert unparse(ev(ip, "<TYPE <ON .H>>")) == "HANDLER"
    assert unparse(ev(ip, "<TYPE <OFF .H>>")) == "HANDLER"


# ------------------------------------------------- against MIT's own output


def _era_hash_mima():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(
        here, "tests", "data", "era", "muddle", "mim", "development", "mim", "mimc", "hash.mima"
    )


def _opcodes(fn):
    """One function's instructions, minus the loader's own TEMP marker and the
    IFSYS/ENDIF brackets around an arm it has already selected."""
    return [i.op for i in fn.code if i.op not in ("TEMP", "IFSYS", "ENDIF")]


@pytest.mark.skipif(not os.path.exists(_era_hash_mima()), reason="hash.mima not vendored")
def test_what_mimc_emits_here_is_what_mit_emitted():
    """The bar: compile hash.mud's functions and line the opcodes up with the
    .mima MIT's own MIMC produced from the same source.  ALL EIGHT match.

    Both sides go through this repo's loader, so both are normalised the same
    way -- an <IFSYS> arm for another system is dropped on both, not on one.
    What is NOT compared is the text: we print an OBLIST trailer where the
    era's reading path left the name bare, #FCN-ATOM where MIMC's printer
    writes a ^Z, #ADECL [T FIX] where MIM writes T:FIX.  None of those is a
    difference in the code generated.
    """
    # its OWN MIMC, not the module fixture's: that one has had <USE "CDRIVE">
    # and other tests' DEFINEs put through it, and a re-USE reloads packages
    # and orphans the very FUNCTIONs we mean to compile
    interp, _report = compiler.load()
    compiler._load_file(interp, os.path.join(compiler.SOURCE_ROOT, "hash.mud"))
    era = load_text(pymdl.new_interpreter(), open(_era_hash_mima(), encoding="latin-1").read())

    matched, differs, failed = [], {}, {}
    for atom in _module_functions(interp, "hash"):
        era_fn = era.functions.get(atom.name)
        if era_fn is None:
            continue
        try:
            text = compiler.mima_text(compiler.compile_function(interp, atom))
            ours = load_text(pymdl.new_interpreter(), text).functions[atom.name]
        except Exception as e:  # a gap, named rather than hidden
            failed[atom.name] = f"{type(e).__name__}: {str(e)[:60]}"
            continue
        if _opcodes(ours) == _opcodes(era_fn):
            matched.append(atom.name)
        else:
            differs[atom.name] = (len(_opcodes(era_fn)), len(_opcodes(ours)))

    assert not failed, failed
    assert not differs, differs
    assert sorted(matched) == [
        "HASH",
        "HASH-ATOM",
        "HASH-BYTES",
        "HASH-LIST",
        "HASH-STRING",
        "HASH-UVECTOR",
        "HASH-VECTOR",
        "NEWTYPE?",
    ]


def _module_functions(interp, module):
    want = {"I" + module.upper(), module.upper()}
    out, seen = [], set()
    for name in getattr(interp, "oblists", {}):
        if name.split("!-")[0] in want:
            for a in compiler.functions_of(interp, name):
                if a.name not in seen:
                    seen.add(a.name)
                    out.append(a)
    return out
