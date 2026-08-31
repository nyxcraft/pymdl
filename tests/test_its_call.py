"""The ITS .CALL bridge: argument resolution, and CORBLK's page semantics.

A .CALL argument word is not a value -- it is an effective-address spec
unless the CIMM flag (its/src/sysen2/name.559: CIMM==1000,,0) says the right
half carries the value itself.  Both shapes are live in the corpus, so a
bridge that reads the word as a value works for one caller and fails for the
other: MUDSAV;SUBRAD writes ``CIMM 777777`` while the MDL CORE-BLOCK RSUBR
(MPROG;CORBLK) writes ``1(AB)``.

CORBLK's own rules are SYSTEM;CORE core.83, cited per assertion below.
"""

import os

import pytest
from eradata import ARCHIVE

import pymdl
from pymdl.env import MDLError
from pymdl.pdp10 import Machine
from pymdl.pdp10_its import ITS_PAGE, ITS_PAGES, _call_args, _CallArg, _its_corblk
from pymdl.printer import unparse

_CORBLK_NBIN = os.path.join(ARCHIVE, "9006255", "mbprog", "corblk.nbin")


# -- argument words ---------------------------------------------------------


def test_cimm_argument_carries_its_value_in_the_right_half():
    m = Machine()
    a = _CallArg(m, 0o001000777777)  # CIMM, -1
    assert a.addr is None
    assert a.value(m) == 0o777777
    assert a.signed(m) == -1  # %JSELF==,,-1


def test_indexed_argument_is_an_address_to_fetch_through():
    m = Machine()
    m.ac[0o11] = 0o400000  # AB
    m.wr(0o400001, 0o123456)
    a = _CallArg(m, 0o000011000001)  # 1(AB), no CIMM
    assert a.addr == 0o400001
    assert a.value(m) == 0o123456


def test_the_last_flag_ends_the_argument_list():
    m = Machine()
    m.wr(100, 0o400000000000)  # block header
    m.wr(101, 0)  # (name)
    m.wr(102, 0o001000000001)
    m.wr(103, 0o401000000002)  # LAST
    m.wr(104, 0o001000000003)  # past the end
    args = _call_args(m, 100)
    assert len(args) == 2
    assert [a.value(m) for a in args] == [1, 2]


# -- CORBLK -----------------------------------------------------------------


class _Imm:
    """A hand-built CIMM argument word."""

    def __init__(self, v):
        self.kind, self.addr, self.word = 0o1000, None, v & 0o777777

    def value(self, mach):
        return self.word

    def signed(self, mach):
        return self.word - (1 << 18) if self.word & (1 << 17) else self.word

    def store(self, mach, w):
        pass


def _corblk(m, mode, into, page, src=None, srcpage=None):
    args = [_Imm(mode), _Imm(into), _Imm(page)]
    if src is not None:
        args.append(_Imm(src))
    if srcpage is not None:
        args.append(_Imm(srcpage))
    return _its_corblk(m, args)


def test_a_mapped_page_is_an_alias_not_a_copy():
    m = Machine()
    m.wr(100 * ITS_PAGE + 7, 0o123456)
    assert _corblk(m, 0o200000, -1, 120, -1, 100) is True
    assert m.rd(120 * ITS_PAGE + 7) == 0o123456
    m.wr(120 * ITS_PAGE + 7, 0o777)  # ITS maps one physical page
    assert m.rd(100 * ITS_PAGE + 7) == 0o777  # into both names


def test_jsnew_over_a_shared_page_replaces_it():
    """core.83 NCORB5: "JUST REPLACE WITH FRESH PAGE"."""
    m = Machine()
    m.wr(100 * ITS_PAGE + 7, 0o123456)
    m.wr(120 * ITS_PAGE + 7, 0o444)  # what 120 held BEFORE it was
    _corblk(m, 0o200000, -1, 120, -1, 100)  # aliased must not come back
    assert _corblk(m, 0o200000, -1, 120, -5, 0) is True
    assert m.rd(120 * ITS_PAGE + 7) == 0  # fresh, not 444
    assert m.rd(100 * ITS_PAGE + 7) == 0o123456  # the other name is untouched


def test_jsnew_over_an_unshared_page_keeps_its_contents():
    """core.83 NCORF0, which documents this as the kernel's own bug: "A
    'FRESH PAGE' IS NOT ALWAYS ZERO"."""
    m = Machine()
    m.wr(130 * ITS_PAGE + 3, 0o4242)
    assert _corblk(m, 0o200000, -1, 130, -5, 0) is True
    assert m.rd(130 * ITS_PAGE + 3) == 0o4242


def test_zero_mode_deletes():
    """core.83 NCORB9's JUMPE A,NCORD -- "IF ALL 0, DELETE"."""
    m = Machine()
    m.wr(140 * ITS_PAGE + 1, 0o5555)
    assert _corblk(m, 0, -1, 140, -1, 140) is True
    assert m.rd(140 * ITS_PAGE + 1) == 0


def test_a_me_to_me_share_marks_the_page_without_moving_it():
    """MAPPUR's shuffle: the page does not move, it becomes SHARED, which is
    what makes the next %JSNEW replace it rather than re-use it."""
    m = Machine()
    m.wr(150 * ITS_PAGE, 0o321)
    assert _corblk(m, 0o200000, -1, 150, -1, 150) is True
    assert m.rd(150 * ITS_PAGE) == 0o321  # still there
    assert 150 in m.shared
    _corblk(m, 0o200000, -1, 150, -5, 0)  # now the fresh page is fresh
    assert m.rd(150 * ITS_PAGE) == 0


def test_block_mode_repeats_and_writes_both_page_numbers_back():
    """core.83 NCORX: ADD C,[1,,1] / ADDI E,1, written back through SRN3 and
    SRN4 -- the 5th argument "ONLY IF WAS GIVEN"."""
    m = Machine()
    for k in range(3):
        m.wr((100 + k) * ITS_PAGE + 5, 0o700 + k)
    m.ac[0o11] = 0o1000  # AB
    m.wr(0o1000, 0o200000)  # mode
    m.wr(0o1001, 0o777777777777)  # into: self (a FETCHED word
    # carries all 36 bits)
    m.wr(0o1002, (0o777775 << 18) | 120)  # -3,,120 -- three pages
    m.wr(0o1003, 0o777777777777)  # from: self
    m.wr(0o1004, 100)  # from page
    args = [
        _CallArg(m, 0o000011000000),
        _CallArg(m, 0o000011000001),
        _CallArg(m, 0o000011000002),
        _CallArg(m, 0o000011000003),
        _CallArg(m, 0o400011000004),
    ]
    assert _its_corblk(m, args) is True
    for k in range(3):
        assert m.rd((120 + k) * ITS_PAGE + 5) == 0o700 + k
    assert m.rd(0o1002) & 0o777777 == 120 + 3  # both incremented in place
    assert m.rd(0o1004) == 100 + 3


