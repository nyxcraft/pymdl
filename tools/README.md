# Tools

Things you RUN, as opposed to things that run themselves.  Anything that
asserts belongs in `tests/`, and most of what used to live here has gone
there: the coverage and playthrough measurements are tests, the MDL 55 diff is
`tests/test_mdl55_oracle.py`, and the whole era battery is
`tests/era_battery/` -- moved because `tests/test_comprehensive_bars.py`
drives it, and a test reaching into tools/ for its instrument had the
dependency backwards.

There is no `probes/` subdirectory any more.  It was a useful category when it
held 154 files; with three left, the nesting said less than the word "tool".

| tool | what it does | what it needs |
|---|---|---|
| `era_compiler.py` | boots MIT's compiler and has it compile and RUN fourteen samples.  Four configurations, each failing differently.  `tests/test_era_compiler_gate.py` drives all four -- this is the `-m gate` tier | the vendored era data |
| `callscan.py` | reads every `.CALL` site in the corpus binaries statically, by frequency.  Feeds the list `tests/test_its_call.py` asserts | the whole era archive (1619 binaries; only 100 are vendored, so a checkout cannot run it) |
| `pycomp_bisect.py` | binary-searches for WHICH compiled FUNCTION broke the Zork playthrough | a broken playthrough |
| `pycomp_bisect_test.sh` | the same over any pytest node under `PYMDL_PYCOMPILE_ALL`, counting a HANG as a failure.  This is how a compiled-bar failure gets a name -- the symptom is normally far from the cause | a failing node |
| `vendor_era_data.py` | builds/verifies `tests/data/era` against the archive.  `--verify` is the honest half | the archive, for `--verify` |
| `mdl_manifest.py` | derives every vendored MDL file's provenance by content-matching against the archive | the archive |
| `build_mdllib.py` | the setup step: runs the authentic LUP over the vendored packages to build the shipped system library | nothing |
| `import_compiler_source.py` | imports a compiler module from the archive, recording where it came from | the archive |
| `clean_mdl_environment.py` | regenerates the scanned manual's markdown from its OCR layer | nothing |
| `_zorkpath.py` | binds `zork` for the tools that need the full version matrix.  In-repo slice first, `PYMDL_ZORK` overrides | nothing |
| `corpus-binary-sweep.tsv` | callscan's dataset: every unique corpus binary and its load status, 1619 files deduplicated to 749 | -- |

    PYTHONPATH=src python3 tools/<name>.py
