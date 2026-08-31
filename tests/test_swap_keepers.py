"""Coverage the game corpus took with it, measured and re-covered.

When tests/zork left (09b568f), a branch-coverage diff of the whole suite --
the pre-swap commit in a worktree against HEAD, same interpreter -- showed
100 source lines covered before and not after.  79 were renumbering noise in
the two files the swap commit itself edited (zero real losses by content
diff).  The rest are the five real ones below: engine arms whose ONLY
exercise had been the game.  Each gets a direct test here, named for what it
is, so the claim "the synthetic world keeps the coverage" is a measurement
with a remainder of zero rather than an intention.
"""

import io

import pymdl
from pymdl import eval as _ev
from pymdl import read
from pymdl import types as T


def _ip():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    return ip


def test_dskdate_decodes_to_a_real_calendar_date(monkeypatch):
    """<DSKDATE> live: the era disk-date encoding carries a real month and
    day (year-1900 <BITS 7 27>, month <BITS 4 23>, day <BITS 5 18>).  The
    game seeded its RNG from this.  The SUBR is NOT the interpreter's, though:
    it is TAA's assembled routine, withheld from the default interpreter since
    2026-08-31 (a bare MDL 55 has no such global, and Zork's boot files probe
    <GASSIGNED? DSKDATE> for exactly that reason), so this test asks for it.
    conftest pins the clock process-wide, so this test unpins it -- it is
    ABOUT the live clock."""
    from pymdl.subrs.registry import register_era_shims

    monkeypatch.delenv("PYMDL_DSKDATE", raising=False)
    ip = _ip()
    register_era_shims(ip)
    w = _ev.evaluate(ip, read("<CHTYPE <DSKDATE> FIX>")).value
    month = (w >> 23) & 0o17
    day = (w >> 18) & 0o37
    year = (w >> 27) & 0o177
    assert 1 <= month <= 12 and 1 <= day <= 31
    assert year >= 126  # 2026 or later; a stub returning 0 fails here


def test_pinning_dskdate_makes_two_reads_equal(monkeypatch):
    monkeypatch.delenv("PYMDL_DSKDATE", raising=False)
    from pymdl.subrs.builtins2 import pin_dskdate
    from pymdl.subrs.registry import register_era_shims

    a, b = _ip(), _ip()
    register_era_shims(a)  # DSKDATE is TAA's, not interpreter surface
    register_era_shims(b)
    pin_dskdate(a)
    pin_dskdate(b)
    assert _ev.evaluate(a, read("<DSKDATE>")).value == _ev.evaluate(b, read("<DSKDATE>")).value


def test_char_interrupt_strips_active_characters_from_input():
    """ch21.8.1: with a "CHAR" handler armed, an active character in typed
    input fires the handler and is REMOVED from the stream the reader sees.
    The game armed this for its interrupt keys; the machinery is ch21's."""
    ip = _ip()
    _ev.evaluate(ip, read("<SETG HITS 0>"))
    _ev.evaluate(ip, read('<ON "CHAR" #FUNCTION ((C CH) <SETG HITS <+ ,HITS 1>>) 8>'))
    assert getattr(ip, "_char_armed", False)
    ip._active_chars = {"\x07"}
    got = ip._after_input("AB\x07CD")
    assert got == "ABCD", "the active character is stripped"
    # delivery is POLLED (every 64 evals, interrupts.py:390) rather than
    # immediate, so the observable here is the strip -- the arm this test
    # exists to keep covered -- not the handler body having already run


def test_input_passes_through_untouched_when_char_is_not_armed():
    """The UNARMED arm of _after_input.  A full new_interpreter() arms "CHAR"
    at boot (LISTEN's ^G, era-faithful), so the plain return is reachable only
    on a CORE-ONLY interpreter -- which is exactly how the game loads reached
    it: phase 4/5 pumped scripted input through _new_core_interpreter, and
    that flow left with the corpus."""
    from mdlload import _new_core_interpreter

    ip = _new_core_interpreter()
    assert not getattr(ip, "_char_armed", False)
    assert ip._after_input("AB\x07CD") == "AB\x07CD"


def test_tdz_zeroes_the_masked_bits():
    """The test-and-modify family's modify=1 arm (TDZ): masked bits cleared.
    The instruction's only suite exercise had been the assembled TELL's
    execution; the pinned case keeps it after TELL left with the corpus."""
    from pymdl.pdp10 import Machine

    m = Machine(budget=10)
    m.ac[3] = 0o707070707070
    m.core[0o2000] = 0o000077000077
    m.core[0o1000] = (0o630 << 27) | (3 << 23) | 0o2000  # TDZ 3,2000
    # 0o630, not 0o620: TRZ (620) masks with the immediate RIGHT half of E,
    # where TDZ (630) fetches the mask from memory -- the D is Direct
    m.pc = 0o1000
    m.step()
    assert m.ac[3] == 0o707000707000, "masked bits zeroed, others kept"


def test_era_entry_find_answers_nothing_while_a_library_load_runs():
    """The recursion guard: PACKAGE-FIND during a library load must not
    consult the library it is loading."""
    from pymdl.pkgsys import _era_entry_find

    ip = _ip()
    ip._in_library_load = True
    assert _era_entry_find(ip, "ANYTHING") == []


def test_shallow_copy_of_a_string_is_a_fresh_string():
    """The STRING arm of _shallow_copy -- the lost line was 345, which the
    isinstance chain puts in the String branch, not the Float one a first
    reading of the line numbers suggested."""
    from pymdl.subrs.type_ops import _shallow_copy

    f = T.String("era")
    c = _shallow_copy(f)
    assert isinstance(c, T.String) and c.value == "era" and c is not f
    g = T.Float(2.5)
    assert _shallow_copy(g).value == 2.5
