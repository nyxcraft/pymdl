# Gaps — what is still functionally different

Every line below is a WITNESSED difference (fresh interpreter, and where
the manual and the 55 image could disagree, arbitrated on the live MDL 55
under apsim).  Receipts, era transcripts, and root-cause groupings:
`docs/reports/2026-08-15-fresh-gap-analysis.md`.  Platform substrate
(pymac = compiled code, doubles = floats, blocks = words) is never a gap.

Cross-chapter (binaries and SAVE): none witnessed.  Every unique era
binary in the corpus (749) loads or names its stop
(reports/2026-08-14-corpus-binary-sweep.*); every archive SAVE resumes
with its discriminator intact (reports/2026-08-15-save-usage-census.md).
Latent: an untried binary needing an unbridged .CALL stops with the call
NAMED; a SAVE from an un-instrumented position says so at save time and
unwinds to top level after a reboot; CORBLK over an EXISTING page is
three-way on ITS (fresh / replace-if-shared / reuse-in-place, SYSTEM;CORE
NCORF0..NCORB5 -- reports/2026-08-15-its-semantics-from-the-sweep.md) and
the bridge maps only the self-page case.

---

## The MDL Programming Language (the first manual)

- **appendix 4 — the ERROR ATOM for a wrong-typed argument.** The 55 names
  the argument POSITION where pymdl uses a generic atom; the SUBR names
  itself as the irritant either way.  Witnessed
  (`tools/probes/errsweep.py` runs a battery through both listeners
  and diffs the banners):

  | form | MDL 55 | pymdl |
  |---|---|---|
  | `<REST 5>` `<NTH 5 1>` `<TOP 5>` `<PUTREST 5 (1)>` | `FIRST-ARG-WRONG-TYPE` | `NON-STRUCTURED-ARG-TO-INTERNAL-PUT-REST-NTH-TOP-OR-BACK` |
  | `<PUTREST (1) 5>` `<NTH (1 2) "A">` `<EVAL 1 2>` | `SECOND-ARG-WRONG-TYPE` | generic / prose |
  | `<LENGTH 5>` `<ABS "A">` `<SET 5 1>` `<SPNAME 5>` `<PNAME 5>` `<ASCII "AB">` `<INSERT 5 <ROOT>>` | `FIRST-ARG-WRONG-TYPE` | `ARG-WRONG-TYPE` |
  | `<SETG 5 1>` `<LVAL 5>` `<GVAL 5>` `<TYPEPRIM 5>` | `NON-ATOMIC-ARGUMENT` | `ARG-WRONG-TYPE` |
  | `<CHTYPE 1 LIST>` | `STORAGE-TYPES-DIFFER` | `CANT-CHTYPE-INTO` |

  It is per-SUBR, not a blanket rule: the 55 answers a plain
  `ARG-WRONG-TYPE` for `<+ 1 A>`, `<SUBSTRUC "AB" "X">`, `<ILIST "A">`
  and `<LOOKUP 5 <ROOT>>`.  Closing it means a table built SUBR by SUBR
  from the oracle, not a derived rule; what is measured so far, including
  which forms ALREADY agree, is
  reports/2026-08-16-error-banner-reference.md.
- **Some of that class is worse than a name.** pymdl crashes with a Python
  exception on `<CHUTYPE 5 LIST>` and `<ISTRING "A">`, and silently
  ACCEPTS `<UNPARSE 1 "A">` (answers `"1"`), `<FLATSIZE (1) "A">` (`3`),
  `<PRIN1 1 2>` (`1`) and `<TERPRI 5>` (`#FALSE ()`) where the 55 errors.
  (The offsetting SUBRs' own count arguments -- `<REST (1 2) "A">`,
  `<BACK ... "A">`, `<SUBSTRUC "AB" "X" 1>` -- and BACK/TOP of a LIST are
  closed: reports/2026-08-16-round13-argument-errors.md.)

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

No witnessed difference in any chapter.

---

The 2026-08-15 audit found 84 (75 + 9); the fix arc closed them in twelve
rounds -- reports/2026-08-15-round{1..8}-*.md,
reports/2026-08-16-round9-env-packages.md,
reports/2026-08-16-round10-last-gaps.md,
reports/2026-08-16-round11-channel-contents.md,
reports/2026-08-16-round12-boot-oblists.md.  The last three rounds came
from closures exposing their own neighbours: getting the CHANNEL's shape
right showed its slot VALUES were wrong, and sweeping the other
era-visible objects the same way showed the boot OBLISTs were.

Manual wrong, pymdl right (era agrees with pymdl): `<CHTYPE <MAX> FIX>` =
-34359738367; `<EVALTYPE LIST>` on a built-in type = `#FALSE ()`.
