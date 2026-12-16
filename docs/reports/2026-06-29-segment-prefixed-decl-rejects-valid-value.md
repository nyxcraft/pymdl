# A `!`-SEGMENT-prefixed DECL rejects values its non-segment equivalent accepts

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (running the historical ZIL assembler on pymdl)
- **Component:** `pymdl` DECL handling — `GDECL`/`SETG` enforcement of a segment
  (`!<...>`)-prefixed structure declaration.
- **Severity:** medium — a faithful MDL declaration form makes a global unsettable; any
  later `SETG`/`SET` of that global raises a spurious DECL violation, blocking code that
  is correct MDL.

## Summary

When a variable's declared type is written as a **segment-spliced** structure decl —
`!<LIST OBLIST OBLIST ATOM OBLIST>` — pymdl rejects a value that the **identical
non-segment** decl `<LIST OBLIST OBLIST ATOM OBLIST>` accepts. The `!` prefix should not
change which values satisfy the declaration here; both forms describe "a LIST whose four
elements are OBLIST, OBLIST, ATOM, OBLIST".

## Minimal reproduction

```python
import pymdl

# with the ! (segment) prefix -> spurious violation
i = pymdl.new_interpreter()
ev = lambda s: pymdl.evaluate_str(s, i)
ev('<SETG OB <MOBLIST FOO 1>>')
ev('<GDECL (ZOB) !<LIST OBLIST OBLIST ATOM OBLIST>>')
ev('<SETG ZOB (,OB ,OB BAR ,OB)>')   # MDLError: DECL violation: SETG ZOB is a LIST

# without the ! -> accepted (same value, same element types)
j = pymdl.new_interpreter()
ev2 = lambda s: pymdl.evaluate_str(s, j)
ev2('<SETG OB <MOBLIST FOO 1>>')
ev2('<GDECL (ZOB) <LIST OBLIST OBLIST ATOM OBLIST>>')
ev2('<SETG ZOB (,OB ,OB BAR ,OB)>')   # OK
```

The value `(,OB ,OB BAR ,OB)` is `(OBLIST OBLIST ATOM OBLIST)` and independently
satisfies the decl per pymdl's own predicate:

```python
pymdl.evaluate_str(
    "<DECL? (,OB ,OB BAR ,OB) '<LIST OBLIST OBLIST ATOM OBLIST>>", i)   # => T
```

So `DECL?` (the value-vs-decl test) and `SETG`/`GDECL` enforcement disagree for the
`!`-prefixed form.

## Likely cause

The `!`/SEGMENT marker on the GDECL's type expression isn't being stripped/normalized
before the declared type is stored and later used to validate assignments. The stored
decl ends up as something a real LIST value can't match (the error text — "... is a
LIST" — reads as "expected something other than a LIST"), even though `DECL?` against
the un-prefixed decl returns true. Compare the two code paths: whatever `DECL?` does to
parse `'<LIST ...>` is correct; the GDECL/SETG path should reduce `!<LIST ...>` to the
same internal decl.

## How it was hit (context)

Loading the original **ZAP** assembler (ZIL toolchain, ~1980) on pymdl. `zap.mud`
declares the assembler's OBLIST search path global:

```
<GDECL ... (ZOB) !<LIST OBLIST OBLIST ATOM OBLIST>>          ; note the leading !
```

and the `ZAP` entry then sets it:

```
<SETG ZOB (<SETG LOCALS <MOBLIST TOPLOCALS 1>>   ; OBLIST
           ,GLOBALS                              ; OBLIST
           DEFAULT                               ; ATOM
           <GET UNDEFINED OBLIST>)>              ; OBLIST
```

This `SETG` is the first thing `<ZAP "FILE">` does, so the assembler aborts immediately
with `DECL violation: SETG ZOB is a LIST` — before pass 1 — even though the constructed
list matches the declared shape.

(Two environment prerequisites are also needed for the value to be well-typed, and are
unrelated to this bug: the `DEFAULT` and `UNDEFINED` oblists plus their `OBLIST`
associations must be predefined — pymdl's `new_interpreter` sets up ROOT/INITIAL/WORDS/…
but not these. With those provided, the four elements are OBLIST/OBLIST/ATOM/OBLIST as
shown, and the decl still wrongly rejects them solely because of the `!` prefix.)

## Repro harness

In the `zsystem` project: `python -m zsystem.zap TEST.ZAP` (after `zap.load_zap()`),
or the minimal snippet above. Related finding:
`2026-06-28-memq-member-raw-attributeerror.md`.
