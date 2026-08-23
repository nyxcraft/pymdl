# Reference material

Two external sources drive this project. `pymdl` itself stays self-contained; we
copy in only specific files we need (and note each copy here).

## 1. The MDL preservation archive — `/home/su-nkisseberth/muddle`

A git repo archiving MDL/Muddle. **Source of truth for language semantics.**
Not a dependency we vendor wholesale — we read it and copy pieces in deliberately.

| What | Path | Use |
|---|---|---|
| The MDL Programming Language (Galley & Pfister) | [doc/MDL_Programming_Language.pdf](/home/su-nkisseberth/muddle/doc/MDL_Programming_Language.pdf) | Authoritative manual / spec (scanned images — OCR needed) |
| Primer / Environment / DDT papers | [doc/](/home/su-nkisseberth/muddle/doc/) | Secondary spec; DDT = error/debug model |
| MIM design document (text) | [doc/SYS.18.01.mss](/home/su-nkisseberth/muddle/doc/SYS.18.01.mss) | Machine-Independent MDL VM design |
| MIM: MDL interpreter written in MDL | [mim/development/mim/](/home/su-nkisseberth/muddle/mim/development/mim/) | 222 `.mud` files — cleanest readable runtime spec |
| MIM vs classic MDL notes | [mim/mim.txt](/home/su-nkisseberth/muddle/mim/mim.txt) | Type/feature differences to be aware of |
| SUMEX interpreter (PDP-10 assembly) | [sumex/](/home/su-nkisseberth/muddle/sumex/) | Ground-truth behavior; `save.mcr083` = SAVE/RESTORE format |
| ITS Muddle (PDP-10 assembly) | [MUDDLE/](/home/su-nkisseberth/muddle/MUDDLE/) | Earliest interpreter |
| Compiled binaries | [lcml/](/home/su-nkisseberth/muddle/lcml/) | `mdl104.exe` (oracle interpreter), `madadv.save` (Zork save image) |

Note: the local manual PDFs have **no text layer** (scanned). But a **full HTML
transcription of "The MDL Programming Language" is online** and is now our primary
language reference: <https://mdl-language.readthedocs.io/> (per-chapter; e.g.
ch.4 Values of Atoms, ch.5 evaluation, ch.7 structures, ch.14 DECL). The `.mud`
and `.mcr` sources remain the ground-truth for edge cases.

Key semantic confirmed there (foundational for the evaluator): EVAL of a FORM
examines the first element; if it's an ATOM, its value is taken **global then
local** (GVAL before LVAL). A bare ATOM evaluated elsewhere yields its LVAL.

## 2. The Zork MDL source — https://github.com/PDP-10/zork-1

1977 MDL Zork (MIT "Tapes of Tech Square" collection). **This is what we run.**

```
zork/lcf/ defs.63           ; macros + type/struct definitions  (load FIRST)
          rooms.98 rooms.99 ; room definitions
          dung.56 / dungz.56; dungeon map  (dung.56 = decrypted, use this)
          act1.37 act1.38   ; action routines
          act2.27 / act2z.27; actions      (act2.27 = decrypted, use this)
          act3.13           ; actions
          np.92 np.93       ; the parser
          makstr.7          ; string builder
          *.nbin            ; compiled binaries — IGNORE (we load source)
zork/madman/ madadv.save omadad.save madadv.help
```

Proposed load order: `defs → rooms → dung → act1 → act2 → act3 → np → makstr`
(confirm in Phase 0).

**Clone location (Phase 0):** `git clone https://github.com/PDP-10/zork-1` →
`/home/su-nkisseberth/zork-1` (read-only sibling; not vendored). The `tools/`
scanners read from there. Note: this source is **~95% complete** — 7 game
symbols are missing (`STARTER`, `ADD-MELEE`, `BLOW`, `SAVE-GAME`,
`RESTORE-GAME`, `WINNING?`, `SAVE`) -- the ToTS tape extraction lacks the
driver, combat and save files.

