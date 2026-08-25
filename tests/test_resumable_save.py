"""ch11.6.2 ACROSS REBOOTS: the resumable-frame protocol.

Session A saves mid-computation and exits; the parked world is KILLED
(the reboot); session B restores from the FILE ALONE -- and the program
still continues from inside the SAVE call, because the save carries the
pending control stack as resumable-frame records (resume.py) and RESTORE
rebuilds the recursion outside-in.
"""
import os
import pytest
import signal
import subprocess
import sys
import time

_A = r"""
import sys
sys.path.insert(0, %(src)r)
import pymdl
ip = pymdl.new_interpreter()
ip.out = sys.stdout
ip._file_root = %(root)r
ip._park_saves = True
ip._resumable = True
ip._rstack = []
ip._opaque = 0
pymdl.evaluate_str('''
<DEFINE GAME (N)
  <PROG () <PRINC "turn ">
           <PRINC .N>
           <COND (<G? .N 0>
                  <PRINC " [">
                  <PRINC <SAVE "RES SAVE">>
                  <PRINC "] ">)>
           <PRINC "score=">
           <PRINC <+ .N 58>>>>
''', ip)
pymdl.evaluate_str('<GAME 42>', ip)
sys.stdout.flush()
"""

_B = r"""
import sys
sys.path.insert(0, %(src)r)
import pymdl
ip = pymdl.new_interpreter()
ip.out = sys.stdout
ip._file_root = %(root)r
try:
    pymdl.evaluate_str('<RESTORE "RES SAVE">', ip)
except BaseException:
    pass
sys.stdout.flush()
"""


def _kill_park(root):
    pidf = os.path.join(root, "res.save.park.pid")
    if os.path.exists(pidf):
        try:
            os.kill(int(open(pidf).read()), signal.SIGKILL)
        except (OSError, ValueError):
            pass
        time.sleep(0.3)


@pytest.mark.no_pycompile
# An ACCEPTED DIVERGENCE (recorded at both message sites in builtins2.py):
# a SAVE with OPAQUE code active is honest
# about not being resumable across a REBOOT, and compiled code IS opaque --
# it pushes one frame with no per-form record.  With everything compiled the
# save still says SAVED, and adds the warning; the un-compiled resume path is
# what this test is about.
def test_save_resumes_across_the_reboot(tmp_path):
    src = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "src")
    subst = {"src": src, "root": str(tmp_path)}
    a = subprocess.run([sys.executable, "-c", _A % subst],
                       capture_output=True, text=True, timeout=300)
    # session A: through the FUNCTION body, the PROG, the COND, and the
    # PRINC argument position -- "SAVED" -- then the program continues
    assert "turn 42 [SAVED] score=100" in a.stdout, a.stdout + a.stderr
    _kill_park(str(tmp_path))                # the reboot: no parked world
    b = subprocess.run([sys.executable, "-c", _B % subst],
                       capture_output=True, text=True, timeout=300)
    # session B: the FILE alone rebuilds the recursion; the SAVE returns
    # "RESTORED" inside COND inside PROG inside GAME, and the program
    # finishes on B's stdout with the restored binding .N intact.  (The
    # "[" is absent by design: session A printed it BEFORE the save.)
    assert "RESTORED] score=100" in b.stdout, b.stdout + b.stderr


_A_MAPF = r"""
import sys
sys.path.insert(0, %(src)r)
import pymdl
ip = pymdl.new_interpreter()
ip.out = sys.stdout
ip._file_root = %(root)r
ip._park_saves = True
ip._resumable = True
ip._rstack = []
ip._opaque = 0
pymdl.evaluate_str('''
<PRINC <MAPF ,STRING
             <FUNCTION (C)
               <COND (<==? .C !\\m> <PRINC <SAVE "RES SAVE">> !\\M)
                     (T .C)>>
             "amapb">>
''', ip)
sys.stdout.flush()
"""


def test_save_inside_mapf_resumes_across_the_reboot(tmp_path):
    # the walk itself is recorded: a SAVE fired from the mapped FUNCTION
    # on element 3 of "amapb" resumes mid-walk -- the remaining elements
    # map in session B and the finalizer builds the whole STRING there
    src = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "src")
    subst = {"src": src, "root": str(tmp_path)}
    a = subprocess.run([sys.executable, "-c", _A_MAPF % subst],
                       capture_output=True, text=True, timeout=300)
    assert "SAVED" in a.stdout and "aMapb" in a.stdout, a.stdout + a.stderr
    _kill_park(str(tmp_path))
    b = subprocess.run([sys.executable, "-c", _B % subst],
                       capture_output=True, text=True, timeout=300)
    assert "RESTORED" in b.stdout and "aMapb" in b.stdout, \
        b.stdout + b.stderr


