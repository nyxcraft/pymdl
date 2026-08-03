"""DBMAIN -- the pure-mapping-library user program (env-manual ch4.2.3).

    python -m pymdl.dbmain function arg1 ... argn

runs the DBMAIN *function* (CLISTF, LISTF, FLIST, FIND-FILE, SPEC-FIND,
DELETE, GET-FILE, STATUS -- see the "DBMAIN" pymac package) with the given
arguments over the pymac library.  As on ITS, preceding the jcl with a string
naming an output file routes the listing there:

    python -m pymdl.dbmain '"LISTOF SAVS"' CLISTF
"""
from __future__ import annotations

import io
import sys


def main(argv=None, out=None):
    args = list(sys.argv[1:] if argv is None else argv)
    out = out or sys.stdout
    outfile = None
    if args and args[0].startswith('"') and args[0].endswith('"'):
        outfile = args.pop(0)[1:-1]
    if not args:
        out.write("usage: dbmain [\"output file\"] function [args...]\n")
        return 2
    func, fargs = args[0].upper(), args[1:]

    import pymdl
    interp = pymdl.new_interpreter()
    interp.out = io.StringIO()                   # swallow the USE's L-NOISY note
    pymdl.evaluate_str('<USE "DBMAIN">', interp)
    buf = io.StringIO()
    interp.out = buf
    call = "<%s %s>" % (func, " ".join('"%s"' % a.strip('"') for a in fargs))
    try:
        result = pymdl.evaluate_str(call, interp)
    except Exception as e:
        out.write("DBMAIN: %s: %s\n" % (func, getattr(e, "message", e)))
        return 1
    text = buf.getvalue()
    if outfile:
        open(outfile, "w").write(text)
    else:
        out.write(text)
    return 0 if not isinstance(result, pymdl.types.False_) else 1


if __name__ == "__main__":
    sys.exit(main())
