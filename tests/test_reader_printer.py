"""Phase 1 — reader/printer round-trip and parsing tests."""
import pytest

from pymdl import read, read_all, unparse, princ, types as T


# ---------------------------------------------------------------------------
# Round-trip: unparse(read(s)) == canonical form
# ---------------------------------------------------------------------------
ROUNDTRIP = [
    # scalars
    "5", "-17", "0", "1.5", "1000000",
    '"hello"', r'"a \"quote\" inside"', '""',
    # atoms incl. punctuation-named SUBRs and predicates
    "FOO", "==?", "G=?", "1?", "+", "-", "*", "/", "RESTORE-GAME", "$DNAME",
    # structures
    "<+ 1 2>", "(A B C)", "[1 2 3]", "<>", "()", "[]",
    "<FOO <BAR 1> (X Y) [Q]>",
    # reader-macro shorthand
    ".X", ",WINNER", "'FOO", ".PRSO", ",ROOMS",
    "<SET X .Y>", "<COND (.A <TELL \"hi\">)>",
    # uvector / segment
    "![1 2 3!]", "![!]",
    # typed read
    "#DECL (X FIX)", "#ROOM [A B]", "#OBJECT [1 2]",
    # nested / realistic
    "<DEFINE F (X) <+ .X 1>>",
    "<MAPF <> <FUNCTION (X) .X> .L>",
]


@pytest.mark.parametrize("src", ROUNDTRIP)
def test_roundtrip(src):
    obj = read(src)
    printed = unparse(obj)
    # printed form must itself read back to an equal object (stable round-trip)
    assert read(printed) == obj
    # and re-printing is a fixed point
    assert unparse(read(printed)) == printed


# ---------------------------------------------------------------------------
# Specific parse results
# ---------------------------------------------------------------------------
def test_fix():
    assert read("42") == T.Fix(42)
    assert read("-7") == T.Fix(-7)

def test_octal():
    assert read("*377*") == T.Fix(0o377)

def test_float():
    assert isinstance(read("1.5"), T.Float)
    assert read("1.5").value == 1.5
    assert isinstance(read("3.0E2"), T.Float)

def test_string_escapes():
    assert read(r'"a\"b"') == T.String('a"b')
    assert read(r'"back\\slash"') == T.String("back\\slash")

def test_atom_trailer():
    a = read("KITCHEN-WINDOW!-FLAG")
    assert isinstance(a, T.Atom)
    assert a.name == "KITCHEN-WINDOW"
    assert a.oblist == "FLAG"
    assert unparse(a) == "KITCHEN-WINDOW!-FLAG"


def test_empty_oblist_trailer_is_root():
    # ch15: ROOT's PNAME is "", so NAME!- (empty trailer) means NAME!-ROOT -- the
    # SUBR oblist (oblist tag None), pinning a builtin past any local rebinding.
    import pymdl
    i = pymdl.new_interpreter()
    from pymdl.reader import Reader
    assert Reader("RETURN!- ", i).read().oblist is None        # == !-ROOT
    assert Reader("RETURN!-ROOT ", i).read().oblist is None
    assert Reader("RETURN!- ", i).read() is Reader("RETURN ", i).read()
    assert pymdl.unparse(pymdl.evaluate_str("<REPEAT () <RETURN!- 5>>", i)) == "5"

def test_form_and_list_types():
    assert isinstance(read("<A B>"), T.Form)
    assert isinstance(read("(A B)"), T.List)
    assert isinstance(read("[A B]"), T.Vector)
    assert isinstance(read("![A B!]"), T.Uvector)

def test_lval_gval_quote():
    assert read(".X") == T.Form([T.Atom("LVAL"), T.Atom("X")])
    assert read(",X") == T.Form([T.Atom("GVAL"), T.Atom("X")])
    assert read("'X") == T.Form([T.Atom("QUOTE"), T.Atom("X")])

def test_character():
    assert read("!\\A") == T.Character("A")
    assert read("!\\<") == T.Character("<")
    assert unparse(read("!\\A")) == "!\\A"

def test_empty_form_is_form():
    assert read("<>") == T.Form([])

def test_typed_chtype():
    obj = read("#ROOM [A B]")
    assert obj.type_name == "ROOM"
    assert obj.primtype == T.VECTOR_PT
    assert unparse(obj) == "#ROOM [A B]"

def test_false():
    f = read("#FALSE ()")
    assert T.is_false(f)
    assert unparse(f) == "#FALSE ()"

