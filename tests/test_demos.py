"""The demo programs under demo/ load, compile and run.

Each is an era file kept byte for byte (demo/README.md has the provenance);
the test copies the directory so DOCTOR's transcript lands in a scratch root,
not the repository."""

import io
import os
import shutil
import signal

import pytest

import pymdl
from pymdl import unparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo")
FILES = ("doctor.mud", "celest.mud", "actor.mud", "match.mud")


@pytest.fixture()
def demo_root(tmp_path):
    root = tmp_path / "demo"
    shutil.copytree(DEMO, root)
    return str(root)


def _ip(root, lines=()):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = root
    ip.input_lines = list(lines)
    return ip


def _ev(ip, s):
    ip.out = io.StringIO()
    return unparse(pymdl.evaluate_str(s, ip), ip)


@pytest.mark.parametrize("name", [f for f in FILES if f != "doctor.mud"])
def test_demo_loads_and_compiles_natively(demo_root, name):
    ip = _ip(demo_root)
    assert _ev(ip, '<FLOAD "%s">' % name) == '"DONE"'
    _ev(ip, '<USE "COMPILE">')
    out = name[:-4] + ".pyo"
    assert _ev(ip, '<FILE-COMPILE "%s" "%s">' % (name, out)) == '"%s"' % out
    assert os.path.getsize(os.path.join(demo_root, out)) > 0


def test_celest_answers_from_the_library_timfcn(demo_root):
    ip = _ip(demo_root)
    assert _ev(ip, '<FLOAD "celest.mud">') == '"DONE"'
    assert _ev(ip, "<TYPE <PHASE>>") == "FLOAT"
    # CELEST ran COMPILED on the era, with no DECL checking: SUNRISE/SET builds
    # a two-element date-time (no zone) that TIMFCN's DECLs do not admit, so
    # interpreted with checking on it is TYPE-MISMATCH -- the file's own
    # property, not pymdl's.  Run it as its compiled code ran.
    _ev(ip, "<DECL-CHECK <>>")
    assert _ev(ip, "<TYPE <SUNRISE>>") == "LIST"
    assert _ev(ip, "<LENGTH <MOONRISE>>") == "3"


def test_doctor_holds_a_scripted_conversation(demo_root):
    # the file's last form starts the session inside the FLOAD; the session
    # reads the terminal with READCHR, ending each sentence on ESC (its
    # introduction says so).  A typed FLOAD command leaves its activating ESC
    # pending, which DOCTOR's first READCHR flushes ("FLUSH ALTMODE"); this
    # stands in for that keystroke since the command is not typed here.
    lines = ["I AM SAD", "MY MOTHER HATES ME", "COMPUTERS SCARE ME", "I DREAM ABOUT MACHINES"]
    ip = _ip(demo_root, lines)
    ip._activation_pending = True

    def _alarm(*a):
        raise TimeoutError("DOCTOR did not finish the scripted input")

    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(120)
    try:
        with pytest.raises(SystemExit):  # the script runs out; the session ends
            pymdl.evaluate_str('<FLOAD "doctor.mud">', ip)
    finally:
        signal.alarm(0)
    said = ip.out.getvalue()
    assert "PLEASE TELL ME ABOUT YOUR PROBLEM" in said
    assert "MOTHER" in said  # the FAMILY keyword fired on the second sentence
    assert "COMPUTERS" in said  # and the machine keyword on the third
    # and the file compiles natively, in an interpreter of its own (the
    # session above ends by exhausting its input)
    jp = _ip(demo_root)
    _ev(jp, '<USE "COMPILE">')
    assert _ev(jp, '<FILE-COMPILE "doctor.mud" "doctor.pyo">') == '"doctor.pyo"'
