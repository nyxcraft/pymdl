# READ ignores its OBLIST argument (uses the current .OBLIST instead)

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (running the historical ZIL assembler on pymdl)
- **Component:** `pymdl.subrs.io.s_read` / the Reader's oblist handling.
- **Severity:** high (for callers that pass an explicit oblist) — atoms read are interned
  into the wrong oblist, so they don't match identically-named atoms the program defined
  in the intended oblist. ZAP's pseudo-ops aren't recognized.

## Summary

`<READ channel eof-routine oblist read-table>` (ch11.3) takes an explicit **oblist (or
oblist list)** as its 3rd argument: atoms read should be looked up / interned along *that*
path, not the caller's current `.OBLIST`. pymdl ignores the argument and resolves against
the current `.OBLIST`.

## Minimal reproduction

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
i._file_root = "/tmp"; open("/tmp/foo.txt","w").write("FOO\n")
ev("<SETG TARGET <MOBLIST TARGET 1>>")            # the oblist we ask READ to use
ev("<SET OBLIST (<MOBLIST CURRENT 1> <ROOT>)>")   # current path: no TARGET
ev("<SETG CH <OPEN \"READ\" \"foo\" \"txt\">>")
rd = ev("<READ ,CH <> (,TARGET <ROOT>)>")         # 3rd arg = (TARGET ROOT)
# rd interns into CURRENT, not TARGET
```

The atom `FOO` ends up in `CURRENT`; it should be in `TARGET` (the supplied path).

## Where

`src/pymdl/subrs/io.py`, `s_read`: it builds a `Reader` and passes the read-table
(`args[3]`) but not the oblist (`args[2]`). The Reader then interns along the interpreter's
current `.OBLIST`. For the duration of the read, atom lookup/intern should use the supplied
oblist argument (a single OBLIST or a LIST of them) when present — e.g. bind `.OBLIST` to
it around the `Reader.read()` (or pass it into the Reader the way the read-table is passed).

## How it was hit (context)

ZAP reads each statement with an explicit oblist `.ZOB` so the pseudo/opcode names resolve
to the atoms it interned in the `GLOBALS` oblist:

```
<SETG ZOB (.LOCALS ,GLOBALS DEFAULT <GET UNDEFINED OBLIST>)>
...
<READ ,ZIN '<MAPLEAVE <>> .ZOB .ZRT>       ; read against ZOB (which contains GLOBALS)
```

with pseudos defined via `<DEFPSEUDO *FUNCT ...>` etc. (interned in `GLOBALS`). Because the
`.ZOB` argument is ignored, a read `.FUNCT` (the read-table turns it into `*FUNCT`) interns
into the run's *current* `.OBLIST` instead of `GLOBALS`, so `,*FUNCT` is unassigned, the
statement dispatcher (`<TYPE? ,<1 .SL> OP PSEUDO>`) doesn't recognize it, and ZAP wraps it
as raw data (`*WORD`) and raises `ZAP-SYNTAX-ERROR`. Reading the same token with the
current `.OBLIST` *set to* ZOB resolves correctly — confirming the argument is what's
dropped. (This is the next ZAP blocker after the read-table / `_skip_ws` line-feed fixes,
which got statements delimiting correctly.)

## Repro harness

In `zsystem`: `python -m zsystem.zap simple.zap` (`.FUNCT GO` / `START::` / `RTRUE` /
`.END`) -> `ZAP-SYNTAX-ERROR` on the `.FUNCT` line; or the minimal snippet above. Related
(prior ZAP blockers, fixed):
`2026-06-29-readtable-fix-entry-treated-as-ascii-not-syntax-class.md`,
`2026-06-29-skip-ws-skips-readtable-significant-whitespace.md`.
