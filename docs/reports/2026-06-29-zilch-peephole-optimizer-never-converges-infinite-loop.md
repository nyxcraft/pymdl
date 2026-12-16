# ZILCH's peephole optimizer (PEEPH) never terminates -> compiling any branch hangs

- **Date:** 2026-06-29
- **Reporter:** zsystem ZILCH bring-up (compiling real ZIL on pymdl)
- **Component:** `pymdl` runtime semantics exercised by ZILCH's `PEEPH` (the instruction
  peephole optimizer, `zilch.mud.188:2324`). Suspected: in-place LIST mutation /
  structure-sharing across repeated re-scans (`PUT`/`PUTREST`/`REST`/`MEMQ` on the shared
  instruction list).
- **Severity:** high — blocks compiling *any* routine that contains a branch (every real
  routine does). Trivial straight-line routines compile fine, so it was invisible until now.

## Summary

`PEEPH` optimizes a routine's instruction list by re-scanning it in nested `<REPEAT>`
passes: each pass mutates the list in place (`<PUT .L 1 ...>`, `<PUTREST .LL <REST .L>>`,
blanking dead slots to `""`) and counts how many optimizations it applied (`OPT`); the outer
`<REPEAT>` loops until a full pass changes nothing. On pymdl that fixpoint is never reached —
the loop spins forever. As soon as ZILCH compiles a routine with a conditional, it hangs.

## Minimal reproduction (via zsystem)

```python
# a one-line routine with a single branch
#   <ROUTINE GO () <COND (<RANDOM 100> <RTRUE>) (T <RFALSE>)>>
import pymdl
from zsystem import zilch                       # in a dir with that test.zil
zi, _ = zilch.load_zilch()
pymdl.evaluate_str('<ZILCH "TEST">', zi)         # never returns -- hangs in PEEPH
```

Observed: ZILCH prints `Compiling routine: GO` and then loops; it never prints the
`Code length:` line that follows the `<PEEPH .TZL .ZCHN>` call. A `faulthandler` stack dump
shows two nested `f_repeat` frames over `f_cond`/`s_set` (PEEPH's
`<REPEAT () <SET OPT 0> <REPEAT (...) <COND ...>>>`), and it is an infinite *iteration* loop,
not recursion (no `RecursionError` even at a high recursion limit; it runs until killed).

A straight-line routine (`<ROUTINE GO () <PRINTI "HI"> <CRLF> <QUIT>>`) compiles fine — those
generate no JUMP/LABEL instructions, so the peephole pass has nothing to rewrite and trivially
converges.

## Where / what to look at

`PEEPH` (`zilch.mud.188:2324`) is the loop. Its optimizations rely on MDL's exact
in-place-mutation-of-shared-structure semantics: it walks `.LST` with a trailing cursor
`.LL`, and rewrites the *same* conses the next pass re-scans, e.g.

```
<PUT .L 1 #INS RTRUE>  <PUT .L 2 "">            ; rewrite an instruction in place
<PUTREST .LL <REST .L>>                          ; splice a dead LABEL out of the list
```

The non-termination implies one of these rewrites doesn't "stick" the way the re-scan
expects, so the same optimization is re-detected every pass (`OPT` never returns to 0), or a
rewrite builds a **cyclic** instruction list so an inner `<... <EMPTY? <SET L <REST .L>>> ...>`
walk never reaches the end. Either way the fixpoint loop diverges.

Note: the *basic* shared-structure primitives check out in isolation —
`<PUT <REST .A> 1 X>`, `<PUT <MEMQ x .A> 1 X>`, and `<PUTREST <REST .A> (..)>` all mutate the
original list as expected. So the bug is subtler than a flatly-broken `PUT`/`PUTREST`; it is
likely a specific aliasing/identity or cons-sharing case that `PEEPH`'s rewrite hits (e.g. a
slot blanked to `""` then re-matched, or a `<REST>`/`<MEMQ>` result whose identity the next
pass relies on). The one-line repro above is the fastest way in: instrument `PEEPH` (or the
underlying `PUT`/`PUTREST`) and watch `OPT` and the list across two outer passes.

## How it was hit (context)

Pushing the historicalsource **Zork I** sample through our ~1980 ZILCH (the toolchain is
Z-machine v1; that source is the 1988/v3 snapshot, so its `<VERSION>`/`<FREQUENT-WORDS?>`
directives were stubbed to no-ops just to proceed — unrelated to this bug). ZILCH then gets
through the banner and the first `<INSERT-FILE "GMACROS">` and hangs compiling routine
`ZPROB` (`<COND (,LUCKY <G? .BASE <RANDOM 100>>) (ELSE ...)>`) — the first routine with a
branch. The harness is `zsystem/samples/compile_zork1.py` (`--watch SECS` dumps the stack).

## Status

This is the wall for compiling any real game on our hosted ZILCH: straight-line code works
end to end (compile -> assemble -> run -> print), but the first conditional hangs the
peephole pass. Fixing the structure-mutation/identity case `PEEPH` depends on should let
branchy routines compile.
