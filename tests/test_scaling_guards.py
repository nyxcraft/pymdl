"""Deterministic complexity gates for the cons-list walk idioms.

types._NODE_VISITS counts every _ConsList._rest -- the chokepoint all spine
traversal shares -- so these tests pin the ASYMPTOTIC class, not wall time:
a linear idiom over N elements makes a few visits per element; the
flatten-in-a-walk bug class (four serial instances: LENGTH?, EMPTY?, REST's
bounds check, nth under MAPF) makes ~N*N/2 and fails loudly.  The bound is
generous (VISIT_BUDGET per element) so plumbing changes never trip it;
quadratic overshoots it by more than an order of magnitude at this N.
"""

import io

import pymdl
from pymdl import types as T
from pymdl.printer import unparse

N = 600
VISIT_BUDGET = 30  # per element; linear idioms measure ~2-8


def _visits(setup, call):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    pymdl.evaluate_str(setup, ip)
    T._NODE_VISITS[0] = 0
    r = pymdl.evaluate_str(call, ip)
    return T._NODE_VISITS[0], unparse(r)


def test_rest_walk_is_linear_in_node_visits():
    v, r = _visits(
        "<DEFINE P (L) <REPEAT ((X .L) (K 0)) <COND (<EMPTY? .X> <RETURN .K>)>"
        " <SET K <+ .K 1>> <SET X <REST .X>>>>",
        "<P <ILIST %d 7>>" % N,
    )
    assert r == str(N)
    assert v < N * VISIT_BUDGET, "REST walk went superlinear: %d visits for %d" % (v, N)


def test_mapf_is_linear_in_node_visits():
    v, r = _visits(
        "<DEFINE P (L) <MAPF <> <FUNCTION (X) .X> .L>>",
        "<P <ILIST %d 7>>" % N,
    )
    assert v < N * VISIT_BUDGET, "MAPF went superlinear: %d visits for %d" % (v, N)


def test_putrest_tailbuild_is_linear_in_node_visits():
    v, r = _visits(
        "<DEFINE P (N) <PROG ((H (0)) (L .H))"
        " <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN <LENGTH .H>>)>"
        "  <PUTREST .L (.I)> <SET L <REST .L>> <SET I <+ .I 1>>>>>",
        "<P %d>" % N,
    )
    assert r == str(N + 2)
    assert v < N * VISIT_BUDGET, "tail-build went superlinear: %d visits for %d" % (v, N)


def test_memq_miss_is_linear_in_node_visits():
    v, r = _visits(
        "<DEFINE P (L) <MEMQ NOPE .L>>",
        "<P <ILIST %d 7>>" % N,
    )
    assert r.startswith("#FALSE")
    assert v < N * VISIT_BUDGET, "MEMQ went superlinear: %d visits for %d" % (v, N)


def test_nth_sweep_amortizes_through_the_cache():
    v, r = _visits(
        "<DEFINE P (L N) <REPEAT ((I 1) (S 0)) <COND (<G? .I .N> <RETURN .S>)>"
        " <SET S <+ .S <NTH .L .I>>> <SET I <+ .I 1>>>>",
        "<PROG ((L <ILIST %d 3>)) <P .L %d>>" % (N, N),
    )
    assert r == str(3 * N)
    assert v < N * VISIT_BUDGET, "NTH sweep went superlinear: %d visits for %d" % (v, N)
