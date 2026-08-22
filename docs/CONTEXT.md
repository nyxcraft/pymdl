# Context & handoff

Captures the decisions and findings from the planning conversation so a fresh
conversation started in `~/pymdl` has full context. (Dated 2026-06-27.)

## Goal

Recreate MDL (MUDDLE) in Python and **run the original Zork**. "Be complete"
(implement the full documented language) is a stretch goal, not the bar for done.

## How we got here (decisions)

1. Studied the archive at `/home/su-nkisseberth/muddle` — it's an MDL preservation
   repo (manuals + MDL-in-MDL interpreter + PDP-10 assembly + binaries).
2. User chose: produce a **plan/spec first**, then build. → [PLAN.md](PLAN.md).
3. Goal sharpened to **"run Zork."**
4. Key discovery: **no Zork source is in the muddle archive** — only
   `lcml/madadv.save`, a binary 36-bit MDL SAVE heap image.
5. User supplied **https://github.com/PDP-10/zork-1** = the actual 1977 MDL Zork
   *source*. This is the unlock: load source instead of decoding the binary save.
6. User chose to start a clean repo at `~/pymdl`, keep `muddle` as a read-only
   reference, and copy in pieces as needed. (This repo.)

## Key technical findings

- `madadv.save` header = ASCII `104 ` → MDL version-104 SAVE format. `strings`
  shows the full Zork world (`LIVING-ROOM`, `TROLL`, `DUNGEON`, …).
- That save has **0 `RSUBR`** markers but **46 `FUNCTION`s** → the game is
  *interpreted* MDL, not compiled PDP-10 code. Good sign for a pure-Python run.
- Manual PDFs are **scanned images, no text layer** — spec mining must use the
  `.mud`/`.mcr` sources, or OCR the manual sections we need.
