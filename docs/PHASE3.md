# Phase 3 — Builtin breadth + prelude (results)

Dated 2026-06-27. Implements [PLAN.md §6](PLAN.md) Phase 3. **Status: complete.**
118 tests green; ~120 builtins total.

## Milestone reached
The real Zork **definition + action files load and evaluate** in the interpreter
(top-level forms):

| File | Result |
|---|---|
| defs.63, makstr.7, act1.38, act2.27, act3.13 | **100%** |
| rooms.99 | 143/146 (remaining: OBLIST-association edge cases at construction) |
| np.93 | 33/34 (remaining: `OBJECTS`, a forward-ref global defined in `dung`) |

The leftover cases are **Phase-4 load-order concerns** (the full chain needs
`dung` last, the `{}` reader, and the real `tell`/`melee`), not interpreter gaps.

## What was added

### Shared substructures (core rework)
`_Seq` now uses a **shared store + offset**, so `REST` returns a *view* that
aliases storage — `PUT`/`PUTREST` through a REST view are visible in the original
(true MDL semantics). `TOP`/`BACK` implemented. `MEMQ`/`MEMBER` return shared
tails. ([pymdl/types.py](../pymdl/types.py), [subrs/struc.py](../pymdl/subrs/struc.py))

### New builtin groups
- **assoc** — `PUTPROP GETPROP ASSOCIATED?`; `PUT`/`GET` on an ATOM delegate to
  associations (so `<PUT RAPPLIC DECL '<OR …>>` works).
- **oblist** — `LOOKUP INSERT MOBLIST ROOT OBLIST? GUNASSIGN` + atom interning;
  `GDECL MANIFEST USE` (no-ops / version-gated).
- **prelude** (the standard macros Zork assumes) — `NEWSTRUC` (binds each field to
  an **OFFSET**), `FLAGWORD` (bit constants), `PSETG`/`MSETG`, and a provisional
  `TELL`.
- **OFFSET type** — applicable (`<FIELD struct>` reads, `<FIELD struct val>`
  sets) and accepted as a `PUT`/`NTH`/`GET` index.
- **bitwise** — `ANDB ORB XORB EQVB LSH` (36-bit).
- **system** — interrupt stubs `HANDLER EVENT ON OFF DISMISS INT-LEVEL`,
  scoping `BLOCK ENDBLOCK`, plus `GC BLOAT QUIT RANDOM ASCII`, `AND?`/`OR?`.

### Macros
`DEFMAC` now does real **macro expansion**: params bind to *unevaluated* args, the
body evaluates to a form, and that expansion is then evaluated (verified on the
`defs.63` flag macros `TRNN`/`TRO`/… which build FORMs).

## Known simplifications (revisit in Phase 4/5)
- `TELL` is provisional (literal + value); the real token language comes from
  `81tell-repl.mud`.
- Interrupt system, `RANDOM`, `GC` are stubs; `BLOCK`/`ENDBLOCK` track a path
  loosely (no full multi-OBLIST lookup yet).
- `#DECL` is parsed but **not enforced** (per plan — optional).
- `READ`/`PARSE`/channels not yet implemented (TTY input) → Phase 4.
- `PUTREST` aliasing across structures is approximate (array+offset model).

## Next: Phase 4 — load the Zork source
Wire the authoritative order (`prim→defs→makstr→tell→act1→act2→act3→rooms→patch
→np→melee→dung`), implement the `{}` game read-macro and `READ`/channels, pull
the reconstructed `melee`/`tell`/`patch` from heasm66/mdlzork, and fix gaps each
file surfaces — toward entering the game loop (Phase 5).
