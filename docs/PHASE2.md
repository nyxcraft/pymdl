# Phase 2 — Evaluator + core SUBR/FSUBRs (results)

Dated 2026-06-27. Implements [PLAN.md §6](PLAN.md) Phase 2. **Status: complete**
(exceeds the "~40 essential" target — ~82 builtins). 103 tests green.

## Foundational semantics nailed down (from the manual)

Authoritative HTML manual: <https://mdl-language.readthedocs.io/> (now in
[REFERENCES.md](REFERENCES.md)). Two rules that shape everything:

1. **ATOMs are self-evaluating** — `EVAL` of a bare atom returns the atom itself.
   You fetch values with `.X` (`<LVAL X>`) / `,X` (`<GVAL X>`). This is why
   `<SET X 5>` takes a bare `X`, and why `(T …)`/`(ELSE …)` COND clauses work
   for free (the test evals to a non-FALSE atom).
2. **FORM head is the special case** — when `<f …>`'s `f` is an atom, its value
   is taken **GVAL then LVAL** (so SUBRs and DEFINEd functions resolve).

## What exists now

| Module | Contents |
|---|---|
| [pymdl/env.py](../pymdl/env.py) | `Interpreter` (GVALs + dynamic LVAL stacks), activations, output channel; `MDLError`, RETURN/AGAIN/MAPLEAVE/MAPSTOP transfers |
| [pymdl/eval.py](../pymdl/eval.py) | `evaluate` / `apply`; FORM dispatch; structure-elementwise eval; SEGMENT splicing; FUNCTION binding (`OPTIONAL`/`AUX`/`ARGS`/`TUPLE`/named activation; `#DECL` skipped) |
| [pymdl/subrs/](../pymdl/subrs/) | `arith pred struc control io type_ops core` + a small registry |

### Builtins implemented (~82)
- **arith:** `+ - * / MOD MIN MAX ABS FIX FLOAT` (36-bit FIX wraparound)
- **pred:** `==? N==? =? N=? G? L? G=? L=? 0? 1? NOT TYPE? APPLICABLE? ASSIGNED? GASSIGNED?`
- **struc:** `LENGTH EMPTY? LENGTH? REST NTH GET PUT PUTREST MEMQ MEMBER SUBSTRUC` + constructors `LIST VECTOR UVECTOR FORM STRING ILIST IVECTOR IUVECTOR ISTRING`
- **control:** `QUOTE COND AND OR DEFINE DEFMAC FUNCTION PROG BIND REPEAT SET SETG LVAL GVAL VALUE RETURN AGAIN EVAL APPLY MAPF MAPR MAPLEAVE MAPSTOP`
- **io:** `PRINC PRIN1 PRINT CRLF TERPRI`
- **type_ops:** `TYPE PRIMTYPE CHTYPE CHUTYPE NEWTYPE ALLTYPES`
- **core:** `SPNAME ATOM PNAME`

Verified end-to-end: recursive `FACT`, `MAPF` with parallel structures and
`MAPLEAVE`, `PROG`/`REPEAT`/`RETURN` with named activations, `OPTIONAL`/`AUX`
defaults, segment splicing (`<LIST 1 !.L 5>`), `CHTYPE`, `APPLY`/`EVAL`.

## Known simplifications (revisit later)
- **REST/MEMQ use copy semantics**, not shared substructure views; `TOP`/`BACK`
  are deferred (need the storage model) → Phase 3/4.
- **DEFMAC ≈ DEFINE** for now; real read-time macro-expansion (and quoted
  params) → later. `#DECL` is parsed but not enforced → Phase 3.
- OBLIST interning (`LOOKUP`/`INSERT`/`MOBLIST`), ASSOCIATIONs
  (`PUTPROP`/`GETPROP`), and channel I/O / `READ` → Phase 3.
- Errors surface to the REPL; no LISTEN levels / RETRY yet.

## Next: Phase 3 — builtin breadth + DECL
The Phase-0 work-list remainder: OBLISTs + ASSOCIATIONs, channels/TTY `READ`,
shared substructures + `TOP`/`BACK`, the standard prelude macros
(`TELL`/`NEWSTRUC`/`FLAGWORD`/`PSETG`/`MSETG`), and optional `#DECL` enforcement.
