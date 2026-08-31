#!/usr/bin/env python3
"""Differential pymdl's ERROR HANDLER against MDL 55, in ONE STATEFUL session.

tools/mdl55_errors.py compares the NAME an error reports.  This compares what
the handler DOES afterwards: which level you land at, whether a nested error
stacks, what a bare <ERRET> does as against <ERRET value>, and what a level can
see of itself.  All of that is stateful, so each probe is a SEQUENCE of forms
run in one interpreter per side.

    PYTHONPATH=src python3 tools/mdl55_errhandler.py            # all probes
    PYTHONPATH=src python3 tools/mdl55_errhandler.py -v         # show agreements
    PYTHONPATH=src python3 tools/mdl55_errhandler.py -r NAME    # raw transcripts

WHY IT DOES NOT USE ask.py, WHICH IS THE WHOLE DIFFICULTY.  ask.py is a FLOAD
harness: it writes the expressions into MUDSYS;MUDDLE INIT, boots with
stdin=DEVNULL, and an error "abandons the rest of the FLOAD ... and starts a
fresh interpreter at the next one" (its own docstring).  So ACROSS AN ERROR the
era side is not one session at all.  Asked through it, <+ 1 FOO> <+ 2 BAR>
<+ 3 BAZ> answers LEVEL 2 three times -- which reads exactly like "MDL 55 never
stacks levels" and is really three fresh interpreters each erring once.  Two
earlier versions of this tool were built on that reading and measured nothing;
the second one "found" eleven differences that were all the oracle restarting.

WHAT MAKES THIS ONE STATEFUL.  Only the channel width goes in the init file,
and the forms are fed on apsim's STDIN.  MDL reads the file, listens, finds a
terminal, and when an error drops it to LISTENING-AT-LEVEL 2 the NEXT form is
read BY THAT LEVEL, exactly as from a 1980 console -- so an ERRET returns to a
level that is still there.  Each form is terminated by ESC, not newline: the
era console activates on altmode, and a newline-fed session sits at
LISTENING-AT-LEVEL 1 having read nothing at all (which this harness first
reported as "the era evaluated nothing", a third way to measure nothing).

pymdl is driven through its own REP -- errctl._listen_loop over a _read_line
queue -- so level 1 and every nested level read from ONE stream, which is what
a terminal is.  Driving it a form at a time instead gives the nested level no
input, it falls straight out, and the transcript shows a value where the era
shows a level: a fourth way, and the one that looked most like a defect.

Compared: the ordered sequence of (*ERROR*) and (LISTENING-AT-LEVEL n) events
in one transcript per side.

MUTATION-TESTED (2026-08-30), because a sweep that agrees 16/16 is exactly the
kind of zero this project has been burned by.  Three defects planted in a
scratch copy of src/, each caught: bare ERRET returning into its level instead
of re-entering the top (L1 ERR L2 vs the era's L1 ERR L2 L1), LERR bound under
the spaceless name (an extra UNBOUND-VARIABLE level, and no FRAME printed), and
the level counter frozen at 2 (L2 L2 L2 -- which is also, usefully, the exact
signature the ask.py harness produced for a different reason).
"""

import os
import re
import subprocess
import sys

PYMDL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PYMDL, "src"))
sys.path.insert(0, os.path.join(PYMDL, "tests"))
import test_mdl55_oracle as _o  # noqa: F401  (puts ask.py on sys.path)

PROBES = [
    # the level machinery itself
    ("nested-levels", ["<+ 1 FOO>", "<+ 2 BAR>", "<+ 3 BAZ>"]),
    ("erret-value", ["<+ 1 FOO>", "<ERRET 99>", "<+ 1 1>"]),
    ("erret-bare", ["<+ 1 FOO>", "<ERRET>", "<+ 1 1>"]),
    ("nested-then-erret", ["<+ 1 FOO>", "<+ 2 BAR>", "<ERRET>", "<ERRET>", "<+ 1 1>"]),
    ("listen-level", ["<LISTEN>", "<+ 1 1>", "<ERRET 7>", "<+ 2 2>"]),
    # ERROR the SUBR
    ("explicit-error", ["<ERROR MY-ERROR 1 2>", "<ERRET>", "<+ 1 1>"]),
    ("error-no-irritants", ["<ERROR LONELY>", "<ERRET>", "<+ 1 1>"]),
    ("error-is-atom", ["<ERROR BAD-ARGUMENT>", "<ERRET>", "<+ 1 1>"]),
    ("error-in-error", ["<+ 1 FOO>", "<ERROR SECOND>", "<ERRET>", "<ERRET>", "<+ 1 1>"]),
    # what a level can SEE
    ("lerr-plain", ["<+ 1 FOO>", "<TYPE .LERR>", "<ERRET>", "<+ 1 1>"]),
    ("lerr-interrupts", ["<+ 1 FOO>", r"<TYPE .LERR\ !-INTERRUPTS>", "<ERRET>", "<+ 1 1>"]),
    ("frame-type", ["<+ 1 FOO>", "<TYPE <FRAME>>", "<ERRET>", "<+ 1 1>"]),
    ("args-in-level", ["<+ 1 FOO>", "<ARGS <FRAME>>", "<ERRET>", "<+ 1 1>"]),
    ("funct-in-level", ["<DEFINE G () <+ 1 FOO>>", "<G>", "<FUNCT <FRAME>>", "<ERRET>"]),
    # recovery
    ("retry-after-set", ["<DEFINE F (A) <+ .A 1>>", "<F FOO>", "<ERRET 5>", "<+ 1 1>"]),
    ("unwind-runs", ['<UNWIND <+ 1 FOO> <PRINC "CLEAN">>', "<ERRET>", "<+ 1 1>"]),
    ("errors-oblist", ['<TYPE <LOOKUP "BAD-ARGUMENT" <ERRORS>>>', "<+ 1 1>"]),
]

