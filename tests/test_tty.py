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
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=cwd or ROOT,
        env=env,
        close_fds=True,
    )
    os.close(slave)
    return proc, master


# 60s, not 20: this is the only test in the suite whose timing depends on
# MACHINE LOAD -- it boots a real pymdl REPL under a pty and waits for its
# output.  Under a parallel era-compiler run or an apsim sweep the boot
# outruns a 20-second budget, and the failure ("timeout; got b''") reads
# exactly like a regression.  It passes in ~5s on an idle machine.
def _read_until(fd, needle, timeout=60.0):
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
        time.sleep(0.8)  # let the child enter cbreak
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
        # ^G at the prompt acts as an error (manual 1.2) -- a REAL one.  MDL 55
        # at a terminal (2026-08-31) answers the appendix-4 atom and opens a
        # NEW level:
        #     *ERROR*
        #     CONTROL-G?
        #     LISTENING-AT-LEVEL 2 PROCESS 1
        # This asserted CONTROL-G!-ERRORS at level 1, which was a hand-written
        # banner string carrying a trailer the banner never prints (ERRORS
        # atoms PRINC bare) and opening no level at all.
        os.write(fd, b"<+ 5\x07")
        got = _read_until(fd, b"LISTENING-AT-LEVEL 2")
        assert b"CONTROL-G?" in got, got
        assert b"CONTROL-G!-ERRORS" not in got, got
        os.write(fd, b"<+ 2 2>\x1b")  # the level-2 listener reads on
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
    (tmp_path / "echoer.mud").write_text('<PRINC "READY> ">\n<PRINC <READ>>\n<PRINC " DONE">\n')
    proc, fd = _spawn(args=("echoer.mud",), cwd=str(tmp_path))
    try:
        _read_until(fd, b"READY>")
        time.sleep(0.3)
        os.write(fd, b"FOX")
        _read_until(fd, b"FOX")
        os.write(fd, b"\x7f\x7f")  # rub out X, then O
        _read_until(fd, b"\b \b\b \b")
        os.write(fd, b"OO\r")  # FOO, CR activates
        got = _read_until(fd, b" DONE")
        assert b"FOO" in got  # the READ saw the edited line
    finally:
        _cleanup(proc, fd)


def test_printing_terminal_rubout_echo():
    # ch11.8/manual 1.2 on a HARDCOPY terminal: ink cannot be erased, so
    # rubout echoes the deleted characters between backslashes (the ITS
    # convention): typing ABC<rub><rub>DE echoes ABC\CB\DE and the buffer
    # holds ADE.
    from pymdl.repl import LineEditor

    ed = LineEditor(printing=True)
    out = []
    for c in "ABC" + "\x7f\x7f" + "DE":
        for act, val in ed.feed(c):
            if act == "echo":
                out.append(val)
    assert "".join(out) == "ABC\\CB\\DE"
    assert "".join(ed.buf) == "ADE"
    # display mode unchanged
    ed2 = LineEditor()
    acts = ed2.feed("A") + ed2.feed("\x7f")
    assert ("echo", "\b \b") in acts


def test_tyi_on_pipe_delivers_partial_writes():
    # ch11.8.3: TYI returns the character "as soon as it is typed" -- on a
    # pipe, as soon as the writer sends it, newline or not.
    import io as _io
    import os
    import sys

    import pymdl

    r, w = os.pipe()
    os.write(w, b"XY")  # no newline
    ip = pymdl.new_interpreter()
    ip.out = _io.StringIO()
    saved = sys.stdin
    sys.stdin = os.fdopen(r, "r")
    try:
        assert pymdl.evaluate_str("<TYI>", ip).ch == "X"
        assert pymdl.evaluate_str("<TYI>", ip).ch == "Y"
    finally:
        sys.stdin.close()
        sys.stdin = saved
        os.close(w)


