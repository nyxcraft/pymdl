"""A READ-EVAL-PRINT loop (Phase 2).

Reads objects from a string or stdin, evaluates each, and prints the result.
MDL errors are reported and evaluation of the remaining input continues (a
simplified stand-in for real LISTEN levels, which arrive later).
"""
from __future__ import annotations

import sys

from .reader import Reader, ReadError
from .printer import unparse
from .env import MDLError
from . import new_interpreter, evaluate


def run(source=None, out=sys.stdout, interp=None) -> None:
    text = source if source is not None else sys.stdin.read()
    interp = interp or new_interpreter()
    interp.out = out
    reader = Reader(text)
    while not reader.at_end():
        try:
            obj = reader.read()
        except ReadError as e:
            print(f";READ-ERROR: {e}", file=out)
            return
        try:
            print(unparse(evaluate(interp, obj)), file=out)
        except MDLError as e:
            irr = " ".join(unparse(i) for i in e.irritants)
            print(f";ERROR: {e.message}{(' ' + irr) if irr else ''}", file=out)


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    interp = new_interpreter()
    if argv:
        for path in argv:
            with open(path, encoding="latin-1") as f:
                run(f.read(), interp=interp)
    else:
        run(interp=interp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