## 3. MDL interpreter source archive — https://github.com/MITDDC/mdl-1971-1987

The MDL/Muddle **interpreter** source across versions 54/55/post-55 (ToTS
collection): MUDSYS (interpreter), COMPIL/NCOMPI (compiler), MPROG (assembler),
runtime. Directories are tape/date codes; version markers appear as suffixes
(`agc.mud55`, `squoze.tab104`, `agc.mbt104`). **Our `madadv.save` is MUDDLE
version 104**, so the `squoze.tab104`/`agc.mbt104` files (dirs `7005458`,
`9006255`) are the matching-era system, and `mdl/100159/mdl/int/save.mid.176`
is the **SAVE/RESTORE source** — the v104-era format spec for Route A.

### MDL language manual (vendored into `docs/mdl/`) — taradinoc/mdl-docs

*The MDL Programming Language* (Galley & Pfister, MIT LCS 1979) in Markdown,
vendored from https://github.com/taradinoc/mdl-docs — the authoritative spec we
check pymdl against. See [`docs/mdl/README.md`](mdl/README.md). **Measured SUBR
coverage vs Appendix 2: 149/266 (~56%)**, 169 builtins total (14 general-purpose
SUBRs added from the manual — see `pymdl/subrs/spec_subrs.py`); the remaining
gaps are compiled-code/RSUBR, IPC/networking, coroutines, the real interrupt+GC
layers, locatives, and transcendental math — none used by 1977 Zork.

Use: (a) finish the Route A save decode (save.mid.176 = the paged format spec),
(b) cross-check pymdl builtin/type semantics against ground-truth assembly.
Exact version↔file mapping is still being pinned down (the date-coded dirs don't
map 1:1 to MUDDLE version numbers).

## Copied-in files log

Record every file copied from a reference into this repo, so provenance is clear.

| Copied to | From | When | Why |
|---|---|---|---|
| `src/zork/zork-1977-12-15/src/78melee.mud` | **authentic** `MITDDC/zork-1978-01 zork/lcf/melee.105` (verified == heasm66 copy) | 2026-06-27 | Phase 4 (hybrid): the 1978 melee/combat the 1977 source is missing (`ADD-MELEE`, `BLOW`, `WINNING?`, `*-MELEE` tables). Now stored **verbatim** from the MIT archive (tabs/LF, authentic `OFFSET` DECLs). |
| `src/zork/zork-1977-12-15/src/77patch.mud` | heasm66/mdlzork `mdlzork_771212/patched_confusion/77patch.mud` | 2026-06-27 | Phase 4 (hybrid): driver/save glue (`OBJECTS`, `DO-SAVE`/`DO-RESTORE`, `START-ZORK`, TELL bit-flags). Not a game-source file — a pymdl shim; no authentic counterpart. sha1 ef004cc7 |
| `src/pymdl/mdl/mat.mud` | **authentic** `MITDDC/mdl-1971-1987 mdl/5609/mdllib/mat.mud.1` | 2026-06-30 | MAT (Muddle ATsign) 1.4, K. Shane Hartman, MIT LCS, 1982 — the portable MDL cross-reference listing program. Vendored **verbatim** (no NULs; MIT-licensed archive) and run end-to-end on pymdl to produce a real listing + symbol table + cross-reference (`tests/test_mat.py`). |
| `src/pymdl/mdl/inquire.mud` | **authentic** `MITDDC/mdl-1971-1987 mdl/9006255/mprog2/inquir.1` | 2026-06-30 | MUDINQ — the MDL-IPC device interface (env-manual ch8.3): the `INQUIRE` package formulates and sends an inquiry to a target MDL and prints its reply. Vendored **verbatim** (no NULs; MIT-licensed archive); loads and rides pymdl's IPC device (`tests/test_mudinq.py`). |

