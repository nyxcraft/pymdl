# The pure-Python baseline — how far off is it?

The destination is a pure Python MDL; the PDP-10 emulator is backward
compatibility for era-authored artifacts, not the goal (`native.md`).  This
file records the MEASUREMENT of the distance, so it is a number rather than an
impression.

## The bar

    PYMDL_NO_PDP10=1 python -m pytest -q

Every door into the emulator (`execute_rsubr`, `execute_pcode`, `apply_fixups`,
`_machine_for`) raises `pdp10.NoEmulator`.  Off by default; nothing in an
ordinary run sets it.

**Result: 909 passed, 37 failed** (2026-08-21; was 906/37 on 2026-08-20).  MDL
evaluation, the package system, the library system, Zork and the native
compiler all work with no emulator present at all.

## What the 37 are

| count | file | is this a baseline gap? |
|---|---|---|
| 20 | test_pdp10 | **no** -- these test the emulator itself |
| 4 | test_era_binaries | **no** -- they assert era binaries RUN |
| 3 | test_its_call | **no** -- the ITS `.CALL` bridge, reached only from era code |
| 5 | test_rdb | **no, by nature** -- RDB debugs BINARY code over a mini-DDT; "examine STACKF+3" has no pure-Python meaning |
| 4 | test_mudbug | **no, by nature** -- GLUE/PDUMP/SUBRFY/PURITY operate on machine CODE (see "What that leaves") |
| 1 | test_library_system | **no** -- `test_compile_package` sets `PYMDL_ERA_COMPILER` itself and asserts era machine code RUNS (`<TYPE <1 ,MID>>` is `CODE`, `<MID 5>` executes it) |

**All 37 are tests OF the compatibility layer** -- 20 + 5 + 4 + 4 + 3 + 1, the
whole list.  It was 27 of 37 when this was first measured; the rest moved as
FILE-COMPILE became native by default and the last row turned out to be an
era-path test rather than a baseline gap.  Counting any of them as a baseline
gap would be like calling a test of the emulator a failure of the interpreter.

## The real remaining work

**Every binary we ship, and what it would take to stop needing it.**  68 distinct
object files; the archive was searched for sources across all 63 tapes
(`~/mdl-1971-1987`, `~/muddle`, `~/mdl/src/mdl55`):

| | count | route to pure Python |
|---|---|---|
| pure MDL source exists | **57** | LOAD THE SOURCE -- the interpreter runs it, no emulator |
| only PDP-10 assembly source | **6** | a **pymac** (hasher, jobass, loc, nbyter, rand, rotate) |
| no source anywhere | **5** | a **pymac** written from the binary (gdrive, ncacs, ninf, rglocs, snmset) |

Two of the eleven already have native SUBRs (HASHER, PUREQ), so the pymac work
is smaller than eleven.

Where the sources live: 41 on tape 7005458, 11 on 100332, 7 on 9000697, and one
each on 9005183, 9005143, 7005401, 5609.  The five with none are four compiler
modules (gdrive, ncacs, ninf, snmset -- all `ncompi/`) and one interpreter
module (rglocs, `muddle/`).

## What this says

The baseline is much closer than the tree's shape suggests.  The emulator is
not woven through the interpreter -- it is a peripheral module reached by one
operation, which the round-48 census already found by a different route (98 of
811 tests, all era-artifact or machine).  Removing it costs 37 tests, 27 of
which exist to test it.

## Tree layout: mirror the ITS SNAMEs

Direction (user, 2026-08-20): "keep it as similar to pdp-10 its organization as
we can".  On ITS a file is `SNAME; FN1 FN2`, so `src/pymdl/mdl/` is the disk and
each subdirectory is an SNAME.

That resolves the confusion this started from.  The era ITS `LIBMUD;` holds the
library, the datfile AND their sources in **one** directory --

    libmud.dat  libmud.nlib  nl.2  nlib.17  nlibma.1  nlup.72  nlupcr.8
    npck.26  pcksbr.2  (+ the .fbin/.nbin objects)

-- and pymdl had split that one directory into `src/pymdl/libmud/` (sources) and
`src/pymdl/mdl/libmud/` (library + datfile).  Two directories of the same name
that were halves of one ITS directory: not two libraries, which is what it
looked like.  Now merged into `mdl/libmud/`.

| was | now | why |
|---|---|---|
| `src/pymdl/libmud/*` | `mdl/libmud/` | one ITS `LIBMUD;` |
| `mdl/npck.mud` | *(deleted)* | byte-identical to `libmud/npck.26`; `pkgsys` reads the era file |
| `mdl/nbin/{hasher,loc,pureq,rand,reput,rglocs,rotate}` | `mdl/muddle/` | their era sname is `MUDDLE;` |
| `mdl/nbin/{byter,nbyter,subrad}` | `mdl/clr/` | their era sname is `CLR;` |
| `libmud.dat.281` | `mdl/commud/` | it is 100332/commud's COMMUD **user** library, not a system one -- the name misled |

`_candidate_paths` now resolves an sname to the directory of that name, with the
era sibling directories tried after (a file's era home is not always the sname
the caller asks under: `BTB;LOC NBIN` lives in `MUDDLE;` on 9006255).

Still not ITS-shaped, and deliberately: `mdl/mdllib/` is a BUILD OUTPUT (`MDLLIB`
is the Tops-20 directory name for the same library, so on ITS it would not
exist at all), and `mdl/compiler/<tape>/<sname>/` keeps its tape number because
it vendors several tapes of the same snames side by side.

## Our packages are the PERSONAL library, not a rival public one

ch4.1.1 gives the ITS search path as

    ("LIBMUD" "LIBMUD;LIBMUD" [] ["MBPROG"] ["MPROG" ">"])

and says what the first two elements mean: *"first search the user's PERSONAL
library (if it exists), then the 'public' library."*  The bare `"LIBMUD"` is a
library file on `<SNAME>`; `"LIBMUD;LIBMUD"` is the installed one.

So the era already provides for exactly what pymdl needs.  Its own packages --
the pymacs above all, which no era database can hold -- are a **personal
library**.  They do not need to masquerade as a second *system* library, which
is what serving them at `MDLLIB;` amounted to.

