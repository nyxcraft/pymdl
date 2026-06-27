# Recreating MDL in Python, with the goal of running Zork

A plan/spec document. **No code yet** — this defines what exists, what's missing,
the realistic routes to "run Zork," and a phased build plan for a Python MDL
interpreter. Completeness is treated as a stretch goal, as requested.

---

## 1. What this repository actually contains

| Area | Path | What it is |
|---|---|---|
| ITS Muddle interpreter | [MUDDLE/](/home/su-nkisseberth/muddle/MUDDLE/) | PDP-10 MIDAS assembly, ~1973 (`eval`, `agc`, `reader`, `print`, …) |
| SUMEX interpreter | [sumex/](/home/su-nkisseberth/muddle/sumex/) | PDP-10 MIDAS assembly, ~1975. **Includes [save.mcr083](/home/su-nkisseberth/muddle/sumex/save.mcr083)** — the SAVE/RESTORE code |
| Machine-Independent MDL ("MIM") | [mim/development/mim/](/home/su-nkisseberth/muddle/mim/development/mim/) | **222 `.mud` files: an MDL interpreter (MUM) + compiler (MIMC) written in MDL itself**. The cleanest readable spec of runtime semantics |
| MIM design doc | [doc/SYS.18.01.mss](/home/su-nkisseberth/muddle/doc/SYS.18.01.mss) | Text (Scribe markup). The MIM virtual-machine design |
| Manuals | [doc/*.pdf](/home/su-nkisseberth/muddle/doc/) | "The MDL Programming Language" (Galley & Pfister) + Primer + Environment + DDT paper |
| Compiled binaries | [lcml/](/home/su-nkisseberth/muddle/lcml/) | `mdl104.exe`/`105`/`106` (PDP-10 executables), `madadv.save`, `zork.exe` |

### The Zork situation — read this carefully
- **No MDL *source* for Zork is in *this* repository** — grepping every `.mud`
  for `zork`/`dungeon`/`room` finds nothing. What's here is
  [lcml/madadv.save](/home/su-nkisseberth/muddle/lcml/madadv.save) — a **701 KB MDL SAVE image** (binary
  heap dump, ASCII version stamp `104 `). `strings` shows the whole Zork world:
  `LIVING-ROOM`, `TROLL`, `DUNGEON`, `TAKE-IT`, `OPEN-CLOSEH`, … And
  [lcml/zork.exe](/home/su-nkisseberth/muddle/lcml/zork.exe) is only 10 KB — a loader stub, not the game.
- **The source DOES exist in a sibling repo: <https://github.com/PDP-10/zork-1>**
  (1977 MDL Zork, MIT ToTS collection). This changes everything — we can load
  *source*, not reverse-engineer the binary save. Its layout:
  ```
  zork/lcf/ defs.63          ; macros + type/struct definitions  (load first)
            rooms.98 rooms.99 ; room definitions
            dungz.56 / dung.56; the dungeon map (dung.56 = decrypted)
            act1.37 act1.38   ; action routines
            act2z.27 / act2.27; actions   (act2.27 = decrypted)
            act3.13           ; actions
            np.92 np.93       ; the parser (noun-phrase / sentence)
            makstr.7          ; string builder
            *.nbin            ; compiled (binary) versions — we ignore these
  zork/madman/ madadv.save omadad.save madadv.help   ; same save image we have
  ```
  Likely load order: `defs` → `rooms` → `dung` → `act1` → `act2` → `act3` →
  `np` → `makstr`. These are **interpreted MDL source** — exactly what a Python
  interpreter can consume.
- **Encouraging corroboration:** our local `madadv.save` has **0 `RSUBR`** markers
  but **46 `FUNCTION`s** — consistent with interpreted (not compiled-PDP-10) MDL.
- **The local PDFs are scanned images with no text layer** (`pdftotext` yields
  nothing). "Using the documentation" means OCR or human reading; the `.mud`
  sources and assembly are our machine-readable spec.

---

## 2. The central problem

"Recreate MDL in Python and run Zork" splits into two independent hard parts:

1. **Build an MDL interpreter in Python** — reader, types, evaluator, builtins.
   This is large but well-bounded; the manual + the `.mud` interpreter are a
   complete specification.
2. **Get Zork into that interpreter.** Zork exists here *only* as a binary SAVE
   image. So we must either (a) decode the MDL-104 SAVE binary format and
   reconstruct the object graph in Python, or (b) obtain the MDL Zork source from
   outside this repo, or (c) emulate a PDP-10 and run the original binaries.

Part 2 is the real risk, and it's why the route choice below matters more than the
interpreter design.

---

## 3. Routes to actually running Zork

### Route B — Pure-Python MDL interpreter + load the MDL Zork *source*  ⭐ recommended
Build the interpreter (Part 1), then `FLOAD`/`READ` the `.mud` source files from
[PDP-10/zork-1](https://github.com/PDP-10/zork-1) in dependency order and enter
the game loop. The hardest problem (binary SAVE decoding) is **off the critical
path** entirely.

- **Pro:** 100% Python, readable source, no 36-bit reverse engineering, faithful
  to the original game. The interpreter we build is reusable for any MDL program.
- **Con:** uses a sibling repo's source (still PDP-10-org provenance, same lineage
  as this archive). The source exercises real MDL features (DECL, macros,
  ASSOCIATIONs, the parser) — the interpreter must be reasonably complete.
- **Scope driver:** the *exact* SUBR/FSUBR set Zork needs comes from scanning
  these source files (Phase 0), which bounds the builtin work precisely.

### Route A — Pure-Python interpreter + RESTORE the binary save image  (fallback)
Decode `madadv.save` (MDL-104 SAVE format, a 36-bit core image with typed
pointers) and rebuild the object graph in Python. Reference:
[save.mcr083](/home/su-nkisseberth/muddle/sumex/save.mcr083) (748 lines) + the storage/type-layout `.mcr`
files.

- **Pro:** runs *this* repo's exact save; no external files.
- **Con:** hard 36-bit reverse engineering; and if any game-critical routine is a
  compiled `RSUBR`, pure Python can't run it. Only worth it if Route B is blocked
  or you specifically want to load the local binary.

### Route C — PDP-10 emulation (runs the original, today) — use as the **oracle**
SIMH/KLH10 + TOPS-20 (or ITS) + the included `mdl104.exe`, then
`<RESTORE "madadv.save">`. Not Python and not a recreation, but it runs the real
thing now — invaluable as a **reference oracle** to diff our Python transcripts
against.

**Recommendation:** build the interpreter and target **Route B** (load the
`zork-1` source). Stand up **Route C early as the oracle** for behavioral
cross-checking. Keep **Route A** in reserve.

---

## 4. Python MDL interpreter — architecture (the recreatable core)

Proposed package `pymdl/`:

```
pymdl/
  types.py      # the MDL type system (see below)
  oblist.py     # ATOMs, OBLISTs, name lookup, trailers (FOO!-OBLIST)
  reader.py     # parser:  <...> () [] {} .x ,x 'x %x #TYPE  "str"  ;comment
  printer.py    # UNPARSE / PRINT / PRIN1, faithful to reader (round-trip)
  env.py        # bindings: LVAL/GVAL, SPECIAL/UNSPECIAL, frames, activations
  eval.py       # the evaluator: FORM application, SUBR/FSUBR dispatch, APPLY
  subrs/        # built-in primitives, grouped as in the manual:
     arith.py struc.py pred.py cond.py loop.py io.py string.py
     atom.py   assoc.py type_ops.py funcs.py
  decl.py       # #DECL / DECL type-checking engine
  gc.py         # storage model (mostly Python GC; explicit only if save needs it)
  save.py       # Route A: RESTORE/SAVE binary MDL-104 format
  repl.py       # the listening loop (READ-EVAL-PRINT), error/LISTEN levels
  zork.py       # Route A driver: restore madadv.save -> run main loop
```

### 4.1 Type system (`types.py`)
MDL objects are (TYPE, PRIMTYPE, value). Implement the documented set:

- **PRIMTYPE WORD/FIX/FLOAT:** `FIX` (36-bit int — watch overflow semantics),
  `FLOAT`, `WORD`.
- **PRIMTYPE LIST:** `LIST`, `FORM` (an applicable list, evaluated with `<>`),
  `FUNCTION`, `SEGMENT`.
- **PRIMTYPE VECTOR:** `VECTOR`, plus user types built on it.
- **PRIMTYPE UVECTOR:** `UVECTOR` (uniform; in MIM, UTYPE must be FIX).
- **PRIMTYPE STRING:** `STRING`, `BYTES`; **CHARACTER**.
- **PRIMTYPE ATOM:** `ATOM`; plus MIM's `GVAL`/`LVAL` value-atom types.
- **PRIMTYPE LIST/structure:** `ASSOCIATION`, `TUPLE`, `OBLIST`.
- **Applicables:** `SUBR`, `FSUBR` (Python callables), `FUNCTION`, `RSUBR`/
  `RSUBR-ENTRY` (compiled — likely *not needed*; stub to error).
- **CHTYPE / TYPE? / NEWTYPE:** the type-coercion and user-type machinery.

Reference for exact behavior: the manual chapters 2–7, cross-checked against the
`.mud` definitions and the MIM notes in [mim/mim.txt](/home/su-nkisseberth/muddle/mim/mim.txt) (which spell
out MIM-vs-classic type differences — UVECTOR, BYTES, MSUBR, GVAL/LVAL).

### 4.2 Reader (`reader.py`)
Tokenize and parse MDL surface syntax:
- `<f a b>` FORM, `( … )` LIST, `[ … ]` VECTOR, `![ … !]` UVECTOR, `{ … }` (TEMPLATE),
- `.X` = `<LVAL X>`, `,X` = `<GVAL X>`, `'X` = `<QUOTE X>`, `%X` read-time eval,
  `%%X` read-time eval-and-discard,
- `#TYPE object` typed read, `#DECL ( … )`, `"strings"` with `\` escapes,
- `;"comment"` (comment is the next object), `!` segment/macro chars,
- numbers: decimal, `*octal*`, `radixDIGITS.`, floats, `^` char syntax.
- ATOM trailers: `FOO!-OBLIST` for explicit OBLIST placement.
Must **round-trip** with the printer.

### 4.3 Evaluator (`eval.py`)
- `EVAL`: FIX/FLOAT/STRING self-eval; ATOM → LVAL; FORM → apply; SEGMENT splice;
  VECTOR/LIST eval elementwise where required.
- Application: SUBR (args pre-evaluated), FSUBR (args unevaluated), FUNCTION
  (bind arg-list incl. `"OPTIONAL"`/`"AUX"`/`"ARGS"`/`"TUPLE"`/`"BIND"`/`"CALL"`),
  APPLY.
- Binding & control: `SET`/`SETG`, `LVAL`/`GVAL`, SPECIAL/UNSPECIAL, environments
  and `FRAME`s, `PROG`/`REPEAT`/`BIND`, `RETURN`/`AGAIN`, activations.
- Conditionals/predicates: `COND`, `AND`/`OR`, `==?`/`=?`, `TYPE?`, etc.
- Errors as first-class: `ERROR`, `LISTEN` levels, `RETRY`, interrupt model
  (simplified). The DDT paper ([doc/Dynamic_Debugging_System_for_MDL.pdf](/home/su-nkisseberth/muddle/doc/Dynamic_Debugging_System_for_MDL.pdf))
  documents the debug/error environment if we want fidelity.

### 4.4 Builtins (`subrs/`)
A few hundred SUBR/FSUBRs. Prioritize by what Zork needs (Phase 0 produces the
exact list by scanning `madadv.save`'s referenced atoms). Likely core set:
- arithmetic & compare; structure ops (`REST`/`NTH`/`PUT`/`GET`/`LENGTH`/`CONS`/
  `PUTREST`/`SUBSTRUC`); `MAPF`/`MAPR`/`MAPRET`/`MAPLEAVE`;
- ATOM/OBLIST (`SPNAME`, `LOOKUP`, `INSERT`, `ATOM`, `GUNASSIGN`);
- ASSOCIATIONs (`PUTPROP`/`GETPROP`/`ASSOCIATED`);
- I/O (`READ`/`PARSE`/`PRINT`/`TERPRI`/channels) — Zork mainly needs TTY in/out;
- type ops (`CHTYPE`/`TYPE`/`NEWTYPE`/`APPLICABLE?`);
- `DEFINE`/`FUNCTION`/`QUOTE`/`EVAL`/`APPLY`/`GVAL`/`SETG`.

### 4.5 DECL & GC
- `decl.py`: parse and (optionally) enforce `#DECL` patterns (`<OR …>`,
  `<LIST [REST …]>`, `<PRIMTYPE …>`, `SPECIAL`, `FIX`, etc.). Enforcement can be a
  switch; Zork ran with checking, but we can stage it.
- `gc.py`: rely on Python's GC for the live interpreter. A real MDL GC is only
  needed if we choose to model the heap for SAVE/RESTORE faithfully; for Route A
  we instead decode the saved heap into Python objects (see §5).

---

## 5. (Fallback only) Decoding the MDL-104 SAVE format (`save.py`)

Needed **only for Route A**. With Route B (load `zork-1` source) this is *not* on
the critical path — implement it later, if ever, for the bonus of restoring the
local binary.

- **Inputs/spec:** [sumex/save.mcr083](/home/su-nkisseberth/muddle/sumex/save.mcr083) (FSAVE/RESTORE),
  plus the storage and type-layout assembly (`gchack`, `nfree`, `create`,
  `specs`, `primit`) which define how typed pointers and the TYPE table are laid
  out in 36-bit words.
- **Format:** the file begins with the ASCII version `104 ` then a relocatable
  core image (pages of 36-bit words packed into bytes) describing MDL's runtime
  storage: the GVAL table, OBLISTs, and the object graph.
- **Plan:**
  1. Unpack 36-bit words from the byte stream (PDP-10 packing).
  2. Reconstruct the TYPE table and PRIMTYPE storage conventions.
  3. Walk the GVAL/OBLIST roots; chase typed pointers to rebuild ATOMs, LISTs,
     FORMs, FUNCTIONs, STRINGs, VECTORs as `pymdl` objects.
  4. Re-intern atoms by name (`strings` already shows the names are present).
- **Validation:** dump the restored object graph and compare named objects (e.g.
  `LIVING-ROOM`, the room's exits, `,WINNER`) against the same objects printed by
  the Route C oracle (real MDL under emulation).

If this proves too deep, fall back to **Route B** (external source).

---

## 6. Phased milestones (checkpoints gate the next phase)

- **Phase 0 — Feasibility spike (do this first).**
  - Clone [PDP-10/zork-1](https://github.com/PDP-10/zork-1); read `defs.63`,
    `dung.56`, `act2.27` to confirm they're interpreted MDL source and gauge the
    dialect/feature surface (DECL, macros, ASSOCIATIONs, reader macros).
  - **Scan the source for every SUBR/FSUBR it calls → the exact builtin
    work-list** (this bounds Phase 3). Determine the file load order.
  - Stand up Route C (emulator + `mdl104.exe` + RESTORE) as the behavioral oracle.
  - **Gate:** confirm the required builtin set is bounded and the source is
    interpreted → proceed with Route B.

- **Phase 1 — Reader + types + printer + REPL.** Round-trip parse/print; a
  REPL that handles literals, ATOMs, simple FORMs. Test against examples typed
  from the Primer.

- **Phase 2 — Evaluator + ~40 essential SUBR/FSUBRs.** `DEFINE`, `COND`,
  arithmetic, structure ops, `SET`/`SETG`, `FUNCTION` application, `MAPF`.
  Run small programs from the manual.

- **Phase 3 — Builtin breadth + DECL.** Implement the Phase-0 work-list:
  ASSOCIATIONs, OBLIST ops, channels/TTY I/O, type machinery. Optional DECL
  enforcement.

- **Phase 4 — Load the Zork source.** `FLOAD` the `zork-1` files in order
  (`defs`→`rooms`→`dung`→`act1/2/3`→`np`→`makstr`); fix interpreter gaps each file
  surfaces. (Route A's `save.py` RESTORE is optional/parallel.)

- **Phase 5 — Run Zork.** Enter the game's main loop; play
  "open mailbox / read leaflet / go north" and diff transcripts against the
  oracle. **This is the goal line.**

- **Stretch (completeness).** Full documented SUBR set; faithful error/LISTEN
  levels and the DDT debugger; `SAVE` (write) as well as RESTORE; load arbitrary
  `.mud` from `mim/`; eventually the MIM compiler path. "Complete" = passes a
  corpus of manual examples and runs Zork end-to-end identically to the oracle.

---

## 7. Risks & open questions

1. **Interpreter completeness (now the main risk).** Zork's source exercises
   macros, DECL, ASSOCIATIONs, and a parser — the interpreter must cover them.
   *Mitigation:* the Phase-0 source scan yields the exact builtin/feature list;
   load files incrementally and fill gaps as they surface; diff vs. the oracle.
2. **SAVE-format decoding (Route A only — de-risked).** Hard, but **no longer on
   the critical path** since Route B loads source. *Mitigation:* defer; or skip.
3. **Documentation is image-only.** No text in the local PDFs. *Mitigation:* lean on
   the `.mud` sources and assembly as the machine-readable spec; OCR the manual
   sections we need (notably SAVE, DECL, the type chapters).
4. **MDL dialect drift.** Classic MDL (manual) vs MIM vs the version-104 that
   produced the save differ (see [mim/mim.txt](/home/su-nkisseberth/muddle/mim/mim.txt)). *Mitigation:*
   target the **version-104** semantics for Zork; treat the manual as baseline.
5. **FIX 36-bit arithmetic & char/byte semantics.** Must match originals for
   correct game behavior (scoring, randomness). *Mitigation:* model 36-bit words
   explicitly; verify against the oracle.

---

## 8. Bottom line

- A faithful **MDL interpreter in Python is very achievable** from the material
  here (manuals + the MDL-in-MDL interpreter + the assembly sources).
- **Running Zork is now clearly achievable** via **Route B**: the 1977 MDL Zork
  *source* exists at [PDP-10/zork-1](https://github.com/PDP-10/zork-1), so we load
  source instead of decoding the binary save. The single hardest task (36-bit
  SAVE reverse engineering) drops off the critical path. Remaining risk is
  ordinary interpreter completeness, bounded by a Phase-0 source scan.
- Recommended next action: **execute Phase 0** — clone `zork-1`, scan it for the
  exact builtin/feature set and load order, and stand up the emulator oracle.
  Then build Phases 1→5.
