"""Restored MUDBUG development tools (docs/mdl-environment ch3).

These load the authentic ITS tool sources (vendored under src/pymdl/mdl/mudbug/)
over the package system and exercise them.
"""

import io

import pytest

import pymdl
from pymdl import eval as _ev
from pymdl.mudbug import TOOLS, load_tool
from pymdl.printer import unparse
from pymdl.reader import Reader

# tools whose sources embed hand-assembled <TITLE ...> blocks: the PDP-10
# instruction forms skip (their semantics are supplied as builtins), so far
# more than one form "fails" by design.  Value = minimum MDL forms that load.
_ASM_HEAVY = {
    "NLIB": 110,
    # two OP table forms need bit ops on era literals we skip
    "OP": 496,
    # SUBRFY references two atoms its era FLOADs would define
    "SUBRFY": 68,
    # the two hand-assembled TITLEs (ADR, SYM-TO-DDT) skip as
    # forms; post-setup wires both atoms to builtins (ch7.2)
    "RDB": 11,
    # NEWLF opens SAV FILE and FIXUP FILE at top level, which are
    # not served here, so both PROGs fail at their <CLOSE .CH> with
    # CH bound to the FALSE that OPEN returned.  The 55 fails them
    # the same way -- <CLOSE <>> is FIRST-ARG-WRONG-TYPE CLOSE there
    # too (2026-08-16); pymdl used to swallow it and count the form
    # as loaded.
    "NEWLF": 76,
}


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_tool_loads(name):
    # every vendored MUDBUG tool loads as a package; at most one form is skipped
    # (a benign ENTRY conflict with a builtin, or machinery we lack).
    ip = pymdl.new_interpreter()
    rep = load_tool(ip, name)
    if name in _ASM_HEAVY:
        assert rep["ok"] >= _ASM_HEAVY[name], (name, rep)
    else:
        assert rep["ok"] >= rep["total"] - 1, (name, rep)


def _ip():
    ip = pymdl.new_interpreter()
    rep = load_tool(ip, "TRACE")
    assert rep["first_err"] is None, rep  # loads clean
    assert rep["ok"] == rep["total"]
    return ip


def test_pprint_pretty_prints_a_function():
    # docs/mdl-environment 3.1: PPRINT pretty-prints an object's structure,
    # fitting it within the line width (<13 .OUTCHAN>) using output-column
    # tracking (<14 .OUTCHAN>).  Its ENTRYs are RENTRYed to ROOT, so PPRINT is
    # callable without USE.
    import io

    ip = pymdl.new_interpreter()
    rep = load_tool(ip, "PP")
    # only the NULL entry conflicts with the builtin; everything else loads
    assert rep["ok"] >= rep["total"] - 1

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    assert ev("<APPLICABLE? ,PPRINT>") == "T"
    # a small function fits on one line
    ev("<DEFINE G (N) <COND (<0? .N> 1) (T <* .N .N>)>>")
    buf = io.StringIO()
    ip.out = buf
    _ev.evaluate(ip, Reader("<PPRINT ,G>", ip).read())
    ip.out = None
    out = buf.getvalue()
    assert "#FUNCTION" in out and "COND" in out
    # fits within the line width -> printed on one line (column tracking works)
    assert out.strip() == "#FUNCTION ((N) <COND (<0? .N> 1) (T <* .N .N>)>)"
    # a wide function must break across lines, each within the line width
    ev(
        "<DEFINE BIG (AAAAA BBBBB CCCCC) <+ .AAAAA .BBBBB .CCCCC .AAAAA .BBBBB"
        "                                   .CCCCC .AAAAA .BBBBB .CCCCC .AAAAA>>"
    )
    buf = io.StringIO()
    ip.out = buf
    _ev.evaluate(ip, Reader("<PPRINT ,BIG>", ip).read())
    ip.out = None
    big = buf.getvalue()
    assert "\n" in big.strip()  # broke across lines
    assert all(len(line) <= 80 for line in big.splitlines())
    # the args align (tab/space indentation lands on a column, not over-broken)
    assert big.count(".AAAAA") == 4


# The era's FRAMES WORKED, and it worked because it was COMPILED.  PPRINT's
# surviving source reads `<TYPE? ,FUNF FSUBR>` where the next line reads
# `<AND <ASSIGNED? .FUNF> <TYPE? ..FUNF FSUBR>>` -- the LVAL of the LVAL --
# and nothing in the archive ever SETGs FUNF, so INTERPRETED it signals
# UNASSIGNED-VARIABLE on the first frame whose function is a global, which is
# every one of them.  Every revision from 5609 through 9006255 carries it.
#
# Disassembling 7005458/mudbug/pprint.nbin with the era's own UNASSM showed
# the binary is not a fix -- slot 13 of the compiled FRAMES is
# %<RGLOC FUNF!-IPP>, the very same ,FUNF -- and showed what saves it:
# `<TYPE? ,FUNF FSUBR>` compiles to a test on the value cell's TYPE, so the
# value never materialises, nothing checks assignment, and the unassigned
# cell simply reads as "not an FSUBR".
#
# These were strict xfails, marked "if FRAMES ever works, this says so".
# pycomp open-codes that TYPE? now, so it does: COMPILED, FRAMES walks the
# chain and prints exactly what MDL 55 printed (oracle, 2026-08-12 and
# 2026-08-15).  Interpreted it still signals, which is also what the era did.
def test_frames_walks_the_control_stack():
    # docs/mdl-environment 3.1.4: FRAMES lists FUNCT and ARGS for frames down the
    # control stack (FRM/FRAME walking), stopping at TOPLEVEL.
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    # era 16.3.3: the walk starts at the last ERROR/LISTEN frame (LERR), so
    # FRAMES shows the live computation when called AT AN ERROR LEVEL -- its
    # actual era use (a bare mid-computation <FRAMES> starts at the REP's
    # LISTEN and sees only TOPLEVEL below; MDL 55 oracle, 2026-08-12).
    ev('<USE "PP">')
    assert ev("<PYCOMPILE FRAMES>") == "FRAMES"  # as the era shipped it
    ip.interactive_errors = True
    ev("<DEFINE F2 (P Q) <ERROR BREAK!-INTERRUPTS>>")
    ev("<DEFINE F1 (A) <F2 .A 99>>")
    buf = io.StringIO()
    ip.out = buf
    ip.input_lines = ["<FRAMES 5>", "<ERRET TOPLEVEL>"]
    r = unparse(_ev.evaluate(ip, Reader("<F1 7>", ip).read()))
    ip.out = None
    out = buf.getvalue()
    assert r == "TOPLEVEL"  # the ERRET's value
    # the 55's chain (2026-08-15): a FUNCTION application has no frame of
    # its own -- the EVAL of its calling form stands for it
    assert "0 ERROR\t[BREAK!-INTERRUPTS]" in out  # the walk starts at the level
    assert "1 EVAL\t[<ERROR BREAK!-INTERRUPTS>]" in out
    assert "2 EVAL\t[<F2 .A 99>]" in out
    assert "3 EVAL\t[<F1 7>]" in out
    assert "4 LISTEN\t[]" in out


def test_frand_ampersand_printer():
    # docs/mdl-environment 3.1.3: FR& supplies the real & / &1 ampersand printers
    # (RENTRYed to ROOT), which print on one line and abbreviate objects too wide
    # to fit with a '&' marker.  load_tool clears the placeholder &/&1 first.
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")  # FR& <USE>s PP
    rep = load_tool(ip, "FR&")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def run(s):
        buf = io.StringIO()
        ip.out = buf
        _ev.evaluate(ip, Reader(s, ip).read())
        ip.out = None
        return buf.getvalue()

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    assert ev("<APPLICABLE? ,&>") == "T" and ev("<APPLICABLE? ,&1>") == "T"
    assert run("<&1 [1 2 3]>") == "[1 2 3]"  # fits -> printed in full
    big = run("<&1 <IVECTOR 60 1>>")  # too wide -> abbreviated
    assert "&" in big and big != "[" + " ".join(["1"] * 60) + "]"


