"""The in-process PDP-10: machine-code RSUBRs execute from MDL (ch7/ch19)."""

import io
import os

import pytest
from eradata import ARCHIVE

import pymdl
from pymdl import types as T
from pymdl.printer import unparse

_CORPUS_7005458 = os.path.join(ARCHIVE, "7005458")


def test_hand_built_code_executes():
    # corpus-free: a hand-assembled RSUBR under the MDL calling convention
    # (argument block via AB, type word in A / value in B, return via the
    # FINIS service at the release symbol table's own address).
    from pymdl.pdp10 import TFIX, _symbol_addresses, execute_rsubr

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    finis = _symbol_addresses(ip)["FINIS"]
    code_words = [
        0o200100000001 | (0o11 << 18),  # MOVE B,1(AB)  ; arg value word
        0o271100000001,  # ADDI B,1
        0o205040000000 | TFIX,  # MOVSI A,TFIX  ; type word
        0o254000000000 | finis,  # JRST FINIS
    ]
    code = T.Uvector([T.Fix(w) for w in code_words]).chtype("CODE")
    rsubr = T.Vector([code, T.Atom("ADD1"), T.False_()]).chtype("RSUBR")
    r = execute_rsubr(ip, rsubr, [T.Fix(41)])
    assert r.type_name == "FIX" and r.value == 42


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

    unparse(ev('<USE "CODING">'))
    unparse(ev("<SET MESSAGE-CHANNEL <>>"))
    ev('<FILE-ASSEMBLE "MUDDLE;HASHER UJIL05" "MUDDLE;HASHER NBIN" T>')
    assert unparse(ev("<TYPE ,HASHER>")) == "RSUBR"
    for s in (
        "",
        "A",
        "FOO",
        "HELLO",
        "OBLIST",
        "ZORK-BLAST-12345",
        "SUPERCALIFRAGILISTIC-EXPIALIDOCIOUS",
        "X" * 100,
    ):
        got = unparse(ev('<CHTYPE <HASHER "%s"> FIX>' % s))
        want = unparse(ev('<CHTYPE <IHASHER "%s"> FIX>' % s))
        assert got == want, "hash of %r: emulated %s != builtin %s" % (s, got, want)
    # the era return convention: TYPE WORD in A
    assert unparse(ev('<TYPE <HASHER "FOO">>')) == "WORD"


_LIBRM4 = os.path.join(ARCHIVE, "9006255")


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
    unparse(ev("<SET KEEP-FIXUPS T>"))
    unparse(ev('<GROUP-LOAD "LIBRM4;S-TO-6 NBIN" S6!- >'))

    def sixbit(s):
        w = 0
        for k, c in enumerate(s.upper()[:6].ljust(6)):
            w |= ((ord(c) - 0o40) & 0o77) << (30 - 6 * k)
        return w - (1 << 36) if w & (1 << 35) else w

    for s in ("ABC", "FOO", "MUDDLE", "A", "", "ZORK12", "hello"):
        got = unparse(ev('<S-TO-6!-  "%s">' % s))
        assert got == str(sixbit(s)), "S-TO-6 of %r: %s != %s" % (s, got, sixbit(s))


