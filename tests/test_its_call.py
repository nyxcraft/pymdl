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

import pymdl
from pymdl.printer import unparse
from pymdl.pdp10 import (Machine, _CallArg, _call_args, _its_corblk,
                         ITS_PAGE, ITS_PAGES)
from pymdl.env import MDLError

_CORBLK_NBIN = os.path.expanduser(
    "~/mdl-1971-1987/mdl/9006255/mbprog/corblk.nbin")


# -- argument words ---------------------------------------------------------

def test_cimm_argument_carries_its_value_in_the_right_half():
    m = Machine()
    a = _CallArg(m, 0o001000777777)              # CIMM, -1
    assert a.addr is None
    assert a.value(m) == 0o777777
    assert a.signed(m) == -1                     # %JSELF==,,-1


def test_indexed_argument_is_an_address_to_fetch_through():
    m = Machine()
    m.ac[0o11] = 0o400000                        # AB
    m.wr(0o400001, 0o123456)
    a = _CallArg(m, 0o000011000001)              # 1(AB), no CIMM
    assert a.addr == 0o400001
    assert a.value(m) == 0o123456


def test_the_last_flag_ends_the_argument_list():
    m = Machine()
    m.wr(100, 0o400000000000)                    # block header
    m.wr(101, 0)                                 # (name)
    m.wr(102, 0o001000000001)
    m.wr(103, 0o401000000002)                    # LAST
    m.wr(104, 0o001000000003)                    # past the end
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
    m.wr(120 * ITS_PAGE + 7, 0o777)              # ITS maps one physical page
    assert m.rd(100 * ITS_PAGE + 7) == 0o777     # into both names


def test_jsnew_over_a_shared_page_replaces_it():
    """core.83 NCORB5: "JUST REPLACE WITH FRESH PAGE"."""
    m = Machine()
    m.wr(100 * ITS_PAGE + 7, 0o123456)
    m.wr(120 * ITS_PAGE + 7, 0o444)              # what 120 held BEFORE it was
    _corblk(m, 0o200000, -1, 120, -1, 100)       # aliased must not come back
    assert _corblk(m, 0o200000, -1, 120, -5, 0) is True
    assert m.rd(120 * ITS_PAGE + 7) == 0         # fresh, not 444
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
    assert m.rd(150 * ITS_PAGE) == 0o321         # still there
    assert 150 in m.shared
    _corblk(m, 0o200000, -1, 150, -5, 0)         # now the fresh page is fresh
    assert m.rd(150 * ITS_PAGE) == 0


def test_block_mode_repeats_and_writes_both_page_numbers_back():
    """core.83 NCORX: ADD C,[1,,1] / ADDI E,1, written back through SRN3 and
    SRN4 -- the 5th argument "ONLY IF WAS GIVEN"."""
    m = Machine()
    for k in range(3):
        m.wr((100 + k) * ITS_PAGE + 5, 0o700 + k)
    m.ac[0o11] = 0o1000                          # AB
    m.wr(0o1000, 0o200000)                       # mode
    m.wr(0o1001, 0o777777777777)                 # into: self (a FETCHED word
                                                 # carries all 36 bits)
    m.wr(0o1002, (0o777775 << 18) | 120)         # -3,,120 -- three pages
    m.wr(0o1003, 0o777777777777)                 # from: self
    m.wr(0o1004, 100)                            # from page
    args = [_CallArg(m, 0o000011000000), _CallArg(m, 0o000011000001),
            _CallArg(m, 0o000011000002), _CallArg(m, 0o000011000003),
            _CallArg(m, 0o400011000004)]
    assert _its_corblk(m, args) is True
    for k in range(3):
        assert m.rd((120 + k) * ITS_PAGE + 5) == 0o700 + k
    assert m.rd(0o1002) & 0o777777 == 120 + 3    # both incremented in place
    assert m.rd(0o1004) == 100 + 3


