# Probes

What is left here needs something the test suite cannot have, or is a
diagnostic you reach for when something is already broken.  Everything else
moved:

* **measurements that could just be tests** became tests --
  `tests/test_pycomp_coverage.py`, `tests/test_pycomp_playthrough.py`,
  `tests/test_pycomp_mdllib.py`.  They run in 2-8 seconds each and assert the
  INVARIANT rather than the number: no FUNCTION may break the compiler, and
  compiled Zork must play a byte-identical game.
* **the oracle battery** moved to `tools/oracle/`, where the thing it talks to
  lives.  Those generate MDL forms, run them on MDL 55 under apsim, and diff;
  no CI can do that.
* **`pdp10census.py`** is a pytest plugin, so it moved to `tests/`.

| probe | what it needs | why it is not a test |
|---|---|---|
| `callscan.py` | the era archive | scans corpus BINARIES for `.CALL` names; feeds the list `tests/test_its_call.py` asserts |
| `dispatch.py` | nothing | a survey: applies a value of every TYPE to 0, 1 and 2 arguments, for reading |
| `pycomp_bisect.py` | a broken playthrough | binary-searches for WHICH compiled FUNCTION broke the game -- a diagnostic, not a check |

    PYTHONPATH=src python3 tools/probes/<name>.py
