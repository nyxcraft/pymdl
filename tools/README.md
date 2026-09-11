# Tools

Things you RUN, as opposed to things that run themselves.  Anything that
asserts belongs in `tests/`; the era battery and the coverage measurements
moved there long ago.  What is here is either a build step, a measuring
instrument the tests and the docs lean on, or a probe against the era
machines that has to be run by hand because it needs apsim or the archive.

    PYTHONPATH=src python3 tools/<name>.py

Reviewed 2026-09-10.  Superseded tools were removed (see the end); the four
apsim drivers became one (`era_session.py`).

## Build and vendoring

| tool | what it does | needs |
|---|---|---|
| `build_mdllib.py` | builds the shipped system library (`src/pymdl/mdl/mdllib`, gitignored) by running the AUTHENTIC LUP over the vendored package sources -- the ch4.1.10 workflow.  `tests/conftest.py` runs it when the library is missing | nothing |
| `mdl_manifest.py` | derives `src/pymdl/mdl/MANIFEST.tsv`, provenance for every vendored MDL file, by content-matching against the archive; `--check` for CI | the archive |
| `vendor_era_data.py` | builds or `--verify`s `tests/data/era`, the era artifacts the suite loads | the archive, for `--verify` |
| `import_compiler_source.py` | the importer that brought the compiler's MDL into `src/pymdl/mdl/compil` (run once; kept as the record of how) | the archive |

## The era compiler (MIT's, running interpreted here)

| tool | what it does | needs |
|---|---|---|
| `era_compiler.py` | stages and loads the compiler from the vendored source and has it compile and RUN fourteen samples; four configurations (`EC_RAW`, `EC_SOURCE`, `EC_ITS`, default) that fail differently.  `tests/test_era_compiler_gate.py` drives them; `tests/test_compiler_without_emulator.py` runs the build with `PYMDL_NO_PDP10`.  Everything below imports it | the vendored era data |
| `era_selfhost.py` | can the compiler compile ITS OWN SOURCE -- and the library's, and the debugger's?  `TREE=compil|mdllib|mudbug|mprog|.` with `MODS`, `SECONDS`, `VERBOSE`.  Its docstring is the running log of the measurements | the archive for the trees' binaries |
| `era_oracle.py` (+ `era_oracle.tsv`) | 640 shapes compiled on MDL 55 itself and diffed word for word against ours: `collect NAME...` asks the era (apsim), `compare NAME...` measures us, `show NAME` disassembles both side by side.  The tsv is the era's answers | apsim for `collect` |
| `era_tape_diff.py`, `era_tape_code.py` | our compiler's words against MIT's own compiled words straight off the tape, per function, with GLUE accounted for | the archive |
| `era_source_ab.py` | swap one module's SOURCE for another archived revision and re-measure the tape diff -- the arm of the three-way (engine, source revision, generation) that can be manipulated | the archive |
| `era_source_audit.py`, `era_source_outliers.py` | is our compiler source the program MIT compiled, and where is it the odd one out among the archived revisions | the archive |
| `era_free_vars.py` | which variables the compiler's functions pass between each other undeclared -- the SPECIAL blind spot that bit bootstrapping three times | nothing |
| `era_refusals.py` | for every shape the native compiler still refuses, what the era compiler did with it | the vendored era data |
| `era_saves.py` | compile the ZV3/ZQ pair with EVERY archived compiler image (pcomp, ecomp, npcomp): a failure in all three is the engine's, in one is that revision's | apsim, the archive |
| `pycomp_selfhost.py`, `pycomp_bootstrap.py` | the same self-host question asked of OUR compiler over the same corpus, and then: does the compiler compiled by it still compile? | the vendored era data |

## Asking the era machines

| tool | what it does | needs |
|---|---|---|
| `era_session.py` | THE apsim driver: boot MDL 55, optionally RESTORE a `.55save`, type forms with ESC and read each answer.  A library (`EraSession`) for the tools above and a CLI for a quick question: `era_session.py --save ECOMP '<GASSIGNED? DSKDATE>'` | apsim, a writable ITS root (`PYMDL_ERA_ROOT`) |
| `mdl55_errors.py`, `mdl55_errhandler.py` | pymdl's error names and its ERROR handler against MDL 55, form by form and in one stateful session | apsim |
| `mdl105_difftest.py` | pymdl's Tenex/v105 personality against MDL 105 itself | a TOPS-20 with MDL 105 |
| `apsim_difftest.py`, `kl10_difftest.py` | pymdl's PDP-10 instruction semantics against apsim's, one instruction at a time, and its floating point against a pdp10-kl build | apsim; a pdp10-kl build |
| `callscan.py` (+ `corpus-binary-sweep.tsv`) | every ITS `.CALL` the corpus binaries make, read statically, by frequency -- what `tests/test_its_call.py` asserts is bridged.  The tsv is the 1619-binary sweep deduplicated to 749 | the whole archive |
| `era_root_subrs.tsv` | which of pymdl's 351 ROOT SUBRs the MDL 55 compiler image has UNASSIGNED (73), measured 2026-09-09; `era_selfhost` withholds accordingly | -- |

## The book (`docs/pymdl/`)

| tool | what it does | needs |
|---|---|---|
| `book_gen.py` | generates the book's Appendices A, B, C -- the SUBR catalogue (with the manual's Appendix 2 entries reproduced beside pymdl's), the TYPEs with their era codes, the error names -- from the registry of a fresh interpreter; `--check` for CI | nothing |
| `book_harvest.py` | gathers every measured discovery in the tree (the "MDL 55, measured" comments, test and tool docstrings, `compil/CHANGES.md`, commit messages) into `docs/pymdl/harvest.md`, keyword-tagged with the chapter it belongs to; a working file for the writing | nothing |

## Performance and refactoring aids

| tool | what it does | needs |
|---|---|---|
| `bench_mdl.py` | interpreter workloads with medians and `--profile`; for RELATIVE before/after work | nothing |
| `emubench.py` | microseconds per emulated PDP-10 instruction, callback-free, so the emulator is timed and nothing else | nothing |
| `scaling_probe.py` | time each probe at N and 4N: a ratio over the threshold is a LEAD for hidden O(n^2) (some walks are quadratic on the era too) | nothing |
| `split_closure.py` | plan a module split: what moves, what it needs back, what still needs it | nothing |

## Removed 2026-09-10, and where their work lives

- `era_build.py`, `era_source.py` -- built MIT's compiler on the era from its
  fbins, and ran OUR compiler source on the era machine.  Both experiments
  concluded (their findings are in `era_selfhost.py`'s docstring and the
  commit history); their apsim driver is `era_session.py`.  Last at 029aba2.
- `era_sweep.py` -- how much of MDLLIB the compiler compiles; superseded by
  `era_selfhost.py TREE=mdllib`, which measures every tree the same way.
- `mdlsave_probe.py`, `mdlsave_load.py`, `ansi_decode.py` -- the probes that
  worked out the MDL SAVE-file format.  That knowledge is `src/pymdl/mdlsave.py`
  now, with `tests/test_mdlsave.py`; the probes were about Zork's madadv.save,
  which is `~/zork-mdl`'s concern.
