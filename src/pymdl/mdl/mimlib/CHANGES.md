# CHANGES

## The shape of it

| | count |
| --- | --- |
| `.mud` files BYTE-IDENTICAL to an archived original | **1** |
| modified here | **0** |
| **total** | **1** |

## Where it came from

`~/muddle/mim/development/mim/vax/mimlib`, the MIM library of the PDP-10/muddle
checkout. Read-only; `../MANIFEST.tsv` carries the derived provenance.

## Why only one file

MIMLIB has 62 modules. This directory holds the ones MIMC needs that pymdl
does not already supply, which is currently just `list-hacks.mud` — `PEEP`
calls its `LREVERSE` twice and nothing else defines it.

Everything else MIMC reaches for is either

* **pymdl's already**, as a Python prelude shim (`NEWSTRUC`, `MSETG` — see
  `subrs/registry.py`). This is the pymac peer doctrine: a Python
  implementation of a library routine is the peer of the era's compiled one.
  Staging the era's own `newstruc.mud` over them makes things WORSE, not
  better — its DEFINEs use ADECL parameter lists and MIM's own `<CALL NTHR
  ...>`, and the failure takes MSETG down with it.

* **stubbed**, as `mimc.mload` itself stubs nine packages with an empty
  `<PACKAGE>`/`<ENDPACKAGE>` pair: MIMC names them but does not need them.
  `src/pymdl/mim/compiler.py` carries that list and the reason for each.

`backquote.mud` deserves its own note: MIMC does not use it. COMPDEC installs
its own backquote reader into the READ-TABLE (`BQ-RD`, compdec.mud:333) under
the same `<TYPEPRIM FIX>` test it uses everywhere else, and pymdl's reader
runs it — the entry is a MIM-format VECTOR, which `reader.py::_macro_entry`
reads on MIM interpreters only. The library's own `backquote.mud` could not
have served anyway: it says so itself ("this package can only be used
compiled") and calls `<CALL NTHR READ-TABLE ,M$$LVAL>` into the MIM kernel.
