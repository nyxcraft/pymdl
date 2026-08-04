"""Stretch: #DECL type-checking engine (pymdl/decl.py)."""
import pytest
from pymdl import new_interpreter, read, evaluate, read_all, unparse, types as T
from pymdl.env import MDLError
from pymdl import decl


@pytest.fixture
def ip():
    return new_interpreter()


def m(ip, val_src, pat_src):
    return decl.matches(ip, read(val_src), read(pat_src))


def test_typename(ip):
    assert m(ip, "5", "FIX")
    assert not m(ip, "5", "STRING")
    assert m(ip, '"hi"', "STRING")
    assert m(ip, "(1 2)", "LIST")
    assert m(ip, "[1 2]", "VECTOR")


def test_any_and_category(ip):
    assert m(ip, "5", "ANY")
    assert m(ip, '"x"', "ANY")
    assert m(ip, "(1)", "STRUCTURED")
    assert m(ip, '"s"', "STRUCTURED")
    assert not m(ip, "5", "STRUCTURED")
    assert m(ip, "FOO", "ATOM")


def test_bytes_decl_is_byte_size_not_element(ip):
    # ch18: <BYTES n> constrains the byte-SIZE (bit width), not a positional
    # element -- a leading FIX in the decl is the size, matched against byte_size.
    b = evaluate(ip, read("<IBYTES 8 5 7>"))          # 5 bytes, size 8, value 7
    assert decl.matches(ip, b, read("<BYTES 8>"))     # size is 8
    assert not decl.matches(ip, b, read("<BYTES 7>")) # size is not 7 (not the data 7)
    assert decl.matches(ip, b, read("BYTES"))         # bare type
    empty = evaluate(ip, read("<IBYTES 8 0>"))        # empty 8-bit byte-string
    assert decl.matches(ip, empty, read("<BYTES 8>"))
    # GDECL/SETG agree (the ZAP ZCODE case)
    evaluate(ip, read("<GDECL (ZCODE) <BYTES 8>>"))
    assert unparse(evaluate(ip, read("<SETG ZCODE <IBYTES 8 4>>"))).startswith("#8 {")


def test_bytes_byte_size_survives_chtype_and_primtype_head(ip):
    # CHTYPE preserves a byte-string's byte-size, and <<PRIMTYPE BYTES> n> matches
    # the byte-size (like <BYTES n>) for any BYTES-primtype object, incl. a ZSTR.
    evaluate(ip, read("<NEWTYPE ZSTR BYTES '<BYTES 5>>"))
    z = evaluate(ip, read("<CHTYPE <BYTES 5 7 7 7> ZSTR>"))
    assert unparse(evaluate(ip, read("<BYTE-SIZE <CHTYPE <BYTES 5 7 7> ZSTR>>"))) == "5"
    assert decl.matches(ip, z, read("<<PRIMTYPE BYTES> 5>"))      # primtype-pattern head
    assert not decl.matches(ip, z, read("<<PRIMTYPE BYTES> 8>"))  # wrong byte-size
    b5 = evaluate(ip, read("<BYTES 5 7 7 7>"))
    assert decl.matches(ip, b5, read("<<PRIMTYPE BYTES> 5>"))
    # a REST of a ZSTR is still byte-size 5 (the OUTSTR MAPR case)
    assert unparse(evaluate(ip, read("<BYTE-SIZE <REST <CHTYPE <BYTES 5 7 7 7> ZSTR>>>"))) == "5"