- SAVE/RESTORE binary format is documented in
  `/home/su-nkisseberth/muddle/sumex/save.mcr083` (748 lines) — only needed if we
  ever do Route A (we don't, by default).
- **Line endings (CR vs CRLF).** MDL follows the PDP-10 (ITS/TENEX/TOPS-20)
  convention: the *significant* end-of-line character is **CR (ASCII 13)**, and
  text/source files on disk are **CRLF**-terminated (CR then LF). MDL *output*
  emits CRLF — `<CRLF>` and the REPL's automatic newline "print a carriage-return
  and line-feed" (manual §11.1.2.5, §2); `PRINT`/`PRIN1`/`PRINC` deliberately do
  **not** add an LF after a CR (§11.8, for overstriking). Character-level line
  scanners test for CR=13 — e.g. the §11.8 `TYI` "read until end of line" idiom
  `<==? 13 <ASCII <TYI>>>`, and ZAP's `FLUSH-COMMENT`
  `<REPEAT () <AND <==? <READCHR> <ASCII 13>> <RETURN>>>`. **But** the MDL *reader*
  treats CR, LF, tab, space, form-feed, vtab as equivalent token separators
  (§2.4, §5, §15.1), so reading MDL *source* is EOL-agnostic; CR-vs-CRLF only
  matters to code doing raw character/line scanning (READSTRING-to-CR, ZAP's
  `.zap` text). **pymdl consequence:** `<OPEN "READ" ...>` reads with
  `newline=""` (`subrs/system.py`) so CR survives — Python text mode's
  universal-newline translation would strip it and hang any CR=13 scan (this was
  the ZAP pass-1 stack-overflow, `docs/reports/2026-06-29-HANDOFF-...read_char`).
  pymdl's reader already treats CR/LF as whitespace, so preserving CR is safe for
  ordinary source loading.

## Chosen approach (see PLAN.md for detail)

- **Route B (primary):** Python MDL interpreter + `FLOAD` the `zork-1` source.
- **Route A (fallback):** decode the binary `madadv.save` — off the critical path.
- **Route C (oracle):** PDP-10 emulator + archive's `mdl104.exe` + RESTORE — used
  to diff our Python transcripts against the real thing.

## Target architecture

Package `pymdl/`: `types`, `oblist`, `reader`, `printer`, `env`, `eval`,
`subrs/`, `decl`, `gc`, `save` (fallback), `repl`, `zork`. Details in
[PLAN.md §4](PLAN.md).

## Phases / milestones

0. Feasibility spike — clone `zork-1`, scan for the exact builtin set + load
   order, stand up the emulator oracle.
1. Reader + types + printer + REPL (round-trip).
2. Evaluator + ~40 essential SUBR/FSUBRs; run small manual examples.
3. Builtin breadth (the Phase-0 work-list) + optional `#DECL`.
4. `FLOAD` the Zork source in dependency order; fix gaps per file.
5. Run Zork; diff transcripts vs. the oracle. **Goal line.**
- Stretch: full SUBR set, faithful error/LISTEN + DDT, `SAVE` writer, load
  arbitrary `.mud`, eventually the MIM compiler.

## Immediate next action

**Phase 0 is DONE** (2026-06-27) — gate PASSED, see [PHASE0.md](PHASE0.md).
Key results: source is interpreted MDL; ~120 ordinary MDL primitives needed
(`~/zork-archive/tools/census.py`); LSRTNS dependency drops out (version-gated <100); load order
`defs→makstr→rooms→dung→act1→act2→act3→np`; a tiny prelude (`TELL`/`NEWSTRUC`/
`FLAGWORD`/`PSETG`/`MSETG`) must be supplied; and the cloned source is missing 7
game symbols (driver/combat/save) to fill from the binary save in Phase 4–5.

**Phases 1 & 2 are DONE** (2026-06-27) — see [PHASE1.md](PHASE1.md),
[PHASE2.md](PHASE2.md). Phase 1: reader + types + printer + REPL (8/9 real Zork
files round-trip). Phase 2: evaluator + ~82 builtins (recursion, MAPF, PROG/
REPEAT, OPTIONAL/AUX, segments, 36-bit FIX). 103 tests green. Foundational
semantics confirmed from the online manual: atoms self-evaluate; FORM head uses
GVAL-then-LVAL.

**Phase 3 is DONE** (2026-06-27) — see [PHASE3.md](PHASE3.md). Shared
substructures (REST views + TOP/BACK), associations, oblists+interning, the
prelude macros (NEWSTRUC/FLAGWORD/PSETG/MSETG + OFFSET type), bitwise ops, real
DEFMAC macro-expansion, system/interrupt stubs. ~120 builtins, 118 tests green.
**defs/makstr/act1/act2/act3 load 100%; rooms/np ~99%** — remaining gaps are
Phase-4 load-order matters.

**Phase 4 is DONE** (2026-06-27) — see [PHASE4.md](PHASE4.md). **All 10 source
files load and evaluate 100%**; the full world is in memory (145 rooms, 297
objects, 273 words, 181 actions; WHOUS/"West of House" with 8 exits, PLAYER an
ADV). Hybrid load via `python -m pymdl.zork`. Keys: the `{}` read-macro
(`#TYPE{...}`→`<TYPE ...>`), OBLIST-keyed globals (name,oblist), FIX/OFFSET as
NTH/PUT applicables, bootstrap oblists+associations. 121 tests green.

**Phase 5 reached the goal line** (2026-06-27) — see [PHASE5.md](PHASE5.md).
**Zork boots and is playable**: `python -m pymdl.zork`. Verified opening — open
mailbox, read leaflet, navigate the house, enter kitchen/living room, take sword,
move rug, open trap door — all with authentic output. 126 tests green. Crux fixes:
String reworked to shared store+offset (parser buffer protocol), SUBSTRUC-into-
dest, IVECTOR per-element FORM init, ==? on atoms by name+oblist, FIX/OFFSET
applicable, DEFINE activation names, I/O layer + real TELL.

Remaining tail: some verb/demon paths (e.g. `turn on lamp`, post-turn clock) and
SAVE/RESTORE are incomplete. Next: drive the Dungeon walkthrough as a transcript,
fix each failing verb/demon, diff vs. the Route C oracle (note 3.1-vs-1977 drift).
