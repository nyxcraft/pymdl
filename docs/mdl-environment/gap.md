# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
`docs/reports/` (start with `2026-08-16-how-the-84-were-closed.md`).

This file is one axis -- whether the OBSERVABLES match the era.  What still
runs through the PDP-10 compatibility layer rather than natively is the other,
tracked in `native.md`.

## Witnessed

- **The ch4.1.8 library-utility functions ignore the library they are given.**
  The manual is explicit: "All of the functions below except L-PATH and L-OBL
  accept an optional STRING argument, a library specification.  If it is
  defaulted, they operate on the public library."  pymdl's `L-LISTP`,
  `L-LISTE`, `L-LISTPE`, `L-COUNTP`, `L-COUNTE` and `L-FIND` never look at
  that argument: each answers over the pymac catalog (`pymaclib.all_packages`,
  and `L-FIND` labels its rows with `_libname(interp)` rather than the library
  asked for).  Witnessed by pointing `L-LISTP` at the era's own 257-package
  index -- `tests/data/libmud-9006255.nlib` -- and getting the same nine names
  it gives for every other library: COMPILE DBMAIN LUP PRIMHK SORTX SQUOZE
  TEMHAK TEMHLP TEMPLATE, which is the pymac catalog exactly.
  The era LIB package disagrees with them inside the same session, which is
  how this surfaced: `<PACKAGE-FIND "PP" "MDLLIB;LIBMUD NLIB">` really does
  read the file and answers `"MDLLIB;PPRINT MUD"`, and a bogus library name
  correctly gives `#FALSE ()`.  So the database is readable and the listing
  functions simply do not consult it.
  Answering over the pymac catalog is the right DEFAULT here (it is this
  installation's compiled-code base -- the DBMAIN doctrine), but an explicit
  library argument has to win.

- **FRAMES and SUBRFY are broken, because the surviving SOURCE of each is.**
  We run era source as it is rather than correct it on the way in, so both
  tools fail where their own text is faulty.  `<FRAMES>` dies `GVAL of
  unassigned atom: FUNF` on the first frame whose function is a global --
  PPRINT tests `<TYPE? ,FUNF FSUBR>` where the very next line writes
  `<TYPE? ..FUNF FSUBR>`, and nothing in the archive SETGs FUNF.  `<SUBRFY>`
  dies unmarshalling a bad type code -- its glue pass still skips one code per
  internal entry, compensating for a code-removal pass the era itself retired
  (UPDATE-M's body is commented out, "It is no longer applicable").  Both
  faults are in EVERY preserved revision.
  MDL 55 printed the full FRAMES chain (oracle, 2026-08-12 / 2026-08-15), so
  the era's running PPRINT worked.  Disassembling `7005458/mudbug/pprint.nbin`
  with the era's own UNASSM says why, and it is NOT that a fixed source
  existed: slot 13 of the compiled FRAMES is `%<RGLOC FUNF!-IPP>`, a locative
  to the GLOBAL cell, so the binary carries the very same `,FUNF`.
  **Compilation is what makes it harmless.**  `<TYPE? ,FUNF FSUBR>` compiles
  to `MOVE A,[RGLOC]` / `GETYP O,(A)` / `CAIN O,<type>`: the value is never
  materialised, so there is no unassigned check and no error call, and an
  unassigned cell simply reads as "not an FSUBR" and falls into the
  `<ASSIGNED? .FUNF>` arm.  Interpreted, `,FUNF` signals UNASSIGNED-VARIABLE.
  So the era's INTERPRETED FRAMES was broken exactly as ours is; only its
  compiled form ran.
  That makes this a COMPILER difference, and it generalises past PPRINT --
  see the next entry.  `tests/test_mudbug.py` holds the oracle-verified
  assertions as strict xfails so they cannot be quietly lost.  SUBRFY has not
  had the same treatment: compiled SUBRFYs survive (7005458/muddle/subrfy.nbin
  among them) and the same disassembly would say whether its leftover skip is
  likewise harmless when compiled.

- **`<TYPE? ,X ...>` on an unassigned global: pymdl's compiler signals, the
  era's did not.**  Found by disassembling the era's PPRINT (above).  The era
  compiler open-codes a TYPE? of a global as a type-word test on the value
  cell, which never materialises the value and so cannot signal
  UNASSIGNED-VARIABLE; the same form interpreted does signal.  pycomp emits an
  ordinary GVAL and therefore signals in BOTH modes, so era code that relies
  on the compiled behaviour -- PPRINT's FRAMES is a real example -- fails when
  pycomp compiles it where the era's compiler made it work.  Not yet
  witnessed through pycomp itself: FRAMES is refused for other reasons.  The
  fix is to open-code `<TYPE? ,X t>` the same way, reading the type without
  the assignment check.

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
