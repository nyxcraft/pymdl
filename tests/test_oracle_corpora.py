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

    `tools/oracle/mdl55_diff.py` asks MUDDLE 55 -- MIT's own interpreter,
    under apsim -- what an expression answers.  It is the instrument the era
    behaviour in this suite was measured with, so when it stops working the
    project loses the ability to check itself, and nothing fails to say so.

    It had rotted three ways at once by 2026-08-23, each from a move made
    elsewhere and each invisible until someone ran it:

      ask.py       the MDL 55 tree grew siblings and its tools/ was hoisted
                   a level, so `$MDL55/tools/ask.py` was not there
      the image    it wanted a locally BUILT interpreter; MIT's own release-55
                   image is vendored here now, and ask.py takes any image
      the corpus   the corpora moved to tests/data/oracle with the golden
                   answers, and the driver still defaulted to tools/oracle/

    Two of the three need nothing external, so they are checked here.  The
    third is checked when the MDL 55 tree happens to be present.
    """
    import os
    import pytest
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # the default corpus the driver reads
    assert os.path.isfile(os.path.join(DATA, "corpus.mdl"))
    # the image its no-local-build path falls back to
    assert os.path.isfile(os.path.join(root, "tests", "data", "era", "mdl",
                                       "7005458", "mudsav", "ts.mud55"))
    # and the driver's own resolution of ask.py, when there is a tree
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_mdl55_diff", os.path.join(root, "tools", "oracle", "mdl55_diff.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not os.path.isdir(mod.MDL55):
        pytest.skip("no MDL 55 source tree")
    assert os.path.isfile(os.path.join(mod._ask_dir(mod.MDL55), "ask.py")), \
        "mdl55_diff cannot find ask.py above %s" % mod.MDL55
