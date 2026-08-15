"""FLOAT reading and printing match the genuine MDL 55.

Every expected string below was captured from the live MDL 55 under apsim
(ts.mud55 with the corpus as its disk) in one session, 2026-08-14.  The
machinery: reader.mcr342's FLOATIT conversion and print.mcr334's
PFLOAT/FLOATB (the DDT float printer), both translated word-for-word in
pymdl.f36, with the 10^k constant tables read VERBATIM out of the era
image (their MIDAS truncation is itself an observable).
"""
import io

import pymdl
from pymdl.printer import unparse


ORACLE = [
    ("1.0", "1.0"),
    ("2.0", "2.0"),
    (".5", "0.5"),
    ("1.5", "1.5"),
    ("-1.5", "-1.5"),
    (".25", "0.25"),
    ("1.2345", "1.2345000"),
    ("3.14159", "3.1415899"),
    (".1", "0.09999999"),
    (".2", "0.19999999"),
    ("123.456", "123.45600"),
    ("123456.789", "123456.78"),
    ("12345678.0", "12345678.0"),
    ("1000000.0", "1000000.0"),
    ("10000000.0", "10000000.0"),
    ("100000000.0", "0.99999999E+8"),
    (".001", "0.10000000E-2"),
    (".00001", "1.0E-5"),
    ("1.0E10", "9.9999998E+9"),
    ("1.0E-10", "1.0E-10"),
    ("</ 1.0 3.0>", "0.33333333"),
    ("</ 2.0 3.0>", "0.66666666"),
    ("</ 1.0 7.0>", "0.14285714"),
    ("<CHTYPE 1 FLOAT>", "#FLOAT *000000000001*"),
    ("<CHTYPE 1000 FLOAT>", "#FLOAT *000000001750*"),
    ("0.0", "0.0000000"),
    # the second oracle session: the edges
    ("1.7014118E38", "1.7014117E+38"),      # max FLOAT, truncating print
    ("-2.5E-12", "-0.25E-11"),              # small-path E form
    ("3.14159265", "3.1415926"),
    ("1.0E20", "1.0E+20"),
    ("1.2345", "1.2345000"),
]


def test_float_range_prints_as_mdl55():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    for expr, want in ORACLE:
        got = unparse(pymdl.evaluate_str(expr, ip))
        assert got == want, "%s -> %s, MDL 55 says %s" % (expr, got, want)


def test_chtype_float_round_trips_the_word():
    # era CHTYPE is bit identity: the word survives FLOAT and comes back
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    assert ev("<CHTYPE <CHTYPE 1 FLOAT> FIX>") == "1"
    assert ev("<CHTYPE <CHTYPE 1000 FLOAT> FIX>") == "1000"
