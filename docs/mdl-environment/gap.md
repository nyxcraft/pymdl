# Gaps — what is still functionally different

A line here is a CURRENT functional difference: reproduced in a fresh
interpreter and, where the manual and the 55 image could disagree,
arbitrated on the live MDL 55 under apsim.  Closed lines are deleted; the
history lives in `docs/reports/` and the commits.

Not gaps: platform substrate (pymac is compiled code, doubles are floats,
blocks are words); machine artifacts (`<MOD 1 0>` answers 242098 on the 55
because IDIV leaves the accumulator alone on a zero divisor); and slots the
corpus cannot reach (a CHANNEL's 11 and 12 are ITS status bits and the
PDP-10 I/O instruction).

## Argument checking

- A surplus argument is checked only for the **107 SUBRs measured so far**
  (`argcheck.MOST`; rounds 27-36, reports/2026-08-16-round27-the-surplus-sweep.md
  onward).  Every other SUBR is **unswept** -- pymdl may still ignore an extra
  argument there, or reject one it should take (round 30 found three of those:
  EVALTYPE/APPLYTYPE/PRINTTYPE).  Two ways to add one: a hand-written legal
  baseline emitted PAIRED with its surplus, so a bad baseline is visible; or,
  where the answer is the clock/job/an oblist/output and no baseline can
  agree, ask the ERA ALONE what it answers to one argument too many and hold
  pymdl to that by test (round 36).  Wrap an oblist-returning head
  (`<TYPE <ROOT 0>>`) so a legal surplus cannot flood the transcript, and keep
  `<IMAGE 65 0>` out -- it writes to the terminal (round 30).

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

**How far the evidence reaches.**  This file said "none witnessed" before
2026-08-15 too, and a from-zero re-audit found 84 differences behind it.
What is different now is the standard of evidence, not the wording:
reports/2026-08-16-how-the-84-were-closed.md records the method (a generated
battery run through both real listeners), what it covers, and what it does
not.  FOUR batteries have run against that boundary, each finding what the
one before it structurally could not:

| | | |
|---|---|---|
| `errforms` | illegal calls, compares BANNERS | a wrong VALUE is invisible |
| `valforms` | 134 legal calls, compares VALUES | one feature at a time |
| `intforms` | 61 composite forms, two features meeting | the two lines above |
| `surplus` | a legal call plus one argument | a check that should not exist |

The fourth has been the most productive -- 86 SUBRs measured across rounds
27-33, and the only one that can catch pymdl being OVER-strict, since it is
the only one whose probes are sometimes legal.

Two findings about the METHOD, both of which cost a round:

- a battery row is a LEAD, not a finding.  Three entries were recorded here
  from a single differing row and later withdrawn or re-diagnosed: the
  compiled-FR& mechanism (twice), and a "listener echo in the column" that
  turned out to be the two harnesses' own output.  Isolate the row into a
  self-contained form and re-measure before writing it down.
- rows must be order-INDEPENDENT.  Round 33's first pass shared one atom
  across SET/LVAL/UNASSIGN/LLOC, and a failing SET changed what the later
  rows saw -- differently on each side.

What no battery has probed: anything the manuals do not describe.
