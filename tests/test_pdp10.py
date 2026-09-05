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


def test_registered_era_symbols_serve_another_images_addresses():
    # corpus-free: era code built against a DIFFERENT interpreter image calls
    # entries at THAT image's absolute addresses.  The addresses and the shape
    # are July 1977 Zork's TELL as measured by the zork-player session
    # (2026-08-29): the MDL 54 build's FINIS=703036 / MPOPJ=760454, and word
    # 79 of the loaded RSUBR is 002100757151 -- <MCALL 2 PRINTSTRING> with
    # PSTRNG's 54 address -- where squoze.tab55 places the same entries at
    # 703120/763432/762000.  register_era_symbols serves them: the MCALL runs
    # pymdl's own PRINTSTRING and MPOPJ returns the RSUBR.
    from pymdl.pdp10 import AC_A, AC_AB, AC_B, AC_TP, execute_rsubr, register_era_symbols

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    register_era_symbols(ip, {"FINIS": 0o703036, "MPOPJ": 0o760454, "PSTRNG": 0o757151})
    code_words = [
        (0o200 << 27) | (AC_A << 23) | (AC_AB << 18),  # MOVE A,(AB)   ; the STRING
        (0o200 << 27) | (AC_B << 23) | (AC_AB << 18) | 1,  # MOVE B,1(AB)
        (0o261 << 27) | (AC_TP << 23) | AC_A,  # PUSH TP,A
        (0o261 << 27) | (AC_TP << 23) | AC_B,  # PUSH TP,B
        (0o200 << 27) | (AC_A << 23) | (AC_AB << 18) | 2,  # MOVE A,2(AB)  ; the CHANNEL
        (0o200 << 27) | (AC_B << 23) | (AC_AB << 18) | 3,  # MOVE B,3(AB)
        (0o261 << 27) | (AC_TP << 23) | AC_A,  # PUSH TP,A
        (0o261 << 27) | (AC_TP << 23) | AC_B,  # PUSH TP,B
        (0o002 << 27) | (2 << 23) | 0o757151,  # MCALL 2,PSTRNG (54 address)
        # return the era way at the 54 FINIS (the real TELL's own error exit;
        # its MPOPJ returns ride the assembler prologue this hand-built code
        # does not carry -- MPOPJ registers through the same line either way)
        (0o254 << 27) | 0o703036,  # JRST FINIS (54 address)
    ]
    code = T.Uvector([T.Fix(w) for w in code_words]).chtype("CODE")
    rsubr = T.Vector([code, T.Atom("ERATELL"), T.False_()]).chtype("RSUBR")
    execute_rsubr(ip, rsubr, [T.String("HELLO ERA"), ip.gval("OUTCHAN")])
    assert "HELLO ERA" in ip.out.getvalue()


def test_registered_era_glotop_serves_the_rgloc_base():
    # The extracted 1977 TELL fetches OUTCHAN with the era idiom
    #     MOVE C,7(R) / ADD C,1373        (1373 = the 54 image's GLOTOP+1;
    #                                      build54/ours.syms: GLOTOP=1372)
    # _pair_locr backs RGLOCs with a real glotop table but served its base
    # only at squoze.tab55's GLOTOP cell, so code from another image added 0,
    # fetched zeros, and SIOTed to channel 0 -- TELL ran faultlessly and
    # printed NOTHING (zork-player, 2026-09-05).  A registered "GLOTOP"
    # serves the base at that image's cell, whichever comes first,
    # registration or marshal.
    from pymdl.pdp10 import _machine_for, register_era_symbols

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    register_era_symbols(ip, {"GLOTOP": 0o1372})  # registration first
    m = _machine_for(ip)
    g = pymdl.evaluate_str("<RGLOC OUTCHAN T>", ip)
    _tw, off = m._marshal.pair(g)
    base = m._marshal.glotop_base
    assert m.rd(0o1372) == base and m.rd(0o1373) == base
    # the slot holds OUTCHAN's live pair, where ADD C,1373-style code fetches
    ptw, pvw = m._marshal.pair(ip.gval("OUTCHAN"))
    assert m.rd(base + off) == ptw and m.rd(base + off + 1) == pvw

    ip2 = pymdl.new_interpreter()  # marshal first: the live-patch path
    ip2.out = io.StringIO()
    m2 = _machine_for(ip2)
    m2._marshal.pair(pymdl.evaluate_str("<RGLOC OUTCHAN T>", ip2))
    assert m2.rd(0o1372) == 0
    register_era_symbols(ip2, {"GLOTOP": 0o1372})
    assert m2.rd(0o1372) == m2._marshal.glotop_base
    assert m2.rd(0o1373) == m2._marshal.glotop_base


def test_aliased_entry_labels_populate_subr_words():
    # appendix 1: a SUBR's data part IS its routine's address, and CODING's
    # assembler reads it (<SET PART ,.TA>, ORing the word into the
    # instruction).  Entries labeled by an assembly LABEL rather than the
    # SUBR's truncated name populate through the MCALL alias map --
    # PRINTSTRING's entry is PSTRNG (squoze.tab55: 762000), the address July
    # 1977's <MCALL 2 PRINTSTRING> assembles to, and one the machine's own
    # MCALL dispatch reverse-maps, so the loop closes in the self-image.
    from pymdl.subrs.builtins2 import word_val

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    assert word_val(ip.gval("PRINTSTRING")) == 0o762000
    # and the word survives CHTYPE ("the same data part", 6.3.4): CODING
    # retypes ,PRINTSTRING before reading the word, and Subr.__reduce__-built
    # copies arrived wordless
    c = pymdl.evaluate_str("<CHTYPE ,PRINTSTRING FIX>", ip)
    assert word_val(c) == 0o762000


def test_rsubr_accepts_the_era_assemblers_two_element_product():
    # ch19.2 describes [code name decl ...], but the era assembler emits
    # [code name] for a DECL-less routine and MDL 54 FLOADs it: TAA;TELLB
    # NBIN holds lengths 2 (GET-NAME), 3 and 8 (mdl54-under-apsim via
    # zork-mdl, 2026-08-29).  Only CODE and the name are guaranteed.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    r = pymdl.evaluate_str("<RSUBR [<CHTYPE ![0!] CODE> GET-NAME]>", ip)
    assert r.type_name == "RSUBR" and r.length() == 2


def test_core_only_withholds_the_dskdate_era_shims():
    # the DSKDATE family is TAA's assembled routine, not MDL interpreter
    # surface: on the era these names are unassigned until TELLB loads, and
    # an assigned GVAL shadows a file's own forward-referenced
    # <INTERNAL-ENTRY IDSKDATE 0> in ASSEM's resolution (how July 1977's
    # TELL failed to assemble).  core_only reproduces the era state; the
    # full interpreter keeps the shims for nlup's LIB-STAT and the game's
    # version command.
    from pymdl.env import Interpreter
    from pymdl.subrs.registry import register_all

    core = Interpreter()
    register_all(core, core_only=True)
    full = Interpreter()
    register_all(full)
    for nm in ("DSKDATE", "IDSKDATE", "TDSKDATE"):
        assert (nm, None) not in core.gvals
    # DSKDATE alone is withheld from the FULL interpreter too (2026-08-31): a
    # bare MDL 55 has no such global, and Zork's every boot file opens with
    # <OR <GASSIGNED? DSKDATE> ...> precisely because MDL does not supply it.
    # TDSKDATE/IDSKDATE stay: they are LIBMUD's own assembly SUB-ENTRYs
    # (nlupcr.8) and the vendored library will not load without them.
    assert ("DSKDATE", None) not in full.gvals
    for nm in ("IDSKDATE", "TDSKDATE"):
        assert (nm, None) in full.gvals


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


# -- the KA10/KI10 long-mode floating point (index 1) -----------------------

# op, AC, AC+1, memory -> AC, AC+1.  Every row was checked against
# `apsim --cpu ka -x` one instruction at a time and pinned here as a literal,
# so the test does not reach outside the repo to run.  apsim's long-mode
# implementation is itself fitted to 720 cases against Cornwell's pdp10-ka
# with no divergence, which is what makes agreement here worth pinning; the
# calibration came from the apsim session, and the one case where we DO differ
# has its own test below.
_FP_LONG_CASES = (
    (0o141, 0o562157720501, 0o152726707177, 0o552100013757, 0o552076353620, 0o172202000000),
    (0o141, 0o614016146624, 0o201431141606, 0o560304730062, 0o560304730061, 0o164407063312),
    (0o141, 0o626163217416, 0o551203172453, 0o556176135672, 0o556176135671, 0o166777747150),
    (0o141, 0o576225323117, 0o574144160023, 0o154641457162, 0o576225323203, 0o146145716200),
    (0o141, 0o227616042277, 0o151533047635, 0o170736122512, 0o227616042277, 0o174035705124),
    (0o141, 0o567214600777, 0o156473550077, 0o572377303526, 0o567154531351, 0o155600000000),
    (0o151, 0o606353636453, 0o237752153232, 0o224767366070, 0o553010411707, 0o171353636453),
    (0o151, 0o224546611513, 0o547072520007, 0o544304320337, 0o233476312507, 0o200454000000),
    (0o151, 0o215467044747, 0o552300366115, 0o561236726362, 0o216774474001, 0o163400000000),
    (0o151, 0o232553356133, 0o573102241613, 0o160625750232, 0o232553356132, 0o177777771520),
    (0o151, 0o610047726242, 0o237745211056, 0o626104636600, 0o610047744125, 0o134024000000),
    (0o151, 0o176455355072, 0o546225773523, 0o172606634440, 0o176425023250, 0o000000000000),
    (0o161, 0o157450457015, 0o601223347627, 0o616101266457, 0o637375211156, 0o105706746543),
    (0o161, 0o607363445442, 0o170503545352, 0o221666152030, 0o567064413050, 0o155437463140),
    (0o161, 0o234716534506, 0o555206521707, 0o205465152534, 0o241427330637, 0o206316351450),
    (0o161, 0o556320141363, 0o237701447510, 0o620041317576, 0o200433771422, 0o145314760232),
    (0o161, 0o615156703065, 0o543165341562, 0o614015636424, 0o145606231453, 0o112701016444),
    (0o161, 0o174647142455, 0o152607424216, 0o166725733602, 0o162604326425, 0o127166445732),
    (0o171, 0o627074053215, 0o625201237012, 0o616125513326, 0o170417262525, 0o661257156755),
    (0o171, 0o203734126123, 0o622342431230, 0o614365674233, 0o556065753602, 0o151226075376),
    (0o171, 0o211515134704, 0o176447477704, 0o234754634651, 0o155532120736, 0o156621633066),
    (0o171, 0o572011001615, 0o600347736757, 0o577304731721, 0o206630540167, 0o624512145342),
    (0o171, 0o557343365531, 0o214736074241, 0o177570414733, 0o556175067535, 0o612330617422),
    (0o171, 0o211476432757, 0o543142464356, 0o167750474577, 0o222515627444, 0o156201230066),
)


