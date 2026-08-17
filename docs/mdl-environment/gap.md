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
  It IS apples-to-apples: the corpus NBIN pymdl loads and the one behind the
  image's `,FR&` are byte-identical (same md5 under 7005458 and 9006255), and
  the era's is an RSUBR, so the same binary produces different output.
  The interpreted and compiled write sequences agree exactly up to the first
  tab -- `'\n'`, `'0'`, `'  '`, `'LISTEN'`, `'\t'` at columns 0/0/1/3/9 --
  and only the compiled one then emits a second tab from column 16.

  **Three mechanisms ruled out and one still open**, so the next attempt
  need not re-walk them:
  1. the bridge hands back a channel COPY (`_channel_of` resolved to the
     interpreter's own object by number -- no change);
  2. compiled WRITES do not advance the column (traced: they do, exactly);
  3. compiled READS get a stale channel (`_unmarshal` returns the live object
     with the live column);
  4. *(NOT ruled out -- the disproof was bad.)*  The channel's RENDER into
     machine memory going stale between the outermost-entry
     `_boundary_refresh` calls was dismissed on `mar.vecs` being empty, but
     that was read BEFORE the run populated it: after `<FR&>` there are six
     registered vectors.  A per-service resync of the channel changed
     nothing, and none of the six IS the console channel -- but "the channel
     is never rendered" is not established, and this remains open.

  What a machine-level trace adds: at the decision point the compiled code
  reads address `441104` and gets **0**.  That address belongs to no
  registered vector and has no `owner`/`_objects` entry, and whether the read
  is the branch's input or merely nearby is not established either.

  Reasoning from `frmsp.mud` misleads: the vendored source emits the row
  number's spaces as two writes where the NBIN emits one, so the 1975 binary
  is not that source.  Witnessed by the xfail on
  tests/test_era_binaries.py::test_compiled_frame_printer_runs.


## Argument checking

- A surplus argument is checked only for the **86 SUBRs measured so far**
  (`argcheck.MOST`; rounds 27-33, reports/2026-08-16-round27-the-surplus-sweep.md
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
