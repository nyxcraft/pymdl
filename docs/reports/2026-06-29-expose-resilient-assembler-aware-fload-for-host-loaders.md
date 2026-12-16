# Expose a resilient, assembler-aware FLOAD so host loaders don't re-implement MDL loading + asm-skipping

- **Date:** 2026-06-29
- **Reporter:** zsystem ZIL toolchain bring-up (driving ZILCH/ZAP/ZIP on pymdl)
- **Component:** `pymdl` loading surface — `subrs/spec_subrs.py` `FLOAD`,
  `pkgsys.py` `_load_resilient`, `embed.py` `load_sidecar`.
- **Type:** design / API request (not a correctness bug).

## The problem

`zsystem`'s module loader (`src/zsystem/zilch.py`, `load_module`) is much bigger than it
should be because it re-implements work that is properly the **MDL engine's** job. The
clearest case is **embedded PDP-10 assembly**. `zac.mud` (and assembly headers elsewhere)
contain hand-assembled routines bracketed `<TITLE NAME> … <END>`, with bodies like
`<HLRZ C* AB>`, `<GTJFN>`, `<PUSHJ P* ID1>`. These are MDL *assembler* syntax, not native
machine actions the interpreter can run — recognizing and consuming them is a language/
loader responsibility, but today the host carries it:

- a hard-coded **`ASM_OPS` table of ~70 PDP-10 / TOPS-20 mnemonics**
  (`MOVE PUSH JRST GTJFN OPENF …`) to spot stray assembly forms,
- explicit **`<TITLE>` … `<END>` bracket tracking** to skip a whole routine body,
- a **resilient eval loop** (`try: evaluate … except: skip`) to swallow forms the engine
  can't run,
- and a **second, parallel load path** (`read_all` vs. form-by-form) only because one of
  them gets `%` (read-eval) timing right and the other doesn't.

A host that targets an MDL interpreter should not need to know the PDP-10 instruction set,
nor re-derive FLOAD semantics, to load a stock `.mud` file.

## What pymdl already has (and why it isn't quite usable from outside)

pymdl is *most of the way there already* — the pieces exist but aren't exposed or composed
for an external driver:

1. **`pkgsys.py` `_load_resilient(interp, path)`** is almost exactly the host's loader:
   read form-by-form, resync on a parse error (`text.find("\n<", …)`), skip on an eval
   error ("header / file-machinery forms"), honor the `_SKIP` sentinel, under
   `redefine_allowed`. But it is **private**, takes only a path, and **reports nothing** —
   a caller can't learn which `<TITLE>` routines were skipped (so it can't check that a
   native stand-in exists for each).

2. **`subrs/spec_subrs.py` `FLOAD`** is public but **not resilient**: it `evaluate`s each
   form with no guard (`spec_subrs.py:499`), so the first `<HLRZ …>` aborts the whole load.
   It also `break`s on a parse error instead of resyncing. So the one public entry can't
   load a file that contains assembly.

3. **`embed.py` `load_sidecar`** already implements the *native-stand-in* mechanism: after
   FLOAD it autoloads a `<path>.py` sidecar. This is precisely what zsystem's `pymac` does
   by hand (install Python SUBRs for `DSOPEN`/`DSPRINT`/…), but via a parallel,
   hand-rolled path instead of riding pymdl's own convention.

So the host ends up re-implementing #1, working around #2, and duplicating #3.

## Requests

1. **Make the resilient loader first-class and reporting.** Expose a public
   `FLOAD`-equivalent (or `<FLOAD … >` with a resilient mode) that reads+evals form by form,
   skips forms it can't parse/evaluate, and **returns/▸reports what it skipped** — at least
   the names of `<TITLE>`-bracketed assembly routines. With that, a driver calls one engine
   function and inspects the report for stand-in coverage, instead of carrying its own loop.

2. **Recognize `<TITLE> … <END>` as an assembler block.** Skip the block as a *unit*
   (and surface the routine name), rather than relying on every embedded opcode being an
   unbound atom that happens to raise. This removes any need for an `ASM_OPS` opcode table
   on either side, and makes "this file has N assembly routines: A, B, C" a fact the engine
   reports rather than the host guesses.

3. **Document `load_sidecar` as the supported native-stand-in path.** If `<path>.py`
   sidecars are the blessed way to supply Python implementations for assembly routines,
   say so; then `zsystem.pymac` can be a sidecar pymdl discovers, not a separate install
   step — and the "which `<TITLE>` needs a stand-in" report (#1) lines up with it.

4. **Fix `%` timing in the one loader** so a single path suffices. The host keeps two paths
   only because `read_all`-then-eval defers `%` (read-eval) while form-by-form evaluates it
   at read time (ZAP's `%,ERR` needs the latter). A resilient form-by-form FLOAD is the
   correct single semantics; with it the host's dual path collapses.

## How it was hit (context)

Loading the ZIL toolchain: `zac.mud` is the one stock file that is PDP-10 assembly
(TENEX `GTJFN`/`OPENF`/`CLOSF` JSYS). The host must load it (ZAP/ZIP `<USE "ZAC">`), skip
the un-runnable bodies, and bind Python stand-ins for `DSOPEN`/`DSCLOSE`/`DSPRINT`/`DSREAD`.
Every one of those steps is something pymdl already does internally (`_load_resilient` +
`load_sidecar`) but doesn't expose, so `zsystem.zilch.load_module` grew an opcode table,
bracket tracker, resilient loop, and a parallel sidecar installer to compensate.

## The win

With (1)–(4), `zsystem`'s loader shrinks to roughly: "FLOAD these module names
resiliently; assert the engine's skipped-routine report is covered by sidecars." The
PDP-10 opcode table, the `<TITLE>`/`<END>` state machine, the dual read paths, and the
bespoke pymac installer all move into — or are subsumed by — the engine, where the MDL
assembler vocabulary belongs.

## Pointers

- Host: `zsystem/src/zsystem/zilch.py` — `ASM_OPS` (~line 67), `load_module` (~line 170,
  the `in_asm`/`TITLE`/`END` handling and dual `fload` paths), `zsystem/src/zsystem/pymac/`.
- Engine: `pymdl/src/pymdl/pkgsys.py:78` `_load_resilient`,
  `pymdl/src/pymdl/subrs/spec_subrs.py:467` `FLOAD`, `pymdl/src/pymdl/embed.py`
  `load_sidecar`.
