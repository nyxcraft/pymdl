"""PRIMTYPE TEMPLATE (The MDL Programming Environment, ch6.6)."""
import pytest

import pymdl
from pymdl.env import MDLError
from pymdl.printer import unparse


@pytest.fixture
def ip():
    return pymdl.new_interpreter()


def ev(ip, s):
    return unparse(pymdl.evaluate_str(s, ip))


def test_define_and_instantiate(ip):
    # ch6.6: <TEMPLATE name spec...> defines a TYPE of PRIMTYPE TEMPLATE and binds
    # name's GVAL to a generator; the example BAR from the manual.
    assert ev(ip, '<TEMPLATE BAR FIX "OPTIONAL" BOOLEAN "REST" (FIX 18) (FLOAT 18)>') == "BAR"
    assert ev(ip, "<TYPEPRIM BAR>") == "TEMPLATE"
    assert ev(ip, "<BAR 1>") == "#BAR {1}"                 # required only
    assert ev(ip, "<BAR 1 T>") == "#BAR {1 T}"             # + optional BOOLEAN
    assert ev(ip, "<SET A <BAR 1 <> 1 1.0>>") == "#BAR {1 #FALSE () 1 1.0}"
    assert ev(ip, "<TYPE .A>") == "BAR"
    assert ev(ip, "<PRIMTYPE .A>") == "TEMPLATE"


def test_nth_and_put(ip):
    ev(ip, '<TEMPLATE BAR FIX "OPTIONAL" BOOLEAN "REST" (FIX 18) (FLOAT 18)>')
    ev(ip, "<SET A <BAR 1 <> 1 1.0>>")
    assert ev(ip, "<1 .A>") == "1"
    assert ev(ip, "<PUT .A 1 6>") == "#BAR {6 #FALSE () 1 1.0}"
    assert ev(ip, "<PUT .A 4 1.999>") == "#BAR {6 #FALSE () 1 1.999}"
    assert ev(ip, "<NTH .A 4>") == "1.999"


def test_already_a_template(ip):
    ev(ip, "<TEMPLATE TT FIX>")
    assert ev(ip, "<TEMPLATE TT FIX>") == '#FALSE ("ALREADY A TEMPLATE")'


def test_type_violation_on_bad_put(ip):
    # a sized (STRING 36 4) field rejects a wrong-type or wrong-length value
    ev(ip, '<TEMPLATE BAR1 (STRING 36 4) "REST" ANY>')
    ev(ip, '<SET A <BAR1 "HELP" 2 () <>>>')
    assert ev(ip, '<PUT .A 1 "GOOD">') == '#BAR1 {"GOOD" 2 () #FALSE ()}'   # len 4 OK
    with pytest.raises(MDLError):
        pymdl.evaluate_str('<PUT .A 1 "GOOD-BYE">', ip)                     # len 8 -> violation
    with pytest.raises(MDLError):
        pymdl.evaluate_str("<PUT .A 1 5>", ip)                             # wrong type


def test_construction_arity_violations(ip):
    ev(ip, "<TEMPLATE PR FIX FIX>")        # two required FIXes, no rest
    assert ev(ip, "<PR 1 2>") == "#PR {1 2}"
    with pytest.raises(MDLError):
        pymdl.evaluate_str("<PR 1>", ip)   # too few required
    with pytest.raises(MDLError):
        pymdl.evaluate_str("<PR 1 2 3>", ip)  # too many (no rest section)
    with pytest.raises(MDLError):
        pymdl.evaluate_str("<PR 1 FOO>", ip)  # 2nd not a FIX
