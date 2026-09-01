"""Compare the ERROR BANNER of a battery of forms on MDL 55 and on pymdl.

Both sides run their real listener, so both print real banners; a PRINC
marker between probes makes the output splittable even when a form succeeds.
Usage:  python3 errsweep.py forms.txt
"""

import os
import pty
import re
import select
import subprocess
import sys
import time

ROOT = "/home/su-nkisseberth/pymdl"
APSIM = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")
ITS = os.path.expanduser("~/mdl-1971-1987/mdl/9006255")
IMAGE = os.path.expanduser("~/its/bin/mudsav/ts.mud55")
MARK = "@@%d@@"


def _echoed_mark(i):
    """Where probe *i* really begins in a transcript.

    NOT the bare marker.  `<PRINC "@@0@@">` PRINCs @@0@@ and then the listener
    prints the VALUE, the STRING "@@0@@" -- so in the OUTPUT the marker appears
    DOUBLED, `@@0@@"@@0@@"`, and only there.  A bare `text.find(MARK % i)`
    takes whichever copy comes first, and under an echoing console that is the
    copy inside the echoed INPUT.

    That is what had this battery reporting 60/60 differ with the era's value
    column showing fragments of its own script.  Anchoring on the doubled form
    works under EITHER console style -- apsim's block echo of the whole piped
    script, and pymdl's interleaved per-form echo -- which is what lets both
    sides keep their own faithful default instead of one being silenced to
    suit the parser."""
    m = MARK % i
    return m + '"' + m + '"'


def _banners(text, n):
    """Split a listener transcript on the markers; return each probe's banner."""
    out = []
    for i in range(n):
        a = text.find(_echoed_mark(i))
        b = text.find(_echoed_mark(i + 1))
        chunk = text[a + len(_echoed_mark(i)) : (b if b > 0 else len(text))]
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        lines = [
            ln
            for ln in lines
            if "LISTENING-AT-LEVEL" not in ln and not ln.startswith("<") and not ln.startswith("@@")
        ]
        if "*ERROR*" in lines:
            j = lines.index("*ERROR*")
            out.append(" ".join(lines[j + 1 :]))
        else:
            out.append("VALUE " + " ".join(lines))
    return out


def era(forms):
    script = "X\033"
    for i, f in enumerate(forms):
        script += '<PRINC "%s">\033' % (MARK % i) + f + "\033"
    script += '<PRINC "%s">\033' % (MARK % len(forms))
    out = subprocess.run(
        [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", IMAGE],
        input=script.encode("latin-1"),
        capture_output=True,
        timeout=900,
        # THE ECHO IS LEFT ON, at apsim's own default.  The first fix here set
        # APSIM_TTY_ECHO=off, which worked by SILENCING ONE SIDE OF A
        # DIFFERENTIAL: apsim echoes the whole piped script before executing
        # any of it, and pymdl's listener echoes each form as it reads it.
        # Turning one off makes the two consoles behave differently in the one
        # test whose whole job is comparing them -- and it hid, rather than
        # fixed, a parser that could not tell input from output.
        # `_echoed_mark` tells them apart, so each keeps its own default.
        #
        # WHICH SHAPE IS FAITHFUL was not obvious and is now measured, on real
        # ITS under KLH10 (peer session, 2026-08-31): three forms typed at an
        # MDL 54 listener were all ECHOED IN FULL and NONE was answered.  If
        # ITS echoed on READ, an echoed form would prove MDL had read it and
        # it would have answered.  So that ITS echoes when the character
        # ARRIVES at the terminal service (%TGPIE), which is apsim's model --
        # not when the program reads it, which is pymdl's.  Both bits exist
        # (%TGMPE is echo-on-read) and ITS picks per job, so neither console
        # is wrong; what is wrong is asserting either is "the ITS shape"
        # without measuring, which is what an earlier version of this comment
        # did.
        #
        # The reusable half: AN ECHOED FORM IS NOT EVIDENCE OF DELIVERY.  A
        # marker must be something only the FAR SIDE can produce -- which is
        # exactly what `_echoed_mark` relies on.
        env=dict(os.environ, APSIM_ITS_ROOT=ITS, APSIM_ILIMIT="4000000000"),
    ).stdout.decode("latin-1")
    return _banners(out, len(forms))


def pymdl(forms):
    master, slave = pty.openpty()
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), TERM="dumb")
    p = subprocess.Popen(
        [sys.executable, "-m", "pymdl.repl"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=ROOT,
        env=env,
        close_fds=True,
    )
    os.close(slave)

    def drain(t):
        got = b""
        end = time.time() + t
        while time.time() < end:
            r, _, _ = select.select([master], [], [], max(0, end - time.time()))
            if not r:
                continue
            try:
                c = os.read(master, 8192)
            except OSError:
                break
            if not c:
                break
            got += c
        return got.decode("latin-1")

    text = drain(9)
    for i, f in enumerate(forms):
        os.write(master, ('<PRINC "%s">' % (MARK % i)).encode() + b"\x1b")
        text += drain(1.5)
        os.write(master, f.encode("latin-1") + b"\x1b")
        text += drain(2.5)
    os.write(master, ('<PRINC "%s">' % (MARK % len(forms))).encode() + b"\x1b")
    text += drain(2)
    try:
        os.close(master)
    except OSError:
        pass
    p.terminate()
    p.wait(timeout=10)
    return _banners(text, len(forms))


# The pymdl listener echoes what it was sent, so a VALUE row can arrive as
#   VALUE "@@3@@"                      (the marker's own echo)
#   VALUE ">$ 5                        (the prompt and activation character)
#   VALUE ">\x1b<FLATSIZE '(1 2) 3>$ #FALSE ()
#                                      (prompt, ESC, the FORM echoed back)
# Only the last is the VALUE.  The third shape was missing until 2026-08-17
# and showed two rows as differing whose values were identical on both sides.
_VMARK = re.compile(r'^VALUE\s*(?:"@@\d+@@"|">\x1b.*?\$|">\$)\s*')


def _norm(banner):
    """Strip the marker/prompt/form echo, which differs between the two
    listeners, so a VALUE row compares on the VALUE alone."""
    return _VMARK.sub("VALUE ", banner.strip()).strip()


if __name__ == "__main__":
    forms = [ln.rstrip("\n") for ln in open(sys.argv[1]) if ln.strip()]
    e, m = era(forms), pymdl(forms)
    bad = 0
    for f, x, y in zip(forms, e, m):
        x, y = _norm(x), _norm(y)
        if x != y:
            bad += 1
            print("FORM  %s\n  era   %s\n  pymdl %s" % (f, x, y))
    print("\n%d/%d differ" % (bad, len(forms)))