def test_substruc_carries_bytes_byte_size(ip):
    # ch7.6.3.3: SUBSTRUC returns a fresh copy of the SAME TYPE as the source; for
    # a BYTES the byte-size is part of that nature and must carry over, exactly as
    # REST does (report 2026-06-30 substruc-drops-bytes-byte-size: bare SUBSTRUC
    # defaulted to 8, breaking ZAP pass #2's >=6-char Z-word dump).
    evaluate(ip, read("<NEWTYPE ZSTR BYTES '<BYTES 5>>"))
    assert unparse(evaluate(ip, read("<BYTE-SIZE <SUBSTRUC <BYTES 5 1 2 3 4 5 6> 0 3>>"))) == "5"
    assert unparse(evaluate(ip, read("<BYTE-SIZE <SUBSTRUC <BYTES 10 1 2 3> 1 2>>"))) == "10"
    # the ZAP P*ZWORD bare-SUBSTRUC branch: a >=6-char ZSTR truncated to 6 stays
    # byte-size 5, so it satisfies OUTSTR's #DECL <<PRIMTYPE BYTES> 5>.
    # (SUBSTRUC already returns the source TYPE, so no re-CHTYPE -- which would
    # error per 14.6: ZSTR's DECL <BYTES 5> demands TYPE BYTES, the documented
    # "OOPS" trap; a decl meaning "any BYTES-primtype" is <<PRIMTYPE BYTES> 5>.)
    z = evaluate(ip, read("<SUBSTRUC <CHTYPE <BYTES 5 1 2 3 4 5 6 7 8> ZSTR> 0 6>"))
    assert decl.matches(ip, z, read("<<PRIMTYPE BYTES> 5>"))
    assert not decl.matches(ip, z, read("<<PRIMTYPE BYTES> 8>"))


def test_special_unspecial_decl_qualifier(ip):
    # docs/mdl-environment ch5 (compiler): SPECIAL/UNSPECIAL is a compiler storage
    # hint, not a type.  An interpreter binds every variable on the control stack
    # (so SPECIAL is a no-op), but it must still ACCEPT a <SPECIAL t>/<UNSPECIAL t>
    # wrapper in a DECL and enforce the inner type t.
    assert m(ip, "5", "<SPECIAL FIX>")
    assert not m(ip, '"x"', "<SPECIAL FIX>")
    assert m(ip, '"x"', "<UNSPECIAL STRING>")
    assert not m(ip, "5", "<UNSPECIAL STRING>")
    # used in a real #DECL the wrapper is transparent: the function runs and the
    # inner type is what's checked.
    evaluate(ip, read("<DEFINE FF (A) #DECL ((A) <SPECIAL FIX>) <+ .A 1>>"))
    assert unparse(evaluate(ip, read("<FF 7>"))) == "8"


def test_or(ip):
    assert m(ip, "5", "<OR FIX FLOAT>")
    assert m(ip, "1.5", "<OR FIX FLOAT>")
    assert not m(ip, '"x"', "<OR FIX FLOAT>")
    assert m(ip, "#FALSE ()", "<OR ATOM FALSE>")


def test_primtype(ip):
    assert m(ip, "(1 2)", "<PRIMTYPE LIST>")
    assert m(ip, "<+ 1 2>", "<PRIMTYPE LIST>")     # FORM is PRIMTYPE LIST
    assert not m(ip, "5", "<PRIMTYPE LIST>")


def test_rest_pattern(ip):
    assert m(ip, "(1 2 3)", "<LIST [REST FIX]>")
    assert m(ip, "[1 2]", "<VECTOR [REST FIX]>")
    assert m(ip, "()", "<LIST [REST FIX]>")          # empty matches
    # REST checking is DEEP by default, as the era interpreter's was (ch14.2's
    # advice to prefer [1 FIX] in a MAPR exists precisely because [REST FIX]
    # "would take excessive checking time" -- i.e. it checked every element)
    assert not m(ip, "(1 X 3)", "<LIST [REST FIX]>")
    assert not m(ip, "(X 2 3)", "<LIST [REST FIX]>")
    # shallow (first-period-only) checking remains available as an opt-out
    ip.decl_deep = False
    try:
        assert m(ip, "(1 X 3)", "<LIST [REST FIX]>")
    finally:
        ip.decl_deep = True


