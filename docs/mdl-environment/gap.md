# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
`docs/reports/` (start with `2026-08-16-how-the-84-were-closed.md`).

This file is one axis -- whether the OBSERVABLES match the era.  What still
runs through the PDP-10 compatibility layer rather than natively is the other,
tracked in `native.md`.

## Witnessed

- **MAT rejects `/X` and `/F`, which ch8.2.1 documents.**  The manual gives MAT
  switches for XGP output (`/X`) and XGP fonts (`/F[text,header,comment]`,
  which "also causes a /X to be performed"), and says the output file defaults
  to `input @` or `@XGP` depending on whether X was used.  The MAT we run
  implements neither: `<MAT "f.mud/X">` signals `Unrecognized Switch /X`.  It
  is not a porting loss -- `5609/mdllib/mat.mud.1` is the ONLY mat source in
  the archive, and the string "XGP" does not occur in it, so the manual
  describes a later revision than any tape preserved.  pymdl briefly added the
  switches to the vendored file; that edit is reverted, because implementing a
  documented feature by editing the corpus hides which is which.  Closing it
  means writing the switches as pymdl's own MAT extension, plus something for
  the XGP to be.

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
