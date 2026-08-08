# Gaps — not done, unable to do, or significantly different

Structural limits behind most entries:

- Machine-code RSUBRs execute on the in-process PDP-10: the census's
  interpreter-service core (CILVAL through SPECBIND), MCALL into pymdl's
  own SUBRs, reference-vector calls, purified RSUBRs (a %<PCODE sav-file
  offset> slot is resolved out of the era SAV database and entered at its
  offset), and era-layout rendering of strings, uvectors, lists, forms,
  vectors, and atoms.  Not yet: most of the JSYS/.CALL
  OS layer (only ITS .CALL RQDATE is bridged, for the compiler's record
  file), SEGMNT/CISTNG, and channel/oblist/template internals walked
  inline.  Nothing
  is page-mapped.  Python remains THIS machine's compiled code -- pymac
  package bodies are peers of era assembly, not deviations.
- No code-generating compiler (the assembler is real and its output
  executes; the §5.3 compiler passes don't exist).

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–4.** No gaps.
- **Chapter 5 (compiler).**
  - No code generation: `COMPILE`/`FILE-COMPILE` wrap FUNCTIONs into RSUBRs
    that run interpreted; the §5.3 compiler passes don't exist.
  - `PCOMP`/`NPCOMP` collapse into the one compiler.
  - `COMBAT` (§5.2) not implemented.
- **Chapters 6, 8.** No gaps.
- **Chapter 7 (assembler).**
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–6, 8–10, 12–18, 20, 21, 23, 24; appendixes 1–9.** No gaps.
- **Chapter 7 (structured objects).**
  - Direct LIST representation copies where it should share.  §7.6: "if `.L` is
    a `LIST`, `<LIST !.L>` makes a copy of `.L` whereas `(!.L)` doesn't."  In
    pymdl `<==? <REST (0 !.L)> .L>` is FALSE where the manual requires T.  A
    LIST is stored as (store, offset), so a tail cannot be shared without a
    cons-cell representation.  The era compiler depends on it: CODGEN's
    STACK:L walks its stack model by REST until `<==? .TO .FROM>`, and against
    copies that walk runs off the end.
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
