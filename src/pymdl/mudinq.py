"""MUDINQ -- the MDL-IPC device interface program (env-manual ch8.3).

Formulates, sends, and receives messages to and from MDLs over the IPC device,
using the vendored INQUIRE package (mdl/inquire.mud) over pymdl's IPC analog
(subrs/ipc.py).  The classic use: asking a busy MDL what it is doing.

    python -m pymdl.mudinq uname jname <expr...>     inquire <expr> at a target
    python -m pymdl.mudinq --status uname jname      the STATUS alias: <STATUS>
    python -m pymdl.mudinq --whom                    the WHOM alias: list the
                                                     MDLs listening on the device

The target PARSEs and EVALs the message inside its protective shield and mails
the result back; MUDINQ prints it when it appears.  The reply arrives as a file
under the shared file root (the current directory, or $PYMDL_FILE_ROOT).
"""
from __future__ import annotations

import io
import os
import sys
import time


def _whom(out):
    from .subrs.ipc import whom_listing
    jobs = whom_listing()
    for n1, n2 in jobs:
        out.write("%s %s\n" % (n1, n2))
    if not jobs:
        out.write("no MDLs listening\n")
    return 0


def main(argv=None, out=None, timeout=10.0):
    """The MUDINQ program; returns a process exit status (1 = no reply)."""
    args = list(sys.argv[1:] if argv is None else argv)
    out = out or sys.stdout
    if args and args[0] == "--whom":
        return _whom(out)
    status_alias = bool(args) and args[0] == "--status"
    if status_alias:
        args = args[1:]
    if len(args) < 2:
        out.write("usage: mudinq uname jname <expr...> | --status uname jname"
                  " | --whom\n")
        return 2
    uname, jname = args[0], args[1]
    expr = " ".join(args[2:]) if len(args) > 2 else ""
    if status_alias or not expr:
        expr = "<STATUS>"                        # the STATUS alias's inquiry

    import pymdl
    from .loader import load_source
    interp = pymdl.new_interpreter()
    interp._file_root = os.environ.get("PYMDL_FILE_ROOT") or os.getcwd()
    interp._uname = "mudinq"
    interp._jname = str(os.getpid())
    buf = io.StringIO()
    interp.out = _Tee(buf, out)
    load_source(interp, path=os.path.join(os.path.dirname(__file__),
                                          "mdl", "inquire.mud"))
    pymdl.evaluate_str('<USE "INQUIRE">', interp)
    pymdl.evaluate_str('<IPC-ON "%s" "%s">' % (interp._uname, interp._jname),
                       interp)
    try:
        r = pymdl.evaluate_str(
            "<INQUIRE \"%s\" \"%s\" %s>" % (uname, jname, expr), interp)
        if isinstance(r, pymdl.types.False_):
            out.write("MUDINQ: no MDL listening as %s %s\n" % (uname, jname))
            return 1
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:       # wait for the acknowledgement
            pymdl.evaluate_str("<SLEEP 0>", interp)
            if "ACKNOWLEDGEMENT" in buf.getvalue():
                return 0
            time.sleep(0.05)
        out.write("MUDINQ: no response from %s %s\n" % (uname, jname))
        return 1
    finally:
        pymdl.evaluate_str("<IPC-OFF>", interp)


class _Tee:
    def __init__(self, *sinks):
        self._sinks = sinks

    def write(self, s):
        for k in self._sinks:
            k.write(s)

    def flush(self):
        for k in self._sinks:
            if hasattr(k, "flush"):
                k.flush()


def main_status(argv=None, out=None, timeout=10.0):
    return main(["--status"] + list(sys.argv[1:] if argv is None else argv),
                out, timeout)


def main_whom(argv=None, out=None):
    return _whom(out or sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
