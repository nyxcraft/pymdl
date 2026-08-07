# Gaps — not done, unable to do, or significantly different

Structural limits behind most entries:

- Machine-code RSUBRs execute on the in-process PDP-10: the census's
  interpreter-service core (CILVAL through SPECBIND), MCALL into pymdl's
  own SUBRs, reference-vector calls, and era-layout rendering of strings,
  uvectors, lists, forms, vectors, and atoms.  Not yet: the JSYS/.CALL
  OS layer (Tenex-lineage binaries), SEGMNT/CISTNG (no witnessed call
  sites), and channel/oblist/template internals walked inline.  Nothing
  is page-mapped.  Python remains THIS machine's compiled code -- pymac
  package bodies are peers of era assembly, not deviations.
- No code-generating compiler (the assembler is real and its output
  executes; the §5.3 compiler passes don't exist).

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–4, 8.** No gaps.
- **Chapter 5 (compiler).**
  - No code generation: `COMPILE`/`FILE-COMPILE` wrap FUNCTIONs into RSUBRs
    that run interpreted; the §5.3 compiler passes don't exist.
  - `PCOMP`/`NPCOMP` collapse into the one compiler.
  - `COMBAT` (§5.2) not implemented.
- **Chapter 6 (making it run faster).**
  - `SUBRFY` runs end-to-end (transform, purify, preload dump), but its
    rewired product doesn't execute: the SUBR-tier entry/exit convention
    is only partially implemented in the emulator (location-absolute
    code and the RMCALL-family returns are in; the entry dispatch isn't)
    -- so post-SUBRFY the RSUBRs are not APPLYable, where era ones were
    (§6.4).
- **Chapter 7 (assembler).**
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–18, 20, 21, 23, 24; appendixes 1–9.** No gaps.
- **Chapter 11 (input/output).**
  - `SAVE` writes a pymdl-native snapshot, not a 36-bit address-space image;
    a save made mid-program restores to top level instead of resuming inside
    its `SAVE` call (no saved control stack).  An era SAVE image cannot be
    `RESTORE`d (the interpreter high segment isn't in the file).
- **Chapter 19 (compiled programs).**
  - Era binaries needing the JSYS/.CALL OS layer or inline
    channel/oblist internals don't run (see the preamble).
- **Chapter 22 (storage management).**
  - Storage quantities are Python heap objects, not PDP-10 words;
    `BLOAT-STAT` slots for spaces that don't exist here read 0; "used since
    start" is a high-water mark, not cumulative.
  - No mark-sweep collector: `GC-MON` never prints `MSGIN`/`MSGOUT`
    (§22.5–22.8).