def test_opt_pattern(ip):
    # MDL ch14.2: [OPT p...] / [OPTIONAL p...] -- the following element decls are
    # each optional, matched positionally; as a tail group it admits no extras.
    assert m(ip, "(5)", "<LIST [OPT FIX]>")          # one optional FIX, present
    assert m(ip, "()", "<LIST [OPT FIX]>")           # absent
    assert not m(ip, "(5 10)", "<LIST [OPT FIX]>")   # too many
    assert not m(ip, "(FOO)", "<LIST [OPT FIX]>")    # present but wrong type
    assert m(ip, "(5)", "<LIST [OPTIONAL FIX]>")     # spelled out
    # SEGMENT-wrapped decl (ZAP's <DEFPSEUDO *TABLE !<LIST [OPT FIX]>>)
    assert m(ip, "(5)", "!<LIST [OPT FIX]>")
    assert m(ip, "()", "!<LIST [OPT FIX]>")
    # multiple optionals are a positional prefix; a leading fixed element is fine
    assert m(ip, "(5)", "<LIST [OPT FIX ATOM]>")     # 2nd optional absent
    assert m(ip, "(5 X)", "<LIST [OPT FIX ATOM]>")
    assert m(ip, "(FOO 5)", "<LIST ATOM [OPT FIX]>")
    assert m(ip, "(FOO)", "<LIST ATOM [OPT FIX]>")   # the optional FIX absent


def test_fixed_structure(ip):
    assert m(ip, "(1 FOO)", "<LIST FIX ATOM>")
    assert not m(ip, "(1 2)", "<LIST FIX ATOM>")     # 2nd elem ATOM-typed: fails
    # positional patterns are minimum-length (MDL ch14.2): extra tail allowed
    assert m(ip, "(1 FOO BAR BAZ)", "<LIST FIX ATOM>")
    assert not m(ip, "(1)", "<LIST FIX ATOM>")       # too short still fails


def test_segment_prefixed_decl(ip):
    # a !-SEGMENT-prefixed decl means the same as its content (regression:
    # docs/reports 2026-06-29 -- GDECL !<LIST ...> wrongly rejected valid values)
    assert m(ip, "(1 2)", "!<LIST FIX FIX>")          # == <LIST FIX FIX>
    assert not m(ip, '(1 "x")', "!<LIST FIX FIX>")    # still rejects wrong shape
    # the GDECL/SETG enforcement path must agree
    evaluate(ip, read("<GDECL (Z) !<LIST FIX FIX>>"))
    assert unparse(evaluate(ip, read("<SETG Z (1 2)>"))) == "(1 2)"
    with pytest.raises(MDLError):
        evaluate(ip, read('<SETG Z ("a" "b")>'))


def test_usertype(ip):
    obj = read("#ROOM [A B]")
    assert decl.matches(ip, obj, read("ROOM"))
    assert not decl.matches(ip, obj, read("OBJECT"))


def test_parse_decl(ip):
    d = read('#DECL ((A B) FIX (C) STRING)')
    parsed = decl.parse_decl(d)
    assert parsed["A"].name == "FIX" and parsed["B"].name == "FIX"
    assert parsed["C"].name == "STRING"


def test_enforcement(ip):
    ip.enforce_decl = True
    evaluate(ip, read('<DEFINE F (N) #DECL ((N) FIX) <+ .N 1>>'))
    assert evaluate(ip, read("<F 5>")).value == 6      # ok
    with pytest.raises(MDLError):
        evaluate(ip, read('<F "bad">'))               # STRING where FIX declared


def test_enforcement_on_by_default():
    # DECL-CHECK is ON in an initial MDL (ch14.7.1); the checker now uses faithful
    # minimum-length + shallow-REST semantics, so the Zork sources load clean.
    ip = new_interpreter()
    assert ip.enforce_decl is True
    evaluate(ip, read('<DEFINE G (N) #DECL ((N) FIX) 1>'))
    with pytest.raises(MDLError):
        evaluate(ip, read('<G "x">'))                   # checked: violates FIX
    evaluate(ip, read('<DECL-CHECK <>>'))
    assert evaluate(ip, read('<G "x">')).value == 1     # not checked while off


