# Phase 5 — Run Zork (results)

Dated 2026-06-27. Implements [PLAN.md §6](PLAN.md) Phase 5. **Status: the goal
line is reached — Zork boots and is playable.** 126 tests green.

## It runs
`python -m pymdl.zork` (or `pymdl.zork.play([...])`) boots the 1977 MDL Zork and
runs the real command loop. A verified transcript:

```
Welcome to Dungeon.

You are in an open field west of a big white house, with a boarded front door.
There is a small mailbox here.
> open mailbox      Opening the mailbox reveals a leaflet.
> read leaflet      WELCOME TO DUNGEON  ...(full leaflet)...
> south             You are facing the south side of a white house...
> east              You are behind the white house...
> open window       With great effort, you open the window far enough to allow entry.
> enter house       You are in the kitchen ... a sack ... A bottle ... contains: water
> west              You are in the living room ... trophy case ... elvish sword ...
> take sword        Taken.
> move rug          With a great effort, the rug is moved ... a closed trap-door appears.
> open trap door    The door reluctantly opens to reveal a rickety staircase
                    descending into darkness.
```

Navigation tracks rooms, the parser handles verbs + objects + directions, objects
are taken/manipulated, containers and the environment render authentically.

## How the loop works
Zork uses MDL's own listener as its game loop: `START` sets `WINNER`/`HERE` and
prints the banner, then `RDCOM` is the command loop — `ROOM-INFO` (describe) →
`READSTRING` from `INCHAN` → `LEX` → `EPARSE`/`SPARSE`/`SYN-MATCH` (parse) →
dispatch the verb's action via `APPLY-RANDOM` → run `,DEMONS` (the clock). See
[pymdl/zork.py](../pymdl/zork.py) `play()`.

## What it took (the run-time fixes)
- **I/O layer**: `READSTRING`/`READCHR`/`PRINTSTRING`, TTY `INCHAN`/`OUTCHAN`
  channels (nested cells for `<PUT <1 <BACK ,INCHAN>> …>`), a real `TELL`.
- **String storage reworked to shared store+offset** (like structures), so the
  parser's buffer protocol (`READSTRING` fills a buffer; `LEX` walks it with
  `REST`/`BACK`; `PUT`/`SUBSTRUC` write in place) works. This was the crux.
- **`SUBSTRUC` with a destination** writes into a fixed-size buffer in place
  (LEX's word buffers) instead of returning a shrinking copy.
- **`IVECTOR`/`ILIST` re-evaluate a FORM init per element** (`<IVECTOR 10 '<…>>`
  → 10 distinct buffers) — needed for `LEXV`.
- **`==?` compares ATOMs by name+oblist** (atoms aren't physically interned) —
  without it the parser's `<==? .VAL WIN>` success check failed and every
  command fell through to syntax-matching with a bad value.
- **FIX/OFFSET applicable on STRINGs** (`<N str>` = NTH/PUT char).
- **DEFINE/FUNCTION activation names** (`<DEFINE SPARSE WIN (…) …>`).
- Runtime helper predicates via the game's `TRNN` macro (`OVIS?`/`CAN-TAKE?`/…),
  bootstrap globals (`RAW-SCORE`, `TENEX?`, …), and standard builtins
  (`BITS`/`GETBITS`/`TUPLE`/`ERROR`/`UNWIND`/`PARSE`/`IMAGE`/…).

## Known tail (next iteration)
Not every verb/clock path is complete yet — e.g. `turn on lamp` and some
post-turn demon paths raise "not applicable". `SAVE`/`RESTORE` are stubs. The
interactive loop reports an unfinished path and stops rather than crashing. The
[Dungeon walkthrough](https://example/archived) is the natural acceptance corpus:
drive it as a transcript and fix each failing verb/demon, diffing against the
Route C oracle. Note version drift (the walkthrough targets Dungeon 3.1; we run
the 1977 source) — some rooms/verbs differ.