`_candidate_paths` now resolves a bare `LIBMUD` (no sname) to the administered
library, so the FIRST search-path element finds it, before the public database:

    "LIBMUD NLIB"        PP  ->  "MDLLIB;PPRINT MUD"        (ours, personal)
    "LIBMUD;LIBMUD NLIB" PP  ->  "DSK:MUDBUG;PPRINT FBIN"   (era, public)
    "LIBMUD NLIB"        TEMPLATE -> "MDLLIB;TEMPLT PYM"    (a pymac)

`MDLLIB;` still resolves, and correctly: it is the Tops-20 directory name for
the public library, which is right when `,MUDDLE` > 100.  What changed is that
pymdl's own packages are no longer *only* reachable through a fallback bolted
onto the public library's name.

## The pymac work turned out not to be needed

Direction was: anything we have only as PDP-10 assembly, try a pymac.  Measured
before writing any, and the measurement says do not.

`PYMDL_BINARY_LOG=<path>` records every era object file a run actually opens.
A full suite run loads **92 distinct binaries** -- and of the eleven pymac
candidates, exactly **one** appears:

| candidate | loads in a full run |
|---|---|
| hasher | 1 -- and HASHER already has a native SUBR |
| jobass, loc, nbyter, rand, rotate | 0 |
| gdrive, ncacs, ninf, rglocs, snmset | 0 |

They are not unreferenced, though, which is the interesting part: GLUE, PDUMP,
PURITY, CLEAN and SUBRFY all FLOAD them (`CLR;BYTER NBIN`, `MUDDLE;RAND NBIN`,
...).  The reason nothing reaches them is that those tools are loaded from
their MDL SOURCE, and source needs no helper binaries.

Confirmed directly, with the emulator switched off:

    GLUE     from SOURCE, emulator OFF: 98/98 forms
    PURITY   from SOURCE, emulator OFF: 18/18
    CLEAN    from SOURCE, emulator OFF: 32/32
    PDUMP    from SOURCE, emulator OFF: 32/32

So the route to a pure-Python baseline for these is **prefer the source**, not
write a pymac.  `L-SECOND-NAMES` is `["FBIN" "GBIN" "NBIN" ">"]` -- the era
prefers COMPILED, which is right for the era and backwards for us.  It is a
documented, settable VECTOR, so preferring source is tailoring the mechanism the
manual already provides, not bending it.

**Implemented** as `PYMDL_PREFER_SOURCE=1` (implied by `PYMDL_NO_PDP10`):
`pkgsys._prefer_source` reorders the VALUE after npck sets it, leaving the era
file untouched.  Demonstrated on a directory holding both forms of one PACKAGE:

    default                 ->  "from-fbin"
    PYMDL_PREFER_SOURCE=1   ->  "from-source"

