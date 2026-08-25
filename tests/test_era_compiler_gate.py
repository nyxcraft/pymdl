"""The era compiler's own bar, as a test instead of a habit.

`tools/era_compiler.py` boots MIT's compiler and has it compile fourteen
sample FUNCTIONs, then RUNS each result and checks the answer.  Fourteen of
fourteen is the bar the era compiler sets for itself, and it has been the
standing gate for this project since -- run by hand, four ways, every round.

Run by hand is how the oracle rotted three ways without anything noticing.
These cost about fifteen seconds each, which is no reason at all to leave
them outside the suite.

The four configurations are not variations on a theme; each fails
differently:

  default                        the compiler as the tree ships it
  EC_RAW=1                       era FBINs staged and executed on the
                                 in-process PDP-10 -- the authentic path
  EC_SOURCE=all EC_NO_MUDSAV=1   every module from MDL source, no pure-code
                                 database at all
  EC_ITS=all                     every module from its ITS-side revision

TWO of the four were once the default build wearing another name, and both
passed 14/14 while doing nothing.  The lesson is in the assertions now.

EC_ITS=all needs sources this repo does NOT vendor -- only era binaries are,
and the ITS-side revisions are text -- so in a self-contained checkout it
SKIPS, and says so.  It used to fall back silently to the in-tree revisions;
the two runs were byte-identical, measured.

EC_RAW=1 was worse, because it looked like it worked.  EC_RAW is read only
INSIDE stage_fbins, and the driver's main() called stage() alone -- so the
variable reached nothing, `rawmode` was always False (it is read off a
`ccmode` marker stage_fbins writes), and with it the whole FBIN/CC branch
including the per-module FLOAD error reporting.  Output was identical to the
default once GC counts were normalised, and 14/14 either way.  main() now
calls stage_fbins as pymac/compile.py always did, and this test requires the
COUNT of wrapped fbins in the output: 14/14 cannot distinguish a real run
from a no-op, and evidence that the staging happened can.

A configuration that cannot run must not be counted as one that passed.

Marked `gate`, so `-m gate` is the quick pre-commit check.
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER = os.path.join(ROOT, "tools", "era_compiler.py")

CONFIGS = [
    ("default", {}),
    ("raw-fbins", {"EC_RAW": "1"}),
    ("from-source", {"EC_SOURCE": "all", "EC_NO_MUDSAV": "1"}),
    ("its-revisions", {"EC_ITS": "all"}),
]


# Forms the RESILIENT loader skipped.  It skips on purpose -- an assembler
# header, an FLOAD of machinery a given configuration does not stage -- so the
# bar cannot be zero.  It cannot be a COUNT either: whether cup.mud's FLOAD
# resolves depends on the working directory, so the same config legitimately
# reports 6 or 7.  A count assertion would have been brittle in a way that
# teaches nothing.
#
# So the bar is the KIND.  Each expected skip is (file, head-form); anything
# else is a loss that used to be invisible -- comcod's <ENTRY ...>
# ALREADY-USED-ELSEWHERE hid in here for a whole round while the driver
# printed a clean load, and only a mis-homed-entry count caught it.
#
# If this fires, READ the named form.  Do not add it here to make it pass
# unless it is genuinely by-design resilient.
ALLOWED_SKIPS = {
    ("npck.26", "USE"),        # no on-disk binary library in a checkout
    ("nl.2", "USE"),           #   "
    ("pass1.mud", "FLOAD"),    # machinery the staging does not provide
    ("case.mud", "FLOAD"),
    ("fcompil.mud", "FLOAD"),
    ("cup.mud", "FLOAD"),      # present only when cwd hides the staged copy
    ("codgen.mud", "COND"),    # the first-pass <GASSIGNED? ARITH-GEN>
                               # conditional; the driver compensates by
                               # re-FLOADing SYMANA and CODGEN afterwards
}


# Per-module FLOAD errors the driver reports.  This channel printed nothing
# for as long as EC_RAW was inert, so it has exactly one known entry.
#
# CODGEN/PROG-REP-GEN: in raw mode the file FLOADed is codgen.fbin, whose
# compiled <SETG GENERATORS <DISPATCH ...>> names ,PROG-REP-GEN -- which
# NEWREP defines, and which is not assigned yet on the first pass.  The driver
# repairs it by re-FLOADing SYMANA and CODGEN once everything is assigned, and
# the samples prove the repair: CNTDN (a REPEAT), FACT, LSTSUM and VSUM all
# compile and run, and those are the ones that need the PROG generator.
ALLOWED_FLOAD_ERRORS = {("CODGEN", "PROG-REP-GEN")}


def _fload_errors(out):
    """(module, trailing-atom) for each per-module FLOAD error reported."""
    import re
    got = []
    for line in out.splitlines():
        m = re.match(r"\s+fload\s+(\S+)\s+(.*)", line)
        if m:
            tail = m.group(2).strip().split()[-1] if m.group(2).strip() else ""
            got.append((m.group(1), tail))
    return got


def _skips(out):
    """(file, head) for each skip the driver reported."""
    import re
    got = []
    for line in out.splitlines():
        m = re.match(r"\s+(\S+)\s+@\d+\s+<(\S*)\s*\.\.\.>", line)
        if m:
            got.append((m.group(1), m.group(2)))
    return got


def _run(env_extra, tmp_path):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), **env_extra)
    # the switches are read from the ENVIRONMENT in several places, so a
    # config must not inherit the previous one's
    for k in ("EC_RAW", "EC_SOURCE", "EC_NO_MUDSAV", "EC_ITS"):
        if k not in env_extra:
            env.pop(k, None)
    # --root, not the shared /tmp default: a staged root is SINGLE-USE (the
    # load writes into it -- compil/sbrnam.nbin is the compiler's own output),
    # and four configs sharing one would each load the last one's leavings.
    r = subprocess.run(
        [sys.executable, DRIVER, "--root", str(tmp_path / "staged")],
        cwd=str(tmp_path), capture_output=True, text=True, env=env,
        timeout=900)
    # the driver refuses a swap that resolved nothing rather than quietly
    # building the default; that is an unavailable config, not a failure
    if "resolved an ITS source for 0 of" in (r.stderr or ""):
        pytest.skip("ITS-side sources are not vendored: " +
                    " ".join((r.stderr or "").split())[:160])
    return r.stdout


@pytest.mark.gate
@pytest.mark.parametrize("name,env_extra", CONFIGS, ids=[c[0] for c in CONFIGS])
def test_the_era_compiler_still_compiles_and_runs_its_samples(
        name, env_extra, tmp_path):
    out = _run(env_extra, tmp_path)
    ok = sum(1 for line in out.splitlines() if line.rstrip().endswith("OK"))
    assert ok == 14, (
        "%s: %d/14 samples compiled and ran\n%s" % (name, ok, out[-3000:]))
    # the packages must LINK clean too -- 14/14 has been seen beside a
    # quietly degraded package load more than once in this project.  Note
    # what this measures: <USE> links a package the load file already
    # FLOADed, so an <ERROR> during that FLOAD never shows up here.  The
    # mis-homed assertion below is what covers it.
    # raw mode FLOADs the era fbins directly and never USEs a package
    # (`if rawmode: order = []`), so 0/0 there is correct BY CONSTRUCTION,
    # not a degraded load.
    want_pkgs = "0/0" if name == "raw-fbins" else "49/49"
    assert "packages   : %s USE clean" % want_pkgs in out, (
        "%s: package load degraded\n%s" % (name, out[:1500]))
    # ...and raw mode must actually STAGE the fbins.  EC_RAW is read only
    # inside stage_fbins, which this driver did not call, so for a long time
    # this configuration was the default build under another name -- output
    # byte-identical once GC counts were normalised, and 14/14 either way.
    # A count of wrapped fbins is the evidence that it ran at all.
    if name == "raw-fbins":
        assert "fbins wrapped" in out, (
            "%s: EC_RAW staged no fbins -- this is the default build again\n%s"
            % (name, out[:800]))
    # ...and "clean" is not enough on its own.  A package can declare an
    # ENTRY that lands on its INTERNAL oblist instead: the load reports no
    # error, and a caller finds an unassigned atom much later, somewhere
    # unrelated.  One added name in xcompi's comcod demotes 35 that way
    # while the line above still says 49/49.
    bad_flo = [x for x in _fload_errors(out) if x not in ALLOWED_FLOAD_ERRORS]
    assert not bad_flo, (
        "%s: a module FLOAD errored in a way not known to be recoverable: %s\n%s"
        % (name, bad_flo,
           "\n".join(l for l in out.splitlines() if " fload " in l)))
    unexpected = [x for x in _skips(out) if x not in ALLOWED_SKIPS]
    assert not unexpected, (
        "%s: the resilient loader skipped a form it is not known to skip: %s\n%s"
        % (name, unexpected,
           "\n".join(l for l in out.splitlines()
                     if "load-skips" in l or l.startswith("   "))))
    assert "entries    : 0 mis-homed" in out, (
        "%s: entries mis-homed\n%s" % (
            name, "\n".join(l for l in out.splitlines()
                            if "mis-homed" in l) or out[:1500]))


@pytest.mark.gate
def test_ec_its_refuses_rather_than_building_the_default(tmp_path):
    """EC_ITS must REFUSE when it resolves no ITS source -- not build silently.

    The its-revisions configuration above SKIPS in this repo, and a skip says
    "not verified here", which is honest.  But it guards nothing: if
    `_check_its_resolved` were removed or broken, EC_ITS would quietly build
    the DEFAULT tree again, the skip would not happen, and the configuration
    would report 14/14 on merit it does not have.  That is exactly how EC_ITS
    passed for weeks before 2026-08-25.

    So the invariant gets its own test: the refusal happens, and it names the
    count.  Costs one staging pass, because the driver exits before the load.
    """
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), EC_ITS="all")
    for k in ("EC_RAW", "EC_SOURCE", "EC_NO_MUDSAV", "EC_ITS_FROM"):
        env.pop(k, None)
    r = subprocess.run(
        [sys.executable, DRIVER, "--root", str(tmp_path / "staged")],
        cwd=str(tmp_path), capture_output=True, text=True, env=env, timeout=900)
    assert r.returncode != 0, (
        "EC_ITS=all did NOT refuse -- it built something.  If ITS sources are "
        "now vendored this test needs rewriting; if not, the refusal broke.\n"
        + r.stdout[-1500:])
    assert "resolved an ITS source for 0 of" in r.stderr, (
        "refused, but not for the reason expected:\n" + r.stderr[-800:])
    # and it must say what to do about it, not just complain
    assert "BINARIES" in r.stderr and "SOURCES" in r.stderr