def test_suspended_process_makes_save_honestly_unresumable(tmp_path):
    # the failure-mode enumeration's untracked hole, now detected: a
    # SUSPENDED coroutine PROCESS holds its continuation in a greenlet
    # stack no record describes -- SAVE says so AT SAVE TIME, writes a
    # plain (non-R1) file, and the parked world remains the same-boot
    # cover.
    import pytest
    pytest.importorskip("greenlet")
    import io as _io
    import pickle
    import pymdl as _p
    from pymdl.printer import unparse as _u
    ip = _p.new_interpreter()
    ip.out = buf = _io.StringIO()
    ip._file_root = str(tmp_path)
    ip._resumable = True
    ip._rstack = []
    ip._opaque = 0
    ev = lambda s: _u(_p.evaluate_str(s, ip))
    # a process that RESUMEs back to MAIN mid-run stays RESUMABLE
    ev('<SETG P1 <PROCESS <FUNCTION (X) <RESUME "back" <MAIN>> "done">>>')
    ev('<RESUME "go" ,P1>')
    assert ev("<STATE ,P1>") == "RESUMABLE"
    assert ev('<PROG () <SAVE "SUSP SAVE">>') == '"SAVED"'
    assert "NOT RESUMABLE ACROSS REBOOT (SUSPENDED PROCESS)" in buf.getvalue()
    with open(tmp_path / "susp.save", "rb") as f:
        f.readline()
        payload = pickle.load(f)
    assert not (isinstance(payload[1], tuple) and payload[1][0] == "R1")


def test_a_reboot_restore_that_cannot_resume_says_so(tmp_path):
    """The save-time warning is about a RISK; by restore time it is what just
    happened, and the two are separated by a reboot and possibly a person.

    A top-level save restoring to top level is CORRECT and must stay silent
    (its reason is "NO PENDING PROGRAM"), so only the file can tell the two
    apart -- which is why SAVE stamps the reason into the payload.
    """
    import io as _io
    import pickle
    import pytest
    pytest.importorskip("greenlet")
    import pymdl as _p
    from pymdl.printer import unparse as _u

    def session(resumable):
        ip = _p.new_interpreter()
        ip.out = _io.StringIO()
        ip._file_root = str(tmp_path)
        if resumable:
            ip._resumable = True
            ip._rstack = []
            ip._opaque = 0
        return ip, lambda s: _u(_p.evaluate_str(s, ip))

    ip, ev = session(True)
    ev('<SETG P1 <PROCESS <FUNCTION (X) <RESUME "back" <MAIN>> "done">>>')
    ev('<RESUME "go" ,P1>')
    assert ev('<PROG () <SAVE "REBOOT SAVE">>') == '"SAVED"'
    with open(tmp_path / "reboot.save", "rb") as f:
        f.readline()
        payload = pickle.load(f)
    assert payload[1][0] == "T1"                  # the reason rode along
    assert payload[1][2] == "SUSPENDED PROCESS"

    # a fresh interpreter with no parked world is the reboot.  RESTORE
    # transfers rather than returning, and evaluate_str absorbs that transfer
    # (pymdl/__init__.py), so the observable is the output, not an exception.
    ip2, ev2 = session(False)
    ev2('<RESTORE "REBOOT SAVE">')
    assert ("RESTORE: PROGRAM NOT RESUMED (SUSPENDED PROCESS); AT TOP LEVEL"
            in ip2.out.getvalue())


def test_a_top_level_save_restores_quietly(tmp_path):
    """The other half of the same rule: restoring to top level is what a
    top-level save MEANS, and must not be announced as a divergence."""
    import io as _io
    import pytest
    import pymdl as _p
    from pymdl.printer import unparse as _u

    ip = _p.new_interpreter()
    ip.out = _io.StringIO()
    ip._file_root = str(tmp_path)
    ip._resumable = True
    ip._rstack = []
    ip._opaque = 0
    assert _u(_p.evaluate_str('<SAVE "QUIET SAVE">', ip)) == '"SAVED"'
    assert "NOT RESUMABLE" not in ip.out.getvalue()

    ip2 = _p.new_interpreter()
    ip2.out = _io.StringIO()
    ip2._file_root = str(tmp_path)
    _p.evaluate_str('<RESTORE "QUIET SAVE">', ip2)
    assert "PROGRAM NOT RESUMED" not in ip2.out.getvalue()
