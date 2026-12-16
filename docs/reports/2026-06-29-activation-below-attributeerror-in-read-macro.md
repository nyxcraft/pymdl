# Applying a FUNCTION as a read-macro crashes if it uses REPEAT/PROG (`Activation has no _below`)

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (running the historical ZIL assembler on pymdl)
- **Component:** `pymdl.eval._apply_function` (activation setup) when reached via a
  read-macro (`reader._run_read_macro` -> `apply_evaluated`).
- **Severity:** high (for read-macro users) — any read-macro whose function opens an
  activation (REPEAT/PROG/named FUNCTION) raises. ZAP's comment + string read-macros do.

## Summary

When a read-macro's FUNCTION is applied during `READ` and its body opens an activation
(e.g. `<REPEAT () ...>`), `_apply_function` raises:

```
AttributeError: 'Activation' object has no attribute '_below'
```

at `act._below = _frames[-1] if _frames else None`. The activation object created on this
path doesn't have `_below` initialised (or is a variant that never gets it), so assigning
through it / using it fails.

## Minimal reproduction

```python
import pymdl
from pymdl.reader import Reader
i = pymdl.new_interpreter()
ev = lambda s: pymdl.evaluate_str(s, i)
ev("<SETG RT <IVECTOR 128 0>>")
ev("<PUT ,RT 65 <FUNCTION (C) <REPEAT () <RETURN <READCHR>>>>>")  # '@' read-macro using REPEAT
Reader("@X", i, read_table=ev(",RT")).read()
# AttributeError: 'Activation' object has no attribute '_below'
```

A read-macro function with no activation (e.g. `<FUNCTION (C) <READCHR>>`) works; adding a
`REPEAT`/`PROG` triggers it.

## Where

`src/pymdl/eval.py`, `_apply_function` (~line 334): `act._below = _frames[-1] if _frames
else None`. Reached via `reader._run_read_macro` -> `eval.apply_evaluated` ->
`_apply_function`. The activation created when applying a function inside a read-macro
needs the same `_below` setup the normal apply path gives it. (Likely the read-macro path
builds/enters the activation slightly differently, so `_below` is never attached.)

## How it was hit (context)

ZAP tokenizes with read-macros that loop with `READCHR`:

```
<DEFINE FLUSH-COMMENT (C)            ; the ';' read-macro
    <REPEAT () <AND <==? <READCHR> <ASCII 13>> <RETURN>>>   ; read to end-of-comment
    #SPLICE ()>
```

and `READ-ZSTR` (the `"` macro) similarly. Because the activation bug derails the
`REPEAT`, `FLUSH-COMMENT` does not consume the whole comment: reading
`FOO ; this is a comment<CR>NEXT` leaks `is a comment` as atoms instead of skipping to the
CR. In a full ZAP run those leaked comment tokens corrupt statements and ZAP overruns the
input, ending pass 1 with a flood of `PREMATURE-END-OF-FILE` (it read the whole file —
`_filepos` at EOF — having mis-parsed the comments). With the activation fixed,
`FLUSH-COMMENT`/`READ-ZSTR` loop correctly and the comment is consumed.

## Repro harness

In `zsystem`: `python -m zsystem.zap zork2.zap` (ZILCH-How-to `out/*.ZAP` set, lowercased,
CR/CRLF line endings, in CWD) floods PREMATURE-END-OF-FILE in pass 1; or the minimal
snippet above. Related (prior ZAP blockers, fixed):
`2026-06-29-readtable-fix-entry-treated-as-ascii-not-syntax-class.md`,
`2026-06-29-percent-readeval-form-result-not-spliced-as-code.md`,
`2026-06-29-mapf-structureless-form-rejected.md`,
`2026-06-29-readchr-nextchr-ignore-active-reader-in-read-macro.md`.
