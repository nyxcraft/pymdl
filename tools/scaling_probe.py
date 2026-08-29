#!/usr/bin/env python3
"""Hunt hidden O(n^2): time each probe at N and 4N and compare the ratio.

Linear prints ~4, n log n ~4.6, quadratic ~16.  Anything over THRESH is a
SUSPECT to triage -- and a suspect is a LEAD, not a finding: some walks are
quadratic on the ERA TOO (NTH over a cons list is O(i) there as here), and
those are fidelity, not bugs.  The verdict column only smells the growth.

    PYTHONPATH=src python3 tools/scaling_probe.py [name ...]
"""

import io
import sys
import time

sys.path.insert(0, "src")

THRESH = 7.0

# name -> (setup(N), call(N)); each probe should cost >=0.05s at its base N
PROBES = {
    "restwalk": (
        lambda n: (
            "<DEFINE P (L) <REPEAT ((X .L)) <COND (<EMPTY? .X> <RETURN T>)> <SET X <REST .X>>>>"
        ),
        lambda n: "<P <ILIST %d 7>>" % n,
        6000,
    ),
    "putrest-tailbuild": (
        lambda n: (
            "<DEFINE P (N) <PROG ((H (0)) (L .H))"
            " <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN <LENGTH .H>>)>"
            "  <PUTREST .L (.I)> <SET L <REST .L>> <SET I <+ .I 1>>>>>"
        ),
        lambda n: "<P %d>" % n,
        4000,
    ),
    "ilist-build": (
        lambda n: (
            "<DEFINE P (N) <REPEAT ((I 0)) "
            " <COND (<G? .I 20> <RETURN T>)> <ILIST .N 7> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P %d>" % n,
        3000,
    ),
    "mapf-big": (
        lambda n: "<DEFINE P (L) <MAPF <> <FUNCTION (X) .X> .L>>",
        lambda n: "<P <ILIST %d 7>>" % n,
        4000,
    ),
    "segsplice-big": (
        lambda n: (
            "<DEFINE P (L) <REPEAT ((I 0)) <COND (<G? .I 10> <RETURN T>)> (!.L) <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P <ILIST %d 1>>" % n,
        3000,
    ),
    "assoc-scale": (
        lambda n: (
            "<DEFINE P (N) <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN T>)>"
            " <PUT <+ .I 1000000> IND .I> <SET I <+ .I 1>>>"
            " <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN T>)>"
            "  <GET <+ .I 1000000> IND> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P %d>" % n,
        1500,
    ),
    "intern-scale": (
        lambda n: (
            "<DEFINE P (N) <REPEAT ((I 0)) <COND (<G? .I .N> <RETURN T>)>"
            ' <PARSE <STRING "S" <UNPARSE .I>>> <SET I <+ .I 1>>>>'
        ),
        lambda n: "<P %d>" % n,
        1500,
    ),
    "deepbind-lval": (
        lambda n: (
            "<DEFINE DIG (D) <COND (<0? .D> <REPEAT ((I 0))"
            " <COND (<G? .I 3000> <RETURN T>)> .V <SET I <+ .I 1>>>)"
            " (T <PROG ((X 1)) <DIG <- .D 1>>>)>>"
            "<SETG V 9><SET V 9>"
        ),
        lambda n: "<DIG %d>" % (n // 40),
        800,
    ),
    "unparse-big": (
        lambda n: (
            "<DEFINE P (L) <REPEAT ((I 0)) "
            " <COND (<G? .I 5> <RETURN T>)> <UNPARSE .L> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P <ILIST %d 7>>" % n,
        2000,
    ),
    "parse-big": (
        lambda n: (
            "<DEFINE P (S) <REPEAT ((I 0)) "
            " <COND (<G? .I 5> <RETURN T>)> <PARSE .S> <SET I <+ .I 1>>>>"
        ),
        lambda n: '<P <STRING "(" <REST <UNPARSE <ILIST %d 7>> 1>>>' % n,
        1500,
    ),
    "eq-bigflat": (
        lambda n: (
            "<DEFINE P (A B) <REPEAT ((I 0)) "
            " <COND (<G? .I 20> <RETURN T>)> <=? .A .B> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P <ILIST %d 7> <ILIST %d 7>>" % (n, n),
        3000,
    ),
    "member-scale": (
        lambda n: (
            "<DEFINE P (L) <REPEAT ((I 0)) "
            " <COND (<G? .I 20> <RETURN T>)> <MEMQ NOPE .L> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P <ILIST %d 7>>" % n,
        4000,
    ),
    "flatsize-big": (
        lambda n: (
            "<DEFINE P (L) <REPEAT ((I 0)) "
            " <COND (<G? .I 5> <RETURN T>)> <FLATSIZE .L 1000000> <SET I <+ .I 1>>>>"
        ),
        lambda n: "<P <ILIST %d 7>>" % n,
        2000,
    ),
    "substruc-big": (
        lambda n: (
            "<DEFINE P (V) <REPEAT ((I 0)) "
            " <COND (<G? .I 20> <RETURN T>)> <SUBSTRUC .V 0 %d> <SET I <+ .I 1>>>>" % (n // 2)
        ),
        lambda n: "<P <IVECTOR %d 7>>" % n,
        4000,
    ),
    "topback-rested": (
        lambda n: (
            "<DEFINE P (V) <REPEAT ((I 0) (R <REST .V %d>))"
            " <COND (<G? .I 5000> <RETURN T>)> <TOP .R> <SET I <+ .I 1>>>>" % (n // 2)
        ),
        lambda n: "<P <IVECTOR %d 7>>" % n,
        4000,
    ),
}


def run(name, scale=1):
    import pymdl

    setup, call, base = PROBES[name]
    n = base * scale
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    pymdl.evaluate_str(setup(n), ip)
    t0 = time.perf_counter()
    pymdl.evaluate_str(call(n), ip)
    return time.perf_counter() - t0


def main(names):
    for nm in names or sorted(PROBES):
        try:
            t1 = min(run(nm), run(nm))
            t4 = min(run(nm, 4), run(nm, 4))
        except Exception as e:
            print("%-18s FAILED %s: %s" % (nm, type(e).__name__, str(e)[:60]))
            continue
        ratio = t4 / t1 if t1 > 0 else float("inf")
        verdict = "SUSPECT" if ratio > THRESH else "ok"
        print("%-18s n:%7.3fs  4n:%7.3fs  ratio %5.1f  %s" % (nm, t1, t4, ratio, verdict))


if __name__ == "__main__":
    main(sys.argv[1:])
