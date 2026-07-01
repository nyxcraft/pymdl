"""MUDINQ -- the MDL-IPC device interface (MDL Programming Environment, ch8.3),
vendored as the INQUIRE package under src/pymdl/mdl/inquire.mud.

MUDINQ formulates an inquiry, SENDs it to a target MDL over the ITS IPC device,
and prints the target's response.  The classic use is asking a busy compiler
`<STATUS>` or `<FRAMES>`.  Here we run the real INQUIRE code over pymdl's IPC
device (subrs/ipc.py) and confirm the client formulates and transmits a complete,
well-formed inquiry that a target process receives.

The *full* round-trip (the target evaluates the shielded PROG and mails back a
result file) additionally needs a **busy** target -- the message's protective
shield walks `<FRAME <FRAME <FRAME>>>`, which faults ("no frame before TOPLEVEL")
against an idle interpreter -- and ITS `DSK:sname;fn1 fn2` filespec resolution in
OPEN so the result file can be reopened by name on the client.  Both are
ITS-environment specifics, not interpreter features; see docs/mdl-environment/gap.md.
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
