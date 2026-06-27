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
(`tools/census.py`); LSRTNS dependency drops out (version-gated <100); load order
`defs→makstr→rooms→dung→act1→act2→act3→np`; a tiny prelude (`TELL`/`NEWSTRUC`/
`FLAGWORD`/`PSETG`/`MSETG`) must be supplied; and the cloned source is missing 7
game symbols (driver/combat/save) to fill from the binary save in Phase 4–5.

**Phase 1 is DONE** (2026-06-27) — see [PHASE1.md](PHASE1.md). Reader + types +
printer + read-print REPL, 65 tests green; 8/9 real Zork source files round-trip
(dung.56 needs the Phase-4 `{}` game macro).

Next: execute **Phase 2** (evaluator + ~40 essential SUBR/FSUBRs).