def test_a_page_number_wider_than_the_address_space_still_succeeds():
    """Measured on the 55 (2026-08-18): <CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1
    300> answers 307200 -- 300 LSH 10 -- so CORBLK does not bounds-check the
    page number, and the MDL survives the call.  Only the return value is
    measured; the page the operation lands on is the one an 18-bit address
    decomposes to."""
    m = Machine()
    m.wr((300 & (ITS_PAGES - 1)) * ITS_PAGE + 2, 0o606)
    assert _corblk(m, 0, -1, 300, -1, 300) is True
    assert m.rd((300 & (ITS_PAGES - 1)) * ITS_PAGE + 2) == 0


@pytest.mark.parametrize("spec", [-3, -4])
def test_the_job_specs_core_83_calls_invalid_fail(spec):
    """%JSNUL and %JSALL are documented "NOT VALID FOR CORBLK"."""
    m = Machine()
    assert _corblk(m, 0o200000, -1, 100, spec, 101) is False


def test_an_unbridged_source_names_itself():
    m = Machine()
    with pytest.raises(MDLError) as e:
        _corblk(m, 0o200000, -1, 100, 5, 101)
    assert "CORBLK" in str(e.value)
    assert "job/channel 5" in str(e.value)


def test_an_unbridged_call_names_itself():
    """The other 23 names tools/probes/callscan.py finds in the corpus still
    stop -- with the call named, which is the point."""
    from pymdl.pdp10 import _its_call
    m = Machine()
    m.wr(100, 0o400000000000)
    m.wr(101, 0o515764000000)                    # SIXBIT/IOT/
    m.wr(102, 0o401000000000)
    with pytest.raises(MDLError) as e:
        _its_call(m, 100)
    assert "IOT" in str(e.value)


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
    m.wr(at + 2, 0o200000000000 | arg)           # contents of that AC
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
    from pymdl.pdp10 import _its_call
    ip, ch = _text_channel(tmp_path, "hello world\n")     # 12 chars -> 15
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    _fillen_block(m, 100, 3, [1, 2])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201                           # ITS skips on success
    assert m.ac[1] == 15
    assert m.ac[2] == 7


def test_fillen_on_an_unopen_channel_does_not_skip(tmp_path):
    """NFILLEN's OPNL34 arm -- the caller's failure path runs."""
    from pymdl.pdp10 import _its_call
    ip, ch = _text_channel(tmp_path, "xyz")
    m = Machine()
    m._interp = ip
    m.ac[3] = 999                                # no such channel
    _fillen_block(m, 100, 3, [1])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200                           # no skip


def test_fillen_delivers_only_as_many_values_as_asked_for(tmp_path):
    """MBPROG;HOSTS writes ONE CRET and must not have vals 2-4 scribbled
    into whatever follows."""
    from pymdl.pdp10 import _its_call
    ip, ch = _text_channel(tmp_path, "abcde")
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    m.ac[2] = 0o123456
    _fillen_block(m, 100, 3, [1])                # only val 1
    _its_call(m, 100)
    assert m.ac[1] == 5
    assert m.ac[2] == 0o123456                   # untouched


def test_a_channel_number_finds_its_channel(tmp_path):
    from pymdl.pdp10 import _its_channel
    ip, ch = _text_channel(tmp_path, "q")
    m = Machine()
    m._interp = ip
    assert _its_channel(m, int(ch.nth(1).value)) is ch
    assert _its_channel(m, int(ip.gval("OUTCHAN").nth(1).value)) is \
        ip.gval("OUTCHAN")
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
    from pymdl.pdp10 import _its_call, _date_word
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


def test_rfdate_on_an_unopen_channel_does_not_skip(tmp_path):
    from pymdl.pdp10 import _its_call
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
    from pymdl.pdp10 import _its_call
    ip, ch = _text_channel(tmp_path, "hello world\n")
    m = Machine()
    m._interp = ip
    m.ac[3] = int(ch.nth(1).value)
    m.ac[4] = 6
    _block(m, 300, "ACCESS", [3, 4], [])
    m.pc = 400
    _its_call(m, 300)
    assert m.pc == 401
    pymdl.evaluate_str('<SETG S <ISTRING 5>>', ip)
    pymdl.evaluate_str('<READSTRING ,S ,CH>', ip)
    assert unparse(pymdl.evaluate_str(',S', ip)) == '"world"'


