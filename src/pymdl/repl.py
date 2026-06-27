"""A minimal READ-PRINT loop (Phase 1).

There is no evaluator yet, so each object read is simply printed back via
``unparse`` — this exercises the reader/printer round-trip interactively.  The
real READ-EVAL-PRINT listener (with LISTEN levels) arrives in Phase 2.
"""
from __future__ import annotations

import sys

from .reader import Reader, ReadError
from .printer import unparse


def run(source=None, out=sys.stdout) -> None:
    """Read every object from ``source`` (a string) or stdin, print each back."""
    text = source if source is not None else sys.stdin.read()
    reader = Reader(text)
    while not reader.at_end():
        try:
            obj = reader.read()
        except ReadError as e:
            print(f";READ-ERROR: {e}", file=out)
            return
        print(unparse(obj), file=out)


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if argv:
        for path in argv:
            with open(path, encoding="latin-1") as f:
                run(f.read())
    else:
        run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
