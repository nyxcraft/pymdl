# The pymdl book

MDL, as pymdl has it: the language of *The MDL Programming Language* (Galley &
Pfister, 1979) and the environment of *The MDL Programming Environment*
(Lebling, 1980), reproduced and rewritten around the implementation that runs
today, and then the parts no era manual could describe.  [PLAN.md](PLAN.md) is
the plan and the progress record.

All 38 chapters and 7 appendices are drafted.  Every fenced `mdl` example in
them is run as a test against a fresh interpreter by
[`tests/test_book_examples.py`](../../tests/test_book_examples.py), so an answer
printed here is an answer pymdl gives; a block marked `mdl-x` is shown but not
run.  The vendored manuals this book reproduces remain beside it as the sources
and the final authority on what they said: [docs/mdl](../mdl/index.md) and
[docs/mdl-environment](../mdl-environment/index.md).  [Appendix
E](appendix-e-measured.md) is where the differences from MDL 55 and the
discoveries about it are listed together, and [appendix
G](appendix-g-references.md) is the provenance.

## Part I -- pymdl

| # | chapter | file | status |
|---|---|---|---|
| 1 | What pymdl is | [`01-what-pymdl-is.md`](01-what-pymdl-is.md) | drafted |
| 2 | Running pymdl | [`02-running-pymdl.md`](02-running-pymdl.md) | drafted |
| 3 | Setting up | [`03-setting-up.md`](03-setting-up.md) | drafted |

## Part II -- the language, as pymdl has it

| # | chapter | file | from | status |
|---|---|---|---|---|
| 4 | Basic introduction | [`04-basic-introduction.md`](04-basic-introduction.md) | [M1](../mdl/01-basic-introduction.md) | drafted |
| 5 | Read, evaluate, print | [`05-read-evaluate-print.md`](05-read-evaluate-print.md) | [M2](../mdl/02-read-evaluate-print.md) | drafted |
| 6 | Built-in functions | [`06-built-in-functions.md`](06-built-in-functions.md) | [M3](../mdl/03-built-in-functions.md) | drafted |
| 7 | Values of atoms | [`07-values-of-atoms.md`](07-values-of-atoms.md) | [M4](../mdl/04-values-of-atoms.md) | drafted |
| 8 | Simple functions | [`08-simple-functions.md`](08-simple-functions.md) | [M5](../mdl/05-simple-functions.md) | drafted |
| 9 | Data types | [`09-data-types.md`](09-data-types.md) | [M6](../mdl/06-data-types.md) | drafted |
| 10 | Structured objects | [`10-structured-objects.md`](10-structured-objects.md) | [M7](../mdl/07-structured-objects.md) | drafted |
| 11 | Truth | [`11-truth.md`](11-truth.md) | [M8](../mdl/08-truth.md) | drafted |
| 12 | Functions | [`12-functions.md`](12-functions.md) | [M9](../mdl/09-functions.md) | drafted |
| 13 | Looping | [`13-looping.md`](13-looping.md) | [M10](../mdl/10-looping.md) | drafted |
| 14 | Input/output | [`14-input-output.md`](14-input-output.md) | [M11](../mdl/11-input-output.md) | drafted |
| 15 | Locatives | [`15-locatives.md`](15-locatives.md) | [M12](../mdl/12-locatives.md) | drafted |
| 16 | Association (properties) | [`16-association-properties.md`](16-association-properties.md) | [M13](../mdl/13-association-properties.md) | drafted |
| 17 | Data-type declarations | [`17-data-type-declarations.md`](17-data-type-declarations.md) | [M14](../mdl/14-data-type-declarations.md) | drafted |
| 18 | Lexical blocking | [`18-lexical-blocking.md`](18-lexical-blocking.md) | [M15](../mdl/15-lexical-blocking.md) | drafted |
| 19 | Errors, frames, etc. | [`19-errors-frames-etc.md`](19-errors-frames-etc.md) | [M16](../mdl/16-errors-frames-etc.md) | drafted |
| 20 | Macro-operations | [`20-macro-operations.md`](20-macro-operations.md) | [M17](../mdl/17-macro-operations.md) | drafted |
| 21 | Machine words and bits | [`21-machine-words-and-bits.md`](21-machine-words-and-bits.md) | [M18](../mdl/18-machine-words-and-bits.md) | drafted |
| 22 | Coroutines | [`22-coroutines.md`](22-coroutines.md) | [M20](../mdl/20-coroutines.md) | drafted |
| 23 | Interrupts | [`23-interrupts.md`](23-interrupts.md) | [M21](../mdl/21-interrupts.md) | drafted |
| 24 | Storage management | [`24-storage-management.md`](24-storage-management.md) | [M22](../mdl/22-storage-management.md) | drafted |
| 25 | MDL as a system process | [`25-mdl-as-a-system-process.md`](25-mdl-as-a-system-process.md) | [M23](../mdl/23-mdl-as-a-system-process.md) | drafted |
| 26 | Efficiency and tastefulness | [`26-efficiency-and-tastefulness.md`](26-efficiency-and-tastefulness.md) | [M24](../mdl/24-efficiency-and-tastefulness.md) | drafted |

