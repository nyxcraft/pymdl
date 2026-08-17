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

## Boot state

- `<LENGTH .OBLIST>` is **4** on the image and **2** in pymdl: `ts.mud55` is
  a SAVEd environment with PP and EDIT already loaded
  (`(INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE)`, ROOT 455 atoms against
  pymdl's 431); pymdl autoloads both on demand instead.
  **Deliberate, decided 2026-08-16**: preloading them was proposed and
  declined -- pymdl's boot is the interpreter, not a particular SAVEd
  environment.  The difference is real and stays listed; it is not a defect
  to fix.

## Argument checking

- A surplus argument is checked only for the **80 SUBRs measured so far**
  (`argcheck.MOST`; rounds 27-30, reports/2026-08-16-round27-the-surplus-sweep.md
  onward).  Every other SUBR is **unswept** -- pymdl may still ignore an extra
  argument there, or reject one it should take (round 30 found three of those:
  EVALTYPE/APPLYTYPE/PRINTTYPE).  Each further head needs a hand-written legal
  baseline, emitted paired with its surplus so a bad baseline is visible, and
  no I/O SUBR among them (round 30: `<IMAGE 65 0>` wrote to the terminal and
  made the rest of its batch unreadable).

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
not.  Three batteries have run against that boundary, each finding what the
one before it structurally could not:

| | | |
|---|---|---|
| `errforms` | illegal calls, compares BANNERS | a wrong VALUE is invisible |
| `valforms` | 134 legal calls, compares VALUES | one feature at a time |
| `intforms` | 61 composite forms, two features meeting | the two lines above |

The entry above came from the third
(reports/2026-08-16-round24-the-interaction-battery.md), which also found
the fourth gate: a defect can pass in-process, pass through
`Reader(src, interp)`, pass the REPL on piped stdin, and fail only on the
INTERACTIVE listener -- where an error becomes a nested LISTEN instead of
the Python exception a resilient loader quietly skips.

What no battery has probed: anything the manuals do not describe.