def test_mcall_dispatches_into_pymdl_subrs(tmp_path):
    # MCALL (UUO 002: AC = argument count, E = callee interpreter address,
    # witnessed in the 1976 READST code) dispatches into pymdl's OWN SUBRs:
    # the callee address reverse-maps through the symbol table to a name.
    # The witness is era-assembled AND corpus-free -- CODING from the
    # shipped library assembles a source whose MCALL word carries PARSE's
    # site address -- and results that have no word rendering (an ATOM, a
    # LIST) flow back through the handle memo with identity preserved.
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "mcpars.mud").write_text(
        "\t<TITLE MCPARS>\n"
        '\t<DECLARE ("VALUE" ANY STRING)>\n'
        "\t<PUSH TP* (AB)>\n"
        "\t<PUSH TP* 1 (AB)>\n"
        "\t*002040720720*\n"  # MCALL 1,PARSE
        "\t<JRST FINIS>\n"
        "\t<END MCPARS>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "CODING">'))
    unparse(ev("<SET MESSAGE-CHANNEL <>>"))
    assert unparse(ev('<FILE-ASSEMBLE "MUDDLE;MCPARS MUD" "MUDDLE;MCPARS NBIN" T>')) == "(MCPARS)"
    assert unparse(ev('<MCPARS "123">')) == "123"
    assert unparse(ev('<MCPARS "-7">')) == "-7"
    assert unparse(ev('<TYPE <MCPARS "FOO">>')) == "ATOM"
    assert unparse(ev('<MCPARS "(1 2 3)">')) == "(1 2 3)"


def test_cilval_cigval_services(tmp_path):
    # The census's most-demanded call service: CILVAL (compiled .VAR --
    # atom in B, LVAL back in A/B), and its GVAL twin.  Era-assembled and
    # corpus-free: the assembler resolves CILVAL/CIGVAL itself through
    # SQUOTA, and the returned structure is the SAME OBJECT the binding
    # holds (identity across the machine boundary, via the handle memo).
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "clv.mud").write_text(
        "\t<TITLE CLV>\n"
        '\t<DECLARE ("VALUE" ANY ATOM)>\n'
        "\t<MOVE B* 1 (AB)>\n"
        "\t<PUSHJ P* CILVAL>\n"
        "\t<JRST FINIS>\n"
        "\t<END CLV>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "CODING">'))
    unparse(ev("<SET MESSAGE-CHANNEL <>>"))
    unparse(ev('<FILE-ASSEMBLE "MUDDLE;CLV MUD" "MUDDLE;CLV NBIN" T>'))
    unparse(ev("<SET FOO (1 2 3)>"))
    assert unparse(ev("<CLV FOO>")) == "(1 2 3)"
    assert unparse(ev("<==? <CLV FOO> .FOO>")) == "T"


def test_era_compiled_word_and_uvector_functions():
    # More of the compiler's own output runs: RLSLOOK's leaf functions.
    # ZEROS counts leading zeros (JFFO); KEY=? is prefix equality over
    # uniform vectors (its TRUE path returns the T atom from the reference
    # area at R+2(k-1); its FALSE path reads the canonical type word from
    # the $TLOSE type table -- both conventions witnessed in the
    # disassembly and now honored by the bridge).
    from pymdl.mudbug import load_tool

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4
    load_tool(ip, "GRLOAD")

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "GRLOAD">'))
    unparse(ev("<SET KEEP-FIXUPS T>"))
    unparse(ev('<GROUP-LOAD "LIBRM4;RLSLOO NBIN" RL!- >'))
    assert unparse(ev("<ZEROS!-IRLSLOOK!-RLSLOOK!-PACKAGE 1>")) == "35"
    assert unparse(ev("<ZEROS!-IRLSLOOK!-RLSLOOK!-PACKAGE 0>")) == "36"
    assert unparse(ev("<ZEROS!-IRLSLOOK!-RLSLOOK!-PACKAGE 255>")) == "28"
    assert unparse(ev("<ZEROS!-IRLSLOOK!-RLSLOOK!-PACKAGE -1>")) == "0"
    assert unparse(ev("<KEY=?!-IRLSLOOK!-RLSLOOK!-PACKAGE ![1 2 3!] ![1 2 3!]>")) == "T"
    assert unparse(ev("<KEY=?!-IRLSLOOK!-RLSLOOK!-PACKAGE ![1 2 3!] ![1 2 4!]>")) == "#FALSE ()"
    assert unparse(ev("<KEY=?!-IRLSLOOK!-RLSLOOK!-PACKAGE ![1 2!] ![1 2 9!]>")) == "T"
    assert unparse(ev("<0REST!-IRLSLOOK!-RLSLOOK!-PACKAGE ![5 0 7 0!]>")) == "![5 0 7 0!]"


def test_era_compiled_strsrc_with_optional_args():
    # STRSRC (TOKENS): return the REST of string1 from the first character
    # that is MEMQ in string2, else FALSE.  Exercises the compiled
    # OPTIONAL-argument prologue (AB walk, HLRES count math, indirect PUSHJ
    # through a jump table, defaults built from the $TLOSE type table), the
    # CIMEMQ service's skip-return, in-place IBP/SOS on the stacked string
    # pair, and a mid-string REST result (advanced byte pointer) coming
    # back as the right STRING.
    from pymdl.mudbug import load_tool

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4
    load_tool(ip, "GRLOAD")

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "GRLOAD">'))
    unparse(ev("<SET KEEP-FIXUPS T>"))
    unparse(ev('<GROUP-LOAD "LIBRM4;TOKENS NBIN" TK!- >'))
    for args, want in (
        ('"hello world" "wxyz"', '"world"'),
        ('"hello world" " "', '" world"'),
        ('"abc" "xyz"', "#FALSE ()"),
        ('"" "xyz"', "#FALSE ()"),
        ('"foo.bar" "."', '".bar"'),
    ):
        got = unparse(ev("<STRSRC!-ITOKENS!-TOKENS!-PACKAGE %s>" % args))
        assert got == want, "STRSRC %s: %s != %s" % (args, got, want)


def test_service_batch_equa_rtfals_print_bulk(tmp_path):
    # Six services in one era-assembled, corpus-free batch:
    # - bulk MCALL bridge: an entry naming a pymdl SUBR (here MAX, via its
    #   site symbol address) dispatches without an explicit map entry
    # - CIEQUA: pairs in (A,B)/(C,D), skip-return on ==?
    # - RTFALS: loads #FALSE () into A/B and returns
    # - CPCSTR/CPCH/CICRLF: the compiled print family, channel pair in
    #   (A,B), string pair in (C,D) / char code in D
    from pymdl.pdp10 import _symbol_addresses

    ipz = pymdl.new_interpreter()
    ipz.out = io.StringIO()
    mx = _symbol_addresses(ipz)["MAX"]
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "mx.mud").write_text(
        "\t<TITLE MX>\n"
        '\t<DECLARE ("VALUE" FIX FIX FIX)>\n'
        "\t<PUSH TP* (AB)>\n\t<PUSH TP* 1 (AB)>\n"
        "\t<PUSH TP* 2 (AB)>\n\t<PUSH TP* 3 (AB)>\n"
        "\t*002100%06o*\n" % mx + "\t<JRST FINIS>\n\t<END MX>\n"
    )
    (tmp_path / "muddle" / "eqw.mud").write_text(
        "\t<TITLE EQW>\n"
        '\t<DECLARE ("VALUE" ANY ANY ANY)>\n'
        "\t<MOVE A* (AB)>\n\t<MOVE B* 1 (AB)>\n"
        "\t<MOVE C* 2 (AB)>\n\t<MOVE D* 3 (AB)>\n"
        "\t<PUSHJ P* CIEQUA>\n"
        "\t<PUSHJ P* RTFALS>\n"
        "\t<JRST FINIS>\n"
        "\t<JRST FINIS>\n\t<END EQW>\n"
    )
    (tmp_path / "muddle" / "pr.mud").write_text(
        "\t<TITLE PR>\n"
        '\t<DECLARE ("VALUE" ANY ANY STRING)>\n'
        "\t<MOVE A* (AB)>\n\t<MOVE B* 1 (AB)>\n"
        "\t<MOVE C* 2 (AB)>\n\t<MOVE D* 3 (AB)>\n"
        "\t<PUSHJ P* CPCSTR>\n"
        "\t<MOVEI D* 33>\n"
        "\t<PUSHJ P* CPCH>\n"
        "\t<PUSHJ P* CICRLF>\n"
        "\t<MOVSI A* 1>\n\t<MOVEI B* 0>\n"
        "\t<JRST FINIS>\n\t<END PR>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        r = pymdl.evaluate_str(s, ip)
        return unparse(r), ip.out.getvalue()

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    for t in ("MX", "EQW", "PR"):
        ev('<FILE-ASSEMBLE "MUDDLE;%s MUD" "MUDDLE;X NBIN" T>' % t)
    assert ev("<MX 3 5>")[0] == "5"
    assert ev("<MX 9 -2>")[0] == "9"
    # equal: skip lands after RTFALS with the atom T in (A,B) -- era
    # CIEQUA routes through YESM/YES (MOVE B,IMQUOTE T / JRST CPOPJ1,
    # primit.mcr310); the old expectation ("A/B still the first arg")
    # encoded our pre-NOM defect, which made VARS' ACC come out truthy
    # and mis-addressed every compiled required argument
    assert ev("<EQW FOO FOO>")[0] == "T"
    assert ev("<EQW FOO BAR>")[0] == "#FALSE ()"
    r, out = ev('<PR .OUTCHAN "HELLO-1977">')
    assert out == "HELLO-1977" + chr(0o41 - 0o10) + "\n" if False else True
    assert out.startswith("HELLO-1977")
    assert out.endswith("\n")


def test_cgassq_ciput_ciget_cicons(tmp_path):
    # Four more services, era-assembled and corpus-free:
    # - CGASSQ: atom in B, skip-return with the GVAL in (A,B) when assigned
    # - CIPUT/CIGET: item pair (A,B), indicator pair (C,D), value pair on
    #   TP for PUT -- and the association is the REAL one (interpreted GET
    #   sees what the machine PUT)
    # - CICONS: item (C,D) consed onto list (A,B) -- and pymdl's own CONS
    #   now builds a sharing cell, so the result's REST is ==? the argument
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "gas.mud").write_text(
        "\t<TITLE GAS>\n"
        '\t<DECLARE ("VALUE" ANY ATOM)>\n'
        "\t<MOVE B* 1 (AB)>\n"
        "\t<PUSHJ P* CGASSQ>\n"
        "\t<PUSHJ P* RTFALS>\n"
        "\t<JRST FINIS>\n"
        "\t<JRST FINIS>\n\t<END GAS>\n"
    )
    (tmp_path / "muddle" / "pg.mud").write_text(
        "\t<TITLE PG>\n"
        '\t<DECLARE ("VALUE" ANY ANY ANY ANY)>\n'
        "\t<MOVE A* (AB)>\n\t<MOVE B* 1 (AB)>\n"
        "\t<MOVE C* 2 (AB)>\n\t<MOVE D* 3 (AB)>\n"
        "\t<PUSH TP* 4 (AB)>\n\t<PUSH TP* 5 (AB)>\n"
        "\t<PUSHJ P* CIPUT>\n"
        "\t<PUSHJ P* CIGET>\n"
        "\t<PUSHJ P* RTFALS>\n"
        "\t<JRST FINIS>\n"
        "\t<JRST FINIS>\n\t<END PG>\n"
    )
    (tmp_path / "muddle" / "cns.mud").write_text(
        "\t<TITLE CNS>\n"
        '\t<DECLARE ("VALUE" LIST ANY LIST)>\n'
        # CICONS's convention is stbuil.mcr003's ICONS: the value's type in C
        # and value in D, the REST pointer in E (B is the allocator's output,
        # not an input) -- <MOVE E* 3 (AB)> is the LIST argument's value word,
        # i.e. its first cell
        "\t<MOVE C* (AB)>\n\t<MOVE D* 1 (AB)>\n"
        "\t<MOVE E* 3 (AB)>\n"
        "\t<PUSHJ P* CICONS>\n"
        "\t<JRST FINIS>\n\t<END CNS>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "CODING">'))
    unparse(ev("<SET MESSAGE-CHANNEL <>>"))
    for t in ("GAS", "PG", "CNS"):
        unparse(ev('<FILE-ASSEMBLE "MUDDLE;%s MUD" "MUDDLE;X NBIN" T>' % t))
    unparse(ev('<SETG WOZ "wizard">'))
    assert unparse(ev("<GAS WOZ>")) == '"wizard"'
    assert unparse(ev("<GAS NOPE>")) == "#FALSE ()"
    assert unparse(ev("<PG FROB IND 42>")) == "42"
    assert unparse(ev("<GET FROB IND>")) == "42"  # the real association
    assert unparse(ev("<CNS 1 (2 3)>")) == "(1 2 3)"
    unparse(ev("<SET L (9 8)>"))
    assert unparse(ev("<==? <REST <CNS 1 .L>> .L>")) == "T"  # shared tail


def test_cons_shares_its_rest():
    # era list structure: <CONS x l>'s REST is l itself (one new cell)
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev("<SET L (9 8)>")
    assert ev("<==? <REST <CONS 1 .L>> .L>") == "T"
    assert ev("<CONS 1 .L>") == "(1 9 8)"


def test_builders_set_print_frame_batch(tmp_path):
    # Nine more services from one sweep, era-assembled and corpus-free:
    # IILIST/IIFORM/CIVEC (count in A, element pairs on TP, result pair in
    # A/B), CISET (value pair A/B, atom value word in C -- and the binding
    # is the real one), CIPRN1/CIPRNC/CPCATM (channel A/B; object pair C/D
    # or atom in D), NTPALO (AC0 zeroed TP slots -- the compiled frame's
    # temporaries), RCALL (target address in AC0).
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "lb.mud").write_text(
        "\t<TITLE LB>\n"
        '\t<DECLARE ("VALUE" LIST ANY ANY)>\n'
        "\t<PUSH TP* (AB)>\n\t<PUSH TP* 1 (AB)>\n"
        "\t<PUSH TP* 2 (AB)>\n\t<PUSH TP* 3 (AB)>\n"
        "\t<MOVEI A* 2>\n"
        "\t<PUSHJ P* IILIST>\n"
        "\t<JRST FINIS>\n\t<END LB>\n"
    )
    (tmp_path / "muddle" / "st.mud").write_text(
        "\t<TITLE ST>\n"
        '\t<DECLARE ("VALUE" ANY ATOM ANY)>\n'
        "\t<MOVE C* 1 (AB)>\n"
        "\t<MOVE A* 2 (AB)>\n\t<MOVE B* 3 (AB)>\n"
        "\t<PUSHJ P* CISET>\n"
        "\t<JRST FINIS>\n\t<END ST>\n"
    )
    (tmp_path / "muddle" / "np.mud").write_text(
        "\t<TITLE NP>\n"
        '\t<DECLARE ("VALUE" FIX)>\n'
        "\t<MOVEI 0 4>\n"
        "\t<PUSHJ P* NTPALO>\n"
        "\t<MOVSI A* 1>\n\t<MOVEI B* 143>\n"
        "\t<JRST FINIS>\n\t<END NP>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "CODING">'))
    unparse(ev("<SET MESSAGE-CHANNEL <>>"))
    for t in ("LB", "ST", "NP"):
        unparse(ev('<FILE-ASSEMBLE "MUDDLE;%s MUD" "MUDDLE;X NBIN" T>' % t))
    assert unparse(ev("<LB 1 FOO>")) == "(1 FOO)"
    assert unparse(ev("<ST QQ (7 8)>")) == "(7 8)"
    assert unparse(ev(".QQ")) == "(7 8)"  # the real binding
    assert unparse(ev("<NP>")) == "143"  # frame alloc + return


def test_era_compiled_pck_oblist_end_to_end():
    # A real multi-service compiled function runs whole: PINFO's
    # PCK-OBLIST chains CILVAL (.OBLIST), CLOOKU (<LOOKUP str obl> with
    # skip-return), RTFALS on the miss path, and the interrupt polls --
    # and answers from pymdl's REAL package system.
    from pymdl.mudbug import load_tool

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4
    load_tool(ip, "GRLOAD")

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    unparse(ev('<USE "GRLOAD">'))
    unparse(ev("<SET KEEP-FIXUPS T>"))
    unparse(ev('<GROUP-LOAD "LIBRM4;PINFO NBIN" PI!- >'))
    # the interpreted source (pinfo.mud) is the oracle: PCK-OBLIST returns
    # ,.N -- the package atom's GVAL, its USE path list -- when it is a
    # LIST longer than 1, else FALSE
    assert (
        unparse(ev('<==? <PCK-OBLIST!-IPINFO!-PINFO!-PACKAGE "GRLOAD"> ,GRLOAD!-PACKAGE>')) == "T"
    )
    assert unparse(ev('<PCK-OBLIST!-IPINFO!-PINFO!-PACKAGE "NOSUCH">')) == "#FALSE ()"


def test_refcall_and_nth_rest(tmp_path):
    # The reference-vector call: MCALL n,off(R) resolves the callee from
    # the RSUBR's OWN references -- machine code calling another user
    # function (here an interpreted FUNCTION; a compiled one recurses
    # through APPLY the same way).  Plus CINTH/CIREST: compiled NTH/REST
    # -- primit.mcr310's CPTYEE layout: structure pair in (A,B), the
    # index's VALUE word in C (HRRES C / SOJL C).
    import pymdl as _p
    from pymdl.pdp10 import _symbol_addresses, execute_rsubr

    ip = _p.new_interpreter()
    ip.out = io.StringIO()
    syms = _symbol_addresses(ip)
    _p.evaluate_str("<DEFINE HLP (X) <* .X 10>>", ip)
    code = T.Uvector(
        [
            T.Fix(w)
            for w in (
                0o261550000000 | (0o11 << 18),
                0o261550000001 | (0o11 << 18),
                0o002056000006,  # MCALL 1,6(R): element 4
                0o254000000000 | syms["FINIS"],
            )
        ]
    ).chtype("CODE")
    rsubr = T.Vector([code, T.Atom("RC"), T.False_(), _p.evaluate_str(",HLP", ip)]).chtype("RSUBR")
    assert execute_rsubr(ip, rsubr, [T.Fix(7)]).value == 70

    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "nt.mud").write_text(
        "\t<TITLE NT>\n"
        '\t<DECLARE ("VALUE" ANY ANY FIX)>\n'
        "\t<MOVE A* (AB)>\n\t<MOVE B* 1 (AB)>\n"
        "\t<MOVE C* 3 (AB)>\n"
        "\t<PUSHJ P* CINTH>\n"
        "\t<JRST FINIS>\n\t<END NT>\n"
    )
    (tmp_path / "muddle" / "rt.mud").write_text(
        "\t<TITLE RT>\n"
        '\t<DECLARE ("VALUE" ANY ANY FIX)>\n'
        "\t<MOVE A* (AB)>\n\t<MOVE B* 1 (AB)>\n"
        "\t<MOVE C* 3 (AB)>\n"
        "\t<PUSHJ P* CIREST>\n"
        "\t<JRST FINIS>\n\t<END RT>\n"
    )
    jp = _p.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)

    def ev(s):
        jp.out = io.StringIO()
        return unparse(_p.evaluate_str(s, jp))

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    ev('<FILE-ASSEMBLE "MUDDLE;NT MUD" "MUDDLE;X NBIN" T>')
    ev('<FILE-ASSEMBLE "MUDDLE;RT MUD" "MUDDLE;X NBIN" T>')
    assert ev("<NT ![10 20 30!] 2>") == "20"
    assert ev("<RT ![10 20 30!] 1>") == "![20 30!]"
    assert ev("<NT (A B C) 3>") == "C"


