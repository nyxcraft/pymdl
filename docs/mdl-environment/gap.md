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

Clean: chapters 13, 23, 24; appendix 2 (all 275 names, semantics
spot-checked); appendixes 1, 4, 6-9.

(Closed 2026-08-15/16 by the nine-round fix arc --
reports/2026-08-15-round{1..8}-*.md and
reports/2026-08-16-round9-env-packages.md.)

- **ch11.** transcript-channels slot inert; terminal slot 1 not a FIX;
  ^-conversion only on the terminal; GC-DUMP accepts stack objects.
- **ch12.** GETPL default not re-EVALed, GETL FIX-indicator no range
  error; LLOC ignores its env arg.
- **ch14.** GET-DECL/PUT-DECL accept a bare quoted ATOM (era: they want a
  LOCATIVE -- FIRST-ARG-WRONG-TYPE).
- **ch16.** ^S aborts to level 1 instead of returning T to `.LERR`.
- **ch21.** ACTIVATE-CHARS answers `""` while ^G/^S work (not in release
  55 at all); preinstalled CHAR handler's PROCESS slot is FIX 0.

Manual wrong, pymdl right (era agrees with pymdl): `<CHTYPE <MAX> FIX>` =
-34359738367; `<EVALTYPE LIST>` on a built-in type = `#FALSE ()`.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

Clean: chapters 1, 2, 5, 6, 7, 8.

- **ch3.** EDIT macros (`M`, `SU`, `I!`/`DO`) never run the macro string.
