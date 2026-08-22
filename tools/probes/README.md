# Measurement probes

Each of these produced a number that is cited somewhere -- in a test's comment,
in `docs/mdl-environment/`, or in a report -- and each can be re-run to check
that the number still holds.  That is the bar for living here: a probe earns
its place by being the thing a claim can be re-derived from.

    PYTHONPATH=src python3 tools/probes/<name>.py

| probe | what it measures | cited by |
|---|---|---|
| `callscan.py` | the ITS `.CALL` surface the corpus uses | `tests/test_its_call.py` |
| `errsweep.py` | era vs pymdl error atoms, SUBR by SUBR | `tests/test_validation.py` |
| `surplus.py`, `surplus_all.py` | what an extra argument does, per SUBR | `tests/test_validation.py` |
| `errbuild.py`, `errforms.py`, `errtable.py` | the argument-error tables | reports, rounds 13-20 |
| `intforms.py`, `valforms.py` | the interaction and value batteries | reports, rounds 23-26 |
| `dispatch.py` | type dispatch | round 2, round 46 |
| `pdp10census.py` | every door into the emulator | `docs/mdl-environment/native.md` |
| `pycomp_coverage.py` | what fraction of real code pycomp accepts | round 53 |
| `pycomp_playthrough.py` | compiled vs interpreted Zork, transcript-identical | round 53 |
| `pycomp_mdllib.py` | the same over mdllib, a second corpus | round 56 |
| `pycomp_bisect.py` | which compiled FUNCTION broke a playthrough | round 55 |
| `probe_wr455150.py` | one fbin-recon result | 2026-08-07 recon |

## What used to be here

124 further `probe_*.py` scripts, one-off debugging from the era-compiler fbin
arc, written into a session scratchpad and kept afterwards.  They had no
docstrings, hardcoded `~/pymdl` in `sys.path`, and nothing referred to any of
them; what they found is written up in
`docs/reports/2026-08-07-era-compiler-recon.md`.  Removed rather than kept:
scaffolding that outlives its building is just weight, and git still has it.
