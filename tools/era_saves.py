"""Compile ZV3 with EVERY archived MIT compiler image, not just pcomp.

9006255/mudsav carries three: pcomp.55save (the one the oracle has always
restored), ecomp.55save and npcomp.55save.  If some MIT build fails ZV3 the
way ours does, the failure is a property of a compiler REVISION and not of
our engine; if all three take it, the engine hypothesis gets stronger.  Far
cheaper than building a compiler from source, and it tests the same thing.

ZQ is compiled alongside as the control -- it is single-exit, so every stack
so far has compiled it, and its code is the byte-level comparison point.
"""

import os
import select
import subprocess
import sys
import time

sys.path.append(os.path.expanduser("~/mdl/tools"))
import ask

R = os.environ.get("PYMDL_ERA_ROOT", os.path.expanduser("~/scratch/pymdl/era-root"))
APSIM = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")
# durable: the session scratchpad gets reset mid-run
SC = os.path.expanduser("~/scratch/pymdl")
os.makedirs(SC, exist_ok=True)
T0 = time.time()

ZQ = "<DEFINE ZQ (SLOTS) #DECL ((SLOTS) LIST) <SET SLOTS (!.SLOTS)> .SLOTS>"
ZV3 = (
    '<DEFINE ZV3 (FRM SLOTS "OPTIONAL" (FIRST? <>)) '
    "#DECL ((FRM) LIST (SLOTS) LIST) "
    "<COND (<NOT .FIRST?> .SLOTS) "
    "(<SET SLOTS (!.SLOTS)> "
    "<MAPF <> <FUNCTION (X) <SET SLOTS (.X !.SLOTS)>> .FRM> "
    ".SLOTS)>>"
)


def log(m):
    print("[%5.0fs] %s" % (time.time() - T0, m), flush=True)


def session(save, out):
    p = subprocess.Popen(
        [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", R + "/mudsav/ts.mud55"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=open(SC + "/era_saves_err.txt", "ab"),
        preexec_fn=ask._memcap,
        env=dict(
            os.environ,
            APSIM_ITS_ROOT=R,
            APSIM_ITS_SNAME="mudsys",
            APSIM_ITS_PACK="u36",
            APSIM_TTY_ECHO="off",
        ),
    )
    fd = p.stdout.fileno()
    seq = [0]
    whole = []

    def raw_read(needles, budget, tag):
        got = b""
        end = time.time() + budget
        bn = [n.encode() for n in needles]
        while time.time() < end:
            if p.poll() is not None:
                break
            r, _, _ = select.select([fd], [], [], 2.0)
            if r:
                ch = os.read(fd, 4096)
                if not ch:
                    break
                got += ch
                if any(n in got for n in bn):
                    break
        txt = got.decode("ascii", "replace")
        whole.append("--- %s ---\n%s" % (tag, txt))
        return txt

    def step(form, tag, budget=300):
        seq[0] += 1
        mark = "@@K%d@@" % seq[0]
        p.stdin.write((form + "\x1b").encode())
        p.stdin.flush()
        # TTY_ECHO=off, so the sentinel need not dodge its own echo
        p.stdin.write(('<PRINC "%s">' % mark + "\x1b").encode())
        p.stdin.flush()
        txt = raw_read([mark], budget, tag)
        log("  %-9s %s" % (tag, " ".join(txt.split())[-120:]))
        return txt

    try:
        raw_read(["LISTENING-AT-LEVEL 1"], 90, "boot")
        # RESTORE FLUSHES read-ahead console input, so it cannot carry a
        # sentinel -- send it bare and wait for the compiler's own banner.
        p.stdin.write(('<RESTORE "%s" "55SAVE" "DSK" "MUDSAV">' % save.upper() + "\x1b").encode())
        p.stdin.flush()
        raw_read(["NOW READY", "UNAVAILABLE"], 300, "restore")
        log("  restore   ok")
        step("<RUNTIMER 30000>", "runtimer")
        step("<SET REDEFINE T>", "redefine")
        step(ZQ, "def-zq")
        step("<COMPILE ZQ>", "cmp-zq", 600)
        step("<PRIN1 ,ZQ>", "code-zq", 300)
        step(ZV3, "def-zv3")
        step("<COMPILE ZV3>", "cmp-zv3", 900)
    except Exception as e:
        log("  stopped: %s" % e)
    finally:
        open(out, "w").write("\n".join(whole))
        try:
            p.stdin.close()
            p.wait(timeout=15)
        except Exception:
            p.kill()


for save in ("pcomp", "ecomp", "npcomp"):
    src = os.path.expanduser("~/mdl-1971-1987/mdl/9006255/mudsav/%s.55save" % save)
    dst = "%s/mudsav/%s.55save" % (R, save)
    if not os.path.isfile(dst):
        if not os.path.isfile(src):
            log("%s: MISSING" % save)
            continue
        import shutil

        shutil.copyfile(src, dst)
    log("=== %s ===" % save)
    session(save, "%s/era_saves_%s.txt" % (SC, save))
log("done")
