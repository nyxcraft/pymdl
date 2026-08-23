# Probes

Three diagnostics.  Each needs something a test cannot have, and the README
that used to sit here listed a fourth that did not -- `dispatch.py` said in
its own docstring that its output is fed to `errsweep`, which makes it the
battery's sixth GENERATOR, not a survey.  It moved to `tests/era_battery/`.

| probe | what it needs | why it is not a test |
|---|---|---|
| `callscan.py` | the whole era archive | reads all 1619 corpus binaries for `.CALL` sites; only 100 are vendored, so a checkout cannot run it.  Feeds the list `tests/test_its_call.py` asserts. |
| `pycomp_bisect.py` | a broken playthrough | binary-searches for WHICH compiled FUNCTION broke the game.  A diagnostic: you reach for it once something already failed. |
| `pycomp_bisect_test.sh` | a failing pytest node | the same search over any test node under `PYMDL_PYCOMPILE_ALL`, counting a HANG as a failure.  This is how the library failures got names -- the symptom is normally far from the cause. |

    PYTHONPATH=src python3 tools/probes/callscan.py
    PYTHONPATH=src python3 tools/probes/pycomp_bisect.py
    tools/probes/pycomp_bisect_test.sh tests/test_nlib.py::test_lup_writes_a_real_library

`corpus-binary-sweep.tsv` is callscan's dataset: the status of every unique
binary in the archive, deduplicated by content from 1619 files to 749.
