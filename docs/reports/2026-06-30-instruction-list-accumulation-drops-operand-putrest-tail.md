# ZILCH instruction-list accumulation drops a PUSH operand (corrupted PUTREST tail pointer) — blocks 19% of a real game

- **Date:** 2026-06-30
- **Reporter:** zsystem ZILCH bring-up (compiling Zork I on pymdl)
- **Component:** `pymdl` structure mutation — `PUTREST`/`REST` tail-pointer list building
  (exercised by ZILCH's `EMIT`, `zilch.mud.188:2024`).
- **Severity:** high — a routine that returns the value of an `<AND>` (or any value whose
  false-branch emits `PUSH 0`) loses the operand, producing a malformed instruction list
  that the peephole optimizer then over-reads. In a full Zork I survey this single bug
  fails **82 of 440 routines (19%)** with `NTH-REST-PUT-OUT-OF-RANGE`; everything else
  (357 routines, all 250 objects/110 rooms/152 globals/267 syntax lines/101 constants)
  compiles cleanly.

## Minimal reproduction (via zsystem)

```python
# <ROUTINE GO () <AND <RANDOM 5> <RANDOM 9>>>   in test.zil
import pymdl
from zsystem import zilch
zi, _ = zilch.load_zilch()
pymdl.evaluate_str('<ZILCH "TEST">', zi)     # -> MDLError: NTH-REST-PUT-OUT-OF-RANGE
```

A routine whose body is an `<AND>` (returned as the value) is enough. Straight-line and
many branchy routines are fine; the trigger is the value-returning `PUSH 0` false branch.

## What goes wrong

ZILCH builds a routine's instruction list by appending to a global tail pointer `ZL`
(`EMIT`, zilch.mud.188:2024):

```
<DEFINE EMIT ("TUPLE" TUP)
  <MAPF <> <FUNCTION (ITM) <SETG ZL <REST <PUTREST ,ZL (.ITM)>>>> .TUP>>
```

For `<AND <RANDOM 5> <RANDOM 9>>` the codegen correctly calls `<EMIT #INS PUSH 0>` (push the
false value `0`, then the routine returns it with `RSTACK`). But by the time that EMIT runs,
`ZL` is **already corrupted**. Tracing the two appends inside that EMIT:

```
append #INS PUSH :  ZL before = (#INS PUSH #INS RSTACK)   ZL after = (#INS RSTACK)
append 0         :  ZL before = (#INS RSTACK)             ZL after = ()
```

`ZL` should be the *tail* of the list, but it is pointing into the middle of an existing
`(PUSH RSTACK)` run, so each `<PUTREST ,ZL (item)>` overwrites a rest pointer and the walk
falls off the end into `()`. The `0` is lost. The routine's instruction list ends up as

```
… #LABEL ?ELS2 #INS PUSH #INS RSTACK        (PUSH with NO operand)
```

instead of `… ?ELS2 #INS PUSH 0 #INS RSTACK`. The peephole optimizer's `PUSH` rule
(`<AND <==? .ITM #INS PUSH> <==? <3 .L> #INS RSTACK>>`, zilch.mud.188:~2453) then reads
`<3 .L>` on that 2-element tail and raises `NTH-REST-PUT-OUT-OF-RANGE`. (The peephole rule
is fine and faithful — it assumes a PUSH always carries its operand, which it does in real
ZILCH; the corruption is upstream, in the list build.)

## It's a structure-sharing bug, not an EMIT bug

`EMIT`'s idiom is correct and works in isolation — replaying it by hand round-trips fine:

```python
ev('<DEFINE EM ("TUPLE" T) <MAPF <> <FUNCTION (I) <SETG ZL <REST <PUTREST ,ZL (.I)>>>> .T>>')
ev('<SET HEAD (A)>'); ev('<SETG ZL .HEAD>')
ev('<EM PUSH 0>'); ev('<EM RSTACK>')
ev('.HEAD')        # (A PUSH 0 RSTACK)  -- correct in isolation
```

The drop only appears in the *real* accumulation state, where the instruction list has been
grown by many prior `PUTREST`s and shares structure across labels/branches. So the root
cause is in how `PUTREST`/`REST` maintain (or alias) the shared tail — the `ZL` pointer ends
up referencing a node whose rest is later rewritten by another branch's emit, splicing the
operand out. The `<ROUTINE GO () <AND <RANDOM 5> <RANDOM 9>>>` repro is the fastest way in:
instrument `PUTREST`/`REST` (or trace `ZL` across the routine's EMITs) and watch the tail
pointer diverge from the list's true end.

## Impact / how it was found

A resilient survey of the whole Zork I source (skip-and-continue per form) compiled
**1356 forms, 83 failures — and 82 of the 83 are exactly this one bug**, scattered across
GPARSER/GVERBS/1ACTIONS (DO-SL, every `V-*` verb handler, predicate routines, …). Fixing
this single PUTREST/tail-sharing issue should take the compile from 81% → ~99.8% of the
game. Harness: `zsystem/samples/compile_zork1.py`; the survey driver tallies per-form
results.

## Status

This is the highest-leverage item found in the Zork I bring-up: one structure-mutation bug
gates ~19% of the routines. The peephole `==?`/CHTYPE, `"CALL"`, decl-frame-leak, and
empty-`!-` fixes already landed; this is the next, and it is squarely a pymdl mutation
semantics issue rather than a too-new-source mismatch.

---

## RESOLVED (2026-06-30)

Root cause: a PRIMTYPE LIST was represented as a shared `(store, offset)` array, and
`PUTREST` mutated the store in place (`store[offset+1:] = items`). So a tail pointer (a
`REST` view) went **stale** whenever the spine was spliced earlier — the offset then
indexed into different content:

```
ZL = <REST H 2>  ->  (c)
<PUTREST <REST H 1> (X Y Z W)>  ->  H = (a b X Y Z W)
ZL  ->  (X Y Z W)      <-- stale; ZILCH's EMIT then appends through it and truncates the tail
```

Fix: PRIMTYPE LIST now has **cons-cell semantics** (`_ConsList` in `types.py`, used by
`List`/`FORM`/`SEGMENT`; VECTOR/UVECTOR/STRING/BYTES stay array-backed). A node's car is
`store[offset]`; its cdr (REST 1) is a *stable* object — an explicit `_cdr` set by
`PUTREST`, else a *memoized* view at `offset+1`. All access (`items`/`LENGTH`/`NTH`/`PUT`/
`REST`) walks these node references, so `PUTREST` is O(1) (relink the cdr, no array
mutation) and a tail pointer stays valid under splices elsewhere — real cons behavior
(ch7.6.1/7.8). A LIST never touched by `PUTREST` keeps `_cdr` unset and behaves exactly as
before. The walk has a cycle guard (visited-id) so a self-referential LIST fails safe
instead of hanging.

Verified: the staleness probe (`ZL` stays `(c)`); the EMIT idiom accumulates
`(A PUSH 0 RSTACK)`; the ch7.6.1.1 splice gives `(1 2 3 4 8 9)`; the `<ROUTINE GO () <AND
<RANDOM 5> <RANDOM 9>>>` repro now compiles through codegen+peephole (only the expected
header-less `NO-GAME-ID`/`NO-ENDLOAD`, no `NTH-REST-PUT-OUT-OF-RANGE`). Regression test
`test_putrest_tail_pointer_stays_valid_under_splice`; full pymdl suite 362 and the zsystem
suite both green.

A broader Zork I compile now gets through far more routines (DO-FIGHT, REMARK,
FIGHT-STRENGTH, VILLAIN-STRENGTH, FIND-WEAPON, … all emit code), but the survey still shows
at least one residual `NTH-REST-PUT-OUT-OF-RANGE` on some routine — likely a *separate*
structure-mutation case (not the EMIT tail-pointer staleness fixed here). Tracking that as a
follow-up; the reported repro and the tail-pointer staleness are resolved.