def test_a_page_number_outside_the_address_space_fails():
    """core.83 guards BOTH the insert (NCORL) and the delete (NCORD) with
    TRNE C,-400 / JRST OPNL33, and _calls.127 lists error 33 MEANINGLESS
    ARGS.  The page below it must be untouched.

    The 55 answers <CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1 300> with 307200, a
    success, and round 40 believed it.  That is an APSIM artifact -- its
    CORBLK does `if (p < 0 || p >= C10_NPAGES) break;`, leaving the page loop
    and reporting success where ITS refuses the call.  The oracle there is
    MDL 55 on a SIMULATED ITS; the kernel is the authority."""
    m = Machine()
    m.wr((300 & (ITS_PAGES - 1)) * ITS_PAGE + 2, 0o606)
    assert _corblk(m, 0, -1, 300, -1, 300) is False
    assert m.rd((300 & (ITS_PAGES - 1)) * ITS_PAGE + 2) == 0o606


@pytest.mark.parametrize("spec", [-3, -4])
def test_the_job_specs_core_83_calls_invalid_fail(spec):
    """%JSNUL and %JSALL are documented "NOT VALID FOR CORBLK"."""
    m = Machine()
    assert _corblk(m, 0o200000, -1, 100, spec, 101) is False


def test_an_unknown_channel_source_fails():
    """A NON-NEGATIVE source is a disk channel number; one that is not open
    is _calls.127's error 14, BAD CHANNEL NUMBER -- a failure, not a stop."""
    m = Machine()
    assert _corblk(m, 0o200000, -1, 100, 5, 101) is False


def test_an_unbridged_job_source_names_itself():
    """%JSABS (an absolute page of physical memory) has no referent here, so
    it stops with the call named rather than inventing one."""
    m = Machine()
    with pytest.raises(MDLError) as e:
        _corblk(m, 0o200000, -1, 100, -6, 101)
    assert "CORBLK" in str(e.value)
    assert "%JSABS" in str(e.value)


def test_an_unbridged_call_names_itself():
    """The names tools/callscan.py finds in the corpus that are not
    bridged still stop -- with the call named, which is the point."""
    from pymdl.pdp10_its import _ITS_CALLS, _its_call

    # A Chaosnet call: documented by ITS, no referent on this machine ever,
    # so this stays a real test as the corpus's own 25 get bridged.  (It was
    # IOT, then OPEN; both got bridged, and the guard below is what said so.)
    assert "NETBLK" not in _ITS_CALLS
    m = Machine()
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("NETBLK"))
    m.wr(102, 0o401000000000)
    with pytest.raises(MDLError) as e:
        _its_call(m, 100)
    assert "NETBLK" in str(e.value)


# -- FILLEN -----------------------------------------------------------------


def _sixbit_word(s):
    w = 0
    for c in (s + "      ")[:6]:
        w = (w << 6) | ((ord(c) - 0o40) & 0o77)
    return w


def _fillen_block(m, at, arg, rets):
    """MBPROG;HOSTS's shape: [SETZ ? SIXBIT/FILLEN/ ? <chan> ? CRET ...]."""
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word("FILLEN"))
    m.wr(at + 2, 0o200000000000 | arg)  # contents of that AC
    for i, ac in enumerate(rets):
        last = 0o400000000000 if i == len(rets) - 1 else 0
        m.wr(at + 3 + i, last | 0o002000000000 | ac)


def _text_channel(tmp_path, text):
    """A "READ" channel on a file of known contents, also reachable from MDL
    as ,CH so a test can read through it after the bridge moves it."""
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    p = tmp_path / "a.txt"
    p.write_text(text)
    ch = pymdl.evaluate_str('<SETG CH <OPEN "READ" "%s">>' % p, ip)
    return ip, ch


