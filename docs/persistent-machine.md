# The persistent Machine

Decision (2026-08-10, after round 86 of the era-compiler recon): replace the
per-call marshal/reflect bridge with ONE persistent Machine per interpreter —
the era's own model, where compiled state lives in a single address space for
the life of the session.

## Why

The fbin arc proved the machine-level protocol (frames, SPECIAL cells,
segment splices, UUO calls, code emission all run), and then proved the
per-call model is the remaining bottleneck: the same compiled decision
procedure (VARS) gives different answers in fbin mode than the era because
its INPUTS — NODE analysis fields, allocation state — degrade across
marshal/reflect round trips.  Each `execute_rsubr` today builds a fresh
Machine, re-renders every reachable object into a fresh heap, runs, and
reflects writes back; identity, mutation, and cross-call state survive only
as well as the reflection's coverage.  Nine engine bugs in that reflection
seam fell in rounds 85-86; the class does not end.

## Design

One `Machine` per interpreter (`interp._machine`, lazily built), holding:

1. **Persistent heap and identity.**  `_Marshal` lives with the machine;
   `handles` (object -> address) and `_objects` (address -> object) persist.
   An object marshals ONCE; its machine words are its long-term
   representation.  Compiled writes into them persist across calls.

2. **Call-boundary coherence.**  On each interp->machine entry, REFRESH the
   machine words of already-marshalled mutable objects from their interp
   state (write-through for interp-side mutations since last exit); on each
   exit, REFLECT machine writes back to interp objects, as today.  Cost is
   O(live marshalled set) per boundary, not O(object graph) — deep graphs
   render once ever.  (Longer term the refresh shrinks to a dirty-set via
   mutation hooks on T objects; correctness first.)

3. **Blocks load once, at stable bases.**  SAV blocks get their own base
   addresses (a PURVEC analogue), loaded on first use and mapped forever;
   M is per-block.  Code region grows upward from 0o10000; the heap moves
   above the code ceiling; interpreter service addresses stay at 7xxxxx.

4. **Re-entrant stacks.**  Nested compiled calls (machine -> MCALL ->
   interp -> apply compiled) re-enter the SAME machine and push frames on
   the SAME TP/P, exactly as era MCALL does — instead of nesting fresh
   Machines.  The synthetic bottom frame exists once per outermost entry.

5. **`_deep_newtypes` retires.**  Deep NEWTYPE layouts become affordable
   always (render-once), so the flag and the standard/fbin configuration
   split disappear.

## Increments (suite-green at each)

- I1: persistent machine + marshal; block load-once at stable bases;
  entry-refresh/exit-reflect.  Nested executes still nest machines.
- I2: re-entrant stacks; nested executes share the machine.
- I3: retire `_deep_newtypes`; re-run the fbin frontier and the recon
  samples; measure the compile end-to-end.
- I4 (later): dirty-set refresh; interp-side reads through live cells where
  profitable.

## Invariants to protect

- Suite 562+1 and the 14 source-mode samples at every increment.
- The Zork boot->ending flow (pymac paths share execute_rsubr).
- Era conventions established in rounds 85-86 (frame offsets, SSPECS stack
  cut, CPTYEE layouts, $T cells, GLOTOP cells, SPECIAL binding cells) carry
  over unchanged — the persistent machine changes WHERE state lives, not
  what any instruction means.
