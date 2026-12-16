# A `!<...>` SEGMENT passed to a QUOTE param is reduced to its element instead of kept

- **Date:** 2026-06-29
- **Reporter:** zsystem ZAP bring-up (running the historical ZIL assembler on pymdl)
- **Component:** `pymdl` SEGMENT handling for a QUOTE-param value used in a structure
  builder (`eval` / structure construction).
- **Severity:** medium-high — a structure built from a quoted SEGMENT value loses the
  SEGMENT (it becomes the segment's single element). ZAP's `DEFPSEUDO` builds malformed
  PSEUDO objects, so statement dispatch crashes.

## Summary

When a `!<...>` SEGMENT is passed to a **QUOTE param** (`'X`) and then placed into a
structure as a plain element (`(.X ...)`, no leading `!`), it should stay one element of
type SEGMENT. pymdl instead reduces it to the segment's contents (here, a single ATOM).
Plain (non-`!`) decls are kept correctly, so the divergence is specific to the SEGMENT.

## Minimal reproduction

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
ev("<DEFINE DP (PA 'DCL) <CHTYPE (.DCL HANDLER) LIST>>")   # DCL quoted; build (.DCL HANDLER)

ev("<DP FOO !<LIST ZSTR>>")          # <1> => ATOM ZSTR        (want SEGMENT !<LIST ZSTR>)
ev("<DP FOO <LIST ZSTR>>")           # <1> => FORM <LIST ZSTR>  (correct)
ev("<DP FOO <LIST [REST NUMBER]>>")  # <1> => FORM             (correct)
```

The first case should keep `<1>` as a SEGMENT (length of the result stays 2 — it is *not*
spliced into extra elements — it is collapsed to the bare atom `ZSTR`).

## Where

A QUOTE param binds its argument unevaluated, so `DCL` holds the literal `!<LIST ZSTR>`.
Referencing it as `.DCL` (no `!`) in `(.DCL HANDLER)` must place the SEGMENT as a single
element — splicing only happens with `!.DCL`. pymdl appears to unwrap/evaluate the
SEGMENT value at this point and drop in its element. The fix is to treat a SEGMENT held in
a variable as an ordinary value when referenced without `!` (no splice, no unwrap); only
`!.var` should splice.

## How it was hit (context)

ZAP defines assembler pseudo-ops with `DEFPSEUDO`, whose decl param is quoted and stored
into a PSEUDO structure:

```
<NEWTYPE PSEUDO LIST '<PSEUDO <OR FORM SEGMENT> APPLICABLE>>   ; elt 1 is FORM *or* SEGMENT
<SETG DEFPSEUDO <FUNCTION (PA 'DCL)
                  <SETG .PA <CHTYPE (.DCL ,<PARSE <STRING "P" <SPNAME .PA>>>) PSEUDO>>>>
<DEFPSEUDO *WORD   <LIST [REST NUMBER]>>   ; plain FORM decl  -> works
<DEFPSEUDO *INSERT !<LIST ZSTR>>           ; SEGMENT decl     -> broken
<DEFPSEUDO *GSTR   !<LIST ATOM ZSTR>>
<DEFPSEUDO *STR    !<LIST ZSTR>>
```

For the `!`-decl pseudos the stored PSEUDO becomes `(ZSTR <handler>)` instead of
`(!<LIST ZSTR> <handler>)`, so `<1 ,*INSERT>` is the ATOM `ZSTR`. The statement dispatcher
then does:

```
<COND (<EMPTY? <1 ,<1 .SL>>> <EMPTY? <REST .SL>>)   ; <EMPTY? ZSTR> -> ARG-WRONG-TYPE
      (<DECL? <REST .SL> <1 ,<1 .SL>>>) ...>
```

`<EMPTY?>` on the bare atom raises `ARG-WRONG-TYPE`, aborting pass 1 on the first
`.INSERT`/`.GSTR`/`.STR` statement. The non-`!` pseudos (`*WORD`/`*BYTE`, used for the
padding words) dispatch fine, which is why ZAP gets through the prepended statements and
only faults when it reaches a string pseudo.

## Repro harness

In `zsystem`: `python -m zsystem.zap zork2.zap` (ZILCH-How-to `out/*.ZAP` set, lowercased,
CR/CRLF, in CWD) -> `ARG-WRONG-TYPE` early in pass 1; or the minimal snippet above. Related
(the earlier, different `!`-segment issue, fixed):
`2026-06-29-segment-prefixed-decl-rejects-valid-value.md`.