**And it moves the baseline by nothing: 37 failed / 906 passed either way.**
Worth stating rather than quietly shipping a switch that sounds useful.  The
reason is a real limit, not a bug: `L-SECOND-NAMES` governs DIRECTORY search,
and a library INDEX records the exact file it was told about ("DSK:MUDBUG;PPRINT
FBIN") -- no second-name ordering redirects that.  The emulator-off failures all
come through library lookups.

Moving those needs a different lever: either the library index would have to
prefer a source sibling of the file it points at, or `execute_rsubr` would have
to fall back to loading the package's source.  Neither is done.

### What that leaves

The residual `test_mudbug` failures under `PYMDL_NO_PDP10` are NOT missing
pymacs.  GLUE, PDUMP, PURITY and SUBRFY are tools whose SUBJECT MATTER is
machine code -- gluing RSUBRs, purifying code vectors, turning a SUBR into
machine instructions.  Their own code interprets fine; what they operate ON is
PDP-10 words.  They belong with DDT/RDB in `native.md`'s "not native, by
nature" line, and a pymac for `rand.nbin` would not have moved any of them.

## The library-index redirect: tried, backfired, reverted

The lever the previous section named -- "the library index would have to prefer
a source sibling of the file it points at" -- was implemented and **made the
baseline worse: 37 failures became 39**.  Reverted.

The flaw is structural, not a detail.  `_candidate_paths` resolves EVERY OPEN,
not just a package load, so redirecting any request for an `.fbin`/`.nbin` to a
source sibling also redirected data files -- TEMHAK's file-template round trip
started failing with FileNotFound.  A package's object file and an era data file
are the same shape to that function; only the CALLER knows which is which.

A correct version would hook the package loader alone, where "this is a PACKAGE
being loaded, and its source would do" is actually known.  That is a narrower
change than it sounds, and it is not done.

The same run exposed an env-fragile test of mine: the "off" arm of
`test_prefer_source_reorders_l_second_names` cleared `PYMDL_PREFER_SOURCE` but
not `PYMDL_NO_PDP10`, which implies it -- so the test passed or failed depending
on how the suite was invoked.  It now clears both.

## PDP-10 material is out of the package

Direction (user, 2026-08-21): *"we want the ability to run pdp10, just not have
parts of the system require it."*  That is the distinction this move makes
concrete -- the emulator stays and era code still runs; what leaves is the era
MATERIAL, so nothing in `src/pymdl` depends on any of it being present.

| moved | to | size |
|---|---|---|
| `mdl/compiler/` | *removed from the tree* | 16M of era machine code |
| `mdl/muddle/`, `mdl/clr/` | *removed from the tree* | the era helper NBINs |

*(These went to `tests/data/pdp10/` first, then to a vendored `era/` -- both
wrong.  See "No era material in the tree" below: the answer is that they are not
in the tree at all.)*

`src/pymdl/mdl` went from 18M to **2.0M**, and the package now contains **zero**
`.fbin`/`.nbin`/`.xbin`/`.file` -- no PDP-10 machine code at all.

What stays, and why it is not a contradiction:

- **`pdp10.py` and `ddt.py`** -- the emulator itself.  It is Python, and keeping
  it is the whole point: era binaries remain runnable.
- **`mdl/libmud/libmud.nlib`** and **`mdl/mdllib/libmud.nlib`** -- library
  INDEXES, not machine code.  A library is "a file which contains pointers"
  (ch4); reading one needs no emulator, which the PYMDL_NO_PDP10 run confirms.
  The second is our own personal library and could not live anywhere else.

The engine no longer hardcodes a home for era binaries.  `_candidate_paths`
serves `CLR;` / `MUDDLE;` / `BTB;` only when **`PYMDL_PDP10_DATA`** points at a
tree of ITS SNAME directories; `tests/conftest.py` sets it.  So the material is
supplied by whoever wants it rather than assumed by the engine -- which is the
difference between *being able to* run PDP-10 code and *requiring* it.

## FILE-COMPILE is native now, and the package reaches into nothing

Moving the era material to `tests/data/pdp10/` left a real regression: a
*package* module, `pymac/compile.py`, was loading it from there -- and had
always imported `era_compiler` out of `tools/` by guessing the repo layout.  A
package must not depend on the development tree it happens to sit in.

**The default compiler is now `pycomp`.**  `<FILE-COMPILE "prog.mud">` writes
`prog.py`, a Python OBJECT FILE that is the peer of an era NBIN:

- the generated Python as text;
- the constant table and #DECL patterns as **MDL text**, re-read on load,
  because an MDL object is not a Python literal (they round-trip through
  `unparse`/read -- checked before the format was chosen);
- `install(interp)`, which rebuilds each ch19 RSUBR via
  `pycomp.rsubr_from_source`.

It stands alone, which is the whole point of an object file.  In a session that
has never seen the MDL source:

    <TYPE ,MID>  ->  RSUBR
    <MID 5>      ->  11
    <LEAF 41>    ->  42

ch5.1.1's flow is unchanged whichever compiler runs: leaves-first ordering, a
RECORD file, failures left out of the output, STATUS reporting.  Compilation
happens in a SCRATCH interpreter, for the reason the era used a separate PCOMP
job -- compiling must not disturb the session that asked.

**The era compiler is still there and still authentic**, now opt-in:
`PYMDL_ERA_COMPILER` names a directory holding `era_compiler.py`, and with it
COMPILE drives the ncompi binaries and GROUP-DUMPs a real NBIN exactly as
before.  Both compiler gates use it, and `test_compile_package` still asserts
the whole era path -- NBIN on disk with binary portions, `CODE` in the code
slot, era machine code executed.

`test_the_package_does_not_reach_into_tools_or_tests` now fails the build if any
module under `src/pymdl` mentions `tools`, `tests` or `tests/data` again.

### Still to do here

The era compiler runs from its `.fbin` binaries.  57 of the 68 vendored objects
have MDL SOURCE in the archive, so an interpreted era compiler is possible in
principle -- the four `ncompi` modules with no source anywhere (gdrive, ncacs,
ninf, snmset) are what stands in the way, and whether they are reachable at all
is unmeasured.

## Basing it on PCOMP: what the era compiler actually needs

Direction (user): *"you should probably be basing things on pcomp"* -- and the
compiler's own load file is the authority on what the compiler IS.
`~/muddle/<mdl.comp>/pcomp.load.13` (175 lines) FLOADs **eight** binaries:

| binary | MDL source? | where |
|---|---|---|
| ASSEM.FBIN | yes | `muddle/<mdl.int>/assem.all.7` |
| ATOSQ.NBIN | yes | `muddle/<mdl.comp>/atosq.mud.1` |
| CONNECT-DIR.NBIN | yes | `100332/compil/connect-dir.mud.2` |
| POPWR2.FBIN | yes | **inside `cargen.mud`**, 7 lines |
| COMPDE.FBIN | yes | `muddle/<mdl.comp>/compde.mud.32` |
| PRIMHK.NBIN | yes | `7005401/compil/primhk.1` |
| WOFCH.FBIN | **no** | a PCODE providing `WOFCH`, CHARACTER -> WORD |
| BIGANA.FBIN | **no** | appears only in load files |

**Six of eight have source, and the two that do not are both already solved.**

- `WOFCH` provides `WOFCH` alone -- CHARACTER -> WORD; pymdl reaches it in
  MDL through ASCII (see the closing section; the SNAME-SETTER claim was wrong).
- `BIGANA` (and `COMPDE.FBIN`) are glued bundles of the analysis modules that
  the very next line of pcomp.load USEs by name -- `<USE "PASS1" "CODGEN"
  "SYMANA" ...>`.  The evidence they are redundant is direct:
  `tools/era_compiler.py` loads neither and still passes **14/14** on both bars.

A method note that cost a wrong answer first: `POPWR2` was filed as "no source
anywhere" because the search was by FILENAME, and its definition lives INSIDE
`cargen.mud`.  Searching for `<DEFINE POPWR2` found it at once.  Verified
interpreted -- `<POPWR2 1024>` is 10, `<POPWR2 7>` is `#FALSE ()` -- so it is
seven lines of pure MDL, not assembly.

The same correction applies to the four `ncompi` modules earlier called
source-less (gdrive, ncacs, ninf, snmset): they appear in **neither** PCOMP's
manifest nor `era_compiler.py`'s BUILD/BINARIES, so the compiler never loads
them and there is nothing there to convert.

**So: nothing in the era compiler is un-convertible.**  The path to an
interpreted PCOMP is to load ASSEM, ATOSQ, CONNECT-DIR, POPWR2, COMPDE and
PRIMHK from their sources, and to satisfy `SNAME-SETTER` natively.  Not built
yet; the obstacle was never missing source.

## PCOMP from source: five of eight binaries gone, still 14/14

`EC_SOURCE=1` (or a comma list of leaf names) makes `tools/era_compiler.py`
stage the MDL SOURCE of a helper under the name its FLOAD asks for, instead of
the binary.  The loader decides binary-vs-text by CONTENT, so a source file
named `ASSEM.FBIN` loads as source -- `.nbin` now sniffs too, which changes
nothing for a real NBIN (they always start with a word marker) and is what lets
a source file stand in.

Measured one at a time, then together:

| helper | from source | bar |
|---|---|---|
| POPWR2.FBIN | its 7 lines inside `cargen.mud` | **14/14** |
| PRIMHK.NBIN | `7005401/compil/primhk.1` | **14/14** |
| CONNECT-DIR.NBIN | `100332/compil/connect-dir.mud.2` | **14/14** |
| ASSEM.FBIN | `muddle/<mdl.int>/assem.all.7` | **14/14** |
| ATOSQ.NBIN | *native stand-in* (below) | **14/14** |
| all five together | | **14/14** |

**ATOSQ needed no pymac.**  Its surviving source is PDP-10 ASSEMBLY
(`<TITLE ATOSQ>`, `<PUSHJ P* IATOSQ>`), so interpreting it is impossible -- but
"atom to squoze" is `<SPNAME>` then `<SQUOZE>`, and both are pymdl builtins
already.  So the stand-in is four lines of ordinary MDL over native
primitives, and it produces real squoze words (`<ATOSQ FOO>` -> 1704000000).

### What is left, and what it cost to learn

- **WOFCH.FBIN** -- supplies `WOFCH` alone, CHARACTER -> WORD (the
  `SNAME-SETTER` attribution here was wrong; see the closing section).  DONE:
  it is MDL now, `<CHTYPE <ASCII .C> WORD>`.
- **MUDREF.NBIN, NT.NBIN** -- tried and REVERTED.  Both have "source", and both
  sources are ASSEMBLER (`mudref.mud.1` is `<TITLE MUDREFIN>`); substituting
  them fails with STORAGE-TYPES-DIFFER.  **Having source is not the same as
  having MDL**, which is the correction to the survey that started this: the
  57-of-68 count was of files that are not binaries, not of files that are MDL.
- **ops.vec / ops.ovec** -- data vectors, not code.
- **PUREQ.NBIN** -- already a native SUBR.
- **COMPDE.FBIN / BIGANA.FBIN** -- in pcomp.load but never staged by
  era_compiler, which passes 14/14 without them.

## Status: the compiler is MDL+Python except for three assembly modules

The goal is not an emulator-free COMPILE -- its output is PDP-10 machine code
by design, and that is right.  The goal is that **the compiler itself** be MDL
and Python.  Measured by content on the staged compiler (`EC_SOURCE=all`):

**123 of 128 staged files are text.**  The era binaries remaining are:

| binary | why it stays |
|---|---|
| `mudref.nbin` (staged twice) | source is ASSEMBLY (`<TITLE MUDREFIN>`) |
| `sbrnam.nbin` | source is ASSEMBLY (`<TITLE HACK-NAME>`) |
| `nt.nbin` | source is ASSEMBLY |
| ~~`pureq.nbin`~~ | **dropped** -- pymdl has PUREQ as a builtin, so staging it was pointless; 14/14 without it |

`wofch.fbin` is NOT among them: despite the name it is MDL text wrapping a
`<PCODE "WOFCH">` reference, not machine code.

So **three assembly-only modules** stand between the compiler and being wholly
MDL+Python, and they are precisely the pymac case: `HACK-NAME` (sbrnam),
`MUDREFIN` (mudref) and the opcode table (nt).  Each is a short PDP-10 routine
whose behaviour can be read off its assembly and written in Python, the way
ATOSQ was written in MDL over native SQUOZE.

Everything else is done: the 50 compiler modules stage from MDL source, five
helpers were converted (four to their own source, ATOSQ to MDL over native
primitives), and the bar is 14/14 in all three modes -- linked, `EC_RAW=1`, and
`EC_SOURCE=all`.

## Three more retired: nt, mudref, and HACK-NAME

Each of the three "assembly-only" modules turned out not to need a Python
rewrite after all -- the assembly was worth reading, but for what it revealed
rather than for what it had to become.

**nt.nbin** -- `era_compiler.py`'s own comment said it: the binary must merely
be PRESENT, because BOPHAC FLOADs it first and a failure aborts the file, "even
though pymdl's own IOPCS is then installed over its compiled OPCS."  So its only
real contribution is the `<NEWTYPE OPCODE!-OP WORD>` its source opens with,
which BOPHAC PRINTTYPEs on the next line.  One line of MDL.  **14/14.**

**mudref.nbin** -- the same shape: a NEWTYPE plus a reader (`<TITLE MUDREFIN>`).
pymdl supplies the printing side natively (MUDREF-PRINTER), and the reader is
only reached by input containing MUDREF syntax, which compiling a FUNCTION does
not.  One line of MDL.  **14/14.**

**sbrnam.nbin** -- fourteen lines of PDP-10 that fetch the word before a SUBR's
entry point, where MDL keeps its name: `HACK-NAME` is "given a SUBR, return its
name ATOM".  There is no MDL-level way to ask, which is why it was assembly --
but in pymdl the name is an attribute.  Added as a builtin, joining SQUOZE,
SQUOTA, PUREQ, IOPCS and MUDREF-PRINTER as an era compiled-code primitive
served natively.  `<HACK-NAME ,LENGTH>` is LENGTH.

**pureq.nbin** is no longer staged at all (`_NATIVE_HELPERS`), since PUREQ was
already a builtin.

## What the staged compiler still contains -- measured, not assumed

    BINARY-CONTENT 5 of 129 files
      compil/ops.ovec        data: the opcode tables
      compil/ops.vec         data
      mudsav/fixup.file      data: the ch19.9 fixup database (symlinked)
      mudsav/sav.file        data: the pure-mapping database
      compil/sbrnam.nbin     ** unexplained **

Four of the five are DATA, not code -- opcode tables and the SAV/FIXUP
databases the compiler reads.

The fifth is an open loose end and is recorded as one: `sbrnam.nbin` is still
staged by the bar even though `stage_fbins` skips it under EC_SOURCE, which a
direct call to `stage`/`stage_fbins` confirms.  So the bar reaches it by a route
I have not found, and the honest statement is that the native HACK-NAME is in
place and tested while its binary is still being copied in -- not that the
binary is gone.

A measurement correction worth keeping: the first version of this count tested
only each file's FIRST byte, which a wrapped FBIN passes (it opens with
`<PACKAGE ...` and carries binary in its body).  Counting any word-marker byte
anywhere is what produced the table above.

