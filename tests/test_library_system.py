"""The Library System (docs/mdl-environment ch4).

pymdl loads the authentic package system (npck) plus PACKAGE "L" (libmud/nl.2)
at interpreter startup.  The file-based library utilities (L-LISTE, L-FILE, ...)
need the on-disk binary library and so define-but-don't-run here, but the two
library-INdependent utilities -- L-OBL (an atom's home OBLIST, ch4.1.8) and
L-PATH (the OBLISTs in the current path) -- work, resting on the OBLIST->name
association (<GET oblist OBLIST>).
"""
import io

import pymdl
from pymdl.reader import Reader
from pymdl import eval as _ev
from pymdl.printer import unparse


def _ip():
    ip = pymdl.new_interpreter()
    _ev.evaluate(ip, Reader('<USE "L">', ip).read())
    return ip


def ev(ip, s):
    return unparse(_ev.evaluate(ip, Reader(s, ip).read()))


def test_oblist_carries_its_name():
    # the reverse association the doc's L-OBL relies on: <GET oblist OBLIST> is
    # the OBLIST's name ATOM (ch15.2.2).  Both the standard oblists and one made
    # by MOBLIST carry it.
    ip = pymdl.new_interpreter()
    ev(ip, "<SETG MYV 1>")
    assert ev(ip, "<GET <OBLIST? MYV> OBLIST>") == "INITIAL"
    assert ev(ip, "<GET <1 .OBLIST> OBLIST>") == "INITIAL"
    assert ev(ip, "<GET <2 .OBLIST> OBLIST>") == "ROOT"
    assert ev(ip, "<GET <MOBLIST FOO 1> OBLIST>") == "FOO"      # round-trips


def test_l_obl_reports_home_oblist():
    # docs/mdl-environment 4.1.8: <L-OBL atom> is <GET <OBLIST? atom> OBLIST> --
    # the name of the atom's home OBLIST.
    ip = _ip()
    assert ev(ip, "<APPLICABLE? ,L-OBL>") == "T"
    ev(ip, "<SETG MYV 1>")
    assert ev(ip, "<L-OBL MYV>") == "INITIAL"


def test_l_path_prints_current_oblist_path():
    # docs/mdl-environment 4.1.8: <L-PATH> prints the names of the OBLISTs in the
    # current OBLIST path; INITIAL and ROOT are always present.
    ip = _ip()
    assert ev(ip, "<APPLICABLE? ,L-PATH>") == "T"
    buf = io.StringIO(); ip.out = buf
    _ev.evaluate(ip, Reader("<L-PATH>", ip).read())
    ip.out = None
    out = buf.getvalue()
    assert "INITIAL" in out and "ROOT" in out