def test_fillen_answers_length_and_byte_size(tmp_path):
    """_calls.127: val 1 the length in the byte size the channel is open in,
    val 2 that size.  A text channel is 7-bit bytes, and pymdl's FILE-LENGTH
    already rounds a "READ" channel up to a multiple of five (11.7.5)."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "hello world\n")  # 12 chars -> 15
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    _fillen_block(m, 100, 3, [1, 2])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201  # ITS skips on success
    assert m.ac[1] == 15
    assert m.ac[2] == 7


def test_fillen_on_an_unopen_channel_does_not_skip(tmp_path):
    """NFILLEN's OPNL34 arm -- the caller's failure path runs."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "xyz")
    m = Machine()
    m._interp = ip
    m.ac[3] = 999  # no such channel
    _fillen_block(m, 100, 3, [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200  # no skip


def test_fillen_delivers_only_as_many_values_as_asked_for(tmp_path):
    """MBPROG;HOSTS writes ONE CRET and must not have vals 2-4 scribbled
    into whatever follows."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "abcde")
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    m.ac[2] = 0o123456
    _fillen_block(m, 100, 3, [1])  # only val 1
    _its_call(m, 100)
    assert m.ac[1] == 5
    assert m.ac[2] == 0o123456  # untouched


def test_a_channel_number_finds_its_channel(tmp_path):
    from pymdl.pdp10_its import _its_channel

    ip, ch = _text_channel(tmp_path, "q")
    m = Machine()
    m._interp = ip
    assert _its_channel(m, int(ch.nth(1).value)) is ch
    assert _its_channel(m, int(ip.gval("OUTCHAN").nth(1).value)) is ip.gval("OUTCHAN")
    assert _its_channel(m, 999) is None


# -- RFDATE and ACCESS ------------------------------------------------------


def _block(m, at, name, arg_acs, ret_acs):
    """[SETZ ? SIXBIT/name/ ? <ACs> ? CRET...], LAST on the final word."""
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word(name))
    words = [0o200000000000 | a for a in arg_acs]
    words += [0o002000000000 | a for a in ret_acs]
    words[-1] |= 0o400000000000
    for i, w in enumerate(words):
        m.wr(at + 2 + i, w)


def test_rfdate_packs_the_files_date_the_way_rqdate_does(tmp_path):
    """_calls.127: 4.7-4.1 year, 3.9-3.6 month, 3.5-3.1 day, 2.9-1.1 the time
    in half-seconds -- the same bits as timrts.42's RQDATE field table."""
    import time

    from pymdl.pdp10_its import _date_word, _its_call

    ip, ch = _text_channel(tmp_path, "hello world\n")
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    _block(m, 100, "RFDATE", [3], [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    st = (tmp_path / "a.txt").stat()
    assert m.ac[1] == _date_word(time.localtime(st.st_mtime))


def test_rqdate_honors_the_dskdate_pin():
    """A pinned session must freeze EVERY clock, not just the DSKDATE SUBR:
    July 1977's TELL carries its own era DSKDATE RSUBR reading the clock
    through .CALL RQDATE, and START seeds RANDOM from <DSKDATE> -- a pin the
    OS clock ignored made every "pinned" run diverge silently
    (zork-player, 2026-08-29)."""
    from pymdl.pdp10_its import _its_call
    from pymdl.subrs.builtins2 import pin_dskdate
    from pymdl.subrs.registry import register_era_shims

    ip = pymdl.new_interpreter()
    # <DSKDATE> is no longer interpreter surface (it is TAA's, and Zork probes
    # for its absence), so a test that compares the SUBR against the OS clock
    # asks for it explicitly.
    register_era_shims(ip)
    pin_dskdate(ip)
    m = Machine()
    m._interp = ip
    _call(m, 100, "RQDATE", [], [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert m.ac[1] == ip._dskdate
    # and the SUBR and the OS clock agree, which is the point
    assert m.ac[1] == pymdl.evaluate_str("<DSKDATE>", ip).value


def test_rfdate_on_an_unopen_channel_does_not_skip(tmp_path):
    from pymdl.pdp10_its import _its_call

    ip, _ch = _text_channel(tmp_path, "q")
    m = Machine()
    m._interp = ip
    m.ac[3] = 999
    _block(m, 100, "RFDATE", [3], [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_access_moves_the_file_pointer(tmp_path):
    """_calls.127: arg 2 is the number of bytes from the beginning of the
    file of the next byte to be processed."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "hello world\n")
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    m.ac[4] = 6
    _block(m, 300, "ACCESS", [3, 4], [])
    m.pc = 400
    _its_call(m, 300)
    assert m.pc == 401
    pymdl.evaluate_str("<SETG S <ISTRING 5>>", ip)
    pymdl.evaluate_str("<READSTRING ,S ,CH>", ip)
    assert unparse(pymdl.evaluate_str(",S", ip)) == '"world"'


def test_access_on_an_unopen_channel_does_not_skip(tmp_path):
    """Its documented error 14 is BAD CHANNEL NUMBER."""
    from pymdl.pdp10_its import _its_call

    ip, _ch = _text_channel(tmp_path, "hello world\n")
    m = Machine()
    m._interp = ip
    m.ac[3] = 999
    m.ac[4] = 6
    _block(m, 300, "ACCESS", [3, 4], [])
    m.pc = 400
    _its_call(m, 300)
    assert m.pc == 400


# -- RFNAME -----------------------------------------------------------------


def _unsixbit(w):
    return "".join(chr(((w >> (30 - 6 * k)) & 0o77) + 0o40) for k in range(6))


def _rfname_block(m, at, chan_ac, ret_acs):
    """COMBAT;PRIVAT's shape: the channel, then a CRET per value wanted."""
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word("RFNAME"))
    m.wr(at + 2, chan_ac)  # a plain address: that AC
    for i, ac in enumerate(ret_acs):
        last = 0o400000000000 if i == len(ret_acs) - 1 else 0
        m.wr(at + 3 + i, last | 0o002000000000 | ac)


def _its_named_channel(tmp_path):
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    (tmp_path / "mydir").mkdir()
    (tmp_path / "mydir" / "foo.bar").write_text("x")
    ch = pymdl.evaluate_str('<OPEN "READ" "FOO" "BAR" "DSK" "MYDIR">', ip)
    assert getattr(ch, "type_name", None) == "CHANNEL"
    return ip, ch


def test_rfname_returns_the_sixbit_names(tmp_path):
    """val 1 the DEVICE, val 2 and 3 the file names, val 4 the directory --
    pymdl's channel slots 5, 3, 4 and 6."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _rfname_block(m, 100, 2, [1, 3, 4, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert _unsixbit(m.ac[1]).rstrip() == "DSK"
    assert _unsixbit(m.ac[3]).rstrip() == "FOO"
    assert _unsixbit(m.ac[4]).rstrip() == "BAR"
    assert _unsixbit(m.ac[5]).rstrip() == "MYDIR"


def test_rfname_refuses_a_channel_whose_name_is_not_sixbit(tmp_path):
    """A channel opened on a host PATH carries the whole path in its name
    slot.  Six characters of it would be a plausible-looking lie, so the
    call takes its failure arm instead."""
    from pymdl.pdp10_its import _its_call

    ip, _ch = _its_named_channel(tmp_path)
    p = tmp_path / "mydir" / "foo.bar"
    ch2 = pymdl.evaluate_str('<OPEN "READ" "%s">' % p, ip)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch2.nth(1).value)
    _rfname_block(m, 100, 2, [1, 3, 4, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200  # no skip


def test_rfname_refuses_to_invent_the_open_mode(tmp_path):
    """val 5 is "the mode in which the channel is open" -- an ITS open-mode
    word this machine has no faithful value for."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _rfname_block(m, 100, 2, [1, 3, 4, 5])  # four values: fine
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    _rfname_block(m, 100, 2, [1, 3, 4, 5, 6])  # a fifth: refused
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_rfname_takes_an_optional_leading_job_argument(tmp_path):
    """ "arg 1 <JOB> ... (OPTIONAL) If omitted, self is assumed" -- told apart
    from a channel number by shape, a job spec being negative or carrying
    %JSNUM's 400000."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RFNAME"))
    m.wr(102, 0o001000777777)  # CIMM %JSELF
    m.wr(103, 0o000000000002)  # then the channel
    m.wr(104, 0o402000000001)  # LAST, CRET -> val 1
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert _unsixbit(m.ac[1]).rstrip() == "DSK"


def test_rfname_for_another_job_names_itself(tmp_path):
    from pymdl.pdp10_its import _its_call

    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RFNAME"))
    m.wr(102, 0o001000400007)  # CIMM %JSNUM + job 7
    m.wr(103, 0o000000000002)
    m.wr(104, 0o402000000001)
    with pytest.raises(MDLError) as e:
        _its_call(m, 100)
    assert "RFNAME" in str(e.value)


# -- end to end through the era's own RSUBR ---------------------------------


def test_the_era_core_block_rsubr_maps_a_page():
    """MPROG;CORBLK's CORE-BLOCK: *CALL CORE / JRST FAIL, then MOVE B,(AB)5 /
    LSH B,10 -- the mapped page's ADDRESS on success, #FALSE on failure.  Its
    block passes every argument as 1(AB)..11(AB), so this only works once the
    bridge resolves an effective address.

    The success is the 55's own; the failure is core.83's OPNL33, which the
    apsim oracle does not implement (see the page-range test above)."""
    ip = pymdl.new_interpreter()
    ip._file_root = os.path.dirname(os.path.dirname(_CORBLK_NBIN))
    pymdl.evaluate_str('<FLOAD "%s">' % _CORBLK_NBIN, ip)
    got = unparse(pymdl.evaluate_str("<CORE-BLOCK <CHTYPE *200000* WORD> -1 200 -1 200>", ip))
    assert got == str(200 * ITS_PAGE)
    wide = unparse(pymdl.evaluate_str("<CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1 300>", ip))
    assert wide == "(0)"  # OPNL33 -> the FAIL arm
    bad = unparse(pymdl.evaluate_str("<CORE-BLOCK <CHTYPE *200000* WORD> -1 100 -3 101>", ip))
    assert bad == "(0)"  # %JSNUL -> the FAIL arm


# -- CORBLK from a DISK CHANNEL ---------------------------------------------

_NLIB = os.path.join(ARCHIVE, "9006255/libmud/libmud.nlib")


def _nlib_session():
    from pymdl import its36

    ip = pymdl.new_interpreter()
    ip._file_root = os.path.dirname(os.path.dirname(_NLIB))
    ch = pymdl.evaluate_str('<SETG NL <OPEN "READB" "%s">>' % _NLIB, ip)
    assert getattr(ch, "type_name", None) == "CHANNEL"
    m = Machine()
    m._interp = ip
    return m, ch, int(ch.nth(1).value), its36.decode(open(_NLIB, "rb").read())


def test_corblk_maps_a_page_of_a_file():
    """core.83's NCORQ1: a DISK CHANNEL source means "GET N'TH PAGE IN FILE".
    The words must be the file's own."""
    from pymdl.pdp10_its import _chan_wordpos

    m, ch, num, words = _nlib_session()
    assert _corblk(m, 0o200000, -1, 40, num, 2) is True
    base = 40 * ITS_PAGE
    for k in range(0, ITS_PAGE, 97):  # sample the page
        assert m.rd(base + k) == words[2 * ITS_PAGE + k] & ((1 << 36) - 1)
    # "the access pointer is left pointing after the last word of the last
    # page inserted" (_calls.127, arg 4)
    assert _chan_wordpos(ch) == 3 * ITS_PAGE


def test_corblk_without_a_source_page_reads_sequentially():
    """ "If source is a disk file, the current access pointer rounded down to
    a page boundary is the default" -- so successive calls walk the file."""
    from pymdl.pdp10_its import _chan_wordpos

    m, ch, num, words = _nlib_session()
    _corblk(m, 0o200000, -1, 40, num, 2)
    assert _corblk(m, 0o200000, -1, 41, num) is True  # no 5th argument
    base = 41 * ITS_PAGE
    for k in range(0, ITS_PAGE, 97):
        assert m.rd(base + k) == words[3 * ITS_PAGE + k] & ((1 << 36) - 1)
    assert _chan_wordpos(ch) == 4 * ITS_PAGE


def test_corblk_past_end_of_file_becomes_a_delete():
    """NCORE8 reaches EOF and cannot insert; NCORE6 turns the request into a
    DELETE unless the caller insisted on access."""
    m, ch, num, words = _nlib_session()
    far = len(words) // ITS_PAGE + 10
    m.wr(42 * ITS_PAGE, 0o111)
    assert _corblk(m, 0o200000, -1, 42, num, far) is True
    assert m.rd(42 * ITS_PAGE) == 0  # deleted, not left stale


def test_corblk_past_end_of_file_fails_if_access_was_insisted_on():
    """...unless %CBNDR ("fail if can't get read access") is set, which is
    OPNL32 -- _calls.127 error 32, CAN'T GET THAT ACCESS TO PAGE."""
    m, ch, num, words = _nlib_session()
    far = len(words) // ITS_PAGE + 10
    assert _corblk(m, 0o200000 | 0o10000, -1, 43, num, far) is False


def test_a_mapped_file_page_survives_closing_the_channel():
    """The reason the pages are read EAGERLY: MDL maps its pure library and
    then CLOSES the channel while the mapping lives on."""
    m, ch, num, words = _nlib_session()
    assert _corblk(m, 0o200000, -1, 44, num, 1) is True
    want = m.rd(44 * ITS_PAGE + 3)
    pymdl.evaluate_str("<CLOSE ,NL>", m._interp)
    assert m.rd(44 * ITS_PAGE + 3) == want


# -- IOT: the witnessed line ------------------------------------------------

_IOT8_NBIN = os.path.join(ARCHIVE, "9006255", "librm2", "iot8.nbin")


def test_iot8_writes_a_character_to_the_channel():
    """Once a WITNESSED gap: <IOT8 ,OUTCHAN> used to stop with "ITS
    .CALL IOT: no OS bridge for this call yet".

    LIBRM2;IOT8 pushes its whole argument block onto TP, takes the CHANNEL's
    word 1 (the ITS channel number) into B, and hands .CALL IOT that plus
    -2(TP) -- which is the FIRST argument's value word, the <PRIMTYPE WORD>
    the caller passed.  Unit mode on a 7-bit channel moves one CHARACTER.
    """
    import io as _io

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    ip._file_root = os.path.dirname(os.path.dirname(_IOT8_NBIN))
    pymdl.evaluate_str('<FLOAD "%s">' % _IOT8_NBIN, ip)
    for code in (101, 102, 103):  # e, f, g
        pymdl.evaluate_str("<IOT8 <CHTYPE %d WORD> ,OUTCHAN>" % code, ip)
    assert ip.out.getvalue() == "efg"


def test_iot8_returns_the_channel_number():
    """Not an invention -- the MIDAS determines it.  IOT2 ends MOVSI A,TFIX /
    SUB TP,[4,,4] / JRST MPOPJ over a B register still holding the channel
    number, because .CALL IOT takes its channel BY ADDRESS and writes
    nothing back.  OUTCHAN's number is 1."""
    import io as _io

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    ip._file_root = os.path.dirname(os.path.dirname(_IOT8_NBIN))
    pymdl.evaluate_str('<FLOAD "%s">' % _IOT8_NBIN, ip)
    got = unparse(pymdl.evaluate_str("<IOT8 <CHTYPE 101 WORD> ,OUTCHAN>", ip))
    assert got == unparse(pymdl.evaluate_str("<1 ,OUTCHAN>", ip))


_IOT_LOC = 0o5000  # a plain memory location


def _iot_block(m, at, chan_ac, loc=_IOT_LOC, ctli=None):
    """[SETZ ? SIXBIT/IOT/ ? (cbits) ? <chan> ? <location>].

    The location word's EFFECTIVE ADDRESS is where the byte goes -- writing
    the AC number there would transfer into the accumulator instead, which is
    what LIBRM2;IOT8 does deliberately with -2(TP)."""
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word("IOT"))
    n = at + 2
    if ctli is not None:
        m.wr(n, 0o005000000000 | ctli)
        n += 1
    m.wr(n, 0o000000000000 | chan_ac)  # an address: that AC
    m.wr(n + 1, 0o400000000000 | loc)  # LAST, the transfer location


def test_iot_reads_a_character_into_the_location(tmp_path):
    """Unit mode on an input channel stores the byte read at arg 2."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "hello")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _iot_block(m, 100, 2)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert m.rd(_IOT_LOC) == ord("h")
    _its_call(m, 100)
    assert m.rd(_IOT_LOC) == ord("e")  # and it advanced


def test_iot_peek_does_not_consume(tmp_path):
    """%TIPEK (2.5 on input): "Don't remove char from buffer"."""
    from pymdl.pdp10_its import _TIPEK, _its_call

    ip, ch = _text_channel(tmp_path, "hello")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _iot_block(m, 100, 2, ctli=_TIPEK)
    _its_call(m, 100)
    _its_call(m, 100)
    assert m.rd(_IOT_LOC) == ord("h")  # twice, same character


def test_iot_on_an_unknown_channel_does_not_skip():
    """_calls.127: error 14, BAD CHANNEL NUMBER."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.ac[2] = 999
    _iot_block(m, 100, 2)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_iot_refuses_an_immediate_location():
    """_calls.127: error 33 MEANINGLESS ARGS -- "The second argument was
    immediate"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("IOT"))
    m.wr(102, 0o000000000002)
    m.wr(103, 0o401000000077)  # LAST, CIMM -- illegal here
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


# -- SIOT, CLOSE, DEMSIG, RCPOS ---------------------------------------------


def _bp(addr, size=7, pos=36):
    """A PDP-10 byte pointer: P,,S then the address, no index or indirect --
    which is what SIOT's arg 2 documents as required."""
    return ((pos & 0o77) << 30) | ((size & 0o77) << 24) | (addr & 0o777777)


def _pack(m, addr, text, size=7):
    per = 36 // size
    for i, c in enumerate(text):
        w = m.rd(addr + i // per)
        m.wr(addr + i // per, w | (ord(c) << (36 - size - size * (i % per))))


def _unpack(m, addr, n, size=7):
    per = 36 // size
    return "".join(
        chr((m.rd(addr + i // per) >> (36 - size - size * (i % per))) & ((1 << size) - 1))
        for i in range(n)
    )


def _siot_block(m, at, chan_ac, bp_addr, n_addr):
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word("SIOT"))
    m.wr(at + 2, chan_ac)
    m.wr(at + 3, bp_addr)
    m.wr(at + 4, 0o400000000000 | n_addr)


def test_siot_bypasses_the_transcript_echo():
    """SIOT is an OS-level transfer UNDER MDL's output plumbing: the ch11.7.8
    transcript-channel echo must not see it.  July 1977's TELL SIOTs the
    console and PRINTSTRINGs the script channel ITSELF -- the manual copy
    exists because superimage output bypasses the echo -- and routing SIOT
    through the echo doubled every TELL line in the script file where the
    era tape (9005143, dsk/apsim staged) writes one copy (zork-mdl oracle
    run, 2026-08-29)."""
    import io as _io

    from pymdl import types as T
    from pymdl.pdp10_its import _its_call
    from pymdl.subrs.channels import _channel as _mk_channel

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    sc = _mk_channel()
    sc.set(2, T.String("PRINT"))
    sc._wbuf = []
    sc._wpos = 0
    outch = ip.gval("OUTCHAN")
    outch.store[outch.offset - 2] = T.List([sc])  # the transcript LIST
    m = Machine()
    m._interp = ip
    m.ac[2] = int(outch.nth(1).value)
    _pack(m, 0o6000, "ZORK!")
    m.wr(0o7000, _bp(0o6000))
    m.wr(0o7001, 5)
    _siot_block(m, 100, 2, 0o7000, 0o7001)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert "ZORK!" in ip.out.getvalue()
    assert sc._wbuf == []  # the echo did NOT see the OS-level write
    # the control: MDL-level output still echoes to the transcript
    pymdl.evaluate_str('<PRINC "MDL">', ip)
    assert "".join(sc._wbuf) == "MDL"


def test_siot_writes_a_byte_string_to_the_channel():
    """_calls.127: arg 2 a byte pointer, arg 3 a count, both UPDATED as the
    transfer proceeds."""
    import io as _io

    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    _pack(m, 0o6000, "ZORK!")
    m.wr(0o7000, _bp(0o6000))
    m.wr(0o7001, 5)
    _siot_block(m, 100, 2, 0o7000, 0o7001)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert ip.out.getvalue() == "ZORK!"
    assert m.rd(0o7001) == 0  # counted out


def test_siot_reads_a_byte_string_from_the_channel(tmp_path):
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "hello world\n")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(0o7000, _bp(0o6000))
    m.wr(0o7001, 5)
    _siot_block(m, 100, 2, 0o7000, 0o7001)
    _its_call(m, 100)
    assert _unpack(m, 0o6000, 5) == "hello"
    assert m.rd(0o7001) == 0


def test_siot_at_end_of_file_is_not_fully_counted_out(tmp_path):
    """ "If an end of file condition occurs … they may not be fully counted
    out" -- which is how the caller learns how much moved."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "abc")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(0o7000, _bp(0o6000))
    m.wr(0o7001, 10)  # ask for more than the file
    _siot_block(m, 100, 2, 0o7000, 0o7001)
    _its_call(m, 100)
    assert _unpack(m, 0o6000, 3) == "abc"
    assert m.rd(0o7001) == 7  # 10 asked, 3 moved


def test_siot_refuses_an_indexed_byte_pointer():
    """_calls.127: the byte pointer "must not be indexed or indirect"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    m.wr(0o7000, _bp(0o6000) | (0o5 << 18))  # an index field
    m.wr(0o7001, 1)
    _siot_block(m, 100, 2, 0o7000, 0o7001)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_close_closes_the_channel(tmp_path):
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "x")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("CLOSE"))
    m.wr(102, 0o400000000002)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert not any(x is ch for x in getattr(ip, "_channels", []))


def test_close_of_the_tty_does_not_skip():
    """ch11.7.4: closing a TTY channel is an error, and pymdl's own CLOSE
    raises it -- so the call takes its failure arm rather than propagating."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("CLOSE"))
    m.wr(102, 0o400000000002)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_demsig_signals_a_registered_daemon():
    """_calls.127 arg 1 is the SIXBIT name.  pymdl has no system job to load
    SYS:ATSIGN <name> from, but it has the registry <DEMSIG> answers from."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    fired = []
    ip.daemons = {"MAILER": lambda i, n: fired.append(n)}
    m = Machine()
    m._interp = ip
    m.wr(0o7100, _sixbit_word("MAILER"))
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("DEMSIG"))
    m.wr(102, 0o400000007100)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert fired == ["MAILER"]


def test_demsig_for_no_such_daemon_does_not_skip():
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.wr(0o7100, _sixbit_word("NOSUCH"))
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("DEMSIG"))
    m.wr(102, 0o400000007100)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_demsig_negative_loads_without_signalling():
    """ "negative => load demon but do not signal" -- here that is the
    does-it-exist question and no signal."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    fired = []
    ip.daemons = {"MAILER": lambda i, n: fired.append(n)}
    m = Machine()
    m._interp = ip
    m.wr(0o7100, _sixbit_word("MAILER"))
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("DEMSIG"))
    m.wr(102, 0o000000007100)
    m.wr(103, 0o401000777777)  # LAST, CIMM -1
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201  # it exists
    assert fired == []  # but was not signalled


def test_rcpos_reads_the_cursor_position():
    """ "the vertical position in the left half and the horizontal position in
    the right half" -- channel slots 16 and 14."""
    import io as _io

    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    pymdl.evaluate_str('<PRINC "ABCDE">', ip)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RCPOS"))
    m.wr(102, 0o000000000002)
    m.wr(103, 0o402000000001)
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert m.ac[1] & 0o777777 == int(ip.gval("OUTCHAN").nth(14).value)


def test_rcpos_refuses_the_echo_area():
    """val 2 is the ECHO AREA cursor, which SCML sets up and this machine has
    not got.  An invented zero would read as "at home"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RCPOS"))
    m.wr(102, 0o000000000002)
    m.wr(103, 0o002000000001)
    m.wr(104, 0o402000000003)  # a second value wanted
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


# -- OPEN -------------------------------------------------------------------


def _open_block(m, at, ctl, num, dev, fn1, fn2, sname=None, scratch=0o7200):
    """[SETZ ? SIXBIT/OPEN/ ? CTLI cbits ? <chan> ? <dev> ? <fn1> ? <fn2>
    ? (<sname>)] -- every name arg an ADDRESS holding a SIXBIT word."""
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word("OPEN"))
    n = at + 2
    m.wr(n, 0o005000000000 | ctl)
    n += 1
    m.wr(scratch, num)
    m.wr(n, scratch)
    n += 1
    vals = [dev, fn1, fn2] + ([sname] if sname is not None else [])
    for i, v in enumerate(vals):
        m.wr(scratch + 1 + i, _sixbit_word(v))
        m.wr(n, scratch + 1 + i)
        n += 1
    m.wr(n - 1, m.rd(n - 1) | 0o400000000000)  # LAST


def _open_root(tmp_path, text="hello world\n"):
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    (tmp_path / "mydir").mkdir()
    (tmp_path / "mydir" / "foo.bar").write_text(text)
    m = Machine()
    m._interp = ip
    return ip, m


def test_open_opens_on_the_channel_number_the_caller_names(tmp_path):
    """ITS opens on the channel the CALLER names; pymdl's own OPEN hands out
    the next free one, so slot 1 is set to the requested number -- which is
    what every later IOT, CLOSE, FILLEN and CORBLK looks it up by."""
    from pymdl.pdp10_its import _its_call, _its_channel

    ip, m = _open_root(tmp_path)
    m.pc = 200
    _open_block(m, 100, 0, 3, "DSK", "FOO", "BAR", "MYDIR")
    _its_call(m, 100)
    assert m.pc == 201
    ch = _its_channel(m, 3)
    assert ch is not None
    assert unparse(ch.nth(1)) == "3"
    assert unparse(ch.nth(3)) == '"FOO"'
    assert unparse(ch.nth(4)) == '"BAR"'


@pytest.mark.parametrize(
    "ctl,mode", [(0, '"READ"'), (0o4, '"READB"'), (0o1, '"PRINT"'), (0o5, '"PRINTB"')]
)
def test_open_control_bits_choose_the_mode(tmp_path, ctl, mode):
    """1.1 is 0=read 1=write, 1.3 is 0=ascii 1=image."""
    from pymdl.pdp10_its import _its_call, _its_channel

    ip, m = _open_root(tmp_path)
    _open_block(m, 100, ctl, 3, "DSK", "FOO", "BAR", "MYDIR")
    _its_call(m, 100)
    assert unparse(_its_channel(m, 3).nth(2)) == mode


def test_open_then_iot_reads_the_file(tmp_path):
    """The two together: the channel number OPEN was given is the one IOT
    finds."""
    from pymdl.pdp10_its import _its_call

    ip, m = _open_root(tmp_path)
    _open_block(m, 100, 0, 3, "DSK", "FOO", "BAR", "MYDIR")
    _its_call(m, 100)
    m.ac[2] = 3
    _iot_block(m, 300, 2)
    got = ""
    for _ in range(5):
        _its_call(m, 300)
        got += chr(m.rd(_IOT_LOC))
    assert got == "hello"


def test_open_of_a_missing_file_does_not_skip(tmp_path):
    from pymdl.pdp10_its import _its_call

    ip, m = _open_root(tmp_path)
    m.pc = 200
    _open_block(m, 100, 0, 6, "DSK", "NOPE", "BAR", "MYDIR")
    _its_call(m, 100)
    assert m.pc == 200


def test_open_over_a_live_channel_closes_it_first(tmp_path):
    """Two channels claiming one number would make every later lookup
    ambiguous."""
    from pymdl.pdp10_its import _its_call, _its_channel

    ip, m = _open_root(tmp_path)
    _open_block(m, 100, 0, 3, "DSK", "FOO", "BAR", "MYDIR")
    _its_call(m, 100)
    first = _its_channel(m, 3)
    _open_block(m, 100, 0, 3, "DSK", "FOO", "BAR", "MYDIR")
    _its_call(m, 100)
    second = _its_channel(m, 3)
    assert second is not first
    assert not any(x is first for x in getattr(ip, "_channels", []))


def test_open_defaults_the_sname(tmp_path):
    """ "If not present, defaults to executing job's current sname"."""
    from pymdl.pdp10_its import _its_call

    ip, m = _open_root(tmp_path)
    pymdl.evaluate_str('<SNAME "MYDIR">', ip)
    m.pc = 200
    _open_block(m, 100, 0, 3, "DSK", "FOO", "BAR")  # no 5th argument
    _its_call(m, 100)
    assert m.pc == 201


# -- the terminal family ----------------------------------------------------


def _tty_block(m, at, name, arg_acs, ret_acs=()):
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word(name))
    n = at + 2
    for a in arg_acs:
        m.wr(n, a)
        n += 1
    for i, ac in enumerate(ret_acs):
        last = 0o400000000000 if i == len(ret_acs) - 1 else 0
        m.wr(n, last | 0o002000000000 | ac)
        n += 1
    if not ret_acs:
        m.wr(n - 1, m.rd(n - 1) | 0o400000000000)


def _tty_session():
    import io as _io

    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ip.gval("OUTCHAN").nth(1).value)
    return ip, m


def test_cnsget_returns_the_real_screen_size():
    """vals 1 and 2 are the vertical and horizontal screen size, which MDL
    already keeps on the channel: slot 15 lines-per-page, slot 13 line
    length."""
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    _tty_block(m, 100, "CNSGET", [2], [1, 3, 4, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    ch = ip.gval("OUTCHAN")
    assert m.ac[1] == int(ch.nth(15).value)
    assert m.ac[3] == int(ch.nth(13).value)


def test_cnsget_answers_ttyopt_as_one_coherent_terminal():
    """val 5 is TTYOPT, and it must describe the SAME terminal as val 3.

    MDL's own screen package reads both off one uvector (MPROG;SCR: THEIGHT
    <1 .CUV>, TWIDTH <2 .CUV>, TERM-MOVE? <ANDB <5 ...> ,TOERS>), so this is
    one caller, not two -- answering 24x80 with TCTYP %TNPRT and a TTYOPT
    claiming erase would be describing an 80-column printing terminal that can
    selectively erase, which is not a machine.

    The assertion is the COHERENCE, not the choice: a %TNPRT console must
    advertise no screen capabilities at all.  Choosing a glass tty later stays
    legal, and this test says the two answers have to move together.
    """
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    _tty_block(m, 100, "CNSGET", [2], [1, 3, 4, 5, 6])
    m.ac[6] = 0o777777777777  # so "answered 0" cannot pass for "not answered"
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    tctyp, ttyopt = m.ac[4], m.ac[6]
    assert ttyopt != 0o777777777777, "val 5 (TTYOPT) was never answered"
    if tctyp == 0:  # %TNPRT, a printing terminal
        assert ttyopt == 0, "TCTYP says printing terminal, TTYOPT claims capabilities: %o" % ttyopt


def test_cnsset_changes_the_screen_size_and_skips_negatives():
    """ "negative => no change"."""
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    ch = ip.gval("OUTCHAN")
    was_h = int(ch.nth(13).value)
    m.ac[5] = 40  # vertical
    m.ac[6] = (1 << 36) - 1  # horizontal: -1, no change
    _tty_block(m, 100, "CNSSET", [2, 5, 6])
    _its_call(m, 100)
    assert int(ch.nth(15).value) == 40
    assert int(ch.nth(13).value) == was_h


def test_ttyget_and_ttyset_round_trip():
    """MPROG;TTY reads the three words, changes some and writes them back --
    the round trip is the observable the era code depends on."""
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    m.ac[5], m.ac[6] = 0o123456, 0o765432
    _tty_block(m, 100, "TTYSET", [2, 5, 6])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    _tty_block(m, 300, "TTYGET", [2], [1, 3, 4])
    _its_call(m, 300)
    assert m.ac[1] == 0o123456
    assert m.ac[3] == 0o765432


def test_ttyset_may_not_alter_the_protected_bits():
    """ "%TSFRE, %TSHDX, %TSLCZ, and %TSCNS may not be altered, nor may the
    RH" -- so a caller writing all ones gets everything else and not those."""
    from pymdl.pdp10_its import _TS_CNS, _TS_PROTECTED, _its_call

    ip, m = _tty_session()
    _tty_block(m, 300, "TTYGET", [2], [1, 3, 4])
    _its_call(m, 300)
    before = m.ac[4]
    assert before & _TS_CNS  # it is a console
    m.ac[5] = m.ac[6] = 0
    m.ac[7] = (1 << 36) - 1  # ask for every bit
    _tty_block(m, 100, "TTYSET", [2, 5, 6, 7])
    _its_call(m, 100)
    _its_call(m, 300)
    assert m.ac[4] & _TS_PROTECTED == before & _TS_PROTECTED
    assert m.ac[4] & ~_TS_PROTECTED == ((1 << 36) - 1) & ~_TS_PROTECTED


def test_ttyget_refuses_the_variables_the_document_disowns():
    """vals 4 and 5 are TTYTYP and TCTYP, which _calls.127 itself says
    "probably should not be depended upon"."""
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    _tty_block(m, 300, "TTYGET", [2], [1, 3, 4, 5])
    m.pc = 200
    _its_call(m, 300)
    assert m.pc == 200


def test_scml_accepts_no_echo_area_and_refuses_one():
    """ "If zero, no echo area" is the truth on a printing terminal, so it
    succeeds; setting one up cannot be done here.  RCPOS's val 2 gives the
    same answer, and the two would be inconsistent if this one pretended."""
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    m.ac[5] = 0
    _tty_block(m, 100, "SCML", [2, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    m.ac[5] = 4
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


@pytest.mark.parametrize("call", ["TTYGET", "CNSGET"])
def test_a_tty_call_on_a_file_channel_is_the_wrong_device(tmp_path, call):
    """_calls.127: error 34, WRONG TYPE DEVICE."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "x")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _tty_block(m, 100, call, [2], [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


# -- the job and disk-demon family ------------------------------------------


def _call(m, at, name, arg_words, ret_acs=()):
    m.wr(at, 0o400000000000)
    m.wr(at + 1, _sixbit_word(name))
    n = at + 2
    for w in arg_words:
        m.wr(n, w)
        n += 1
    for i, ac in enumerate(ret_acs):
        last = 0o400000000000 if i == len(ret_acs) - 1 else 0
        m.wr(n, last | 0o002000000000 | ac)
        n += 1
    if not ret_acs:
        m.wr(n - 1, m.rd(n - 1) | 0o400000000000)


def test_sstatu_answers_what_is_actually_true_here():
    """val 1 "-1 if the system does not intend to go down", val 2 non-zero if
    being debugged, val 3 logged-in trees, val 4 memory errors.  None of these
    is a placeholder -- they are this engine's real answers."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    _call(m, 100, "SSTATU", [], [1, 2, 3, 4, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert m.ac[1] == (1 << 36) - 1  # -1: not going down
    assert m.ac[2] == 0  # not being debugged
    assert m.ac[3] == 1  # one job tree
    assert m.ac[4] == 0  # no memory errors
    assert m.ac[5] >= 0  # uptime in thirtieths


def test_sstatu_refuses_the_machine_identity():
    """vals 6-8 are the machine's SIXBIT name (AI, ML, MC, MD, MX …), the
    system version and the free job slots.  This is not one of those machines
    and has no job slots, so the answer is not picked from the list."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    _call(m, 100, "SSTATU", [], [1, 2, 3, 4, 5, 6])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_login_changes_uname_and_xuname():
    """ "The uname for the job tree is changed from ___nnn" -- and the uname is
    MDL's own <UNAME>, so this is real state, not bookkeeping."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.wr(0o7100, _sixbit_word("KISSEB"))
    _call(m, 100, "LOGIN", [0o7100])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert unparse(pymdl.evaluate_str("<UNAME>", ip)) == '"KISSEB"'
    assert unparse(pymdl.evaluate_str("<XUNAME>", ip)) == '"KISSEB"'


@pytest.mark.parametrize("word", [0, (1 << 36) - 1])
def test_login_refuses_the_illegal_names(word):
    """ " " (0) and "___xxx" (-1 in left half) are illegal"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.wr(0o7100, word)
    _call(m, 100, "LOGIN", [0o7100])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_pgwrit_succeeds_because_there_is_no_disk_copy():
    """ "The disk copy of the specified page is brought up to date."  There is
    no disk behind this core, so the postcondition holds when asked."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.wr(0o7101, 5)
    _call(m, 100, "PGWRIT", [0o7101])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201


def test_pgwrit_range_checks_the_page():
    """ "a number from 0 to 377"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    m = Machine()
    m._interp = ip
    m.wr(0o7101, 0o400)
    _call(m, 100, "PGWRIT", [0o7101])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_the_dump_bit_round_trips(tmp_path):
    """The magtape backup system's per-file bit.  Nothing here writes tapes,
    so it starts 0 -- a file this engine just made has not been backed up --
    and reads back what SDMPBT set."""
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "x")
    m = Machine()
    m._interp = ip
    m.wr(0o7102, int(ch.nth(1).value))
    _call(m, 100, "RDMPBT", [0o7102], [1])
    _its_call(m, 100)
    assert m.ac[1] == 0
    m.wr(0o7103, 1)
    _call(m, 300, "SDMPBT", [0o7102, 0o7103])
    _its_call(m, 300)
    _its_call(m, 100)
    assert m.ac[1] == 1


def test_demon_status_round_trips_by_name_and_by_index():
    """RDDMST answers "if arg 1 was the sixbit name, the user index; if it was
    the user index, the sixbit name"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    ip.daemons = {"MAILER": lambda i, n: None, "ZORK": lambda i, n: None}
    m = Machine()
    m._interp = ip
    m.wr(0o7104, _sixbit_word("MAILER"))
    m.wr(0o7105, (3 << 18) | 7)  # interval 3, 7 pending
    _call(m, 100, "STDMST", [0o7104, 0o7105])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    _call(m, 300, "RDDMST", [0o7104], [1, 2, 3])
    _its_call(m, 300)
    assert m.ac[1] == 1  # MAILER sorts first
    assert m.ac[2] >> 18 == 3
    assert m.ac[2] & 0o777777 == 7
    m.wr(0o7104, 1)  # now ask by index
    _call(m, 300, "RDDMST", [0o7104], [1, 2, 3])
    _its_call(m, 300)
    assert _unsixbit(m.ac[1]).rstrip() == "MAILER"


def test_stdmst_flushes_on_a_negative_argument():
    """ "If negative, flush all requests for the specified demon"."""
    from pymdl.pdp10_its import _its_call

    ip = pymdl.new_interpreter()
    ip.daemons = {"MAILER": lambda i, n: None}
    m = Machine()
    m._interp = ip
    m.wr(0o7104, _sixbit_word("MAILER"))
    m.wr(0o7105, (3 << 18) | 7)
    _call(m, 100, "STDMST", [0o7104, 0o7105])
    _its_call(m, 100)
    m.wr(0o7105, (1 << 36) - 1)  # -1
    _its_call(m, 100)
    _call(m, 300, "RDDMST", [0o7104], [1, 2, 3])
    _its_call(m, 300)
    assert m.ac[2] == 0


def test_load_is_the_one_that_still_stops():
    """LOAD reads an SBLK or PDUMP image into a job's ADDRESS SPACE.  This
    engine's address space is Python objects and it has no inferior jobs, so
    there is nothing for the image to be loaded into."""
    from pymdl.pdp10_its import _ITS_CALLS, _its_call

    assert "LOAD" not in _ITS_CALLS
    m = Machine()
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("LOAD"))
    m.wr(102, 0o401000000000)
    with pytest.raises(MDLError) as e:
        _its_call(m, 100)
    assert "LOAD" in str(e.value)


def test_a_console_line_reader_finds_its_carriage_return():
    """MIDAS's line-read loop in miniature, against the console through IOT.

    A real ITS terminal sends CR (015) for Return and nothing on ITS watches
    for LF; MIDAS's line reader tests for ^M.  Before the console boundary
    translated, this program HUNG: _read_char's bare-TTY fallthrough is an
    endless "\\n" stub, so it saw 012 forever and the typed text never arrived
    at all -- the chars it recorded were [0o12], not "hello".  apsim hit the
    identical hang with real MIDAS (`ts hello_hello`, waiting forever) and
    fixed it the same way, an LF->CR translation at the console boundary and
    nowhere else.  File channels stay untranslated: the compiler gates read
    their sources through IOT, and translating those would corrupt them.

    The loop is the witness, not a convenience: a single-IOT test would pass
    with any terminator by asserting whatever arrived, where a program that
    LOOPS UNTIL ^M distinguishes "translated" from "hung" by terminating.
    """
    from pymdl.env import MDLError
    from pymdl.pdp10_its import _its_call

    ip, m = _tty_session()
    ip.input_lines = ["hello"]
    ip._tyi_chars = ""
    m.budget = 400
    m.ac[2] = 2  # INCHAN's channel number
    m.wr(0o100, 0o400000000000)
    m.wr(0o101, _sixbit_word("IOT"))
    m.wr(0o102, 2)
    m.wr(0o103, 0o400000000000 | 0o300)
    m.uuo = lambda mach, op, ac, e: _its_call(mach, e)
    prog = (
        (0o043 << 27) | 0o100,  # .CALL IOT (skips on success)
        (0o254 << 27) | 0o1001,  # error return: spin here
        (0o200 << 27) | (1 << 23) | 0o300,  # MOVE 1,300
        (0o302 << 27) | (1 << 23) | 0o15,  # CAIE 1,^M
        (0o254 << 27) | 0o1000,  # not yet: read another
        (0o254 << 27) | 0o1005,  # found: spin here (the halt)
    )
    for i, w in enumerate(prog):
        m.wr(0o1000 + i, w)
    m.pc = 0o1000
    seen = []
    try:
        while m.pc != 0o1005:
            before = m.pc
            m.step()
            if before == 0o1002:
                seen.append(m.ac[1] & 0o177)
    except MDLError:
        pytest.fail(
            "the line reader hung: it saw %s and never ^M" % [oct(c) for c in sorted(set(seen))]
        )
    assert "".join(chr(c) for c in seen[:-1]) == "hello", (
        "the typed text arrives ahead of the Return"
    )
    assert seen[-1] == 0o15, "and the Return arrives as CR"


def test_file_channels_through_iot_stay_untranslated(tmp_path):
    """The LF->CR translation is the CONSOLE boundary's, not IOT's.

    A file read through IOT must deliver its bytes exactly -- the era compiler
    reads sources this way, and 012 in a file is data.
    """
    from pymdl.pdp10_its import _its_call

    ip, ch = _text_channel(tmp_path, "a\nb")
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(0o100, 0o400000000000)
    m.wr(0o101, _sixbit_word("IOT"))
    m.wr(0o102, 2)
    m.wr(0o103, 0o400000000000 | 0o300)
    got = []
    for _ in range(3):
        m.pc = 0o1001
        _its_call(m, 0o100)
        got.append(m.rd(0o300) & 0o177)
    assert got == [ord("a"), 0o12, ord("b")], "file bytes exact, LF included"
