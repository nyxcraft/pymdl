# MAPF/MAPR raise a raw `AttributeError` on a non-structured mapped argument

- **Date:** 2026-06-29
- **Reporter:** zsystem ZILCH bring-up (running the historical ZIL compiler on pymdl)
- **Component:** `pymdl.subrs.control` — `_slen` / `_do_map` (the MAPF/MAPR machinery).
- **Severity:** medium — an MDL-level type error surfaces as an uncatchable Python
  exception that aborts the interpreter loop instead of a normal MDL ERROR. Same class as
  the already-fixed MEMQ/MEMBER issue.

## Summary

`<MAPF ... struct>` (and `MAPR`) compute each mapped structure's length via `_slen`,
which assumes the argument is a STRING or has `.items`. When a mapped argument is a
non-structure (e.g. an `ATOM`), `_slen` raises a bare `AttributeError: 'Atom' object has
no attribute 'items'` rather than an `MDLError`. In real MDL, mapping over a non-structure
is a TYPE error (a normal, catchable condition).

## Minimal reproduction

```python
import pymdl
i = pymdl.new_interpreter()
pymdl.evaluate_str("<MAPF <> ,LENGTH <QUOTE FOO>>", i)
# AttributeError: 'Atom' object has no attribute 'items'   (isinstance MDLError -> False)
```

Expected: an `MDLError` TYPE error (MAPF/MAPR require structured arguments), as MEMQ now
gives for its non-structured argument.

## Where

`src/pymdl/subrs/control.py`, `_slen` (~line 335):

```python
def _slen(struct):
    return len(struct.value) if isinstance(struct, T.String) else len(struct.items)
    #                                                                  ^^^^^^^^^^^^
    # struct may be an ATOM (or any non-structure) -> AttributeError
```

called from `_do_map` (~line 345) for every mapped argument. Guard for a structured
argument (mirroring the recent MEMQ/MEMBER fix) and raise a clean `MDLError` otherwise —
e.g. require `isinstance(struct, (T._Seq, T.String))` (plus whatever other PRIMTYPEs MAPF
legitimately accepts) before taking the length.

## How it was hit (context)

This is the **last** thing standing between the current engine and a working ZILCH run on
a trivial program. With the earlier fixes in place (MEMQ type error, `!`-segment DECL,
channel name slot + `;version`), `<ZILCH "TEST">` on

```
<ROUTINE GO () <TELL "Hello."> <RTRUE>>
```

now **actually compiles** — it prints `Compiling routine: GO`, emits ZAP assembly to
`test.zap` (`.FUNCT GO` / `CALL TELL,...`), and reaches the post-compile phase (CHECKUP /
symbol processing). There a `MAPF` iterates over a collection that includes an `ATOM`, and
`_slen` crashes with the raw `AttributeError` above. The expected/benign compilation
diagnostics for such a bare snippet (`NO-GAME-ID`, `NO-ENDLOAD-ADDRESS`, undefined
routine `TELL`) print first; the `AttributeError` is what aborts instead of finishing.

## Repro harness

In `zsystem`: `python -m zsystem.zilch --compiler`, place the `<ROUTINE GO () ...>` above
as a lowercase `test.zil` in the CWD, and evaluate `<ZILCH "TEST">`; or the one-line
snippet above. Related (same class): `2026-06-28-memq-member-raw-attributeerror.md`.
