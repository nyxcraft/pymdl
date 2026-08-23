# Oracles

Ways of asking "what did the real thing do?" instead of reading the
manual and hoping.

## MDL 55 itself — now `tests/test_mdl55_oracle.py`

pymdl reimplements MIT's MUDDLE 55, and MUDDLE 55 still exists: booted under
`pdp10-apsim` from the release-55 image vendored at
`tests/data/era/mdl/7005458/mudsav/ts.mud55`.

This used to be `mdl55_diff.py` here, run by hand.  Being run by hand is how it
rotted three ways at once without anything noticing -- a moved `ask.py`, a
demand for a locally built interpreter, and a corpus that had gone to
`tests/data/oracle`.  It is a TEST now, so every run exercises it, and it skips
with a named reason when apsim is absent rather than passing quietly.

    PYTHONPATH=src python -m pytest tests/test_mdl55_oracle.py
    PYTHONPATH=src python3 tests/test_mdl55_oracle.py -e '<FIX -3.7>'
    PYTHONPATH=src python3 tests/test_mdl55_oracle.py -v

## Reading the output

Only values are compared, never the wording of an error. Error names
drifted: 55 says `OUT-OF-BOUNDS` where pymdl says
`NTH-REST-PUT-OUT-OF-RANGE`. What matters is that both refused.

### What this channel cannot compare

The answers come back through MDL's terminal, so a few things are the
channel's shape rather than the interpreter's:

- **`<ASCII 0>`** — apsim's `tty_out` drops NUL, so the character never
  reaches us.
- **`<ASCII 127>`** — MDL 55 itself refuses to type a rubout: `IMTYO` is
  `CAIN 1,177 / POPJ`, which is why INITM pads its version string with
  rubouts and comments "RUBOUT'S DON'T TYPE OUT".
- **anything needing the library** — `SORT` is an RSUBR (`SORTX`), and
  the bare interpreter answers `UNASSIGNED-VARIABLE SORTX`. See the
  MDL 55 README on why the library era is not reachable from 55.

Long values used to fold at the terminal's eighty columns; `ask.py` now
widens the channel (slot 13) first, so they arrive whole.

The corpus must be **self-contained** — no expression may depend on
state an earlier one set up — because the era side starts a fresh
interpreter after every error, and would silently lose it.

### What it found the first time it ran

All four are fixed and verified; the reports carry the reasoning
and the RESOLVED notes.

105 expressions, 96 agreeing, 6 refused by both, and three real
divergences — plus a fourth found by sweeping the neighbours afterwards:

- `<FIX -3.7>` is `-4` in MDL 55 and `-3` in pymdl. Not a rounding
  preference: MDL 55 has no FIX instruction to call (it is built for a
  KA10, which has none) and computes it in software —
  `MULI B,400 / TSC B,B / ASH C,(B)-243` (`MUDSYS;ARITH MBD092`,
  `BFIX`). That last is an arithmetic right shift, which floors a
  two's-complement negative by construction. So MDL 55's FIX floors,
  necessarily, and pymdl truncates toward zero.
- `<REST (1) 2>` and `<REST () 1>` are `OUT-OF-BOUNDS` in MDL 55 and
  `()` in pymdl. Resting exactly to the end is fine in both
  (`<REST (1) 1>` is `()`); pymdl does not notice going past it.
- `<GET '[] 1>` is `OUT-OF-BOUNDS` in MDL 55 and `#FALSE ()` in pymdl —
  the same missing bounds check, arriving as an association lookup that
  finds nothing. In-range GETs agree.

- `<SUBSTRUC "AB" 0 3>` is `OUT-OF-BOUNDS` in MDL 55 and `"AB"` in pymdl:
  a Python slice coming back short where the era wants
  `rest + amount <= <LENGTH src>`. Found by checking `REST`'s neighbours
  once `REST` was fixed; `NTH`, `PUT`, `BACK` and `TOP` already agreed.

The corpus now carries all of these, on both sides of each boundary, so
a regression shows up on the next run.


## Where the corpora went

`corpus*.mdl` are now `tests/data/oracle/`, because they became test input:
`tests/test_oracle_corpora.py` asks pymdl all 710 of them in under a second and
compares against a golden file of its own previous answers.  That is a
REGRESSION net, not an oracle check -- it cannot say pymdl is right, only that
it has not changed -- and the difference is stated in that file.

The oracle proper still asks the same corpora, from their new home.  It needs
the MDL 55 image, which is a separate project: `~/mdl/src/mdl55` for sources,
`~/mdl/build/mdl55` for the assembled result.  Set PYMDL_MDL55 if yours is
elsewhere.

## The batteries — generators, sweep, post-processors

The other files are one instrument in four parts, and all of it runs
(re-checked 2026-08-23):

    errforms.py      259 forms   ILLEGAL calls at the documented arity
    valforms.py      134 forms   LEGAL calls -- what the 55 ANSWERS
    intforms.py      112 forms   two mechanisms meeting, which the other
                                 two are blind to by construction
    surplus.py        66 forms   one argument too many, from a legal baseline
    surplus_all.py   151 forms   the same without needing a baseline, using
                                 round 28's finding that the 55 checks COUNT
                                 before TYPES
                     ---------
                     720 unique

    sh tools/oracle/runsweep.sh          # all five -> sweep-results.txt
    python3 tools/oracle/errtable.py sweep-results.txt   # a table to read
    python3 tools/oracle/errbuild.py sweep-results.txt   # argcheck entries

`runsweep.sh` was documented by both post-processors and had never been
committed; it exists now.  Batching is not cosmetic: `errsweep.py` boots the
era interpreter PER FORM (about 6s each, so the full battery is over an
hour), and a batch that lands in the undeferable-interrupt state, or whose
pymdl listener dies, has to be re-run rather than believed.

`errbuild.py` is the reason to keep this rather than only the corpus test: it
emits `argcheck.CHECKS` entries with the error atom taken FROM the oracle.
Adding an argument check by hand means guessing which atom the 55 names, and
this project has been wrong about that often enough to have built a machine
to stop doing it.

**Where it stands.**  A 60-form sample found two differences, neither real:
the era's `LISTENING` level number on an error both refuse, and
`ACTIVATE-CHARS`, which the bare 55 image does not have at all.  The battery
is not finding defects any more -- which is the point of having run it, not a
reason to lose the ability to run it again when a new area needs auditing.
