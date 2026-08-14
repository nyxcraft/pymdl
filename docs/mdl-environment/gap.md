# Gaps — what is still functionally different

Structural limits behind most entries:

- The in-process PDP-10 executes machine-code RSUBRs (interpreter-service
  core, MCALL/ACALL, reference-vector calls, purified RSUBRs out of the
  era SAV database, era-layout rendering of the data types).  The
  JSYS/.CALL OS layer and the interpreter-service set are WITNESS-DRIVEN:
  an era binary reaching an unbridged call stops with it named (the
  .CALL's SIXBIT, or the service address rendered through ddt.syms55),
  and every witnessed call is bridged (RQDATE; CORBLK's self-page shape;
  the compiled tools' frame/print services).  Unwitnessed OS calls --
  including CORBLK's file-channel mapping, whose two known users are
  peer-served -- stay unbridged until a live witness needs them.
- The SP register/stack is not modelled: shallow-bind cells serve
  bindings, and frame SPSAV slots hold zeros where the era saved SP.
- The marshal heap has no collector: an unusually large single compile
  stops at FRETOP where the era would have collected and continued.
- Nothing is page-mapped.
- Storage quantities (ch22) report in Python allocation-block
  equivalents, not PDP-10 words: BLOAT-STAT's slots carry live
  measurements in release 55's own layout, and GC-MON's lines are the
  era strings over the REAL collectors (automatic = mark-sweep MSGIN,
  explicit <GC> = copying GIN), but a "word" is a block.
- Python is THIS machine's compiled code -- pymac package bodies are
  peers of era assembly, not deviations.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–8.** No gaps.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–24; appendixes 1–9.** No gaps.
- **Chapter 11 (input/output).**
  - A mid-program `SAVE` cannot resume: the snapshot carries no control
    stack, so `RESTORE` of one unwinds to top level instead of the
    `SAVE` call returning `"RESTORED"` inside the running program.
- **Floats (printing edge).**
  - `<CHTYPE 1 FLOAT>` prints as a denormal double, not the era's
    `#FLOAT *octal*` punt; the era prints `*oooooooooooo*` whenever the
    natural form would not READ back.  Tied to floats-are-doubles
    (deliberate divergence, on hold); one rule to implement if the
    36-bit float substrate is ever built.
