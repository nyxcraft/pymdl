# Phase 0 — Feasibility spike (results)

Dated 2026-06-27. Executes the Phase-0 checklist from [PLAN.md §6](PLAN.md).
**Gate verdict: PASS — proceed with Route B.**

## What was done

1. Cloned the Zork source: `git clone https://github.com/PDP-10/zork-1` →
   `/home/su-nkisseberth/zork-1` (read-only sibling, *not* vendored).
2. Read `defs.63`, `dung.56`, `act1.38`, `makstr.7` — confirmed **interpreted MDL
   source** (no compiled RSUBRs in the source path).
3. Ran a FORM-head census over the canonical source files + dependency analysis
   → the bounded builtin work-list, the standard-prelude dependency, the load
   order, and a source-completeness check. Tool: [../~/zork-archive/tools/census.py](../~/zork-archive/tools/census.py).
4. Located the Route C oracle pieces (SIMH `pdp10`, `mdl104.exe`, `madadv.save`).

## Findings

### 1. The source is interpreted MDL — confirmed
`defs.63` opens with `NEWTYPE`/`NEWSTRUC`/`DEFMAC`/`FLAGWORD`, heavy `#DECL`, and
explicit `FORM`-building. Classic MDL surface, no PDP-10 assembly in the game
source itself. (The decrypted `dung.56`/`act2.27` are plain source too.)

### 2. The LSRTNS dependency does NOT apply to us
[defs.63:1](/home/su-nkisseberth/zork-1/zork/lcf/defs.63#L1) is
`<AND <L? ,MUDDLE 100> <USE "LSRTNS">>` — LSRTNS is loaded **only on MUDDLE
older than version 100**. Our target is **version 104**, so LSRTNS is never used.
(The `lsrtns.mud.20` in the archive is also a *different* LSRTNS — a
contact-database package — not the relevant one. Irrelevant either way.)

### 3. Builtin work-list is bounded and ordinary (~120 MDL primitives)
After subtracting locally-defined names and struct accessors, the source calls
~120 standard MDL SUBR/FSUBRs. The full ranked list is regenerable via
`python3 ~/zork-archive/tools/census.py`. Grouped by the planned `pymdl/subrs/` modules:

- **arith/compare:** `+ - * / MOD MIN MAX ABS RANDOM  ==? N==? =? G? L? G=? L=? 0? 1?  FIX FLOAT`
- **structure:** `PUT GET NTH REST TOP BACK LENGTH EMPTY? MEMQ MEMBER SUBSTRUC PUTREST  VECTOR LIST UVECTOR TUPLE IVECTOR IUVECTOR ISTRING STRING`
- **loop/control:** `COND AND OR NOT  MAPF MAPR MAPLEAVE MAPSTOP  PROG REPEAT RETURN AGAIN  APPLY EVAL`
- **type machinery:** `CHTYPE CHUTYPE TYPE? PRIMTYPE NEWTYPE ALLTYPES TYPE-CODE TYPE-WORD GETYP EVALTYPE APPLYTYPE APPLICABLE?`
- **atom/oblist:** `LOOKUP INSERT MOBLIST SPNAME ROOT GASSIGNED? ASSIGNED?  GDECL MANIFEST BLOCK ENDBLOCK SNAME USE`
- **I/O (TTY-centric):** `PRINC PRIN1 PRINT PRINTSTRING CRLF READSTRING READCHR PARSE UNPARSE IMAGE ASCII  OPEN CLOSE CHANNEL FILE-LENGTH ACCESS RESET DSKDATE`
- **defn/eval:** `DEFINE FUNCTION FORM QUOTE SET SETG  SUBSTITUTE VALUE`
- **interrupts/errors:** `ERROR ERRET UNWIND HANDLER EVENT DISMISS INT-LEVEL ON OFF DISPATCH`
- **system:** `QUIT GC BLOAT SLEEP UNAME GXUNAME GETSYS`

No `RSUBR`/compiled-code calls — pure-Python implementation suffices.

### 4. A small standard prelude must be supplied
These are used by Zork but are MDL *library* macros, not in the Zork source and
not (the relevant) LSRTNS — they were resident in the v104 environment:

| Macro | Role | Source for us |
|---|---|---|
| `TELL` (552 calls) | output macro (PRINC/PRIN1/CRLF by arg type) | reconstruct (well-known) |
| `NEWSTRUC` (11) | struct definition → generates accessor SUBRs | ref: `muddle/mim/development/mim/vax/mimlib/newstruc.mud` |
| `FLAGWORD` | bit-flag accessor generator | reconstruct (small) |
| `PSETG` / `MSETG` | SETG variants (pure/manifest) | reconstruct (trivial) |

These become a `pymdl` prelude loaded before the Zork files.

### 5. Load order (authoritative)
No `FLOAD` directives are in-repo (the original used an external command file).
The **working** order comes from heasm66/mdlzork's `77loadall.mud` (a runnable
reconstruction — see §6). Note `prim` loads first and **`dung` loads LAST**
(it instantiates the world via `ADD-OBJECT`/`ADD-MELEE`, so every definition must
already exist):