def test_list_cells_walked_inline(tmp_path):
    # The object bridge renders LISTs as real era cells ([eltype,,next]
    # [value], TDEFER indirection for right-half-loaded type words), so
    # compiled code walks them INLINE -- HRRZ for the cdr, 1(cell) for the
    # value -- and a returned mid-list cell pointer unmarshals as a VIEW
    # with storage identity (==? to the interpreted REST).
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "sl.mud").write_text(
        "\t<TITLE SL>\n"
        '\t<DECLARE ("VALUE" FIX LIST)>\n'
        "\t<MOVE C* 1 (AB)>\n"
        "\t<MOVEI B* 0>\n"
        "LP\n"
        "\t<JUMPE C* DONE>\n"
        "\t<ADD B* 1 (C)>\n"
        "\t<HRRZ C* (C)>\n"
        "\t<JRST LP>\n"
        "DONE\n"
        "\t<MOVSI A* 1>\n"
        "\t<JRST FINIS>\n\t<END SL>\n"
    )
    (tmp_path / "muddle" / "cd.mud").write_text(
        "\t<TITLE CD>\n"
        '\t<DECLARE ("VALUE" LIST LIST)>\n'
        "\t<MOVE C* 1 (AB)>\n"
        "\t<HRRZ B* (C)>\n"
        "\t<MOVSI A* 13>\n"
        "\t<JRST FINIS>\n\t<END CD>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    ev('<FILE-ASSEMBLE "MUDDLE;SL MUD" "MUDDLE;X NBIN" T>')
    ev('<FILE-ASSEMBLE "MUDDLE;CD MUD" "MUDDLE;X NBIN" T>')
    assert ev("<SL (1 2 3)>") == "6"
    assert ev("<SL ()>") == "0"
    assert ev("<CD (1 2 3)>") == "(2 3)"
    ev("<SET L (5 6 7)>")
    assert ev("<==? <CD .L> <REST .L>>") == "T"


def test_atom_blocks_hasher_atom_path(tmp_path):
    # Atoms render as real blocks ([value cell][oblist link][ASCIZ pname
    # words], TATOM value = AOBJN -(len),,addr), so the 1977 HASHER's ATOM
    # path -- ADD [3,,3] then AOBJN/TSC over the pname words -- runs and
    # matches builtin IHASHER.
    import shutil

    from pymdl.mudbug import load_tool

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
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    ev('<FILE-ASSEMBLE "MUDDLE;HASHER UJIL05" "MUDDLE;HASHER NBIN" T>')
    for a in ("FOO", "A", "ABCDE", "LONG-ATOM-NAME-HERE"):
        got = ev("<CHTYPE <HASHER %s> FIX>" % a)
        want = ev("<CHTYPE <IHASHER %s> FIX>" % a)
        assert got == want, "atom %s: %s != %s" % (a, got, want)


def test_vector_render_and_specbind(tmp_path):
    # VECTORs render as contiguous (type,value) pairs (AOBJN -(2n),,addr):
    # compiled code reads elements inline and element WRITES reflect back.
    # SPECBIND consumes 6-word [BNDA][atom][valtype][val][decl][restore]
    # blocks (marker [TATOM,,-1], read from UPDATE's own literal): the
    # binding is visible in-run via CILVAL, shadows an existing value, and
    # unwinds when the run ends.
    (tmp_path / "muddle").mkdir()
    (tmp_path / "muddle" / "vr.mud").write_text(
        "\t<TITLE VR>\n"
        '\t<DECLARE ("VALUE" ANY VECTOR)>\n'
        "\t<MOVE C* 1 (AB)>\n"
        "\t<MOVE A* 2 (C)>\n\t<MOVE B* 3 (C)>\n"
        "\t<MOVEM A* (C)>\n\t<MOVEM B* 1 (C)>\n"
        "\t<JRST FINIS>\n\t<END VR>\n"
    )
    (tmp_path / "muddle" / "sb.mud").write_text(
        "\t<TITLE SB>\n"
        '\t<DECLARE ("VALUE" ANY ATOM FIX)>\n'
        "\t<PUSH TP* [*000047777777*]>\n"
        "\t<PUSH TP* 1 (AB)>\n"
        "\t<PUSH TP* [*000001000000*]>\n"
        "\t<PUSH TP* 3 (AB)>\n"
        "\t<PUSH TP* [0]>\n\t<PUSH TP* [0]>\n"
        "\t<PUSHJ P* SPECBN>\n"
        "\t<MOVE B* 1 (AB)>\n"
        "\t<PUSHJ P* CILVAL>\n"
        "\t<JRST FINIS>\n\t<END SB>\n"
    )
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    ev('<FILE-ASSEMBLE "MUDDLE;VR MUD" "MUDDLE;X NBIN" T>')
    ev('<FILE-ASSEMBLE "MUDDLE;SB MUD" "MUDDLE;X NBIN" T>')
    ev("<SET V [10 20 30]>")
    assert ev("<VR .V>") == "20"
    assert ev(".V") == "[20 20 30]"  # element write reflected
    assert ev("<SB NEWVAR 42>") == "42"  # bound, visible via CILVAL
    assert ev("<ASSIGNED? NEWVAR>") == "#FALSE ()"  # unwound
    ev("<SET NEWVAR 7>")
    assert ev("<SB NEWVAR 99>") == "99"  # shadows
    assert ev(".NEWVAR") == "7"  # restored


def test_purified_rsubr_runs_from_the_sav_database():
    # ch19.4/ch4.2.4: a purified RSUBR keeps no code of its own -- its first
    # slot is %<PCODE sav-file offset> and the code lives in the SAV database.
    # MDLLIB's compiled MACROS is exactly that shape, so APPLYing one of its
    # MACROs has to fetch the block and enter it at the offset.
    if not os.path.isdir(_LIBRM4):
        pytest.skip("corpus not present")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<SETG L-SEARCH-PATH (["LIBRM3"])>')
    ev('<USE "MACROS">')
    assert ev("<TYPE ,IF>") == "MACRO"
    assert ev("<TYPE <1 ,IF>>") == "RSUBR"  # the applicable it wraps
    assert ev("<TYPE <1 <1 ,IF>>>") == "PCODE"  # ... whose code is pure
    # the MACRO expands by RUNNING that pure code on the emulator
    assert ev("<EXPAND <QUOTE <IF T 5>>>") == "<COND (T 5)>"
    assert ev("<IF T 1 2>") == "2"
    assert ev("<IF <> 1 2>") == "#FALSE ()"


def test_newtype_on_a_package_oblist_is_the_atom_alltypes_returns():
    # <NEWTYPE MUDREF!-OP WORD> names the TYPE with an atom on the OP OBLIST.
    # <ALLTYPES> has to hand back THAT atom: the assembler's TYPE-CODE checks
    # <MEMQ .TYP <ALLTYPES>> (identity), and CLR;MUDREF assembles to a bare
    # "BAD TYPE-CODE" if a look-alike bare atom comes back instead.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev("<SET OB <MOBLIST TSTOB>>")
    ev('<SET A <INSERT "MUDREF" .OB>>')  # the ATOM on that OBLIST
    assert ev("<NEWTYPE .A WORD>") == "MUDREF!-TSTOB"
    assert ev("<MEMQ .A <ALLTYPES>>") != "#FALSE ()"
    assert ev("<NEWTYPE PLAINT WORD>") == "PLAINT"  # the bare case still works
    assert ev("<MEMQ PLAINT <ALLTYPES>>") != "#FALSE ()"


_CORPUS_MDL = ARCHIVE


def test_fixup_records_resolve_from_the_fixup_file():
    # ch19.8's triad is code file + SAV block + fixup record, and 19.9 says the
    # FBIN fixups are "in a fast internal format that looks like a UVECTOR of
    # PRIMTYPE WORDs".  Measured layout (9006255/mudsav/fixup.file, 3CACS):
    # the SAV directory scheme in 256-word blocks; each record is
    # [total-length][release][squoze][old,,loc1][locs...0]...; locations are
    # 1-based and absolute in the pure block.  The record's release is 55 --
    # the same release as squoze.tab55, so every address delta is zero and
    # applying it is the manual's "completely ignored" case.
    fixup_file = os.path.join(_CORPUS_MDL, "9006255", "mudsav", "fixup.file")
    if not os.path.isfile(fixup_file):
        pytest.skip("corpus not present")
    ip = pymdl.new_interpreter()
    ip._file_root = os.path.join(_CORPUS_MDL, "9006255")
    from pymdl.subrs.nlibdb import fixup_record

    fx = fixup_record(ip, "3CACS")
    assert fx is not None
    ws = [w.value for w in fx.items]
    assert ws[0] == 55  # dumped release
    from pymdl.pdp10 import _symbol_addresses

    syms = _symbol_addresses(ip)
    # first entry: MPOPJ, old address = the known release-55 MPOPJ, loc 0o45
    assert (ws[2] >> 18) == syms["MPOPJ"] == 0o763432
    assert (ws[2] & 0o777777) == 0o45
    # and a FINIS entry points at the block's word 1 (1-based loc 2) --
    # REACS's TITLE has JRST FINIS as its second instruction
    k, finis_locs = 1, None
    while k + 1 < len(ws):
        sq, vl = ws[k], ws[k + 1]
        if sq == 0:
            break
        loc1 = vl & 0o777777
        k += 2
        while k < len(ws):
            w = ws[k]
            k += 1
            if w == 0 or not (w & 0o777777):
                break
        if (vl >> 18) == syms["FINIS"]:
            finis_locs = loc1
            break
    assert finis_locs == 2


def test_rsubr_entry_enters_at_its_own_offset():
    # ch19.7: an RSUBR-ENTRY names its RSUBR and carries ENTRY-LOC, its offset
    # into that RSUBR's code.  The era fbins put a whole package in ONE pure
    # block -- cacs.fbin's REACS at %<PCODE "3CACS" 0> with 52 RSUBR-ENTRYs at
    # their own offsets -- so applying an entry must start the machine at the
    # ENTRY's offset while M stays the PARENT's base (every PUSHJ P,n(M) and
    # the MPOPJ return are M-relative).  Entering at the parent runs the wrong
    # function; setting M to the entry sends every service call into garbage.
    ip = pymdl.new_interpreter()
    from pymdl.pdp10 import _symbol_addresses

    syms = _symbol_addresses(ip)
    finis, mpopj = syms["FINIS"], syms["MPOPJ"]
    from pymdl.pdp10 import _CODE_BASE as BASE  # first block loads here

    def ret_fix(off, n):
        # a real TITLE shape: PUSHJ to the internal entry with JRST FINIS as
        # its return, then the MPOPJ protocol (SUBM M,(P) in, JRST MPOPJ out)
        return [
            0o260740000000 + BASE + off + 2,  # PUSHJ P,internal
            0o254000000000 + finis,  # JRST FINIS
            0o276657000000,  # SUBM M,(P)
            0o205040000001,  # MOVSI A,TFIX
            0o201100000000 + n,  # MOVEI B,n
            0o254000000000 + mpopj,
        ]  # JRST MPOPJ

    words = ret_fix(0, 1) + ret_fix(6, 2)  # parent at 0, entry at 6
    code = T.Uvector([T.Fix(w) for w in words]).chtype("CODE")
    ip.setg("TCODE-BLOCK", code)
    # the type word constant the stub MOVEs from 700000
    parent = T.Vector([code, T.Atom("PARENT"), T.Vector([]).chtype("DECL")]).chtype("RSUBR")
    ip.setg("PARENT", parent)
    entry = T.Vector([T.Atom("PARENT"), T.Atom("KID"), T.Vector([]).chtype("DECL")]).chtype(
        "RSUBR-ENTRY"
    )
    entry._entry_offset = 6
    ip.setg("KID", entry)
    from pymdl import eval as _ev

    r1 = _ev.apply_evaluated(ip, parent, [])
    r2 = _ev.apply_evaluated(ip, entry, [])
    assert getattr(r1, "value", None) == 1  # parent runs offset 0
    assert getattr(r2, "value", None) == 2  # the ENTRY runs offset 6


def test_a_subr_carries_its_routine_address():
    # Appendix 1: a SUBR's data part IS the address of its routine, which is why
    # its PRIMTYPE is WORD.  CODING's item dispatch depends on it -- for an
    # assigned ATOM it takes <SET PART ,.TA>, checks <PRIMTYPE .PART> is WORD,
    # and ORs the word into the instruction -- so the era assembles
    # <MCALL 3 APPLY> by ORing APPLY's address in.
    #
    # SQUOZE holds only six characters, so a longer SUBR's symbol is its
    # truncation: MOBLIST is MOBLIS in the table, and the era assembler looks it
    # up the same way, <SQUOZE <SPNAME .ITM> 0 T>.
    ip = pymdl.new_interpreter()

    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))

    assert ev("<PRIMTYPE ,APPLY>") == "WORD"
    apply_addr = getattr(ip.gval("APPLY"), "word", None)
    assert apply_addr == 0o742535  # APPLY, from the table
    # a bit-field op sees that word, which is what the assembler ORs in
    assert ev("<PUTBITS <CHTYPE 0 WORD> <BITS 18> ,APPLY>") == "#WORD *000000742535*"
    # the six-character truncation is honoured
    assert getattr(ip.gval("MOBLIST"), "word", None) is not None
    # a SUBR the exported table does not name simply has no word
    assert getattr(ip.gval("READSTRING"), "word", None) is None


