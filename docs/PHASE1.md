# Phase 1 — Reader + types + printer + REPL (results)

Dated 2026-06-27. Implements [PLAN.md §6](PLAN.md) Phase 1. **Status: complete.**

## What exists now

| Module | Role |
|---|---|
| [pymdl/types.py](../pymdl/types.py) | MDL object model: `Fix Float Character String Atom List Form Segment Vector Uvector False_ ReadEval`; each carries a TYPE + PRIMTYPE; `chtype()` and `is_false()` |
| [pymdl/reader.py](../pymdl/reader.py) | recursive-descent reader for standard MDL surface syntax |
| [pymdl/printer.py](../pymdl/printer.py) | `unparse` (round-trippable) + `princ` (human) |
| [pymdl/repl.py](../pymdl/repl.py) | read→print loop (`python -m pymdl.repl`); EVAL arrives Phase 2 |
| [tests/](../tests/) | 54 unit + 11 corpus tests, all green |

## Reader coverage

`< >` FORM · `( )` LIST · `[ ]` VECTOR · `![ !]` UVECTOR · `!< !>` SEGMENT ·
`"str"` with escapes · `.X ,X 'X` → LVAL/GVAL/QUOTE · `%X %%X` read-eval ·
`#TYPE obj` typed read (CHTYPE) · `#FALSE ()` · `!\c` CHARACTER ·
`FOO!-OBLIST` atom trailers · numbers (decimal, `1.5`/`1E3` float, `*377*` octal,
`123.` radix dot) · `;obj` comments (read-and-discarded) · lone `\` dividers.

The printer reproduces the `. , '` and `!.`/`!,` shorthands and `#TYPE` prefixes,
so output reads back to an equal object (verified as a fixed point).

## Validation against the real corpus

`tests/test_corpus.py` reads and round-trips the genuine 1977 sources. **8 of 9
standard-syntax files parse fully and round-trip stably** (defs, makstr, act1,
act2, act3, rooms.98, rooms.99, np — ~13k lines). The 9th, `dung.56`, parses up to
the first `{ }` token — the game's own read-table macro (`#ROOM {…}` etc.), which
is **deferred to Phase 4** (the game installs it at load time; see
[PHASE0.md §3](PHASE0.md)). Encrypted `*z.*` variants are excluded.

## Deferred (intentionally)

- `{ }` and other game-installed read-table macros → Phase 4.
- `%`/`%%` read-eval is preserved structurally, not executed (needs the
  evaluator) → resolved in Phase 2.
- Atoms are not yet interned into OBLISTs; `#TYPE` is permissive (no PRIMTYPE
  check) → Phase 2/3.

## Next: Phase 2 — evaluator + ~40 essential SUBR/FSUBRs
`EVAL`/`APPLY`, FORM application, `SET`/`SETG`/`LVAL`/`GVAL`, `DEFINE`/`FUNCTION`
binding, `COND`, arithmetic, structure ops, `MAPF`. Run small manual programs.
