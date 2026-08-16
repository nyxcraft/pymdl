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

**Recurring roots** (each closes several lines): the DECL pattern subset;
the macro expansion environment; a handful of print forms.  (Closed
2026-08-15: per-SUBR FRAMEs + the internal-error LISTEN, TYPE-as-how
dispatch, the association plumbing, the INTERRUPTS bindings and process
transfers, the argument-validation cluster --
reports/2026-08-15-round{1,2,3,4,5}-*.md.)

- **ch2-3.** `1.2.345` reads as two FLOATs (era: one ATOM `\1.2.345`);
  digit-heavy PNAMEs print unescaped and re-read as FIX (era: `\123456789`).
- **ch7.** TUPLEs print `#TUPLE [...]` (era: bare `[42]`).
- **ch11.** conversion I/O ignores the LVALs of INCHAN/OUTCHAN; IMAGE
  ignores its channel; FLATSIZE hangs on self-reference; EOF default is a
  quiet FALSE, not ERROR; SNAME is not SETG of SNM; `.OUTCHAN` not `==?`
  `,OUTCHAN` at boot (era: T); FILE-LENGTH not rounded to 5; OPEN name1
  fallback "INPUT" not applied; transcript-channels slot inert, terminal
  slot 1 not a FIX, ^-conversion only on the terminal, GC-DUMP accepts
  stack objects; a `>`/`<` second name resolves to the extension-less file,
  not by ITS QLOOK's version sort over the FN2s (digit-trailing SIXBIT
  compare, no-digit names last for `>` -- reports/2026-08-15-its-semantics-
  from-the-sweep.md).
- **ch12.** GETPL default not re-EVALed, GETL FIX-indicator no range
  error; LLOC ignores its env arg; B-flag locatives print `#LOCD #OBJECT`
  (era: `#LOCD 10`).
- **ch14.** QUOTEd-object patterns don't use =?; `[N pat ...]` repetition
  under-enforced; PUT-DECL on a value slot doesn't stick and MANIFEST
  pattern not rejected; GET-DECL of a MANIFEST slot isn't the ATOM
  MANIFEST; GDECL doesn't make GBOUND? true; OFFSETs print `#1 <...>` not
  `%<OFFSET 1 '<...>>`.
- **ch16.** ^S aborts to level 1 instead of returning T to `.LERR`.
- **ch17.** MACRO is a 2-element LIST, not `#MACRO (#FUNCTION ...)`;
  expansion runs in the dynamic environment (era: top-level bindings),
  EXPAND at top level empties genuine LVALs, DEFMAC parameters
  unevaluated; `!`-character read-table slots never consulted; channel
  slot 18 radix ignored (era: `<PUT .INCHAN 18 8>` makes `10` read as 8).
- **ch21.** ACTIVATE-CHARS answers `""` while ^G/^S work (not in release
  55 at all); preinstalled CHAR handler's PROCESS slot is FIX 0.
- **appendix 5.** OUTCHAN as ch11.

Manual wrong, pymdl right (era agrees with pymdl): `<CHTYPE <MAX> FIX>` =
-34359738367; `<EVALTYPE LIST>` on a built-in type = `#FALSE ()`.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

Clean: chapters 1, 2, 5, 6, 7, 8.

- **ch3.** `UC`/`UM` fail -- CURSOR, EMONIT, MONITR not in any served library
  (the era binaries load; catalog gap); 3.7 MONITOR/KILL-MONITOR/MONOBJ/
  MONSPEC/CLEAN-MONITORS are datfile stubs, `.MONITORS` unbound; EDIT
  macros (`M`, `SU`, `I!`/`DO`) never run the macro string; `?`/`??` help
  files not vendored (edit.nhelp exists in the corpus).
- **ch4.** `<USE-DEFER "TRACE">` of a non-library package returns T and
  poisons its entries (era: NOT-FOUND); `<TRANSLATE "PKG" <>>` then USE
  loads nothing.
