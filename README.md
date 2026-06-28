# pymdl

A from-scratch **MDL (MUDDLE)** interpreter in Python, with the concrete goal of
**running the original 1977 Zork** from MDL source.

MDL is the MIT Lisp-family language Zork/Dungeon was written in. This project
recreates the language runtime (reader, type system, evaluator, builtins) in
Python, then loads the Zork MDL source and runs it.

## Requirements

Pure Python 3 standard library — loading and playing Zork needs **no third-party
packages**. `pytest` is used for the test suite.

Optional: **`greenlet`** (`pip install greenlet`) enables MDL coroutines
(ch20: `RESUME`/`SUICIDE`/`BREAK-SEQ`/`1STEP`/`FREE-RUN`) via faithful cooperative
stack-swapping. It ships prebuilt wheels for Linux/macOS/Windows. Without it, the
rest of ch20 still works (`PROCESS`, `STATE`, `ME`, `MAIN`, `RESUMER`) and the
stack-swapping SUBRs raise a clear "needs greenlet" message — the game itself
uses no coroutines.

## Status

Planning complete; implementation not started. See:

- [docs/PLAN.md](docs/PLAN.md) — full architecture, routes, and phased build plan.
- [docs/CONTEXT.md](docs/CONTEXT.md) — decisions, findings, and conversation handoff.
- [docs/REFERENCES.md](docs/REFERENCES.md) — where the reference material lives.

## Plan in one paragraph

Build `pymdl/` (reader → type system → evaluator → builtins → `#DECL`), then
**Route B**: `FLOAD` the 1977 MDL Zork source from
[PDP-10/zork-1](https://github.com/PDP-10/zork-1) in dependency order
(`defs → rooms → dung → act1/2/3 → np → makstr`) and enter the game loop. A
PDP-10 emulator running the archive's `mdl104.exe` serves as the behavioral
oracle to diff against. The hardest task — decoding the binary `.save` heap
image — is deliberately **off the critical path** because we load source.

## Reference archive

This project is driven by the MDL preservation archive at
**`/home/su-nkisseberth/muddle`** (manuals, the MDL-in-MDL interpreter, PDP-10
assembly sources, and compiled binaries). We copy in only the pieces we need;
the archive itself stays the source of truth. See [docs/REFERENCES.md](docs/REFERENCES.md).

## Next action

Execute **Phase 0** (feasibility spike): clone `zork-1`, scan it for the exact
SUBR/FSUBR set and file load order, and stand up the emulator oracle.
