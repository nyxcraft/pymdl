# Open work — the one list

An index, not a description: each item points at the file that holds the
evidence.  Duplicating the detail here would give it two homes and one of
them would go stale.

- **Functional differences from the era** live in
  `mdl-environment/gap.md`, and ONLY current ones -- a closure is deleted
  from it, not annotated, because the history is in `reports/` and in the
  commits.
- **What still runs on the PDP-10 compatibility layer instead of natively**
  lives in `mdl-environment/native.md`.
- Everything below has no other home.

## Witnessed gaps (detail in `mdl-environment/gap.md`)

1. **SUBRFY's leftover glue skip.**  Settled as far as evidence goes: the
   cause is one extra `<SET GLUE-BITS <REST ...>>` per internal entry, and the
   era's own compiled UNRELATE does NOT carry it -- measured both ways, with
   an IENTS sweep to prove the argument is live (`tests/test_mudbug.py`).
   MIT's tool worked; the surviving source is not what MIT compiled.  We keep
   the era bug, as instructed, so the tool stays broken here.  Closing it
   would mean writing the correction as pymdl's own, which is a decision, not
   a discovery.

2. **MAT rejects `/X` and `/F`.**  ch8.2.1 documents them; no preserved tape
   implements them, so the manual describes a later revision.  Closing means
   writing them as pymdl's own extension -- and deciding what the XGP is.

## Native compiler (detail in `mdl-environment/native.md`)

5. **Divergences when compiled code RUNS: 26 on the compile-everything bar**
   (`PYMDL_PYCOMPILE_ALL=1`), down from 51.  Three clusters closed:
   - the whole PACKAGE "L" missing whenever `USE` was compiled -- a boot gate
     in `pkgsys` testing for a Python `T.Function`, not a compiler bug;
   - every SAVE dying because a compiled code slot could not be pickled -- it
     travels as its recipe now;
   - a compiled call frozen against the oblist the callee had at compile
     time, which `<ENTRY>` then re-homed.  That one WAS a compiler bug.
   The remaining 26 are unexamined, and at least one is the accepted
   OPAQUE-CODE-ACTIVE divergence rather than a fault.

6. **`GROUP-DUMP` / `PURIFY` for a Python code slot is undecided.**  The era
   operations write and map code WORDS; a callable has none.  Blocks any
   claim of ch19 parity for natively compiled code.
7. **pycomp is not wired into `<USE "COMPILE">`.**  Deliberate: that
   interface drives the era compiler and both bars depend on it, so the two
   paths need a way to coexist first.
8. Smaller, each with a number already attached: SPECIAL binding (~13
   FUNCTIONs, 3.4% of mdllib), the SUBR-vs-RSUBR asymmetry for pymac
   packages, a third code flavour beside `CODE` and `PCODE`, BLOAT-STAT
   accounting in pure Python.

## Provenance

9. **Seven files in `src/pymdl/mdl/MANIFEST.tsv` have no tape behind them.**
   `mudbug/coding.mud` and `mudbug/glue.mud` are UNRECORDED -- nothing in the
   archive matches them, even whitespace-normalised.  Five are pymdl STAND-INs
   whose contracts were transcribed from decoded originals rather than being
   era text: `mprog/datime.mud`, `mprog/dow.mud`, `mprog/lsrtns.mud`,
   `mudbug/jcl.mud`, `mudbug/tty.mud`.

## Parked, by decision

- A pymdl environment accumulating its own SAV/FIXUP database
  (`IDEA-pure-mapping-library.md`).
- An in-process PDP-10 emulator running authentic RSUBRs on pymdl's heap
  (`IDEA-inprocess-pdp10-rsubrs.md`).