```
prim → defs → makstr → tell-repl → act1 → act2 → act3 → rooms → patch → np → melee → dung
```
where `prim`/`tell-repl`/`melee`/`patch` are the supplied prelude + reconstructed
files (§6). Globals resolve at call-time, so residual forward references are fine;
load incrementally in Phase 4 and fix gaps as they surface.

### 6. ⚠ The source is INCOMPLETE — 7 game symbols are missing
This is the one finding that updates the plan. The ToTS tape extraction lacks the
driver/combat/save files. Referenced-but-never-defined (and not MDL primitives):

| Symbol | What it is |
|---|---|
| `STARTER` | game init/entry (`<SET STV <STARTER>>`) |
| `ADD-MELEE` (6×) | combat setup (called all over `dung.56`) |
| `BLOW` (3×) | combat/explosion action (in `act1`) |
| `SAVE-GAME` / `RESTORE-GAME` | save/restore verbs (wrap MDL `SAVE`/`RESTORE`) |
| `WINNING?` | win-state predicate |
| `SAVE` | the MDL SAVE primitive itself |

**Resolution (found):** [heasm66/mdlzork](https://github.com/heasm66/mdlzork)
`mdlzork_771212/` vendors our exact source (its `original_source/*` files are
**byte-identical** to our clone — verified) plus a runnable reconstruction in
`patched_confusion/`. The gap is filled there:

| Missing | Supplied by | Vintage |
|---|---|---|
| melee: `ADD-MELEE` `BLOW` `WINNING?` `MELEE` `*-MELEE` | `78melee.mud` | 1978 (+1 ver) |
| `TELL` `STARTER` `GET-NAME` | `81tell-repl.mud` | 1981 |
| prelude: `NEWSTRUC` `FLAGWORD` `PSETG` `MSETG` | `81prim.mud` | 1981 |
| `SAVE-GAME`/`RESTORE-GAME` | not recovered; `77patch.mud` inlines `<SAVE>`/`<RESTORE>` | glue |

So the 8 core files are exact-1977; melee/tell/prim are slightly-later
substitutes (the only surviving 1977 originals are inside `madadv.save`).

**Mining `madadv.save` for exact-1977 versions — feasible.** The image holds all
these atoms (51,278 recoverable pnames; `BLOW`/`STARTER`/`SWORD-MELEE`/melee data
all present) and the format is documented ([save.mcr083](/home/su-nkisseberth/muddle/sumex/save.mcr083),
the `FSAVE`/RESTORE source). **Cheapest extraction is via the Route C oracle**, not
a Python decoder: `<RESTORE "madadv.save">` then `<PRINT ,BLOW>` etc. — the live
interpreter UNPARSEs each global to source. That also reveals interpreted-vs-RSUBR
instantly (if a body prints as `#RSUBR`, it's machine code → unrecoverable, fall
back to the 1978 source). A full Python SAVE decoder (Route A) is only needed to
RESTORE the local binary end-to-end. **Treated as a parallel task**; Route B uses
the heasm66 substitutes for now.

### 7. Route C oracle — pieces present, deferred (non-blocking)
- Emulator: `/usr/bin/pdp10` = **SIMH** PDP-10 sim (TOPS-10/20 capable).
- Interpreter + game: `muddle/lcml/mdl104.exe` (+ `.symbols`) and `madadv.save`.
- Gap: needs a bootable TOPS-20/ITS disk image to run `mdl104.exe` then
  `<RESTORE "madadv.save">`. That's a sub-project; the oracle is only needed for
  Phase-5 transcript diffing, so it's **parallel/best-effort**, not gating.

## Gate decision

✅ **PASS.** Source is interpreted MDL; builtin surface is bounded (~120 ordinary
primitives + a tiny prelude); LSRTNS drops out; load order is known. Proceed to
**Phase 1** (reader + types + printer + REPL). Track the 7-symbol completeness
gap (Finding 6) as the key risk for Phases 4–5.

## Next action
Begin **Phase 1**. (Oracle setup can proceed in parallel whenever convenient.)
