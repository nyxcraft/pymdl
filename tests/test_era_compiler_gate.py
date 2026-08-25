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

The last one needs sources this repo does NOT vendor -- only era binaries
are, and the ITS-side revisions are text -- so in a self-contained checkout
it SKIPS, and says so.  It used to fall back silently to the in-tree
revisions and report the default build's 14/14 under another name: the two
runs were byte-identical, measured.  A configuration that cannot run must
not be counted as one that passed.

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
    assert "packages   : 49/49 USE clean" in out, (
        "%s: package load degraded\n%s" % (name, out[:1500]))
    # ...and "clean" is not enough on its own.  A package can declare an
    # ENTRY that lands on its INTERNAL oblist instead: the load reports no
    # error, and a caller finds an unassigned atom much later, somewhere
    # unrelated.  One added name in xcompi's comcod demotes 35 that way
    # while the line above still says 49/49.
    assert "entries    : 0 mis-homed" in out, (
        "%s: entries mis-homed\n%s" % (
            name, "\n".join(l for l in out.splitlines()
                            if "mis-homed" in l) or out[:1500]))
