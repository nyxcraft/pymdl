"""GROW, pinned from the genuine MDL 55 (ts.mud55 under apsim, its AGC
served via APSIM_ITS_ROOT; 2026-08-29).  The mdl105 oracle cannot check
GROW at all -- its GC faults against the PMAP surface -- so these rows are
the 55's answers, and GROW is personality-independent.

Over-removal is deliberately NOT pinned: on the 55 it is undefined (the
shrink walks into adjacent heap and prints debris), and pymdl's empty-vector
answer is a documented definedization -- see the note at s_grow.
"""

import io

import pymdl
from pymdl.printer import unparse


def _ev(form):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    return unparse(pymdl.evaluate_str(form, ip))


def test_grow_rounds_and_fills_as_the_55_does():
    assert _ev("<LENGTH <GROW [1] 2 0>>") == "33"
    assert _ev("<LENGTH <GROW ![1] 2 0>>") == "65"
    assert _ev("<LENGTH <GROW [9] 33 0>>") == "65"
    assert _ev("<LENGTH <GROW [5] 0 1>>") == "33"
    assert _ev("<2 <GROW [1] 2 0>>") == "#LOSE *000000000000*"
    assert _ev("<1 <GROW [8] 0 1>>") == "#LOSE *000000000000*"
    assert _ev("<2 <GROW ![7] 1 0>>") == "0"


def test_grow_removal_boundaries():
    assert _ev("<GROW [1 2 3] -1 0>") == "[1 2 3]"
    assert _ev("<LENGTH <GROW <IVECTOR 64 0> -64 0>>") == "0"
    assert _ev("<LENGTH <GROW <IVECTOR 96 0> -64 0>>") == "32"