_EVENT = re.compile(r"\*ERROR\*|LISTENING-AT-LEVEL\s+(\d+)")


def events(text):
    out = []
    for m in _EVENT.finditer(text or ""):
        out.append("ERR" if m.group(1) is None else "L%s" % m.group(1))
    return out


def era_session(forms, timeout=120):
    """One MDL 55, forms typed at its TERMINAL, whole transcript back."""
    import ask

    vendored = os.path.join(PYMDL, "tests", "data", "era", "mdl", "7005458", "mudsav", "ts.mud55")
    kw = {}
    try:
        default = ask.paths.BUILD
    except AttributeError:
        default = None
    built = default and os.path.exists(os.path.join(default, "mudsys", "muddle.dump"))
    if not built and os.path.exists(vendored):
        kw["image"] = vendored
    it = ask.Interpreter(None, **kw)

    init = os.path.join(it.build, "mudsys", "muddle.init")
    with open(init, "w") as f:
        f.write("<PUT ,OUTCHAN 13 10000>\n")
    try:
        p = subprocess.run(
            [it.apsim, "-u", "its", "-p", "u36", "-f", "pdump", it.image],
            input="".join(f + "\x1b" for f in forms),
            capture_output=True,
            text=True,
            timeout=timeout,
            preexec_fn=ask._memcap,
            env=dict(
                os.environ,
                APSIM_ITS_ROOT=it.build,
                APSIM_ITS_SNAME="mudsys",
                APSIM_ITS_PACK="u36",
                # A DIFFERENTIAL WANTS THE QUIET STREAM.  apsim echoes console
                # input as ITS does (pdp10-xdev 3048247), and echo is ON for a
                # pipe, so without this the forms we TYPE appear in the
                # transcript we then search.  Today that is harmless -- no probe
                # contains "*ERROR*" or "LISTENING-AT-LEVEL" as text, verified
                # 2026-08-30 -- but it is luck, not a property: a probe that
                # ever mentioned one would match its own echo before MDL had
                # evaluated anything.  That is not hypothetical; it is how the
                # apsim session misread an AGC test, its expect script matching
                # the 200000 in the line being typed.  Turn echo off here and
                # the question cannot arise; a transcript meant to SHOW a
                # session, rather than be compared, should leave it on.
                APSIM_TTY_ECHO="off",
            ),
        )
        return p.stdout
    except subprocess.TimeoutExpired as e:
        return (
            (e.stdout or "")
            if isinstance(e.stdout, str)
            else (e.stdout or b"").decode("utf-8", "replace")
        )
    finally:
        os.unlink(init)


def pymdl_session(forms):
    """pymdl's own REP over the same stream: level 1 and every nested level
    read from ONE queue, which is what a terminal is."""
    import io

    import pymdl
    from pymdl.subrs.errctl import _listen_loop

    ip = pymdl.new_interpreter()
    ip.interactive_errors = True
    buf = io.StringIO()
    ip.out = buf
    rest = list(forms)

    def _read_line():
        if not rest:
            raise SystemExit
        return rest.pop(0)

    ip._read_line = _read_line
    # repl.interactive() announces level 1 before reading; the era prints it at
    # boot.  Driving _listen_loop directly skips it, so emit it here or every
    # probe differs by one leading L1 that is not a defect.
    buf.write("LISTENING-AT-LEVEL 1 PROCESS 1\n")
    try:
        _listen_loop(ip, None)
    except SystemExit:
        pass
    except BaseException as e:
        buf.write("\n;ESCAPED %s: %s\n" % (type(e).__name__, e))
    return buf.getvalue()


def main():
    verbose = "-v" in sys.argv
    raw = "-r" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    agree = differ = failed = 0
    for name, forms in PROBES:
        if only and name not in only:
            continue
        try:
            era_txt = era_session(forms)
        except Exception as e:
            print("%-20s ERA HARNESS FAILED: %s: %s" % (name, type(e).__name__, e))
            failed += 1
            continue
        if "LISTENING-AT-LEVEL" not in era_txt:
            print("%-20s ERA GAVE NO LISTENER OUTPUT (not a reading)" % name)
            failed += 1
            if raw:
                print("--- era raw ---\n%s\n---" % era_txt[:2000])
            continue
        my_txt = pymdl_session(forms)
        ee, me = events(era_txt), events(my_txt)
        if ee == me:
            agree += 1
            if verbose:
                print("=== %-20s agree   %s" % (name, " ".join(ee)))
            continue
        differ += 1
        print("\n=== %s ===" % name)
        print("   forms: %s" % " ".join(forms))
        print("   era   %s" % " ".join(ee))
        print("   pymdl %s" % " ".join(me))
        if raw:
            print("--- era raw ---\n%s" % era_txt)
            print("--- pymdl raw ---\n%s" % my_txt)
    print("\n%d probes agree, %d differ, %d HARNESS FAILED" % (agree, differ, failed))
    return 1 if (differ or failed or not (agree + differ)) else 0


if __name__ == "__main__":
    sys.exit(main())
