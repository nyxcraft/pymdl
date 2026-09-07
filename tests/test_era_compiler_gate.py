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
    # EC_ITS=all is a KNOWN-FAILING configuration, and saying so is the point.
    # In a self-contained checkout it SKIPS -- the ITS-side revisions are
    # source, and only era BINARIES are vendored -- but a skip is a statement
    # that a config could not run, not that it would pass.  Measured
    # 2026-09-06 with PYMDL_ERA_CORPUS pointed at the archive:
    #
    #   EC_ITS_FROM=7005458/xcompi   49/49 packages clean, 0 of 14 samples
    #   EC_ITS_FROM=7005401/compil   12/49 packages,       0 of 14
    #   unpinned (mixes three tapes) 0 of 14
    #
    # every sample dying "LVAL of unbound atom: TAG:COUNT!-".  So with the
    # archive present this test FAILS, and it only ever looked green because
    # it could not run.  Strict xfail instead: it stays quiet where the
    # sources are absent, records the real state where they are present, and
    # fails the day the ITS build starts working -- which is the event worth
    # being told about.  The collapse is traced in era_compiler.py to two
    # files, comcod and pass1.
    pytest.param(
        "its-revisions",
        {"EC_ITS": "all"},
        marks=pytest.mark.xfail(
            strict=True,
            reason="EC_ITS=all reads 0/14: every sample dies on TAG:COUNT!- "
            "unbound.  Known, traced to comcod and pass1; see era_compiler.py",
        ),
    ),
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
    ("npck.26", "USE"),  # no on-disk binary library in a checkout
    ("nl.2", "USE"),  #   "
    ("pass1.mud", "FLOAD"),  # machinery the staging does not provide
    ("case.mud", "FLOAD"),
    ("fcompil.mud", "FLOAD"),
    ("cup.mud", "FLOAD"),  # present only when cwd hides the staged copy
    ("codgen.mud", "COND"),  # the first-pass <GASSIGNED? ARITH-GEN>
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
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
    )
    # the driver refuses a swap that resolved nothing rather than quietly
    # building the default; that is an unavailable config, not a failure
    if "resolved an ITS source for 0 of" in (r.stderr or ""):
        pytest.skip(
            "ITS-side sources are not vendored: " + " ".join((r.stderr or "").split())[:160]
        )
    return r.stdout


