"""Inter-process communication (ch23.4) -- the "IPC" interrupt, emulated.

On ITS the IPC device let one MDL job send messages to another, identified by a
pair of "sixbit" name STRINGs; an incoming message fired the "IPC" interrupt
(ch21.8.12).  The faithful modern analog is a **Unix domain datagram socket**:
each listening MDL identity (name1, name2) binds a socket at a deterministic path
under a shared rendezvous directory, so two pymdl instances on one machine can
talk.  A background thread does the blocking recv and only *enqueues* messages;
they are delivered to handlers on the main thread at the next interrupt poll
(ch21.7.1's "well-defined points") -- so no MDL ever runs on two threads at once.

    <IPC-ON n1 n2>     listen as (n1,n2)        (defaults <UNAME> <JNAME>)
    <IPC-OFF>          stop listening
    <SEND on1 on2 body type mn1 mn2>      datagram to (on1,on2); FALSE if no one
    <SEND-WAIT ...>    like SEND, but retry until accepted
    "IPC" interrupt -> handler (body type from1 from2)

Rendezvous dir: $PYMDL_IPC_DIR, else <tmpdir>/pymdl-ipc.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import tempfile
import threading
import time

from .. import types as T
from ..env import MDLError
from ..printer import unparse
from .registry import subr


def _ipc_dir():
    d = os.environ.get("PYMDL_IPC_DIR") or os.path.join(tempfile.gettempdir(), "pymdl-ipc")
    os.makedirs(d, exist_ok=True)
    return d


def _ipc_path(n1, n2):
    # ITS IPC names are SIXBIT (case-less, uppercase): "player mdl" and
    # <UNAME>/<JNAME>'s "PLAYER"/"MDL" are the same channel
    tag = hashlib.sha1(f"{n1.upper()}\0{n2.upper()}".encode()).hexdigest()[:16]
    return os.path.join(_ipc_dir(), f"ipc_{tag}.sock")


def _uname(interp):
    return getattr(interp, "_uname", "player")     # == <UNAME> (ch23.2)


def _jname(interp):
    return getattr(interp, "_jname", "mdl")         # == <JNAME> (ch23.2)


def _body_text(body):
    return unparse(body)


@subr("IPC-ON")
def s_ipc_on(interp, args):
    """<IPC-ON n1 n2> -- listen for IPC messages as (n1, n2) (ch23.4.4)."""
    from .interrupts import _name_atom, _assoc_item, getprop, _ind, s_event, _arm
    n1 = args[0].value if args and isinstance(args[0], T.String) else _uname(interp)
    n2 = args[1].value if len(args) > 1 and isinstance(args[1], T.String) else _jname(interp)
    _ipc_off(interp)                                   # one listener at a time
    path = _ipc_path(n1, n2)
    try:
        os.unlink(path)
    except OSError:
        pass
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.bind(path)
    sock.settimeout(0.2)
    # advertise the listener: WHOM (env-manual ch8.3) lists "those MDL jobs
    # listening on the IPC device" by these sidecar name files
    try:
        with open(path + ".who", "w") as f:
            f.write("%s %s\n" % (n1, n2))
    except OSError:
        pass
    inbox, lock, stop = [], threading.Lock(), threading.Event()

    def _reader():
        while not stop.is_set():
            try:
                data, _ = sock.recvfrom(1 << 16)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                msg = json.loads(data.decode("utf-8"))
            except Exception:
                continue
            with lock:
                inbox.append(msg)

    th = threading.Thread(target=_reader, daemon=True)
    interp._ipc = {"sock": sock, "thread": th, "path": path, "names": (n1, n2),
                   "inbox": inbox, "lock": lock, "stop": stop}
    # ensure an enabled "IPC" IHEADER exists with the built-in handler at
    # priority 1 (ch23.4.4), unless the program has already added its own
    from .interrupts import s_handler, _handlers
    ih = s_event(interp, [T.String("IPC"), T.Fix(1)])
    if not _handlers(ih):
        s_handler(interp, [ih, interp.gval("IPC-HANDLER")])
    th.start()
    _arm(interp)                                        # so the EVAL poll delivers
    return T.Atom("T")


def _ipc_off(interp):
    st = getattr(interp, "_ipc", None)
    if not st:
        return
    st["stop"].set()
    try:
        st["sock"].close()
    except OSError:
        pass
    for suffix in ("", ".who"):
        try:
            os.unlink(st["path"] + suffix)
        except OSError:
            pass
    interp._ipc = None
    from .interrupts import _arm
    _arm(interp)


@subr("IPC-OFF")
def s_ipc_off(interp, args):
    """<IPC-OFF> -- stop listening on the IPC device (ch23.4.3)."""
    _ipc_off(interp)
    return T.Atom("T")


def _do_send(interp, args):
    on1 = args[0].value
    on2 = args[1].value
    body = args[2] if len(args) > 2 else T.String("")
    typ = args[3].value if len(args) > 3 and isinstance(args[3], T.Fix) else 0
    mn1 = args[4].value if len(args) > 4 and isinstance(args[4], T.String) else _uname(interp)
    mn2 = args[5].value if len(args) > 5 and isinstance(args[5], T.String) else _jname(interp)
    # carry the addressee (on1,on2) too: the receiver passes it to the handler as a
    # second name pair when it differs from its own UNAME/JNAME (ch23.4.2, 6-arg form)
    frame = json.dumps({"n1": mn1, "n2": mn2, "type": typ, "body": _body_text(body),
                        "on1": on1, "on2": on2})
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        s.sendto(frame.encode("utf-8"), _ipc_path(on1, on2))
        return True
    except (FileNotFoundError, ConnectionRefusedError, OSError):
        return False
    finally:
        s.close()


@subr("SEND")
def s_send(interp, args):
    """<SEND on1 on2 body type mn1 mn2> -- send an IPC message; T if delivered,
    #FALSE () if no one is listening (ch23.4.1)."""
    if len(args) < 2:
        raise MDLError("SEND needs: othern1 othern2 [body type myn1 myn2]", *args)
    return T.Atom("T") if _do_send(interp, args) else T.False_()