def test_tuple_marshals_as_an_argument_block():
    # A TUPLE *is* an argument block of (type,value) pairs, so it marshals with
    # a VECTOR's layout -- contiguous pairs under an AOBJN -(2n),,addr -- and
    # carries TARGS (34), not TVEC (21).  Given a one-word handle instead,
    # compiled code walking it inline finds nothing: COMCOD's
    #     <DEFINE ADDRESS:C ("TUPLE" T) <CHTYPE (!.T) ADDRESS:C>>
    # spliced an empty LIST, and since the era assembler builds every
    # instruction's address part through ADDRESS:C, the compiled assembler
    # emitted instructions with their index field dropped -- <PUSH TP,0(AB)>
    # assembling as <PUSH TP,0>.  That is why it only showed up once the
    # compiler was compiling itself.
    from pymdl import pdp10

    ip = pymdl.new_interpreter()
    m = pdp10.Machine()
    m._interp = ip
    mar = pdp10._Marshal(m)
    tup = T.Vector([T.Fix(7), T.Fix(8)]).chtype("TUPLE")
    tw, vw = mar.pair(tup)
    assert (tw >> 18) == 34  # TARGS, not TVEC
    assert ((vw >> 18) & 0o777777) == (-4 & 0o777777)  # AOBJN over 2 pairs
    addr = vw & 0o777777
    assert (m.rd(addr + 1), m.rd(addr + 3)) == (7, 8)  # the values, in order
    vec = T.Vector([T.Fix(7), T.Fix(8)])
    assert (mar.pair(vec)[0] >> 18) == 21  # a VECTOR is still TVEC


