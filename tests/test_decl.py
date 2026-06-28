"""Stretch: #DECL type-checking engine (pymdl/decl.py)."""
import pytest
from pymdl import new_interpreter, read, evaluate, read_all, types as T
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
    assert not m(ip, "(1 X 3)", "<LIST [REST FIX]>")
    assert m(ip, "[1 2]", "<VECTOR [REST FIX]>")
    assert m(ip, "()", "<LIST [REST FIX]>")          # empty matches


def test_fixed_structure(ip):
    assert m(ip, "(1 FOO)", "<LIST FIX ATOM>")
    assert not m(ip, "(1 2)", "<LIST FIX ATOM>")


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


def test_enforcement_off_by_default():
    # DECL-CHECK defaults OFF here (documented exception: the 1978 sources surface
    # checker/representation mismatches under our partial checker); <DECL-CHECK T>
    # turns on the FUNCTION-arg + SET checks.
    ip = new_interpreter()
    assert ip.enforce_decl is False
    evaluate(ip, read('<DEFINE G (N) #DECL ((N) FIX) 1>'))
    assert evaluate(ip, read('<G "x">')).value == 1     # not checked while off
    evaluate(ip, read('<DECL-CHECK T>'))
    with pytest.raises(MDLError):
        evaluate(ip, read('<G "x">'))                   # now caught
