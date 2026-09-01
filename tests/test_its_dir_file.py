"""ITS's directory-as-a-file: `<OPEN "READ" ".FILE." "(DIR)" "DSK" dir>`.

`.FILE. (DIR)` is a pseudo-file ITS generates rather than a file on disk: the
open succeeds exactly when the DIRECTORY exists, and that is how an era
program asks "is there such a directory?".  pymdl serves an ITS universe, so
resolving that name to a host path -- and answering "file not found" for every
directory that does exist -- was the file layer not keeping the promise the
rest of the interpreter makes.

Verified from ITS source (~/its/src/system), not from description:

  ts3tty.402:1536  FLDRCK compares BOTH names, SIXBIT /.FILE./ and /(DIR)/
  disk.1228:385    the DSK device calls that SAME routine, requires a normal
                   READ (JUMPN W,QPNL11 / JUMPL D,QPNL11), and serves the user
                   directory (QLISTF, which is referenced there and defined
                   nowhere in the kernel sources -- the FORMAT comes from a
                   READER of the block instead, clib/c10fd.c)
  disk.1228:372    MFDCK does the same for M.F.D. (FILE), the MASTER directory
  salv.317:6117    the salvager opens DSK: .FILE. (DIR) and reads words from it

The CONTENTS are the directory's entries, in ITS's own format -- taken from
ITS's C library, ~/its/src/clib/c10fd.c, whose directory reader IS the
specification (DIRSIZ 02000, ENTSIZ 5, the count derived from word 1).  What
is real: the two names, and the date as the host mtime in the encoding CRDATE
already uses.  What is not: UNRNDM is zero (nothing is a link or locked, so
nothing is skipped) and UNREF is left zero rather than inventing an author or
a byte size.
"""

import pymdl
from pymdl import types as T


def _ip(root, os_name="ITS"):
    ip = pymdl.new_interpreter()
    ip._file_root = str(root)
    ip.os_name = os_name
    return ip


def _ev(ip, s):
    return pymdl.evaluate_str(s, ip)


def test_an_existing_directory_opens_and_a_missing_one_does_not(tmp_path):
    """The whole point: openability IS the existence answer."""
    (tmp_path / "mydir").mkdir()
    ip = _ip(tmp_path)
    ch = _ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "MYDIR">')
    assert ch.type_name == "CHANNEL"
    missing = _ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "NOSUCH">')
    assert T.is_false(missing)


def test_the_directory_probe_beats_the_host_path_resolution(tmp_path):
    """The regression this fixes.  There is no host file called ".file. (dir)"
    in the directory, so ordinary name resolution answers FALSE -- which is
    the wrong answer for a directory that plainly exists.  Pinned by creating
    the directory with a file in it, so nothing about the directory is empty
    or unusual."""
    (tmp_path / "mydir").mkdir()
    (tmp_path / "mydir" / "foo.mud").write_text("<>")
    ip = _ip(tmp_path)
    assert not (tmp_path / "mydir" / ".file. (dir)").exists()
    assert _ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "MYDIR">').type_name == "CHANNEL"


def test_the_single_filespec_form_reaches_it_too(tmp_path):
    """ch11.2.1's other OPEN form -- one STRING in ITS syntax."""
    (tmp_path / "mydir").mkdir()
    ip = _ip(tmp_path)
    assert _ev(ip, '<OPEN "READ" "DSK:MYDIR;.FILE. (DIR)">').type_name == "CHANNEL"


def test_the_master_file_directory_opens_as_the_root(tmp_path):
    """disk.1228:372's MFDCK: M.F.D. (FILE) is the same convention for the
    MASTER file directory, which here is the file root itself."""
    ip = _ip(tmp_path)
    assert _ev(ip, '<OPEN "READ" "M.F.D." "(FILE)" "DSK">').type_name == "CHANNEL"


