# Gaps — what is still functionally different

Structural limits behind most entries:

- The in-process PDP-10 executes machine-code RSUBRs (interpreter-service
  core, MCALL/ACALL, reference-vector calls, purified RSUBRs out of the
  era SAV database, era-layout rendering of the data types).  Not
  bridged: most of the JSYS/.CALL OS layer (only ITS .CALL RQDATE), and
  channel/oblist/template internals walked inline -- era binaries needing
  those don't run.
- The SP register/stack is not modelled: shallow-bind cells serve
  bindings, and frame SPSAV slots hold zeros where the era saved SP.
- The marshal heap has no collector: an unusually large single compile
  stops at FRETOP where the era would have collected and continued.
- Nothing is page-mapped.
- Python is THIS machine's compiled code -- pymac package bodies are
  peers of era assembly, not deviations.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–4, 6, 8.** No gaps.
- **Chapter 5 (compiler).**
  - pymdl's own `COMPILE`/`FILE-COMPILE` (`<USE "COMPILE">`; like the
    era's, the compiler is a separate load) produce ch19-substitute
    RSUBRs whose code slot is the applicable FUNCTION, not PDP-10
    instructions: the interface behaves as documented, but UNASSM shows
    no real code and nothing runs faster.  (The era compiler itself
    loads, runs, and emits real code here -- `tools/era_compiler.py` --
    but it is era MDL, not pymdl's.)
- **Chapter 7 (assembler).**
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.
  - `MUDSAV;SQUOZE TAB55` carries the release's exported globals only;
    local labels the era's in-core DDT knew are absent.  Nothing
    witnessed needs them.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–18, 20, 21, 23, 24; appendixes 1–9.** No gaps.
- **Chapter 9 (TUPLEs, §9.2.1).**
  - Element access through a dead TUPLE returns the original values
    where the era read reused stack words -- a difference inside
    era-undefined behavior.  (`LEGAL?` and PRIN1 refusal match.)
- **Chapter 11 (input/output).**
  - `SAVE` writes a pymdl-native snapshot, not a 36-bit address-space
    image; a save made mid-program restores to top level instead of
    resuming inside its `SAVE` call.  An era SAVE image cannot be
    `RESTORE`d.
- **Chapter 19 (compiled programs).**
  - Era binaries needing the JSYS/.CALL OS layer or inline
    channel/oblist internals don't run (see the preamble).
- **Chapter 22 (storage management).**
  - Storage quantities are Python heap objects, not PDP-10 words;
    `BLOAT-STAT` slots for spaces that don't exist here read 0; "used
    since start" is a high-water mark, not cumulative.
  - No mark-sweep collector: `GC-MON` never prints `MSGIN`/`MSGOUT`
    (§22.5–22.8).
- **Floats (printing edge).**
  - `<CHTYPE 1 FLOAT>` prints as a denormal double, not the era's
    `#FLOAT *octal*` punt; the era prints `*oooooooooooo*` whenever the
    natural form would not READ back.  Tied to floats-are-doubles
    (deliberate divergence, on hold); one rule to implement if the
    36-bit float substrate is ever built.
