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

- **`<STRCOMP "A" FOO>` is SECOND-ARG-WRONG-TYPE on the 55** -- STRCOMP
  takes two STRINGs or two ATOMs and the KINDS must MATCH.  A per-position
  shape model cannot say "these two agree", so a mixed call is accepted
  where the 55 refuses it.  Closing it means a check that sees both
  arguments at once.

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

No witnessed difference in any chapter.

---

The 2026-08-15 audit found 84 (75 + 9); the fix arc closed them in twenty
rounds -- reports/2026-08-15-round{1..8}-*.md and
reports/2026-08-16-round{9..20}-*.md.  The last eleven came from closures
exposing their own neighbours: the CHANNEL's shape (10) showed its slot
values were wrong (11), sweeping the other era-visible objects the same
way showed the boot OBLISTs were (12), and pointing the sweep at appendix
4 found a class the audit had never probed -- the ERROR ATOM for a bad
argument -- which took rounds 13 to 20 to close.

**Method that found them, and would find more.** `tools/probes/` holds the
three pieces: `errforms.py` generates the battery from appendix 2's
signatures and `#DECL` blocks, `errsweep.py` runs it through BOTH real
listeners and diffs the `*ERROR*` banners, `errbuild.py` turns the result
into table entries.  Three things that run has taught:

- **Both sides must be the REAL listener.**  pymdl's resumable REPL takes
  a different call path than an in-process `evaluate`; round 15's first
  attempt passed in-process while every form still crashed through the
  REPL.
- **The battery can only find checks that are MISSING.**  It contains
  nothing but illegal calls, so a check that is too STRICT shows up only
  in the other two gates -- the suite caught `<READB .C2 .U>`, REMOVE's
  four cases, NEWLF's two PROGs and the MAPF resume; the era compiler
  caught STRCOMP alone.
- **Never guess a shape from the documentation.**  OFF takes a HANDLER
  where appendix 2 documents an EVENT, OFFSET a FORM where it documents a
  PATTERN, and STRCOMP takes two ATOMs where it documents STRINGs.  That
  last one dropped the era-compiler bar from 14/14 to 8/14 while all 692
  tests still passed -- the compiler sorts atom names with STRCOMP and
  nothing else exercises that path.  The atom always comes from the
  oracle; the shape is asserted only when measurement or the manual's own
  wording settles it.

The measured record -- including which forms already agree, so a later
round does not "fix" something correct -- is
reports/2026-08-16-error-banner-reference.md.

Manual wrong, pymdl right (era agrees with pymdl): `<CHTYPE <MAX> FIX>` =
-34359738367; `<EVALTYPE LIST>` on a built-in type = `#FALSE ()`.
