# Native — what still runs through the PDP-10 compatibility layer

`gap.md` tracks one axis: whether pymdl's **observables** match the era.  It is
currently empty of witnessed and latent entries, and that is a real result --
but it says nothing about the second axis, which is what this file tracks:

> how much of MDL is **natively implemented**, and how much is borrowed from
> the in-process PDP-10 emulator.

The emulator is backward compatibility -- the way era-authored artifacts
(`.nbin`, `.fbin`, SAV pure blocks) get to run at all.  It is not the
destination.  A line here is something that reaches it.

**The rule (user, 2026-08-18):** each entry gets a *pymac equivalent* -- a
native implementation -- or is *removed*, unless the docs mention it or
something the docs mention requires it.

## The measured surface

`tools/probes/pdp10census.py` wraps the emulator's production entry points and
records which tests reach them.  Full output:
`reports/2026-08-18-pdp10-dependency-census.txt`.

**98 of 811 tests (12%), in 7 files, every one about era artifacts or the
machine itself.**  `test_eval`, `test_phase*`, `test_corpus` and the Zork
tests do not appear: **ordinary MDL evaluation and Zork never reach the
emulator.**

There are six doors, and really one hot one -- `_machine_for` (2367),
`_load_block` (2361) and `execute_rsubr` (2356) are called in near-lockstep,
being the per-application machinery of a single operation.

| door | calls | what routes there | verdict |
|---|---|---|---|
| `execute_rsubr` | 2356 | applying an RSUBR whose code slot is real machine CODE | compat |
| `execute_pcode` | 477 | applying a purified RSUBR from a SAV database | compat |
| `apply_fixups` | 156 | reading an NBIN's binary portions | compat |
| `_its_call` | 115 | the ITS OS bridge; reachable only from era code | compat |
| `_machine_for`, `_load_block` | 2367 / 2361 | the above, plus DDT's view of core | compat + DDT |
| `_pdp10_m` (system.py) | -- | BLOAT-STAT's immovable/internal figures | **native work** |

## Nothing qualifies for removal

Every door is either the compatibility mission itself or doc-required:

- **Compat-only** -- `execute_rsubr`, `execute_pcode`, `apply_fixups`,
  `_its_call`.  These exist to load and run era artifacts.  Not removable, and
  not part of a pure-Python MDL either; they are the compatibility layer.
- **`ddt.py` / RDB** -- doc-mentioned (env-manual ch7.2) and required by the
  RDB package, so it stays.  It cannot get a native equivalent: its subject
  matter IS PDP-10 core -- breakpoints in memory, examine/deposit, symbols
  resolved through `squoze.tab55`.  There is no pure-Python meaning for
  "examine STACKF+3".  Machine-level by nature, kept as compatibility.
- **BLOAT-STAT** -- doc-required, and already degrades gracefully: it reads
  the Machine's code and heap regions when one exists and the era's initial
  constants otherwise.  A pure-Python end state wants a Python storage
  accounting instead.  A reporting change, not a capability one.

## The conclusion that matters

**There is nothing to disentangle.**  The emulator is not woven into the
interpreter; it is a peripheral module reached by one operation.  So the
pure-Python goal does not require REMOVING anything -- it requires ADDING a
native compilation path, so that newly compiled code is Python rather than
PDP-10 words, leaving the emulator as compatibility for era-authored code.

ch19's type surface and the emulator are separable, and that is the seam the
work sits on: `RSUBR`, `RSUBR-ENTRY`, `CODE`, `PURIFY`, `GROUP-DUMP` and
`ENTRY-LOC` are documented MDL and must stay, but **nothing in ch19 requires
the code slot to hold PDP-10 words** -- `eval.apply` already ends its RSUBR
branch with `apply_evaluated(interp, target, args)`, "ch19: via code slot".

## Open native work

- ~~A Python code slot for RSUBRs~~ -- **already exists.**  `<PYCODE>` and
  `<PYDEFINE>` (`subrs/embed.py`) install a Python callable as a genuine ch19
  RSUBR, and the engine needed no change: `eval.apply` already dispatches
  through the code slot
  (`reports/2026-08-18-round48-the-compiler-back-end-already-existed.md`).
- **The front end exists too, for a subset.**  `pymdl/pycomp.py` compiles
  constants, a self-evaluating ATOM, `.X`, `,X`, COND and calls -- 5.3x faster
  than interpreting on `<FIB 20>`, values differentially checked against the
  interpreter, and everything outside the subset REFUSED so the FUNCTION stays
  interpreted (ch5.1.1).  Still to widen, in order of value: PROG/REPEAT and
  SET (needs a local model beyond the arguments, and is where AGAIN/RETURN
  live); inlining arithmetic instead of routing every call through
  `apply_evaluated`; then wiring into `<USE "COMPILE">` with a RECORD file.
  Not wired there yet on purpose -- that interface drives the era compiler and
  both bars depend on it
  (`reports/2026-08-18-round49-the-transpiler-front-end.md`).
- **The SUBR-vs-RSUBR asymmetry for pymac PACKAGES** is separate and open: a
  pymac entry is bound as a `SUBR` (`pymaclib.define_entry`), where the era's
  compiled package gives an `RSUBR`.  `embed.py` shows the shape that would
  close it; migrating the nine packages is a decision, not a discovery, since
  some of them (SORTX) stand in for era SUBRs and should stay SUBRs.
- **A distinct type for a Python code slot.**  It reports `SUBR` where an era
  RSUBR reports `CODE`, and CHTYPE cannot bridge them -- an era CODE is
  PRIMTYPE UVECTOR of words.  A third code flavour beside `CODE` and `PCODE`
  would be idiomatic.
- **BLOAT-STAT storage accounting** in pure Python.
- **Undecided:** what `GROUP-DUMP` and `PURIFY` mean for an RSUBR whose code
  slot is a Python callable.  The era operations write and map CODE WORDS; a
  callable has none.  Needs a decision before a native compiler can claim
  ch19 parity.
- **Not native, by nature:** DDT/RDB.
