# OPEN leaves the CHANNEL's file-name slots empty (`<8 .CHANNEL>` is 0, not the name)

- **Date:** 2026-06-29
- **Reporter:** zsystem ZILCH bring-up (running the historical ZIL compiler on pymdl)
- **Component:** `pymdl.subrs.system` — `OPEN` / the `_channel()` CHANNEL structure.
- **Severity:** medium — a program that reads file-name fields out of a CHANNEL (a normal
  MDL idiom) sees `0` instead of the name, so name-derived logic silently misbehaves or
  errors. Blocks ZILCH past startup.

## Summary

`<OPEN mode name1 name2 ...>` returns a CHANNEL, but the channel's **file-name slots are
left at 0** — `OPEN` never records the name it was given (or the resolved path) into the
structure. Real MDL CHANNELs carry the open file's name components in fixed slots (the
MDL manual, ch11, defines named CHANNEL fields), and programs read them back. In
particular ID-GEN in ZILCH reads `<8 .CHANNEL>` expecting the file-name STRING.

## Reproduction

```python
import pymdl
i = pymdl.new_interpreter()
# (needs a file root configured so OPEN serves a real file; in zsystem this is set up
#  by the loader. Any successfully-OPENed read channel shows the same empty name slots.)
ev = lambda s: pymdl.evaluate_str(s, i)
ev('<SETG CH <OPEN "READ" "TEST.ZIL">>')
ev('<TYPE ,CH>')      # CHANNEL
ev('<LENGTH ,CH>')    # 20
ev('<8 ,CH>')         # => 0   (expected: the file-name STRING, e.g. "TEST.ZIL")
```

Every slot is `0` except field 3 (the open/status word):

```
<1 ,CH>=0  <2 ,CH>=0  <3 ,CH>=196691  <4 ,CH>=0 ... <8 ,CH>=0 ... <20 ,CH>=0
```

So none of `name1`/`name2`/device/etc. that were passed to `OPEN` survive in the channel.

## Where

`src/pymdl/subrs/system.py`:

- `_channel()` (~line 237) builds the CHANNEL as a vector of zeros with only field 3 set
  ("A minimal CHANNEL structure. Field 3 is the open/status word ...").
- `s_open()` (~line 360) resolves `args[1:]` (name1, name2, dev, snm) to a real path and
  opens it, but does not write the name string(s) back into the channel's name slots
  before returning.

## Suggested fix

After a successful open, populate the CHANNEL's file-name slot(s) with the name string
the caller passed (and ideally the device/second-name too). At minimum, slot 8 should
hold the file name as a `STRING` so `<8 .CHANNEL>` returns it. The exact ITS slot
assignments are in the MDL manual ch11 (the CHANNEL's named fields); matching slot 8 to
the file-name field is what existing code relies on.

A pragmatic version: store the joined `name1.name2` (or the resolved leaf name) as a
`T.String` in the file-name slot(s) of the vector `_channel()` returns, inside
`s_open()`.

## How it was hit (context)

Loading and running ZILCH (the ZIL compiler, ~1980). `<ZILCH "TEST">` opens `TEST.ZIL`
and, before reading it, calls ID-GEN to derive the game version from the *file name*:

```
<DEFINE ID-GEN (C "AUX" (X <MEMQ !\. <8 .C>>) Y)
        #DECL ((C) CHANNEL (X Y) <STRING CHARACTER [REST CHARACTER]>)
        <SET Y <MEMQ !\; .X>>
        <SETG ZORK-VERSION <PARSE <SUBSTRUC .X 1 <- <LENGTH .X> <LENGTH .Y>>>>>>
```

`<8 .C>` is expected to be the file-name STRING (note the `#DECL`: `X`/`Y` are STRINGs);
ID-GEN scans it for `.` and `;` to split off the version. Because `<8 .C>` is `0`, the
inner `<MEMQ !\. 0>` is handed a non-structure. (With the recent MEMQ fix this now raises
a clean `MDLError: MEMQ: second argument is not a structure` instead of crashing — see
`2026-06-28-memq-member-raw-attributeerror.md` — but the underlying cause is this empty
channel name slot, not MEMQ.)

## Repro harness

In the `zsystem` project: `python -m zsystem.zilch --compiler`, then with `TEST.ZIL` in
the current directory evaluate `<ZILCH "TEST">`; it reaches ID-GEN and faults on the
empty `<8 .CHANNEL>`. Related: `2026-06-28-memq-member-raw-attributeerror.md`,
`2026-06-29-segment-prefixed-decl-rejects-valid-value.md`.