def test_access_on_an_unopen_channel_does_not_skip(tmp_path):
    """Its documented error 14 is BAD CHANNEL NUMBER."""
    from pymdl.pdp10 import _its_call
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
    m.wr(at + 2, chan_ac)                        # a plain address: that AC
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
    from pymdl.pdp10 import _its_call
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
    from pymdl.pdp10 import _its_call
    ip, _ch = _its_named_channel(tmp_path)
    p = tmp_path / "mydir" / "foo.bar"
    ch2 = pymdl.evaluate_str('<OPEN "READ" "%s">' % p, ip)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch2.nth(1).value)
    _rfname_block(m, 100, 2, [1, 3, 4, 5])
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200                           # no skip


def test_rfname_refuses_to_invent_the_open_mode(tmp_path):
    """val 5 is "the mode in which the channel is open" -- an ITS open-mode
    word this machine has no faithful value for."""
    from pymdl.pdp10 import _its_call
    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    _rfname_block(m, 100, 2, [1, 3, 4, 5])       # four values: fine
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    _rfname_block(m, 100, 2, [1, 3, 4, 5, 6])    # a fifth: refused
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 200


def test_rfname_takes_an_optional_leading_job_argument(tmp_path):
    """"arg 1 <JOB> ... (OPTIONAL) If omitted, self is assumed" -- told apart
    from a channel number by shape, a job spec being negative or carrying
    %JSNUM's 400000."""
    from pymdl.pdp10 import _its_call
    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RFNAME"))
    m.wr(102, 0o001000777777)                    # CIMM %JSELF
    m.wr(103, 0o000000000002)                    # then the channel
    m.wr(104, 0o402000000001)                    # LAST, CRET -> val 1
    m.pc = 200
    _its_call(m, 100)
    assert m.pc == 201
    assert _unsixbit(m.ac[1]).rstrip() == "DSK"


def test_rfname_for_another_job_names_itself(tmp_path):
    from pymdl.pdp10 import _its_call
    ip, ch = _its_named_channel(tmp_path)
    m = Machine()
    m._interp = ip
    m.ac[2] = int(ch.nth(1).value)
    m.wr(100, 0o400000000000)
    m.wr(101, _sixbit_word("RFNAME"))
    m.wr(102, 0o001000400007)                    # CIMM %JSNUM + job 7
    m.wr(103, 0o000000000002)
    m.wr(104, 0o402000000001)
    with pytest.raises(MDLError) as e:
        _its_call(m, 100)
    assert "RFNAME" in str(e.value)


# -- end to end through the era's own RSUBR ---------------------------------

@pytest.mark.skipif(not os.path.exists(_CORBLK_NBIN), reason="corpus absent")
def test_the_era_core_block_rsubr_maps_a_page():
    """MPROG;CORBLK's CORE-BLOCK: *CALL CORE / JRST FAIL, then MOVE B,(AB)5 /
    LSH B,10 -- the mapped page's ADDRESS on success, #FALSE on failure.  Its
    block passes every argument as 1(AB)..11(AB), so this only works once the
    bridge resolves an effective address.

    Both answers are the 55's own, measured 2026-08-18."""
    ip = pymdl.new_interpreter()
    ip._file_root = os.path.dirname(os.path.dirname(_CORBLK_NBIN))
    pymdl.evaluate_str('<FLOAD "%s">' % _CORBLK_NBIN, ip)
    got = unparse(pymdl.evaluate_str(
        '<CORE-BLOCK <CHTYPE *200000* WORD> -1 200 -1 200>', ip))
    assert got == str(200 * ITS_PAGE)
    wide = unparse(pymdl.evaluate_str(
        '<CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1 300>', ip))
    assert wide == str(300 * ITS_PAGE)           # 307200, as the 55 answers
    bad = unparse(pymdl.evaluate_str(
        '<CORE-BLOCK <CHTYPE *200000* WORD> -1 100 -3 101>', ip))
    assert bad == "(0)"                          # %JSNUL -> the FAIL arm