def test_the_mfd_lists_directories_and_is_walked_by_rdmfd(tmp_path):
    """The MFD is NOT shaped like a user directory, and c10fd.c's reader for
    it says so -- `rdmfd` keeps EVERY NON-ZERO WORD from the offset as a name:

        p = v+v[1];  q = v;
        while (p<e) if (x = *p++) *q++ = x;

    Walked here in exactly those steps.  It must list the DIRECTORIES, not
    the files beside them."""
    from pymdl import its36

    for d in ("alpha", "beta", "gamma"):
        (tmp_path / d).mkdir()
    (tmp_path / "loose.mud").write_text("<>")  # a FILE in the root: not an entry
    ip = _ip(tmp_path)
    ip.setg("CH", _ev(ip, '<OPEN "READ" "M.F.D." "(FILE)" "DSK">'))
    n = _ev(ip, "<READB <SETG BUF <IUVECTOR 1024 0>> ,CH>")
    v = [w.value & ((1 << 36) - 1) for w in ip.gval("BUF").items]
    got, p = [], v[1]
    while p < n.value:
        x = v[p]
        p += 1
        if x:
            got.append(its36.sixbit_word(x).rstrip())
    assert got == ["ALPHA", "BETA", "GAMMA"]
    # the same outside-the-format cross-check: the offset arithmetic, the
    # count of non-zero words, and the host's own directory count must be one
    # number.  Three ways of asking, none of them the builder's own.
    host = len([e for e in tmp_path.iterdir() if e.is_dir()])
    assert (1024 - v[1]) // 2 == len(got) == host


def test_nothing_but_names_is_non_zero_in_the_mfd(tmp_path):
    """The bug this pins, which shipped in 124da36 and was caught by a peer
    citing rdmfd rather than by any test here.  The MFD was served with the
    five-word USER-directory entry, whose UNDATE is non-zero -- so rdmfd,
    which treats every non-zero word as a name, would have reported each
    file's DATE as the name of a directory.

    Serving the two formats from one builder is the mistake; this asserts the
    contract that makes them different, so they cannot be merged back."""
    for d in ("alpha", "beta"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "f.mud").write_text("<>")  # give the dirs real mtimes
    ip = _ip(tmp_path)
    ip.setg("CH", _ev(ip, '<OPEN "READ" "M.F.D." "(FILE)" "DSK">'))
    n = _ev(ip, "<READB <SETG BUF <IUVECTOR 1024 0>> ,CH>")
    v = [w.value & ((1 << 36) - 1) for w in ip.gval("BUF").items]
    nonzero = [v[p] for p in range(v[1], n.value) if v[p]]
    assert len(nonzero) == 2  # exactly the two names, no dates, no counts


def test_a_write_open_of_the_directory_fails(tmp_path):
    """disk.1228 errors to QPNL11 unless the open is a NORMAL READ, so a PRINT
    open of the pseudo-file is not a way to write a directory."""
    (tmp_path / "mydir").mkdir()
    ip = _ip(tmp_path)
    assert T.is_false(_ev(ip, '<OPEN "PRINT" ".FILE." "(DIR)" "DSK" "MYDIR">'))


def test_the_sixbit_encoder_reproduces_its_own_constants():
    """The encoder checked against ITS rather than against itself: c10fd.c
    spells both reserved names as literal octal, so packing them here has one
    right answer and it is not ours to choose.

        # define _FILE_  0164651544516     .FILE.
        # define _PDIRP_ 0104451621100     (DIR)
    """
    from pymdl.subrs.channels import _sixbit

    assert _sixbit(".FILE.") == 0o164651544516
    assert _sixbit("(DIR)") == 0o104451621100


