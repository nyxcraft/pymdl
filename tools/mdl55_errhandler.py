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

ROUND 2 (2026-08-31) extended the event stream to four witnesses -- banners
with their PROCESS/INT-LEVEL numbers, <<MARKER>>s PRINCed by the probes, and
bare integer result lines -- and seven probes: RETRY (which RE-SIGNALS, never
re-evaluates), UNWIND cleanup on both a real non-local exit and an
ERRET-value resume (which is NOT an exit: the failing call returns the value
and the computation runs on), the ch21.8.11 "ERROR" interrupt, INT-LEVEL in
the banner, and per-process level counting.  It found two engine divergences
(the banner said PROCESS 1 at a global level count, and a retried level never
re-announced), both fixed against measurement; mutation round 2 planted each
fix's reversal plus a cleanup suppression in a scratch src/, all three caught.

ROUND 3 (2026-08-31) reached ^G and the ch21.8.11 handler's two outcomes.  ^G
IS reachable through a piped console -- a bare BEL in the stream -- and it is
a REAL error on the era: CONTROL-G? at a NEW level.  It is sent FIRST in a
probe on purpose, because ^G also flushes pending console input, and that
timing is a separate question from this one.  Two more engine divergences
found and fixed: ^G wrote a hand-made banner string with the wrong atom and no
level, and the ERROR-interrupt handler was pushed on the error-level stack --
which made `.LERR` point at the handler, so a bare <ERRET v> resumed the
computation where the era strips to the REP's LISTEN.  (A handler that really
means to recover names the error's FRAME, its own first argument, and
<ERRET 99 <1 .A>> does resume, answering 99 -- measured both ways.)  Mutation
round 3: the ^G banner restored, the handler re-pushed as a level, and the
depth-1 ERRET conversion un-guarded -- all three caught.

ROUND 4 took the ch16.8 quit characters and found two more: ^S answers a bare
T at TOP level only (its ERRET names .LERR, which there is the REP's own
LISTEN; at a real error level the same ERRET RESUMES the erring call), and ^O
is ^S only OFF ITS, which is what 16.8's parenthesis says.  Both probes agreed
BEFORE the fixes were real, because the value witness matched bare INTEGER
lines and ^S's whole observable is a bare `T` -- mutation round 4 missed both
until `T` joined the pattern.

