"""Suite-wide settings.

**Pin the clock.**  1977 Zork's START does `<RANDOM <CHTYPE <DSKDATE> FIX>>` --
it seeds its RNG from the clock -- so once `<DSKDATE>` became real (it had been
stubbed to 0, i.e. a constant seed) every test that PLAYS the game became
nondeterministic.  `test_phase5.py::test_navigation_tracks_rooms` caught it by
failing about one run in five.

Pinning here rather than in each test means a harness cannot forget, and it
covers every game version's `play()` at once.  Tests that want the live clock
(`test_zork_boot.py`'s date assertions) clear it explicitly.
"""
import os

# a fixed epoch, so the seed -- and therefore every combat roll, maze shuffle
# and thief move -- is the same on every run
os.environ.setdefault("PYMDL_DSKDATE", str(
    ((2017 - 1900) << 27) | (7 << 23) | (14 << 18) | 0))