def test_the_entries_are_read_the_way_its_own_c_library_reads_them(tmp_path):
    """The whole format, walked exactly as ~/its/src/clib/c10fd.c does:

        sysread (f, buf, DIRSIZ);        one block-mode read
        n = (DIRSIZ - buf[1]) / ENTSIZ;  the count follows from the offset
        p = buf + buf[1];
        n1 = *p++; n2 = *p++; d = *p++ >> 18; p =+ 2;

    Nothing here reads a length pymdl chose: the count comes out of word 1,
    as ITS's own reader derives it."""
    from pymdl import its36

    (tmp_path / "mydir").mkdir()
    for leaf in ("foo.mud", "bar.nbin", "baz"):
        (tmp_path / "mydir" / leaf).write_text("<>")
    ip = _ip(tmp_path)
    ip.setg("CH", _ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "MYDIR">'))
    n = _ev(ip, "<READB <SETG BUF <IUVECTOR 1024 0>> ,CH>")
    assert n.value == 1024  # DIRSIZ, in one block-mode read
    buf = [w.value & ((1 << 36) - 1) for w in ip.gval("BUF").items]
    count = (1024 - buf[1]) // 5
    # cross-check the OFFSET ARITHMETIC against a number from outside the
    # format: how many files the host directory actually holds.  Asserting
    # only the names would miss an off-by-one in word 1 that still happened to
    # spell them; asserting only the count would miss wrong names.  (A peer
    # session measuring the same thing checked the count and not the names,
    # and we each found the other's test was the complement, not the weaker.)
    assert count == len(list((tmp_path / "mydir").iterdir()))
    assert count == 3
    got = []
    p = buf[1]
    for _ in range(count):
        n1, n2, rndm, date, ref = buf[p : p + 5]
        assert rndm >> 18 == 0  # UNRNDM: nothing is a link/locked/backed up,
        assert ref == 0  # so no entry is skipped; UNREF is not invented
        assert date > 0  # UNDATE is the host mtime, ITS-encoded
        got.append((its36.sixbit_word(n1).rstrip(), its36.sixbit_word(n2).rstrip()))
        p += 5
    assert got == [("BAR", "NBIN"), ("BAZ", ""), ("FOO", "MUD")]


def test_a_directory_larger_than_the_block_is_truncated(tmp_path):
    """(DIRSIZ - 2) / ENTSIZ entries is all the format can describe, so a
    bigger directory reports what fits rather than overflowing word 1 into a
    count that would read past the block."""
    (tmp_path / "big").mkdir()
    for i in range(210):  # room is 204
        (tmp_path / "big" / ("f%03d.mud" % i)).write_text("")
    ip = _ip(tmp_path)
    ip.setg("CH", _ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "BIG">'))
    _ev(ip, "<READB <SETG BUF <IUVECTOR 1024 0>> ,CH>")
    buf = [w.value & ((1 << 36) - 1) for w in ip.gval("BUF").items]
    assert buf[1] >= 2
    assert (1024 - buf[1]) // 5 == 204


def test_a_tenex_universe_has_no_such_convention(tmp_path):
    """`.FILE. (DIR)` is ITS's, not Tenex/TOPS-20's, and pymdl is a superset of
    both -- so the switch that already decides the default second name decides
    this too."""
    (tmp_path / "mydir").mkdir()
    ip = _ip(tmp_path, os_name="TENEX")
    assert T.is_false(_ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "MYDIR">'))


def test_no_file_serving_means_no_directories_either(tmp_path):
    """With no file root there is no file system to ask about, so the probe
    answers FALSE rather than inventing a yes."""
    ip = pymdl.new_interpreter()  # no _file_root
    assert T.is_false(_ev(ip, '<OPEN "READ" ".FILE." "(DIR)" "DSK" "MYDIR">'))


def test_ordinary_files_are_untouched(tmp_path):
    """The pseudo-file is decided before host-path resolution, so this pins
    that ordinary opens still resolve and still fail normally."""
    (tmp_path / "mydir").mkdir()
    (tmp_path / "mydir" / "foo.mud").write_text("<>")
    ip = _ip(tmp_path)
    assert _ev(ip, '<OPEN "READ" "FOO" "MUD" "DSK" "MYDIR">').type_name == "CHANNEL"
    assert T.is_false(_ev(ip, '<OPEN "READ" "NOPE" "MUD" "DSK" "MYDIR">'))
