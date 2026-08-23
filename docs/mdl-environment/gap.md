# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
`docs/reports/` (start with `2026-08-16-how-the-84-were-closed.md`).

This file is one axis -- whether the OBSERVABLES match the era.  What still
runs through the PDP-10 compatibility layer rather than natively is the other,
tracked in `native.md`.

## Witnessed

- **SUBRFY is broken, because its surviving SOURCE is -- and the era's own
  binary is not.**  `UNRELATE`'s glue pass consumes a SECOND glue bit at each
  internal entry (`<SET GLUE-BITS <REST .GLUE-BITS>>` inside the
  internal-entry arm, on top of the one at the loop's foot), compensating for
  a code-removal pass the era itself retired -- UPDATE-M's whole body is
  commented out, "It is no longer applicable", as are `<SET PUTIN <>>` and the
  `<SET CODE <SUBSTRUC ...>>`, each labelled obsolete.  Present in every
  preserved revision, ubtb47 through ubtb75.
  **Both halves are measured** (`tests/test_mudbug.py`), not read off the
  source.  UNRELATE relocates each code word whose glue bit is 1; six words
  and alternating bits answer `(101 2 103 4 105 6)` unless the stream
  desynchronises.  Run over the same input for several internal-entry lists:
    - the surviving SOURCE moves with the list -- the relocation shifts from
      each internal entry onward, differently for every list.
    - the era BINARY (`7005458/muddle/subrfy.nbin`, vendored) is INVARIANT:
      the correct answer for every list, including one with two entries.
  So MIT's SUBRFY worked, and the surviving source is not what MIT compiled.
  End to end the same thing shows: with era text `<SUBRFY>` reports `"DONE"`
  and the transformed code then fails to execute (unmarshalling a type code
  that is not a live type in the release-55 TYPVEC); with that single step
  removed from a COPY -- the vendored file is never patched -- the transformed
  code answers exactly what it answered before.  pymdl's own machinery is not
  implicated: the SUBR calling tier, the purify and the emulator carry the
  flow correctly the moment the relocation is right.
  We run era source as it is rather than patch it at load, so the tool stays
  broken here as its surviving source is.
  This is NOT the FRAMES resolution, and the contrast is the useful part.
  There the era binary carried the IDENTICAL fault and COMPILATION made it
  harmless, because a `TYPE?` of an unassigned global open-codes into a type
  test that cannot signal.  Here compilation could not have helped -- a `REST`
  compiles to a `REST` -- and it did not need to: the binary came from a
  revision that did not survive.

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
