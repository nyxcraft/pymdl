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

Note: the manual PDFs have **no text layer** (scanned). The `.mud` and `.mcr`
sources are the machine-readable spec.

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
`RESTORE-GAME`, `WINNING?`, `SAVE`); see [PHASE0.md §6](PHASE0.md).

## Copied-in files log

Record every file copied from a reference into this repo, so provenance is clear.

| Copied to | From | When | Why |
|---|---|---|---|
| _(none yet — source is read from the sibling clone above)_ | | | |
