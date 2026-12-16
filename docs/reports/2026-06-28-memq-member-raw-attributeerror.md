# MEMQ / MEMBER raise a raw `AttributeError` on a non-structured second argument

- **Date:** 2026-06-28
- **Reporter:** zsystem ZILCH bring-up (loading the historical ZIL compiler on pymdl)
- **Component:** `pymdl.subrs.struc` — `MEMQ`, `MEMBER` (and likely peers)
- **Severity:** medium — an MDL-level type error surfaces as an uncatchable Python
  exception, which aborts the interpreter loop instead of signalling a normal MDL ERROR.

## Summary

`<MEMQ x s>` and `<MEMBER x s>` assume the second argument `s` is a structured object
(it calls `s.length()` / `s.nth()` / `s.view()`). When `s` is a non-structured value
such as a `FIX`, the SUBR raises a bare `AttributeError` rather than an `MDLError`. In
real MDL this is a TYPE error on the second argument and is a normal, catchable
condition (programs routinely run `<MEMQ ...>` inside a `<COND>` and depend on it
erroring cleanly rather than crashing the host).

## Minimal reproduction

```python
import pymdl
i = pymdl.new_interpreter()
pymdl.evaluate_str("<MEMQ 1 2>", i)     # AttributeError: 'Fix' object has no attribute 'length'
pymdl.evaluate_str("<MEMBER 1 2>", i)   # same
```

Expected (real MDL): a TYPE error, e.g.

```
*ERROR*
SECOND-ARGUMENT-WRONG-TYPE
MEMQ
...
```

i.e. an `MDLError`, not a Python `AttributeError` (currently `isinstance(e, MDLError)`
is `False`).

## Where

`src/pymdl/subrs/struc.py`:

```python
@subr("MEMQ")
def s_memq(interp, args):
    x, o = args[0], args[1]
    for idx in range(o.length()):          # <-- o may be a Fix; no type guard
        if eq_exact(x, o.nth(idx + 1)):
            return o.view(idx)
    return T.False_()

@subr("MEMBER")
def s_member(interp, args):
    x, o = args[0], args[1]
    for idx in range(o.length()):          # <-- same
        ...
```

Compare `PUT`/`PUTREST` a few lines up, which *do* guard
(`if not isinstance(o, T._Seq): raise MDLError(...)`). `MEMQ`/`MEMBER` are missing the
equivalent check. Worth auditing the rest of `struc.py` for other structure SUBRs that
call `.length()`/`.nth()` without first checking `isinstance(o, T._Seq)` (or the
appropriate primtype), so they all signal a uniform MDL TYPE error.

## Suggested fix

Add a structured-type guard mirroring `PUTREST`:

```python
@subr("MEMQ")
def s_memq(interp, args):
    x, o = args[0], args[1]
    if not isinstance(o, T._Seq):
        raise MDLError("MEMQ: second argument not a structure", o)
    ...
```

(MDL accepts STRING/LIST/VECTOR/UVECTOR/TUPLE here; `T._Seq` covers the list-backed
ones and `String` already presents the same `length`/`nth`/`view` interface, so the
guard should admit `String` too.)

## How it was hit (context)

Discovered while bringing up the original **ZILCH** (ZIL compiler, ~1980) on pymdl in a
separate project (`zsystem`). The full compiler stack loads and `<ZILCH "TEST">` runs —
it prints its banner and opens the input file — then aborts here. The triggering call is
in `ZSTR`'s `ZCHR-CS`:

```
<DEFINE ZCHR-CS (C "AUX" RSTR)
    <COND (<OR <==? .C <ASCII 32>> <==? .C <ASCII 13>>> 3)
          (<SET RSTR <MEMQ .C ,ZCHRS>>        ; <-- C is a CHARACTER, ,ZCHRS came back 0
           ...)>>
```

Instrumentation showed the actual call was `<MEMQ !\. 0>`: arg 1 a `CHARACTER` (`.`),
arg 2 a `FIX` `0`.

### Secondary observation (separate issue, not the subject of this report)

`,ZCHRS` evaluating to `0` rather than the Z-character STRING that `ZSTR` sets via
`<SETG ZCHRS "abc...">` is itself suspect. `ZCHRS` is a package-*internal* atom of
`ZSTR` (not in its `<ENTRY ...>` list), and the reference fires from code pulled in by
`<USE "ZSTR">` elsewhere. This smells like a package internal-symbol / OBLIST-scoping
difference (a same-named `ZCHRS` in another oblist resolving to an unrelated/zero
value). It may be a genuine pymdl gap or an artifact of the resilient loader; worth a
separate look. Once `MEMQ` raises a proper `MDLError`, the failure will at least surface
as a normal MDL condition instead of crashing, which should make that investigation
easier.

## Repro harness

In the `zsystem` project: `python -m zsystem.zilch --compiler` then `<ZILCH "TEST">`
on a one-line `TEST.ZIL`, or run its `tests/test_zilch.py::test_zilch_entry_point_runs`.
