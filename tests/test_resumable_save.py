"""ch11.6.2 ACROSS REBOOTS: the resumable-frame protocol.

Session A saves mid-computation and exits; the parked world is KILLED
(the reboot); session B restores from the FILE ALONE -- and the program
still continues from inside the SAVE call, because the save carries the
pending control stack as resumable-frame records (resume.py) and RESTORE
rebuilds the recursion outside-in.
"""
import os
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