def test_readeval():
    r = read("%<FOO>")
    assert isinstance(r, T.ReadEval) and not r.discard
    assert unparse(r) == "%<FOO>"
    assert read("%%X").discard is True


# ---------------------------------------------------------------------------
# Comments are read-and-discarded
# ---------------------------------------------------------------------------
def test_comment_skipped():
    assert read('; "a comment" 5') == T.Fix(5)
    objs = read_all('<A> ;<discarded> <B>')
    assert [unparse(o) for o in objs] == ["<A>", "<B>"]


# ---------------------------------------------------------------------------
# read_all + whitespace / lone-backslash dividers
# ---------------------------------------------------------------------------
def test_read_all_and_dividers():
    src = "<A>\n\\\n<B>   <C>"
    objs = read_all(src)
    assert [unparse(o) for o in objs] == ["<A>", "<B>", "<C>"]


# ---------------------------------------------------------------------------
# Lexical blocking: new-ATOM insertion honors the DEFAULT marker (manual 15.3)
# ---------------------------------------------------------------------------
def test_scientific_notation_fix_rule():
    # manual 2.6.2: integer mantissa + positive exponent + in range -> FIX, else FLOAT
    assert unparse(read("10E1")) == "100"            # FIX
    assert read("10E1").type_name == "FIX"
    assert read("10E-1").type_name == "FLOAT"        # negative exponent -> FLOAT
    assert read("1.0E2").type_name == "FLOAT"        # non-integer mantissa -> FLOAT
    assert unparse(read("-3E2")) == "-300" and read("-3E2").type_name == "FIX"
    assert read("9E40").type_name == "FLOAT"         # out of FIX range -> FLOAT


def test_float_print_format():
    # The era's own float printer (print.mcr334's DDT algorithm, f36):
    # every expected string below was verified against the LIVE MDL 55
    # under apsim.  Truncating 8-significant-digit emission (3.1415926,
    # 1.2345000), early stop on exact fractions (5.0, 0.5), the DDT E
    # forms for the extremes -- including the max FLOAT printing as
    # 1.7014117E+38 (truncated), exactly as the real interpreter does.
    assert unparse(read("5.0")) == "5.0"                 # ch3: <SQRT 25.0>
    assert unparse(read("1.0")) == "1.0"                 # ch3: <MIN 1 2.0>
    assert unparse(read("0.5")) == "0.5"                 # ch3: </ 11 7 2.0>
    assert unparse(read("1.2345")) == "1.2345000"        # oracle-verified
    assert unparse(read("1.7014118E38")) == "1.7014117E+38"   # oracle-verified
    assert unparse(read("1.0E-5")) == "1.0E-5"           # E-notation, not 1e-05
    assert unparse(read("1.0E20")) == "1.0E+20"          # oracle-verified
    assert unparse(read("3.14159265")) == "3.1415926"    # oracle-verified
    assert unparse(read("-2.5E-12")) == "-0.25E-11"      # oracle-verified
    # printed FLOATs READ back equal across the plain range (the era's own
    # print is not round-trip-guaranteed at the max-float edge)
    for s in ("5.0", "0.5", "1.2345", "1.0E-5", "-2.5E-12"):
        assert read(unparse(read(s))) == read(s)


def test_hash_type_primtype_check():
    # §6.3.4: a #TYPE literal must name a TYPE whose TYPEPRIM equals the object's
    # PRIMTYPE -- the reader now enforces this (interp-aware), like <CHTYPE>.
    from pymdl import new_interpreter, evaluate
    from pymdl.reader import Reader, ReadError
    ip = new_interpreter()
    with pytest.raises(ReadError):
        Reader("#LIST 5", ip).read()          # 5 is PRIMTYPE WORD, LIST wants LIST
    assert Reader("#WORD 5", ip).read().type_name == "WORD"      # WORD<-FIX: both WORD
    evaluate(ip, read("<NEWTYPE GR LIST>"))
    assert Reader("#GR (A B)", ip).read().type_name == "GR"      # matching PRIMTYPE: ok
    with pytest.raises(ReadError):
        Reader("#UNDEF (A)", ip).read()       # not a TYPE -> §6.3.4 error


