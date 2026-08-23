# The era battery

Ways of asking "what did the real thing do?" instead of reading the manual and
hoping -- and the reason this lives under `tests/` rather than in `tools/`:
`tests/test_comprehensive_bars.py` DRIVES it.  A test reaching into tools/ for
its instrument had the dependency backwards.

Two instruments, and they do not overlap:

  `tests/test_mdl55_oracle.py`   VALUES.  Batched, ~0.8s for 122 expressions,
                                 part of `-m gate`.  Never compares the
                                 wording of an error.
  this directory                 BANNERS.  The full listener transcript on
                                 both sides, one era boot PER FORM (~6s), so
                                 the whole battery runs over an hour.  This is
                                 the only thing that can see that the 55 says
                                 FIRST-ARG-WRONG-TYPE where pymdl said
                                 ARG-WRONG-TYPE -- which is what
                                 `subrs/argcheck.py` was built from.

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

    sh tests/era_battery/runsweep.sh          # all five -> sweep-results.txt
    python3 tests/era_battery/errtable.py sweep-results.txt   # a table to read
    python3 tests/era_battery/errbuild.py sweep-results.txt   # argcheck entries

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
