"""OPEN's OS-failure surface.  ch11.2.1: "If the attempted opening of an
operating-system I/O channel fails, OPEN returns #FALSE (reason:string
file-spec:string status:fix)", the reason and status supplied by the
operating system -- never a raised error.  Field report 2026-08-29: the
1977-07 Zork's DO-SCRIPT is <COND (<SET CH <OPEN "PRINT" ...>> ...)
(<TELL "I can't open the script channel.">)>, and a PermissionError raised
out of OPEN made the game's own failure text unreachable."""

import io
import os

import pytest

from pymdl import new_interpreter
from pymdl.eval import evaluate
from pymdl.reader import Reader
from pymdl.repl import prin1_text

needs_perms = pytest.mark.skipif(os.geteuid() == 0, reason="root ignores file modes")


def _ip(root):
    ip = new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(root)
    return ip


def ev(ip, s):
    return prin1_text(ip, evaluate(ip, Reader(s, ip).read()))


def test_missing_read_file_keeps_the_its_fnf_status(tmp_path):
    # regression guard: era code (nlup's HARD-LOCK) tests exactly 0o4000000,
    # so only a true file-not-found may carry it
    ip = _ip(tmp_path)
    assert ev(ip, '<OPEN "READ" "NO SUCH">') == '#FALSE ("FILE NOT FOUND" "DSK:NO SUCH" 1048576)'


@needs_perms
def test_print_open_under_unwritable_root_answers_false(tmp_path):
    ip = _ip(tmp_path)
    tmp_path.chmod(0o555)
    try:
        got = ev(ip, '<OPEN "PRINT" "ZORK" "SCRIPT" "DSK" "___0">')
        assert got == '#FALSE ("PERMISSION DENIED" "DSK:___0;ZORK SCRIPT" 0)'
        # the July game's own guard runs: the COND takes the FALSE leg
        assert (
            ev(
                ip,
                '<COND (<SET CH <OPEN "PRINT" "ZORK" "SCRIPT" "DSK" "___0">> "scripting")'
                ' (T "I can\'t open the script channel.")>',
            )
            == '"I can\'t open the script channel."'
        )
    finally:
        tmp_path.chmod(0o755)


@needs_perms
def test_print_open_into_existing_unwritable_dir_answers_false(tmp_path):
    # the directory exists but cannot take the file: the era OS fails the OPEN
    # itself, not the CLOSE-time flush
    d = tmp_path / "___0"
    d.mkdir()
    d.chmod(0o555)
    ip = _ip(tmp_path)
    try:
        got = ev(ip, '<OPEN "PRINT" "ZORK" "SCRIPT" "DSK" "___0">')
        assert got == '#FALSE ("PERMISSION DENIED" "DSK:___0;ZORK SCRIPT" 0)'
    finally:
        d.chmod(0o755)


@needs_perms
def test_read_open_of_unreadable_file_answers_false(tmp_path):
    f = tmp_path / "src.mud"
    f.write_text("1\n")
    f.chmod(0)
    ip = _ip(tmp_path)
    try:
        assert ev(ip, '<OPEN "READ" "SRC MUD">') == '#FALSE ("PERMISSION DENIED" "DSK:SRC MUD" 0)'
    finally:
        f.chmod(0o644)
