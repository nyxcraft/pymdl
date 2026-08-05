# Gaps — not done, unable to do, or significantly different

Structural limits behind most entries:

- No compiler / no PDP-10 machine-code execution (RSUBR code never runs).
- Nothing is page-mapped or relocated; fixups are read, never applied.
- Host stdio underneath: piped/redirected input is line-buffered.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–3, 8.** No gaps.
- **Chapter 4 (library system).**
  - Default `USE` resolves through a plain-text package→source catalog, not a
    binary library (an era `.nlib` is consulted only when `L-SEARCH-PATH`
    names one, §4.1.1).
  - Function entries loaded from a datfile get pymac substitutes for their
    bodies (the compiled RSUBR can't run).
  - Dynamic loading's entry→package map comes from source scanning, not
    library `DEFER-FIND`s (§4.1.2).
  - `<USE "DBMAIN">` is a pymac front (FIXUP base empty, free storage zero,
    'file' locations are paths), §4.2.
  - Maintainer demon (§4.2.1): only the ADD cycle; the delete and salvage
    passes and directory-overflow rehashing are not implemented.
- **Chapter 5 (compiler).**
  - No code generation: `COMPILE`/`FILE-COMPILE` wrap FUNCTIONs into RSUBRs
    that run interpreted; the §5.3 compiler passes don't exist.
  - `PCOMP`/`NPCOMP` collapse into the one compiler.
  - `COMBAT` (§5.2) not implemented.
- **Chapter 6 (making it run faster).**
  - `GROUP-GLUE` (§6.1–6.2) not implemented.
  - `PDUMP`/FBIN pure-code formats are not *written* (§6.3).
  - `SUBRFY` (§6.4) not implemented.
  - `TEMPLATE-DUMP`/`FILE-TEMPLATE` (§6.6.2) not implemented.
- **Chapter 7 (assembler).**
  - The assembler proper (§7.1) doesn't assemble; applying a driver raises
    the no-assembler diagnostic.
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–6, 8–10, 12–14, 16–18, 20, 21, 23, 24; appendixes 1–3, 5–9.**
  No gaps.
- **Chapter 7 (structured objects).**
  - Circular structures raise an error rather than looping forever (§7.8).
- **Chapter 11 (input/output).**
  - `SAVE` writes a pymdl-native snapshot, not a 36-bit address-space image;
    a save made mid-program restores to top level instead of resuming inside
    its `SAVE` call (no saved control stack).  An era SAVE image cannot be
    `RESTORE`d (the interpreter high segment isn't in the file).
  - `"NET"` channels are TCP `host:port`, not ARPAnet NCP host/socket
    numbers; the all-`FIX` `<OPEN mode local "NET" foreign>` can only
    express "listen" (§11.10).
  - Plain host files are byte streams: `READB`/`PRINTB` elements are bytes,
    lengths exact host sizes (era 36-bit word behavior applies only to
    era-format files, §11.4/§11.7.5).
  - Piped/redirected stdin stays line-buffered (no terminal to put in
    character mode); rubout re-echo is display-style only, never the
    printing-terminal deleted-character echo (§11.8).
- **Chapter 15 (lexical blocking / OBLISTs).**
  - Recursive trailers `B!-A!-OB` (§15.3) aren't read.
  - Boot-created ROOT/INITIAL stay single hash buckets even under the ITS
    personality (era: 151 and 19); LOOKUP is dict-based, not a chain walk
    (same answers).
- **Chapter 19 (compiled programs).**
  - Applying an RSUBR whose code slot is real machine code errors; loaded
    object files are data, not runnable code.
  - No RSUBR linking: calls stay permanently late-bound; linked-mode's
    "redefinitions not seen" behavior can't occur (§19.3).
  - `PCODE` mapping/unmapping has no referent — no pure code exists (§19.4).
  - Fixups are never applied (§19.9).
- **Chapter 22 (storage management).**
  - Storage quantities are Python heap objects, not PDP-10 words;
    `BLOAT-STAT` slots for spaces that don't exist here read 0; "used since
    start" is a high-water mark, not cumulative.
  - No mark-sweep collector: `GC-MON` never prints `MSGIN`/`MSGOUT`
    (§22.5–22.8).
  - `SUBSTITUTE` doesn't sweep references held only in the interpreter's
    in-flight internal frames (§22.9.1).
- **Appendix 4 (error messages).**
  - Only the common internal messages map to canonical `ERRORS` atoms;
    unmapped ones offer their English message `STRING` first.
  - Outside the listener, an unhandled internal error surfaces as a
    Python-side `MDLError` with the English message.
