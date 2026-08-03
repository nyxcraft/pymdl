"""MUDINQ -- the MDL-IPC device interface (MDL Programming Environment, ch8.3),
vendored as the INQUIRE package under src/pymdl/mdl/inquire.mud.

MUDINQ formulates an inquiry, SENDs it to a target MDL over the ITS IPC device,
and prints the target's response.  The classic use is asking a busy compiler
`<STATUS>` or `<FRAMES>`.  Here we run the real INQUIRE code over pymdl's IPC
device (subrs/ipc.py) and confirm the client formulates and transmits a complete,
well-formed inquiry that a target process receives.

The full round-trip (test_inquire_full_round_trip) works: the target evaluates
the shielded PROG and mails back a result file which the client OPENs and
FILECOPYs.  It needs a **busy** target -- the message's protective shield walks
`<FRAME <FRAME <FRAME>>>`, which faults ("no frame before TOPLEVEL") against an
idle interpreter, so the inquiry must land while the target has frames (the real
use: inquiring a running compiler; MDL interrupts poll during a running EVAL) --
and ITS/TOPS-20 filespec resolution in OPEN so the result file reopens by name.
"""
import io
import os
import tempfile
import time

import pymdl
from pymdl.loader import load_source

INQUIRE = os.path.join(os.path.dirname(pymdl.__file__), "mdl", "inquire.mud")


def test_inquire_loads():
    ip = pymdl.new_interpreter()
    ip._file_root = tempfile.gettempdir()
    rep = load_source(ip, path=INQUIRE)
    assert rep.ok == rep.total, rep                     # whole INQUIRE package loads
    pymdl.evaluate_str('<USE "INQUIRE">', ip)
    assert pymdl.unparse(pymdl.evaluate_str('<TYPE ,INQUIRE>', ip)) == 'FUNCTION'


def test_inquire_sends_wellformed_inquiry_over_ipc(tmp_path, monkeypatch):
    # each test gets its own IPC rendezvous dir so runs don't cross-talk
    monkeypatch.setenv("PYMDL_IPC_DIR", str(tmp_path / "ipc"))

    A = pymdl.new_interpreter()          # the inquiring client (MUDINQ)
    A._file_root = str(tmp_path); A._uname = "player"; A._jname = "mdl"
    B = pymdl.new_interpreter()          # the target MDL
    B._file_root = str(tmp_path); B._uname = "target"; B._jname = "job"
    A.out = io.StringIO(); B.out = io.StringIO()

    def evA(s): return pymdl.unparse(pymdl.evaluate_str(s, A))
    def evB(s): return pymdl.unparse(pymdl.evaluate_str(s, B))

    load_source(A, path=INQUIRE)
    evA('<IPC-ON "player" "mdl">')                       # so the client can hear a reply
    evA('<USE "INQUIRE">')

    # target records whatever inquiry arrives
    evB('<SETG GOT ()>')
    evB('<DEFINE REC (BODY TYP F1 F2 "TUPLE" R) <SETG GOT (.BODY !,GOT)>>')
    evB('<IPC-ON "target" "job">')
    evB('<ON "IPC" ,REC 1>')

    assert evA('<INQUIRE "target" "job" \'<+ 2 3>>') == 'T'   # inquiry sent
    time.sleep(0.3)
    evB('<SLEEP 0>')                                     # poll delivers the datagram

    assert evB('<LENGTH ,GOT>') == '1'
    body = pymdl.evaluate_str('<1 ,GOT>', B)
    assert body.type_name == 'STRING'
    txt = body.value
    # the transmitted inquiry is INQUIRE's self-contained PROG: it opens an output
    # channel, installs an ERROR shield, PARSEs+EVALs the query, and SENDs the
    # result back -- i.e. a complete, well-formed MUDINQ message.
    assert '<PROG' in txt
    assert 'PARSE' in txt and '+ 2 3' in txt            # the query is carried
    assert 'ON "ERROR"' in txt                           # the protective shield
    assert 'SEND' in txt                                 # the reply-back arm

    evA('<IPC-OFF>'); evB('<IPC-OFF>')


