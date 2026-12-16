# `#BYTES` printed form omits the byte-size, so GC-DUMP/GC-READ can't round-trip a non-8-bit byte-string

- **Date:** 2026-06-29
- **Reporter:** zsystem ZIP bring-up (the `DTRACE?` symbol-trace path)
- **Component:** `pymdl` — the BYTES printer (`#BYTES [...]` unparse) and reader, hence the
  textual `GC-DUMP`/`GC-READ` pair (`subrs/io.py`).
- **Severity:** medium — only affects byte-strings whose byte-size isn't 8 that are dumped
  and re-read as text. Blocks ZIP's debug-trace path (loading the `.DSYMBOLS` sidecar), but
  not the normal pipeline (story images are 8-bit). Two prior byte-size fixes
  (`...bytes-decl-treats-byte-size-as-element-pattern`, `...bytes-byte-size-lost-on-chtype...`)
  make in-memory byte-size correct; this is the remaining serialization hole.

## Summary

A `BYTES` carries a byte-size (bits per byte). pymdl's printed representation
`#BYTES [e1 e2 ...]` records only the elements, not the byte-size, so it is lossy for any
byte-string whose size isn't the default 8. `GC-DUMP` is implemented as that textual
unparse (and `GC-READ` as `READ`), so a dump/read round-trip of a byte-size-N (N != 8)
byte-string comes back at size 8.

## Minimal reproduction

```python
import pymdl
from pymdl.reader import Reader
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)

ev('<BYTE-SIZE <IBYTES 18 3 5>>')          # 18  -- in memory it's right
pymdl.unparse(ev('<IBYTES 18 3 5>'))       # '#BYTES [5 5 5]'  -- byte-size 18 is GONE

# round-trip (what GC-DUMP -> GC-READ does):
txt  = pymdl.unparse(ev('<IBYTES 18 3 5>'))
back = Reader(txt + ' ', i).read()
i.setg('B', back)
ev('<BYTE-SIZE ,B>')                       # 8   -- WANT 18
```

So `(0 #BYTES [5 5 5])` re-read fails `<DECL? … '<LIST FIX <BYTES 18>>>` (the byte-string is
size 8, not 18).

## Where

- Printer: the `BYTES` unparse emits `#BYTES [elts]` with no size field. It should encode
  the byte-size when it isn't 8 — e.g. `#BYTES 18 [5 5 5]` (a leading size before the
  element vector) — and the reader must parse that back into `T.Bytes(elts, size)`.
- `subrs/io.py` `GC-DUMP`/`GC-READ`: these ride on unparse/READ, so fixing the
  printer+reader fixes the round-trip. (Real MDL's GC-DUMP is a binary image format that
  preserves everything; pymdl's is a documented textual stand-in — it just needs the
  byte-size to survive.)

A bare `#BYTES [...]` (no size) should keep defaulting to 8 for backward compatibility.

## How it was hit (context)

ZAP's `DTRACE?` mode writes a per-instruction symbol sidecar. The symbol *index* is a
byte-size-18 byte-string, `<SETG DSYMBOLS <IBYTES 18 …>>` (zap.mud.171:989), dumped paired
with a base address: `<GC-DUMP (,DSBOT ,DSYMBOLS) .ZIN>` (zap.mud.171:1011). ZIP reads it
back when run with dtrace (zip.mud.96:806, 858-859):

```
(DSTUFF) <LIST FIX <BYTES 18>>          ; the declared shape
…
<SET DSTUFF <GC-READ .ZIN>>             ; <-- DECL violation: SET DSTUFF is a LIST
```

`GC-READ` returns `(0 #BYTES […])` with the byte-string at size 8, so it fails the
`<BYTES 18>` element of DSTUFF's decl and ZIP aborts before tracing.

## Status

This is specific to ZIP's `DTRACE?` debug path. The toolchain's main path is unaffected
(8-bit story images round-trip fine — ZIP loads and runs games, including printed text).
The `.DTEXT` write path and the ZAC disk-stream routines (DSOPEN/DSPRINT/DSREAD/DSCLOSE,
supplied by zsystem as Python stand-ins for their PDP-10 assembly) are verified working;
this byte-size serialization gap is the only thing left before the symbol-annotated
instruction trace round-trips.

## Repro harness

Minimal snippet above. Full path: `zsystem.zap.assemble(i, 'game', dtrace=True)` writes
`game.DTEXT` + `game.dsymbols`; then `zsystem.zip.run(i, 'game', dtrace=True)` ->
`DECL violation: SET DSTUFF is a LIST` at the `<GC-READ>` of `.DSYMBOLS`. Related (fixed):
`2026-06-29-bytes-byte-size-lost-on-chtype-and-primtype-head-decl.md`,
`2026-06-29-bytes-decl-treats-byte-size-as-element-pattern.md`.
