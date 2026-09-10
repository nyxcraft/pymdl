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
import sys
import time

sys.path.append(os.path.expanduser("~/mdl/tools"))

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
    from era_session import EraSession

    s = EraSession(log=log, stderr=open(SC + "/era_saves_err.txt", "ab"))

    def step(form, tag, budget=300):
        txt = s.step(form, budget, tag)
        log("  %-9s %s" % (tag, " ".join(txt.split())[-120:]))
        return txt

    try:
        if not s.restore(save):
            log("  restore FAILED")
            return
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
        open(out, "w").write("\n".join(s.transcript))
        s.close()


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