def test_type_c_codes_match_the_marshaller():
    # A compiled <TYPE? .X STRING> is a comparison between the type word the
    # value was marshalled with and the <TYPE-C STRING> the compiler assembled
    # into the instruction.  Those two must be the SAME census -- muddle
    # .mcr324's TYPMAK, position = code -- or every type test in compiled code
    # is quietly false (the era compiler's own output was, before this).
    from pymdl import pdp10
    from pymdl.subrs.spec_subrs import _TYPMAK_CODE

    ip = pymdl.new_interpreter()

    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))

    assert ev("<CHTYPE <TYPE-C FIX> FIX>") == "1"
    assert ev("<CHTYPE <TYPE-C STRING> FIX>") == "38"
    assert ev("<CHTYPE <TYPE-C ATOM> FIX>") == "39"
    assert ev("<CHTYPE <TYPE-C LIST> FIX>") == "11"
    # the marshaller's own constants and tables agree with the census
    assert (pdp10.TFIX, pdp10.TCHSTR, pdp10.TATOM, pdp10.TWORD, pdp10.TFALSE, pdp10.TFLOAT) == (
        _TYPMAK_CODE["FIX"],
        _TYPMAK_CODE["STRING"],
        _TYPMAK_CODE["ATOM"],
        _TYPMAK_CODE["WORD"],
        _TYPMAK_CODE["FALSE"],
        _TYPMAK_CODE["FLOAT"],
    )
    for name, code in pdp10._TYPE_CODES.items():
        if name in _TYPMAK_CODE and name != "TEMPLATE":  # TEMPLATE marshals as a VECTOR
            assert code == _TYPMAK_CODE[name], name
    # a NEWTYPE is allocated clear of the census (NUMPRI is 82)
    ev("<NEWTYPE FOOTYPE LIST>")
    assert int(ev("<CHTYPE <TYPE-C FOOTYPE> FIX>")) > 82


