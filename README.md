# pymdl

An implementation of **MDL** (Muddle), MIT's Lisp-family language of 1970 to
1987, in Python: the language of the two manuals, the debugging tools and the
library system that grew up around it, and, running interpreted inside it,
the compiler and the assembler MIT wrote in MDL for MDL.  Where the era ran
machine code, pymdl carries a PDP-10 to run it on, and a Python peer for every
piece of it so that the machine can be switched off.

The book is [`docs/pymdl/`](docs/pymdl/index.md).  Start with
[What pymdl is](docs/pymdl/01-what-pymdl-is.md), then
[Running pymdl](docs/pymdl/02-running-pymdl.md) and
[Setting up](docs/pymdl/03-setting-up.md).  The two era manuals it is built
from are vendored beside it, [`docs/mdl/`](docs/mdl/index.md) and
[`docs/mdl-environment/`](docs/mdl-environment/index.md); until a chapter of
the book is written, the manual chapter it descends from is the text to read.

## Running

Python 3 standard library only (3.13 or later recommended); `greenlet` is
optional and enables the coroutine SUBRs.

```sh
PYTHONPATH=src python tools/build_mdllib.py   # once: build the system library (~40 s)
PYTHONPATH=src python -m pymdl.repl           # the listener; ESC evaluates
echo '<+ 1 2>' | PYTHONPATH=src python -m pymdl.repl
PYTHONPATH=src python -m pytest -q            # the test suite
```

`demo/` holds four era programs that load, compile and run -- DOCTOR, the MDL
ELIZA, among them; its README says how.

## What is where

| | |
|---|---|
| `src/pymdl/` | the interpreter: reader, types, evaluator, the built-ins, the package system, the emulator |
| `src/pymdl/mdl/` | the era's MDL, byte for byte with provenance in `MANIFEST.tsv`: the MUDBUG tools, the library system, MIT's compiler (`compil/`, departures in its `CHANGES.md`), the library packages |
| `src/pymdl/pymac/` | this machine's code for the era's compiled code |
| `docs/pymdl/` | the book; `docs/mdl/`, `docs/mdl-environment/` the manuals it reproduces |
| `tests/` | the suite, including the manuals' worked examples, the era batteries measured on MDL 55, the compiler gate |
| `tools/` | the build steps and the measuring instruments (`tools/README.md`) |
| `demo/` | the demos |

Outside the repository: the MIT tape archive the tools measure against
(`PYMDL_ERA_CORPUS`, default `~/mdl-1971-1987`), the apsim simulator that runs
the real MDL 55 for the questions the manuals do not answer, and Zork, which is
a program pymdl runs and lives in its own repository.

## How it is checked

The manuals' worked examples and this book's examples run in the test suite.
Where the text is silent, MDL 55 itself is asked, under apsim, and the answer
becomes a test.  MIT's compiler, running interpreted here, compiles 640 test
shapes to the same machine words MDL 55 compiles them to, all but five, and
compiles every function of its own source, of the library's and of the
debugging tools'.
