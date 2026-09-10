"""One MDL 55 on apsim, driven a form at a time from Python -- the era terminal.

Every tool that asks MDL 55 itself a question (era_oracle's `collect`,
era_saves, the probes that measured FLOAD's INCHAN or REMOVE's atom identity)
needs the same thing: boot the ITS image, wait for the listener, perhaps
RESTORE a saved compiler, then type forms and read each answer back.  Four
tools carried their own copy of that driver; this is the one copy.

    from era_session import EraSession
    with EraSession(save="ECOMP") as s:      # the compiler image
        s.step("<SET REDEFINE T>")
        print(s.step("<COMPILE FOO>", budget=900))

    python tools/era_session.py '<+ 1 2>' '<TYPE .OBLIST>'          # bare MDL 55
    python tools/era_session.py --save ECOMP '<GASSIGNED? DSKDATE>' # in an image

HOW A STEP WORKS.  MDL 55 reads ESC-activated forms, so a form is sent with
an ESC after it, followed by a second form that PRINCs a unique marker; the
answer is everything read up to that marker.  The marker is built with
<STRING "@@K" "n@@"> so its text never appears in an echoed input line.  An
error leaves the listener at LISTENING-AT-LEVEL 2, which the caller sees in
the text and answers with <ERRET> (era_oracle does); nothing here retries.

WHAT IT NEEDS.  apsim (PYMDL_APSIM, default ~/pdp10-xdev/bin/pdp10-apsim) and
a WRITABLE copy of the ITS root (PYMDL_ERA_ROOT, default
~/scratch/pymdl/era-root -- MDL writes there: RESTORE, PRINTB, GC-DUMP), with
mudsav/ts.mud55 in it and the .55save images for --save.  The memory cap
comes from ~/mdl/tools/ask.py when present, as it always did.
"""

import os
import select
import subprocess
import sys
import time

R = os.environ.get("PYMDL_ERA_ROOT", os.path.expanduser("~/scratch/pymdl/era-root"))
APSIM = os.environ.get("PYMDL_APSIM", os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim"))


def _memcap():
    """ask.py's RLIMIT for the guest, when the mdl55 tools are present."""
    sys.path.append(os.path.expanduser("~/mdl/tools"))
    try:
        import ask

        return ask._memcap
    except Exception:
        return None


class EraSession:
    """A running MDL 55.  ``step(form)`` answers a form; ``alive`` says whether
    the guest is still there; ``transcript`` holds every read, tagged."""

    def __init__(self, save=None, log=None, stderr=None, echo=False, boot_budget=90):
        self.log = log or (lambda m: None)
        self.seq = 0
        self.transcript = []
        env = dict(os.environ, APSIM_ITS_ROOT=R, APSIM_ITS_SNAME="mudsys", APSIM_ITS_PACK="u36")
        if not echo:
            env["APSIM_TTY_ECHO"] = "off"
        self.p = subprocess.Popen(
            [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", R + "/mudsav/ts.mud55"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr if stderr is not None else subprocess.DEVNULL,
            preexec_fn=_memcap(),
            env=env,
        )
        self.fd = self.p.stdout.fileno()
        self.read_until(["LISTENING-AT-LEVEL 1"], boot_budget, "boot")
        # " PROCESS 1", the rest of the banner line, or it leaks into the first answer
        self.read_until(["\n"], 3, "boot tail", silence=None)
        self.restored = None
        if save:
            self.restored = self.restore(save)

    @property
    def alive(self):
        return self.p.poll() is None

    def read_until(self, needles, budget, tag="", silence=120):
        """Everything the guest prints until one of ``needles`` appears, the
        budget runs out, or the guest exits.  Logs long silences."""
        got = b""
        end = time.time() + budget
        bn = [n.encode() for n in needles]
        last = time.time()
        while time.time() < end:
            if not self.alive:
                self.log("%s: guest exited (code %s)" % (tag, self.p.returncode))
                break
            r, _, _ = select.select([self.fd], [], [], 2.0)
            if r:
                ch = os.read(self.fd, 4096)
                if not ch:
                    break
                got += ch
                last = time.time()
                if any(n in got for n in bn):
                    break
            elif silence and time.time() - last > silence:
                self.log("%s: %ds silence" % (tag, silence))
                last = time.time()
        txt = got.decode("ascii", "replace")
        self.transcript.append("----- %s -----\n%s" % (tag, txt))
        return txt

    def send(self, form):
        self.p.stdin.write((form + "\x1b").encode())
        self.p.stdin.flush()

    def step(self, form, budget=300, tag=""):
        """Type ``form``, then a marker; answer everything up to the marker."""
        self.seq += 1
        mark = "@@K%d@@" % self.seq
        self.send(form)
        self.send('<PRINC <STRING "@@K" "%d@@">>' % self.seq)
        return self.read_until([mark], budget, tag or form[:24])

    def restore(self, save, budget=300):
        """<RESTORE save "55SAVE" "DSK" "MUDSAV">; True when the image said
        NOW READY."""
        self.send('<RESTORE "%s" "55SAVE" "DSK" "MUDSAV">' % save.upper())
        txt = self.read_until(["NOW READY", "UNAVAILABLE"], budget, "restore " + save)
        return "NOW READY" in txt

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=15)
        except Exception:
            self.p.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save", default=None, help="a MUDSAV;*.55SAVE image to RESTORE first")
    ap.add_argument("--budget", type=int, default=300, help="seconds per form")
    ap.add_argument("forms", nargs="+")
    a = ap.parse_args(argv)
    with EraSession(save=a.save, log=lambda m: print("  ;" + m)) as s:
        if a.save and not s.restored:
            print("restore of %s failed" % a.save)
            return 1
        for f in a.forms:
            txt = s.step(f, a.budget)
            body = " ".join(txt.replace("\x1b", "").split())
            body = body.split("@@K")[0].strip()
            print("  %-44s -> %s" % (f, body[:2000]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