@subr("SEND-WAIT")
def s_send_wait(interp, args):
    """<SEND-WAIT othern1 othern2 body type myn1 myn2> -- like SEND, but block
    until the message is accepted, returning T (ch23.4.1: "hangs until someone
    wants it" -- the manual specifies no timeout).

    It retries the send indefinitely (another process may start listening at any
    moment), polling interrupts each slice so emulated timers, ^G, and IPC/GC
    handlers still fire during the wait (ch21.7.1 -- interrupts occur at
    well-defined points, including blocking waits) and can break it via a
    non-local exit.

    Host safety knob: if ``interp.send_wait_timeout`` is set (seconds), give up
    after that long and return #FALSE.  Default None keeps the faithful block."""
    if len(args) < 2:
        raise MDLError("SEND-WAIT needs: othern1 othern2 [body type myn1 myn2]", *args)
    from .interrupts import _poll
    timeout = getattr(interp, "send_wait_timeout", None)
    deadline = None if timeout is None else time.monotonic() + float(timeout)
    while True:
        if _do_send(interp, args):
            return T.Atom("T")
        if deadline is not None and time.monotonic() >= deadline:
            return T.False_()            # host-configured give-up (not faithful default)
        _poll(interp)                    # let armed interrupts fire during the wait
        time.sleep(0.02)