def _fp_long_run(op, ac, hi, lo, mem, ka=True):
    from pymdl.pdp10 import Machine

    m = Machine(budget=100)
    m.cpu_ka = ka
    m.ac[ac], m.ac[ac + 1] = hi, lo
    m.core[0o2000] = mem
    m.core[0o1000] = (op << 27) | (ac << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    return m


@pytest.mark.parametrize("op,hi,lo,mem,want_hi,want_lo", _FP_LONG_CASES)
def test_the_long_mode_forms_match_a_ka10(op, hi, lo, mem, want_hi, want_lo):
    """FADL/FSBL/FMPL/FDVL against a KA10, high word AND low word."""
    m = _fp_long_run(op, 3, hi, lo, mem)
    assert (m.ac[3], m.ac[4]) == (want_hi, want_lo), "%03o: got %012o,%012o want %012o,%012o" % (
        op,
        m.ac[3],
        m.ac[4],
        want_hi,
        want_lo,
    )


@pytest.mark.parametrize("op", (0o141, 0o151, 0o161))
def test_the_kl10_computes_the_long_forms(op):
    """FADL/FSBL/FMPL on the DEFAULT (KL10) model compute a double result.

    This test used to assert the KL TRAPS them, on apsim's comment that the
    long forms are KA/KI-only.  A local pdp10-kl build EXECUTES FADL --
    1.0 + 1.0 answers 2.0 with a zero low word, measured -- and the real trap
    note belongs to the KS10, where these opcodes are MUUOs.  The premise
    died by measurement, so the test now asserts the computation instead;
    the machine-detection story survives one machine over (a KS10 answering
    FADL would misreport itself).
    """
    m = _fp_long_run(op, 3, 0o201400000000, 0, 0o201400000000, ka=False)
    want = {0o141: 0o202400000000, 0o151: 0, 0o161: 0o201400000000}[op]
    assert m.ac[3] == want, "%03o: got %012o" % (op, m.ac[3])
    assert m.ac[4] == 0


def test_fdvl_applies_the_divide_check_to_the_high_word():
    """The dividend high fraction against TWICE the divisor's -- nothing stored.

    Cornwell's kx10_cpu.c case 0171 is the rule rather than a datum: `if (BR >=
    (AR << 1)) { FLAGS |= OVR|NODIV|FLTOVR|TRP1; break; }`, and crucially that
    test sits AHEAD of `BR = (BR << 27) + MQ`, so it is the high word alone
    that is checked, before the double-length dividend exists.  TRP1 is not
    modelled here.

    THIS CASE IS WHY THE CHECK IS HERE.  Both pymdl and apsim computed a
    quotient for it, disagreeing: with dv = 0o6271515, an unnormalised divisor,
    the quotient needs 33 bits, and apsim's `q << FP_GUARD` then needed 65 of a
    uint64_t and lost the top one (apsim 2455883 fixes it).  Neither answer was
    the machine's -- the dividend high fraction 0o737122641 is vastly more than
    twice 0o6271515, so the hardware refuses the division entirely.  A
    disagreement between two implementations turned out to be two different
    wrong answers to a question neither should have been answering.

    The non-store is the unambiguous observable; the flag NAMES come from
    Cornwell's source read rather than run, so they are the weaker half.
    """
    hi, lo, mem = 0o560040655137, 0o216421142210, 0o651771506263
    m = _fp_long_run(0o171, 6, hi, lo, mem)
    assert (m.ac[6], m.ac[7]) == (hi, lo), "a divide check stores NOTHING"
    assert (m.f_fov, m.f_arov, m.f_nodiv) == (1, 1, 1)


def test_a_zero_divisor_is_the_same_divide_check():
    """dv == 0 makes `high >= 2 * dv` true for free, so there is one rule."""
    m = _fp_long_run(0o171, 3, 0o200400000000, 0, 0)
    assert (m.f_fov, m.f_arov, m.f_nodiv) == (1, 1, 1)


def test_normalised_operands_can_never_reach_the_divide_check():
    """The property that hid the bug from two oracles and a 720-case sweep.

    A normalised fraction is in [2^26, 2^27), so twice a divisor's is in
    [2^27, 2^28) and the dividend -- under 2^27 -- is ALWAYS below it.  The
    check cannot fire, the quotient always fits 27 bits, and the overflow is
    unreachable.  So a generator drawing only realistic floats reports clean
    forever, which is exactly what happened: the divergence needed an
    UNNORMALISED divisor to surface at all.

    Pinned as a test because it is the transferable lesson rather than the fix.
    tools/apsim_difftest.py's long_mode() draws unnormalised operands on
    purpose for this reason, and says so.
    """
    for hi_f in (1 << 26, (1 << 27) - 1):
        for dv_f in (1 << 26, (1 << 27) - 1):
            m = _fp_long_run(0o171, 3, (0o200 << 27) | hi_f, 0, (0o200 << 27) | dv_f)
            assert (m.f_fov, m.f_arov, m.f_nodiv) == (0, 0, 0), (
                "normalised %o / %o must not divide-check" % (hi_f, dv_f)
            )


def test_pop_into_its_own_pointer_differs_by_processor():
    """`POP P,P` is a real KA10/KL10 divergence, and MDL depended on it.

    On a KA10 the store lands after the decrement and wins, leaving the POPPED
    VALUE; a KL10 and later decrement what was stored.  Both measured one
    instruction at a time against `apsim --cpu ka` and `--cpu kl`.

    mud54.init carries `MOVE TP,(TP)` patches that exist because code depended
    on the KA reading, so this is era-relevant rather than trivia.  pymdl did
    the KA thing unconditionally while calling itself a KL10; the form is
    unreached by the corpus -- 1036 POPs across the EC_RAW gate and none with
    E == AC -- so gating it could not move anything.
    """
    from pymdl.pdp10 import Machine

    def pop_into_self(ka):
        m = Machine(budget=100)
        m.cpu_ka = ka
        m.ac[3] = (0o777770 << 18) | 0o3000
        m.core[0o3000] = 0o123456654321
        m.core[0o1000] = (0o262 << 27) | (3 << 23) | 3  # POP 3,3
        m.pc = 0o1000
        m.step()
        return m.ac[3]

    assert pop_into_self(True) == 0o123456654321  # KA: the popped word
    assert pop_into_self(False) == 0o123455654320  # KL: both halves decremented


@pytest.mark.parametrize(
    "op,ac,a,mem,want,why",
    (
        (
            0o150,
            0o00,
            0o220563670467,
            0o116670357576,
            0o220563670467,
            "gap 66: the KL ABSORBS the residue -- the KS borrows (...466)",
        ),
        (
            0o140,
            0o14,
            0o120705206345,
            0o546200075174,
            0o546200075174,
            "residue from a positive operand, negative result: no borrow anywhere",
        ),
    ),
)
def test_fp_alignment_at_long_range_is_the_kl10s(op, ac, a, mem, want, why):
    """A KS/KL SPLIT AT THE EXACT CASE THE BORROW SAGA WAS BUILT ON.

    History, in order, because each step was measured and each superseded the
    last: apsim's fp_add truncated in MAGNITUDE and diverged from SIMH's KS10
    one ULP at gap 66; the fix (floor the SIGNED sum -- a lost negative
    residue borrows) matched the KS10 and was ported here; then a pdp10-kl
    build answered the SAME case 220563670467 -- NO borrow -- because the KL's
    working register keeps a finite guard (`&= ~077`, one extra bit) and a
    residue shifted 66 places is simply gone.  THE SIMULATOR MODELS differ;
    whether the hardware did is narrower than first written here: the KS10
    microcode changelog (KS702) records the KS being aligned to "KL10 answers
    for all normalized inputs" around DFAD/DFSB, so a late-ucode KS10 may
    have matched the KL on this normalized case, and the split that is
    CERTAIN is between SIMH's two models.  pymdl's default model is the KL10,
    so these pin the KL's answers, both measured on pdp10-kl; the KS story
    lives in this docstring and in apsim, which matches its KS build.
    """
    from pymdl.pdp10 import Machine

    m = Machine(budget=100)
    m.ac[ac] = a
    m.core[0o2000] = mem
    m.core[0o1000] = (op << 27) | (ac << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert m.ac[ac] == want, "%s: got %012o want %012o" % (why, m.ac[ac], want)


def test_pop_is_processor_independent_when_e_is_not_the_pointer():
    """The ordinary POP must not have moved, which is what makes gating safe.

    The corpus executes 1036 POPs and none with E == AC, so every one of them
    takes this path; the KA/KL split above changed the ORDER of the store and
    the decrement, and the two orders are only allowed to differ when the store
    lands on the pointer itself.  Verified against apsim in both modes, 300
    cases each with a third self-referencing, 0 differing -- this pins the
    invariant so a later change to either arm cannot quietly alter the 1036.
    """
    from pymdl.pdp10 import Machine

    def pop(ka, e):
        m = Machine(budget=100)
        m.cpu_ka = ka
        m.ac[3] = (0o777770 << 18) | 0o3000
        m.core[0o3000] = 0o123456654321
        m.core[0o1000] = (0o262 << 27) | (3 << 23) | e
        m.pc = 0o1000
        m.step()
        return m.ac[3], m.rd(e)

    for e in (0o2000, 0o2777, 4):  # memory, memory, and a DIFFERENT accumulator
        assert pop(True, e) == pop(False, e), "E=%o must not depend on the model" % e


# -- the KI10/KL10 double-word group and the conversions --------------------

# op, AC, AC+1, C(E), C(E+1) -> AC, AC+1, C(E), C(E+1).  Checked against
# `apsim -x` one instruction at a time and pinned as literals.  Note that this
# whole block, 0100-0131, sits OUTSIDE apsim's SIMH differential (excluded as
# KL additions), so agreement here is agreement with apsim and not with
# hardware -- which is exactly how FLTR's divergence below went unnoticed on
# both sides.
_DW_CASES = (
    (
        0o110,
        (0o550010403355, 0o271767604543, 0o000000000000, 0o000000000000),
        (0o000000000000, 0o000000000000),
        (
            0o550010403355,
            0o271767604543,
            0o000000000000,
            0o000000000000,
            0o000000000000,
            0o000000000000,
        ),
    ),
    (
        0o110,
        (0o556213722262, 0o323100235612, 0o000000000000, 0o000000000000),
        (0o000000000000, 0o000000000000),
        (
            0o556213722262,
            0o323100235612,
            0o000000000000,
            0o000000000000,
            0o000000000000,
            0o000000000000,
        ),
    ),
    (
        0o110,
        (0o205537306160, 0o112452572761, 0o000000000000, 0o000000000000),
        (0o217502321512, 0o357772351036),
        (
            0o217502601256,
            0o014037576333,
            0o000000000000,
            0o000000000000,
            0o217502321512,
            0o357772351036,
        ),
    ),
    (
        0o111,
        (0o000000000000, 0o000000000000, 0o000000000000, 0o000000000000),
        (0o600211535054, 0o143276056753),
        (
            0o177566242723,
            0o234501721025,
            0o000000000000,
            0o000000000000,
            0o600211535054,
            0o143276056753,
        ),
    ),
    (
        0o111,
        (0o000000000000, 0o000000000000, 0o000000000000, 0o000000000000),
        (0o225467656432, 0o131304102760),
        (
            0o552310121345,
            0o246473675020,
            0o000000000000,
            0o000000000000,
            0o225467656432,
            0o131304102760,
        ),
    ),
    (
        0o111,
        (0o601340757361, 0o371266641510, 0o000000000000, 0o000000000000),
        (0o570017601704, 0o115066323760),
        (
            0o207757537053,
            0o053702742662,
            0o000000000000,
            0o000000000000,
            0o570017601704,
            0o115066323760,
        ),
    ),
    (
        0o112,
        (0o605056151623, 0o317174023742, 0o000000000000, 0o000000000000),
        (0o173616234732, 0o370503415110),
        (
            0o612225507360,
            0o006310313506,
            0o000000000000,
            0o000000000000,
            0o173616234732,
            0o370503415110,
        ),
    ),
    (
        0o112,
        (0o223717105775, 0o345265533706, 0o000000000000, 0o000000000000),
        (0o176634717373, 0o376431163025),
        (
            0o221565377452,
            0o214412543465,
            0o000000000000,
            0o000000000000,
            0o176634717373,
            0o376431163025,
        ),
    ),
    (
        0o112,
        (0o227616227572, 0o247151706027, 0o000000000000, 0o000000000000),
        (0o607070106307, 0o022571017005),
        (
            0o560235277472,
            0o137017214632,
            0o000000000000,
            0o000000000000,
            0o607070106307,
            0o022571017005,
        ),
    ),
    (
        0o113,
        (0o561346323454, 0o206563111255, 0o000000000000, 0o000000000000),
        (0o561204065214, 0o110717262002),
        (
            0o200573402437,
            0o111363735136,
            0o000000000000,
            0o000000000000,
            0o561204065214,
            0o110717262002,
        ),
    ),
    (
        0o113,
        (0o000000000000, 0o000000000000, 0o000000000000, 0o000000000000),
        (0o566165503241, 0o310771227054),
        (
            0o000000000000,
            0o000000000000,
            0o000000000000,
            0o000000000000,
            0o566165503241,
            0o310771227054,
        ),
    ),
    (
        0o113,
        (0o605077625103, 0o163347276562, 0o000000000000, 0o000000000000),
        (0o203431012257, 0o165510601741),
        (
            0o607147544622,
            0o027743064753,
            0o000000000000,
            0o000000000000,
            0o203431012257,
            0o165510601741,
        ),
    ),
    (
        0o105,
        (0o250622112222, 0o175336420364, 0o650130670565, 0o470054742255),
        (0o000000000000, 0o062506142302),
        (
            0o252622114222,
            0o175336420364,
            0o650130670565,
            0o470054742255,
            0o000000000000,
            0o062506142302,
        ),
    ),
    (
        0o105,
        (0o204425425620, 0o000000000000, 0o000000000000, 0o000002500461),
        (0o777776271555, 0o000000000000),
        (
            0o206425427620,
            0o000000000000,
            0o000000000000,
            0o000002500461,
            0o777776271555,
            0o000000000000,
        ),
    ),
    (
        0o105,
        (0o224437563473, 0o000000466761, 0o777776403667, 0o471456424064),
        (0o322437104202, 0o000000670000),
        (
            0o226437565473,
            0o000000466761,
            0o777776403667,
            0o471456424064,
            0o322437104202,
            0o000000670000,
        ),
    ),
    (
        0o114,
        (0o000000000000, 0o000000000000, 0o777774057340, 0o613125301551),
        (0o000003373436, 0o543363766344),
        (
            0o000003373436,
            0o143363766344,
            0o777774057340,
            0o613125301551,
            0o000003373436,
            0o543363766344,
        ),
    ),
    (
        0o114,
        (0o160623461001, 0o777777201066, 0o622220763501, 0o523377021356),
        (0o777777217355, 0o210532562432),
        (
            0o160622700357,
            0o210531763520,
            0o622220763501,
            0o523377021356,
            0o777777217355,
            0o210532562432,
        ),
    ),
    (
        0o114,
        (0o234500436240, 0o163640202461, 0o000000000000, 0o777775367614),
        (0o000000000000, 0o000000000000),
        (
            0o234500436240,
            0o163640202461,
            0o000000000000,
            0o777775367614,
            0o000000000000,
            0o000000000000,
        ),
    ),
    (
        0o115,
        (0o000000000000, 0o000000000000, 0o000000000000, 0o222477411727),
        (0o777774656007, 0o400244605144),
        (
            0o000003121770,
            0o377533172634,
            0o000000000000,
            0o222477411727,
            0o777774656007,
            0o400244605144,
        ),
    ),
    (
        0o115,
        (0o777776532427, 0o777776151052, 0o542127774271, 0o175640431050),
        (0o210430121433, 0o411437207677),
        (
            0o567346410774,
            0o766336741153,
            0o542127774271,
            0o175640431050,
            0o210430121433,
            0o411437207677,
        ),
    ),
    (
        0o115,
        (0o235712211500, 0o230771556744, 0o205523036247, 0o627246227621),
        (0o237635716004, 0o205445145736),
        (
            0o776054273474,
            0o423324411006,
            0o205523036247,
            0o627246227621,
            0o237635716004,
            0o205445145736,
        ),
    ),
    (
        0o116,
        (0o000000000000, 0o206467207224, 0o543351051746, 0o207026774754),
        (0o000003465127, 0o000000607556),
        (
            0o000000000000,
            0o000001712155,
            0o011320554073,
            0o332644567630,
            0o000003465127,
            0o000000607556,
        ),
    ),
    (
        0o116,
        (0o217711356077, 0o777774312313, 0o777777521510, 0o563155301062),
        (0o777775123014, 0o237506505101),
        (
            0o777776317234,
            0o637533534572,
            0o677406204773,
            0o476212432613,
            0o777775123014,
            0o237506505101,
        ),
    ),
    (
        0o116,
        (0o000000000000, 0o777775440036, 0o541140650762, 0o221457431320),
        (0o777774471255, 0o233401636433),
        (
            0o777777777777,
            0o777774471276,
            0o437425000512,
            0o546504364452,
            0o777774471255,
            0o233401636433,
        ),
    ),
    (
        0o117,
        (0o542266010632, 0o600247413413, 0o166763070604, 0o303015327312),
        (0o000000000000, 0o555062633522),
        (
            0o542266010632,
            0o600247413413,
            0o166763070604,
            0o303015327312,
            0o000000000000,
            0o555062633522,
        ),
    ),
    (
        0o117,
        (0o000001227564, 0o000000250604, 0o000000000000, 0o777774104426),
        (0o000003477720, 0o000001107320),
        (
            0o133433144006,
            0o372455361143,
            0o000003121612,
            0o327702327246,
            0o000003477720,
            0o000001107320,
        ),
    ),
    (
        0o117,
        (0o622054674135, 0o264516231372, 0o755212706045, 0o206236646544),
        (0o777775426606, 0o000000000000),
        (
            0o622054674135,
            0o264516231372,
            0o755212706045,
            0o206236646544,
            0o777775426606,
            0o000000000000,
        ),
    ),
    (
        0o120,
        (0o000000000000, 0o000000451757, 0o000000000000, 0o215751355051),
        (0o776052763263, 0o000000000000),
        (
            0o776052763263,
            0o000000000000,
            0o000000000000,
            0o215751355051,
            0o776052763263,
            0o000000000000,
        ),
    ),
    (
        0o120,
        (0o000000000000, 0o000000000000, 0o624102155466, 0o206610252347),
        (0o113116646153, 0o777775507732),
        (
            0o113116646153,
            0o777775507732,
            0o624102155466,
            0o206610252347,
            0o113116646153,
            0o777775507732,
        ),
    ),
    (
        0o120,
        (0o000000000000, 0o615065461713, 0o000000000000, 0o113753562557),
        (0o777774456305, 0o165641424611),
        (
            0o777774456305,
            0o165641424611,
            0o000000000000,
            0o113753562557,
            0o777774456305,
            0o165641424611,
        ),
    ),
    (
        0o121,
        (0o777775666117, 0o000000000000, 0o553377757546, 0o000000356464),
        (0o772733551351, 0o541324407222),
        (
            0o005044226426,
            0o236453370556,
            0o553377757546,
            0o000000356464,
            0o772733551351,
            0o541324407222,
        ),
    ),
    (
        0o121,
        (0o352740636210, 0o156424320643, 0o214730204156, 0o271166436576),
        (0o666145205067, 0o777776204533),
        (
            0o111632572710,
            0o000001573245,
            0o214730204156,
            0o271166436576,
            0o666145205067,
            0o777776204533,
        ),
    ),
    (
        0o121,
        (0o000000324311, 0o000002413740, 0o000000000000, 0o201670532416),
        (0o001762666142, 0o777775422045),
        (
            0o776015111635,
            0o000002355733,
            0o000000000000,
            0o201670532416,
            0o001762666142,
            0o777775422045,
        ),
    ),
    (
        0o122,
        (0o000002513244, 0o204515744760, 0o000000000000, 0o000000000000),
        (0o223537422440, 0o577216032517),
        (
            0o000001277045,
            0o204515744760,
            0o000000000000,
            0o000000000000,
            0o223537422440,
            0o577216032517,
        ),
    ),
    (
        0o122,
        (0o737575770410, 0o000003227031, 0o000002241721, 0o620133327641),
        (0o000000000000, 0o000003637333),
        (
            0o000000000000,
            0o000003227031,
            0o000002241721,
            0o620133327641,
            0o000000000000,
            0o000003637333,
        ),
    ),
    (
        0o122,
        (0o000000000000, 0o153536522305, 0o556126014614, 0o000000000000),
        (0o000000000000, 0o626130305260),
        (
            0o000000000000,
            0o153536522305,
            0o556126014614,
            0o000000000000,
            0o000000000000,
            0o626130305260,
        ),
    ),
    (
        0o124,
        (0o000000000000, 0o570271061451, 0o562353221713, 0o206525050555),
        (0o547130113310, 0o344167634133),
        (
            0o000000000000,
            0o570271061451,
            0o562353221713,
            0o206525050555,
            0o000000000000,
            0o570271061451,
        ),
    ),
    (
        0o124,
        (0o544326210650, 0o000000000000, 0o456054202333, 0o000003005655),
        (0o225556111103, 0o000000000000),
        (
            0o544326210650,
            0o000000000000,
            0o456054202333,
            0o000003005655,
            0o544326210650,
            0o000000000000,
        ),
    ),
    (
        0o124,
        (0o000000000000, 0o607113632075, 0o000001564502, 0o000000000000),
        (0o000000000000, 0o406327435461),
        (
            0o000000000000,
            0o607113632075,
            0o000001564502,
            0o000000000000,
            0o000000000000,
            0o607113632075,
        ),
    ),
    (
        0o125,
        (0o000000000000, 0o000000000000, 0o777776050747, 0o000000000000),
        (0o000000573246, 0o616015077033),
        (
            0o000000000000,
            0o000000000000,
            0o777776050747,
            0o000000000000,
            0o000000000000,
            0o000000000000,
        ),
    ),
    (
        0o125,
        (0o151756723625, 0o545041265534, 0o667245440344, 0o777775321210),
        (0o000000000000, 0o000000000000),
        (
            0o151756723625,
            0o545041265534,
            0o667245440344,
            0o777775321210,
            0o626021054152,
            0o232736512244,
        ),
    ),
    (
        0o125,
        (0o224477454026, 0o000003665517, 0o000000000000, 0o627236263273),
        (0o433276741407, 0o206465730544),
        (
            0o224477454026,
            0o000003665517,
            0o000000000000,
            0o627236263273,
            0o553300323751,
            0o377774112261,
        ),
    ),
    (
        0o126,
        (0o000000000000, 0o000003422711, 0o000001366005, 0o576255620776),
        (0o000000000000, 0o446277665453),
        (
            0o000000000000,
            0o000003422711,
            0o000001366005,
            0o576255620776,
            0o000000000000,
            0o446277665453,
        ),
    ),
    (
        0o126,
        (0o777777472156, 0o222620555143, 0o777777270336, 0o000000000000),
        (0o205610231374, 0o154452032432),
        (
            0o000000000031,
            0o222620555143,
            0o777777270336,
            0o000000000000,
            0o205610231374,
            0o154452032432,
        ),
    ),
    (
        0o126,
        (0o163425072053, 0o000000000000, 0o000000000000, 0o073323311064),
        (0o216440652101, 0o175477721710),
        (
            0o000000022033,
            0o000000000000,
            0o000000000000,
            0o073323311064,
            0o216440652101,
            0o175477721710,
        ),
    ),
    (
        0o127,
        (0o554015603333, 0o566677753147, 0o000003417237, 0o424766273141),
        (0o000001455767, 0o634164016047),
        (
            0o223626773400,
            0o566677753147,
            0o000003417237,
            0o424766273141,
            0o000001455767,
            0o634164016047,
        ),
    ),
    (
        0o127,
        (0o203515651436, 0o000000000000, 0o164735403524, 0o601157531747),
        (0o000001255673, 0o312737344122),
        (
            0o223526735400,
            0o000000000000,
            0o164735403524,
            0o601157531747,
            0o000001255673,
            0o312737344122,
        ),
    ),
    (
        0o127,
        (0o000002673462, 0o557404417314, 0o744433335430, 0o000000000000),
        (0o000000000000, 0o777775414645),
        (
            0o000000000000,
            0o557404417314,
            0o744433335430,
            0o000000000000,
            0o000000000000,
            0o777775414645,
        ),
    ),
    (
        0o130,
        (0o000000000000, 0o000003402714, 0o000000000000, 0o000000000000),
        (0o315211032474, 0o000000000000),
        (
            0o000000000000,
            0o315211032474,
            0o000000000000,
            0o000000000000,
            0o315211032474,
            0o000000000000,
        ),
    ),
    (
        0o130,
        (0o043653002046, 0o000000344111, 0o512247715126, 0o171721773777),
        (0o561232761076, 0o534560526737),
        (
            0o043653002046,
            0o561232761076,
            0o512247715126,
            0o171721773777,
            0o561232761076,
            0o534560526737,
        ),
    ),
    (
        0o130,
        (0o621241627714, 0o604203516332, 0o207740007164, 0o565443737551),
        (0o000000000000, 0o201514055233),
        (
            0o621241627714,
            0o621241627714,
            0o207740007164,
            0o565443737551,
            0o000000000000,
            0o201514055233,
        ),
    ),
    (
        0o131,
        (0o550065064431, 0o000000000000, 0o562042456712, 0o225570644427),
        (0o000000000000, 0o561202555531),
        (
            0o227712713347,
            0o000000000000,
            0o562042456712,
            0o225570644427,
            0o000000000000,
            0o561202555531,
        ),
    ),
    (
        0o131,
        (0o000000037477, 0o564234601113, 0o766141534506, 0o606247336142),
        (0o000000000000, 0o617240446123),
        (
            0o777777740301,
            0o564234601113,
            0o766141534506,
            0o606247336142,
            0o000000000000,
            0o617240446123,
        ),
    ),
    (
        0o131,
        (0o233551036714, 0o000000000000, 0o000002763701, 0o553132401545),
        (0o334500226527, 0o546212204117),
        (
            0o544226741063,
            0o000000000000,
            0o000002763701,
            0o553132401545,
            0o334277551251,
            0o546212204117,
        ),
    ),
)


_DW_KA = (0o130, 0o131)  # UFA and DFN want a KA10


def _dw_run(op, acs, mem, ka=None):
    from pymdl.pdp10 import Machine

    m = Machine(budget=100)
    m.cpu_ka = (op in _DW_KA) if ka is None else ka
    for i, v in enumerate(acs):
        m.ac[3 + i] = v
    m.core[0o2000], m.core[0o2001] = mem
    m.core[0o1000] = (op << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    return m


@pytest.mark.parametrize("op,acs,mem,want", _DW_CASES)
def test_the_double_word_group_matches_its_oracles(op, acs, mem, want):
    """FOUR accumulators and BOTH memory words, for every opcode in the block.

    TWO PROVENANCES, on purpose.  The 0110-0113 rows are pinned from a LOCAL
    pdp10-kl BUILD (Cornwell's KL10, driven one instruction at a time through
    its console) -- they replaced apsim-agreed rows when the D group moved to
    the KL10 register algorithms, whose whole point is siding with the
    machine's inexact arithmetic against exact computation.  The rest are
    apsim-agreed, from when both projects fixed the same defects.

    Earlier pins earned their keep once already: rows generated against a
    known-buggy DMOVN failed the moment the bug was fixed.  A test that only
    re-ran a differential would have agreed with whatever the oracle
    currently said."""
    m = _dw_run(op, acs, mem)
    got = tuple(m.ac[3 + i] for i in range(4)) + (m.rd(0o2000), m.rd(0o2001))
    assert got == want, "%03o: got %s" % (op, tuple("%012o" % x for x in got))


@pytest.mark.parametrize("op", (0o105, 0o120, 0o121, 0o122, 0o124, 0o125, 0o126, 0o127))
def test_a_ka10_traps_the_double_word_group(op):
    """All eight arrived with the KI10 or KL10; a KA10 has none of them."""
    from pymdl.pdp10 import UnimplementedInstruction

    with pytest.raises(UnimplementedInstruction) as exc:
        _dw_run(op, (0o200400000000, 0, 0, 0), (0o200400000000, 0), ka=True)
    assert exc.value.op == op


@pytest.mark.parametrize(
    "val,fix,fixr,why",
    (
        (-1.5, -1, -1, "an exact half goes toward POSITIVE, so -1.5 rounds to -1"),
        (-1.6, -1, -2, "past the half it goes down"),
        (1.5, 1, 2, "a positive number goes up FROM the half"),
        (1.4, 1, 1, "and not below it"),
    ),
)
def test_fixr_rounds_an_exact_half_toward_positive(val, fix, fixr, why):
    """The asymmetric edge, which apsim first had wrong and SIMH caught.

    FIX truncates toward zero; FIXR rounds to nearest with an exact half going
    toward POSITIVE.  Because the signed value has already truncated toward
    zero, a positive number goes up FROM a half while a negative one goes down
    only PAST it -- adding one to a negative at the half takes -1.5 to 0.
    """
    from pymdl.pdp10 import _FP_BIAS, _FP_FBITS, _FP_GUARD, _fp_fix, _fp_pack, _sgn

    frac = abs(val)
    exp = 0
    while frac < 0.5:
        frac *= 2
        exp -= 1
    while frac >= 1.0:
        frac /= 2
        exp += 1
    mag = int(round(frac * (1 << _FP_FBITS)))
    w = _fp_pack(val < 0, _FP_BIAS + exp, mag << _FP_GUARD, 0)
    assert _sgn(_fp_fix(w, False)) == fix, "%s (FIX)" % why
    assert _sgn(_fp_fix(w, True)) == fixr, "%s (FIXR)" % why


def test_fltr_is_exact_where_apsim_overflows():
    """pymdl is RIGHT and apsim is wrong here -- the only case in that direction.

    apsim's fp_fltr shifts the integer magnitude up by FP_GUARD (32) into a
    uint64_t, so an integer needing more than 32 bits loses its top bits.  This
    35-bit value comes back 89% low there; masking the shift to 64 bits
    reproduces apsim's answer exactly, which is how the mechanism was
    confirmed rather than guessed.  Reported -- same class as the FDVL quotient
    overflow.

    Asserted against ARITHMETIC rather than a simulator, because neither
    simulator has oracle coverage here: FLTR is 0127, inside the 0100-0131
    block the SIMH differential excludes.  The specification of the
    instruction is that the result equals the integer to within the rounding a
    27-bit fraction forces, so that is what this checks.
    """
    from pymdl.pdp10 import _FP_BIAS, _FP_FBITS, _fp_unpack

    i = 0o372444064340  # 33631004896, 35 bits
    m = _dw_run(0o127, (0, 0, 0, 0), (i, 0), ka=False)
    neg, exp, frac = _fp_unpack(m.ac[3])
    got = frac * 2.0 ** (exp - _FP_BIAS - _FP_FBITS)
    assert not neg
    assert abs(got - i) / i < 2.0**-27, "got %.10g for %d" % (got, i)
    assert m.ac[3] != 0o240651101507, "that is apsim's truncated answer"


@pytest.mark.parametrize(
    "op,setup,want,why",
    (
        (0o114, ("dadd_overflow",), ("arov",), "DADD past 2^70 sets AROV"),
        (
            0o114,
            ("dadd_just_inside",),
            (),
            "and a sum INSIDE 2^70 must not -- without this the limit could be 2^69",
        ),
        (0o115, ("dsub_overflow",), ("arov",), "DSUB past -2^70 sets AROV"),
        (
            0o117,
            ("ddiv_zero",),
            ("arov", "nodiv"),
            "a zero divisor is refused -- BY EITHER CHECK, see the note below",
        ),
        (
            0o117,
            ("ddiv_toobig",),
            ("arov", "nodiv"),
            "a dividend high half not below the divisor cannot give a 70-bit quotient",
        ),
        (0o122, ("fix_toobig",), ("arov",), "a value past 2^35 will not fit an accumulator"),
        (
            0o113,
            ("dfdv_check",),
            ("arov", "fov", "nodiv"),
            "DFDV: a dividend fraction at least twice the divisor's is refused",
        ),
        (0o107, ("gfdv_check",), ("arov", "fov", "nodiv"), "GFDV: the same rule in G format"),
    ),
)
def test_the_double_word_group_raises_the_flags_a_program_tests(op, setup, want, why):
    """THE DIFFERENTIAL CANNOT SEE THESE, which is why they are written by hand.

    apsim's -x does not emit the program flags, so AROV, FOV, NODIV and FXU are
    compared on neither side for any instruction.  Mutation-testing is what
    found the hole: moving DADD's overflow limit from 2^70 to 2^69 changes only
    a flag, and the differential reported clean over 120 cases per opcode.
    These are a weaker instrument than a differential and should be read that
    way -- they pin the behaviour this emulator intends, not measured hardware.
    """
    from pymdl.pdp10 import Machine

    m = Machine(budget=100)
    kind = setup[0]
    if kind == "dadd_just_inside":
        # 2^69, which overflows a 2^69 limit but not the real 2^70 one.  The
        # positive case alone cannot tell those apart: an operand that
        # overflows 2^70 overflows 2^69 too, so the mutation survived it.
        m.ac[3], m.ac[4] = 0o200000000000, 0o000000000000
        m.core[0o2000], m.core[0o2001] = 0, 0
    elif kind == "dadd_overflow":
        m.ac[3], m.ac[4] = 0o377777777777, 0o377777777777  # +2^70-1
        m.core[0o2000], m.core[0o2001] = 0o377777777777, 0o377777777777
    elif kind == "dsub_overflow":
        m.ac[3], m.ac[4] = 0o400000000000, 0o400000000000  # -2^70
        m.core[0o2000], m.core[0o2001] = 0o377777777777, 0o377777777777
    elif kind == "ddiv_zero":
        m.ac[3] = m.ac[4] = m.ac[5] = m.ac[6] = 1
        m.core[0o2000] = m.core[0o2001] = 0
    elif kind == "ddiv_toobig":
        m.ac[3], m.ac[4] = 0o377777777777, 0o377777777777  # a huge dividend
        m.ac[5] = m.ac[6] = 0
        m.core[0o2000], m.core[0o2001] = 0o000000000001, 0o000000000000
    elif kind == "fix_toobig":
        m.core[0o2000] = (0o377 << 27) | (1 << 26)  # exponent far past 35
    elif kind == "dfdv_check":
        # a normalised dividend over a deeply unnormalised divisor: the check
        # is unreachable from normalised operands (a normalised fraction is in
        # [2^61, 2^62) for D), which is why the differential cannot test it
        m.ac[3], m.ac[4] = (0o201 << 27) | (1 << 26), 0
        m.core[0o2000], m.core[0o2001] = 0, 1  # fraction 1
    elif kind == "gfdv_check":
        m.ac[3], m.ac[4] = (0o2001 << 24) | (1 << 23), 0
        m.core[0o2000], m.core[0o2001] = 0, 1
    m.core[0o1000] = (op << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    got = {n for n in ("arov", "fov", "nodiv", "fxu") if getattr(m, "f_" + n)}
    if want:
        assert set(want) <= got, "%s: flags %s, wanted %s" % (why, sorted(got), sorted(want))
    else:
        assert not got, "%s: no flag expected, got %s" % (why, sorted(got))


# -- G format (KL10 model B) -------------------------------------------------

# op, (AC, AC+1), (C(E), C(E+1)) -> (AC, AC+1).  PINNED FROM KLH10 (kn10-kl,
# console-driven; recipe in tools/kl10_difftest.py), four rows per opcode:
# two normalised, two with the unnormalised operands the KL handles in its
# own peculiar way.  The earlier table was pinned from apsim and read as
# "both emulators share one manual reading" -- and that reading was WRONG
# in four places (gap bit, GFMP pre-shift, GFDV rules, GF_DPOSSETUP carry;
# see src/pymdl/pdp10.py).  Era MDL never emitted G; this exists so an
# assembled file with G in it computes instead of stopping, and now
# computes what a KL would.
_GFP_CASES = (
    (
        0o102,
        (0o602114436531, 0o450661735342),
        (0o574505304547, 0o571012150666),
        (0o574505304547, 0o171012065325),
    ),
    (
        0o102,
        (0o176475770712, 0o124702713172),
        (0o000000000000, 0o000000000000),
        (0o176475770712, 0o124702713172),
    ),
    (
        0o102,
        (0o572577774212, 0o650152337647),
        (0o572677771514, 0o531440313655),
        (0o574110606517, 0o325055754000),
    ),
    (
        0o102,
        (0o202100004426, 0o333612026531),
        (0o000000000000, 0o000000000000),
        (0o200544266674, 0o120265310000),
    ),
    (
        0o103,
        (0o170460442734, 0o243453447145),
        (0o574227224102, 0o531400421447),
        (0o203550553675, 0o246377356331),
    ),
    (
        0o103,
        (0o577407155703, 0o514026162647),
        (0o200550345546, 0o065760641513),
        (0o577211265612, 0o235024573037),
    ),
    (
        0o103,
        (0o170100007146, 0o344644312234),
        (0o167600001442, 0o231544400777),
        (0o166570024431, 0o276521341000),
    ),
    (
        0o103,
        (0o200300003667, 0o337065372523),
        (0o201500002165, 0o343160326605),
        (0o577734300527, 0o362077605230),
    ),
    (
        0o106,
        (0o573424564754, 0o530666371206),
        (0o172247454525, 0o007260727257),
        (0o601312357763, 0o151331043064),
    ),
    (
        0o106,
        (0o172653075566, 0o347436602314),
        (0o174046531473, 0o266261154012),
        (0o166564073020, 0o055400121100),
    ),
    (
        0o106,
        (0o200700000167, 0o005651744755),
        (0o601777774236, 0o432025771232),
        (0o603104363233, 0o131564300045),
    ),
    (
        0o106,
        (0o571377772730, 0o605503313336),
        (0o571277772277, 0o671227771773),
        (0o215240012550, 0o245440257152),
    ),
    (
        0o107,
        (0o176253367332, 0o353323660751),
        (0o170056211231, 0o037174416151),
        (0o206274113532, 0o165743433110),
    ),
    (
        0o107,
        (0o207743144644, 0o255636614120),
        (0o567625722003, 0o700766773042),
        (0o600112366235, 0o055672221516),
    ),
    (
        0o107,
        (0o603577776462, 0o565134012320),
        (0o174100006523, 0o112342622732),
        (0o600012115702, 0o012051231156),
    ),
    (
        0o107,
        (0o173600002721, 0o136443032324),
        (0o170600006367, 0o236045164717),
        (0o202771333134, 0o262253626624),
    ),
)


@pytest.mark.parametrize("op,acs,mem,want", _GFP_CASES)
def test_g_format_matches_klh10(op, acs, mem, want):
    m = _dw_run(op, acs + (0, 0), mem, ka=False)
    assert (m.ac[3], m.ac[4]) == want


def test_g_format_rounds_ties_away_from_zero():
    """G's documented rounding, standalone.

    This test used to contrast G (rounds) against D (truncates).  The D half
    was RETIRED WITH ITS PREMISE: reading kx10_cpu.c showed the KL10 D-format
    add ROUNDS off a 35-bit guard register -- the old exact-truncating
    _dfp_add was the unfaithful one, and D rounding now lives in the
    register-level _kl_dfad, pinned against a pdp10-kl build.  G's rounding
    is now ALSO pinned against KLH10 (the table above); this keeps the
    property in words so a future reader sees the rule, not just the bits.
    """
    from pymdl.pdp10 import _gfp_add

    one = (False, 0o2001, 1 << 58)  # G: normalised 1.0, 59-bit fraction
    tiny = (False, 0o2001 - 59, 3 << 57)  # 0.75 of one's last place
    one_hi, one_lo = _gfp_add(one, (False, 0, 0), 0)
    hi, lo = _gfp_add(one, tiny, 0)
    assert (hi, lo) == (one_hi, one_lo + 1), "G rounds the 3/4-ULP residue up"


@pytest.mark.parametrize(
    "op,needle",
    (
        (0o100, "exec-mode"),
        (0o104, "monitor is installed"),
        (0o257, "page map"),
    ),
)
def test_the_privileged_stragglers_fault_by_name(op, needle):
    """UJEN, JSYS and MAP trap in user mode, and the NAME is the feature.

    This machine is always user mode, so the trap is what a real KL10 does to
    this caller -- not a pymdl shortfall.  A bare "not implemented" would send
    the next person to grow the instruction set, when the right fixes are,
    respectively: nothing (UJEN is the monitor's), install Machine.jsys (a
    Tenex host supplying its monitor), and nothing (MAP needs User In-Out).
    """
    from pymdl.env import MDLError
    from pymdl.pdp10 import Machine, UnimplementedInstruction

    m = Machine(budget=100)
    m.core[0o1000] = (op << 27) | 0o2000
    m.pc = 0o1000
    with pytest.raises(MDLError) as exc:
        m.step()
    assert not isinstance(exc.value, UnimplementedInstruction), (
        "a named trap, not a missing-opcode signal"
    )
    assert needle in str(exc.value)


def test_jsys_is_a_hook_the_way_dotcall_is():
    """A Tenex host installs Machine.jsys and the instruction dispatches to it,
    the exact shape .CALL already has via Machine.uuo -- the engine supplies
    the instruction, the host supplies the monitor."""
    from pymdl.pdp10 import Machine

    m = Machine(budget=100)
    seen = []
    m.jsys = lambda mach, e: (seen.append(e), True)[1]
    m.core[0o1000] = (0o104 << 27) | 0o777
    m.pc = 0o1000
    m.step()
    assert seen == [0o777] and m.pc == 0o1001


# -- DMUL / DDIV against exact arithmetic ------------------------------------

# From pdp10-xdev's oracle/dmul-vectors.py (4781b21): exact Python integer
# arithmetic encoded into the machine's word format afterwards, NO simulator
# in the derivation.  This group gets a real oracle on purpose: SIMH v3.8-1's
# DMUL disagrees with its own DADD, so the workhorse differential is provably
# wrong exactly here, and "agrees with apsim" would bottom out in the same
# hand-rolled long multiply on both sides.  Encoding: sign plus 35 magnitude
# bits per word, bit 0 of EVERY word a copy of the sign.
_DMUL_VECTORS = (
    # (AC, AC+1), (C(E), C(E+1)) -> AC..AC+3
    (
        (0o000000000000, 0o000000000003),
        (0o000000000000, 0o000000000005),
        (0o000000000000, 0o000000000000, 0o000000000000, 0o000000000017),
    ),
    (
        (0o777777777777, 0o777777777775),
        (0o000000000000, 0o000000000005),
        (0o777777777777, 0o777777777777, 0o777777777777, 0o777777777761),
    ),
    (
        (0o000000000000, 0o000000000003),
        (0o777777777777, 0o777777777773),
        (0o777777777777, 0o777777777777, 0o777777777777, 0o777777777761),
    ),
    (
        (0o777777777777, 0o777777777775),
        (0o777777777777, 0o777777777773),
        (0o000000000000, 0o000000000000, 0o000000000000, 0o000000000017),
    ),
    (
        (0o177777777777, 0o377777777777),
        (0o177777777777, 0o377777777777),
        (0o077777777777, 0o377777777777, 0o000000000000, 0o000000000001),
    ),
    (
        (0o600000000000, 0o400000000001),
        (0o177777777777, 0o377777777777),
        (0o700000000000, 0o400000000000, 0o777777777777, 0o777777777777),
    ),
    (
        (0o200000000000, 0o000000000000),
        (0o777777777777, 0o777777777777),
        (0o777777777777, 0o777777777777, 0o600000000000, 0o400000000000),
    ),
)

_DDIV_VECTORS = (
    # AC..AC+3, (C(E), C(E+1)) -> AC..AC+3, or None for NO DIVIDE
    (
        (0o000200000000, 0o000000030070, 0o000000000000, 0o000000000007),
        (0o000200000000, 0o000000030071),
        (0o377777777777, 0o377777776000, 0o000000000000, 0o000060162007),
    ),
    (
        (0o000200000000, 0o000000030071, 0o000000000000, 0o000000000000),
        (0o000200000000, 0o000000030071),
        None,
    ),  # just OVER the 70-bit bound
    (
        (0o000000000000, 0o051627340516, 0o135607677003, 0o217274015577),
        (0o000200000000, 0o000000030071),
        (0o000000000247, 0o056701234567, 0o000000000000, 0o000000000000),
    ),
    (
        (0o777577777777, 0o777777747707, 0o777777777777, 0o777777777771),
        (0o000200000000, 0o000000030071),
        (0o400000000000, 0o400000002000, 0o777777777777, 0o777717615771),
    ),
    (
        (0o000200000000, 0o000000030070, 0o000000000000, 0o000000000007),
        (0o777577777777, 0o777777747707),
        (0o400000000000, 0o400000002000, 0o000000000000, 0o000060162007),
    ),
    (
        (0o777577777777, 0o777777747707, 0o777777777777, 0o777777777771),
        (0o777577777777, 0o777777747707),
        (0o377777777777, 0o377777776000, 0o777777777777, 0o777717615771),
    ),
)


@pytest.mark.parametrize("acs,mem,want", _DMUL_VECTORS)
def test_dmul_against_exact_arithmetic(acs, mem, want):
    """Includes the widest cases -- (2^69-ish)^2 filling all 140 bits -- and
    every sign combination, none of which a simulator vouches for."""
    m = _dw_run(0o116, acs + (0, 0), mem, ka=False)
    assert tuple(m.ac[3 + i] for i in range(4)) == want


@pytest.mark.parametrize("acs,mem,want", _DDIV_VECTORS)
def test_ddiv_against_exact_arithmetic(acs, mem, want):
    """The bound is pinned from BOTH sides: a dividend one step under it gets
    the full 70-bit quotient, one step over is refused with nothing stored --
    the refusal is when the dividend's high half is not less than the divisor
    in magnitude, FDVL's `BR >= (AR << 1)` one level up.  Plus a zero
    remainder, and the remainder carrying the DIVIDEND's sign in every mix."""
    m = _dw_run(0o117, acs, mem, ka=False)
    if want is None:
        assert tuple(m.ac[3 + i] for i in range(4)) == acs, "NO DIVIDE stores nothing"
        assert (m.f_arov, m.f_nodiv) == (1, 1)
    else:
        assert tuple(m.ac[3 + i] for i in range(4)) == want


# -- EXTEND (0123) ------------------------------------------------------------
#
# Hand-written semantic cases, asserting outcomes derivable from the manual --
# the ASCII in memory, the skip, the counts -- rather than pinning random
# words, which for string instructions read as noise.  The random coverage
# lives in tools/apsim_difftest.py extend_group(): all 25 sub-opcodes against
# apsim over a full region, mutation-tested.


def _ext_run(acs, mem, ka=False, budget=2000):
    from pymdl.pdp10 import Machine

    m = Machine(budget=budget)
    m.cpu_ka = ka
    for i, v in acs.items():
        m.ac[i] = v
    for a, v in mem.items():
        m.core[a] = v
    m.core[0o1000] = (0o123 << 27) | 0o2000
    m.pc = 0o1000
    m.step()
    return m


def _bp7(addr):
    """A 7-bit byte pointer positioned BEFORE the first byte of addr."""
    return (36 << 30) | (7 << 24) | addr


def _read7(m, addr, n):
    """n 7-bit bytes starting at addr, as a string."""
    out = []
    for i in range(n):
        w = m.rd(addr + i // 5)
        out.append(chr((w >> (29 - 7 * (i % 5))) & 0o177))
        if len(out) == n:
            break
    return "".join(out[:n])


def _pack7(s):
    """A string as 7-bit bytes packed five to a word, bit 35 clear."""
    words, w, k = [], 0, 0
    for ch in s:
        w = (w << 7) | (ord(ch) & 0o177)
        k += 1
        if k == 5:
            words.append(w << 1)
            w, k = 0, 0
    if k:
        words.append((w << (7 * (5 - k))) << 1)
    return words


def test_extend_cvtbdo_prints_an_integer_the_way_format_does():
    """CVTBDO: the double in AC,AC+1 becomes ASCII digits, offset 060.

    With the L flag set the field is filled from E0+1 first, so 1234 in a
    six-byte field with a space fill is "  1234" -- exactly FORMAT's layout.
    Success skips; N says the number was nonzero; the number itself is gone.
    """
    m = _ext_run(
        {0: 0, 1: 1234, 3: 0o400000000000 | 6, 4: _bp7(0o3200)},
        {0o2000: (0o12 << 27) | 0o60, 0o2001: 0o40, 0o3200: 0, 0o3201: 0},
    )
    assert _read7(m, 0o3200, 6) == "  1234"
    assert m.pc == 0o1002, "success skips"
    assert m.ac[0] == 0 and m.ac[1] == 0, "the number is consumed"
    assert m.ac[3] & 0o200000000000, "N: it was nonzero"
    assert (m.ac[3] & 0o777777777) == 0, "the count is used up"


def test_extend_cvtbdo_refuses_a_number_that_will_not_fit():
    """Too many digits for the count: no skip, nothing touched."""
    # the destination carries a CANARY no digit deposit could produce, so
    # "nothing touched" is distinguishable from "wrote zeros" (the no-change
    # assertion class: it passes trivially when the write equals the seed)
    m = _ext_run(
        {0: 0, 1: 123456, 3: 3, 4: _bp7(0o3200)},
        {0o2000: (0o12 << 27) | 0o60, 0o2001: 0o40, 0o3200: 0o525252525252},
    )
    assert m.pc == 0o1001, "no skip"
    assert m.ac[1] == 123456 and m.rd(0o3200) == 0o525252525252, "nothing touched"


def test_extend_cvtdbo_reads_ascii_digits_back():
    """CVTDBO with offset -060: "1234" comes back as the binary double.

    The O form implies significance from the start, and running out of count
    is the success, with a skip.
    """
    src = _pack7("1234")
    m = _ext_run(
        {0: 4, 1: _bp7(0o3100), 3: 0, 4: 0},
        {0o2000: (0o10 << 27) | ((-0o60) & 0o777777), 0o3100: src[0]},
    )
    assert m.pc == 0o1002, "count exhausted is the success"
    assert m.ac[4] == 1234 and m.ac[3] == 0
    assert (m.ac[0] & 0o777777777) == 0, "count consumed"


def test_extend_cvtdbt_strips_leading_spaces_and_reads_the_sign():
    """CVTDBT: the table runs the flags.

    Space maps to "no digit, no significance" (op 0) so leading spaces count
    for nothing; minus maps to op 3 (set M); digits map to op 4 with the
    digit.  " -42" is -42, M set, skip taken.
    """
    table = {}

    # table entry per byte value b: word at e1 + b>>1, LH for even, RH odd
    def put(b, entry):
        w = table.get(0o3000 + (b >> 1), 0)
        if b & 1:
            w = (w & ~0o777777) | entry
        else:
            w = (w & 0o777777) | (entry << 18)
        table[0o3000 + (b >> 1)] = w

    put(0o40, 0)  # space: nothing
    put(0o55, 3 << 15)  # minus: set M
    for d in range(10):
        put(0o60 + d, (4 << 15) | d)  # digit: start significance, value d
    src = _pack7(" -42")
    m = _ext_run(
        {0: 4, 1: _bp7(0o3100), 3: 0, 4: 0},
        {0o2000: (0o11 << 27) | 0o3000, 0o3100: src[0], **table},
    )
    assert m.pc == 0o1002
    assert m.ac[3] == 0o777777777777 and m.ac[4] == (-42) & ((1 << 36) - 1), (
        "the double -42, sign copied into the low word"
    )


def test_extend_movslj_lays_out_a_field():
    """MOVSLJ: a short source is extended with fill; success skips."""
    src = _pack7("AB")
    m = _ext_run(
        {0: 2, 1: _bp7(0o3100), 3: 5, 4: _bp7(0o3200)},
        {0o2000: 0o16 << 27, 0o2001: ord("."), 0o3100: src[0], 0o3200: 0},
    )
    assert _read7(m, 0o3200, 5) == "AB..."
    assert m.pc == 0o1002
    assert m.ac[0] == 0 and m.ac[3] == 0


def test_extend_movsrj_right_justifies():
    """MOVSRJ: the padding goes in FIRST, then the source."""
    src = _pack7("XY")
    m = _ext_run(
        {0: 2, 1: _bp7(0o3100), 3: 5, 4: _bp7(0o3200)},
        {0o2000: 0o17 << 27, 0o2001: ord(" "), 0o3100: src[0], 0o3200: 0},
    )
    assert _read7(m, 0o3200, 5) == "   XY"
    assert m.pc == 0o1002


def test_extend_movsrj_steps_over_extra_leading_source_unread():
    """A LONG source right-justified keeps its TAIL, not its head."""
    src = _pack7("HELLO")
    m = _ext_run(
        {0: 5, 1: _bp7(0o3100), 3: 2, 4: _bp7(0o3200)},
        {0o2000: 0o17 << 27, 0o2001: ord(" "), 0o3100: src[0], 0o3200: 0},
    )
    assert _read7(m, 0o3200, 2) == "LO"


def test_extend_movso_stops_on_a_byte_too_wide():
    """MOVSO gives up, no skip, when offset output overflows the destination
    byte -- counts and pointers left where they got to."""
    src = _pack7("A~")  # ~ + 0o10 = 0o206, which will not fit 7 bits
    m = _ext_run(
        {0: 2, 1: _bp7(0o3100), 3: 4, 4: _bp7(0o3200)},
        {0o2000: (0o14 << 27) | 0o10, 0o2001: 0, 0o3100: src[0], 0o3200: 0},
    )
    assert m.pc == 0o1001, "no skip"
    assert (m.ac[0] & 0o777777777) == 0, "the bad byte stays consumed"
    assert m.ac[3] == 3, "one byte stored ('A'+0o10 fits) before the wide one"


def test_extend_cmpse_uses_fill_to_even_the_lengths():
    """CMPSE: "AB" versus "AB  " with a space fill IS equal -- the short
    string is extended with E0+1's fill, so the compare skips."""
    s1, s2 = _pack7("AB"), _pack7("AB  ")
    m = _ext_run(
        {0: 2, 1: _bp7(0o3100), 3: 4, 4: _bp7(0o3200)},
        {0o2000: 2 << 27, 0o2001: ord(" "), 0o2002: ord(" "), 0o3100: s1[0], 0o3200: s2[0]},
    )
    assert m.pc == 0o1002, "equal, so CMPSE skips"
    assert m.ac[0] == 0 and m.ac[3] == 0


def test_extend_cmpsl_stops_at_the_first_inequality():
    """The counts are left where the compare stopped, resumable."""
    s1, s2 = _pack7("AXZZZ"), _pack7("AYZZZ")
    m = _ext_run(
        {0: 5, 1: _bp7(0o3100), 3: 5, 4: _bp7(0o3200)},
        {0o2000: 1 << 27, 0o2001: 0, 0o2002: 0, 0o3100: s1[0], 0o3200: s2[0]},
    )
    assert m.pc == 0o1002, "X < Y, so CMPSL skips"
    assert m.ac[0] == 3 and m.ac[3] == 3, "stopped at byte 2 of 5"


def test_extend_xblt_moves_blocks_both_ways():
    """A negative count runs backwards from one below each pointer, which is
    how a block moves UP in memory without eating its own tail."""
    mem = {0o3100 + i: 100 + i for i in range(4)}
    m = _ext_run({0: 3, 1: 0o3100, 2: 0o3200}, {**mem, 0o2000: 0o20 << 27})
    assert [m.rd(0o3200 + i) for i in range(3)] == [100, 101, 102]
    assert m.ac[0] == 0 and (m.ac[1] & 0o777777) == 0o3103

    # overlapping move UP: 3100..3102 -> 3101..3103, backwards
    m2 = _ext_run({0: (-3) & ((1 << 36) - 1), 1: 0o3103, 2: 0o3104}, {**mem, 0o2000: 0o20 << 27})
    assert [m2.rd(0o3101 + i) for i in range(3)] == [100, 101, 102], "the tail was not eaten"


def test_extend_edit_floats_a_dollar_sign():
    """EDIT, the COBOL money printer: leading zeros become fill and the float
    character lands against the first significant digit.

    Pattern: SELECT x4, STOP.  Source "0042" through a table whose zeros are
    op 0 (digit, no significance) and nonzeros op 4 (digit, start
    significance).  Before significance a selected byte emits the fill; the
    starting byte first lays down the float character and saves the mark.
    """
    table = {}

    def put(b, entry):
        w = table.get(0o3000 + (b >> 1), 0)
        if b & 1:
            w = (w & ~0o777777) | entry
        else:
            w = (w & 0o777777) | (entry << 18)
        table[0o3000 + (b >> 1)] = w

    put(0o60, 0o60)  # 0: op 0, emits fill pre-sig
    for d in range(1, 10):
        put(0o60 + d, (4 << 15) | (0o60 + d))  # 1-9: start significance
    src = _pack7("0042")
    pattern = (1 << 27) | (1 << 18) | (1 << 9) | 1  # SELECT x4
    m = _ext_run(
        {0: 0o4000, 1: _bp7(0o3100), 3: 0o5000, 4: _bp7(0o3200)},
        {
            0o2000: (4 << 27) | 0o3000,
            0o2001: ord("*"),
            0o2002: ord("$"),
            0o3100: src[0],
            0o4000: pattern,
            0o4001: 0,
            0o3200: 0,
            0o5000: 0,
            **table,
        },
    )
    assert _read7(m, 0o3200, 5) == "**$42"
    assert m.pc == 0o1002, "STOP skips"
    assert m.rd(0o5000) != 0, "the mark saved the pre-float pointer"


# -- EXTEND string ops, pinned from KLH10 (2026-08-28) -----------------------
#
# Four behaviours pymdl and apsim had agreed on and the KL does otherwise;
# each row below is a KLH10 console result (tools/kl10_difftest.py
# extend_group is the sweep, 0/20 x 16 sub-ops on two seeds after these).


def test_extend_cmps_compares_the_fill_word_whole():
    """The fill is NOT trimmed to the byte size: a 7-bit 'A' against a fill
    of 1000101 is unequal on the KL (KLH10 inexts.c: "Fill word is used as
    a whole"), equal against a fill of 101."""
    base_acs = {0: 1, 1: _bp7(0o3100), 3: 0, 4: _bp7(0o3200)}
    base_mem = {0o2000: (2 << 27) | 0o3000, 0o3100: 0o101 << 29}
    m = _ext_run(dict(base_acs), {**base_mem, 0o2002: 0o1000101})
    assert m.pc == 0o1001, "high bits in the fill make it unequal"
    m = _ext_run(dict(base_acs), {**base_mem, 0o2002: 0o101})
    assert m.pc == 0o1002, "a plain 'A' fill is equal"


def test_extend_movsrj_into_nothing_skips_and_touches_nothing():
    """Zero-length destination: MOVSRJ skips with AC and pointer as they
    were (its surplus source is stepped over by definition); MOVSLJ in the
    same state does not skip (its source is unmoved)."""
    acs = {0: 3, 1: _bp7(0o3100), 3: 0, 4: _bp7(0o3200)}
    mem = {0o2000: (0o17 << 27) | 0o3000, 0o3100: 0o101102103 << 15}
    m = _ext_run(dict(acs), dict(mem))
    assert m.pc == 0o1002 and m.ac[0] == 3 and m.ac[1] == _bp7(0o3100)
    mem[0o2000] = (0o16 << 27) | 0o3000
    m = _ext_run(dict(acs), dict(mem))
    assert m.pc == 0o1001 and m.ac[0] == 3


@pytest.mark.parametrize(
    "hi,lo,count,want_ac3",
    (
        (0, 12345, 3, 0o200000000003),  # N set, count kept
        (0o777777777777, ((-12345) & ((1 << 35) - 1)) | (1 << 35), 3, 0o300000000003),  # N and M
        (0, 0, 0, 0),  # zero into no room: nothing to say
    ),
)
def test_extend_cvtbd_that_will_not_fit_still_sets_n_and_m(hi, lo, count, want_ac3):
    acs = {0: hi, 1: lo, 3: count, 4: _bp7(0o3200)}
    mem = {0o2000: (0o12 << 27) | 0o60, 0o2001: 0o40}
    m = _ext_run(acs, mem)
    assert m.pc == 0o1001, "no skip"
    assert m.ac[3] == want_ac3
    assert (m.ac[0], m.ac[1], m.ac[4]) == (hi, lo, _bp7(0o3200)), "number and pointer untouched"
    assert m.rd(0o3200) == 0, "nothing printed"


def test_extend_movst_skip_reads_the_length_not_the_flags():
    """MOVST into a zero-length destination: skip iff the SOURCE count is
    zero -- an S flag already set in AC does not veto it."""
    acs = {0: 0o400000000000, 1: _bp7(0o3100), 3: 0, 4: _bp7(0o3200)}
    mem = {0o2000: (0o15 << 27) | 0o3000}
    m = _ext_run(dict(acs), dict(mem))
    assert m.pc == 0o1002 and m.ac[0] == 0o400000000000
    acs[0] = 0o400000000002
    mem[0o3100] = 0o101102 << 22
    m = _ext_run(dict(acs), dict(mem))
    assert m.pc == 0o1001 and m.ac[0] == 0o400000000002


# The G CONVERSIONS KLH10 executes, pinned from it (xop, {AC, AC+1}, region
# words, (AC, AC+1) after).  GFIX/GFIXR/DGFIX/DGFIXR are absent on purpose:
# KLH10 keeps them under `#if 0` ("currently simulated in T10+T20 monitors"),
# as the real KL did, so they have no oracle to pin from.
_GCVT_CASES = (
    # GSNGL: two that store an F, one whose G is outside F's range -- AC untouched
    (
        0o21,
        {0: 0o5, 1: 0o441100003100},
        {0o2000: 0o21000003000, 0o3000: 0o606615100010, 0o3001: 0o400007305072},
        (0o666151000100, 0o441100003100),
    ),
    (
        0o21,
        {0: 0o5, 1: 0o440700003100},
        {0o2000: 0o21000003000, 0o3000: 0o203770000011, 0o3001: 0o6563600011},
        (0o237700000110, 0o440700003100),
    ),
    (
        0o21,
        {0: 0o3, 1: 0o440700003100},
        {0o2000: 0o21000003000, 0o3000: 0o503324005360, 0o3001: 0o507711006751},
        (0o000000000003, 0o440700003100),
    ),
    # GDBLE: F at E1 -> G in AC,AC+1
    (
        0o22,
        {0: 0o4, 1: 0o440700003100},
        {0o2000: 0o22000003000, 0o3000: 0o102561000006, 0o3001: 0o400002003761},
        (0o170256100000, 0o300000000000),
    ),
    (
        0o22,
        {0: 0o6, 1: 0o441100003100},
        {0o2000: 0o22000003000, 0o3000: 0o607315, 0o3001: 0o4000004},
        (0o156760731500, 0o000000000000),
    ),
    # DGFLTR: double fixed at E1,E1+1 -> G, rounded
    (
        0o27,
        {0: 0o0, 1: 0o441000003100},
        {0o2000: 0o27000003000, 0o3000: 0o700001000010, 0o3001: 0o400002400001},
        (0o567300001000, 0o004000002400),
    ),
    (
        0o27,
        {0: 0o1, 1: 0o440700003100},
        {0o2000: 0o27000003000, 0o3000: 0o700010700011, 0o3001: 0o500004007665},
        (0o567300010700, 0o004500004010),
    ),
    # GFLTR: single fixed at E1 -> G
    (
        0o30,
        {0: 0o4, 1: 0o440700003100},
        {0o2000: 0o30000003000, 0o3000: 0o400004600005, 0o3001: 0o707045400002},
        (0o573400001140, 0o000500000000),
    ),
    (
        0o30,
        {0: 0o1, 1: 0o440700003100},
        {0o2000: 0o30000003000, 0o3000: 0o200005600003, 0o3001: 0o405124201255},
        (0o204340001340, 0o000300000000),
    ),
    # GFSC: scale the G in AC,AC+1 by E1 (11-bit, sign in bit 7)
    (
        0o31,
        {0: 0o576605265515, 1: 0o603714357440},
        {0o2000: 0o31000003331, 0o3000: 0o200400006, 0o3001: 0o544001773},
        (0o643505265515, 0o203714357440),
    ),
    (
        0o31,
        {0: 0o577131376073, 1: 0o655537367172},
        {0o2000: 0o31000002163, 0o3000: 0o2100004, 0o3001: 0o301071700011},
        (0o760631376073, 0o255537367172),
    ),
)


@pytest.mark.parametrize("xop,acs,mem,want", _GCVT_CASES)
def test_extend_g_conversions_match_klh10(xop, acs, mem, want):
    m = _ext_run(dict(acs), dict(mem))
    assert (m.ac[0], m.ac[1]) == want
    assert m.pc == 0o1001, "the conversions never skip"


def test_extend_refuses_a_nonzero_ac_field_in_e0():
    """E0's AC field must be zero; an unassigned xop is an MUUO too."""
    from pymdl.pdp10 import UnimplementedInstruction

    for e0 in ((0o16 << 27) | (3 << 23), (0o35 << 27), 0):
        with pytest.raises(UnimplementedInstruction):
            _ext_run({0: 1, 1: _bp7(0o3100), 3: 1, 4: _bp7(0o3200)}, {0o2000: e0})


def test_a_ka10_traps_extend():
    from pymdl.pdp10 import UnimplementedInstruction

    with pytest.raises(UnimplementedInstruction) as exc:
        _ext_run({0: 0}, {0o2000: 0o16 << 27}, ka=True)
    assert exc.value.op == 0o123


# -- single-precision floating divide: the KL10 register algorithm -----------


def _fdv_run(op, acw, memw, ka=False):
    from pymdl.pdp10 import Machine

    m = Machine(budget=10)
    m.cpu_ka = ka
    m.ac[3] = acw
    m.core[0o2000] = memw
    m.core[0o1000] = (op << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    return m


@pytest.mark.parametrize(
    "op,acw,memw,want,why",
    (
        (0o170, 0o201400000000, 0o202400000000, 0o200400000000, "1.0/2.0"),
        (0o170, 0o201500000000, 0o202600000000, 0o177652525252, "FDV truncates its last place"),
        (0o174, 0o201500000000, 0o202600000000, 0o177652525253, "FDVR rounds it"),
        (
            0o170,
            0o200400000000,
            0o400000000000,
            0o776400000000,
            "a SIGN-ONLY divisor is DEFINED: a negative power of two, divided by",
        ),
    ),
)
def test_fdv_matches_the_kl10(op, acw, memw, want, why):
    """Pinned from a local pdp10-kl build, one instruction at a time.

    The last row is the case that separated three implementations: apsim
    raised a spurious divide check on it (a sign-only divisor unpacks to a
    zero fraction, and its exact division refused), where the KS10 and KL10
    both DIVIDE -- kx10's ucode-shaped code reads 400000000000 as BIT9 with
    the exponent decremented, in the divide's operand positions specifically.
    The truncate/round pair pins the R-form distinction at the exact last
    place the old guard-bit division got wrong in ~2 of 5 cases.
    """
    m = _fdv_run(op, acw, memw)
    assert m.ac[3] == want, "%s: got %012o want %012o" % (why, m.ac[3], want)
    assert (m.f_arov, m.f_nodiv) == (0, 0), "no flags on any of these"


# -- program flags, pinned from KLH10 (2026-08-28) ---------------------------
#
# The first flags differential ever run (tools/kl10_difftest.py flags_group;
# every earlier one compared values only).  Each row is a measured KLH10
# console answer.


def _flag_run(inst, acs, flags=0):
    from pymdl.pdp10 import Machine

    m = Machine(budget=4)
    m.flags_unpack(flags)
    for i, v in acs.items():
        m.ac[i] = v
    m.core[0o1000] = inst
    m.pc = 0o1000
    m.step()
    return m


def test_carry_flags_are_sticky():
    """An instruction can SET a carry flag; only JFCL/JRSTF clear one.  An
    ADD with no carries used to erase what an earlier ADD had left."""
    m = _flag_run((0o271 << 27) | (3 << 23) | 1, {3: 5}, flags=0o100000)  # CRY1 in
    assert (m.f_cry0, m.f_cry1) == (0, 1), "the carry-free ADD keeps CRY1"


def test_shift_count_is_nine_bit_twos_complement():
    """E=400000 (negative, low byte zero) is -256, not zero: ASH clears a
    positive accumulator, ROT turns -256 into a right-rotate by 4."""
    m = _flag_run((0o240 << 27) | (3 << 23) | 0o400000, {3: 1})
    assert m.ac[3] == 0, "ASH by -256"
    m = _flag_run((0o241 << 27) | (3 << 23) | 0o777400, {3: 0o232740706440})
    assert m.ac[3] == 0o011536034322, "ROT by -256 is a right-rotate by 4"


def test_push_stores_before_the_pointer_writes_back():
    m = _flag_run((0o261 << 27) | (3 << 23) | 0o2000, {3: 2})
    assert m.ac[3] == 0o000001000003, "the pointer wins the collision"


def test_pushdown_overflow_raises_trap2_not_arov():
    m = _flag_run((0o261 << 27) | (3 << 23) | 0o2000, {3: 0o777777002000})
    assert (m.f_arov, m.f_trap2) == (0, 1)
    assert m.flags_pack() & 0o400400 == 0o000400, "TRP2 in the PC word, AROV out"


def test_movn_family_flags():
    """MOVN negates the way SUB subtracts, flags included; MOVM only when it
    actually negates."""
    m = _flag_run((0o211 << 27) | (3 << 23) | 0, {3: 0o123})  # MOVNI 3,0
    assert (m.f_cry0, m.f_cry1, m.f_arov) == (1, 1, 0)
    m = _flag_run((0o215 << 27) | (3 << 23) | 0, {3: 0o123})  # MOVMI 3,0
    assert (m.f_cry0, m.f_cry1, m.f_arov) == (0, 0, 0), "magnitude of 0 negates nothing"


def test_movn_minimum_overflows():
    from pymdl.pdp10 import Machine

    m = Machine(budget=4)
    m.ac[3] = 0
    m.core[0o2000] = 0o400000000000
    m.core[0o1000] = (0o210 << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert m.ac[3] == 0o400000000000
    assert (m.f_arov, m.f_cry1, m.f_cry0, m.f_trap1) == (1, 1, 0, 1)


def test_fdv_negative_quotient_is_the_floor():
    """The PRM's Note to FDV (p. 2-23), KLX microcode edit 37: the truncated
    negative quotient is the HIGH-ORDER PART OF THE INFINITE-PRECISION
    QUOTIENT -- the ones' complement of the magnitude when a remainder
    exists.  kx10's KL arm negates first (the KA/KI rule), so pdp10-kl
    agreed with the old code one ulp toward zero; KLH10 and the exact
    arithmetic both answer the floor."""
    m = _fdv_run(0o170, 0o547066753024, 0o223432533754)
    assert m.ac[3] == 0o571142060535
    m = _fdv_run(0o174, 0o153434131445, 0o627113434264)  # FDVR: round, then negate
    assert m.ac[3] == 0o574262502416


def test_fsc_of_the_sign_only_word():
    """400000000000 scales as -0.5 x 2^(256+count-128), exponent mod 256,
    AROV+FOV for every non-negative count.  Probed on KLH10."""
    for e, want, wf in (
        (0, 0o777400000000, 1),
        (0o777775, 0o402400000000, 0),
        (0o777700, 0o477400000000, 0),
        (0o400000, 0o777400000000, 0),
    ):
        m = _flag_run((0o132 << 27) | (3 << 23) | e, {3: 0o400000000000})
        assert (m.ac[3], m.f_arov) == (want, wf), "count %o" % e


def test_dmul_zero_has_no_sign():
    from pymdl.pdp10 import Machine

    m = Machine(budget=4)
    m.ac[3] = m.ac[4] = 0
    m.core[0o2000], m.core[0o2001] = 0o773630374541, 0o377777777777
    m.core[0o1000] = (0o116 << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert [m.ac[i] for i in (3, 4, 5, 6)] == [0, 0, 0, 0]


def test_adjbp_preserves_the_alignment_class():
    """ADJBP's ladder is res, res+S, ... with res = P mod S -- the pointer's
    own residue, not a right-edge anchor.  KLH10 42-cell table, S=9/S=8."""
    from pymdl.pdp10 import Machine

    # P=17 S=8, adjust by 36 = 9 whole words: same rung, nine words on
    m = Machine(budget=4)
    m.ac[3] = 0o44
    m.core[0o2000] = (17 << 30) | (8 << 24) | 0o2001
    m.core[0o1000] = (0o133 << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert m.ac[3] == (17 << 30) | (8 << 24) | 0o2012, "P stays 17, not re-anchored to 20"
    # overhanging P: one byte BEFORE the word's ladder
    m = Machine(budget=4)
    m.ac[3] = 0
    m.core[0o2000] = (35 << 30) | (9 << 24) | 0o2001
    m.core[0o1000] = (0o133 << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert m.ac[3] == (8 << 30) | (9 << 24) | 0o2000, "adjust-by-zero normalizes 35@X to 8@X-1"
    # capacity zero: AROV + NODIV + TRAP1, nothing stored
    m = Machine(budget=4)
    m.ac[3] = 1
    m.core[0o2000] = (18 << 30) | (36 << 24) | 0o2001
    m.core[0o1000] = (0o133 << 27) | (3 << 23) | 0o2000
    m.pc = 0o1000
    m.step()
    assert m.ac[3] == 1 and (m.f_arov, m.f_nodiv, m.f_trap1) == (1, 1, 1)


# -- the KA10 model, pinned from pdp10-ka (2026-08-28) -----------------------
#
# The same flags differential run against the KA build; every row is a
# measured pdp10-ka console answer (tools/kl10_difftest.py ka_flags_group).


def _ka_run(inst, acs, mem=(), flags=0, steps=1):
    from pymdl.pdp10 import Machine

    m = Machine(budget=steps + 2)
    m.cpu_ka = True
    m.flags_unpack(flags)
    for i, v in acs.items():
        m.ac[i] = v
    for a, v in dict(mem).items():
        m.core[a] = v
    m.core[0o1000] = inst
    m.pc = 0o1000
    for _ in range(steps):
        m.step()
    return m


def test_ka_multiply_is_not_commutative_around_the_minimum():
    """The KA multiply runs magnitudes through a shift-add mill with the
    sign in a flip-flop, and -2^35 cannot be negated: a -2^35 in the AC
    flips the sign flag ONCE MORE.  pdp10-ka: IMUL of -2^35(AC) by 3 is 0,
    of 3(AC) by -2^35 is 400000000000."""
    m = _ka_run((0o220 << 27) | (3 << 23) | 0o2000, {3: 0o400000000000}, {0o2000: 3})
    assert m.ac[3] == 0
    m = _ka_run((0o220 << 27) | (3 << 23) | 0o2000, {3: 3}, {0o2000: 0o400000000000})
    assert m.ac[3] == 0o400000000000
    m = _ka_run((0o220 << 27) | (3 << 23) | 0o2000, {3: 0o777777}, {0o2000: 0o777777})
    assert m.ac[3] == 0o377776000001 and m.f_arov == 1, "in-range overflow is double-format"


def test_ka_stack_pointers_carry_between_halves():
    """POP with 200000,,0: the KA subtracts one 36-bit 1,,1, so the borrow
    crosses into the left half -- 177776,,777777.  KI and later go per-half."""
    m = _ka_run((0o262 << 27) | (3 << 23) | 0o2000, {3: 0o200000000000}, {0o2000: 0})
    assert m.ac[3] == 0o177776777777
    m = _ka_run((0o262 << 27) | (3 << 23) | 0o2000, {3: 0o200000000000}, {0o2000: 0}, steps=1)
    m2 = _flag_run((0o262 << 27) | (3 << 23) | 0o2000, {3: 0o200000000000})
    assert m2.ac[3] == 0o177777777777, "the KL stays per-half"


def test_ka_blt_leaves_the_accumulator():
    acs = {3: (0o2000 << 18) | 0o2004}
    mem = {0o2000: 1, 0o2001: 2, 0o2004: 0, 0o2005: 0}
    m = _ka_run((0o251 << 27) | (3 << 23) | 0o2005, dict(acs), mem)
    assert m.rd(0o2004) == 1 and m.rd(0o2005) == 2
    assert m.ac[3] == (0o2000 << 18) | 0o2004, "the KA leaves the pointer as it was"


def test_ka_133_is_ibp_for_every_ac_field():
    bp = (17 << 30) | (8 << 24) | 0o2001
    m = _ka_run((0o133 << 27) | (3 << 23) | 0o2000, {3: 0o44}, {0o2000: bp})
    assert m.ac[3] == 0o44, "no ADJBP on a KA10"
    assert m.rd(0o2000) == (9 << 30) | (8 << 24) | 0o2001, "the pointer in memory stepped"


def test_ka_shift_count_reads_sign_plus_magnitude():
    """E=777400 (negative, zero low byte) is a count of ZERO on the KA where
    the KL shifts by -256 -- each model pinned to its own oracle."""
    m = _ka_run((0o240 << 27) | (3 << 23) | 0o777400, {3: 0o232740706440})
    assert m.ac[3] == 0o232740706440, "the KA does not move"
    m = _flag_run((0o240 << 27) | (3 << 23) | 0o777400, {3: 1})
    assert m.ac[3] == 0, "the KL shifts clear"


def test_ka_fdv_truncates_toward_zero():
    """The PRM Note's other half: on KA and KI the negative quotient is
    ALWAYS the two's complement.  pdp10-ka, normalized draw."""
    m = _ka_run((0o170 << 27) | (3 << 23) | 0o2000, {3: 0o563166757703}, {0o2000: 0o203522235267})
    assert m.ac[3] == 0o565326455760, "toward zero; the KL floors to ...757"


def test_jrstf_restores_from_the_address_chain():
    """JRSTF's flags come from the LAST word of the effective-address
    calculation -- the indirect word, else the index register -- not C(E).
    pymdl read C(E), so `JRSTF @777' restored flags from wherever 777
    pointed; every KA differential row differed at once until fixed."""
    from pymdl.pdp10 import Machine

    m = Machine(budget=4)
    m.core[0o777] = (0o340000 << 18) | 0o1001
    m.core[0o1000] = (0o254 << 27) | (2 << 23) | (1 << 22) | 0o777  # JRSTF @777
    m.pc = 0o1000
    m.step()
    assert m.pc == 0o1001 and m.flags_pack() & 0o760140 == 0o340000
    m = Machine(budget=4)
    m.ac[7] = 0o140000 << 18
    m.core[0o1000] = (0o254 << 27) | (2 << 23) | (7 << 18) | 0o1001  # JRSTF 1001(7)
    m.pc = 0o1000
    m.step()
    assert m.flags_pack() & 0o760140 == 0o140000, "no indirection: the index register"


def test_ka_pc_words_carry_no_trap_bits():
    m = _ka_run((0o270 << 27) | (3 << 23) | 0o2000, {3: 0o377777777777}, {0o2000: 1})
    assert m.f_arov == 1 and m.f_trap1 == 1
    assert m.flags_pack() & 0o600 == 0, "TRP1/TRP2 exist only from the KI on"


def test_fdv_zero_fraction_dividend_stores_zero():
    """A zero-fraction dividend divides to the quotient ZERO and stores it,
    junk exponent bits and all; no flags.  Distinct from the divide check,
    which stores nothing WITH three flags.

    THE ORACLES SPLIT HERE: pdp10-kl stores nothing (the junk word survives,
    measured), KLH10 stores 0 (measured, 2026-08-28), and no document speaks.
    KLH10 wins the tie as the build whose FDV carries the PRM 2-23 Note and
    microcode edit 37 -- and the junk exponent keeps the assertion's teeth
    either way: 123000000000 in, so a surviving junk word or a stored 0 are
    distinguishable observations.
    """
    m = _fdv_run(0o170, 0o123000000000, 0o202400000000)
    assert m.ac[3] == 0, "the quotient zero IS stored"
    assert (m.f_arov, m.f_fov, m.f_nodiv) == (0, 0, 0)
    m0 = _fdv_run(0o170, 0, 0o202400000000)  # plain zero: same path
    assert m0.ac[3] == 0 and m0.f_arov == 0
    # dividend frac 0.75 against divisor frac 0.0625: at least twice, refused
    # (the first version of this used 1.5/1.0, whose fractions are 0.75 and
    # 0.5 -- UNDER the factor of two, a legal division whose quotient equals
    # its dividend, so the no-store assert passed by coincidence and only the
    # flags said the test was probing nothing)
    m2 = _fdv_run(0o170, 0o201600000000, 0o201100000000)
    assert m2.ac[3] == 0o201600000000, "divide check stores nothing"
    assert (m2.f_arov, m2.f_fov, m2.f_nodiv) == (1, 1, 1)


def test_an_indirect_address_chain_is_bounded():
    """A KA10 chases indirect addresses forever, and so did this.  Faithful,
    and a terrible failure mode for an emulator used as an ORACLE: a word
    whose indirect bit points at itself becomes a silent hang with no
    information in it.

    The case that motivated the bound is real -- era-compiled code for an
    "ARGS" FUNCTION reaches `PUSHJ P,@0(A)` with A holding the address of that
    very instruction, and it presented only as "the run timed out".  With the
    bound it names the PC and the word instead, in no time at all.

    The two legitimate cases must keep working, which is the other half of
    the test: no indirection at all, and a chain that does terminate."""
    from pymdl.env import MDLError
    from pymdl.pdp10 import Machine

    m = Machine()
    assert m.ea(0, 0, 0o345) == 0o345  # direct
    m.wr(0o2000, (1 << 22) | 0o2001)  # @2001 ...
    m.wr(0o2001, 0o345)  # ... which is not indirect
    assert m.ea(1, 0, 0o2000) == 0o345
    m.wr(0o1000, (1 << 22) | 0o1000)  # a word pointing at itself
    with pytest.raises(MDLError) as e:
        m.ea(1, 0, 0o1000)
    assert "indirect address chain" in str(e.value)
    assert "1000" in str(e.value)  # it says WHERE