def test_control_s_at_an_error_level_returns_t_to_lerr():
    # ch16.8: typing ^S "causes it to stop what is happening and return to the
    # FRAME .LERR!-INTERRUPTS, returning the ATOM T".  MDL 55 (2026-08-16), at
    # a level 2 opened by an UNBOUND-VARIABLE inside
    #   <PROG () <PRINC "BEFORE"> <+ 1 <PRINC .A>> <PRINC "AFTER"> 5>
    # answers <ERRET 10 .LERR\ !-INTERRUPTS> with "10AFTER5" -- the erring call
    # RESUMES with the value.  ^S is that same return, with T.
    proc, master = _spawn()
    try:
        _read_until(master, b"LISTENING-AT-LEVEL 1")
        time.sleep(0.8)  # let the child enter cbreak
        os.write(master, b'<PROG () <PRINC "B2"> <PRINC .A> <PRINC "A2"> 7>\x1b')
        _read_until(master, b"LISTENING-AT-LEVEL 2")
        os.write(master, b"\x13")  # a typed ^S
        got = _read_until(master, b"A27")  # PRINC T, "A2", then 7
        assert b"\r\nTA27" in got
        os.write(master, b"<+ 6 6>\x1b")  # and the listener lives on
        assert b"12" in _read_until(master, b"12")
    finally:
        _cleanup(proc, master)


def test_tyi_reads_a_character_from_a_programmatic_line_source():
    """<TYI> is a CHARACTER read (ch11.8.3) and must work when the input comes
    from a driver rather than a terminal.

    It did not.  s_tyi's guard excluded input_lines/input_reader outright, so
    it fell through to _read_char, which for a terminal channel answers the
    line-terminator stub -- <TYI> returned a newline for ever, and

        <MEMQ <TYI> "TtYy">

    could never match.  1977 Zork asks both of its yes/no questions that way,
    so a scripted player always answered "no": FINISH's "do you wish to leave
    the game?" and JIGS-UP's "do you want me to try to patch you?", the second
    of which made every death final.  Reported by the zork-player session,
    whose harness had to wrap TYI to get around it.

    The source hands out LINES and TYI wants CHARACTERS, so the line is opened
    and served one character at a time; what is left of it is still owed to
    the next line read, and RESET empties it (11.7.7).
    """
    import io as _io2

    import pymdl
    from pymdl.printer import unparse

    # the game's own yes/no test, which is the case that motivated this
    ip = pymdl.new_interpreter()
    ip.out = _io2.StringIO()
    lines = iter(["y", "look", "n"])
    ip.input_reader = lambda: next(lines)
    assert unparse(pymdl.evaluate_str('<MEMQ <TYI> "TtYy">', ip)) == '"y"'
    # the remainder was only the terminator, so the NEXT line is read whole
    assert unparse(pymdl.evaluate_str("<READSTRING <ISTRING 10>>", ip)) == "4"
    assert unparse(pymdl.evaluate_str('<MEMQ <TYI> "TtYy">', ip)) == "#FALSE ()"

    # a multi-character line: TYI takes one, the rest is owed to the next read
    ip2 = pymdl.new_interpreter()
    ip2.out = _io2.StringIO()
    ip2.input_lines = ["yes", "second"]
    assert unparse(pymdl.evaluate_str("<TYI>", ip2)) == "!\\y"
    assert unparse(pymdl.evaluate_str("<READSTRING <ISTRING 10>>", ip2)) == "2"  # "es"

    # and RESET empties it -- the console buffer 11.7.7 asks about
    ip3 = pymdl.new_interpreter()
    ip3.out = _io2.StringIO()
    ip3.input_lines = ["yes", "next"]
    pymdl.evaluate_str("<TYI>", ip3)
    assert ip3._tyi_chars == "es\n"
    pymdl.evaluate_str("<RESET ,INCHAN>", ip3)
    assert ip3._tyi_chars == ""


def test_tyi_honours_its_eof_argument_when_the_script_runs_out():
    """Scripted input ending is EOF, and <TYI channel eof> says what to do
    about it -- previously unreachable here, since TYI never consumed at all."""
    import io as _io2

    import pymdl
    from pymdl.printer import unparse

    ip = pymdl.new_interpreter()
    ip.out = _io2.StringIO()
    ip.input_lines = []

    def _done():
        raise EOFError

    ip.input_reader = _done
    assert unparse(pymdl.evaluate_str("<TYI ,INCHAN '<+ 7 0>>", ip)) == "7"
