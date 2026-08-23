# Oracles

Ways of asking "what did the real thing do?" instead of reading the
manual and hoping.

## `mdl55_diff.py` — MDL 55 itself

pymdl reimplements MIT's MUDDLE 55, and MUDDLE 55 still exists. Its
sources are on the Tapes of Tech Square; `~/mdl/src/mdl55`'s build assembles
all thirty-three modules with MIT's own MIDAS, links them with MIT's own
STINK, and boots the result under `pdp10-apsim` until it prints

    MUDDLE 55 IN OPERATION.
    LISTENING-AT-LEVEL 1 PROCESS 1

`mdl55_diff.py` sends a corpus of expressions to that interpreter and to
pymdl, and prints what they disagree about.

    tools/oracle/mdl55_diff.py            # the default corpus
    tools/oracle/mdl55_diff.py -v         # the agreements too
    tools/oracle/mdl55_diff.py -e '<FIX -3.7>'

Needs `pdp10-apsim` and an initialised MDL image.  It does NOT need you to
assemble one: MIT's own release-55 image is vendored for the tests
(`tests/data/era/mdl/7005458/mudsav/ts.mud55`) and the driver falls back to it
when there is no local build, so a checkout with apsim can ask the era
directly.  A local `build.sh` image is used in preference when present. A run of the whole corpus costs a
couple of seconds, plus one interpreter boot for every expression that
errors — an error abandons the rest of MDL's init file, so the era side
restarts after each one.

### Reading the output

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
