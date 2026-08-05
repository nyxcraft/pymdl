"""MDL character-mode terminal behavior (manual 1.2, ch11.8), end to end
through a real pseudo-terminal: the listener's input editing (rubout, ^@,
^D, ESC activation), <TYI> single-character reads, and a program's console
line reads going through the era editor."""
import os
import pty
import select
import subprocess
import sys
import time

import pytest

if not hasattr(os, "openpty"):
    pytest.skip("no pty support", allow_module_level=True)

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _spawn(args=(), cwd=None):
    master, slave = pty.openpty()
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), TERM="dumb")
    proc = subprocess.Popen(
        [sys.executable, "-m", "pymdl.repl", *args],
        stdin=slave, stdout=slave, stderr=slave,
        cwd=cwd or ROOT, env=env, close_fds=True)
    os.close(slave)
    return proc, master


def _read_until(fd, needle, timeout=20.0):
    got = b""
    end = time.time() + timeout
    while needle not in got:
        left = end - time.time()
        if left <= 0:
            raise AssertionError("timeout; got %r" % got)
        r, _, _ = select.select([fd], [], [], left)
        if not r:
            continue
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            raise AssertionError("pty closed; got %r" % got)
        if not chunk:
            raise AssertionError("EOF; got %r" % got)
        got += chunk
    return got


def _cleanup(proc, master):
    try:
        os.close(master)
    except OSError:
        pass
    proc.terminate()
    proc.wait(timeout=10)


def test_listener_editing_and_tyi():
    proc, fd = _spawn()
    try:
        _read_until(fd, b"LISTENING-AT-LEVEL 1")
        time.sleep(0.8)          # let the child enter cbreak
        # plain evaluation, ESC-activated (echoed as $)
        os.write(fd, b"<+ 1 2>\x1b")
        _read_until(fd, b"$")
        _read_until(fd, b"3")
        # rubout edits: type a wrong digit, rub it out (display-style erase
        # echo \b \b), type the right one
        os.write(fd, b"<+ 1 9")
        _read_until(fd, b"9")
        os.write(fd, b"\x7f")
        _read_until(fd, b"\b \b")
        os.write(fd, b"2>\x1b")
        _read_until(fd, b"3")
        # ^@ kills the buffer (echoes CRLF); what follows starts clean
        os.write(fd, b"<+ 4 4")
        _read_until(fd, b"4 4")
        os.write(fd, b"\x00<* 2 3>\x1b")
        _read_until(fd, b"6")
        # ^D retypes the pending buffer
        os.write(fd, b"<- 9")
        _read_until(fd, b"9")
        os.write(fd, b"\x04")
        _read_until(fd, b"\n<- 9")
        os.write(fd, b" 4>\x1b")
        _read_until(fd, b"5")
        # ^G at the prompt acts as an error (manual 1.2)
        os.write(fd, b"<+ 5\x07")
        got = _read_until(fd, b"LISTENING-AT-LEVEL 1")
        assert b"CONTROL-G!-ERRORS" in got, got
        os.write(fd, b"<+ 2 2>\x1b")           # the listener continues clean
        _read_until(fd, b"4")
        # <TYI> returns a character as soon as it is typed -- no ESC needed
        os.write(fd, b"<ASCII <TYI .INCHAN>>\x1b")
        _read_until(fd, b"$")
        os.write(fd, b"A")
        _read_until(fd, b"65")
    finally:
        _cleanup(proc, fd)


def test_program_console_read_uses_era_editor(tmp_path):
    # a PROGRAM's console line read (Zork's command line) goes through the
    # era editor when run at a terminal: rubout works mid-line, CR activates
    (tmp_path / "echoer.mud").write_text(
        '<PRINC "READY> ">\n'
        '<PRINC <READ>>\n'
        '<PRINC " DONE">\n')
    proc, fd = _spawn(args=("echoer.mud",), cwd=str(tmp_path))
    try:
        _read_until(fd, b"READY>")
        time.sleep(0.3)
        os.write(fd, b"FOX")
        _read_until(fd, b"FOX")
        os.write(fd, b"\x7f\x7f")            # rub out X, then O
        _read_until(fd, b"\b \b\b \b")
        os.write(fd, b"OO\r")                # FOO, CR activates
        got = _read_until(fd, b" DONE")
        assert b"FOO" in got                 # the READ saw the edited line
    finally:
        _cleanup(proc, fd)