ROUND 5 (2026-08-31) took ERRET ACROSS processes (ch20.8), and all four probes
agreed first time -- the machinery was already faithful.  One of them had to be
REBUILT to be worth anything: `<ERRET v .ACT>` into a suspended process makes
that ACTIVATION return, and with a PROG whose body is only its <RESUME> that is
indistinguishable from delivering the value at the sleep point, so the first
probe could not see the difference and the mutation that swapped them was
MISSED.  Putting a <PRINC "<<AFTER>>"> after the RESUME separates them -- the
era prints no marker, so the PROG returns -- and the mutation is caught.  A
probe that cannot fail is not evidence, even when the sweep is green.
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
    # -- round 2 (2026-08-31): RETRY, UNWIND, the ch21.8.11 interrupt,
    #    INT-LEVEL and PROCESS in the banner -----------------------------
    # RETRY re-runs the LEVEL, and the strip pops the level's own bindings:
    # the <SET QQ 5> made at level 2 is GONE, so the error recurs -- at
    # level 2 again, not 3 (the re-run replaces the level, not nests it)
    ("retry-reruns-the-level", ["<+ 1 .QQ>", "<SET QQ 5>", "<RETRY>", "<+ 2 2>"]),
    # <ERRET 0> RESUMES the interrupted computation: the failing + returns
    # 0, the PROG runs on and answers 9 -- so no non-local exit crossed the
    # UNWIND and the cleanup must NOT run (no M:CLEAN, V:9 present)
    (
        "erret-value-resumes",
        ['<UNWIND <PROG () <+ 1 FOO> 9> <PRINC "<<CLEAN>>">>', "<ERRET 0>", "<+ 2 2>"],
    ),
    # bare <ERRET> IS a non-local exit past the UNWIND: cleanup runs
    (
        "unwind-cleanup-on-bare-erret",
        ['<UNWIND <PROG () <+ 1 FOO> 9> <PRINC "<<CLEAN>>">>', "<ERRET>", "<+ 2 2>"],
    ),
    ("unwind-skipped-on-normal-return", ['<UNWIND 9 <PRINC "<<CLEAN>>">>', "<+ 2 2>"]),
    # ch21.8.11: an "ERROR" handler observes the error BEFORE the banner;
    # returning (no DISMISS, no ERRET) lets it fall through to the listener
    (
        "error-interrupt-observes",
        [
            '<ON "ERROR" #FUNCTION (("TUPLE" A) <PRINC "<<SAW>>">) 1>',
            "<+ 1 FOO>",
            "<ERRET 0>",
            "<+ 2 2>",
        ],
    ),
    # the banner appends INT-LEVEL while it is nonzero
    ("int-level-in-banner", ["<INT-LEVEL 1>", "<+ 1 FOO>", "<ERRET 0>"]),
    # levels are counted PER PROCESS: a fresh process's first error is
    # LISTENING-AT-LEVEL 1 PROCESS 2
    (
        "error-in-process-2",
        ["<SETG P2 <PROCESS #FUNCTION ((X) <+ 1 FOO>)>>", "<RESUME 0 ,P2>"],
    ),
    # -- round 3 (2026-08-31): ^G, and the ch21.8.11 handler's two outcomes --
    # ^G "acts as if an error had occurred" (1.2) and really is one: the
    # appendix-4 atom CONTROL-G? and a NEW level.  Sent FIRST in the queue on
    # purpose -- ^G also flushes pending console input, so a form typed before
    # it never prints, and that timing is a different question from this one.
    ("control-g-is-a-real-error", ["\x07", "<+ 2 2>"]),
    # ^S (16.8) stops what is happening and returns to .LERR\ !-INTERRUPTS
    # answering the ATOM T -- at top level that level is the REP's own LISTEN,
    # so T lands where the REP prints values: `T`, and no banner.  Contrast the
    # evaluated <ERRET 0> below, which answers the LISTENING line instead.
    ("control-s-answers-T", ["\x13", "<+ 2 2>"]),
    # ^O is NOT ^S on ITS: 16.8 grants it that effect only "in the Tenex and
    # Tops-20 versions", and the 55 under ITS answers nothing at all
    ("control-o-is-not-control-s-on-its", ["\x0f", "<+ 2 2>"]),
    ("control-g-then-erret", ["\x07", "<ERRET 0>", "<+ 2 2>"]),
    # a handler that TAKES CARE of the error (<INT-LEVEL 0> then <ERRET>)
    # suppresses the banner entirely -- no *ERROR*, no new level
    (
        "handler-takes-over",
        [
            '<ON "ERROR" #FUNCTION (("TUPLE" A) <PRINC "<<SAW>>"> <INT-LEVEL 0> <ERRET 99>) 1>',
            "<+ 1 FOO>",
            "<+ 2 2>",
        ],
    ),
    # DISMISS ends the handler's ACTION LIST but does not take care of the
    # error: the banner and the level follow anyway
    (
        "handler-dismiss-still-errors",
        [
            '<ON "ERROR" #FUNCTION (("TUPLE" A) <PRINC "<<SAW>>"> <DISMISS 5>) 1>',
            "<+ 1 FOO>",
            "<ERRET 0>",
            "<+ 2 2>",
        ],
    ),
    # 21.8.11 hands the handler the error's FRAME, then the ERROR arguments
    # SPREAD -- three for <+ 1 FOO> (frame, ARG-WRONG-TYPE, +)
    (
        "handler-gets-frame-then-args",
        [
            '<ON "ERROR" #FUNCTION (("TUPLE" A) <PRINC "<<N>>"> <PRINC <LENGTH .A>>'
            ' <PRINC "<<T>>"> <PRINC <TYPE <1 .A>>>) 1>',
            "<+ 1 FOO>",
            "<ERRET 0>",
        ],
    ),
    # -- round 5 (2026-08-31): ERRET ACROSS processes (ch20.8) --------------
    # MAIN <ERRET v .ACT> into a SUSPENDED process's PROG activation restarts
    # that process; its own <RESUME 77 <MAIN>> is what MAIN then sees, so the
    # value MAIN reads is 77 and not the 99 it sent.
    (
        "erret-into-a-suspended-process",
        [
            "<SETG P3 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>> <RESUME 77 <MAIN>>>>>",
            "<SET A2 <RESUME 0 ,P3>>",
            "<ERRET 99 .A2>",
            "<+ 2 2>",
        ],
    ),
    # and it is the PROG that RETURNS, not the RESUME that answers: the PROG
    # body continues past its <RESUME> only if the value was delivered at the
    # sleep point, and MDL 55 prints no <<AFTER>> -- so <ERRET v .ACT> makes
    # THAT ACTIVATION return, skipping the rest of its body.  (Without the
    # trailing PRINC the two deliveries are observationally identical, which
    # is why the probe above cannot see the difference and this one can.)
    (
        "erret-into-a-process-returns-the-prog",
        [
            "<SETG P6 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>"
            ' <PRINC "<<AFTER>>">> <RESUME 77 <MAIN>>>>>',
            "<SET A6 <RESUME 0 ,P6>>",
            "<ERRET 99 .A6>",
            "<+ 2 2>",
        ],
    ),
    # the restarted process then ERRS: the level it opens is ITS level, so the
    # banner reads LEVEL 1 PROCESS 2 -- cross-process transfer and per-process
    # level counting in one probe
    (
        "erret-into-a-process-that-then-errs",
        [
            "<SETG P4 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>> <+ 1 FOO>>>>",
            "<SET A4 <RESUME 0 ,P4>>",
            "<ERRET 5 .A4>",
            "<ERRET 0>",
            "<+ 2 2>",
        ],
    ),
    # and the process is left RESUMABLE afterwards.  Asked as an ==? so the
    # answer is a bare T, which the event stream can see -- a bare atom line
    # like RESUMABLE is not a witness, and comparing two invisible answers is
    # how the ^S probes agreed vacuously in round 4.
    (
        "process-is-resumable-after-erret-in",
        [
            "<SETG P5 <PROCESS <FUNCTION (X) <PROG A () <RESUME .A <MAIN>>> <RESUME 8 <MAIN>>>>>",
            "<SET A5 <RESUME 0 ,P5>>",
            "<ERRET 1 .A5>",
            "<==? <STATE ,P5> RESUMABLE>",
        ],
    ),
    # ERRET out of a level that belongs to ANOTHER process
    (
        "erret-from-process-2",
        [
            "<SETG P2 <PROCESS #FUNCTION ((X) <+ 1 FOO>)>>",
            "<RESUME 0 ,P2>",
            "<ERRET 0>",
            "<+ 2 2>",
        ],
    ),
]

