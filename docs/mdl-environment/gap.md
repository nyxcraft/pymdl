# Gaps — what is still functionally different

Cross-chapter differences:

- None witnessed.  Every unique era binary in the corpus (749, deduped
  from 1619 .nbin/.fbin) has a recorded status
  (reports/2026-08-14-corpus-binary-sweep.*): none stops on an
  unbridged service or .CALL.  The residue is environmental (partial
  snapshots missing their companion packages) plus ONE named
  diagnostic (mirmak.nbin's all-ones type word).  The SP clause fell
  separately: the compiler allocates SP as a SCRATCH register
  (compdec ALLACS), so no compiled code walks a binding stack.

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
