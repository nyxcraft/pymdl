"""Build MIT's compiler on the era from its own per-module fbins.

1comp.load's module vector names NCHKDCL, which exists nowhere in the corpus,
so drive the load ourselves over the modules 9006255/ncompi actually has,
using the same prologue and the same OPEN/LOAD it uses.  Missing files are
reported rather than fatal, so one run maps the whole frontier.

The wall that took the longest to find: pass1.fbin FLOADs
"SBRNAM" "NBIN" "DSK" "COMPIL" a third of the way in, and era_compiler's
reconstructed 261-byte stand-in is not a loadable NBIN.  With MIT's real
sbrnam.nbin staged, pass1.fbin reads to EOF (300 objects).
"""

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


def log(m):
    print("[%5.0fs] %s" % (time.time() - T0, m), flush=True)


p = subprocess.Popen(
    [APSIM, "-u", "its", "-p", "u36", "-f", "pdump", R + "/mudsav/ts.mud55"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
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
            log("%s: EXITED" % tag)
            break
        r, _, _ = select.select([fd], [], [], 2.0)
        if r:
            ch = os.read(fd, 4096)
            if not ch:
                break
            got += ch
            last = time.time()
            if any(n in got for n in bn):
                break
        elif time.time() - last > 120:
            log("%s: 120s silence" % tag)
            last = time.time()
    txt = got.decode("ascii", "replace")
    whole.append("----- %s -----\n%s" % (tag, txt))
    return txt


def step(form, tag, budget=300):
    seq[0] += 1
    mark = "@@K%d@@" % seq[0]
    p.stdin.write((form + "\x1b").encode())
    p.stdin.flush()
    p.stdin.write(('<PRINC <STRING "@@K" "%d@@">>' % seq[0] + "\x1b").encode())
    p.stdin.flush()
    txt = raw_read([mark], budget, tag)
    log("%-10s %s" % (tag, txt.replace("\r", "").replace("\n", " ")[-190:]))
    return txt


NEWTYPES = (
    "<NEWTYPE TRANS VECTOR><NEWTYPE SAVED-STATE LIST>"
    "<NEWTYPE ADDRESS:C LIST><NEWTYPE ADDRESS:PAIR LIST>"
    "<NEWTYPE TYPED:ADDRESS LIST><NEWTYPE NODE VECTOR>"
    "<NEWTYPE SYMTAB VECTOR><NEWTYPE IRSUBR LIST>"
    "<NEWTYPE AC VECTOR><NEWTYPE DATUM LIST>"
    "<NEWTYPE OFFPTR LIST><NEWTYPE TEMP VECTOR>"
)

# analysis first, then generation -- the union of 1comp's and 2comp's vectors,
# restricted to what 9006255/ncompi actually carries
MODULES = [
    "PASS1",
    "CHKDCL",
    "MAPPS1",
    "MAPANA",
    "VARANA",
    "CARANA",
    "CPRINT",
    "NOTANA",
    "STRANA",
    "INFCMP",
    "BITS",
    "SYMANA",
    "CUP",
    "MAPGEN",
    "CARGEN",
    "CONFOR",
    "COMTEM",
    "NOTGEN",
    "STRGEN",
    "ALLR",
    "LNQGEN",
    "MMQGEN",
    "ISTRUC",
    "BUILDL",
    "SPCGEN",
    "CASE",
    "CBACK",
    "COMSUB",
    "BITTST",
    # NEWREP before CODGEN: codgen.fbin builds the GENERATORS dispatch
    # table and reads PROG-REP-GEN, which newrep defines.
    "NEWREP",
    "CODGEN",
    "NCACS",
    "COMCOD",
    "NPRINT",
    "ENPRIN",
    # GDRIVE/COMFIL are what define COMPILE
    "GDRIVE",
    "COMFIL",
]

LOADER = (
    '<MAPF <> <FUNCTION (NM "AUX" CH) '
    '<SET CH <OR <OPEN "READ" .NM "FBIN" "DSK" "NCOMPI"> '
    '<OPEN "READ" .NM "NBIN" "DSK" "NCOMPI"> '
    '<OPEN "READ" .NM "FBIN" "DSK" "COMPIL"> '
    '<OPEN "READ" .NM>>> '
    "<COND (.CH <LOAD .CH> <CLOSE .CH> <PRINC .NM>) "
    '(ELSE <PRINC "?"> <PRINC .NM>)> <PRINC " ">> '
    "'[%s]>" % " ".join('"%s"' % m for m in MODULES)
)

raw_read(["LISTENING-AT-LEVEL 1"], 90, "boot")
for lib in ("DOW", "DATIME", "TIMFCN", "NOW", "ITIME", "MACROS"):
    step('<FLOAD "LIBMUD;%s FBIN">' % lib, "lib-" + lib, 120)
step('<SNAME "COMPIL">', "sname")
step('<PACKAGE "CC" "ICC" 13 157>', "package")
step(NEWTYPES, "newtypes")
step("<SETG DEATH T>", "death")
step("<SETG AC-A <SETG AC-B <SETG AC-C <SETG AC-D <SETG AC-E T>>>>>", "acs")
# 2comp.load's prologue: the assembler and opcode machinery the code
# generators need.  Without these CODGEN dies FIRST-ARG-WRONG-TYPE SQUOTA,
# SQUOTA being the assembler's symbol lookup.
for pre in (
    '<FLOAD "BTB;OPHACK">',
    '<FLOAD "CLR;MUDHAK">',
    # MIT's own order (pcomp.load:197): <BEGIN-HACK "BTB"><BEGIN-MHACK>.
    # BEGIN-HACK installs the BACKQUOTE macro (<ASCII !"`> -> OPCS) and
    # makes a FRESH read table, so it has to come first or it wipes |.
    '<BEGIN-HACK "BTB">',
    # MUDHAK only DEFINES the hook; calling it is what PUTs MUDREFIN
    # into the READ-TABLE at <ASCII !"|>, and without that |OTBSAV
    # reads as an ATOM and SQUOTA rejects it.
    "<BEGIN-MHACK>",
    '<FLOAD "COMPIL;NEWOP">',
    '<FLOAD "NCOMPI;ASSEM FBIN">',
    '<FLOAD "NCOMPI;WOFCH FBIN">',
    '<FLOAD "NCOMPI;POPWR2 FBIN">',
    '<FLOAD "NCOMPI;PEEPH FBIN">',
):
    tag = pre.split(";")[1].split()[0][:6] if ";" in pre else pre.strip("<>")[:8]
    step(pre, "pre" + tag, 300)

step(LOADER, "LOAD-ALL", 900)
step("<LIST <GASSIGNED? COMPILE> <GASSIGNED? ANALYSIS> <GASSIGNED? GENERATORS>>", "check")

try:
    p.stdin.close()
    p.wait(timeout=20)
except Exception:
    p.kill()
open(SC + "/era_build.txt", "w").write("\n".join(whole))
log("done")