# The event stream compares FOUR kinds of witness, in order of appearance:
#   ERR            an *ERROR* banner opened
#   L2.P1[.I1]     LISTENING-AT-LEVEL 2 PROCESS 1 [INT-LEVEL 1] -- the level,
#                  the PROCESS and any INT-LEVEL are all part of the event,
#                  because the era counts levels PER PROCESS (an error in a
#                  fresh process banners LEVEL 1 PROCESS 2) and appends
#                  INT-LEVEL while it is nonzero (both measured 2026-08-31)
#   M:CLEAN        a probe-planted <PRINC "<<CLEAN>>"> marker -- how UNWIND
#                  cleanup and interrupt handlers become visible to a
#                  transcript comparison that would otherwise only see banners
#   V:9 / V:T      a bare RESULT line -- how "ERRET 0 resumed the computation
#                  and the PROG answered 9" differs from "ERRET returned to the
#                  listener".  `T` is in the pattern because ^S's whole
#                  observable IS a bare T (16.8): with integers alone, the ^S
#                  and ^O probes compared two empty streams and agreed
#                  vacuously -- mutation round 4 caught that, not the sweep.
_EVENT = re.compile(
    r"\*ERROR\*"
    r"|LISTENING-AT-LEVEL\s+(\d+)\s+PROCESS\s+(\d+)(?:\s+INT-LEVEL\s+(\d+))?"
    r"|<<([A-Z0-9-]+)>>"
    r"|^\s*(-?\d+|T)\s*$",
    re.M,
)


def events(text):
    out = []
    for m in _EVENT.finditer(text or ""):
        if m.group(4) is not None:
            out.append("M:%s" % m.group(4))
        elif m.group(5) is not None:
            out.append("V:%s" % m.group(5))
        elif m.group(1) is not None:
            tok = "L%s.P%s" % (m.group(1), m.group(2))
            if m.group(3) is not None:
                tok += ".I%s" % m.group(3)
            out.append(tok)
        else:
            out.append("ERR")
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
        item = rest.pop(0)
        if item in ("\x13", "\x0f"):
            # ^S / ^O are CONSOLE events too (ch16.8), delivered as the "CHAR"
            # interrupt the moment they arrive -- repl.fire_quit is the very
            # function the interactive driver calls.
            from pymdl import repl as _repl

            _repl.fire_quit(ip, item)
            return _read_line()
        if item == "\x07":
            # ^G is a CONSOLE event, not a form: the terminal driver fires it
            # the moment the character arrives.  repl.fire_control_g is the very
            # function the interactive REPL calls, and the level it opens reads
            # the REST of this queue -- which is what typing after a ^G does.
            from pymdl import repl as _repl

            _repl.fire_control_g(ip)
            return _read_line()
        return item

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
