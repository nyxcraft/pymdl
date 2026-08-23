"""Does pymdl still answer what MUDDLE 55 answers?

MDL 55 still exists: MIT's own interpreter, booted under `pdp10-apsim`
from the release-55 image vendored for these tests.  This asks it and
pymdl the same expressions and requires that they never DISAGREE --
"ask the 55, do not reason" as an assertion rather than a habit.

It used to be tests/test_mdl55_oracle.py, run by hand.  Being run by hand
is how it rotted three ways at once without anything noticing: a moved
ask.py, a demand for a locally built interpreter, and a corpus that had
gone to tests/data/oracle.  As a test it is exercised every run.

Needs apsim, which cannot be vendored, so it SKIPS without it -- and
says which piece is missing rather than passing quietly.  Still usable
by hand for one expression:

    PYTHONPATH=src python3 tests/test_mdl55_oracle.py -e '<FIX -3.7>'
"""

import argparse
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PYMDL = os.path.dirname(HERE)
# The oracle is its own project now -- MDL 55 assembled from MIT sources --
# and it moved: ~/mdl/src/mdl55, with mdl54 and mdl56 beside it.  This said
# ~/mdl55 long after that stopped existing, which is how a driver rots: the
# path is only exercised when someone runs the oracle, and nothing else
# notices.  PYMDL_MDL55 overrides.
MDL55 = os.path.expanduser(os.environ.get("PYMDL_MDL55", "~/mdl/src/mdl55"))


def _ask_dir(root):
    """Where ask.py is, given the MDL 55 source tree.

    It has moved twice: beside the tree, then hoisted to the enclosing
    project's own tools/ when mdl54 and mdl56 arrived next to mdl55.  Rather
    than encode the current answer and rot again, walk up from the tree --
    the driver is a sibling of whichever level owns it.
    """
    d = os.path.abspath(root)
    for _ in range(4):
        cand = os.path.join(d, "tools")
        if os.path.isfile(os.path.join(cand, "ask.py")):
            return cand
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.join(root, "tools")          # for the error message


sys.path.insert(0, os.path.join(PYMDL, "src"))
sys.path.insert(0, _ask_dir(MDL55))


def era_answers(exprs, build=None):
    try:
        import ask
    except ImportError:
        raise SystemExit(
            "%s: cannot find ask.py above %s -- is the MDL 55 tree where\n"
            "  this expects it?  PYMDL_MDL55 overrides."
            % (sys.argv[0], MDL55))
    # No local build needed: ask.py takes any initialised MDL, and MIT's own
    # release-55 image is vendored here for the tests (tests/data/era).  That
    # is what makes this oracle runnable in a checkout -- apsim plus a 368 KB
    # image off the 1981 tape, rather than "first assemble MUDDLE 55".
    kw = {}
    if build is None:
        vendored = os.path.join(HERE, "data", "era", "mdl",
                                "7005458", "mudsav", "ts.mud55")
        try:
            default = ask.paths.BUILD
        except AttributeError:
            default = None
        built = (default and os.path.exists(
            os.path.join(default, "mudsys", "muddle.dump")))
        if not built and os.path.exists(vendored):
            kw["image"] = vendored
    return ask.Interpreter(build, **kw).ask(exprs)


def pymdl_answers(exprs):
    """Evaluate the same expressions in pymdl.  One interpreter for the
    whole run, matching what the era side does within a pass -- which is
    why a corpus should be self-contained."""
    from pymdl import new_interpreter, read_all, evaluate, unparse
    from pymdl.env import MDLError

    interp = new_interpreter()
    out = []
    for src in exprs:
        try:
            r = None
            # pass the interpreter: without it READ has no OBLIST path and
            # every atom comes back uninterned (the 2026-08-12 trailer rows)
            for o in read_all(src, interp):
                r = evaluate(interp, o)
            out.append((unparse(r), None))
        except MDLError as e:
            out.append((None, "%s" % e))
        except RecursionError:
            out.append((None, "recursion"))
        except Exception as e:                  # a bug, not a refusal
            out.append((None, "%s: %s" % (type(e).__name__, e)))
    return out