def test_locative_category(ip):
    # LOCATIVE is the category of all locative TYPEs (ch12); a LOCD satisfies it.
    evaluate(ip, read("<SET V 5>"))
    loc = evaluate(ip, read("<LLOC V>"))
    assert decl.matches(ip, loc, read("LOCATIVE"))
    assert not decl.matches(ip, read("5"), read("LOCATIVE"))


def test_quote_value_pattern(ip):
    # a 'value DECL pattern matches only that specific value (==?), e.g. the EDIT
    # idiom <OR 'T FALSE>: the atom T or a FALSE.
    assert decl.matches(ip, read("T"), read("'T"))
    assert not decl.matches(ip, read("NOT-T"), read("'T"))
    assert decl.matches(ip, read("T"), read("<OR 'T FALSE>"))
    assert decl.matches(ip, evaluate(ip, read("<>")), read("<OR 'T FALSE>"))
    assert not decl.matches(ip, read("5"), read("<OR 'T FALSE>"))


def _s(ip, src):
    import pymdl
    return unparse(pymdl.evaluate_str(src, ip))


def test_ch14_decl_query_deep_and_exact_and_bytes(ip):
    # DECL? checks [REST]/[OPT] tails exhaustively (14.8), not just the first period
    assert _s(ip, "<DECL? '[1 2.0 3] '<VECTOR [REST FIX]>>") == "#FALSE ()"
    assert _s(ip, "<DECL? '(1 2 3 4) '<LIST [REST FIX]>>") == "T"
    assert _s(ip, "<DECL? '(T 1 T 2) '<LIST [REST 'T FIX]>>") == "T"
    assert _s(ip, "<DECL? '(T 1 X 2) '<LIST [REST 'T FIX]>>") == "#FALSE ()"
    # !<struc ...> is exact-length (14.1)
    assert _s(ip, "<DECL? '[1 2.0] '!<VECTOR FIX FLOAT>>") == "T"
    assert _s(ip, "<DECL? '[1 2.0 9] '!<VECTOR FIX FLOAT>>") == "#FALSE ()"
    # <BYTES n m>: byte-size n, at least m elements (14.1); ! form => exactly m
    assert _s(ip, "<DECL? <BYTES 7 1 2 3> '<BYTES 7 3>>") == "T"
    assert _s(ip, "<DECL? <BYTES 8 1 2 3> '<BYTES 7 3>>") == "#FALSE ()"
    assert _s(ip, "<DECL? <BYTES 7 1 2> '<BYTES 7 3>>") == "#FALSE ()"
    assert _s(ip, "<DECL? <BYTES 7 1 2 3 4> '!<BYTES 7 3>>") == "#FALSE ()"


def test_ch14_applicable_includes_fix(ip):
    # 14.1/8.2.4: a FIX is APPLICABLE (<n struct> is NTH)
    assert _s(ip, "<APPLICABLE? 5>") == "T"
    assert _s(ip, "<DECL? 5 'APPLICABLE>") == "T"
    assert _s(ip, "<APPLICABLE? \"x\">") == "#FALSE ()"
    # but a FIX is still reused as data by IVECTOR (not applied)
    assert _s(ip, "<IVECTOR 3 6>") == "[6 6 6]"


def test_ch14_manifest_blocks_setg(ip):
    # 14.5.1: SETG of a MANIFEST atom errors unless globally unassigned, ==? old,
    # or .REDEFINE is non-FALSE.
    _s(ip, "<SETG MM 5>"); _s(ip, "<MANIFEST MM>")
    with pytest.raises(MDLError):
        _s(ip, "<SETG MM 6>")
    assert _s(ip, "<SETG MM 5>") == "5"            # ==? old: ok
    _s(ip, "<SET REDEFINE T>")
    assert _s(ip, "<SETG MM 9>") == "9"            # REDEFINE: ok
    _s(ip, "<SET REDEFINE <>>"); _s(ip, "<UNMANIFEST MM>")
    assert _s(ip, "<SETG MM 7>") == "7"            # no longer manifest
