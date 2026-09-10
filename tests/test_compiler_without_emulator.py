"""The era compiler compiles with the PDP-10 emulator switched off.

The rule: every piece of machine code in src/pymdl/mdl -- MIDAS or the MDL
assembler's own language -- has this machine's code beside it (a pymac or a
native), so that nothing depends on the emulator except era-authored machine
code itself.  The compiler's helpers are that machine code: ATOSQ, WOFCH,
POPWR2, HACK-NAME, PUREQ, PRIM-CODE, and the library's DATIME and friends.
With PYMDL_NO_PDP10 every door into the emulator refuses, so this build
compiling all fourteen gate samples means every helper a compile touches ran
as Python.  Measured before the peers existed: 0 of 14, the first compile
dying at WOFCH's %<PCODE "WOFCH" 0>.

What the compiler PRODUCES is PDP-10 machine code, so the samples cannot be
run here -- the gate (test_era_compiler_gate) runs them with the emulator on.
This asserts the compile, and that the refusals are the run step's."""

import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER = os.path.join(ROOT, "tools", "era_compiler.py")
_CORPUS = os.environ.get("PYMDL_ERA_CORPUS", os.path.expanduser("~/mdl-1971-1987/mdl"))

pytestmark = pytest.mark.skipif(
    not os.path.isdir(os.path.join(_CORPUS, "9006255")), reason="era corpus not present"
)


@pytest.mark.gate
def test_all_fourteen_samples_compile_with_the_emulator_off(tmp_path):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), PYMDL_NO_PDP10="1")
    for k in ("EC_RAW", "EC_SOURCE", "EC_NO_MUDSAV", "EC_ITS"):
        env.pop(k, None)
    r = subprocess.run(
        [sys.executable, DRIVER, "--root", str(tmp_path / "staged")],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
    )
    out = r.stdout
    compiled = [ln for ln in out.splitlines() if "TYPE=RSUBR" in ln]
    assert len(compiled) == 14, "%d/14 compiled with the emulator off\n%s" % (
        len(compiled),
        out[-3000:],
    )
    # and the ONLY refusals are the run step's: compiled machine code cannot
    # execute without the machine
    for ln in out.splitlines():
        if "NoEmulator" in ln:
            assert "->" in ln, "a refusal outside the run step: %s" % ln.strip()
