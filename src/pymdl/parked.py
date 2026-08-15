"""Mid-program SAVE that RESUMES: the parked-world backend (ch11.6.2).

The era's SAVE wrote the whole address space, control stack included, so
RESTORE could let the SAVE call return "RESTORED" inside the running
program.  A host snapshot cannot carry the Python control stack -- but a
LIVE PROCESS can.  So a mid-program <SAVE file> forks: the parent
continues normally (SAVE returns "SAVED"), and a detached child --
holding the full control stack at the SAVE call, the one thing no
snapshot serializes -- parks on a unix socket named for the save file.

A later session's <RESTORE file> finds the socket, hands over its own
stdin/stdout/stderr (SCM_RIGHTS), and the parked child wakes INSIDE the
SAVE call, returns "RESTORED", and continues the program on the
adopter's terminal; the adopting process just relays its lifetime.
When the parked world is gone (reboot, killed), RESTORE falls back to
the snapshot file -- today's top-level semantics, unchanged.

No external tools: checkpoint/restore engines were surveyed first
(docs/IDEA-mid-program-save.md) and CRIU is structurally impossible on
this host (WSL2's init wraps EVERY process, PID 1 included, in a seccomp
filter, and the kernel refuses PTRACE_O_SUSPEND_SECCOMP from a filtered
tracer); DMTCP works but drags a coordinator daemon and launcher
coupling.  fork(2) needs neither.  The one honest limit: a parked world
lives within one boot; the caveat that job-control signals reach the
adopter, not the parked program, comes with the terminal handoff.

Parking is OPT-IN (interp._park_saves, set by the repl): a batch/test
session forking a child per SAVE would leak parked worlds.
"""
from __future__ import annotations

import array
import os
import socket
import sys


def _sock_path(path):
    return path + ".park"


def _pid_path(path):
    return path + ".park.pid"


def park_after_save(interp, path):
    """Fork a parked world for the save at *path*.  Returns "SAVED" in the
    continuing session and "RESTORED" in the woken parked child."""
    _kill_stale(path)
    sp = _sock_path(path)
    try:
        os.unlink(sp)
    except OSError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        srv.bind(sp)
    except OSError:
        srv.close()
        return "SAVED"                       # unsocketable path: no park
    srv.listen(1)

    pid = os.fork()
    if pid:
        # the continuing session: reap the middle fork, keep going
        srv.close()
        os.waitpid(pid, 0)
        return "SAVED"

    # middle child: detach the park from the session's process tree
    if os.fork():
        os._exit(0)
    os.setsid()
    try:
        with open(_pid_path(path), "w") as f:
            f.write(str(os.getpid()))
    except OSError:
        pass
    # quiet stdio while parked (the adopter's fds replace these on wake)
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    os.close(devnull)

    conn, _ = srv.accept()                   # THE PARK: blocks, maybe for days
    srv.close()
    try:
        os.unlink(sp)
    except OSError:
        pass
    try:
        os.unlink(_pid_path(path))
    except OSError:
        pass
    fds = _recv_fds(conn, 3)
    interp._park_conn = conn                 # keeps the adopter's wait alive
    if len(fds) == 3:
        sys.stdout.flush()
        sys.stderr.flush()
        for i, fd in enumerate(fds):
            os.dup2(fd, i)
            os.close(fd)
    return "RESTORED"


def adopt(path):
    """Adopt the parked world for *path*: hand it this process's terminal
    and relay its lifetime.  On success NEVER RETURNS (exits with the
    program).  Returns False when no live park exists (caller falls back
    to the snapshot)."""
    sp = _sock_path(path)
    if not os.path.exists(sp):
        return False
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        conn.connect(sp)
    except OSError:
        try:
            os.unlink(sp)                    # a dead park's leftover socket
        except OSError:
            pass
        return False
    sys.stdout.flush()
    sys.stderr.flush()
    _send_fds(conn, [0, 1, 2])
    # the program now runs in the parked child on OUR terminal; hold the
    # session open until it finishes (socket EOF), then leave quietly
    try:
        while conn.recv(4096):
            pass
    except OSError:
        pass
    os._exit(0)


def _kill_stale(path):
    """A re-SAVE under the same name supersedes any earlier parked world."""
    import signal
    try:
        pid = int(open(_pid_path(path)).read().strip())
    except (OSError, ValueError):
        return
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        os.unlink(_pid_path(path))
    except OSError:
        pass


def _send_fds(sock, fds):
    sock.sendmsg([b"\x01"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                              array.array("i", fds))])


def _recv_fds(sock, n):
    fds = array.array("i")
    msg, ancdata, _flags, _addr = sock.recvmsg(1, socket.CMSG_LEN(n * 4))
    for level, ctype, data in ancdata:
        if level == socket.SOL_SOCKET and ctype == socket.SCM_RIGHTS:
            fds.frombytes(data[:len(data) - (len(data) % 4)])
    return list(fds)
