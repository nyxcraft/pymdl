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
  - A mid-program `SAVE` resumes -- same boot via the parked world
    (parked.py), and ACROSS reboots from the save file itself when the
    pending control stack is fully described by resumable-frame
    records (resume.py: FUNCTION bodies, PROG/REPEAT, COND/AND/OR,
    MAPF/MAPR walks, and argument positions).  What remains: a SAVE
    pending inside an UN-instrumented construct (a read macro, macro
    expansion, an un-instrumented SUBR's re-entry, compiled code) is
    honestly opaque -- it still resumes via the parked world within
    the boot, but a post-reboot RESTORE of it unwinds to top level,
    where the era's disk image resumed from any depth.
