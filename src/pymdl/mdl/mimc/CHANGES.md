# CHANGES

What is in this directory, how it differs from the era source it came from,
and why each difference exists.

## The shape of it

| | count |
| --- | --- |
| `.mud` files BYTE-IDENTICAL to an archived original | **42** |
| modified here | **0** |
| reconstructions | **0** |
| **total** | **42** |

Nothing in this directory has been changed. Every file is a byte-for-byte copy
of its original, and `cmp` says so for all 42.

## Where it came from

`~/muddle/mim/development/mim/mimc`, the MIMC directory of the PDP-10/muddle
checkout (github.com/PDP-10/muddle, commit d73ace3, "Machine-Independent MDL
for TOPS-20 and VAX", 2018-04-17). That tree is read-only; nothing in this
project writes to it. `../MANIFEST.tsv` records provenance, era date and sha1
for every file, derived by CONTENT rather than asserted — regenerate it with

    PYTHONPATH=src python tools/mdl_manifest.py

## What MIMC is

The MDL-to-M-code compiler: the middle of MIM (Machine-Independent MDL), the
system Blank and Reeve designed in 1981-84 to carry MDL off the PDP-10. MIMC
is written in MDL, so pymdl can run it — `src/pymdl/mim/compiler.py` does, and
`tests/test_mimc.py` compiles functions with it and runs the result on this
repo's M-code machine.

**It is the same compiler as `../compil`.** Twenty-two of these 41 modules
share their names, and hundreds of identical lines each, with the PDP-10
compiler we already vendor: PASS1, SYMANA, CARANA, STRANA, NOTANA, MAPANA,
CODGEN, CARGEN, NOTGEN, NEWREP, STRGEN, MMQGEN, LNQGEN, ALLR, BUILDL, MAPGEN,
SUBRTY, BITSGEN, CHKDCL, COMPDEC, CDRIVE, NPRINT. What differs is the back
end — MIMGEN emits M-code where ASSEM/COMCOD emit PDP-10 instructions — plus
COMFIL for NCOMFI, and DEATH and PEEP, which are new.

## The dialect

These sources are **MIM**, not release 55 or 105, and will not load into a
plain pymdl interpreter. `src/pymdl/mim/dialect.py` installs the differences
they use, each cited to `~/muddle/mim/mim.txt` ("MIM-Muddle differences", the
era's own list) or to the source that forced it:

| | |
| --- | --- |
| `AP:ATOM` is an ADECL, not an atom named `AP:ATOM` | mim.txt, "Changes in types" |
| `<TYPEPRIM FIX>` is FIX, not WORD | mim.txt:49 |
| `<TYPEPRIM TUPLE>` is VECTOR | mim.txt:58 |
| an OFFSET's slots are readable with NTH | mim.txt:128 |
| `<PUT-DECL atom d>` is `<PUTPROP atom DECL d>` | mim.txt:138 |
| `<LSH>` and the bitwise SUBRs answer a FIX | death.mud:142, :150 |
| `"VALUE"` is an argument-list marker | death.mud:277, and every .mima GFCN |
| an OFFSET may carry a third slot, read by `ELEMENT-DECL` | mim.txt:128 |

That last one is small and load-bearing out of proportion to its size. NOTANA
registers **every** analyzer it has — `==?`, `N==?`, `TYPE?`, `=?`, `N=?`,
`NOT`, `VALID-TYPE?`, `TYPE-C`, `INDEX`, `PUT-DECL`, `GET-DECL` — behind one
guard:

    <COND (<AND <GASSIGNED? NOT-ANA> <GASSIGNED? ELEMENT-DECL>> ...)>

so without `ELEMENT-DECL` the block is skipped and MIMC compiles `<==? .X 0>`
into a call back into `EVAL` at run time instead of a `VEQUAL?` instruction.

COMPDEC tests for the dialect itself and says which side it is on:

    <COND (<N==? <TYPEPRIM FIX> FIX> <FLOAD "PS:<COMPIL>POPWR2.FBIN">)>

— on the PDP-10 that is true and POPWR2 arrives as compiled pure code; under
MIM it is false and `cargen.mud:1070`'s MDL definition serves.

## The three files that are not packages

`root-stuff.mud` interns M-code's vocabulary (`DEAD`, `TYPE-CODE`, `IFSYS`,
`RECORD-TYPE`, `=`, the `T$` type names) into ROOT. `macros.mud` is an
`<RPACKAGE>`, so its ENTRYs land in ROOT and nothing `<USE>`s it — it is what
defines `CASE`, which mim.txt calls a built-in but which MIMC carries as its
own `<DEFMAC CASE ...>`. Both are loaded by name. `load-new.mud`, `mset.mud`,
`msetc.mud` and `casefcn.mud` are not loaded at all: they FLOAD `.MSUBR` files
(compiled M-code) that the archive does not carry.

## Where MUM has to be stood in for

MUM — the MDL interpreter MIM ran on — did not survive as source (see
`~/mdl106.changes` §44), and MIMC calls into it. `src/pymdl/mim/mum.py`
supplies what it reaches, each piece built from evidence in MIMC's own
sources:

| what | evidence |
| --- | --- |
| `,M$$TYPE-INFO!-INTERNAL` and the slot numbers around it | chkdcl.mud:1515, mimc-grdump.mud:16-47 |
| `<TYPE-C x>` in MIM's `(index << 6) \| primcode` encoding | the same, via `<LSH .ARG -6>` |
| `<CALL routine args...>`, apply-by-name | peep.mud, mimlib/backquote.mud |

The type table is what CHKDCL's `GC-PRIMTYPE` reads, and it is why a DECL
naming a structured TYPE compiles at all: `<LENGTH .L>` becomes `LENL`,
`LENUV` or `LENUS` according to it.

One stand-in is INFERRED rather than found. `DONT-FLUSH-ME` is a COMPDEC ENTRY
that no surviving source SETGs, yet the era's own `codgen.mima` contains
`<GVAL '^ZDONT-FLUSH-ME = TEMP32>`, so the environment that ran MIMC had a
value for it. It is the last clause of an `<OR>` deciding whether to flush a
node, so FALSE is the setting that compiles normally, and COMPDEC defaults its
sibling switch the same way (`<SETG DEATH <>>`, compdec.mud:316).
`compiler.py` says as much at the line that sets it.

## Measured against MIT's own output

`tools/mim_compare.py` compiles a module here and lines the opcodes up with
the `.mima` MIT's MIMC produced from the same source. For `hash.mud`:
**all eight of its functions match MIT's instruction sequence exactly** —
including HASH itself at 133 instructions, and HASH-ATOM in both its `<IFSYS>`
arms down to the same temp numbers.

Getting there needed these, every one a piece of MIT's environment rather
than a difference in the compiler:

| | |
| --- | --- |
| `rot32.mud` loaded | its `<DEFMAC ROT32!-...>` is what expands to the `<ROT>` / five-instruction pair |
| `IFSYS` and `HANDLER` assigned | PASS1 registers its own handlers only if they are (pass1.mud:1765, :700) |
| `STACK` supplied | MIMC writes `<STACK <VECTOR !.TO>>` while compiling |
| `<IUVECTOR n>` filled with FIX | mim.txt: "UVECTORs must be of UTYPE FIX" |
| the CALL-atom bridge | see `compiler.py::_bridge_call_atom` |
| MIM's 49 TYPEs registered | `<TYPE? .OBJ GVAL>` is otherwise "not a type" |
| `<TYPE subr>` answering MSUBR | PASS1 compiles a call by `<GETPROP <TYPE .APPLY> PAPPLY-TYPE>` |
| `GBIND`/`LBIND` assigned | an unassigned one truncates NOTANA's eleven registrations |
| the channel-type layer | NPRINT prints compile messages through its own `INTCHAN` |
| **CAREFUL off** | every surviving MIT plan begins `<SET CAREFUL!-COMPDEC!-PACKAGE <>>` |

`CAREFUL` was the last of them and the most quietly decisive: with MIMC's own
safety switch on, NOTGEN follows an `<NTHR atom 1>` with `<TYPE? .W <TYPE-CODE
FALSE> + COMPERR>` in case the ATOM has no GBIND (notgen.mud:680). MIT
compiled with it off, and says so in every plan file the archive kept.

## What does not load

`COMFIL`, the file driver, stops at

    <HANDLER "ERROR" ,NEW-ERROR>

MIM's HANDLER is the INT package's and takes a class-name STRING; 55's takes
an IHEADER (appendix 2). Compiling a FUNCTION does not need COMFIL — writing
a `.mima` FILE does, and that, with `CHANNEL-OPEN` beside it, is the next
thing to close.
