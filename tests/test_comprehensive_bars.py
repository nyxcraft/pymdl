"""The slow bars: they MEASURE, they do not gate.

Both of these have known failures.  That is not a defect in them -- they are
asking questions whose answer is a number, and the number is only useful if
someone watches it move.  So each is a RATCHET: it fails when the number gets
worse, not when it is nonzero.

    PYTHONPATH=src python -m pytest -m comprehensive

Opt-in because they are slow: the compiled bar re-runs the whole suite with
every FUNCTION compiled (~17 min), and the era battery boots MDL 55 once per
form (~6s each).
"""

import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The compile-everything bar.  It went 51 -> 0: three clusters of
# infrastructure assumptions (a boot gate testing for a Python type, a code
# slot that could not be pickled, a call frozen against a pre-<ENTRY> oblist),
# six real mis-compiles (arity blame, DECL scope, unevaluating callees,
# segment arity, missing INTGO, double-evaluated macro arguments), nine tests
# that measure the FRAME rather than the compiler, and one harness that was
# not transparent to the compiler itself.
#
# ZERO is now the bar.  Every failure here is a regression.
COMPILED_BAR_FAILURES = 0


@pytest.mark.comprehensive
def test_the_compiled_bar_does_not_get_worse():
    """Every FUNCTION compiled, the whole suite run against it.

    `PYMDL_PYCOMPILE_ALL=1` makes DEFINE compile what it can, so any test that
    exercises MDL becomes a correctness bar for the compiler.  A refusal is
    fine -- the FUNCTION stays interpreted, which is the ch5.1.1 contract --
    so what this counts is compiled code that RUNS and answers differently.
    """
    env = dict(os.environ, PYMDL_PYCOMPILE_ALL="1", PYTHONPATH=os.path.join(ROOT, "src"))
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=no",
            "-p",
            "no:cacheprovider",
            "-m",
            "not comprehensive",
            os.path.join(ROOT, "tests"),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=3600,
    )
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    # "18 failed, 951 passed, ..." -- the token is "failed," WITH the comma,
    # which is how the first version of this read 0 for every run and
    # reported the bar as fixed.  A count parsed out of prose has to fail
    # LOUDLY when the prose does not match, never quietly return zero.
    import re

    m = re.search(r"(\d+) failed", tail)
    if m is None:
        assert re.search(r"\d+ passed", tail), "cannot read a result from the inner run:\n%s" % tail
        n = 0  # a genuinely clean run
    else:
        n = int(m.group(1))
    assert n <= COMPILED_BAR_FAILURES, "the compiled bar got worse: %d failures, was %d\n%s" % (
        n,
        COMPILED_BAR_FAILURES,
        "\n".join(ln for ln in r.stdout.splitlines() if ln.startswith("FAILED")),
    )
    if n < COMPILED_BAR_FAILURES:
        pytest.fail(
            "the compiled bar IMPROVED to %d -- lower "
            "COMPILED_BAR_FAILURES to keep the ratchet tight" % n
        )


@pytest.mark.comprehensive
def test_the_era_battery_finds_no_real_divergence():
    """A sample of the generated battery, against MUDDLE 55 itself.

    The generators emit ~720 forms and the sweep boots the era interpreter per
    form, so the whole thing is over an hour; this takes the first 60, which
    is enough to notice a drift.  Two differences are expected and are not
    divergences: the era's LISTENING level number on an error both sides
    refuse, and a SUBR the bare 55 image does not have at all.
    """
    apsim = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")
    image = os.path.expanduser("~/its/bin/mudsav/ts.mud55")
    if not (os.path.exists(apsim) and os.path.exists(image)):
        pytest.skip("no apsim (%s) or era image (%s)" % (apsim, image))
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    # dispatch is the sixth: it probes what happens BEFORE a SUBR is reached
    # (<5>, <5 1 2>, <"AB">), which the other five cannot express because they
    # all generate <NAME arg ...> with NAME a SUBR
    gens = ("errforms", "valforms", "intforms", "surplus", "surplus_all", "dispatch")
    by_gen, total = {}, 0
    for gen in gens:
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tests", "era_battery", gen + ".py")],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        ).stdout
        by_gen[gen] = [ln for ln in out.splitlines() if ln.strip()]
        total += len(by_gen[gen])
    assert total > 700, "the generators shrank: %d forms" % total
    # SAMPLE ACROSS the generators, not a prefix of their sorted union: the
    # union sorts <5> before <ABS>, so the moment dispatch was added a prefix
    # would have tested dispatch and almost nothing else -- the run even got
    # FASTER, which is what that looks like from outside.
    forms = sorted({f for gen in gens for f in by_gen[gen][:10]})
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("\n".join(forms) + "\n")
        path = fh.name
    try:
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tests", "era_battery", "errsweep.py"), path],
            capture_output=True,
            text=True,
            env=env,
            timeout=1800,
        ).stdout
    finally:
        os.unlink(path)
    assert "differ" in out, "the sweep produced nothing:\n%s" % out[-800:]
    real = [
        b
        for b in out.split("FORM ")[1:]
        if "ACTIVATE-CHARS" not in b and "NUMBER-OUT-OF-RANGE" not in b
    ]
    assert not real, "unexplained divergence:\n%s" % "\n".join(real)
