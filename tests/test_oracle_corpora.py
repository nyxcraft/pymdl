"""The oracle batteries, as a regression net.

`tests/data/oracle/corpus*.mdl` are 710 self-contained MDL expressions, one per
line, written to be asked of MDL 55 under apsim and of pymdl, and compared.
That comparison is what produced a lot of what the suite asserts elsewhere --
error banners, argument arities, value shapes.

BE CLEAR ABOUT WHAT THIS IS.  The era answers were never recorded form by form,
and the oracle machine is a separate project (`~/mdl/src/mdl55`), so this file
compares pymdl against ITSELF: a golden file of its own answers.  It cannot
say pymdl is RIGHT.  It says pymdl has not silently CHANGED across 710 forms
covering binding, control, mapping, aliasing and the type system -- which is
worth having, and is not the same claim.

Re-deriving the era side needs the oracle; `tools/oracle/mdl55_diff.py` drives
it.  When that runs again, these same corpora are what it asks.

To re-bless after an intended change:

    PYTHONPATH=src python tests/test_oracle_corpora.py --bless
"""
import glob
import io
import os
import sys

import pymdl
from pymdl.reader import Reader
from pymdl import eval as _ev
from pymdl.printer import unparse

DATA = os.path.join(os.path.dirname(__file__), "data", "oracle")
GOLDEN = os.path.join(DATA, "answers.golden")


def _answers():
    """(corpus, line-number, form, answer) for every form, in file order.

    One interpreter throughout, and NOT restarted after an error.  The era side
    restarts, because a real MDL drops into a listener; the corpora were
    written self-contained precisely so that either way works, and reusing one
    interpreter turns 73 seconds into under one."""
    out = []
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    for path in sorted(glob.glob(os.path.join(DATA, "corpus*.mdl"))):
        name = os.path.basename(path)
        for n, line in enumerate(open(path, encoding="latin-1"), 1):
            form = line.strip()
            if not form or form.startswith(";"):
                continue
            ip.out = io.StringIO()
            try:
                answer = unparse(_ev.evaluate(ip, Reader(form, ip).read()))
            except Exception as e:                 # the banner IS the answer
                answer = "%s: %s" % (type(e).__name__, str(e).split("\n")[0])
            out.append((name, n, form, answer))
    return out


def _render(rows):
    return "".join("%s:%d\t%s\t%s\n" % r for r in rows)


def test_the_oracle_corpora_still_answer_the_same():
    rows = _answers()
    assert len(rows) > 700, "the corpora went missing: only %d forms" % len(rows)
    got = _render(rows)
    with open(GOLDEN, encoding="latin-1") as fh:
        want = fh.read()
    if got != want:
        gl, wl = got.splitlines(), want.splitlines()
        diff = [(w, g) for w, g in zip(wl, gl) if w != g][:5]
        detail = "\n".join("  was %s\n  now %s" % d for d in diff)
        raise AssertionError(
            "%d of %d answers changed; first few:\n%s"
            % (sum(1 for w, g in zip(wl, gl) if w != g), len(wl), detail))


def test_the_run_is_deterministic():
    """Same corpora, same answers, twice -- a golden file over a run that
    wandered would be worse than none."""
    assert _render(_answers()) == _render(_answers())


if __name__ == "__main__":
    if "--bless" in sys.argv:
        with open(GOLDEN, "w", encoding="latin-1") as fh:
            fh.write(_render(_answers()))
        print("blessed %s" % GOLDEN)


def test_the_oracle_driver_can_still_find_its_pieces():
    """The oracle rots silently, because only running it touches its paths.

    It is `tests/test_mdl55_oracle.py` now, which is most of the fix -- a test
    is exercised every run, where a tool in tools/ was exercised whenever
    someone remembered.  By 2026-08-23 it had rotted three ways at once, each
    from a move made elsewhere: a hoisted `ask.py`, a demand for a locally
    BUILT interpreter when MIT's own image is vendored here, and a corpus that
    had moved to tests/data/oracle.

    What that test cannot check is the half it SKIPS on: without apsim it
    never reaches its corpus or its fallback image.  Those two are in the
    repo, so they are checked here, unconditionally.
    """
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert os.path.isfile(os.path.join(DATA, "corpus.mdl"))
    assert os.path.isfile(os.path.join(root, "tests", "data", "era", "mdl",
                                       "7005458", "mudsav", "ts.mud55"))
    # and the driver is where the suite thinks
    assert os.path.isfile(os.path.join(root, "tests",
                                       "test_mdl55_oracle.py"))
