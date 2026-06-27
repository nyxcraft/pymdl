# The MDL Programming Language manual (vendored)

The authoritative MDL/MUDDLE language reference — *The MDL Programming Language*
by S.W. Galley and Greg Pfister (MIT LCS, 1979) — converted to Markdown.

- **Source:** https://github.com/taradinoc/mdl-docs (vendored 2026-06-27)
- 24 chapters + 9 appendices (`00-front-matter.md` … `appendix-9-*.md`); start
  at [`index.md`](index.md).

We use it as the spec to check pymdl's fidelity against. Most useful files:

| File | For |
|---|---|
| `appendix-2-predefined-subroutines.md` | the full SUBR/FSUBR catalogue (coverage below) |
| `appendix-3-predefined-types.md` | the complete primitive/built-in TYPE list |
| `06-data-types.md`, `07-structured-objects.md` | type system, REST/BACK/TOP views |
| `08-truth.md` | FALSE vs everything-else semantics |
| `14-data-type-declarations.md` | `#DECL` grammar (our `decl.py`) |
| `17-macro-operations.md` | `DEFMAC`/macro expansion |
| `21-interrupts.md`, `22-storage-management.md` | the parts we stub (clock aside) |

## SUBR coverage vs Appendix 2 (measured 2026-06-27)

**149 / 266 spec SUBRs implemented (~56%)**, plus a handful of non-spec
runtime helpers — 169 builtins total. This is "enough to run 1977 Zork plus
common MDL," not the whole language.

> Studied the manual and filled 14 general-purpose gaps (`pymdl/subrs/spec_subrs.py`,
> tested in `tests/test_spec_subrs.py`): `STRUCTURED?`, `BOUND?`, `GBOUND?`,
> `LEGAL?`, `UNASSIGN`, `MANIFEST?`/`UNMANIFEST` (+ `MANIFEST` now records the
> set), `CONS`, `SORT` (records + offset + parallel-structure drag, per ch.7),
> `ROT` (36-bit), `STRCOMP`, `TYPEPRIM`, `OFFSET`, `FLATSIZE`. Raised coverage
> 50%→56%.

## Correctness audit (manual's worked examples)

`tests/test_manual_examples.py` runs the manual's own `<form>$` ⇒ result pairs
verbatim (chapters 4, 7, 8, 13). All pass. This caught **real association bugs**
now fixed: `PUT`/`GET` did not fall back to `PUTPROP`/`GETPROP` when the
indicator wasn't a `FIX`/`OFFSET` (they errored), and `PUTPROP` returned the
value instead of the *item* (ch.13).

**Known gap (xfail):** `<==? .A (!.A)>` ⇒ `T` in the manual (ch.8) — a `SEGMENT`
in Direct Representation of a `LIST` is non-copying, so the rebuilt list shares
storage. pymdl copies, so it returns `#FALSE ()`. Subtle representation detail,
not exercised by Zork.

The ~131 unimplemented SUBRs are overwhelmingly things Zork never calls and that
don't apply to a pure-Python host:

- **Compiled code / RSUBR:** `RSUBR`, `RSUBR-ENTRY`, `RSUBR-LINK`, `PCODE`,
  `ENTRY-LOC`, `PURIFY`, `GLOC`/`RGLOC`, `PRIMTYPE-C`, `TYPE-C`/`TYPE-W`.
- **IPC / networking:** `IPC-ON/OFF`, `IPC-HANDLER`, `SEND`/`SEND-WAIT`,
  `NETACC`, `NETS`, `NETSTATE`.
- **Coroutines / processes:** `PROCESS`, `RESUME`/`RESUMER`, `MAIN`, `ME`,
  `STATE`, `SUICIDE`.
- **Real interrupt system:** `ENABLE`/`DISABLE`, `INTERRUPT(S)`, `HANG`,
  `REALTIMER`/`RUNTIMER`/`RUNINT` (note: the *game's* clock is its own
  `CLOCK-INT`/`CEVENT` layer in `rooms.99`, which we run — see REFERENCES.md).
- **Locatives:** `LLOC`, `GLOC`, `SETLOC`, `AT`, `LOCATIVE?`, `IN`.
- **GC internals:** `GC-DUMP`/`GC-MON`/`GC-READ`, `BLOAT-STAT`, `FREEZE`,
  `ISTORAGE`, `GROW`, `SQUOTA`.
- **Transcendental math:** `SIN`, `COS`, `ATAN`, `SQRT`, `EXP`, `LOG` (Zork is
  integer-only).
- **Misc I/O / decl:** `READ`/`READB`/`PRINTB`, `LISTEN`, `FLOAD`/`LOAD`,
  `GET-DECL`/`PUT-DECL`/`DECL-CHECK`, `SORT`, `REMOVE`, `CLOSURE`.

A few genuinely-general ones we could add cheaply if useful later: `BOUND?`,
`GBOUND?`, `STRUCTURED?`, `LEGAL?`, `SORT`, `FLATSIZE`, `MANIFEST?`, `OFFSET`,
`CONS`, `ROT` (binary rotate), `STRCOMP`.