## ops.vec / ops.ovec: what they are, and that they are load-bearing

**What.** Pure DATA -- the compiler's opcode tables.  BOPHAC's BEGIN-HACK:

    <SETG OPLEN 836>
    (CH1 <OPEN "READB" "PS:<COMPIL>OPS.VEC">)
    <READB <SETG OPT  <IUVECTOR ,OPLEN>> .CH1>
    <READB <SETG OOPT <IUVECTOR ,OPLEN>> .CH2>

Two **836-word uniform vectors** of PDP-10 words, read with `<READB>` (a binary
read, not a FLOAD) into the globals `OPT` and `OOPT`.  836 words x 5 bytes is
4180, and the files are 4190.  They are never executed -- a lookup table, not
code.  The two differ (distinct checksums).

**Where.** `era/compiler/7005401/btb/ops.vec` and `ops.ovec`,
vendored verbatim from `~/mdl-1971-1987/mdl/7005401/btb/` -- tape 7005401,
sname `BTB;` -- and staged by era_compiler to `compil/ops.vec` / `compil/ops.ovec`, where
BEGIN-HACK's `OPEN "READB"` finds them -- so the repo keeps them at the sname
they lived on (`BTB;`) and stages them to the sname the compiler opens
(`COMPIL;`), which is what the era did.  (Tape 9006260
also has an `ops.bvec`, which we do not use.)

