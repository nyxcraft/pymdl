# The pymdl book -- plan

This is the original drafting plan and progress record. The first draft is
complete; [EDITING.md](EDITING.md) records the subsequent editorial review.
Statements below about work not yet begun describe the planning stage.

**Current editorial direction (2026-09-11):** the book stands on its own and
includes all material from both source books. Attribution and source notes
belong in the introduction and appendix G, rather than at every chapter
opening. This supersedes the per-chapter Source-note convention below.

pymdl has two vendored manuals and no documentation of its own.  *The MDL
Programming Language* (Galley & Pfister, 1979; `docs/mdl/`) and *The MDL
Programming Environment* (Lebling, 1980; `docs/mdl-environment/`) are the
specification pymdl was checked against, chapter by chapter, and they stay as
they are: audited transcriptions, the authority when a question of era
behaviour comes up.  What is missing is the book about the system that exists
now -- one that starts from pymdl, uses the two manuals as its sources, and
ends with the parts no era manual could describe: a PDP-10 inside a Python
interpreter, MIT's compiler running interpreted, the assembler reassembling
lost code.

This file is the plan and the progress record for writing it.  The book lives
beside it, in `docs/pymdl/`, one Markdown file per chapter, `index.md` as the
table of contents.

## Decisions to take before chapter 1 is written