def _string_channel(commands):
    """An in-memory READ CHANNEL whose input is ``commands`` (for driving the
    char-level interactive tools without a TTY)."""
    from pymdl import types as T

    ch = T.Vector([T.Fix(0) for _ in range(20)]).chtype("CHANNEL")
    ch._filedata = commands
    ch._filepos = 0
    return ch


def test_edit_runs_a_session():
    # docs/mdl-environment 3.2: EDIT is the interactive structure editor; driven
    # from an in-memory input channel it opens an object, runs commands (PT =
    # pretty-print the whole open object, with the cursor), and Q quits.  Under
    # the ITS boot personality edit.mud sets E-OVERPRINT: the cursor is the
    # ZNZN overstrike glyph (Z^HN^HZ^HN), not the Tops-20 '|'.
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "EDIT">')
    ev("<DEFINE FOO (N) <+ .N 1>>")
    ch = _string_channel("PT\nQ\n")
    ip.setg("INCHAN", ch)
    ip.set_lval("INCHAN", ch)
    buf = io.StringIO()
    ip.out = buf
    _ev.evaluate(ip, Reader("<EDIT ,FOO>", ip).read())
    ip.out = None
    out = buf.getvalue()
    assert "#FUNCTION" in out and "<+ .N 1>" in out  # printed the function
    assert "Z^HN^HZ^HN" in out  # the ITS overprint cursor (backspaces caretized)


def test_edit_mutates_a_structure():
    # EDIT edits the opened structure in place: move Right 1 (cursor before the
    # 2nd element), Change the next object to 99, Quit -> (1 2 3) becomes (1 99 3).
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "EDIT">')
    ev("<SETG L (1 2 3)>")
    ch = _string_channel("R 1 C 99 Q\n")
    ip.setg("INCHAN", ch)
    ip.set_lval("INCHAN", ch)
    buf = io.StringIO()
    ip.out = buf
    _ev.evaluate(ip, Reader("<EDIT ,L>", ip).read())
    ip.out = None
    assert ev(",L") == "(1 99 3)"  # the change persisted in place


def test_frlval_shows_binding_per_frame():
    # docs/mdl-environment 3.1.4: FRLVAL shows an ATOM's binding at each frame down
    # the control stack -- exercising frame-aware <BOUND? a frame> / <LLOC a frame>.
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    # era 16.3.3: FRLVAL's walk starts at LERR (the last ERROR/LISTEN), so
    # the per-frame bindings show when it runs AT AN ERROR LEVEL, its actual
    # era use (MDL 55 oracle, 2026-08-12: the mid-computation <FRAME> is the
    # REP's LISTEN, where none of these X bindings are visible).
    ip.interactive_errors = True
    ev("<DEFINE D3 (X) <ERROR BREAK!-INTERRUPTS>>")
    ev("<DEFINE D2 (X) <D3 <* .X 10>>>")
    ev("<DEFINE D1 (X) <D2 <+ .X 1>>>")
    buf = io.StringIO()
    ip.out = buf
    ip.input_lines = ["<FRLVAL X>", "<ERRET T>"]
    _ev.evaluate(ip, Reader("<D1 5>", ip).read())  # X bound 5 -> 6 -> 60 down the stack
    ip.out = None
    out = buf.getvalue()
    # the per-frame listing shows every binding down the erring stack --
    # X = 60 (D3's caller value), 6 (D2's), 5 (D1's) -- which the old
    # mid-computation walk could not even reach
    assert "60" in out and "6" in out and "5" in out
    assert "Frame----Value" in out


# The era's FRAMES WORKED, and it worked because it was COMPILED.  PPRINT's
# surviving source reads `<TYPE? ,FUNF FSUBR>` where the next line reads
# `<AND <ASSIGNED? .FUNF> <TYPE? ..FUNF FSUBR>>` -- the LVAL of the LVAL --
# and nothing in the archive ever SETGs FUNF, so INTERPRETED it signals
# UNASSIGNED-VARIABLE on the first frame whose function is a global, which is
# every one of them.  Every revision from 5609 through 9006255 carries it.
#
# Disassembling 7005458/mudbug/pprint.nbin with the era's own UNASSM showed
# the binary is not a fix -- slot 13 of the compiled FRAMES is
# %<RGLOC FUNF!-IPP>, the very same ,FUNF -- and showed what saves it:
# `<TYPE? ,FUNF FSUBR>` compiles to a test on the value cell's TYPE, so the
# value never materialises, nothing checks assignment, and the unassigned
# cell simply reads as "not an FSUBR".
#
# These were strict xfails, marked "if FRAMES ever works, this says so".
# pycomp open-codes that TYPE? now, so it does: COMPILED, FRAMES walks the
# chain and prints exactly what MDL 55 printed (oracle, 2026-08-12 and
# 2026-08-15).  Interpreted it still signals, which is also what the era did.
def test_frmsp_framesp_lists_process_frames():
    # docs/mdl-environment 3.1.4: FRMSP's FRAMESP wraps FRAMES with a PROCESS/frame
    # spec; <FRAMESP> lists the current process's control stack.
    import io

    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")
    load_tool(ip, "FRMSP")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "PP">')
    ev('<USE "FRMSP">')
    assert ev("<APPLICABLE? ,FRAMESP>") == "T"
    # FRAMESP wraps FRAMES, so the same thing saves it: compiled, the
    # `<TYPE? ,FUNF FSUBR>` inside FRAMES is a type test on the value cell
    assert ev("<PYCOMPILE FRAMES>") == "FRAMES"
    ev("<DEFINE H2 (P Q) <FRAMESP>>")
    ev("<DEFINE H1 (A) <H2 .A 88>>")
    buf = io.StringIO()
    ip.out = buf
    r = unparse(_ev.evaluate(ip, Reader("<H1 6>", ip).read()))
    ip.out = None
    out = buf.getvalue()
    assert r == "TOPLEVEL"
    # the 55's chain: FUNCTION applications show as the EVAL of their
    # calling form (2026-08-15); FRAMESP's own interpreted frames precede
    assert "EVAL\t[<H2 .A 88>]" in out and "EVAL\t[<H1 6>]" in out


def test_debugr_loads_and_debug_is_applicable():
    # docs/mdl-environment 3.5: DEBUGR is the interactive one-step debugger.  It
    # reads <GET ,INCHAN INTERRUPT> at load (the input channel's "CHAR" interrupt
    # IHEADER), which load_tool's _PRE_SETUP provides via <EVENT "CHAR" 0 ,INCHAN>;
    # with that the whole package loads clean.  DEBUG itself drives a PROCESS-based
    # single-stepper (greenlet) reading char interrupts from the terminal, so its
    # interactive operation needs a TTY -- here we assert it loads and is callable.
    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")
    rep = load_tool(ip, "DEBUGR")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]  # 25/25, loads clean

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "DEBUGR">')
    assert ev("<APPLICABLE? ,DEBUG>") == "T"