## Part III -- the programming environment

| # | chapter | file | from | status |
|---|---|---|---|---|
| 27 | Overview | [`27-overview.md`](27-overview.md) | [E1](../mdl-environment/01-overview.md) | drafted |
| 28 | The package system | [`28-package-system.md`](28-package-system.md) | [E2](../mdl-environment/02-package-system.md) | drafted |
| 29 | Program writing and debugging | [`29-program-writing-debugging.md`](29-program-writing-debugging.md) | [E3](../mdl-environment/03-program-writing-debugging.md) | drafted |
| 30 | The library system | [`30-library-system.md`](30-library-system.md) | [E4](../mdl-environment/04-library-system.md) | drafted |
| 31 | Making it run faster | [`31-making-it-run-faster.md`](31-making-it-run-faster.md) | [E6](../mdl-environment/06-making-it-run-faster.md) | drafted |
| 32 | Informational aids | [`32-informational-aids.md`](32-informational-aids.md) | [E8](../mdl-environment/08-informational-aids.md) | drafted |

## Part IV -- compiled code, the machine, and the era

| # | chapter | file | from | status |
|---|---|---|---|---|
| 33 | Compiled programs and their files | [`33-compiled-programs.md`](33-compiled-programs.md) | [M19](../mdl/19-compiled-programs.md) | drafted |
| 34 | The compilers | [`34-the-compilers.md`](34-the-compilers.md) | [E5](../mdl-environment/05-compiler.md) | drafted |
| 35 | The assembler | [`35-the-assembler.md`](35-the-assembler.md) | [E7](../mdl-environment/07-assembler.md) | drafted |
| 36 | The PDP-10 inside | [`36-the-pdp10-inside.md`](36-the-pdp10-inside.md) | -- | drafted |
| 37 | Asking the era | [`37-asking-the-era.md`](37-asking-the-era.md) | -- | drafted |
| 38 | Era artifacts | [`38-era-artifacts.md`](38-era-artifacts.md) | -- | drafted |

## Appendices

| # | appendix | file | status |
|---|---|---|---|
| A | The SUBRs and FSUBRs | [`appendix-a-subrs.md`](appendix-a-subrs.md) | generated |
| B | The TYPEs | [`appendix-b-types.md`](appendix-b-types.md) | generated |
| C | The error names | [`appendix-c-errors.md`](appendix-c-errors.md) | generated |
| D | Knobs and initial settings | [`appendix-d-knobs.md`](appendix-d-knobs.md) | drafted |
| E | Measured differences and discoveries | [`appendix-e-measured.md`](appendix-e-measured.md) | drafted |
| F | Glossary | [`appendix-f-glossary.md`](appendix-f-glossary.md) | drafted |
| G | References and provenance | [`appendix-g-references.md`](appendix-g-references.md) | drafted |

Working files: [PLAN.md](PLAN.md), [harvest.md](harvest.md).
