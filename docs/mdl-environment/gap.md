# Gaps — what is still functionally different

Structural limits behind most entries:

- The in-process PDP-10 executes machine-code RSUBRs (interpreter-service
  core, MCALL/ACALL, reference-vector calls, purified RSUBRs out of the
  era SAV database, era-layout rendering of the data types).  Not
  bridged: most of the JSYS/.CALL OS layer (witnessed hits: RQDATE is
  bridged, SUBRAD's CORBLK page-mapping is not).  The interpreter-service
  frontier is witness-driven -- an era binary reaching an unbridged
  service stops with the service NAMED (ddt.syms55), and the witnessed
  compiled tools' services are bridged.
- The SP register/stack is not modelled: shallow-bind cells serve
  bindings, and frame SPSAV slots hold zeros where the era saved SP.
- The marshal heap has no collector: an unusually large single compile
  stops at FRETOP where the era would have collected and continued.
- Nothing is page-mapped.
- Python is THIS machine's compiled code -- pymac package bodies are
  peers of era assembly, not deviations.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–8.** No gaps.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–18, 20, 21, 23, 24; appendixes 1–9.** No gaps.
- **Chapter 11 (input/output).**
  - A mid-program `SAVE` cannot resume: the snapshot carries no control
    stack, so `RESTORE` of one unwinds to top level instead of the
    `SAVE` call returning `"RESTORED"` inside the running program.
- **Chapter 19 (compiled programs).**
  - Era binaries that .CALL the ITS OS layer beyond RQDATE don't run
    (witnessed: CLR;SUBRAD's CORBLK page-mapping; see the preamble).
  - Era binary files whose extension is outside the loader's sniff
    list read as text (MUDBUG;DFL NBIN stops FLOADing its dfl.cruft,
    which is ordinary NBIN-mechanism binary), and DEBUGR's compiled
    NBIN loads hollow -- the package skeleton only, its first
    flagged-^C RSUBR section yielding nothing.  The other witnessed
    compiled tools (FR&, EDIT, FRMSP, FINDAT) load; FR& runs end
    to end.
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
