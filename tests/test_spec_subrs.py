"""General-purpose SUBRs added from the MDL manual (Appendix 2): predicates,
CONS, SORT, ROT, STRCOMP, TYPEPRIM, OFFSET, FLATSIZE, MANIFEST family.

Semantics checked against docs/mdl/ (Appendix 2 + ch.7 SORT + ch.8 truth).
"""
import pytest

from pymdl import new_interpreter, read_all, evaluate, unparse


def s(src, interp=None):
    interp = interp or new_interpreter()
    r = None
    for o in read_all(src):
        r = evaluate(interp, o)
    return unparse(r)


@pytest.mark.parametrize("src,want", [
    # predicates
    ('<STRUCTURED? "abc">', "T"),
    ('<STRUCTURED? (1 2)>', "T"),
    ('<STRUCTURED? 5>', "#FALSE ()"),
    ('<STRUCTURED? FOO>', "#FALSE ()"),
    ('<BOUND? FOO>', "#FALSE ()"),
    ('<PROG ((X 3)) <BOUND? X>>', "T"),
    ('<SET LV 7> <BOUND? LV>', "T"),
    ('<SET LV 7> <UNASSIGN LV> <BOUND? LV>', "#FALSE ()"),
    ('<SETG GG 9> <GBOUND? GG>', "T"),
    ('<GBOUND? NOPE>', "#FALSE ()"),
    ('<LEGAL? 5>', "T"),
    # CONS
    ('<CONS 0 (1 2 3)>', "(0 1 2 3)"),
    ('<CONS (1) ()>', "((1))"),
    # ROT (36-bit rotate)
    ('<ROT 1 1>', "2"),
    ('<ROT 1 -1>', "34359738368"),
    ('<ROT 4 -2>', "1"),
    # STRCOMP -> -1 / 0 / 1
    ('<STRCOMP "abc" "abc">', "0"),
    ('<STRCOMP "abc" "abd">', "-1"),
    ('<STRCOMP "abd" "abc">', "1"),
    ('<STRCOMP ABC ABD>', "-1"),
    # TYPEPRIM
    ('<TYPEPRIM FORM>', "LIST"),
    ('<TYPEPRIM TUPLE>', "VECTOR"),
    ('<TYPEPRIM CHARACTER>', "WORD"),
    ('<TYPEPRIM STRING>', "STRING"),
    ('<TYPEPRIM FALSE>', "LIST"),
    # OFFSET
    ('<TYPE <OFFSET 3 ATOM>>', "OFFSET"),
    ('<3 [10 20 30 40]>', "30"),
    # FLATSIZE
    ('<FLATSIZE (1 2 3) 100>', "7"),
    ('<FLATSIZE (1 2 3) 3>', "#FALSE ()"),
    # MANIFEST family
    ('<MANIFEST MQ> <MANIFEST? MQ>', "T"),
    ('<MANIFEST? NEVER>', "#FALSE ()"),
    ('<MANIFEST MQ> <UNMANIFEST MQ> <MANIFEST? MQ>', "#FALSE ()"),
])
def test_spec_subr(src, want):
    assert s(src) == want


@pytest.mark.parametrize("src,want", [
    # default ascending sort (PRED FALSE)
    ('<SORT <> [3 1 2]>', "[1 2 3]"),
    ('<SORT <> ["banana" "apple" "cherry"]>', '["apple" "banana" "cherry"]'),
    # PRED ,G? sorts ascending (ch.8: a G?-style pred = ascending SORT)
    ('<SORT ,G? [3 1 2]>', "[1 2 3]"),
    # records of length 2, key at offset 1 -- the manual's own example
    ('<SORT <> [1 MONEY 2 SHOW 3 READY 4 GO] 2 1>',
     "[4 GO 1 MONEY 3 READY 2 SHOW]"),
])
def test_sort(src, want):
    assert s(src) == want


def test_sort_drags_parallel_structure():
    ip = new_interpreter()
    s('<SET KK [3 1 2]> <SET TT ![30 10 20!]> <SORT <> .KK 1 0 .TT 1>', ip)
    assert s('.KK', ip) == "[1 2 3]"
    assert s('.TT', ip) == "![10 20 30!]"
