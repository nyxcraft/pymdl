# Phase 4 — Load the Zork source (results)

Dated 2026-06-27. Implements [PLAN.md §6](PLAN.md) Phase 4. **Status: complete —
all ten source files load and evaluate 100%; the full game world is in memory.**
121 tests green.

## Result

```
defs   87/87    makstr 28/28   act1 146/146   act2 60/60   act3 32/32
rooms 146/146   patch  17/17   np    34/34     melee 37/37  dung 572/572
```

Loaded world (via `python -m pymdl.zork`): **145 rooms, 297 objects, 273 words,
181 actions**. `<FIND-ROOM "WHOUS">` is "West of House" with 8 exits; the mailbox
exists; `,PLAYER` is an `ADV` starting West of House.

## Strategy (hybrid)
Load the eight original 1977 files from the PDP-10/zork-1 clone, plus two
reconstructed files under [src/zork/zork-1977-12-15/src/](../src/zork/zork-1977-12-15/src/) (`78melee.mud`,
`77patch.mud` — provenance in [REFERENCES.md](REFERENCES.md)); supply the prelude
macros (TELL/NEWSTRUC/FLAGWORD/PSETG/MSETG/prim) in Python. Authoritative order
([pymdl/zork.py](../pymdl/zork.py)):
`prim → defs → makstr → tell → act1 → act2 → act3 → rooms → patch → np → melee → dung`.

## Key things implemented / discovered

1. **The `{}` read-macro.** `#TYPE { a b c }` reads as the constructor call
   `<TYPE a b c>` (exactly heasm66's mechanical conversion of dung.56); plain
   `#TYPE obj` stays CHTYPE. This alone made dung.56 parse (572 forms).
2. **OBLIST-keyed globals.** GVAL/SETG are keyed by **(name, oblist)**, not name
   alone. This separates vocabulary atoms interned in WORDS/ACTIONS/ROOMS/FLAG
   from same-named functions in the default oblist — without it the direction
   word `EXIT` clobbered the `EXIT` constructor, etc.
3. **FIX/OFFSET as applicables.** `<N struct>` = `NTH`, `<N struct val>` = `PUT`
   (the EXIT constructor uses `<1 .PAIRS>` / `<2 .PAIRS>`). This unblocked all
   room/exit construction (dung 279 → 542).
4. **Bootstrap OBLISTs + associations.** The environment (not the game source)
   creates the WORDS/ACTIONS/ROOMS/OBJECTS/FLAG/DIRECTIONS oblists and the
   `<GET <atom> OBLIST>` associations; `,ROOM-OBL`/`,OBJECT-OBL` point at the
   ROOMS/OBJECTS oblists so interned atoms carry the `!-ROOMS`/`!-OBJECTS`
   trailers the source references.
5. DEFINE made permissive (flat-namespace false positives); `LOOKUP` lenient on
   a non-OBLIST (env-probe code); `<MIN>`/`<MAX>` no-arg identities (BIGFIX).

## Not yet done → Phase 5 (run Zork)
The world is loaded but the **game loop is not running**. Needed to actually play:
- `START` / the main listener loop and `SDRIVER` (the parser driver in np).
- `READ`/`PARSE` + TTY input channel.
- The real **TELL** token language (`D`/`N`/`C`/CR…) from `81tell-repl.mud`
  (ours is provisional) — needed for room/combat descriptions.
- `SAVE`/`RESTORE` primitives (patch's DO-SAVE/DO-RESTORE call them).
- Exercise: "open mailbox / read leaflet / N / …" and diff vs. the Route C oracle.
