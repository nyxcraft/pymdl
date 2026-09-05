"""THE experiment: run OUR compiler SOURCE, interpreted, on the era machine.

This is what the fbin route was only a proxy for -- the same compil/*.mud on
both sides, so the only variable left is the ENGINE.  It also sidesteps every
wall the fbin route hit: no PCODE, no RSUBR-ENTRY, no pure database, no fbin
vintage question, and no driver-SPECIAL problem, because OUR cdrive.mud binds
VERBOSE and friends as its own AUXes instead of expecting a caller to.

Two things carry over from the fbin work and are not optional: six-character
ITS filenames, and <BEGIN-HACK "BTB"> then <BEGIN-MHACK> for the backquote
and | reader macros -- the SOURCES use them too (cacs.mud writes
<INSTRUCTION `MOVEM ...>).

The era's package finder will not demand-load from our tree the way pymdl's
does, so the modules are FLOADed in a dependency order computed from their
own <USE> lists (/tmp/pymdl-order.json).
"""

import json
import os
import select
import subprocess
import sys
import time

sys.path.append(os.path.expanduser("~/mdl/tools"))
import ask

R = "/tmp/pymdl-boot-root"
APSIM = os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim")
SC = "/tmp/claude-1000/-home-su-nkisseberth-pymdl/dafab07c-2a4f-4ad5-8a2f-bca36415f965/scratchpad"
T0 = time.time()
ORDER = os.environ.get("MODS", "").split() or json.load(open("/tmp/pymdl-order.json"))


def log(m):
    print("[%5.0fs] %s" % (time.time() - T0, m), flush=True)


p = subprocess.Popen(
    [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", R + "/mudsav/ts.mud55"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=open(SC + "/era_stderr.txt", "wb"),
    preexec_fn=ask._memcap,
    env=dict(os.environ, APSIM_ITS_ROOT=R, APSIM_ITS_SNAME="mudsys", APSIM_ITS_PACK="u36"),
)
fd = p.stdout.fileno()
whole = []
seq = [0]


def raw_read(needles, budget, tag):
    got = b""
    end = time.time() + budget
    bn = [n.encode() for n in needles]
    last = time.time()
    while time.time() < end:
        if p.poll() is not None:
            log("%s: GUEST EXITED (code %s)" % (tag, p.returncode))
            break
        r, _, _ = select.select([fd], [], [], 2.0)
        if r:
            ch = os.read(fd, 4096)
            if not ch:
                log("%s: EOF" % tag)
                break
            got += ch
            last = time.time()
            if any(n in got for n in bn):
                break
        elif time.time() - last > 180:
            log("%s: 180s silence" % tag)
            last = time.time()
    txt = got.decode("ascii", "replace")
    whole.append("----- %s -----\n%s" % (tag, txt))
    return txt


def step(form, tag, budget=300, quiet=False):
    seq[0] += 1
    mark = "@@K%d@@" % seq[0]
    p.stdin.write((form + "\x1b").encode())
    p.stdin.flush()
    p.stdin.write(('<PRINC <STRING "@@K" "%d@@">>' % seq[0] + "\x1b").encode())
    p.stdin.flush()
    txt = raw_read([mark], budget, tag)
    body = txt.replace("\r", "").replace("\n", " ")
    if not quiet or "*ERROR*" in txt:
        log("%-11s %s" % (tag, body[-140:]))
    return txt


def run():
    raw_read(["LISTENING-AT-LEVEL 1"], 90, "boot")
    step("<RUNTIMER 30000>", "runtimer", quiet=True)
    step('<SNAME "COMPIL">', "sname", quiet=True)
    # 1comp.load:44 -- without it the interpreted modules exhaust MDL's
    # storage and the job dies partway through CUP's USE cascade
    step(os.environ.get("BLOAT", "<BLOAT 200000 10000 200 3000 200>"), "bloat")
    # ITIME before NOW (NOW USEs it); NEWOP is PACKAGE "OP", which CODING USEs
    for lib in ("DOW", "DATIME", "TIMFCN", "ITIME", "NOW", "MACROS"):
        step('<FLOAD "LIBMUD;%s FBIN">' % lib, "lib-" + lib, 120, quiet=True)
    step('<FLOAD "COMPIL;NEWOP MUD">', "op", 600)
    step('<FLOAD "LIBMUD;CODING MUD">', "coding", 300)
    # the two reader macros, in MIT's own order (pcomp.load:197)
    step('<FLOAD "BTB;OPHACK">', "ophack", 300, quiet=True)
    step('<FLOAD "CLR;MUDHAK">', "mudhak", 300, quiet=True)
    step('<BEGIN-HACK "BTB">', "begin-hack", 300)
    step("<BEGIN-MHACK>", "begin-mhack", 300)
    step("<SET REDEFINE T>", "redefine", quiet=True)

    bad = []
    for nm in [m for m in ORDER if m != "newop"]:
        out = step('<FLOAD "COMPIL;%s MUD">' % nm.upper(), "ld-" + nm, 600, quiet=True)
        if "*ERROR*" in out:
            bad.append(nm)
        step("<BLOAT>", "mem-" + nm, 120)
        if p.poll() is not None:
            log("GUEST DIED loading %s" % nm)
            return
    log("modules with errors: %s" % (bad or "NONE"))

    step("<LIST <GASSIGNED? COMPILE> <GASSIGNED? GENERATORS>>", "check")
    step(
        "<DEFINE ZQ (SLOTS) #DECL ((SLOTS) LIST) <SET SLOTS (!.SLOTS)> .SLOTS>",
        "def-zq",
        quiet=True,
    )
    step("<COMPILE ZQ>", "cmp-zq", 900)
    step(
        '<DEFINE ZV3 (FRM SLOTS "OPTIONAL" (FIRST? <>)) '
        "#DECL ((FRM) LIST (SLOTS) LIST) "
        "<COND (<NOT .FIRST?> .SLOTS) "
        "(<SET SLOTS (!.SLOTS)> "
        "<MAPF <> <FUNCTION (X) <SET SLOTS (.X !.SLOTS)>> .FRM> "
        ".SLOTS)>>",
        "def-zv3",
        quiet=True,
    )
    step("<COMPILE ZV3>", "cmp-zv3", 900)


try:
    run()
except Exception as e:
    log("stopped: %s" % e)
finally:
    open(SC + "/era_src3.txt", "w").write("\n".join(whole))
    log("transcript saved (%d entries)" % len(whole))
    try:
        p.stdin.close()
        p.wait(timeout=20)
    except Exception:
        p.kill()