@pytest.mark.gate
@pytest.mark.parametrize(
    "name,env_extra",
    CONFIGS,
    # pytest.param returns a ParameterSet, which IS a namedtuple -- so
    # isinstance(c, tuple) is True and c[0] hands back .values, the whole
    # tuple, not the name.  Ask for .values explicitly.
    ids=[(c.values if hasattr(c, "values") else c)[0] for c in CONFIGS],
)
def test_the_era_compiler_still_compiles_and_runs_its_samples(name, env_extra, tmp_path):
    out = _run(env_extra, tmp_path)
    ok = sum(1 for line in out.splitlines() if line.rstrip().endswith("OK"))
    assert ok == 14, "%s: %d/14 samples compiled and ran\n%s" % (name, ok, out[-3000:])
    # the packages must LINK clean too -- 14/14 has been seen beside a
    # quietly degraded package load more than once in this project.  Note
    # what this measures: <USE> links a package the load file already
    # FLOADed, so an <ERROR> during that FLOAD never shows up here.  The
    # mis-homed assertion below is what covers it.
    # raw mode FLOADs the era fbins directly and never USEs a package
    # (`if rawmode: order = []`), so 0/0 there is correct BY CONSTRUCTION,
    # not a degraded load.
    want_pkgs = "0/0" if name == "raw-fbins" else "49/49"
    assert "packages   : %s USE clean" % want_pkgs in out, "%s: package load degraded\n%s" % (
        name,
        out[:1500],
    )
    # ...and raw mode must actually STAGE the fbins.  EC_RAW is read only
    # inside stage_fbins, which this driver did not call, so for a long time
    # this configuration was the default build under another name -- output
    # byte-identical once GC counts were normalised, and 14/14 either way.
    # A count of wrapped fbins is the evidence that it ran at all.
    if name == "raw-fbins":
        assert "fbins wrapped" in out, (
            "%s: EC_RAW staged no fbins -- this is the default build again\n%s" % (name, out[:800])
        )
    # ...and "clean" is not enough on its own.  A package can declare an
    # ENTRY that lands on its INTERNAL oblist instead: the load reports no
    # error, and a caller finds an unassigned atom much later, somewhere
    # unrelated.  One added name in xcompi's comcod demotes 35 that way
    # while the line above still says 49/49.
    bad_flo = [x for x in _fload_errors(out) if x not in ALLOWED_FLOAD_ERRORS]
    assert not bad_flo, (
        "%s: a module FLOAD errored in a way not known to be recoverable: %s\n%s"
        % (name, bad_flo, "\n".join(ln for ln in out.splitlines() if " fload " in ln))
    )
    unexpected = [x for x in _skips(out) if x not in ALLOWED_SKIPS]
    assert not unexpected, (
        "%s: the resilient loader skipped a form it is not known to skip: %s\n%s"
        % (
            name,
            unexpected,
            "\n".join(ln for ln in out.splitlines() if "load-skips" in ln or ln.startswith("   ")),
        )
    )
    assert "entries    : 0 mis-homed" in out, "%s: entries mis-homed\n%s" % (
        name,
        "\n".join(ln for ln in out.splitlines() if "mis-homed" in ln) or out[:1500],
    )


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
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
    )
    assert r.returncode != 0, (
        "EC_ITS=all did NOT refuse -- it built something.  If ITS sources are "
        "now vendored this test needs rewriting; if not, the refusal broke.\n" + r.stdout[-1500:]
    )
    assert "resolved an ITS source for 0 of" in r.stderr, (
        "refused, but not for the reason expected:\n" + r.stderr[-800:]
    )
    # and it must say what to do about it, not just complain
    assert "BINARIES" in r.stderr and "SOURCES" in r.stderr


@pytest.mark.gate
def test_the_maktup_entry_point_is_serviced(tmp_path):
    """An "AUX" `<ITUPLE ...>` initialiser compiles to a direct
    `PUSHJ P,MAKTUP`, and MAKTUP was not among the interpreter entry points
    this emulator serves.  The PUSHJ therefore landed on an address holding
    ZERO, and the emulator reported `opcode 000 not implemented` -- which
    reads as a missing INSTRUCTION and was a missing ENTRY POINT.

    NOT added to the driver's SAMPLES, deliberately, and the reason is worth
    recording: in EC_RAW mode a 15th sample does not FIT.  Measured, the raw
    configuration runs at 94% of the code region (122,647 of 131,072 words)
    and 83% of the marshal heap (67,662 of 81,408), so neither region can
    lend to the other, and adding the sample made the LAST one fail with
    "PDP-10 code region exhausted".  The address space is the constraint,
    not the compiler.

    Reads the answer, not just the length: `<1 .TT>` proves the TUPLE aliases
    its elements in place, which is the half of MAKTUP that a length check
    would miss."""
    import io as _io
    import signal

    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import era_compiler as EC

    import pymdl
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    if not (os.path.isdir(EC.MUDDLE) and os.path.isfile(EC.LOADFILE)):
        pytest.skip("era compiler sources not present")
    signal.signal(signal.SIGALRM, EC._alarm)
    EC.stage(str(tmp_path / "staged"))
    ip, ev = EC.load(str(tmp_path / "staged"), verbose=False)
    src = '<DEFINE ITUP ("AUX" (TT <ITUPLE 3 5>)) #DECL ((VALUE) FIX) <+ <LENGTH .TT> <1 .TT>>>'
    atom = _ev.evaluate(ip, Reader(src, ip).read())
    fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
    ip.out = _io.StringIO()
    try:
        signal.alarm(300)
        assert pymdl.unparse(_ev.apply_evaluated(ip, fn, [atom])).strip('"') == "DONE"
    finally:
        signal.alarm(0)
    rs = ip.gval(atom.name, atom.oblist)
    assert getattr(rs, "type_name", None) == "RSUBR"
    ip.out = _io.StringIO()
    try:
        signal.alarm(120)
        assert pymdl.unparse(_ev.evaluate(ip, Reader("<ITUP>", ip).read())) == "8"
    finally:
        signal.alarm(0)


