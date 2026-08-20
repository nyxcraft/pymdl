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

**Result: 906 passed, 37 failed** (2026-08-20).  MDL evaluation, the package
system, the library system, Zork and the native compiler all work with no
emulator present at all.

## What the 37 are

| count | file | is this a baseline gap? |
|---|---|---|
| 20 | test_pdp10 | **no** -- these test the emulator itself |
| 4 | test_era_binaries | **no** -- they assert era binaries RUN |
| 3 | test_its_call | **no** -- the ITS `.CALL` bridge, reached only from era code |
| 5 | test_rdb | **no, by nature** -- RDB debugs BINARY code over a mini-DDT; "examine STACKF+3" has no pure-Python meaning |
| 4 | test_mudbug | **partly** -- GLUE/PDUMP/SUBRFY/PURITY operate on machine CODE |
| 1 | test_library_system | **yes** -- `test_compile_package` |

27 of the 37 are tests OF the compatibility layer.  Counting them as baseline
gaps would be like calling a test of the emulator a failure of the interpreter.

## The real remaining work

**Every binary we ship, and what it would take to stop needing it.**  68 distinct
object files; the archive was searched for sources across all 63 tapes
(`~/mdl-1971-1987`, `~/muddle`, `~/mdl55`):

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
