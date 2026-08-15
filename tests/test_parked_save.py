"""ch11.6.2 -- a mid-program SAVE resumes: the parked-world backend.

Session A runs a program that calls <SAVE> in the middle of a
computation, prints the SAVE's value, and continues; the SAVE parks a
live world (the full Python control stack, held by a forked process).
Session A exits.  Session B, a NEW process, calls <RESTORE> -- and the
program continues FROM INSIDE THE SAVE CALL, which returns "RESTORED",
on session B's stdout.  The one thing no snapshot could ever carry,
carried.
"""
import os
import subprocess
import sys
import time

_DRIVER_A = r"""
import io, sys
sys.path.insert(0, %(src)r)
import pymdl
ip = pymdl.new_interpreter()
ip.out = sys.stdout
ip._file_root = %(root)r
ip._park_saves = True
pymdl.evaluate_str('''
<PROG () <PRINC "before ">
         <PRINC <SAVE "PARK SAVE">>
         <PRINC " after: ">
         <PRINC <+ 40 2>>>
''', ip)
sys.stdout.flush()
"""

_DRIVER_B = r"""
import io, sys
sys.path.insert(0, %(src)r)
import pymdl
ip = pymdl.new_interpreter()
ip.out = sys.stdout
ip._file_root = %(root)r
try:
    pymdl.evaluate_str('<RESTORE "PARK SAVE">', ip)
except BaseException:
    pass
sys.stdout.flush()
"""


def test_mid_program_save_resumes_in_a_new_session(tmp_path):
    src = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "src")
    subst = {"src": src, "root": str(tmp_path)}
    a = subprocess.run([sys.executable, "-c", _DRIVER_A % subst],
                       capture_output=True, text=True, timeout=300)
    # session A: the SAVE returned "SAVED" and the program went on
    assert "before SAVED after: 42" in a.stdout, a.stdout + a.stderr
    assert os.path.exists(str(tmp_path / "park.save") + ".park"), \
        "no parked world socket"
    # session B: RESTORE adopts the park; the SAVE returns "RESTORED"
    # inside the resumed program, and the rest runs on B's stdout
    b = subprocess.run([sys.executable, "-c", _DRIVER_B % subst],
                       capture_output=True, text=True, timeout=300)
    assert "RESTORED after: 42" in b.stdout, b.stdout + b.stderr


def test_dead_park_falls_back_to_snapshot(tmp_path):
    src = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "src")
    subst = {"src": src, "root": str(tmp_path)}
    a = subprocess.run([sys.executable, "-c", _DRIVER_A % subst],
                       capture_output=True, text=True, timeout=300)
    assert "before SAVED after: 42" in a.stdout, a.stdout + a.stderr
    # kill the parked world (the reboot case)
    pidf = str(tmp_path / "park.save") + ".park.pid"
    import signal
    os.kill(int(open(pidf).read()), signal.SIGKILL)
    time.sleep(0.3)
    b = subprocess.run([sys.executable, "-c", _DRIVER_B % subst],
                       capture_output=True, text=True, timeout=300)
    # no resumption text -- the snapshot fallback restores to top level
    assert "RESTORED after: 42" not in b.stdout


def test_restore_conformance_touches(tmp_path):
    # 11.6.1/11.6.2's small promises: the save is written via the era's
    # _MUDS_ scratch name (no leftover on success); a file open at SAVE
    # time that no longer exists at RESTORE prints the terminal message
    # (channel DATA still restores by value); a null <VALUE SNM> is
    # replaced with the OS working directory.
    import io as _io
    import pymdl as _p
    from pymdl.printer import unparse as _u
    victim = tmp_path / "gone.mud"
    victim.write_text("hello world")
    ip = _p.new_interpreter()
    ip.out = _io.StringIO()
    ip._file_root = str(tmp_path)
    ev = lambda s: _u(_p.evaluate_str(s, ip))
    ev('<SETG CH <OPEN "READ" "GONE MUD">>')
    ev('<SETG SNM "">')
    assert ev('<SAVE "CONF SAVE">') == '"SAVED"'
    assert not (tmp_path / "_muds_").exists()        # renamed, not left over
    victim.unlink()                                  # the file vanishes
    jp = _p.new_interpreter()
    jp.out = buf = _io.StringIO()
    jp._file_root = str(tmp_path)
    try:
        _p.evaluate_str('<RESTORE "CONF SAVE">', jp)
    except BaseException:
        pass
    assert "NO LONGER EXISTS" in buf.getvalue()      # the promised message
    assert _u(_p.evaluate_str(",SNM", jp)) != '""'   # working directory SNAMEd
