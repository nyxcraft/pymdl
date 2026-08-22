"""WHICH compiled FUNCTION broke the game?  Binary search.

`pycomp_playthrough.py` says the compiled run differs; this says which FUNCTION
is responsible.  It has found two real mis-compiles so far (a dropped OBLIST,
and a FUNCTION literal reading its caller's locals), and in both cases the
symptom was miles from the cause -- the game's own error handler catches the
error and prints a generic apology, so the transcript names nothing.

Compile a subset, play a short fixed session, compare with the
nothing-compiled baseline; halve the subset that still differs.

  PYTHONPATH=src python3 tools/probes/pycomp_bisect.py
"""
import io
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_ROOT, "src"))
sys.path.insert(0, os.path.join(_ROOT, "tools"))
sys.path.insert(0, _ROOT)

from pymdl import types as T, read                      # noqa: E402
from pymdl import eval as _ev                           # noqa: E402
from pymdl import pycomp                                # noqa: E402
from pymdl.env import MDLError                          # noqa: E402
from pymdl.subrs.builtins2 import pin_dskdate           # noqa: E402
import _zorkpath                                       # noqa: F401
from zork.versions import zork_1977                     # noqa: E402

CMDS = ["look", "S", "E", "open window", "enter", "take bottle", "take sack",
        "open sack", "inventory", "W", "take sword", "move rug",
        "open trap door", "turn on lamp", "down", "east", "score"]


def session(names):
    """Boot, compile only `names`, run CMDS, return the transcript."""
    interp, _ = zork_1977().load_zork(None, verbose=False)
    pin_dskdate(interp)               # START seeds RNG from the clock
    for n in names or ():
        fn = interp.gvals.get((n, None))
        if isinstance(fn, T.Function):
            try:
                interp.gvals[(n, None)] = pycomp.compile_function(interp, fn, n)
            except pycomp.Unsupported:
                pass
    buf = io.StringIO()
    interp.out = buf
    interp.input_lines = list(CMDS)
    try:
        _ev.evaluate(interp, read('<START "WHOUS">'))
        _ev.evaluate(interp, read("<RDCOM>"))
    except SystemExit:
        pass
    except MDLError as e:
        buf.write("\n[%s]\n" % e.message)
    return buf.getvalue()


def compilable():
    interp, _ = zork_1977().load_zork(None, verbose=False)
    out = []
    for key, val in list(interp.gvals.items()):
        n = str(key[0] if isinstance(key, tuple) else key)
        if isinstance(val, T.Function):
            try:
                pycomp.compile_function(interp, val, n)
                out.append(n)
            except pycomp.Unsupported:
                pass
    return sorted(out)


def main():
    base = session([])
    names = compilable()
    print("baseline %d chars; %d compilable FUNCTIONs" % (len(base), len(names)))
    if session(names) == base:
        print("all of them together are fine")
        return 0
    lo = list(names)
    while len(lo) > 1:
        mid = len(lo) // 2
        a, b = lo[:mid], lo[mid:]
        if session(a) != base:
            lo = a
        elif session(b) != base:
            lo = b
        else:
            # not a single culprit: an interaction, or several
            bad = [n for n in lo if session([n]) != base]
            print("no single culprit; individually bad: %s" % (bad,))
            return 1
        print("  narrowed to %d" % len(lo))
    print("\nCULPRIT: %s" % lo[0])
    print(session(lo)[-400:])
    return 1


if __name__ == "__main__":
    sys.exit(main())