def test_unlink_package_pure_unpurify():
    # docs/mdl-environment 3.10.4: the "UNLINK" PACKAGE (authentic source,
    # mudbug/unlink.utaa08).  UNLINK is the package's own MDL; PURE?/UNPURIFY were
    # its compiled UNPURE NBIN, supplied as builtins over ch22's purity marking.
    ip = pymdl.new_interpreter()
    rep = load_tool(ip, "UNLINK")
    # the <ENTRY> form conflicts with the PURE?/UNPURIFY builtins (benign; they
    # ARE the entries the NBIN would have provided) -- everything else loads.
    assert rep["ok"] >= rep["total"] - 1

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "UNLINK">')
    # PURE? / UNPURIFY against PURIFY's marking (ch22.9.2), through views too
    ev("<SET V [1 2 3]>")
    assert ev("<PURE? .V>") == "#FALSE ()"
    ev("<PURIFY .V>")
    assert ev("<PURE? .V>") == "T"
    assert ev("<PURE? <REST .V>>") == "T"  # same storage, any view
    assert ev("<UNPURIFY .V>") == "T"
    assert ev("<PURE? .V>") == "#FALSE ()"
    ev("<PUT .V 1 9>")
    assert ev("<1 .V>") == "9"  # writable again
    # UNLINK: repoint a linked reference-VECTOR slot back to the naming ATOM
    ev("<SETG TARGET <RSUBR [<FUNCTION () 42> TARGET <>]>>")
    ev("<SETG CALLER <RSUBR [<FUNCTION () 1> CALLER <> ,TARGET]>>")
    assert ev("<TYPE <4 ,CALLER>>") == "RSUBR"  # linked: the RSUBR itself
    assert ev("<UNLINK <>>") == "T"
    assert ev("<TYPE <4 ,CALLER>>") == "ATOM"  # unlinked: the ATOM again
    assert ev("<4 ,CALLER>") == "TARGET"


def test_debugr_one_step_display():
    # docs/mdl-environment 3.5: the one-step debugger's interactive display.  With
    # the Debugger ON, each recursive EVAL entry shows "n=> object" (or the fast
    # "n:  short-form = val" for self-evaluating/short forms), each exit "n<= result",
    # stopping at non-fast steps.  Headless drive: each stop's BREAKR REPL reads a
    # scripted ^N (<INTERRUPT ,CHAR-INT ,NEXT-CHAR ,INCHAN> -- the handler runs on
    # the debugger PROCESS's own stack and DISMISSes into READER's DEBUG-RDR).
    ip = pymdl.new_interpreter()
    load_tool(ip, "PP")
    rep = load_tool(ip, "DEBUGR")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "DEBUGR">')
    ev("<DEFINE SQ (X) <* .X .X>>")
    ip.input_lines = ["<INTERRUPT ,CHAR-INT!-IDEBUGR ,NEXT-CHAR!-IDEBUGR ,INCHAN>"] * 30
    buf = io.StringIO()
    ip.out = buf
    r = ev("<DEBUG <SQ 3>>")
    ip.out = None
    assert r == "9"  # the stepped target's value
    out = buf.getvalue()
    # Depths are FRAME-COUNTs of EVAL frames on MAIN's control stack relative
    # to the count at BEGIN-CHAR.  The MDL 55 (compiled DEBUGR from LIBMUD,
    # 2026-08-15) shows ``1=> <SQ 3>``: its compiled DEBUG adds no EVAL frames
    # of its own.  DEBUG runs INTERPRETED here, so its <SET OBJ <EVAL .OBJ>>
    # and <EVAL .OBJ> are visible steps and the count sits one higher from
    # <SQ 3> down -- an interpreted-tool artifact (the compiled FR& NBIN,
    # test_era_binaries, walks the exact era chain).
    assert "0=> <SET OBJ!-IDEBUGR <EVAL .OBJ!-IDEBUGR>>" in out  # level entry
    assert "1=> <EVAL .OBJ!-IDEBUGR>" in out
    assert "2=> <SQ 3>" in out  # nested entries at real depths
    assert "3=> <* .X .X>" in out
    assert "4:  .X" in out  # FORM-FAST short-form display
    assert "3<= 9" in out  # level exit with the result