@pytest.mark.gate
def test_compiled_unwind_runs_its_cleanup_exactly_when_it_should(tmp_path):
    """`<UNWIND body cleanup>` compiled by the era compiler, run here.

    The compiler's protocol, read off its own output rather than guessed:

        MOVEI C,22(M) / SUBI C,0(M)   the cleanup, relativized to M
        PUSHJ P,IUNWIN                open it
        ... body ...
        PUSHJ P,POPUNW                normal completion: forget the cleanup
        JRST  30(M)                   and jump PAST it
        ... cleanup ...
        JRST  UNWIN2                  cleanup done: resume the exit

    The era keeps the frame as a $TUNWIN word chained through SP and walks it
    in CHUNW/GOTUND; this bridge does not model that chain, because a
    non-local exit out of emulated code IS a Python exception here.  What has
    to match is the CONTRACT, and all three halves of it are checked against
    the INTERPRETED answer of the same source -- the value, the error, and
    what got PRINTed, which is the only evidence a cleanup ran at all.

    The stack accounting is the part that bites: POPUNW does not pop IUNWIN's
    ten words (eval.mid.125:3503 only unchains SP), the compiled epilogue's
    own SUB TP does.  A version of this that pushed nothing ran the cleanup on
    the NORMAL path and then died unmarshalling the frame boundary it landed
    on -- which is why "normal completion prints NOTHING" is asserted here and
    not taken on trust."""
    import io as _io
    import signal

    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import era_compiler as EC

    import pymdl
    from pymdl import eval as _ev
    from pymdl.reader import Reader

    if not (os.path.isdir(EC.MUDDLE) and os.path.isfile(EC.LOADFILE)):
        pytest.skip("era compiler sources not present")
    signal.signal(signal.SIGALRM, EC._alarm)
    EC.stage(str(tmp_path / "staged"))
    ip, _ev_unused = EC.load(str(tmp_path / "staged"), verbose=False)

    def run(call):
        ip.out = _io.StringIO()
        try:
            signal.alarm(60)
            v = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
        except Exception as exc:  # the ERROR is part of the answer here
            v = type(exc).__name__ + ": " + str(exc)[:40]
        finally:
            signal.alarm(0)
        return v, ip.out.getvalue()

    def both(src, call):
        atom = _ev.evaluate(ip, Reader(src, ip).read())
        interpreted = run(call)
        fn = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
        ip.out = _io.StringIO()
        try:
            signal.alarm(300)
            assert pymdl.unparse(_ev.apply_evaluated(ip, fn, [atom])).strip('"') == "DONE"
        finally:
            signal.alarm(0)
        assert getattr(ip.gval(atom.name, atom.oblist), "type_name", None) == "RSUBR"
        return interpreted, run(call)

    # normal completion: the value, and NO cleanup
    i, c = both('<DEFINE PU (C) <UNWIND <+ .C 1> <PRINC "CLEAN">>>', "<PU 2>")
    assert i == c == ("3", "")
    # the body errors: the cleanup runs AND the error still gets out
    i, c = both('<DEFINE PE (L) <UNWIND <NTH .L 9> <PRINC "CLEAN">>>', "<PE '(1 2)>")
    assert i == c
    assert c[1] == "CLEAN" and "OUT-OF-BOUNDS" in c[0]
    # nested: innermost cleanup first, then the outer
    i, c = both(
        '<DEFINE PN (L) <UNWIND <UNWIND <NTH .L 9> <PRINC "IN">> <PRINC "OUT">>>',
        "<PN '(1 2)>",
    )
    assert i == c
    assert c[1] == "INOUT"