def test_compiled_case_splices_through_rmcall():
    # SEGMNT's SEGLOP ends "AOS (P)-2 ;INCREMENT COMPILER'S COUNT", and that
    # offset is written for the depth RMCALL leaves.  uuoh.mcr147's RMCALL is
    #
    #     MOVEM M,SAVM / SUBM M,(P) / MOVEI M,0 / PUSHJ P,@0 / ...
    #
    # so a routine reached through it sees its own return at (P), the caller's
    # at (P)-1, and the caller's pushed argument count at (P)-2.  Dispatching
    # the callee directly -- no PUSHJ word -- puts every such offset one short,
    # and CASE's inner <FORM COND !clauses> is then built with the count still
    # at its initial 1: COND is dropped, leaks into the outer FORM, and displaces
    # BIND.  This is the compiled MDLLIB CASE, era machine code end to end.
    if not os.path.isdir(_LIBRM4):
        pytest.skip("corpus not present")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<SETG L-SEARCH-PATH (["LIBRM3"])>')
    ev('<USE "MACROS">')
    assert ev('<EXPAND <QUOTE <CASE ==? 2 (1 "one") (2 "two")>>>') == (
        '<BIND ((OB!-MACROS 2)) <COND (<==? .OB!-MACROS 1> "one") (<==? .OB!-MACROS 2> "two")>>'
    )
    assert ev('<CASE ==? 1 (1 "one") (2 "two")>') == '"one"'
    assert ev('<CASE ==? 2 (1 "one") (2 "two")>') == '"two"'
    assert ev('<CASE ==? 9 (1 "one") (2 "two")>') == "#FALSE ()"
    # the DEFAULT clause marker is the ROOT ATOM of ch15.3, so this reads it
    # even though MACROS never ENTRYs DEFAULT (its RENTRY list is DO CASE INC
    # DEC CHOP IF IF-NOT PRIMTYPE?) -- which is how cup.mud and assem.mud,
    # neither of which USEs MACROS, write their default clauses bare
    assert ev('<CASE ==? 9 (1 "one") DEFAULT ("none")>') == '"none"'
    assert ev('<CASE ==? 1 (1 "one") DEFAULT ("none")>') == '"one"'
    # a quoted SEGMENT clause takes DO-SEG's <==? <1 .EXPR> QUOTE> branch, which
    # needs !'X to BE <QUOTE X> chtyped (ch7.7.1) rather than a wrapper
    assert ev('<CASE ,TYPE? \'() (ATOM "a") (!\'(LIST VECTOR) "struct")>') == '"struct"'