@subr("IPC-HANDLER")
def s_ipc_handler(interp, args):
    """The built-in "IPC" handler (ch23.4.2): print the *body*, sender, and *type*
    (if not 0); if *type* is 1 and *body* a STRING, PARSE and EVAL it."""
    body = args[0] if args else T.String("")
    typ = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    f1 = args[2].value if len(args) > 2 and isinstance(args[2], T.String) else ""
    f2 = args[3].value if len(args) > 3 and isinstance(args[3], T.String) else ""
    # 6-arg form (ch23.4.2): the addressee (whom it is TO) is supplied only when
    # it differs from this process's <UNAME>/<JNAME>; print it too.
    to = ""
    if len(args) > 5:
        t1 = args[4].value if isinstance(args[4], T.String) else ""
        t2 = args[5].value if isinstance(args[5], T.String) else ""
        to = " to %s %s" % (t1, t2)
    from ..printer import princ
    msg = "\n[IPC from %s %s%s%s] %s\n" % (
        f1, f2, ("" if typ == 0 else " type %d" % typ), to, princ(body))
    interp.out.write(msg)
    # ch23.4.2: a type-1 STRING body is PARSEd and EVALed.  The MDL-to-MDL
    # protocol bit (*400000000000*, bit 35 -- what MUDINQ's INQUIRE sends its
    # shielded inquiry with, env-manual ch8.3) marks the same request.
    if (typ == 1 or typ & (1 << 35)) and isinstance(body, T.String):
        from ..reader import Reader
        from .. import eval as _ev
        from ..env import Activation
        # the real IPC-HANDLER is an applied RSUBR, so its application has a
        # FRAME -- MUDINQ's protective shield counts on it (<FRAME <FRAME
        # <FRAME>>> from inside the message, env-manual ch8.3)
        act = Activation(None)
        act.funct = T.Atom("IPC-HANDLER")
        frames = interp.__dict__.setdefault("_frames", [])
        act._below = frames[-1] if frames else _ev.process_bottom(interp)
        act._process = interp.__dict__.get("_current_process")
        frames.append(act)
        try:
            _ev.evaluate(interp, Reader(body.value, interp).read())
        except Exception:
            pass
        finally:
            if frames and frames[-1] is act:
                frames.pop()
            else:
                try:
                    frames.remove(act)
                except ValueError:
                    pass
            act.dead = True
    return T.False_()


def whom_listing():
    """[(n1, n2)...] of the MDL jobs currently listening on the IPC device
    (env-manual ch8.3, the WHOM alias): the advertised listeners in the
    rendezvous directory whose sockets still accept datagrams."""
    jobs = []
    d = _ipc_dir()
    try:
        names = os.listdir(d)
    except OSError:
        return jobs
    for fn in names:
        if not fn.endswith(".who"):
            continue
        sockpath = os.path.join(d, fn[:-4])
        try:
            pair = open(os.path.join(d, fn)).read().split()
        except OSError:
            continue
        if len(pair) != 2:
            continue
        s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            s.sendto(b"", sockpath)             # liveness probe: refused => stale
            jobs.append((pair[0], pair[1]))
        except OSError:
            for p in (sockpath, os.path.join(d, fn)):
                try:
                    os.unlink(p)                # tidy a dead listener's leavings
                except OSError:
                    pass
        finally:
            s.close()
    return sorted(jobs)


def drain_ipc(interp):
    """Move any received IPC messages into the interrupt queue (called from the
    interrupt poll, on the main thread).  Fires "IPC" with (body type from1
    from2)."""
    st = getattr(interp, "_ipc", None)
    if not st:
        return
    with st["lock"]:
        msgs = st["inbox"][:]
        st["inbox"].clear()
    if not msgs:
        return
    from .interrupts import _find_ih, _fire
    from ..reader import Reader
    ih = _find_ih(interp, T.String("IPC"))
    for m in msgs:
        try:
            body = Reader(m.get("body", '""'), interp).read()
        except Exception:
            body = T.String(str(m.get("body", "")))
        hargs = [body, T.Fix(int(m.get("type", 0))),
                 T.String(m.get("n1", "")), T.String(m.get("n2", ""))]
        # 6-arg form: append the addressee pair when the message was sent to a name
        # other than this process's UNAME/JNAME (ch23.4.2)
        on1, on2 = m.get("on1", ""), m.get("on2", "")
        if (on1.upper(), on2.upper()) != (_uname(interp).upper(), _jname(interp).upper()):
            hargs += [T.String(on1), T.String(on2)]
        _fire(interp, ih, hargs)
