# Oracles

Ways of asking "what did the real thing do?" instead of reading the
manual and hoping.

## `mdl55_diff.py` — MDL 55 itself

pymdl reimplements MIT's MUDDLE 55, and MUDDLE 55 still exists. Its
sources are on the Tapes of Tech Square; `~/mdl55/build.sh` assembles
all thirty-three modules with MIT's own MIDAS, links them with MIT's own
STINK, and boots the result under `pdp10-apsim` until it prints

    MUDDLE 55 IN OPERATION.
    LISTENING-AT-LEVEL 1 PROCESS 1

`mdl55_diff.py` sends a corpus of expressions to that interpreter and to
pymdl, and prints what they disagree about.

    tools/oracle/mdl55_diff.py            # the default corpus
    tools/oracle/mdl55_diff.py -v         # the agreements too
    tools/oracle/mdl55_diff.py -e '<FIX -3.7>'

Requires the built interpreter (`~/mdl55/build/mudsys/muddle.dump`); it
says so plainly if it is not there. A run of the whole corpus costs a
couple of seconds, plus one interpreter boot for every expression that
errors — an error abandons the rest of MDL's init file, so the era side
restarts after each one.

### Reading the output

Only values are compared, never the wording of an error. Error names
drifted: 55 says `OUT-OF-BOUNDS` where pymdl says
`NTH-REST-PUT-OUT-OF-RANGE`. What matters is that both refused.

The corpus must be **self-contained** — no expression may depend on
state an earlier one set up — because the era side starts a fresh
interpreter after every error, and would silently lose it.

### What it found the first time it ran

Reported, not fixed — see `docs/reports/2026-08-11-*`.

105 expressions, 96 agreeing, 6 refused by both, and three real
divergences:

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
