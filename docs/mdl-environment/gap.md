# Gaps — what is still functionally different

Cross-chapter differences:

- Latent only (no witnessed binary affected): an UNTRIED era binary
  needing an unbridged ITS .CALL stops with the call named; one
  DEREFERENCING the unmodelled SP stack would misread (the standard
  `CAME SP,SPSAV` unbind idiom is benign -- both sides zero, and the
  bridge unbinds itself).  Every witnessed era binary runs.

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