1. **Reproduce.**  (Decided 2026-09-10.)  The book carries the manuals' text
   in full, rewritten in a pymdl-first voice: what the era's sentence says
   about MDL is kept where pymdl does the same, restated where pymdl differs,
   and every restatement is marked (the environment manual's own convention:
   ~~the era's words~~ followed by the correction, or a **Measured** box).
   So a reader has one book, not a book and two manuals.  `docs/mdl/` and
   `docs/mdl-environment/` stay untouched as the SOURCES -- the audited
   transcriptions the book's text is derived from and diffed against -- and
   the book's front matter credits them as its basis.  The cost is size: Part
   II alone is the 560 KB of the language manual, edited; the order of work
   below puts it after the parts that exist nowhere else.

2. **Every claim is a measurement or a test.**  Where pymdl and MDL 55 differ,
   the book says so with the date it was measured and the test that pins it,
   in the style the source comments already use ("MDL 55, measured
   2026-09-10: ...").  Where a facility is pymdl's own (pymac, pycomp, the
   file root), the book says that too.  No "should", no "probably".

3. **The examples are tests.**  Every `<form>` / result pair the book shows
   is run by `tests/test_book_examples.py`, the way `test_manual_examples.py`
   runs the manual's.  A chapter's examples live in fenced blocks it can
   parse; an example that stops passing fails the suite, not the reader.

4. **Two generated appendices, never hand-maintained.**  The SUBR catalogue
   and the error-name table come out of the registry (`subrs/registry.py`,
   `errnames.py`) through `tools/book_gen.py`, so they cannot drift from the
   code.  Generated files say so in their first line and are checked in.

5. **Attribution.**  (Decided 2026-09-10.)  The source material is free
   academic work -- MIT LCS documents of 1979-80, republished by
   preservationists.  The introduction says what the book is built from, and
   Appendix G carries the citations (both manuals, their authors, the
   transcriptions the text descends from).  That is sufficient; chapters do
   not carry attribution lines.  The vendored originals remain in the tree,
   so the derivation is always checkable.

6. **At least as complete as the originals, and more where the work found
   more.**  (Decided 2026-09-10.)  Nothing the manuals cover is dropped or
   summarised away: every section of both is reproduced (decision 1), every
   facility described.  On top of that the book records what this project
   found that the manuals never said -- how MDL 55 actually behaves where the
   text is silent or wrong, measured on the machine: REMOVE makes the next
   bare read a new atom; FLOAD leaves INCHAN on the terminal while forms are
   evaluated but on the file while they are read; READCHR sees the ESC that
   activated the line; an FLOAD that errors leaves its PACKAGE binding in
   place; the compiler's own bugs (BOOL-AN's empty AND), and so on.  These
   go in **Found along the way** boxes at the section they belong to, with
   the measurement and the test, and Appendix E gathers them all.  The
   sources to harvest are already in the tree: `compil/CHANGES.md`, the
   "MDL 55, measured" comments in `src/`, the tests' docstrings, the tools'
   docstrings (era_selfhost's running log above all), and the commit
   messages.  Harvesting them is a work item below, done before Part II is
   drafted so nothing is lost when the manual text is rewritten.

7. **Plain Markdown, no build step.**  GitHub renders it; the repo's other
   docs are the same.  A generator (mdBook, Sphinx) can be added later from
   the same files if a site is wanted; nothing in the writing depends on it.

## Conventions, per chapter

- A one-line **Source** note under the title, as a cross-reference only:
  which manual chapter the text descends from and which src modules the
  chapter rests on.  Attribution lives in the introduction and Appendix G.
- Reproduced era text keeps the manual's section numbering as the book's
  subsections (`## 11.7.2 FLOAD`), so a diff against `docs/mdl/` is a diff of
  the same sections.  A restated sentence shows the era's words struck
  through and the correction after them; a removed passage (a facility pymdl
  does not have) is replaced by one line saying so and why.
- **Measured** callouts as blockquotes: `> **Measured, MDL 55, 2026-09-10.**
  ...` with the test name.
- **pymdl's own** callouts the same way, for what the era never had.
- **Found along the way** callouts the same way, for what the project
  measured that the manuals do not say (decision 6); each names its test.
- Forms and results in fenced blocks marked `mdl`, results after `⇒`, one
  example per line pair, so `test_book_examples.py` can run them.
- File, tool and knob names in backticks; era file names in their ITS
  spelling (`MUDSAV;TS MUD55`) when that is what the code accepts.
- The writing rules the project already follows: short sentences, no
  hedging, a table or a list for parallel facts, prose for argument.

## The book

Four parts, thirty-eight chapters, seven appendices.  Each row: what the
chapter covers; where its material is today (manual chapters `M`, environment
chapters `E`, src modules, tools); its status.

### Part I -- pymdl

| # | chapter | covers | sources | status |
|---|---|---|---|---|
| 1 | What pymdl is | an MDL 55/105 superset in Python; the era archive it is checked against; what is and is not in this repository (Zork is `~/zork-mdl`'s); how the manuals and this book relate; the pymac peer doctrine in one paragraph | README, memory notes, M0, E1 | drafted |
| 2 | Running pymdl | `python -m pymdl.repl`, files as arguments, the tty listener and ESC activation versus piped input, `MUDDLE INIT`, the file root and how ITS file names map onto it, `--random`; the four demos as a first session | `repl.py`, `channels.py`, `demo/` | drafted |
| 3 | Setting up | Python version, greenlet, the system library build and why it is a build output, `PYMDL_*` knobs (the table is Appendix D), the two personalities (`,MUDDLE` 55 and 105, `PYMDL_OS`), the optional era corpus and what needs it | `tools/build_mdllib.py`, `pkgsys.py`, `registry.py` | drafted |

### Part II -- the language, as pymdl has it

One book chapter per manual chapter, the manual's text reproduced and
rewritten pymdl-first (decision 1), with the measured differences in place.
Chapter 19 of the manual, compiled programs, moves to Part IV where its
subject is developed.  These are the largest chapters; the manual serves the
reader until each is drafted.

| # | chapter | from | pymdl material to add | status |
|---|---|---|---|---|
| 4 | Basic introduction | M1 | how to type at pymdl's listener; ESC and newline | drafted |
| 5 | Read, evaluate, print | M2 | the REPL's forms; `--random`; piped input | drafted |
| 6 | Built-in functions | M3 | the registry; argument checks as the 55 makes them | drafted |
| 7 | Values of atoms | M4 | cells keyed by atom identity (measured) | drafted |
| 8 | Simple functions | M5 | -- | drafted |
| 9 | Data types | M6 | NEWTYPE and the era type codes the bridge uses | drafted |
| 10 | Structured objects | M7 | cons-list semantics; REST/CHTYPE sharing (measured) | drafted |
| 11 | Truth | M8 | -- | drafted |
| 12 | Functions | M9 | parameter kinds as pymdl binds them | drafted |
| 13 | Looping | M10 | -- | drafted |
| 14 | Input/output | M11 | the file root and ITS names; FLOAD and INCHAN (measured); READCHR on the terminal; SAVE/RESTORE, parked saves, GC-DUMP | drafted |
| 15 | Locatives | M12 | -- | drafted |
| 16 | Association (properties) | M13 | PUT/GET fallbacks | drafted |
| 17 | Data-type declarations | M14 | DECL-CHECK; what the interpreter checks and when | drafted |
| 18 | Lexical blocking | M15 | INSERT/REMOVE identity (measured); see ch28 for E2 | drafted |
| 19 | Errors, frames, etc. | M16 | the handler measured against MDL 55; error names | drafted |
| 20 | Macro-operations | M17 | `%` and `%%` in files (measured) | drafted |
| 21 | Machine words and bits | M18 | the 36-bit WORD; f36 floats | drafted |
| 22 | Coroutines | M20 | greenlet, and what works without it | drafted |
| 23 | Interrupts | M21 | polled and emulated sources; IPC over Unix sockets | drafted |
| 24 | Storage management | M22 | the collector as pymdl models it; BLOAT; PURIFY and PURE? | drafted |
| 25 | MDL as a system process | M23 | what an OS-less pymdl does with each facility | drafted |
| 26 | Efficiency and tastefulness | M24 | what costs what here; the benchmarks; the native compiler | drafted |

### Part III -- the programming environment

One book chapter per environment-manual chapter, reproduced pymdl-first.
E5 (the compiler) and E7 (the assembler) are reproduced inside Part IV's
chapters on the same subjects.

| # | chapter | from | pymdl material to add | status |
|---|---|---|---|---|
| 27 | Overview | E1 | the vendored tools tree; what runs here | drafted |
| 28 | The package system | E2 | E2 reproduced in full; ch18 carries M15 (OBLISTs) that it builds on | drafted |
| 29 | Program writing and debugging | E3, E7.2 | loading the MUDBUG tools; the mini-DDT over the emulator | drafted |
| 30 | The library system | E4 | the shipped library build; the era's LUP as the maintainer; the pure-mapping library; pymac packages | drafted |
| 31 | Making it run faster | E6 | which advice still applies; TEMPLATEs | drafted |
| 32 | Informational aids | E8 | MUDCOM, MUDINQ as vendored | drafted |

### Part IV -- compiled code, the machine, and the era

The chapters no era manual has, plus the two environment chapters whose
subjects they develop.  Most of this text exists today as module docstrings
and CHANGES.md; the work is arrangement, not discovery.

| # | chapter | covers | sources | status |
|---|---|---|---|---|
| 33 | Compiled programs and their files | M19 reproduced, then: PCODE, fixups and GLUE bits as data pymdl understands; NBIN and FBIN; the pure-code database; how a compiled call site is dispatched; pymac overrides at the apply boundary | M19, E5.3, `rsubrs.py`, `eval.py`, `nlibdb.py` | drafted |
| 34 | The compilers | E5 reproduced, then the two compilers pymdl has: the native one (COMPILE, FILE-COMPILE, PYCOMPILE, the object file, what it refuses and why, the compile-mode gate, embedding Python) and MIT's own running interpreted (`era_compiler.py`, four configurations, the oracle's 640 shapes word for word against MDL 55, the self-host results, `compil/CHANGES.md` as the record of repairs and era bugs fixed) | E5, `pycomp.py`, `pymac/compile.py`, `embed.py`, `tools/era_*.py`, `compil/CHANGES.md` | drafted |
| 35 | The assembler | E7 reproduced, then CODING's FILE-ASSEMBLE running interpreted; the assembler language; the reconstructions (WOFCH, POPWR2) and the era source reassembled (ATOSQ), verified word for word; SUBRFY, UNASSM, GLUE | E7, `mdllib/coding.mud`, `compil/wofch.mud`, `tests/test_assembler_reconstructions.py` | drafted |
| 36 | The PDP-10 inside | the emulator and why it exists; the marshal bridge (type words, TP/TB, MCALL, FINIS); the ITS .CALL layer; symbol tables; running an era binary; `PYMDL_NO_PDP10` and what still needs the machine | `pdp10.py`, `pdp10_its.py`, `pdp10_word.py`, `squoze.py`, `pymac/syms55.py`, `tools/callscan.py` | drafted |
| 37 | Asking the era | `era_session.py` and the measurement discipline: how a difference is measured on MDL 55, recorded, pinned by a test, and written into this book | `tools/era_session.py`, the `Measured` boxes | drafted |
| 38 | Era artifacts | SAVE images (`mdlsave.py`), GC-DUMP files, the evacuated 36-bit format, `tests/data/era` and its verification against the archive | `mdlsave.py`, `its36.py`, `gcdump.py`, `tools/vendor_era_data.py` | drafted |

### Appendices

| # | appendix | covers | how | status |
|---|---|---|---|---|
| A | SUBR catalogue | every built-in with the manual's Appendix 2 entry reproduced and pymdl's kind, module, docstring and argument-check status; the manual's 275 all have builtins | generated from the registry | generated |
| B | Types | the built-in TYPEs and PRIMTYPEs, with the era type codes the bridge uses | App.3 + `pdp10._TYPE_CODES`; generated | generated |
| C | Error names | the ERRORS oblist | generated from `errnames.py` | generated |
| D | Knobs and initial settings | every `PYMDL_*` and `EC_*` variable with its meaning and default; App.5's initial settings as pymdl has them | hand-written from the code (35 knobs today) | drafted |
| E | Measured differences and discoveries | one table of everything pymdl deliberately does differently from MDL 55, and everything it found about MDL 55 that the manuals do not say, each with the measurement and the test -- the only place these are listed together | hand-written from the harvest (below) and the callouts | drafted |
| F | Glossary | SNAME, ITS file names, squoze, fbin/nbin, PCODE, GLUE, pymac, the personalities | hand-written | drafted |
| G | References and provenance | the citations for the two manuals and their transcriptions; the archives, the vendored trees, `MANIFEST.tsv`, the CHANGES.md files | hand-written | drafted |

## Tooling to build first

| piece | why | status |
|---|---|---|
| `docs/pymdl/index.md` | the table of contents; the first thing to exist | done |
| `tests/test_book_examples.py` | runs every `mdl` fenced example in `docs/pymdl/*.md` against a fresh interpreter (`⇒` pairs); the manual-examples test generalised so the book cannot rot | done |
| `tools/book_gen.py` | writes appendices A, B, C from the registry, the type table and the error names; `--check` for CI | done (A: 349 builtins against 275 manual entries, every manual entry has one; B: 474 types; C: the ERRORS oblist) |
| `docs/pymdl/harvest.md` | the discoveries gathered from `compil/CHANGES.md`, the "measured" comments in `src/` (`grep -rn "measured 2026" src tools tests`), test docstrings, tool docstrings and commit messages, each tagged with the manual section it belongs to; the raw material for the Found-along-the-way boxes and Appendix E; a working file, not a chapter | done (341 hits, 19 CHANGES sections, 59 commits) |
| README rewrite | the README still describes the Zork-first project and links three docs that do not exist (`docs/PLAN.md`, `CONTEXT.md`, `REFERENCES.md`); it becomes the book's front door | done |

## Order of work

1. Tooling: `index.md`, the example runner, the generator.  Small, and every
   chapter after it lands with its examples checked.  Then the harvest
   (`harvest.md`), so every discovery has a home before any chapter that
   would carry it is written.
2. Part I (chapters 1-3) and the README.  The shortest path to a reader who
   can run the thing.
3. Part IV (chapters 33-38).  The material is freshest and lives only in
   docstrings and commit messages today; it is also what no other document
   covers.
4. Part III (chapters 27-32).
5. Part II (chapters 4-26): the language manual reproduced and rewritten,
   one chapter at a time in the manual's order.  The largest part by far,
   and the reader has the vendored manual meanwhile.
6. Appendices D-G by hand; A-C are generated in step 1 and regenerated at
   the end.

Each chapter is a commit: text, its examples passing, its "Source" and
"Measured" notes in place, and this table's status moved to `drafted`.  A
chapter is `reviewed` when its claims have been read against the code by a
second pass, `done` when nothing in it is unmeasured.

**Status, 2026-09-10: the first draft is complete.**  All 38 chapters and all 7
appendices are `drafted`; 323 example blocks run green; every `chapter N` and
`section N.M` cross-reference resolves to a chapter that exists and a heading
that exists.  Nothing is `reviewed` yet, and that is the next pass: reading each
chapter's claims against the code rather than against the manual.  Writing the
draft found and fixed the engine defects listed in appendix E's section E.3.4,
each with a test.

## What this plan does not do

- It does not touch `docs/mdl/` or `docs/mdl-environment/`.  They remain the
  audited transcriptions and the book's sources.
- It does not decide a publishing toolchain.
- It does not promise a schedule.  The order above is the order; the sizes
  are in the table.
