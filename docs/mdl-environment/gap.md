# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
the commit history.

This file is one axis -- whether the OBSERVABLES match the era.  What still
runs through the PDP-10 compatibility layer rather than natively is the other,
tracked in `native.md`.

## Witnessed

- *(none)*

## Latent — no difference witnessed, but a place one could appear

- *(none)*

## Accepted divergences — real, understood, and not going to be closed

- **MAT's `/X` and `/F` are accepted and RECORDED, not rendered.**  ch8.2.1's
  two XGP switches now work (`src/pymdl/mdl/matxgp.mud`, pymdl's own, beside
  the verbatim mat.mud rather than inside it): `/X` sets the output file's
  second name, `/F[t,h,c]` names the three fonts and performs a `/X`, and the
  fonts default to 20FG.  What is NOT closed is the device.  The XGP was a
  raster printer driven by `FONTS;name KST` fonts, and nothing of it survives
  in anything we hold -- no KST font, no FONTS directory, no `.XGP` output,
  not even the default 20FG -- so there is no format to reproduce and no
  oracle to check a reproduction against.  The fonts therefore change no
  output byte, which a test pins.  Inventing a raster stream, or quietly
  substituting PostScript, would be a different program wearing the manual's
  name.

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

- `.CALL LOAD` stops with the call NAMED.  It reads an SBLK or PDUMP image
  into a job's ADDRESS SPACE; this engine's address space is Python objects
  and it has no inferior jobs, so there is nothing for the image to be loaded
  into.  The other 24 ITS calls the corpus uses are bridged
  (`tools/callscan.py`).
- A SAVE taken with OPAQUE code active resumes in-boot through the parked
  world, but after a REBOOT restores the world without the program: `<SAVE>`
  never returns its second time, so a `<COND (<=? <SAVE .F> "SAVED"> ...)>`
  image comes back alive but un-started.  Both ends now say so — `SAVE: NOT
  RESUMABLE ACROSS REBOOT (why)` when written, `RESTORE: PROGRAM NOT RESUMED
  (why); AT TOP LEVEL` when it happens.  Not closed because the era has no
  such condition to imitate (ITS saved the address space, control stack
  included), erroring at save time would break callers harder than the
  degraded restore does and would break the in-boot case that works, and no
  program in the archive saves from an opaque position.