**And they are load-bearing, contrary to a tempting inference.**  It looks as
though the CONTENTS cannot matter: pymdl's native IOPCS computes an opcode word
from the mnemonic itself instead of consulting the tables, and no `.mud` module
mentions `,OPT` or `,OOPT`.  Tested rather than assumed -- staging 836 ZERO
words in their place takes the bar from **14 to 0**.  Something reads them (the
assembler path is the obvious suspect).  Reverted, and the wrong inference is
recorded here so it is not made again.

So the compiler's remaining era binaries are three, and all three are DATA:
these two opcode tables, plus `mudsav/sav.file` and `mudsav/fixup.file` (the
pure-mapping and fixup databases).  `compil/sbrnam.nbin` remains the one open
loose end -- native HACK-NAME is in place, its binary is still being staged by a
route not yet found.

## No era material in the tree at all

Direction (user, 2026-08-21): *"we don't really want era in the project tree,
stop trying to keep things vendored neatly.  We are creating a python version of
MDL.  It should all live under src ... anything we pull from era should be mdl we
put in src somewhere or binaries we converted to pymac."*

That retires two rounds of my own tidying.  Vendoring era material into the
repo -- first `mdl/compiler/`, then `tests/data/pdp10/`, then `era/` -- was
solving the wrong problem: the question is not WHERE a copy of a tape should
sit, it is that a copy of a tape should not be here.

So:

- **`era/` is deleted** (16M), and `tools/vendor_compiler.py` with it -- that
  tool existed only to make the copy.  (The tool actually outlived this note
  by a fortnight: it was still in the tree, still pointing at the deleted
  `era/compiler`, until the tools sweep of 2026-08-22 caught up with what this
  line already claimed.)
- `tools/era_compiler.py` reads the archive where it actually lives
  (`~/mdl-1971-1987/mdl`, `~/muddle/<mdl.comp>`), overridable with
  `PYMDL_ERA_CORPUS` / `PYMDL_ERA_MUDDLE`.  The compiler gate therefore needs
  the archive present, which is a fair requirement for a gate that exercises
  era binaries.
- `tests/conftest.py` points `PYMDL_PDP10_DATA` at the archive when one is
  present and leaves it unset otherwise; the tests that need era artifacts
  already skip.

**The standing rule for anything taken from the era:** it enters the tree as
**MDL source under `src/`**, or as a **pymac** -- a binary converted to Python.
Nothing else.  That is what makes the EC_SOURCE work above the right shape:
POPWR2 came in as MDL, ATOSQ as MDL over native primitives, HACK-NAME as a
builtin, and `nt`/`mudref` as the one NEWTYPE line each actually contributed.

## The compiler's MDL is in src/, and the opcode tables are Python

Applying the rule to the compiler itself.

**1. The compiler's MDL now lives in the tree.**
`tools/import_compiler_source.py` resolved all fifty modules plus the converted
helpers and wrote them to `src/pymdl/mdl/compil/` -- the ITS sname the compiler's
MDL lived on (`PS:<COMPIL>`) -- 57 files, 872 KB, with `MANIFEST.tsv` recording
each file's provenance and sha1.  Provenance is load-bearing for this corpus:
MAPGEN **UCR069** versus mapgen.mud.71 decides whether a value-returning MAPF
can compile at all, so "which revision" is part of the artifact.

A module the staging used to RECONSTRUCT is stored composed.  spcgen survives as
two damaged halves; the file in `src/` is the header/body/trailer text the
compiler actually reads, so the tree holds what loads rather than a recipe.

`era_compiler._source_for` now prefers the in-tree copy and falls back to the
archive only for anything not imported.  **14/14 building from src/.**

**2. The opcode tables are Python.**
`ops.vec` / `ops.ovec` were the last era BINARIES the compiler needed.
`src/pymdl/pymac/opstables.py` holds their words -- 838 each, (squoze-name,
opcode-word) pairs, 418 entries per table -- and renders them back into the
itstar form `BEGIN-HACK` `<READB>`s.  The WORDS round-trip exactly; the bytes do
not, because `its36.encode` writes canonical framing, and it is the words that
are read.  **14/14 with the tables generated.**

The staged files are still binary, necessarily -- BEGIN-HACK opens them "READB".
The difference is that they are now BUILT from `src/` into the staging
directory, which is the sanctioned shape: source in the tree, artifacts built
out of it.

**3. The top-level `zork/` directory is gone.**  Its two files were MDL
(`78melee.mud`, `77patch.mud`, used by the 1977-12-15 hybrid loader), so they
moved to `src/zork/zork-1977-12-15/src/` with the rest of that version's
sources, and `load.py`'s repo-root VENDOR path became `V_ROOT`.

## The last dependency is PCODE, and sbrnam was never one

**sbrnam.nbin is the compiler's own OUTPUT.**  It was reported for two rounds as
"an open loose end -- staged by a route I have not found".  There is no such
route: `--stage-only` produces `sbrnam.mud` and `sbrnam` and no `.nbin` at all.
SBRNAM is in BUILD, so the compiler COMPILES it and dumps `compil/sbrnam.nbin`
as a product.  Nothing copies it in; the measurement that found it was looking
at a staged root AFTER a run.  A binary appearing in a build directory is not
evidence of a vendored input, and that is the mistake to remember.

**What remains is the PCODE blocks.**  `EC_NO_MUDSAV=1` leaves out the
pure-mapping databases, and the answer is exact: everything loads (49/49
packages clean, all four of ALLACS / LVARTBL / ANALYZERS / GENERATORS built),
and every sample then fails `PURE-CODE-NOT-FOUND`.  So `mudsav/sav.file` and
`fixup.file` are needed for COMPILATION, not merely for PURIFY/GROUP-DUMP.

