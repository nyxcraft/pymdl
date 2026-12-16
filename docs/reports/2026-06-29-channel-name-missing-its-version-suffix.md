# CHANNEL file name (`<8 .CHANNEL>`) lacks the ITS `;version` suffix

- **Date:** 2026-06-29
- **Reporter:** zsystem ZILCH bring-up (running the historical ZIL compiler on pymdl)
- **Component:** `pymdl.subrs.system` — `_set_channel_names` / the slot-8 "real file name".
- **Severity:** low–medium — follow-on to the now-fixed empty-name-slot bug. Code that
  parses the ITS-style `NAME.EXT;VERSION` out of a channel name (ID-GEN in ZILCH) fails
  because the version field is absent.
- **Relationship:** depends on the fix for
  `2026-06-29-channel-file-name-slots-not-populated.md` (now landed — `<8 .CHANNEL>` is
  populated). This report refines what that slot should contain.

## Summary

With the channel-name fix in place, `<8 .CHANNEL>` now returns the resolved file name
(good): `"test.zil"`. But ITS file names carry a **version** after a semicolon
(`NAME.EXT;VERSION`, e.g. `TEST.ZIL;1`), and MDL programs split on that `;`. pymdl's
slot-8 name has no `;version`, so a program scanning for the `;` gets `FALSE` where it
expects the version string.

## Reproduction

```python
import pymdl
i = pymdl.new_interpreter()
i._file_root = "."                 # serve files from CWD; have a lowercase test.zil here
ev = lambda s: pymdl.evaluate_str(s, i)
ev('<SETG CH <OPEN "READ" "TEST" "ZIL">>')
ev('<8 ,CH>')                      # "test.zil"
ev('<MEMQ !\\. <8 ,CH>>')          # ".zil"        (the EXT part -- fine)
ev('<MEMQ !\\; <MEMQ !\\. <8 ,CH>>>')   # #FALSE () -- no ";version" present
```

Expected (ITS): `<8 .CHANNEL>` is something like `"TEST.ZIL;1"`, so `<MEMQ !\; ...>`
returns `";1"` (a STRING).

## Where

`src/pymdl/subrs/system.py`, `_set_channel_names`: slot 8 is set to "the resolved leaf
incl. extension, e.g. `TEST.ZIL`" but no `;version` is appended.

## Suggested fix

Append an ITS version to the slot-8 "real file name" — a constant `;1` is enough to model
a single-version file (`fname + ";1"`), so that `NAME.EXT;VERSION` parsing finds the `;`.
(If a fuller model is wanted later, the version could reflect actual on-disk generations,
but `;1` satisfies the parsers.) Casing is a separate, minor question — ITS names were
uppercase; ID-GEN only needs the delimiters, so lowercase is acceptable for the version
parse.

## How it was hit (context)

`<ZILCH "TEST">` reaches ID-GEN (after the slot-8 fix), which parses the game version out
of the input file's name:

```
<DEFINE ID-GEN (C "AUX" (X <MEMQ !\. <8 .C>>) Y)
        #DECL ((C) CHANNEL (X Y) <STRING CHARACTER [REST CHARACTER]>)
        <SET Y <MEMQ !\; .X>>        ; <-- FALSE when the name has no ";version"
        <SETG ZORK-VERSION <PARSE <SUBSTRUC .X 1 <- <LENGTH .X> <LENGTH .Y>>>>>>
```

`X` is `<MEMQ !\. "test.zil">` = `".zil"`; `<MEMQ !\; ".zil">` is `FALSE`; the `#DECL`
declares `Y` a non-empty `STRING`, so the `<SET Y ...>` raises
`DECL violation: SET Y is a FALSE`. With a `;version` in the name, `Y` would be the
version STRING and ID-GEN would parse `ZORK-VERSION` and continue.

## Repro harness

In `zsystem`: `python -m zsystem.zilch --compiler`, place a lowercase `test.zil` in the
CWD, then evaluate `<ZILCH "TEST">`. Related:
`2026-06-29-channel-file-name-slots-not-populated.md`,
`2026-06-28-memq-member-raw-attributeerror.md`.
