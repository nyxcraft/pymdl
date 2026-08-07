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
- Host stdio underneath: piped/redirected input is line-buffered.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–4, 8.** No gaps.
- **Chapter 5 (compiler).**
  - No code generation: `COMPILE`/`FILE-COMPILE` wrap FUNCTIONs into RSUBRs
    that run interpreted; the §5.3 compiler passes don't exist.
  - `PCOMP`/`NPCOMP` collapse into the one compiler.
  - `COMBAT` (§5.2) not implemented.
- **Chapter 6 (making it run faster).**
  - Purified pages are never mapped (§6.3/6.5); glue/dump/library
    round-trips are exact and the glued code executes on the emulator.
  - `SUBRFY` (§6.4) loads but is unexercised: its product is a new
    interpreter build.
- **Chapter 7 (assembler).**
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–18, 20, 21, 23, 24; appendixes 1–3, 5–9.** No gaps.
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
- **Chapter 19 (compiled programs).**
  - Era binaries needing the JSYS/.CALL OS layer or inline
    channel/oblist internals don't run (see the preamble).
  - No RSUBR linking: calls stay permanently late-bound; linked-mode's
    "redefinitions not seen" behavior can't occur (§19.3).
  - `PCODE` mapping/unmapping has no referent — no pure code exists (§19.4).
- **Chapter 22 (storage management).**
  - Storage quantities are Python heap objects, not PDP-10 words;
    `BLOAT-STAT` slots for spaces that don't exist here read 0; "used since
    start" is a high-water mark, not cumulative.
  - No mark-sweep collector: `GC-MON` never prints `MSGIN`/`MSGOUT`
    (§22.5–22.8).
  - `SUBSTITUTE` doesn't sweep references held only in the interpreter's
    in-flight internal frames (§22.9.1).
- **Appendix 4 (error messages).**
  - A minority of internal messages still offer their English `STRING`
    instead of a canonical `ERRORS` atom (the type/range/binding/control
    clusters and the pervasive needs-a-type shape all map).
  - Outside the listener, an unhandled internal error surfaces as a
    Python-side `MDLError` with the English message.