def show(s):
    """Make a value safe to print and possible to tell apart.  MDL prints a
    CHARACTER as a backslash and the character itself, so `<ASCII 0>' and
    `<ASCII 127>' both arrive as invisible bytes that look identical on a
    terminal and are not."""
    if s is None:
        return s
    out = []
    for ch in s:
        if ch == "\n" or (" " <= ch <= "~"):
            out.append(ch)
        else:
            out.append("\\x%02x" % ord(ch))
    return "".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-f", "--file", default=os.path.join(HERE, "data", "oracle", "corpus.mdl"))
    ap.add_argument("-e", "--expr", action="append", default=[],
                    help="evaluate this instead of a corpus")
    ap.add_argument("-b", "--build", help="the built MDL 55's disk")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="show the agreements too")
    a = ap.parse_args(argv)

    if a.expr:
        exprs = a.expr
    else:
        with open(a.file) as f:
            exprs = [l.strip() for l in f
                     if l.strip() and not l.lstrip().startswith(";")]

    era = era_answers(exprs, a.build)
    mine = pymdl_answers(exprs)

    agree = differ = both_refused = 0
    for src, e, (mv, merr) in zip(exprs, era, mine):
        ev, eerr = e.value, e.error
        if eerr and merr:
            both_refused += 1
            if a.verbose:
                print("  both refuse  %s" % src)
                print("      MDL 55  %s" % eerr.replace("\n", " ")[:90])
                print("      pymdl   %s" % merr)
            continue
        if not eerr and not merr and ev == mv:
            agree += 1
            if a.verbose:
                print("  agree        %-40s %s" % (src, show(mv)))
            continue
        differ += 1
        print("DISAGREE  %s" % src)
        print("   MDL 55  %s" % (show(ev) if not eerr
                                 else "refused: " + eerr.replace("\n", " ")[:90]))
        print("   pymdl   %s" % (show(mv) if not merr else "refused: " + merr))

    n = len(exprs)
    print("\n%d expressions: %d agree, %d both refuse, %d DISAGREE"
          % (n, agree, both_refused, differ))
    return 1 if differ else 0


# --- the test ---------------------------------------------------------------

APSIM = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")


def _why_not():
    """Which piece is missing, or None if the oracle can run."""
    if not os.path.exists(APSIM):
        return "no pdp10-apsim at %s" % APSIM
    if not os.path.isdir(MDL55):
        return "no MDL 55 tree at %s (PYMDL_MDL55 overrides)" % MDL55
    if not os.path.isfile(os.path.join(_ask_dir(MDL55), "ask.py")):
        return "cannot find ask.py above %s" % MDL55
    return None


def read_corpus(path):
    """One expression per line; blanks and `;' comments skipped."""
    with open(path) as f:
        return [l.strip() for l in f
                if l.strip() and not l.lstrip().startswith(";")]


@pytest.mark.gate
def test_pymdl_answers_what_mdl55_answers():
    """The whole corpus, both sides, no disagreements.

    A DISAGREE is the only failure: "both refuse" is agreement about an
    error, and the two error TEXTS differ on purpose (the 55 prints its
    LISTENING-AT-LEVEL banner).  What this catches is pymdl drifting from the
    era on something 122 real expressions cover.
    """
    import pytest
    why = _why_not()
    if why:
        pytest.skip("oracle unavailable: " + why)
    exprs = read_corpus(os.path.join(HERE, "data", "oracle", "corpus.mdl"))
    assert len(exprs) > 100, "the default corpus shrank: %d" % len(exprs)
    era = era_answers(exprs)
    ours = pymdl_answers(exprs)
    bad = []
    for src, e, (mv, merr) in zip(exprs, era, ours):
        if e.error and merr:
            continue                       # both refuse: agreement
        if bool(e.error) != bool(merr) or (not e.error and e.value != mv):
            bad.append("%s\n    MDL 55  %s\n    pymdl   %s"
                       % (src, e.error or e.value, merr or mv))
    assert not bad, "%d disagreements:\n  %s" % (len(bad), "\n  ".join(bad))


if __name__ == "__main__":
    sys.exit(main())
