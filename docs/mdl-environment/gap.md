# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
`docs/reports/` (start with `2026-08-16-how-the-84-were-closed.md`).

This file is one axis -- whether the OBSERVABLES match the era.  What still
runs through the PDP-10 compatibility layer rather than natively is the other,
tracked in `native.md`.

## Witnessed

- **A library-index package whose purified group is absent binds DEAD entries
  instead of failing over to the rest of the search path.**  `,L-SEARCH-PATH`
  begins with the STRING `"LIBMUD"`, so `<USE "DATIME">` is answered by the era
  library INDEX -- and an index holds POINTERS (ch4): its DATIME entries are
  RSUBR-ENTRYs into a purified group pymdl does not have.  `<USE "DATIME">`
  therefore succeeds, `<TYPE ,DATE>` is `RSUBR-ENTRY`, and `<DATE>` dies
  `GVAL of unassigned atom: F`.  Same for NOW, DOW and ITIME.  On ITS the group
  was there; with it missing the era would have found no package and gone on
  down the path, which is what pymdl should do -- it now carries MDL source for
  all four under `src/pymdl/mdl/mdllib`, and that source runs (checked: `<NOW>`
  -> `"Friday, 21 Aug 19126 16:28 EST"`, `<DOW>` -> 5).  Pre-existing, not
  caused by adding the source; `PYMDL_PREFER_SOURCE=1` does not change it.

## Latent — no difference witnessed, but a place one could appear

- *(none)*

## Accepted divergences — real, understood, and not going to be closed

- `.CALL LOAD` stops with the call NAMED.  It reads an SBLK or PDUMP image
  into a job's ADDRESS SPACE; this engine's address space is Python objects
  and it has no inferior jobs, so there is nothing for the image to be loaded
  into.  The other 24 ITS calls the corpus uses are bridged
  (reports/2026-08-18-round45-the-iot-family.md,
  `tools/probes/callscan.py`).
- A SAVE taken with OPAQUE code active resumes in-boot through the parked
  world, but after a REBOOT restores the world without the program: `<SAVE>`
  never returns its second time, so a `<COND (<=? <SAVE .F> "SAVED"> ...)>`
  image comes back alive but un-started.  Both ends now say so — `SAVE: NOT
  RESUMABLE ACROSS REBOOT (why)` when written, `RESTORE: PROGRAM NOT RESUMED
  (why); AT TOP LEVEL` when it happens.  Not closed because the era has no
  such condition to imitate (ITS saved the address space, control stack
  included), erroring at save time would break callers harder than the
  degraded restore does and would break the in-boot case that works, and no
  program in the archive saves from an opaque position
  (reports/2026-08-15-save-usage-census.md,
  reports/2026-08-18-round43-the-restore-that-says-so.md).