def test_oversized_fix_literal_is_number_out_of_range():
    # MANUAL vs ERA, and the era wins.  2.6.1 says "if you attempt to type in
    # a FIX outside that range, READ converts it to a FLOAT" -- but MDL 55
    # (2026-08-16) refuses to read it: 34359738368 answers
    #   *ERROR* / NUMBER-OUT-OF-RANGE / READ
    # and leaves you at LISTENING-AT-LEVEL 2.  The check is on the MAGNITUDE,
    # so -34359738368 (-2^35) is not a writable literal either, though it IS
    # a representable FIX -- READ takes the digits first.
    import pytest
    from pymdl.env import MDLError
    assert read("34359738367").type_name == "FIX"    # 2^35-1, the max FIX
    assert read("-34359738367").type_name == "FIX"
    for src in ("34359738368", "-34359738368", "99999999999999999999"):
        with pytest.raises(MDLError) as e:
            read(src)
        assert e.value.message == "NUMBER-OUT-OF-RANGE", src
    # a FLOAT literal that big is fine -- it is the INTEGER form that cannot
    assert read("1e20").type_name == "FLOAT"


def test_the_one_fix_that_prints_as_a_word():
    # -2^35 is representable but not readable as a decimal, so the 55 prints
    # it as its octal WORD: <CHTYPE *400000000000* FIX> answers
    # *400000000000* there (2026-08-16).  That keeps PRINT and READ inverses
    # -- and Zork's own lcf/act1.38 writes the value that way.
    import pymdl
    i = pymdl.new_interpreter()
    v = pymdl.evaluate_str("<CHTYPE *400000000000* FIX>", i)
    assert v.type_name == "FIX"
    assert pymdl.unparse(v) == "*400000000000*"
    assert pymdl.unparse(pymdl.evaluate_str("-34359738367", i)) == "-34359738367"


def test_bytes_byte_size_print_read_roundtrip():
    # manual 7.2.5/7.6.7: a BYTES prints as #n {elts} with the byte-size always
    # shown, so PRINT->READ round-trips it (also feeds GC-DUMP/GC-READ).
    import pymdl
    i = pymdl.new_interpreter()
    ev = lambda s: pymdl.evaluate_str(s, i)
    assert unparse(ev("<IBYTES 18 3 5>")) == "#18 {5 5 5}"
    assert unparse(ev("<IBYTES 8 3 5>")) == "#8 {5 5 5}"
    for sz in (8, 18, 5):
        back = read(unparse(ev("<IBYTES %d 3 7>" % sz)))
        assert back.type_name == "BYTES" and getattr(back, "byte_size", 8) == sz
    # #n {...} reads back to a BYTES of byte-size n
    assert getattr(read("#3 {4 1 7}"), "byte_size", 8) == 3
    # legacy #BYTES [...] still reads (back-compat), defaulting to size 8
    assert getattr(read("#BYTES [1 2 3]"), "byte_size", 8) == 8


def test_radix_parse_and_unparse():
    # manual 2.6.1: PARSE/UNPARSE/FLATSIZE take a radix for FIX read/print.
    #
    # Round 26 re-measured the digits above 9, which this test had pinned as
    # LETTERS from pymdl's own behaviour.  MDL 55 (2026-08-16) uses neither a
    # letter table nor letter digits, on EITHER side -- it is `'0' + d`
    # arithmetic printing and 0-9 only reading:
    #     <UNPARSE 10 16>   ":"        <PARSE "FF" 16>    the ATOM FF
    #     <UNPARSE 255 16>  "??"       <PARSE "ABC" 16>   the ATOM ABC
    # ASCII '0' is 0x30, so 10 lands on ':' and 15 on '?'.  A radix above 10
    # is therefore PRINT-ONLY: the era can print a FIX it cannot read back.
    import pymdl
    i = pymdl.new_interpreter()
    ev = lambda s: unparse(pymdl.evaluate_str(s, i))
    assert ev('<PARSE "10" 8>') == "8"               # octal read
    assert ev('<PARSE "-7" 8>') == "-7"
    assert ev('<PARSE "10." 8>') == "10"             # trailing dot forces decimal
    assert ev('<PARSE "FF" 16>') == "FF"             # NOT 255 -- an ATOM
    assert ev('<PARSE "ABC" 16>') == "ABC"
    assert ev('<PARSE "GG" 16>') == "GG"
    assert ev('<TYPE <PARSE "1:" 16>>') == "ATOM"    # ':' is not a digit either
    assert ev("<UNPARSE 8 8>") == '"10"'             # octal print
    assert ev("<UNPARSE 255 16>") == '"??"'
    assert ev("<UNPARSE -255 16>") == '"-??"'
    assert ev("<UNPARSE (1 255) 16>") == '"(1 ??)"'  # nested FIXes too
    assert ev("<FLATSIZE 255 100 16>") == "2"
    # default radix 10 unchanged, and there PARSE/UNPARSE ARE inverses
    assert ev('<PARSE "10">') == "10" and ev("<UNPARSE 255>") == '"255"'
    assert ev("<PARSE <UNPARSE 2748>>") == "2748"


