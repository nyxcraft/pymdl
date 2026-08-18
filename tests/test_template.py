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
    # (FLOAT 18) keeps only the top halfword of the float word -- "somewhat
    # restricts the precision" (ch6.6): 1.999 stores as its 18-bit form.
    # (1.99609375 exactly: the era's truncating printer stops at the
    # 8-significant-digit budget before the final 5 -- 1.9960937)
    assert ev(ip, "<PUT .A 4 1.999>") == "#BAR {6 #FALSE () 1 1.9960937}"
    assert ev(ip, "<NTH .A 4>") == "1.9960937"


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


def test_field_widths_store_semantics(ip):
    # ch6.6: (FIX 18) is a signed halfword CHECKED for overflow; (FIX n<18) is
    # a positive n-bit field, masked, NOT checked; (FLOAT 18) keeps halfword
    # precision; BOOLEAN keeps one bit of truth.
    import pytest
    from pymdl.env import MDLError
    ev(ip, '<TEMPLATE TW (FIX 18) (FIX 9) (FLOAT 18) BOOLEAN>')
    ev(ip, '<SET X <TW 5 3 1.5 7>>')
    assert ev(ip, '<4 .X>') == 'T'                    # truthy -> the T bit
    assert ev(ip, '<4 <TW 5 3 1.5 <>>>') == '#FALSE ()'
    with pytest.raises(MDLError):                     # halfword overflow checked
        ev(ip, '<PUT .X 1 200000>')
    assert ev(ip, '<1 <PUT .X 1 -131072>>') == '-131072'   # in range
    assert ev(ip, '<2 <PUT .X 2 1000>>') == '488'     # 9-bit mask, unchecked
    assert ev(ip, '<3 <PUT .X 3 1.2345678>>') == '1.234375'


def test_temhak_file_template_round_trip(tmp_path):
    # ch6.6.2: FILE-TEMPLATE 'compiles' a TEMPLATE definition file --
    # <USE "TEMPLATE"> becomes <USE "TEMHLP">, each top-level <TEMPLATE ...>
    # becomes its BUILD-TEMPLATE description, and the result GROUP-DUMPs to
    # the same name with second name NBIN.  A fresh interpreter loads the
    # NBIN with only the TEMHLP runtime and gets working TYPEs.
    import io
    (tmp_path / "tpl").mkdir()
    (tmp_path / "tpl" / "shapes.mud").write_text(
        '<USE "TEMPLATE">\n'
        '<TEMPLATE POINT FIX FIX>\n'
        '<TEMPLATE BOX POINT POINT "OPTIONAL" ATOM>\n')
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    def e1(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))
    assert e1('<USE "TEMHAK">') == "USE"
    e1('<FILE-TEMPLATE "TPL;SHAPES MUD">')
    dumped = (tmp_path / "tpl" / "shapes.nbin").read_text()
    assert '<USE "TEMHLP">' in dumped
    assert "BUILD-TEMPLATE" in dumped
    assert "<TEMPLATE " not in dumped            # no call to TEMPLATE remains
    # a fresh interpreter: the dumped file is self-sufficient
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    def e2(s):
        jp.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, jp))
    assert e2('<FLOAD "TPL;SHAPES NBIN">') == '"DONE"'
    assert e2('<UNPARSE <POINT 3 4>>') == '"#POINT {3 4}"'
    assert e2('<TYPE <BOX <POINT 1 2> <POINT 3 4> FOO>>') == "BOX"
    with pytest.raises(MDLError):
        e2('<POINT 3 4.0>')                      # field checking survives
    assert e2('<TEMPLATE? POINT>') == "T"
    assert e2('<UNPARSE <TEMPLATE-DATA BOX>>') == '"(POINT POINT \\"OPTIONAL\\" ATOM)"'


def test_the_template_pymac_package_loads_as_an_rpackage():
    """The era package is `<RPACKAGE "TEMPLATE">` (muddle/templt.fbin), so its
    one entry is a ROOT entry.  Declaring it under ENTRIES made the load fail
    with ENTRY TEMPLATE ALREADY-USED-ELSEWHERE -- TEMPLATE is already a root
    atom -- so the package could not be loaded at all.  TEMHLP, its sibling
    runtime package, had it right already.

    (pymaclib.entry_index indexes entries and rentries alike, so the dynamic
    loader still finds it by name.)
    """
    import pymdl
    from pymdl import pymaclib
    from pymdl.printer import unparse

    ip = pymdl.new_interpreter()
    cat = pymaclib.catalog(ip)
    assert cat["TEMPLATE"]["rentries"] == ["TEMPLATE"]
    assert cat["TEMPLATE"]["entries"] == []
    assert "TEMPLATE" in pymaclib.entry_index(ip)

    pymaclib.load(ip, "TEMHLP")
    pymaclib.load(ip, "TEMPLATE")                 # this used to raise
    assert unparse(pymdl.evaluate_str('<TEMPLATE ZQT (FIX) (FIX)>', ip)) == "ZQT"
    # the package's own reason to exist: the raw specs, for TEMPLATE-DATA
    assert unparse(pymdl.evaluate_str('<TEMPLATE-DATA ZQT>', ip)) == "((FIX) (FIX))"
    assert unparse(pymdl.evaluate_str("<TEMPLATE? 'ZQT>", ip)) == "T"
    assert unparse(pymdl.evaluate_str('<ZQT 3 4>', ip)) == "#ZQT {3 4}"


def test_use_template_actually_runs_the_package_body():
    """The PRODUCTION path, and the one that mattered.

    `pkgsys._try_load` and the dynamic loader both wrap the pymac load in
    `except Exception: pass` and then decide success by asking whether the
    entry ATOM is defined.  TEMPLATE is a ROOT atom, so that check passed on a
    pre-existing name while `register()` had never run: <USE "TEMPLATE">
    reported success and the package body was skipped.

    So this asserts the OBSERVABLE rather than that a load does not raise --
    through <USE>, nothing ever raised.  <TEMPLATE-DATA> answered () for every
    template defined, which is the one thing templt.py exists to provide.
    """
    import pymdl
    from pymdl.printer import unparse

    ip = pymdl.new_interpreter()
    pymdl.evaluate_str('<USE "TEMHLP">', ip)
    pymdl.evaluate_str('<USE "TEMPLATE">', ip)
    pymdl.evaluate_str('<TEMPLATE ZQT (FIX) (FIX)>', ip)
    assert unparse(pymdl.evaluate_str('<TEMPLATE-DATA ZQT>', ip)) == "((FIX) (FIX))"


def test_every_pymac_package_in_the_system_library_loads():
    """A package that cannot load is dead weight in the catalog, and the
    catalog is what USE and the dynamic loader search."""
    import pymdl
    from pymdl import pymaclib

    names = sorted(pymaclib.catalog(pymdl.new_interpreter()))
    assert len(names) >= 9
    for name in names:
        ip = pymdl.new_interpreter()
        if name == "TEMPLATE":
            pymaclib.load(ip, "TEMHLP")           # TEMPLATE runs over TEMHLP
        pymaclib.load(ip, name)                   # must not raise