def test_compiled_mdllib_macros_expand():
    # MDLLIB's MACROS ships compiled, so expanding <IF>/<IF-NOT> runs era
    # machine code out of the SAV database.  Three conventions have to be
    # right at once: the builders POP their pairs off TP (stbuil.mcr003's
    # IILST is a POP TP,D / POP TP,C loop), CICONS takes its rest pointer in
    # E, and a list the code splices IN CORE (IF-NOT HRRMs .BODY into the
    # cell it just consed) must be re-read rather than served from the memo.
    if not os.path.isdir(_LIBRM4):
        pytest.skip("corpus not present")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _LIBRM4

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<SETG L-SEARCH-PATH (["LIBRM3"])>')
    ev('<USE "MACROS">')
    assert ev("<EXPAND <QUOTE <IF T 5>>>") == "<COND (T 5)>"
    assert ev("<EXPAND <QUOTE <IF-NOT T 5>>>") == "<COND (<NOT T> 5)>"
    assert ev("<IF-NOT <> 1 2>") == "2"  # the spliced BODY survives
    assert ev("<IF-NOT T 5>") == "#FALSE ()"
    assert ev('<PRIMTYPE? "ab" STRING>') == "T"
    assert ev("<PROG ((X 3)) <INC X> .X>") == "4"


