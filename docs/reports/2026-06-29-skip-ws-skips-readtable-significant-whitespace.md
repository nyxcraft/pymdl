# READ skips a whitespace character even when the read-table makes it significant

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (running the historical ZIL assembler on pymdl)
- **Component:** `pymdl.reader.Reader._skip_ws` vs the read-table (`_macro_entry`).
- **Severity:** high (for read-table users) — a read-table that promotes a whitespace
  char (notably LF) to a significant / self-delimiting token can never see it; READ
  silently drops it. ZAP can't find statement boundaries and reads each file as one giant
  statement -> premature EOF.

## Summary

A read-table entry can make an otherwise-whitespace character significant — e.g. a macro
that returns the character itself, so `READ` yields it as a CHARACTER token. But
`_skip_ws` skips spaces/tabs/newlines *unconditionally, before the read-table is
consulted*. So when the table marks (say) line-feed as significant, READ still skips it
and returns the next non-whitespace token instead. (This is the whitespace analogue of the
already-fixed `;`-comment case, where `_skip_ws` was taught to consult the read-table for
`;`; the same consultation is needed for whitespace characters that carry a table entry.)

## Minimal reproduction

```python
import pymdl
from pymdl.reader import Reader
i = pymdl.new_interpreter()
ev = lambda s: pymdl.evaluate_str(s, i)
ev("<SETG RT <IVECTOR 128 0>>")
ev("<PUT ,RT 11 <FUNCTION (C) .C>>")     # ASCII 10 (LF), index 11: macro returns the char
r = Reader("A\nB", i, read_table=ev(",RT"))
print(r.read(), r.read())                # ATOM A, ATOM B  -- the LF was skipped
# expected: ATOM A, CHARACTER <LF>, ATOM B
```

## Where

`src/pymdl/reader.py`, `_skip_ws`: it advances over whitespace without first asking
`_macro_entry` whether the current character has a read-table action. A whitespace
character that the active read-table maps to a macro / self-delimiting entry should NOT be
skipped — it should be left for `read()` to return (apply the macro / return it as a
CHARACTER). Gate the whitespace-skip on "no active read-table entry for this char", the
same way the `;` comment skip is now gated.

## How it was hit (context)

ZAP marks line-feed significant in its read-table so its statement reader can find line
boundaries:

```
<ZCHR <ASCII 10> ,NOP-CHR>       ; "LINE-FEEDS ARE SIGNIFICANT" -- return LF as itself
```

`READ-STATEMENT` then reads token by token and ends the statement when `READ` returns the
LF:

```
<MAPF ,LIST
  <FUNCTION ("AUX" THING)
    <COND (<N==? <SET THING <READ ,ZIN '<MAPLEAVE <>> ,ZOB ,ZRT>> <ASCII 10>> .THING)
          (<MAPSTOP>)>>>      ; stop at the line-feed
```

Because READ never returns the LF (it's skipped), `THING` is never the line-feed,
`MAPSTOP` never fires, and the MAPF reads the *entire file* as one statement until EOF —
where the eof-routine `<MAPLEAVE <>>` returns FALSE. Up the stack, `GET-STATEMENT` then
reports `PREMATURE-END-OF-FILE` and ZAP loops on it. Verified on a 4-line `.zap`
(`.FUNCT GO` / `START::` / `RTRUE` / `.END`): the statement reader's MAPF consumed
`*FUNCT GO START : : RTRUE *END` in one go and then EOF'd, instead of stopping at each
line. With the fix, READ returns the LF and statements are delimited correctly.

## Repro harness

In `zsystem`: `python -m zsystem.zap simple.zap` (any `.zap`) floods
`PREMATURE-END-OF-FILE`; or the minimal snippet above. Related (prior ZAP blockers, fixed):
`2026-06-29-readtable-fix-entry-treated-as-ascii-not-syntax-class.md`,
`2026-06-29-readchr-nextchr-ignore-active-reader-in-read-macro.md`,
`2026-06-29-activation-below-attributeerror-in-read-macro.md`.