def test_read_inserts_after_default_marker():
    # manual 15.3: when interning a not-found ATOM, READ uses <1 .OBLIST> -- but
    # if the ATOM DEFAULT is in the path, it inserts into the OBLIST *following*
    # DEFAULT instead.  (ZAP relies on this to land new symbols in UNDEFINED.)
    import pymdl
    i = pymdl.new_interpreter()
    ev = lambda s: pymdl.evaluate_str(s, i)
    ev("<SETG OBA <MOBLIST A 1>>"); ev("<SETG OBB <MOBLIST B 1>>")
    ev("<SET OBLIST (,OBA DEFAULT ,OBB <ROOT>)>")
    ev('<SETG X <PARSE "NEWATOM99">>')
    assert unparse(ev("<==? <OBLIST? ,X> ,OBB>")) == "T"      # after DEFAULT
    assert unparse(ev("<==? <OBLIST? ,X> ,OBA>")) == "#FALSE ()"


def test_read_root_less_path_interns_fresh():
    # manual 15.5: atom look-up follows only .OBLIST.  ROOT (the SUBR oblist) is
    # reachable only because it is normally ON the path; a program that rebinds
    # .OBLIST without ROOT (ZAP) must intern a bare name fresh, NOT find the builtin.
    import pymdl
    from pymdl.reader import Reader
    i = pymdl.new_interpreter()
    pymdl.evaluate_str("<SETG MYOB <MOBLIST MYOB 1>>", i)
    pymdl.evaluate_str("<SET OBLIST (,MYOB)>", i)       # path with NO ROOT
    r = Reader("GO ", i).read()                          # GO is a builtin SUBR (in ROOT)
    assert r is not i.gval("GO")                         # not the SUBR's atom
    assert not i.gassigned(r.name, r.oblist)             # a fresh, unassigned atom
    assert r.oblist == "MYOB"                            # interned into MYOB
    # but with ROOT on the path the same bare name resolves to the builtin
    j = pymdl.new_interpreter()                          # default path is (INITIAL ROOT)
    rj = Reader("GO ", j).read()
    assert j.gassigned(rj.name, rj.oblist)               # the builtin GO


def test_read_without_default_uses_first_oblist():
    # no DEFAULT in the path -> the old rule: insert into <1 .OBLIST>.
    import pymdl
    i = pymdl.new_interpreter()
    ev = lambda s: pymdl.evaluate_str(s, i)
    ev("<SETG OBA <MOBLIST A 1>>"); ev("<SETG OBB <MOBLIST B 1>>")
    ev("<SET OBLIST (,OBA ,OBB <ROOT>)>")
    ev('<SETG Y <PARSE "NEWATOM88">>')
    assert unparse(ev("<==? <OBLIST? ,Y> ,OBA>")) == "T"


# ---------------------------------------------------------------------------
# princ vs unparse
# ---------------------------------------------------------------------------
def test_princ():
    assert princ(read('"hello"')) == "hello"
    assert unparse(read('"hello"')) == '"hello"'
    assert princ(read("!\\A")) == "A"


def test_princ_atom_suppresses_trailer():
    # manual 11.1.2.3: PRINC of an ATOM suppresses \-quoting and the OBLIST trailer,
    # printing the bare PNAME; PRIN1 (unparse) keeps the trailer.
    import io
    import pymdl
    i = pymdl.new_interpreter()
    ev = lambda s: pymdl.evaluate_str(s, i)
    ev("<SETG OB <MOBLIST FOO 1>>")
    ev('<SETG A <INSERT "BAR" ,OB>>')          # BAR in oblist FOO (off the path)
    def run(s):
        out = io.StringIO(); i.out = out
        ev(s); i.out = None
        return out.getvalue()
    assert run("<PRINC ,A>") == "BAR"           # trailer suppressed
    assert run("<PRIN1 ,A>") == "BAR!-FOO"      # trailer kept
    assert run("<PRINC (,A 1)>") == "(BAR 1)"   # nested atoms too
    ev('<SETG B <INSERT "X Y" ,OB>>')           # a special-char name
    assert run("<PRINC ,B>") == "X Y"           # no \-quoting under PRINC
