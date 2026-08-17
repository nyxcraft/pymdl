# Gaps — what is still functionally different

**None witnessed, as of 2026-08-16** — both manuals, every chapter and
appendix.

A line here is a CURRENT functional difference: reproduced in a fresh
interpreter and, where the manual and the 55 image could disagree,
arbitrated on the live MDL 55 under apsim.  Closed lines are deleted; the
history lives in `docs/reports/` and the commits.

Not gaps: platform substrate (pymac is compiled code, doubles are floats,
blocks are words); machine artifacts (`<MOD 1 0>` answers 242098 on the 55
because IDIV leaves the accumulator alone on a zero divisor); and slots the
corpus cannot reach (a CHANNEL's 11 and 12 are ITS status bits and the
PDP-10 I/O instruction).

## Latent — no difference witnessed, but a place one could appear

- An untried era binary needing an unbridged `.CALL` stops with the call
  NAMED.  All 749 unique corpus binaries load or name their stop
  (reports/2026-08-14-corpus-binary-sweep.*).
- A SAVE from an un-instrumented position says so at save time and unwinds
  to top level after a reboot.  Every archive SAVE resumes with its
  discriminator intact (reports/2026-08-15-save-usage-census.md).
- CORBLK over an EXISTING page is three-way on ITS -- fresh /
  replace-if-shared / reuse-in-place (SYSTEM;CORE NCORF0..NCORB5,
  reports/2026-08-15-its-semantics-from-the-sweep.md); the bridge maps only
  the self-page case.

## Manual wrong, pymdl right

The era agrees with pymdl against the printed manual: `<CHTYPE <MAX> FIX>`
= -34359738367; `<EVALTYPE LIST>` on a built-in type = `#FALSE ()`.

---

**How much this emptiness is worth.**  This file said "none witnessed"
before 2026-08-15 too, and a from-zero re-audit found 84 differences behind
it.  What is different now is the standard of evidence, not the wording:
reports/2026-08-16-how-the-84-were-closed.md records the method (a
generated battery run through both real listeners), what it covers, and
what it does not.  Its stated blind spot -- the battery compares error
BANNERS, so a wrong VALUE is invisible to it -- has since been probed too:
a second battery of 134 legal calls
(reports/2026-08-16-round23-the-value-battery.md) found one difference, the
reader's FIX range, now closed -- and re-running it after that fix leaves
zero real differences.  What is still unprobed: feature INTERACTIONS, and
anything outside appendix 2's signatures.