The compiler's whole PCODE appetite, counted over its staged input:

| block | refs | comes from |
|---|---|---|
| `1MACROS` | 17 | `macros.fbin` (the LIBRARY set) |
| `1DATIME` | 8 | `datime.fbin` |
| `WOFCH` | 2 | `wofch.fbin` -- CHARACTER -> WORD, no source anywhere |
| `5TIMFC` | 2 | `timfcn.fbin` |
| `1ITIME` | 2 | `datime`/`timfcn` |

Four of the five come from LIBRARY packages -- MACROS, DATIME, TIMFCN -- which
are date/time and macro utilities, and pymdl already serves that kind of thing
natively (SORTX in the same LIBRARY set is a pymac).  `getord` has source
(`7005401/compil/getord.ucr020`); `wofch` does not, and is the one genuine
reimplementation: a CHARACTER-to-WORD primitive whose contract its own header
states, `#DECL ("VALUE" WORD CHARACTER)`.

So the goal is four library packages and one small primitive away, and the
shape of each is known rather than guessed.

## The LIBRARY substitution attempt: two reverts, no progress

Tried to retire the PCODE dependency by replacing the LIBRARY packages that
supply four of its five blocks.  Both attempts are reverted and the dependency
stands unchanged at five blocks.  Recorded because the FAILURE MODE is the
interesting part.

**MACROS from `macros.mud.2`.**  It is clean MDL -- `<DEFINITIONS "MACROS">`,
`<RENTRY DO CASE INC DEC CHOP IF IF-NOT PRIMTYPE?>`, no assembly -- and staging
it removed all 17 `1MACROS` references while the bar still read **14/14**.  That
looked like the round's win.  It was not: the package line had quietly gone
`48/49 clean` with `PACKAGE MACROS NOT-FOUND`.  The references disappeared
because the package **failed to load**, not because it loaded from source, and
the fourteen samples simply do not need MACROS.

**A falling PCODE count is not evidence of an elimination.**  That is the
lesson, and it is the same one as `sbrnam` (a binary in a build directory is not
a vendored input) and the first-byte binary count (a wrapped FBIN starts with
text).  Three times now the cheap proxy has agreed with the hoped-for answer
while the underlying claim was false; the `48/49` was in the output the whole
time and I read past it.

**DATIME and TIMFCN as MDL over native primitives.**  cdrive.mud states the
contract -- `#DECL ((D1 D2 T1 T2) <LIST FIX FIX FIX>` -- so `<DATE>` is
(year month day), `<RTIME>` is (hours minutes seconds), `DAYS` only ever gets
differenced, and all three fall out of `<DSKDATE>`.  The stand-ins produce
correct values in isolation (`<DATE>` -> `(2026 8 21)`, `<DAYS 2026 8 21>` ->
740229) and they DID remove `1DATIME` and `5TIMFC` -- and took the bar to 0,
breaking MACROS further still.  Replacing a package is not a matter of matching
the entries the compiler CALLS; the USE graph around it decides too.

So the dependency is still: `1MACROS` (17), `1DATIME` (6), `1ITIME` (2),
`5TIMFC` (2), `WOFCH` (2).  What this round did establish is that the LIBRARY
route needs the package system honoured, not just the entry names matched -- and
that the check for "did this work" has to be `49/49 clean` **and** 14/14, never
the reference count alone.

## VINTAGE decides it: MACROS and TIMFCN retired for real

The previous attempt failed for a reason the retry makes plain, and it is not
"is this file MDL".

`macros.mud.2` (tape 5609) is clean MDL and cannot load, because it opens
`<DEFINITIONS "MACROS">` -- and `DEFINITIONS` is an entry of the **later VAX
npck** (`~/muddle/mim/development/mim/vax/npck.mud` defines it), not of the
9006255 `npck.26` this build uses.  pymdl has no DEFINITIONS at all, and the
environment manual does not document one.  So the package system rejected a
package written for a different package system, and the only visible symptom was
one line of `48/49 clean` that I read past.

The same tape as the compiler carries its own revision:
`9006255/mprog/macros.ubkd02`, opening `<RPACKAGE "MACROS">`, which npck.26 does
provide.  Staged from that source: **49/49 clean and 14/14, with `1MACROS`
gone** -- 17 references, this time because the package LOADS.

`9006255/mprog/timfcn.umss43` is the same story: `<PACKAGE "TIMFCN">`, zero
assembly markers, 18.5 KB of MDL.  Staged: **49/49 clean and 14/14, `5TIMFC`
gone.**

So the rule for a LIBRARY substitution is **vintage before content**: match the
package system, then check the source is MDL.  And the success test is `49/49
clean` AND `14/14` -- the reference count alone was what made the first attempt
look like a win.

### What is left

| block | refs | why it stays |
|---|---|---|
| `1DATIME` | 8 | DATIME is **assembly on every tape** (`datime.udl006` and `datime.xdl004` both open `<TITLE DATE>`) -- a system-call wrapper for the clock |
| `1ITIME` | 2 | same package |
| `WOFCH` | 2 | no source anywhere; `#DECL ("VALUE" WORD CHARACTER)` |

Three blocks, and both remaining packages are pymac work rather than source
substitution: a clock wrapper whose two entries the compiler uses only to print
"Job done in: ...", and a CHARACTER-to-WORD primitive.

## Zero: no PCODE, no SAV, no FIXUP

`EC_SOURCE=all EC_NO_MUDSAV=1` now gives **14/14 with 49/49 packages clean**,
and there is no longer a single `<PCODE` reference anywhere in the staged
input.  The compiler builds and compiles with the pure-mapping databases absent
from the tree.

Four files did it, and all four live where ITS kept them --
`src/pymdl/mdl/mdllib`, the tree that mirrors the library directory -- because
that is the shape the project keeps: what we take from the era is MDL under
`src/`, or a pymac.

**`now.mud` needed nothing but a decode.**  `9006255/mprog/now.ujfh09` is pure
MDL; it looked source-less only because it is itstar-evacuated on the tape and
its first byte is `<`, so a content sniff calls it text and the reader chokes
on the packed bytes.  Decoded, it is verbatim usable.  Two other files in this
round had the same disguise, which makes it a general lesson: **decode before
concluding a file has no source.**