The 8 original 1977 files are still read from the sibling clone; only these two
genuinely-missing pieces are vendored (the "hybrid" strategy).
TELL/NEWSTRUC/FLAGWORD/prim helpers remain our Python prelude.

### Version verification against the MIT DSpace archive (MITDDC org) — 2026-06-27

The canonical archive is the **MITDDC** GitHub org (MIT Distinctive Collections),
holding several dated Zork snapshots plus the MDL language source:

- `MITDDC/zork` — *1977* Zork. **Byte-identical to our `zork-1` base** for all 8
  loaded files (`defs.63 act2.27 dung.56 np.93 rooms.99 act1.38 act3.13 makstr.7`,
  diff -q clean). → our base genuinely **is** the authentic 1977 version. ✓
- `MITDDC/zork-1978-01` — Jan 1978. Source of the authentic `melee.105` (== our
  `78melee.mud`, content-identical modulo whitespace + the obsolete `NOFFSET`
  tweak, now reverted to authentic `OFFSET`). Also has `defs.89 np.168 act1.71
  act2.37 act3.18` and `.nbin` compiled binaries.
- `MITDDC/zork-1977-07`, `MITDDC/zork-1978-04`, `MITDDC/zork-1989-01` — other
  snapshots; `MITDDC/mdl-1971-1987` — the MDL interpreter/prim library.

### Prelude reconstruction validated against authentic prim source — 2026-06-27

`MITDDC/zork-1977-07` holds the authentic prim/macro environment our Python
prelude stands in for (`taa/tell.35`, `marc/defs.81`–`.87`, `marc/nparse.*`,
`marc/mazer.*`, `marc/tvguts.*`). Cross-checking our reconstructions:

- **TELL** — `tell.35` is hand-written **PDP-10 MDL assembly** (`PUSH`/`JRST`/
  `PUSHJ`/`INTERNAL-ENTRY`, compiled-for-speed). There is **no high-level MDL
  source** to load → our Python `f_tell` reimplementation is the faithful
  equivalent, not a shortcut.
- **MSETG** — authentic (`defs.87:1`) is `<DEFINE MSETG (FOO BAR) <SETG .FOO
  .BAR> <MANIFEST .FOO>>`. Ours is `setg`; `MANIFEST` only marks a global as a
  compile-time constant (a no-op in an interpreter) → behaviorally identical.
- **PSETG** — "pure SETG" (read-only/GC hint); the hint is a no-op for us →
  `setg` is faithful.
- **NEWSTRUC / FLAGWORD** — not high-level MDL anywhere in the game tree (deeper
  MDL library / assembly); Python reimplementation justified. `}defs.1` is a
  compiled binary, not text.

Net: the hybrid strategy is sound — every reconstruction either has no loadable
source (assembly) or matches the authentic high-level definition behaviorally.

**"Defined nowhere" mystery resolved:** the MDL source files contain high-bit
chars, so `file` calls them `data` and plain `grep` skips them as binary. With
`grep -a`, the clock system is authentic 1977 source — `CEVENT` in `makstr.7:1`,
and `CLOCK-DEMON`/`CLOCK-INT`/`CLOCKER` (a `HACK`) in `rooms.99:1618-1660`,
registered via `<ADD-DEMON <SETG CLOCKER ...>>`. **Verified ticking**: the lamp's
`LNTIN` event counts 350→349 (lit)→346 (after 3 turns), so all timed puzzles
(lamp battery, candles, match, dynamite fuse, safe) run authentically.


## The Zork tools

`autoplay.py`, `dungeon_map.py`, `playthrough.py`, `census.py` and
`save_decode.py` live in `~/zork-archive/tools/` beside the corpus they drive.
They are about the GAME, not about MDL: pymdl is an MDL implementation, and a
tool that only makes sense with Zork loaded belongs with Zork.  Older reports
still name them under `tools/`, which is where they were when those were
written.