def test_dfl_loads_named_functions_from_source(tmp_path):
    # docs/mdl-environment 3.10.1: DFL ("Debugging Fload") loads the interpreted
    # source of specific named FUNCTIONs from a larger file into the running
    # environment -- for debugging an already-running system.  DFL scans the file
    # for "<DEFINE name ..." (via ACCESS/READSTRING) and EVALs just those.  READST,
    # a compiled RSUBR absent from the text source, is supplied by load_tool's
    # _POST_SETUP.
    (tmp_path / "prog.mud").write_text(
        '<DEFINE FOO () 111>\n<DEFINE BAR (X) <* .X 2>>\n<DEFINE BAZ () "hi">\n'
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    rep = load_tool(ip, "DFL")
    # loads except the <USE "UNLINK"> (RSUBR/pure-page machinery, out of scope)
    assert rep["ok"] >= rep["total"] - 1

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "DFL">')
    assert ev("<APPLICABLE? ,DFL>") == "T"
    # a single function is loaded from the file and callable
    assert ev("<GASSIGNED? FOO>") == "#FALSE ()"
    assert ev('<DFL FOO "prog.mud">') == "(FOO)"
    assert ev("<FOO>") == "111"
    # several at once (a structure of names); the default file is remembered
    assert ev('<DFL (BAR BAZ) "prog.mud">') == "(BAZ BAR)"
    assert ev("<BAR 21>") == "42" and ev("<BAZ>") == '"hi"'
    # reload after editing the source -- the debugging use case (needs .REDEFINE)
    (tmp_path / "prog.mud").write_text("<DEFINE FOO () 999>\n")
    ev("<SET REDEFINE T>")
    assert ev("<DFL FOO>") == "(FOO)"  # default file = last DFLed
    assert ev("<FOO>") == "999"


def test_findatom_exact_and_wildcard_search():
    # docs/mdl-environment 3.8: FINDATOM searches atoms by name (exact or with the
    # = / * wildcards), reporting GASSIGNED/type info.
    import io

    ip = pymdl.new_interpreter()
    rep = load_tool(ip, "FINDATOM")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    def find(spec):
        buf = io.StringIO()
        ip.out = buf
        _ev.evaluate(ip, Reader('<FINDATOM "%s">' % spec, ip).read())
        ip.out = None
        return buf.getvalue()

    ev('<USE "FINDATOM">')
    assert ev("<APPLICABLE? ,FINDATOM>") == "T"
    ev("<SETG MYUNIQUEVAR 42>")
    out = find("MYUNIQUEVAR")
    assert "MYUNIQUEVAR" in out and "Found 1" in out
    # wildcards: '*' matches any run, so MYUNIQ* finds it
    assert "Found 1" in find("MYUNIQ*")
    assert "MYUNIQUEVAR" in find("*UNIQUE*")


def test_trace_loads_and_is_usable():
    ip = _ip()

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "TRACE">')
    assert ev("<APPLICABLE? ,TRACE>") == "T"
    assert ev("<APPLICABLE? ,UNTRACE>") == "T"


def test_trace_function_end_to_end():
    # docs/mdl-environment 3.6: TRACE wraps a function (CHTYPE to TFUNCTION +
    # APPLYTYPE dispatch to TRACER) so calls print Entering/Leaving lines.
    ip = _ip()

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "TRACE">')
    ev("<DEFINE FACT (N) <COND (<0? .N> 1) (T <* .N <FACT <- .N 1>>>)>>")
    ev("<TRACE FACT>")
    # by IDENTITY, not by print: TYPE answers the atom the NEWTYPE was
    # registered under (TFUNCTION!-TRACE), and after <USE "TRACE"> that very
    # atom is first on the path, so a bare TFUNCTION here reads AS it -- the
    # era listener shows "TFUNCTION" for the same reason.  Bare unparse() has
    # no path and renders the registry key, so a string compare would pin the
    # harness's rendering rather than the era's answer.
    assert ev("<==? <TYPE ,FACT> TFUNCTION>") == "T"
    buf = io.StringIO()
    ip.out = buf
    res = ev("<FACT 3>")
    ip.out = None
    out = buf.getvalue()
    assert res == "6"
    assert out.count("Entering FACT") == 4  # 3,2,1,0
    assert out.count("Leaving FACT") == 4
    assert "Leaving FACT with 6" in out
    # UNTRACE restores the original FUNCTION
    ev("<UNTRACE FACT>")
    assert ev("<TYPE ,FACT>") == "FUNCTION"
    assert ev("<FACT 4>") == "24"


def _crlf(p, text):
    p.write_text(text.replace("\n", "\r\n"))


def test_rdfl_reloads_setged_objects(tmp_path):
    # docs/mdl-environment 3.10.2: RDFL is DFL for <SETG -- "will work to reload
    # any SETGed object, not just RSUBRs".  (The authentic scan math assumes
    # ITS-format CRLF files, as the vendored sources are.)
    _crlf(tmp_path / "prog.mud", '<DEFINE AA (X) <+ .X 1>>\n<SETG CC 42>\n<SETG DD "hello">\n')
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    load_tool(ip, "PP")
    load_tool(ip, "DFL")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ip.out = io.StringIO()
    ev('<USE "DFL">')
    assert ev('<RDFL CC "prog.mud">') == "(CC)"
    assert ev(",CC") == "42"
    assert ev("<RDFL DD>") == "(DD)"  # file defaults to the last RDFLed
    assert ev(",DD") == '"hello"'


def test_un_dfl_writes_edited_function_back(tmp_path):
    # docs/mdl-environment 3.10.3: UN-DFL writes a DFLed FUNCTION back into its
    # source file after editing, splicing prefix and tail around the new text.
    _crlf(
        tmp_path / "prog.mud", "<DEFINE AA (X) <+ .X 1>>\n<DEFINE BB (X) <* .X 2>>\n<SETG CC 42>\n"
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    load_tool(ip, "PP")
    load_tool(ip, "DFL")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ip.out = io.StringIO()
    ev('<USE "DFL">')
    assert ev('<DFL BB "prog.mud">') == "(BB)"
    ev("<SET REDEFINE T>")
    _ev.evaluate(ip, Reader("<DEFINE BB (X) <* .X 9>>", ip).read())
    assert ev("<UN-DFL BB>") == "BB"
    text = (tmp_path / "prog.mud").read_text().replace("\r", "")
    assert "<DEFINE BB (X) <* .X 9>>" in text  # the edit, written back
    assert "<DEFINE AA (X) <+ .X 1>>" in text  # prefix intact
    assert "<SETG CC 42>" in text  # tail intact
    assert "<* .X 2>" not in text  # the old body is gone


def test_env_features_and_eval_when():
    # docs/mdl-environment 3.12: the ENV package (authentic source) -- FEATURES
    # add/remove, FEATURE?, and EVAL-WHEN's presence/absence conditionals.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    rep = load_tool(ip, "ENV")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "ENV">')
    assert ev('<FEATURES "COMPILER" GLUE>') == '("GLUE" "COMPILER")'
    assert ev('<FEATURE? "COMPILER">') == "T"
    assert ev('<FEATURE? "NOPE">') == "#FALSE ()"
    ev("<EVAL-WHEN COMPILER <SETG EW1 1>>")
    ev("<EVAL-WHEN NOPE <SETG EW2 2>>")
    ev("<EVAL-WHEN (<> NOPE) <SETG EW3 3>>")  # absence form
    assert ev("<GASSIGNED? EW1>") == "T"
    assert ev("<GASSIGNED? EW2>") == "#FALSE ()"
    assert ev("<GASSIGNED? EW3>") == "T"
    ev('<FEATURES <> "COMPILER">')  # FALSE first arg removes
    assert ev('<FEATURE? "COMPILER">') == "#FALSE ()"


def test_pinfo_lists_package_entries():
    # docs/mdl-environment 3.9: PCK-INFO lists a loaded PACKAGE's entries (with
    # value information and a count); needs PP for its INDENT-TO.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    load_tool(ip, "PP")
    load_tool(ip, "TRACE")
    rep = load_tool(ip, "PINFO")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "PINFO">')
    ip.out = buf = io.StringIO()
    ev('<PCK-INFO "TRACE">')
    out = buf.getvalue()
    assert "UNTRACE" in out and "Gassigned FUNCTION" in out
    assert "TRACE" in out


def test_group_load_builds_a_group(tmp_path):
    # docs/mdl-environment 3.4: GROUP-LOAD (authentic GRLOAD source) loads a file
    # as a *group*: the file's objects as the LVAL of group-name, definitions
    # evaluated, the source file recorded on the CHANNEL association, and each
    # FUNCTION's (start end) character offsets under <GLOC name>/DEFINE.
    _crlf(
        tmp_path / "myprog.mud",
        "<DEFINE TOPFN (X) <HELPER .X 1>>\n<DEFINE HELPER (A B) <+ .A .B>>\n<SETG GVX 7>\n",
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")
    rep = load_tool(ip, "GRLOAD")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "GRLOAD">')
    assert ev('<GROUP-LOAD "myprog.mud" MYGRP>') == "MYGRP"
    grp = ev(".MYGRP")
    assert grp.startswith("(<DEFINE TOPFN") and "<SETG GVX 7>" in grp
    assert ev("<TOPFN 4>") == "5"  # the group was evaluated
    assert ev("<GET MYGRP CHANNEL>").startswith('("myprog" "mud"')
    offs = ev("<GET <GLOC TOPFN> DEFINE>")
    assert offs.startswith("(0 ")  # (start end group)


def test_group_dump_round_trip(tmp_path):
    # docs/mdl-environment 3.4: GROUP-DUMP writes a group back out -- functions
    # unchanged since GROUP-LOAD are copied from the original input file; a
    # changed function (its <GLOC name>/DEFINE association removed, as EDIT
    # does) is printed from core.
    _crlf(
        tmp_path / "myprog.mud",
        "<DEFINE TOPFN (X) <HELPER .X 1>>\n<DEFINE HELPER (A B) <+ .A .B>>\n<SETG GVX 7>\n",
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()
    load_tool(ip, "PP")
    load_tool(ip, "EDIT")
    load_tool(ip, "GRLOAD")

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "GRLOAD">')
    ev('<GROUP-LOAD "myprog.mud" MYGRP>')
    ip.out = io.StringIO()
    assert ev('<GROUP-DUMP "dumped.mud" MYGRP>') == "MYGRP"
    out = (tmp_path / "dumped.mud").read_text().replace("\r", "")
    assert "<DEFINE TOPFN (X) <HELPER .X 1>>" in out  # copied from the source
    assert "<SETG GVX 7>" in out
    # now change HELPER in core and mark it changed; the dump prints it fresh
    ev("<PUT <2 .MYGRP> 4 '<* .A .B 5>>")  # new body in the group
    ev("<PUT <GLOC HELPER> DEFINE>")  # assoc removed = changed
    ip.out = io.StringIO()
    assert ev('<GROUP-DUMP "dumped2.mud" MYGRP>') == "MYGRP"
    out2 = (tmp_path / "dumped2.mud").read_text().replace("\r", "")
    assert "<* .A .B 5>" in out2  # the edited body, from core
    assert "<DEFINE TOPFN (X) <HELPER .X 1>>" in out2  # others still copied


def test_critic_analyzes_a_group(tmp_path):
    # docs/mdl-environment 3.11: CRITIC's full group analysis -- unused
    # functions/globals, the call graph, DECL and undefined-function complaints.
    # Run with <DECL-CHECK <>>: the authentic source's own FATHER-LIST #DECL
    # predates its FATHER NEWTYPE, so it never ran under checking on real MDL
    # either.
    _crlf(
        tmp_path / "myprog.mud",
        "<DEFINE TOPFN (X) <HELPER .X 1>>\n<DEFINE HELPER (A B) <+ .A .B>>\n"
        "<DEFINE DEADFN () <NOSUCH-FN>>\n<SETG GVX 7>\n",
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()
    for t in ("PP", "EDIT", "GRLOAD", "CRITIC"):
        load_tool(ip, t)

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "GRLOAD">')
    ev('<USE "CRITIC">')
    ev('<GROUP-LOAD "myprog.mud" MYGRP>')
    ev("<DECL-CHECK <>>")
    ip.out = buf = io.StringIO()
    ev("<CRITIC MYGRP ,OUTCHAN>")
    out = buf.getvalue()
    assert "CRITIC's Review of Group" in out
    assert "Internal Functions never called" in out and "DEADFN" in out
    assert "Internal Globals never used" in out and "GVX" in out
    assert "Calls undefined function NOSUCH-FN" in out
    assert "Called-by" in out and "HELPER" in out  # the call graph
    assert "FUNCTION has no DECL" in out


def test_purity_and_clean_packages(tmp_path):
    # env-manual 6.5: the authentic PURITY and CLEAN packages run the 6.5.3
    # purification recipe over ch22's real purity: CLEANUP censuses the oblists
    # (DECL sharing, purifiable-structure list -> ,PURELST), GROUP-PURIFY
    # purifies a group's compiled objects, and both tear down cleanly.  The
    # compiled-only primitives they FLOAD from NBINs (PUREQ, HASHER) are
    # supplied as builtins.
    _crlf(
        tmp_path / "myprog.mud",
        "<DEFINE TOPFN (X) <HELPER .X 1>>\n<DEFINE HELPER (A B) <+ .A .B>>\n<SETG GVX 7>\n",
    )
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()
    for t in ("PP", "EDIT", "GRLOAD", "PURITY", "CLEAN"):
        rep = load_tool(ip, t)
        assert rep["ok"] >= rep["total"] - 1, (t, rep)

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "GRLOAD">')
    ev('<USE "PURITY" "CLEAN">')
    ev('<GROUP-LOAD "myprog.mud" MYGRP>')
    ip.out = io.StringIO()
    assert ev("<TYPE <CLEANUP>>") == "VECTOR"  # the census summary
    assert ev("<TYPE ,PURELST>") == "LIST"  # the purifiable list
    ip.out = buf = io.StringIO()
    assert ev("<GROUP-PURIFY MYGRP ,OUTCHAN>") == '"DONE"'
    assert "BEGINNING PURIFICATION" in buf.getvalue()
    assert ev("<KILL:PURITY>") == '"KILLED"'
    assert ev("<FLUSH-CLEANUP>") == '"PACKAGE REMOVED"'


def test_unassm_disassembles_machine_code():
    # env-manual 7.3: the authentic UNASSM package (pure MDL, with its
    # "BTB;NEW VECS" opcode tables vendored alongside) converts binary code
    # back to MDL-assembler source.  pymdl never executes PDP-10 code, but the
    # data-level #CODE words of an RSUBR disassemble for real -- corpus
    # NBIN/FBIN archaeology.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    load_tool(ip, "PP")
    rep = load_tool(ip, "UNASSM")
    assert rep["ok"] >= rep["total"] - 1  # the era-FLOAD PRINTTYPE form

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev('<USE "UNASSM">')
    assert ev("<LENGTH ,INSTRUCTION-VEC>") == "512"  # the full opcode table
    # MOVE 1,1 / ADDI 1,5 / POPJ 17, -- a tiny machine-code RSUBR
    ev("<SETG MC <RSUBR [<CHTYPE ![*200040000001* *271040000005* *263740000000*!] CODE> MC <>]>>")
    ip.out = buf = io.StringIO()
    assert ev("<UNASSEMBLE ,MC ,OUTCHAN <>>") == "T"
    out = buf.getvalue()
    assert "<TITLE MC>" in out
    assert "<MOVE" in out and "<ADDI" in out and "<POPJ" in out
    assert "A" in out and "P*" in out  # the MDL register names


def test_mend_steps_with_substitution_display():
    # docs/mdl-environment 3.6: MEND, the earlier PROCESS-based stepper
    # (mudbug/mend.ujmb22).  <MEND> spawns MEND-PROCESS, 1STEPs its resumer,
    # and returns "MENDING"; thereafter each top-level form is stepped with
    # the signature display: the object at each level, a | cursor at the
    # argument being evaluated, and evaluated arguments substituted IN PLACE
    # (<* | .X> -> <* 6 |> -> <* 6 6> -> 36).  Headless: MSLEEP 0, the
    # separator/GOXY escapes paint into the captured output.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    rep = load_tool(ip, "MEND")
    assert rep["first_err"] is None and rep["ok"] == rep["total"]

    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "MEND">')
    ev("<DEFINE SQ (X) <* .X .X>>")
    assert ev("<MINIT 0>") == "T"
    ip.out = io.StringIO()
    assert ev("<MEND>") == '"MENDING"'
    assert ev("<SQ 6>") == "36"  # stepped value comes back right
    assert ev("<SQ <+ 2 3>>") == "25"
    out = ip.out.getvalue()
    assert "next____print____auto__" in out  # the separator command line
    for needle in (
        "\t<SQ 6>",
        "\t<* | .X>",  # cursor at the live argument
        "\t<* 6 |>",
        "\t<* 6 6>",  # in-place substitution
        "\t<SQ |>",
        "\t<SQ 5>",
    ):  # outer args substitute too
        assert needle in out, needle


import os

from eradata import ARCHIVE

_CORPUS_7005458 = os.path.join(ARCHIVE, "7005458")


def test_glue_pdump_era_pipeline(tmp_path):
    # env-manual ch6 via muddle/secret.34's own recipe ("Making an FBIN from
    # an NBIN"), all authentic programs: GROUP-LOAD a real 1981 NBIN with
    # .GLUE set (the compiler's glue bits attach, §6.2); GROUP-GLUE -- ELMER,
    # muddle/elmer.ubt149 -- glues the group into one big RSUBR; PDUMP
    # (muddle/pdump.22) writes the FBIN plus SAVnn/FIXnn on MUDTMP, uniquing
    # the name against the site SAV database (FINDAT exists -> 1FINDA, the
    # leading-digit convention); the maintainer demon adds them to the
    # pure-mapping library; and SAV-BLOCK reads the glued code back exactly.
    import shutil

    import pymdl
    from pymdl import ndem
    from pymdl.printer import unparse as up

    for d in ("mudbug", "mudsav", "mudtmp"):
        (tmp_path / d).mkdir()
    shutil.copy(
        os.path.join(_CORPUS_7005458, "mudbug", "findat.nbin"), tmp_path / "mudbug" / "findat.nbin"
    )
    # BUILD the databases instead of copying 25 MB of somebody's 1976 library
    # to have somewhere to put two blocks.  Empty is the honest starting point:
    # what this test checks is the round trip -- glue, PDUMP, the demon adds,
    # SAV-BLOCK reads back -- and starting from a copy of the real library
    # meant mutating a copy of an era artifact to prove it.
    ndem.create(str(tmp_path / "mudsav" / "sav.file"))
    ndem.create(str(tmp_path / "mudsav" / "fixup.file"))
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    for t in ("GRLOAD", "GLUE", "PDUMP"):
        load_tool(ip, t)

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    def evs(s):
        return up(ev(s))

    evs('<USE "GRLOAD" "GLUE" "PDUMP">')
    evs("<BLOCK (<ROOT>)> <SET GLUE T> <ENDBLOCK>")
    evs('<GROUP-LOAD "MUDBUG;FINDAT NBIN" FINDAT!- >')
    assert evs("<GROUP-GLUE FINDAT!- >") == '"DONE"'
    glued = [w.value for w in ev("<1 ,FINDATOM!-FINDATOM!-PACKAGE>").items]
    assert len(glued) > 1000  # one big glued RSUBR
    assert evs("<PDUMP FINDAT!- >") == '"DUMPED"'
    # the FBIN leads with the real name form, as secret.34 II documents.
    # Into an empty library UNIQUE-FILE's first candidate -- the bare name,
    # truncated to ITS's six characters -- is free, so no digit is prepended.
    fbin = (tmp_path / "findat.fbin").read_text(encoding="latin-1")
    assert fbin.startswith('\'<PCODE "FINDAT">')
    assert '<PACKAGE "FINDATOM">' in fbin
    assert (tmp_path / "mudtmp" / "findat.sav55").is_file()
    assert (tmp_path / "mudtmp" / "findat.fix55").is_file()
    # the demon migrates MUDTMP into the site databases (4.2.1)...
    log = ndem.run(str(tmp_path))
    assert "ADDING FILE\tFINDAT\tSAV55" in log
    assert "ADDING FILE\tFINDAT\tFIX55" in log
    # ...and the library serves our glued code back, word for word
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    back = pymdl.evaluate_str('<SAV-BLOCK "FINDAT" "MUDSAV;SAV FILE">', jp)
    bws = [w.value for w in back.items]
    assert bws[: len(glued)] == glued
    # Now that FINDAT is on file, UNIQUE-FILE must walk to its next candidate:
    # <STRING <UNPARSE 1> "FINDATOM"> truncated to six -- "1FINDA".  This is
    # the uniquifier loop of pdump.mud, and dumping into a library we built
    # ourselves is the only way to put it under a test deliberately.
    assert evs("<PDUMP FINDAT!- >") == '"DUMPED"'
    fbin = (tmp_path / "findat.fbin").read_text(encoding="latin-1")
    assert fbin.startswith('\'<PCODE "1FINDA">')
    assert (tmp_path / "mudtmp" / "1finda.sav55").is_file()
    log = ndem.run(str(tmp_path))
    assert "ADDING FILE\t1FINDA\tSAV55" in log


def test_assembler_runs_both_passes(tmp_path):
    # env-manual ch7: the MDL assembler itself (CODING, mprog/assem.undr88)
    # assembles a real hand-written source (muddle/hasher.ujil05) with NO
    # assembly errors, and the output matches MIT's own era-assembled
    # hasher.nbin word for word except the two JRSTs to interpreter symbols
    # (FINIS/MPOPJ), whose right halves are OUR symbol table's addresses --
    # the documented FIXUP relocation (ch7.1.4: "if the symbol gets a
    # different value in a new MDL, the code can be fixed up").  The
    # backquote readability marker reads as a separator (ch17.1.3.1); the
    # OP package supplies opcodes and both register fields; SQUOTA answers
    # from MUDSAV;SQUOZE TAB55 or says FALSE -- the FALSE is load-bearing
    # (it is what lets opcodes fall through to their OP GVALs).
    import shutil

    import pymdl
    from pymdl.printer import unparse as up

    for d in ("muddle", "mudsav"):
        (tmp_path / d).mkdir()
    shutil.copy(
        os.path.join(_CORPUS_7005458, "muddle", "hasher.ujil05"),
        tmp_path / "muddle" / "hasher.ujil05",
    )
    shutil.copy(
        os.path.join(_CORPUS_7005458, "mudsav", "squoze.tab55"),
        tmp_path / "mudsav" / "squoze.tab55",
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "CODING")

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    up(ev('<USE "CODING">'))
    up(ev("<SET MESSAGE-CHANNEL ,OUTCHAN>"))
    ip.out = io.StringIO()
    r = pymdl.evaluate_str('<FILE-ASSEMBLE "MUDDLE;HASHER UJIL05" "MUDDLE;HASHER NBIN" T>', ip)
    out = ip.out.getvalue()
    assert up(r) == "(HASHER)"  # the group it assembled
    assert "ASSEMBLY ERROR" not in out  # a clean two-pass assembly
    rsubr = ev("<1 ,HASHER>")  # the code vector
    assert rsubr.type_name == "CODE"
    ours = [w.value & 0o777777777777 for w in rsubr.items]
    # MIT's own assembly of the same source, from the corpus
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = _CORPUS_7005458
    load_tool(jp, "GRLOAD")

    def ej(s):
        jp.out = io.StringIO()
        return pymdl.evaluate_str(s, jp)

    up(ej('<USE "GRLOAD">'))
    up(ej('<GROUP-LOAD "MUDDLE;HASHER NBIN" E!- >'))
    era = [w.value & 0o777777777777 for w in ej("<1 ,HASHER>").items]
    assert len(ours) == len(era) == 35
    # with ch19.9 fixup application at load, MIT's own binary is rewritten
    # to OUR symbol table's addresses -- and the two assemblies are now
    # IDENTICAL, all 35 words
    assert ours == era
    assert ours[3] == 0o254000000000 | 0o703120  # JRST FINIS  (tab55)
    assert ours[26] == 0o254000000000 | 0o763432  # JRST MPOPJ  (tab55)


def test_read_table_translates_char_to_whitespace():
    # ch17.1.3.1: a read-table entry that maps a character to a whitespace
    # CHARACTER makes it a separator -- the mechanism the assembler's
    # backquote-before-opcode marker relies on.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

    ev("<SET READ-TABLE <IVECTOR 128 '0>>")
    ev("<PUT .READ-TABLE <+ <ASCII !\\`> 1> !\\ >")  # backquote -> space
    # `FOO now reads as a bare FOO (the backquote vanished), not `FOO
    got = Reader("(`FOO BAR)", ip).read()
    assert [a.name for a in got.items] == ["FOO", "BAR"]


@pytest.mark.xfail(
    strict=True,
    reason=(
        "SUBRFY's glue pass skips one glue code per internal entry, compensating "
        "for a code-removal pass THE ERA ITSELF RETIRED -- UPDATE-M's whole body "
        "is commented out 'It is no longer applicable', as are <SET PUTIN <>> and "
        "the <SET CODE <SUBSTRUC ...>>, each labelled obsolete.  The compensation "
        "was left behind, so with the entry words kept the glue stream "
        "desynchronizes after the first internal entry, the wrong words relocate, "
        "and SUBRFY dies unmarshalling a bad type code.  Present in every "
        "preserved revision, ubtb47 through ubtb75.  We run era source as it is "
        "rather than patch it at load, so the tool is broken here as its "
        "surviving source is; the era ran a compiled SUBRFY built from a revision "
        "that did not survive.  Kept strict: if it ever works, this says so."
    ),
)
def test_subrfy_runs_end_to_end(tmp_path):
    # ch6.4: SUBRFY exercised end to end -- the group transforms (RSUBRs
    # rewired to the SUBR calling tier, location-absolute, with an
    # internal-entry table), purifies, and the preload file GROUP-DUMPs.
    # The transform is behavior-preserving: the rewired code executes on the
    # emulator and answers exactly what it answered before SUBRFY.
    import shutil

    src = os.path.join(ARCHIVE, "9006255/librm4/s-to-6.nbin")
    (tmp_path / "librm4").mkdir()
    (tmp_path / "mudtmp").mkdir()
    shutil.copy(src, tmp_path / "librm4" / "s-to-6.nbin")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "GRLOAD")
    load_tool(ip, "SUBRFY")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    for u in ("GRLOAD", "PURITY", "SUBRFY"):
        ev('<USE "%s">' % u)
    cases = ("ABC", "MUDDLE", "hello", "", "ZORK12")

    def sixbit(s):  # the era answer
        w = 0
        for k, c in enumerate(s.upper()[:6].ljust(6)):
            w |= ((ord(c) - 0o40) & 0o77) << (30 - 6 * k)
        return w - (1 << 36) if w & (1 << 35) else w

    ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6G>')
    before = [ev('<S-TO-6!-  "%s">' % a) for a in cases]
    assert before == [str(sixbit(a)) for a in cases]  # RSUBR-tier baseline

    ev("<BLOCK (<ROOT>)> <SET GLUE T> <ENDBLOCK>")
    ev("<SET KEEP-FIXUPS T>")
    ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6G>')
    assert ev('<SUBRFY S6G "MUDTMP;S6 PRELOAD">') == '"DONE"'
    assert ev("<PURE? <1 ,S-TO-6!- >>") == "T"  # purified
    out = (tmp_path / "mudtmp" / "s6.preload").read_text()
    assert "S-TO-6" in out  # the dumped group

    # the finish line: the SUBRFYed code runs and agrees with itself
    after = [ev('<S-TO-6!-  "%s">' % a) for a in cases]
    assert after == before


def test_iopcs_is_the_backquote_read_macro():
    # BTB;OPHACK's ` macro, as a pymac peer of NT.NBIN's compiled OPCS: read a
    # mnemonic and answer its OPCODE word.  With no OPS.VEC on the site it
    # falls back to the OP package's own OPCODE GVALs.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    load_tool(ip, "OP")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev("<SET READ-TABLE <SETG READ-TABLE <IVECTOR 128 0>>>")
    ev('<PUT ,READ-TABLE <+ <ASCII !"`> 1> ,IOPCS>')
    # OPCODE here is the OP oblist's NEWTYPE and OP is NOT on this test's
    # path (a bare OPCODE reads as a different atom -- <==? OPCODE <TYPE ...>>
    # is #FALSE), so the trailered print is the era's own: TYPE answers the
    # registered atom, and an atom not reachable bare prints its trailer.
    # The old expectation of "OPCODE" pinned the days when TYPE minted a
    # fresh bare atom, which broke <=?> against the DECL atom (the compiler's
    # own BAD AUX/OPT INIT cluster).
    assert ev("<TYPE <QUOTE `MOVE>>") == "OPCODE!-OP"
    assert ev("<CHTYPE <QUOTE `MOVE> FIX>") == ev("<CHTYPE ,MOVE!-OP!-PACKAGE FIX>")
    # a name that is not in the table is the era's own error
    from pymdl.env import MDLError as _E

    with pytest.raises(_E):
        ev("<QUOTE `NOSUCHOP>")


def test_edit_macro_facility_runs_the_macro_string():
    # env-manual 3.2.2.6: "M macro ... takes either a STRING or something which
    # EVALs to a STRING and performs all of the commands in the STRING", with an
    # ESC between commands; "I! fix macro" (also called DO) loops the macro; SU
    # is internally DO * "S old$LC new".  edit.mud runs them by OPENing an
    # INTERNAL channel over the macro string (MACSET's
    # <OPEN "READ" "INT:EDIT;MACRO CHAN" ,RDR>) and rebinding INCHAN to it.
    # MDL 55 (2026-08-16) reads "1<ESC>C 99<ESC>" off such a channel as 1, C, 99.
    import io

    def run(cmds, initial="(1 2 3 4 5)"):
        ip = pymdl.new_interpreter()
        load_tool(ip, "PP")
        load_tool(ip, "EDIT")

        def ev(s):
            return unparse(_ev.evaluate(ip, Reader(s, ip).read()))

        ev('<USE "EDIT">')
        ev("<SETG L %s>" % initial)
        ch = _string_channel(cmds)
        ip.setg("INCHAN", ch)
        ip.set_lval("INCHAN", ch)
        buf = io.StringIO()
        ip.out = buf
        try:
            _ev.evaluate(ip, Reader("<EDIT ,L>", ip).read())
        except Exception:
            pass  # the scripted channel runs dry at the end
        ip.out = None
        return buf.getvalue(), ev(",L")

    # M: right one, then change the object there
    _, val = run('M "R 1\x1bC 99\x1b"\nQ\n', "(1 2 3)")
    assert val == "(1 99 3)"
    # DO: the same macro three times, then a change at the cursor it left
    _, val = run('DO 3 "R 1\x1b"\nC 99\nQ\n')
    assert val == "(1 2 3 99 5)"
    # SU new old: substitute throughout, and say how many passes it made
    out, val = run("SU 99 2\nQ\nQ\n", "(1 2 3 2 5)")
    assert val == "(1 99 3 99 5)"
    assert "ITERATION ENDED AFTER 2 PASSES" in out


def test_frames_interpreted_still_signals_as_the_era_did():
    """The other half of the same fact, kept explicit.

    COMPILED, FRAMES walks the chain (above).  INTERPRETED it signals
    UNASSIGNED-VARIABLE on `,FUNF`, because the surviving PPRINT source says
    `,FUNF` where it means `,.FUNF` and nothing in the archive SETGs FUNF.
    That is not pymdl being fragile -- it is what MDL 55 did with the same
    source, and it is why the era shipped PPRINT compiled.

    If this ever starts passing interpreted, something has quietly patched
    era source on the way in, which this project does not do.
    """
    import pytest

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    load_tool(ip, "PP")
    pymdl.evaluate_str('<USE "PP">', ip)
    with pytest.raises(Exception) as ei:
        pymdl.evaluate_str("<PROG () <FRAMES>>", ip)
    assert "FUNF" in str(ei.value)


def test_subrfy_the_one_step_that_breaks_it(tmp_path, monkeypatch):
    """WHICH step of SUBRFY's surviving source breaks it, demonstrated.

    The glue pass "skips one glue code per internal entry",
    compensating for a code-removal pass the era itself retired.  That was a
    reading of the source.  This runs the experiment: the same end-to-end
    flow twice, once with the era text and once with that single extra
    `<SET GLUE-BITS <REST .GLUE-BITS>>` removed from a COPY.

    Era text: SUBRFY reports DONE, and the transformed code then fails to
    execute -- the desynchronized glue relocated the wrong words.
    Step removed: DONE, and the transformed code answers exactly what it
    answered before, for every case.

    Two things follow.  The fault is precisely that one step, not the
    surrounding pass; and pymdl's own machinery -- the SUBR calling tier, the
    purify, the emulator -- is correct, because the identical flow is
    behaviour-preserving the moment the relocation is right.

    The vendored file is NOT patched, here or anywhere: the copy lives in
    tmp_path and `_tool_path` is redirected at it for one of the two runs.
    We run era source as it is; this says what it would take, not what we do.
    """
    import shutil

    import pymdl.mudbug as MB

    src = open(MB._tool_path("subrfy.mud"), encoding="latin-1").read()
    SKIP = "\t\t  <SET GLUE-BITS <REST .GLUE-BITS>>\n\t\t  <SET BIT <CHTYPE <1 .GLUE-BITS> FIX>>)>"
    assert SKIP in src, "subrfy.mud's glue skip moved: see this test's docstring"
    patched = tmp_path / "subrfy-noskip.mud"
    patched.write_text(src.replace(SKIP, "\t\t  T)>", 1), encoding="latin-1")

    def flow(tool_path):
        root = tmp_path / ("p" if tool_path else "e")
        (root / "librm4").mkdir(parents=True)
        (root / "mudtmp").mkdir()
        shutil.copy(
            os.path.join(ARCHIVE, "9006255", "librm4", "s-to-6.nbin"),
            root / "librm4" / "s-to-6.nbin",
        )
        with monkeypatch.context() as mp:
            if tool_path:
                orig = MB._tool_path
                mp.setattr(
                    MB,
                    "_tool_path",
                    lambda f: str(tool_path) if f.lower().startswith("subrfy") else orig(f),
                )
            ip = pymdl.new_interpreter()
            ip.out = io.StringIO()
            ip._file_root = str(root)
            load_tool(ip, "GRLOAD")
            load_tool(ip, "SUBRFY")

            def ev(s):
                ip.out = io.StringIO()
                return unparse(pymdl.evaluate_str(s, ip))

            for u in ("GRLOAD", "PURITY", "SUBRFY"):
                ev('<USE "%s">' % u)
            cases = ("ABC", "MUDDLE", "hello", "", "ZORK12")
            ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6G>')
            before = [ev('<S-TO-6!-  "%s">' % a) for a in cases]
            ev("<BLOCK (<ROOT>)> <SET GLUE T> <ENDBLOCK>")
            ev("<SET KEEP-FIXUPS T>")
            ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6G>')
            done = ev('<SUBRFY S6G "MUDTMP;S6 PRELOAD">')
            after = []
            for a in cases:
                try:
                    after.append(ev('<S-TO-6!-  "%s">' % a))
                except Exception as e:
                    after.append("ERR %s" % e)
            return done, before, after

    done, before, after = flow(None)  # era source as it is
    assert done == '"DONE"'  # SUBRFY itself completes
    assert all(a.startswith("ERR") for a in after)  # the transform is corrupt
    assert any("unmarshal" in a for a in after)

    done, before, after = flow(patched)  # the one step removed
    assert done == '"DONE"'
    assert after == before  # behaviour-preserving
    assert before[3] == "0" and before[0] != "0"  # a real answer, not a stub


def _subrfy_probe_root(tmp_path):
    """A file root the era SUBRFY NBIN can load itself from.

    Its own <FLOAD>s want MUDDLE;SUBRFY, BTB;LOC, CLR;BYTER, CLR;SUBRAD and
    MUDSAV;SQUOZE TAB55 -- which live in three different corpora, and LOC
    under MUDDLE; rather than BTB;, hence the rename.
    """
    import shutil

    tmp_path.mkdir(parents=True, exist_ok=True)
    for d in ("muddle", "btb", "clr", "mudsav"):
        (tmp_path / d).mkdir()
    A = ARCHIVE
    shutil.copy(
        os.path.join(A, "7005458", "muddle", "subrfy.nbin"), tmp_path / "muddle" / "subrfy.nbin"
    )
    shutil.copy(os.path.join(A, "7005458", "muddle", "loc.nbin"), tmp_path / "btb" / "loc.nbin")
    for f in ("byter.nbin", "subrad.nbin"):
        shutil.copy(os.path.join(A, "9006260", "clr", f), tmp_path / "clr" / f)
    shutil.copy(
        os.path.join(A, "7005458", "mudsav", "squoze.tab55"), tmp_path / "mudsav" / "squoze.tab55"
    )
    return tmp_path


def _unrelate_run(tmp_path, era):
    """UNRELATE over six code words with alternating glue bits, for each
    internal-entry list.  Returns {ients: [word, ...]}."""
    root = _subrfy_probe_root(tmp_path / ("era" if era else "src"))
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(root)
    real_fload = ip.gvals.get(("FLOAD", None))  # before the tool shim
    load_tool(ip, "GRLOAD")
    load_tool(ip, "SUBRFY")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "SUBRFY">')
    name = "UNRELATE!-ISUBRFY!-SUBRFY!-PACKAGE"
    if era:
        # the era binary's own helpers, as mudbug's _FLOAD_SHIMS supplies them
        ev("<SETG BYTER ,ISBYTER>")
        ev("<SETG LOC ,ILOC>")
        # and the REAL FLOAD back, so the NBIN's own loads reach the disk
        for k in [k for k in ip.gvals if k[0] == "FLOAD"]:
            ip.gvals[k] = real_fload
        try:
            ev('<FLOAD "MUDDLE;SUBRFY NBIN">')
        except Exception:
            pass  # a trailing optional load; the RSUBRs land
        name = "UNRELATE"
    assert ev("<TYPE ,%s>" % name) == ("RSUBR" if era else "FUNCTION")
    ev("<DECL-CHECK <>>")  # the probe calls it with bare structures
    bits = " ".join("<CHTYPE %d CHARACTER>" % b for b in (1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0))
    ev("<SET GB <STRING %s>>" % bits)
    out = {}
    for ients in ("()", "'(0 2)", "'(0 3)", "'(0 1 0 4)"):
        ev("<SET CODE <IUVECTOR 6 <CHTYPE 0 WORD>>>")
        for k in range(1, 7):
            ev("<PUT .CODE %d <CHTYPE %d WORD>>" % (k, k))
        ev("<%s .CODE 100 .GB %s>" % (name, ients))
        out[ients] = ev("<MAPF ,LIST <FUNCTION (W) <CHTYPE .W FIX>> .CODE>")
    return out


def test_the_era_compiled_subrfy_does_not_carry_the_glue_skip(tmp_path):
    """The era's own binary is NOT what the surviving source says.

    UNRELATE relocates each code word whose glue bit is 1.  Feed it six words
    and alternating bits and the answer is (101 2 103 4 105 6) -- unless the
    glue stream desynchronises, in which case the pattern shifts from the
    internal entry onward.

    Run both UNRELATEs over the same input, for several internal-entry lists:

      the surviving SOURCE  moves with IENTS.  Each internal entry consumes a
        second glue bit and the relocation shifts from there on, differently
        for every list -- the fault this test pins down.
      the era BINARY (7005458/muddle/subrfy.nbin) is INVARIANT.  Same correct
        answer for every list, including one with two entries.

    So the era's compiled SUBRFY does not desynchronise, and the era's tool
    worked.  The surviving source is not what MIT compiled.

    The IENTS sweep is the part that matters: without it, "the binary answers
    correctly" would equally fit a binary that never received the argument at
    all.  The source moving under the same sweep is what proves the argument
    is live and the two really differ.

    NOTE this is NOT the FRAMES resolution.  There the era binary carried the
    IDENTICAL fault and COMPILATION made it harmless (a TYPE? of an unassigned
    global open-codes into a type test that cannot signal).  Here compilation
    could not help -- a REST compiles to a REST -- and it did not have to: the
    binary was built from a revision that did not survive.
    """
    src = _unrelate_run(tmp_path, era=False)
    era = _unrelate_run(tmp_path, era=True)
    CLEAN = "(101 2 103 4 105 6)"
    assert src["()"] == CLEAN  # no entries, no divergence
    assert era["()"] == CLEAN
    # the source desynchronises, and WHERE depends on the entry list
    assert src["'(0 2)"] == "(101 2 3 104 5 106)"
    assert src["'(0 3)"] == "(101 2 103 104 5 106)"
    assert src["'(0 1 0 4)"] == "(101 102 3 104 105 6)"
    assert len({src[k] for k in src}) == 4  # four inputs, four answers
    # the era binary does not, for any of them
    assert all(v == CLEAN for v in era.values()), era


def test_frames_funf_guard_signals_interpreted_as_the_era_does():
    # pprint.mud:207, all corpus revisions (7005458/.36, 9006231/.35+.36,
    # 9006255/.36):  <AND <GASSIGNED? .FUNF> <TYPE? ,FUNF FSUBR>>
    # -- `,FUNF` is GVAL of the LITERAL atom FUNF, which nothing in the
    # archive ever SETGs.  pycomp._type_p_g's docstring derived from
    # disassembly that the era's COMPILED code open codes the test on the
    # value cell's type word and cannot signal; this pins the other half,
    # now measured live rather than inferred (MDL 55 terminal, 2026-08-31):
    #
    #     <SET FUNF COND>
    #     <AND <GASSIGNED? .FUNF> <TYPE? ,FUNF FSUBR>>
    #         *ERROR* UNASSIGNED-VARIABLE FUNF GVAL      (the era, INTERPRETED)
    #
    # while the 55's own compiled FRAMES walks quietly in the same session.
    # So interpreted FRAMES dying on FUNF is FAITHFUL -- the split between
    # compiled and interpreted is the era's own, not pymdl's -- and the
    # banner must match the era's exactly.
    ip = pymdl.new_interpreter()
    _ev.evaluate(ip, Reader("<SET FUNF COND>", ip).read())
    from pymdl.env import MDLError

    with pytest.raises(MDLError) as ei:
        _ev.evaluate(ip, Reader("<AND <GASSIGNED? .FUNF> <TYPE? ,FUNF FSUBR>>", ip).read())
    from pymdl.subrs.builtins2 import canonical_args

    names = [str(getattr(a, "name", a)) for a in canonical_args(ip, ei.value)]
    assert names == ["UNASSIGNED-VARIABLE", "FUNF", "GVAL"]