Called, it answers `"Friday, 21 Aug 19126 16:28 EST"` -- right in every field
but the year, and that is the era's own arithmetic showing: the string is
`"19"` followed by `<UNPARSE <1 .DAT>>`, and `<1 .DAT>` is the ITS word's 7-bit
year-minus-1900 field, so 1979 printed "1979" and 2026 prints "19126".  Kept,
because it is the era source; a corrected NOW would be a different file.

**`datime.mud` and `dow.mud` are stand-ins, but not guesses.**  Both are
assembly on the tapes, and the decoded originals hand over exactly the two
things the first DATIME attempt got wrong:

- the package's own shape.  `datime.udl006` opens `<RPACKAGE "DATIME">` and
  advertises all five entries, `<ENTRY DATE RTIME RTIME:SEC GETTIMEZONE
  FIX-DATE>`.  The earlier attempt wrote `<PACKAGE "DATIME">` exporting two
  names, which is the vintage error again in a new costume.
- each entry's DECL, transcribed from its `<TITLE>`: `DATE` and `RTIME` are
  `("VALUE" <LIST FIX FIX FIX> "OPTIONAL" <LIST FIX FIX FIX>)`, `RTIME:SEC` and
  `FIX-DATE` are FIX, `GETTIMEZONE` is a STRING.

`dow.mud` is a stand-in whose answer is nailed down by the era having written
it TWICE.  ITS's `dow.undr02` reads a 3-bit field out of the long-print-date
word -- which gives the width but not the origin.  Tenex's `dow.xdl001` gives
the origin, because it has to correct it: `<ODCNV>` returns TOPS-20's day of
week, 0 = Monday, and the code does `<ADDI B* 1>` then `<CAIN B* 7> <SETZ B*>`.
That is 0 = Sunday .. 6 = Saturday, which is ITIME's convention, so `DOW` is
`IDAY`.

**`itime.mud` is the era's file with its one assembly block written in MDL.**
`9006255/mprog2/itime.udl037` is MDL except for a single `<TITLE ITIME> ...
<END>` block supplying four names -- ITIME, QTIME, IZONE, IDAY.  LTIME, ZONE,
ZONELIST and BTIME are kept **verbatim**; only the block is replaced.

The representation is documented, which is why this one could be done exactly.
`9006255/mudman/itime.doc` (pdl 7/2/79): a daytime is a FIX whose left half is
a day number and whose right half is a fraction of a day in units of 1/262144,
"the standard ... described in the TOPS-20 Monitor Calls Manual, section
2.8.2".  262144 is 2^18, which also decodes the assembly's `<MUL A* [<(1)>]>`
-- a 1 in the LEFT half.

The day number is deliberately **not** corrected.  The assembly anchors 15020
(the MJD of 1 January 1900) and then counts whole four-year quads of 1461 days,
so it treats 1900 as a leap year and runs one day ahead of MJD from March 1900
on.  Reproducing that is not sentiment: the era's own LTIME -- kept verbatim
above it -- inverts this arithmetic, subtracting the same 15020 and dividing by
the same 1461, and IDAY's `<ADDI A* 2>` is calibrated to it.  Its comment says
"JAN 1, 1900 WAS A TUESDAY" and that is wrong (it was a Monday), but the 2 is
right, because the day count is one ahead.  The two errors cancel.

Checked against real calendars, over both leap-day boundaries and the one date
where the 1900 quirk is visible:

| date | IDAY | QTIME | LTIME |
|---|---|---|---|
| 1979-01-01 00:00:00 | Monday | 0 | `((79 1 1) (0 0 0) "EST")` |
| 1976-02-28 12:00:00 | Saturday | 43200 | `((76 2 28) (12 0 0) "EST")` |
| 1976-03-01 23:59:59 | Monday | 86399 | `((76 3 1) (23 59 59) "EST")` |
| 1980-12-31 06:30:15 | Wednesday | 23415 | `((80 12 31) (6 30 15) "EST")` |
| 2026-08-21 14:05:09 | Friday | 50709 | `((126 8 21) (14 5 9) "EST")` |
| 1900-03-01 00:00:01 | Thursday | 1 | `((0 3 1) (0 0 1) "EST")` |
| 2000-02-29 18:45:00 | Tuesday | 67500 | `((100 2 29) (18 45 0) "EST")` |

Every weekday matches the real calendar, and every row round-trips: the era's
LTIME reading back what the new ITIME wrote is a stronger check than either
half alone.

**And `wofch.mud`, correcting an earlier note.**  This record said twice that
WOFCH "supplies `SNAME-SETTER`, and pymdl implements `SNAME` natively".  It does
not.  The whole file is two lines -- a `<PCODE "WOFCH">` and one
`<SETG WOFCH %<RSUBR!- '[%<PCODE!- "WOFCH" 0> WOFCH #DECL ("VALUE" WORD
CHARACTER)]>>` -- so the only name it defines is WOFCH itself, and the reason it
had to be machine code is legible from the DECL: a CHARACTER cannot be CHTYPEd
to a WORD, CHARACTER being its own PRIMTYPE, so reaching a character's storage
word needs a SUBR.  In pymdl it is MDL, because ASCII crosses the gap and FIX
and WORD do share a PRIMTYPE: `<CHTYPE <ASCII .C> WORD>`.  The other name in
that PCODE block is POPWR2, at offset 39, whose source survives inside
cargen.mud and was imported separately.

### The source had to be REACHABLE, which it was not

Carrying the MDL is not the same as pymdl being able to load it.  With the
four files in the tree, a plain session still answered `<USE "DATIME">` from
the era library index -- `<TYPE ,DATE>` was `RSUBR-ENTRY` and `<DATE>` died
`GVAL of unassigned atom: F`, and so did NOW, DOW and even ITIME's LTIME,
which is era MDL verbatim.  `PYMDL_PREFER_SOURCE=1` did not change it.

