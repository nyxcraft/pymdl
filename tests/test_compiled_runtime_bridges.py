"""Compiled code that is word-for-word MDL 55's must ANSWER what the
interpreter answers -- five shapes that compiled identical and then broke
at run time, each a pymdl runtime gap rather than a codegen one
(2026-09-09):

  SB4   SUBSTRUC on a VECTOR RCALLs GIBLOK, an interpreter allocator the
        pdp10 bridge did not serve (it is IBLOCK with a GC bit)
  AS3   PUTPROP then GETPROP: the CIPUTP and CIGTPR entries were not served
  GX22  SQRT: CSQRT, SUBRTY's AC-pair convention, was not served
  QU1   a QUOTEd RSUBR parameter: eval evaluated it, so <TYPE .A> said FIX
        where MDL 55's compiled QU1 says FORM
  QU2   an "ARGS" RSUBR parameter: the forms must arrive as ONE LIST -- the
        compiled entry vector indexes on the argument count, and with the
        forms passed singly the PUSHJ @0(A) landed on itself

GHTA, added after: a returned "TUPLE" parameter that MDL 55 refuses to print
either way -- the answer to match is the ERROR.

The compiled DECL of an RSUBR carries the arglist's markers ("QUOTE",
"OPTIONAL", "ARGS", "TUPLE", "CALL"); eval._rsubr_call_args reads them the
way the era's MCALL does.  The last two cases pin that.
"""

import io
import os
import signal
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

CASES = [
    ("SB4", "<DEFINE SB4 (A) #DECL ((A) VECTOR) <SUBSTRUC .A 0 1>>", "<SB4 [1 2 3]>"),
    ("AS3", "<DEFINE AS3 (A) #DECL ((A) LIST) <PUTPROP .A FOO 1> <GETPROP .A FOO>>", "<AS3 (1 2)>"),
    ("GX22", "<DEFINE GX22 (A) #DECL ((A) FLOAT) <SQRT .A>>", "<GX22 4.0>"),
    ("QU1", "<DEFINE QU1 ('A) <TYPE .A>>", "<QU1 <+ 1 2>>"),
    ("QU2", '<DEFINE QU2 ("ARGS" A) <LENGTH .A>>', "<QU2 1 2 3>"),
    # a "TUPLE" parameter returned: its block is popped with the frame, and
    # MDL 55 prints it ILLEGAL-ARGUMENT-BLOCK compiled as well as interpreted;
    # the bridge marks a TUPLE that points above the live stack top dead
    ("GHTA", '<DEFINE GHTA ("TUPLE" T) .T>', "<GHTA 1 2>"),
    # controls that always worked: TUPLE and OPTIONAL parameters
    ("QU3", '<DEFINE QU3 (A "OPTIONAL" (B 1) (C 2)) #DECL ((A) LIST) <+ .B .C>>', "<QU3 (1)>"),
    ("GHTK", '<DEFINE GHTK ("TUPLE" T) <LENGTH .T>>', "<GHTK 1 2 3>"),
]


@pytest.fixture(scope="module")
def era_image(tmp_path_factory):
    import era_compiler as EC

    signal.signal(signal.SIGALRM, EC._alarm)
    root = str(tmp_path_factory.mktemp("era"))
    EC.stage(root)
    ip, _ = EC.load(root, verbose=False)
    return ip


def _run(ip, src, budget=300):
    from pymdl import eval as _ev
    from pymdl import unparse
    from pymdl.reader import Reader

    ip.out = io.StringIO()
    try:
        signal.alarm(budget)
        return unparse(_ev.evaluate(ip, Reader(src, ip).read()), ip)
    except Exception as exc:  # an ERROR is an answer too, and must match
        return "raised " + str(exc)[:40]
    finally:
        signal.alarm(0)


@pytest.mark.parametrize("name,defn,call", CASES)
def test_compiled_answers_as_interpreted(era_image, name, defn, call):
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    ip = era_image
    _ev.evaluate(ip, Reader(defn, ip).read())
    atom = next(
        (
            a
            for ob in getattr(ip, "oblists", {}).values()
            for a in [getattr(ob, "table", {}).get(name)]
            if a is not None and (name, a.oblist) in ip.gvals
        ),
        None,
    )
    assert atom is not None, "%s did not get defined" % name
    want = _run(ip, call)
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(600)
        _ev.apply_evaluated(ip, comp, [atom])
    finally:
        signal.alarm(0)
    assert getattr(ip.gvals.get((name, atom.oblist)), "type_name", None) == "RSUBR"
    assert _run(ip, call) == want, "%s: compiled answers differently" % name