def test_inquire_full_round_trip(tmp_path, monkeypatch):
    # The complete MUDINQ transaction (ch8.3): the client INQUIREs an expression
    # at a target MDL; the target PARSEs+EVALs it and mails the result to a file,
    # which the client OPENs and FILECOPYs to its output.
    monkeypatch.setenv("PYMDL_IPC_DIR", str(tmp_path / "ipc"))
    root = tmp_path / "root"; root.mkdir()

    A = pymdl.new_interpreter()          # the inquiring client (MUDINQ)
    A._file_root = str(root); A._uname = "player"; A._jname = "mdl"
    B = pymdl.new_interpreter()          # the target MDL (has some state of its own)
    B._file_root = str(root); B._uname = "target"; B._jname = "job"
    A.out = io.StringIO(); B.out = io.StringIO()

    def evA(s): return pymdl.unparse(pymdl.evaluate_str(s, A))
    def evB(s): return pymdl.unparse(pymdl.evaluate_str(s, B))

    load_source(A, path=INQUIRE)
    evA('<IPC-ON "player" "mdl">'); evA('<USE "INQUIRE">')

    # the target serves inquiries: it EVALs whatever body arrives (the message's
    # own ERROR shield keeps a bad inquiry from disturbing it -- ch8.3)
    evB('<DEFINE SERVE (BODY TYP F1 F2 "TUPLE" R) <COND (<TYPE? .BODY STRING> <EVAL <PARSE .BODY>>)>>')
    evB('<IPC-ON "target" "job">'); evB('<ON "IPC" ,SERVE 1>')
    evB('<SETG ANSWER 40>')                               # target-local state to read back
    # a deep, busy computation: the message's shield walks <FRAME <FRAME <FRAME>>>,
    # so the inquiry must land while the target has frames (a running MDL, as in
    # real use -- inquiring a busy compiler).  MDL interrupts are polled during a
    # running EVAL, so the handler fires mid-loop with those frames beneath it.
    evB('<DEFINE BUSY (N) <REPEAT ((I 0)(S 0)) <COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S .I>> <SET I <+ .I 1>>>>')

    # client inquires an expression that reads the *target's* global
    assert evA('<INQUIRE "target" "job" <+ ,ANSWER 2>>') == 'T'
    time.sleep(0.3)
    evB('<BUSY 20000>')                                   # inquiry evaluated mid-computation
    # let the reply arrive and be polled on the client (retry to avoid timing flake)
    for _ in range(50):
        evA('<SLEEP 0>')
        if 'ACKNOWLEDGEMENT' in A.out.getvalue():
            break
        time.sleep(0.05)

    out = A.out.getvalue()
    assert 'ACKNOWLEDGEMENT FROM target job' in out       # IPC-MHND saw the reply
    assert '42' in out                                     # the evaluated result, mailed back

    evA('<IPC-OFF>'); evB('<IPC-OFF>')


def test_mudinq_program_no_listener(tmp_path, monkeypatch):
    # the MUDINQ program (ch8.3): inquiring at a name nobody listens on reports
    # it and exits 1.
    monkeypatch.setenv("PYMDL_IPC_DIR", tempfile.mkdtemp(prefix="ipq", dir="/tmp"))
    from pymdl import mudinq
    buf = io.StringIO()
    rc = mudinq.main(["ghost", "job", "<+ 1 2>"], out=buf, timeout=1)
    assert rc == 1
    assert "no MDL listening as ghost job" in buf.getvalue()


def test_whom_lists_listening_mdls(monkeypatch):
    # the WHOM alias (ch8.3): "lists those MDL jobs listening on the IPC device".
    monkeypatch.setenv("PYMDL_IPC_DIR", tempfile.mkdtemp(prefix="ipw", dir="/tmp"))
    from pymdl import mudinq
    a = pymdl.new_interpreter()
    pymdl.evaluate_str('<IPC-ON "alice" "mdl">', a)
    b = pymdl.new_interpreter()
    pymdl.evaluate_str('<IPC-ON "bob" "compiler">', b)
    buf = io.StringIO()
    assert mudinq.main_whom(out=buf) == 0
    assert buf.getvalue() == "alice mdl\nbob compiler\n"
    pymdl.evaluate_str("<IPC-OFF>", a)
    pymdl.evaluate_str("<IPC-OFF>", b)
    buf = io.StringIO()
    mudinq.main_whom(out=buf)
    assert "no MDLs listening" in buf.getvalue()


def test_mudinq_program_cross_process(tmp_path, monkeypatch):
    # The real thing: MUDINQ (one OS process) inquires an expression at a busy
    # target MDL (another OS process) over the IPC device and prints the reply
    # -- "What could my compilation be doing after all this time?" (ch8.3).
    import subprocess, sys as _sys
    ipcdir = tempfile.mkdtemp(prefix="ipx", dir="/tmp")
    root = tmp_path / "root"; root.mkdir()
    monkeypatch.setenv("PYMDL_IPC_DIR", ipcdir)
    monkeypatch.setenv("PYMDL_FILE_ROOT", str(root))
    src = os.path.join(os.path.dirname(os.path.dirname(pymdl.__file__)))
    target_script = """
import pymdl, time
i = pymdl.new_interpreter()
i._file_root = %r
i._uname = "target"; i._jname = "job"
pymdl.evaluate_str('<IPC-ON "target" "job">', i)
pymdl.evaluate_str('<SETG ANSWER 40>', i)
pymdl.evaluate_str('<DEFINE BUSY (N) <REPEAT ((I 0)(S 0)) <COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S .I>> <SET I <+ .I 1>>>>', i)
end = time.monotonic() + 20
while time.monotonic() < end:
    pymdl.evaluate_str('<BUSY 30000>', i)   # busy: inquiries land mid-computation
"""
    env = dict(os.environ, PYTHONPATH=src, PYMDL_IPC_DIR=ipcdir,
               PYMDL_FILE_ROOT=str(root))
    proc = subprocess.Popen([_sys.executable, "-c", target_script % str(root)],
                            env=env)
    try:
        from pymdl.subrs.ipc import whom_listing
        for _ in range(100):                      # wait for the target to listen
            if ("target", "job") in whom_listing():
                break
            time.sleep(0.1)
        else:
            raise AssertionError("target never came up")
        from pymdl import mudinq
        buf = io.StringIO()
        rc = mudinq.main(["target", "job", "<+ ,ANSWER 2>"], out=buf, timeout=15)
        out = buf.getvalue()
        assert rc == 0, out
        assert "ACKNOWLEDGEMENT FROM target job" in out
        assert "42" in out                        # the target's evaluated answer
    finally:
        proc.kill()
        proc.wait()
