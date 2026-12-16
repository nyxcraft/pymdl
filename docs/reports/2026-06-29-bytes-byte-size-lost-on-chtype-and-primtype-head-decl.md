# BYTES byte-size is lost by CHTYPE, and `<<PRIMTYPE BYTES> n>` decls ignore it — ZSTR string path fails its DECL

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (assembling a game that prints a string)
- **Component:** `pymdl` — `subrs/type_ops.py` `_shallow_copy`/`CHTYPE`, and `decl.py`
  `matches` (the byte-size special-case).
- **Severity:** medium-high — two coupled byte-size bugs that together make any ZSTR
  (Z-machine 5-bit packed string) fail the DECL on ZAP's string-output path. Blocks
  assembling/printing any game text (the toolchain's whole string feature).

This is two small, tightly-related bugs found on the same line; both must be fixed for the
ZSTR path to typecheck. Follow-on to
`2026-06-29-bytes-decl-treats-byte-size-as-element-pattern.md` (the `<BYTES n>` byte-size
fix), which covered only the bare-atom head.

## Bug A — `CHTYPE` (via `_shallow_copy`) resets a BYTES's byte-size to 8

`<CHTYPE byte-string type>` should preserve the byte-string's **byte-size** (bits per byte);
the type tag is independent of the storage width. pymdl drops it — any CHTYPE of a BYTES
yields a byte-size-8 result, even `BYTES`->`BYTES`.

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
ev('<BYTE-SIZE <BYTES 5 7 7 7>>')                       # 5   -- constructor is fine
ev('<NEWTYPE ZSTR BYTES \'<BYTES 5>>')
ev('<BYTE-SIZE <CHTYPE <BYTES 5 7 7 7> ZSTR>>')         # 8   -- WANT 5 (CHTYPE lost it)
ev('<BYTE-SIZE <CHTYPE <BYTES 5 7 7> BYTES>>')          # 8   -- WANT 5 (even BYTES->BYTES)
```

**Where:** `src/pymdl/subrs/type_ops.py`, `_shallow_copy` (~line 62):

```python
if isinstance(obj, T._Seq):
    new = type(obj)(list(obj.items)); new.type_name = obj.type_name   # drops byte_size
    return new
```

For a `T.Bytes`, the constructor's second arg is `byte_size`; rebuilding with
`type(obj)(list(obj.items))` defaults it to 8. Carry it over, e.g.

```python
if isinstance(obj, T.Bytes):
    new = T.Bytes(list(obj.items), getattr(obj, "byte_size", 8))
else:
    new = type(obj)(list(obj.items))
new.type_name = obj.type_name
```

## Bug B — `<<PRIMTYPE BYTES> n>` (primtype-pattern head) doesn't get byte-size matching

The byte-size DECL fix special-cased the **atom** head `<BYTES n>`. The ZIL sources also
write the decl with a `<PRIMTYPE BYTES>` head, `<<PRIMTYPE BYTES> n>`, which must mean the
same thing (a byte-string of byte-size `n`). pymdl still treats the trailing `n` as a
positional element pattern there, so a genuine byte-size-`n` byte-string fails:

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
ev('<SETG B5 <BYTES 5 7 7 7>>')                         # byte-size 5
ev("<DECL? ,B5 '<BYTES 5>>")                            # T      -- atom head OK (prior fix)
ev("<DECL? ,B5 '<<PRIMTYPE BYTES> 5>>")                 # #FALSE -- WANT T (same meaning)
```

**Where:** `src/pymdl/decl.py`, `matches`. When the FORM head is the pattern
`<PRIMTYPE BYTES>` (handled by the "head is itself a pattern" branch, ~line 127) and the
object's primtype is `BYTES`, a lone trailing FIX is the byte-size, not an element pattern —
the same rule as the bare-`BYTES`-head case. (It should also accept a CHTYPE of BYTES, e.g.
a `ZSTR` value, since `<PRIMTYPE BYTES>` matches by primtype.)

## How it was hit (context)

ZSTR is the Z-machine packed-string type, `<NEWTYPE ZSTR BYTES '<BYTES 5>>` (zstr.mud.2:5),
built as `<CHTYPE <BYTES 5 !.BTUP> ZSTR>` (zstr.mud.2:74) — a byte-size-5 byte-string. ZAP's
`OUTSTR` walks it to emit packed words (zap.mud.171:869):

```
<DEFINE OUTSTR (STR …) #DECL ((STR) ZSTR …)
   <MAPR <> <FUNCTION (BYTS)
                      #DECL ((BYTS) <<PRIMTYPE BYTES> 5>)     ; <-- here
                      <SET WRD <ORB <1 .BYTS> …>> …>
         .STR>>
```

Each `BYTS` is a `REST` of the ZSTR (still primtype BYTES, byte-size 5). Two failures stack
up: (A) the ZSTR was CHTYPE'd, so pymdl thinks its byte-size is 8, not 5; and (B) even at the
correct size, the `<<PRIMTYPE BYTES> 5>` decl wouldn't match. The MAPR's first call raises
`DECL violation: BYTS is ZSTR, not declared type`. With both fixed, `BYTS` satisfies its
decl and OUTSTR emits the packed string.

## Status

Pipeline state: ZILCH compiles and ZAP assembles a string-free game to a runnable `game.zip`
(ZIP loads it, passes the `*400*` version check, and executes). Adding any printed text
(`<PRINTI "…">`) routes through ZSTR/OUTSTR and trips these two byte-size bugs — the only
thing between the toolchain and games that actually print.

## Repro harness

Minimal snippets above. Full path: a `game.zil` whose `GO` routine does
`<PRINTI "HELLO"> <CRLF> <QUIT>`, compiled with `zsystem.zilch.load_zilch` then
`zsystem.zap.assemble` -> `DECL violation: BYTS is ZSTR …` in `OUTSTR`. Related (fixed):
`2026-06-29-bytes-decl-treats-byte-size-as-element-pattern.md`.