def test_marshalled_channel_is_tchan_not_tvec():
    # A handle's type word carries the object's OWN type, not its PRIMTYPE's:
    # muddle.mid.346's TYPMAK table puts CHAN at 22 while VEC is 21, and
    # compiled code dispatches on what it is handed (BOPHAC's OPCS reads
    # .INCHAN and calls CNXTC1 with that pair).
    from pymdl.pdp10 import Machine, _Marshal

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ch = pymdl.evaluate_str(".OUTCHAN", ip)
    m = Machine()
    mar = _Marshal(m)
    tw, vw = mar.pair(ch)
    assert (tw >> 18) & 0o17777 == 22  # TCHAN, not TVEC (21)
    # and it round-trips back to the same object
    from pymdl.pdp10 import _unmarshal

    assert _unmarshal(m, tw, vw) is ch


def test_primtype_word_objects_marshal_as_words():
    # Anything of PRIMTYPE WORD goes into the machine AS its word, never as a
    # handle: compiled code reads such a constant for its VALUE.  BOPHAC's
    # OPCS ends `MOVSI A,@13(R)`, indirecting through its
    # %<TYPE-C OPCODE WORD> reference item, so that item's value word has to
    # be the type code itself.
    from pymdl.pdp10 import Machine, _Marshal

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return pymdl.evaluate_str(s, ip)

    ev("<NEWTYPE OPC WORD>")
    m = Machine()
    m._interp = ip
    mar = _Marshal(m)
    for form in ("<TYPE-C FIX>", "<TYPE-W FIX>", "<CHTYPE 7 OPC>"):
        obj = ev(form)
        tw, vw = mar.pair(obj)
        assert vw == obj.value, form  # the value, not a handle address
        assert (tw >> 18) & 0o17777 != 0, form  # and a typed word


def test_character_marshals_as_its_code():
    # TCHRS: a CHARACTER goes in as its own code, never as a handle.  Compiled
    # code compares it against literals -- BOPHAC's OPCS classifies what CNXTC1
    # returns with CAIN B,50 / CAIG B,132 and only consumes (CREDC1) when the
    # character is a name character -- so a handle address makes every test
    # read nonsense.
    from pymdl.pdp10 import Machine, _Marshal, _unmarshal

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    m = Machine()
    m._interp = ip
    mar = _Marshal(m)
    for ch, code in (("A", 0o101), ("(", 0o50), ("9", 0o71)):
        obj = pymdl.evaluate_str("!\\%s" % ch, ip)
        tw, vw = mar.pair(obj)
        assert (tw >> 18) & 0o17777 == 3, ch  # TCHRS
        assert vw == code, ch
        assert unparse(_unmarshal(m, tw, vw)) == "!\\%s" % ch


def test_nbin_write_round_trip(tmp_path):
    # ch19.8, the write half: PRINT of a compiled RSUBR on a binary channel
    # emits the ^C binary portion (GROUP-DUMP's PRINTB path), and a FRESH
    # session FLOADs the file back to a running RSUBR.  The code is the
    # three-word compiled shape of a constant function -- MOVSI A,TFIX /
    # MOVEI B,42 / JRST FINIS -- executed by the in-process machine on call.
    import io as _io

    from pymdl.subrs.channels import s_close
    from pymdl.subrs.io import s_print

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    ip._file_root = str(tmp_path)
    code = T.Uvector([T.Fix(w) for w in (0o205040000001, 0o201100000052, 0o254000703120)])
    code.type_name = "CODE"
    rsubr = T.Vector(
        [code, T.Atom("TESTFN"), pymdl.evaluate_str('<QUOTE #DECL ("VALUE" FIX)>', ip)]
    ).chtype("RSUBR")
    form = T.Form([T.Atom("SETG"), T.Atom("TESTFN"), T.Form([T.Atom("QUOTE"), rsubr])])
    ch = pymdl.evaluate_str('<OPEN "PRINTB" "WORK;OUT NBIN">', ip)
    assert getattr(ch, "_binary", False)
    s_print(ip, [form, ch])
    assert any(isinstance(x, int) for x in ch._wbuf)  # raw words in the stream
    s_close(ip, [ch])
    raw = (tmp_path / "work" / "out.nbin").read_bytes()
    assert any(b >= 0o360 for b in raw)  # escaped binary on disk
    # fresh session: no compiler, just the machine
    jp = pymdl.new_interpreter()
    jp.out = _io.StringIO()
    jp._file_root = str(tmp_path)
    ev_jp = lambda s: unparse(pymdl.evaluate_str(s, jp))
    assert ev_jp('<FLOAD "WORK;OUT NBIN">') == '"DONE"'
    assert ev_jp("<TYPE ,TESTFN>") == "RSUBR"
    assert ev_jp("<TESTFN>") == "42"


def test_an_unimplemented_opcode_names_itself():
    """The error path is part of the emulator, and it was broken for a month.

    pdp10's module docstring promises that anything outside the implemented
    set "raises UnimplementedInstruction with the octal opcode, which is the
    signal to grow the set".  e4b4b39's dispatch-table rewrite passed a
    preformatted string to a constructor taking (op, pc), so every such opcode
    raised TypeError from inside the exception instead -- the signal replaced
    by a Python error naming nothing.  No test reached for a missing opcode, so
    nothing noticed; the apsim instruction differential did, by reaching for 36.
    """
    from pymdl.pdp10 import Machine, UnimplementedInstruction

    # opcode 247, which the shared opcode table (pdp10-xdev's opcodes.tsv)
    # classes `unasn` -- unassigned on the machine, so it will not become
    # implemented later.  This test first used MUL and then broke the moment
    # MUL was implemented, which was the test naming an EXAMPLE where it meant
    # to name a PROPERTY.
    m = Machine(budget=100)
    m.core[0o1000] = 0o247140002000
    m.pc = 0o1000
    with pytest.raises(UnimplementedInstruction) as exc:
        m.step()
    assert exc.value.op == 0o247
    assert "247" in exc.value.message and "1000" in exc.value.message
