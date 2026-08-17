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

## The output COLUMN

- **The compiled frame printer indents one tab too far.**  `<FR&>` from
  MUDBUG;FR& NBIN prints `0  LISTEN^I^I[]` where the 55 prints
  `0  LISTEN^I[]` (`cat -A` on the live image, 2026-08-17).  **Mechanism not
  identified** -- what is measured:
  - it appears only with PP loaded (which the boot now does); pymdl's own
    INDENT-TO stand-in agreed, PP's authentic one does not;
  - the same frame printer run INTERPRETED prints one tab;
  - pymdl's side of the channel is sound -- every write during the run goes
    to the one console object and its column traces 0/1/3/9/16/24/26 exactly,
    and every CHANNEL the compiled code unmarshals IS that object with that
    live column.
  Two plausible mechanisms were checked and are ruled out: the bridge handing
  back a channel COPY, and compiled writes failing to advance the column.
  Reasoning from `frmsp.mud` misleads -- the vendored source emits the row
  number's spaces as two writes where the NBIN emits one, so the 1975 binary
  is not that source.  Witnessed by the xfail on
  tests/test_era_binaries.py::test_compiled_frame_printer_runs.
- **The listener's echo is counted into the column.**  MDL 55 (2026-08-17)
  answers `<PROG () <PRINC "ABC"> <LINPOS .OUTCHAN>>` **3** and pymdl **22**:
  the era's column is 0 when evaluation begins, pymdl's still carries the
  echoed input line.

## ROOT contents

- **46 atoms the 55 has interned in ROOT are not interned in pymdl's** --
  process states (RUNNING RUNABLE RESUMABLE BLOCKED DEAD), DECL keywords
  (BOOLEAN OPT OPTIONAL TO ELSE), reader tables (READ-TABLE PARSE-TABLE
  PARSE-STRING), the loader/GLUE names, COMMENT, TENEX?, and others.  pymdl
  makes them as values without interning, the same class round 24 closed for
  twelve boot globals: `<GET <OBLIST? RUNNING> OBLIST>` is ROOT on the 55.
  Comparable for the first time now that PP and EDIT are loaded on both sides
  (round 24 read the whole 419-vs-455 gap as PP/EDIT, which was incomplete);
  pymdl's ROOT is 469 to the image's 455, so it is a superset with these 46
  missing rather than a subset.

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
