# pymdl

A from-scratch **MDL (MUDDLE)** interpreter in Python, with the concrete goal of
**running the original 1977 Zork** from MDL source.

MDL is the MIT Lisp-family language Zork/Dungeon was written in. This project
recreates the language runtime (reader, type system, evaluator, builtins) in
Python, then loads the Zork MDL source and runs it.

## Requirements

Pure Python 3 standard library — loading and playing Zork needs **no third-party
packages**. `pytest` is used for the test suite.  **Python 3.13+ is
recommended**: `SUBSTITUTE`'s miniature garbage collection (ch22.9.1) sweeps
live call-frame locals through PEP 667's write-through `f_locals`; on older
Pythons everything else sweeps and an identity morph covers the rest.

Optional: **`greenlet`** (`pip install greenlet`) enables MDL coroutines
(ch20: `RESUME`/`SUICIDE`/`BREAK-SEQ`/`1STEP`/`FREE-RUN`) via faithful cooperative
stack-swapping. It ships prebuilt wheels for Linux/macOS/Windows. Without it, the
rest of ch20 still works (`PROCESS`, `STATE`, `ME`, `MAIN`, `RESUMER`) and the
stack-swapping SUBRs raise a clear "needs greenlet" message — the game itself
uses no coroutines.

## Status

**Route B works: the interpreter loads authentic MDL Zork source and plays.**
`zork-1977-12-15` boots through to the ending; the loader also drives the
`zork-1978-01-28` and `zork-1978-04-02` source trees.

- **Interpreter** — reader, type system, printer (round-trip), evaluator,
  the SUBR/FSUBR set, `#DECL`/`GDECL`, OBLISTs, associations, locatives,
  `FUNCTION`/`MACRO`/`FSUBR`, the package system (`PACKAGE`/`ENTRY`/`USE`,
  loaded from authentic `npck` source), coroutines (ch20), and interrupts
  (ch21, polled + emulated event sources incl. IPC over Unix sockets).
- **Manual audit** — *The MDL Programming Language* (Galley & Pfister) has been
  audited chapter by chapter, ch00–24 plus all 9 appendices, against the
  implementation. See [docs/mdl/](docs/mdl/).
- **Tests** — `pytest` green (945 passed, 3 xfailed, 1 xpassed).

See also:

- [docs/PLAN.md](docs/PLAN.md) — architecture, routes, and the original build plan.
- [docs/CONTEXT.md](docs/CONTEXT.md) — decisions, findings, and conversation handoff.
- [docs/REFERENCES.md](docs/REFERENCES.md) — where the reference material lives.

## Running

```sh
# ONE-TIME SETUP: build the system library (PS:<MDLLIB> / LIBMUD;).  It is a
# build output, not a checked-in artifact -- tools/build_mdllib.py runs the
# AUTHENTIC era LUP (the Library Update Program, ch4.1.10) over the package
# sources in mdl/mudbug/ and mdl/mprog/, installing a copy of each beside a
# real .nlib/.dat pair.  Takes about 40 seconds.  pymdl RUNS without it -- USE
# falls through to the package sources -- but with it, USE resolves through
# the era's own library machinery, which is the faithful path.  The test suite
# builds it for you if it is missing.
PYTHONPATH=src python tools/build_mdllib.py

PYTHONPATH=src python -m pytest -q          # the test suite

# The ZORK CORPUS lives OUTSIDE pymdl -- pymdl is an MDL implementation, and
# Zork is a program it runs.  Default location ~/zork-archive; set PYMDL_ZORK
# to point elsewhere.  The suite carries only the slice it exercises, in
# tests/zork (the 1977-12-15 game and one save image), so `pytest` needs
# nothing external.  The dev tools reach the full corpus via tools/_zorkpath.

# play the 1977-12-15 game (interactive: omit commands=)
PYTHONPATH=src python -c "
from zork.versions import zork_1977
zork_1977().play(commands=['look', 'open mailbox', 'quit'])
"
```

## How it works, in one paragraph

`pymdl/` is the language runtime (reader → type system → evaluator → builtins →
`#DECL`). On top of it, **Route B** loads the dated MDL Zork source trees under
[src/zork/](src/zork/) (vendored from sources such as
[PDP-10/zork-1](https://github.com/PDP-10/zork-1)) in dependency order and enters
the game loop. Hand-assembled PDP-10 routines in the source are skipped on load
and supplied by per-version Python (`pymac`). Decoding the binary `.save` heap
image (Route A) is deliberately **off the critical path** because we load source.

## Reference archive

This project is driven by the MDL preservation archive at
**`/home/su-nkisseberth/muddle`** (manuals, the MDL-in-MDL interpreter, PDP-10
assembly sources, and compiled binaries). We copy in only the pieces we need;
the archive itself stays the source of truth. See [docs/REFERENCES.md](docs/REFERENCES.md).