The reason is in the search order, not in the files.  `,L-SEARCH-PATH` is
`("LIBMUD" [] "LIBMUD;LIBMUD" ["DSK" "MBPROG"] ["DSK" "MPROG" ">"])`: the
STRING element is consulted first, PACKAGE-FIND finds DATIME in the index, and
an index holds POINTERS (ch4) into a purified group pymdl does not have.  The
code already knew that answer was poor -- `_library_load_spec` DEFERS the
datfile stubs through `_datfile_pending`, "a LAST resort" -- but the search it
defers to never reached the shipped library, because `_autoload_1`'s final
directory list is `_package_dirs` (None here) plus the MUDBUG tree, and
`mdl/mdllib` is in neither.  The VECTOR directory elements of the path are
skipped outright in a plain session, `_file_root` being None.

Adding `_MDLLIB` beside `mudbug._MUDBUG` in that last-resort list closes it:
`<DATE>` -> `(2026 8 21)`, `<RTIME>` -> `(16 44 34)`, `<NOW>` -> the string,
`<DOW>` -> 5.  This is not a preference FOR source over the era: on ITS the
purified group was there and the index's pointers resolved.  With it missing,
the era would have found no package and gone on down the path -- which is now
what pymdl does.

### Source mode from pymdl's own door -- and a 45-byte lesson

`tools/era_compiler.py` was the only way to run the compiler in source mode.
pymdl's own era door (`PYMDL_ERA_COMPILER`, `pymac/compile.py`) always staged
RAW.  It now takes both: `PYMDL_ERA_SOURCE=1` (or `EC_SOURCE`) stages MDL, and
`PYMDL_NO_PDP10` implies it, since RAW cannot even load with the emulator
refused.  Through the door, in source mode, `<COMPILE DBL>` returns a genuine
`#RSUBR [#CODE ![23851171840 ...]] DBL!-ISYMANA #DECL (...)`.  Note what that
frees and what it does not: the COMPILER runs on nothing but MDL and Python,
while its OUTPUT is still PDP-10 words, so APPLYING the result goes through
`execute_rsubr` either way.  The native compiler is the path whose output is
Python.

Getting there cost three rounds of chasing a wrong suspect, and the answer is
worth writing down.  The door's session loaded, reported **49/49 packages
clean**, and then had no COMPILE: the atom on ROOT was unassigned and the
assigned one -- which lives on the CDRIVE oblist, where a bare `,COMPILE`
finds it -- did not exist at all.  The same `EC.load` on a root staged by the
gate worked.  Diffing the two staged roots turned up exactly two differences,
one of them the compiler's own output; the other was `ccmode`, **45 bytes, my
own mode marker, written into the staged root**.  Copying the known-good root
and adding only that file reproduces the failure exactly.

The staged root is an ITS file system that the compiler reads by bare name.
Anything dropped in it is INPUT.  The marker now lives beside the root
(`<root>.ccmode`), and a legacy in-root one is deleted on sight.

This is the same failure shape as the earlier `48/49` that was read past, and
as `sbrnam` and the first-byte binary count: a healthy-looking proxy -- "49/49
clean" -- sitting right next to a broken result.  The load was reporting on the
packages and had nothing to say about the driver.

One real bug fell out of it too.  `_session_atom` looked for the FUNCTION on
INITIAL and ROOT only, which is right for a RAW session; in source mode a
package oblist sits at the front of the path, so the session's own `<DEFINE>`
interns the name there and the compile failed "no such FUNCTION in the
compiler session" on a FUNCTION that was plainly there.  It now READS the name
in the session, resolving it exactly as the DEFINE did.

### The era library database is down to one dependency: the test that it is there

`src/pymdl/mdl/libmud/libmud.nlib` + `libmud.dat` are the MIT-DM installation's
own library -- 267 packages, ASYLUM through JADE -- and they were serving as
the environment's library, since `,L-SEARCH-PATH` starts with `"LIBMUD"` and
`LIBMUD;` resolves to that tree first.  Measured by moving the pair aside and
running the suite: **944 passed, 2 failed**, and one failure was real --
`test_phase3::test_load_defs_and_makstr` dying `PACKAGE LSRTNS NOT-FOUND`.

Every Zork version's defs opens `<USE "LSRTNS">`, and rooms.395 uses it to find
out who is playing:

	<DEFINE ITS-GET-NAME (UNAME "AUX" (NM <LSR-ENTRY .UNAME>) ...)
		<COND (.NM <SETG AFFILIATION <STRING <LSR-EXTRACT .NM ,$GRP>>> ...

LSR was MIT's personnel database.  21 revisions of LSRTNS survive in the
archive and **not one is this vintage**: every full-sized one is 170-180
assembly markers, and they are all the other generation of the schema, naming
their fields `$DNAME $HNAME $NNAME $WADDR ...` where Zork wants `$NAME` and
`$GRP`.  The generation Zork was written against survives in exactly one place
-- the data file itself, which records per package its ENTRYs, MANIFEST GVALs
and RSUBR DECLs (ch4.1.6).  So `mdllib/lsrtns.mud` is a stand-in whose every
field index and every entry DECL is transcribed from `libmud/libmud.dat`.  The
datfile earning its keep as DOCUMENTATION is the nicest thing about this round.

It answers truthfully: there is no LSR database here and never will be, so
`LSR-INIT` reports it cannot open one and every lookup reports it found nobody.
That is not degraded -- it is what the era returned for anyone not in the file,
which is why every one of these entries is DECLed `<OR FALSE ...>`.  Zork
handles it: `<LSR-ENTRY .UNAME>` comes back FALSE and ITS-GET-NAME's COND falls
through.

With that one file added, the same measurement reads **945 passed, 1 failed**,
and the single failure is `test_era_system_libmud_served_at_libmud` -- the test
that asserts the era pair is served.  Nothing else in the suite needs it.

**Two false alarms on the way, both the same trap.**  An intermediate run
showed `test_compile_package` failing `NON-APPLICABLE-TYPE`, first with the
pair aside and then WITH it present, which looked like the new file breaking
the era compiler.  It was neither: both configurations shared
`/tmp/pymdl-pcomp`, whose marker matched, so staging was skipped and the
session loaded a root staged under the other configuration.  With a fresh root
both pass.  Same lesson as `ccmode`: the staged root is state, and a
measurement that reuses it is measuring the wrong run.

Nothing in the compiler.  `EC_RAW=1` and the default linked mode still run the
era fbins and still read 14/14, so the authentic path is intact and tested --
which is the arrangement asked for: the ability to run PDP-10 code, with no
part of the system requiring it.
