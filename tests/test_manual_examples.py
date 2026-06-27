"""Correctness audit: run the MDL manual's own worked examples (the `<form>$`
=> result pairs in docs/mdl/) verbatim and check we match.

These caught real bugs in the association system (PUT/GET did not fall back to
PUTPROP/GETPROP when the indicator was not a FIX/OFFSET, and PUTPROP returned
the value instead of the item).
"""
import pytest

from pymdl import new_interpreter, read, evaluate, unparse


def _seq(pairs):
    """Run forms in order against ONE interpreter (examples thread state)."""
    ip = new_interpreter()
    for src, exp in pairs:
        got = unparse(evaluate(ip, read(src)))
        assert got == exp, f"{src} => {got!r}, manual says {exp!r}"


def test_ch7_structured_objects():
    # docs/mdl/07-structured-objects.md section 7.4 -- shared storage, REST,
    # SUBSTRUC, PUT-aliasing, SET-rebinding.
    _seq([
        ('(1 2 <+ 3 4>)', '(1 2 7)'),
        ('<SET FOO [5 <- 3> <TYPE "ABC">]>', '[5 -3 STRING]'),
        ('<2 .FOO>', '-3'),
        ('<TYPE <3 .FOO>>', 'ATOM'),
        ('<SET BAR ![("meow") (.FOO)]>', '![("meow") ([5 -3 STRING])!]'),
        ('<LENGTH .BAR>', '2'),
        ('<REST <1 <2 .BAR>>>', '[-3 STRING]'),
        ('[<SUBSTRUC <1 <2 .BAR>> 0 2>]', '[[5 -3]]'),
        ('<PUT .FOO 1 SNEAKY>', '[SNEAKY -3 STRING]'),
        ('.BAR', '![("meow") ([SNEAKY -3 STRING])!]'),
        ('<SET FOO <REST <1 <1 .BAR>> 2>>', '"ow"'),
        ('.BAR', '![("meow") ([SNEAKY -3 STRING])!]'),
    ])


def test_ch4_atom_values():
    # docs/mdl/04-values-of-atoms.md -- GVAL/LVAL/SETG, nested ,,BAR
    _seq([
        ('<SETG FOO <SETG BAR 500>>', '500'),
        ('<SETG BAR FOO>', 'FOO'),
        (',FOO', '500'),
        ('<GVAL FOO>', '500'),
        (',BAR', 'FOO'),
        (',,BAR', '500'),
    ])


def test_ch8_truth_identity():
    # docs/mdl/08-truth.md -- ==? identity vs =? structural equality
    _seq([
        ('<>', '#FALSE ()'),
        ('<==? <SET X "RANDOM STRING"> <TOP <REST .X 6>>>', 'T'),
        ('<==? .X "RANDOM STRING">', '#FALSE ()'),
        ("<SET A '(1 2 3)>", '(1 2 3)'),
        ('<==? .A <SET B <LIST !.A>>>', '#FALSE ()'),
        ('<=? .A .B>', 'T'),
    ])


def test_ch13_associations():
    # docs/mdl/13-association-properties.md -- PUT/GET overload PUTPROP/GETPROP
    # when the indicator is not a structure index; PUTPROP returns the item.
    _seq([
        ("<SET L '(1 2 3 4)>", '(1 2 3 4)'),
        ('<PUT .L FOO "L is a list.">', '(1 2 3 4)'),
        ('<GET .L FOO>', '"L is a list."'),
        ("<PUTPROP .L 3 '![4]>", '(1 2 3 4)'),
        ('<GETPROP .L 3>', '![4!]'),
        ('<GET .L 3>', '3'),
        ('<PUTPROP .L FOO>', '"L is a list."'),   # remove -> old value
        ('<GET .L FOO>', '#FALSE ()'),
    ])


@pytest.mark.xfail(reason="SEGMENT direct-representation non-copying not modeled "
                          "(docs/mdl/08-truth.md): <==? .A (!.A)> should be T")
def test_ch8_segment_direct_representation():
    ip = new_interpreter()
    evaluate(ip, read("<SET A '(1 2 3)>"))
    assert unparse(evaluate(ip, read('<==? .A (!.A)>'))) == 'T'
