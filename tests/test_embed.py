"""Embedded Python as this machine's compiled code (subrs/embed.py).

`PYCODE`/`PYDEFINE` install a Python callable as a genuine ch19 RSUBR -- a
VECTOR [code name decl] CHTYPEd to RSUBR whose code slot is a host SUBR.  That
representation is the back end a NATIVE compiler needs (docs/mdl-environment/
native.md): `eval.apply` ends its RSUBR branch with `apply_evaluated(interp,
target, args)`, "ch19: via code slot", so nothing in ch19 requires the slot to
hold PDP-10 words.

Until 2026-08-18 this module was exercised only incidentally, through
test_manual_examples.  These are its own tests, because it is load-bearing for
the compilation path rather than a convenience.
"""
import io
import os

import pytest

import pymdl
from pymdl.env import MDLError
from pymdl.printer import unparse


def _ip(**kw):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    for k, v in kw.items():
        setattr(ip, k, v)
    return ip


def ev(ip, s):
    return unparse(pymdl.evaluate_str(s, ip))


def err_atom(ip, s):
    """The canonical error ATOM the listener would print.  `MDLError.message`
    is the raw internal text; appendix-4 canonicalisation happens where the
    banner is built (builtins2.canonical_args), so that is what to assert on."""
    from pymdl.subrs.builtins2 import canonical_args
    with pytest.raises(MDLError) as ei:
        ev(ip, s)
    return unparse(canonical_args(ip, ei.value)[0]).replace("!-ERRORS", "")


# -- the RSUBR shape --------------------------------------------------------

def test_pycode_yields_a_real_rsubr():
    ip = _ip()
    ev(ip, '<SETG SQUARE <PYCODE "lambda interp, args: T.Fix(args[0].value ** 2)">>')
    assert ev(ip, "<SQUARE 7>") == "49"
    assert ev(ip, "<TYPE ,SQUARE>") == "RSUBR"
    assert ev(ip, "<PRIMTYPE ,SQUARE>") == "VECTOR"
    assert ev(ip, "<APPLICABLE? ,SQUARE>") == "T"
    # ch19: an RSUBR is a STRUCTURE, and slot 1 is its code
    assert ev(ip, "<STRUCTURED? ,SQUARE>") == "T"
    assert ev(ip, "<LENGTH ,SQUARE>") == "3"
    assert ev(ip, "<APPLICABLE? <1 ,SQUARE>>") == "T"


def test_pydefine_defines_like_define():
    ip = _ip()
    assert ev(ip, '<PYDEFINE CUBE (N) "return T.Fix(args[0].value ** 3)">') == "CUBE"
    assert ev(ip, "<CUBE 3>") == "27"
    assert ev(ip, "<TYPE ,CUBE>") == "RSUBR"
    assert ev(ip, "<2 ,CUBE>") == "CUBE"          # slot 2 is the name


def test_both_apply_paths_reach_the_code_slot():
    """The FORM path and APPLY -- `apply` and `apply_evaluated` have separate
    RSUBR branches, and a compiler's output has to work through both."""
    ip = _ip()
    ev(ip, '<PYDEFINE CUBE (N) "return T.Fix(args[0].value ** 3)">')
    assert ev(ip, "<CUBE 4>") == "64"             # <FORM ...>
    assert ev(ip, "<APPLY ,CUBE 4>") == "64"      # APPLY
    assert ev(ip, "<MAPF ,LIST ,CUBE (1 2 3)>") == "(1 8 27)"


def test_an_rsubr_entry_over_a_python_code_slot_applies():
    """RSUBR-ENTRY is how the era shares one code vector between entries; it
    has to work over a Python slot too, or ch19 parity stops at RSUBR."""
    ip = _ip()
    ev(ip, '<SETG DBL <PYCODE "lambda interp, args: T.Fix(2 * args[0].value)">>')
    ev(ip, "<SETG ENT <CHTYPE <CHTYPE ,DBL VECTOR> RSUBR-ENTRY>>")
    assert ev(ip, "<TYPE ,ENT>") == "RSUBR-ENTRY"
    assert ev(ip, "<ENT 21>") == "42"


# -- the disable switch -----------------------------------------------------

@pytest.mark.parametrize("form", [
    '<PYCODE "lambda interp, args: args[0]">',
    '<PYDEFINE F (N) "return args[0]">',
])
def test_allow_pycode_false_refuses(form):
    """A session loading untrusted source can refuse embedded Python; the
    error has its own name so the refusal is not confused with a compile
    failure."""
    ip = _ip(allow_pycode=False)
    assert err_atom(ip, form) == "PYCODE-DISABLED"


def test_allow_pycode_true_is_the_default():
    assert getattr(pymdl.new_interpreter(), "allow_pycode", True) is not False


# -- the error names --------------------------------------------------------

def test_bad_pycode_is_named_not_leaked():
    """A Python-level failure must arrive as an MDL error with a canonical
    name, not as a host traceback -- and not as a raw English STRING either.

    Until 2026-08-18 a compile failure led its banner with the quoted message
    ("PYCODE compile error: name 'this' is not defined") because _CANON_PREFIX
    covered "PYCODE expression must yield" and not the compile failure.  It has
    a pymdl-native name now (16.6: new code adds new names to ERRORS), beside
    the PYCODE-DISABLED that was already there."""
    ip = _ip()
    for form, want in (
            ('<PYCODE 5>', "ARG-WRONG-TYPE"),                  # not a STRING
            ('<PYCODE "this is not python">', "PYCODE-COMPILE-ERROR"),
            ('<PYCODE "42">', "ARG-WRONG-TYPE"),               # not callable
            ('<PYDEFINE F>', "ARG-WRONG-TYPE"),                # too few
    ):
        assert err_atom(ip, form) == want, form


# -- the sidecar ------------------------------------------------------------

def test_a_sidecar_installs_subrs_for_its_mdl_file(tmp_path):
    """The per-file analog of the pymac side-load: <path>.py beside <path>,
    run AFTER the MDL file so it can override what the file defined."""
    from pymdl.subrs.embed import load_sidecar, sidecar_path
    src = tmp_path / "thing.99"
    src.write_text("<DEFINE FROMMDL () 1>")
    sidecar_path_ = sidecar_path(src)
    with open(sidecar_path_, "w") as f:
        f.write("@subr('FROMPY')\n"
                "def _fp(interp, args):\n"
                "    return T.Fix(7)\n"
                "def install(interp):\n"
                "    interp.gvals[('INSTALLED', None)] = T.Fix(1)\n")
    ip = _ip()
    pymdl.evaluate_str('<FLOAD "%s">' % src, ip)
    assert load_sidecar(ip, str(src)) == str(sidecar_path_)
    assert ev(ip, "<FROMPY>") == "7"              # module-level decorator ran
    assert ev(ip, ",INSTALLED") == "1"            # install(interp) ran too


def test_no_sidecar_is_not_an_error(tmp_path):
    from pymdl.subrs.embed import load_sidecar
    src = tmp_path / "plain.99"
    src.write_text("<DEFINE F () 1>")
    assert load_sidecar(_ip(), str(src)) is None


def test_a_sidecar_is_refused_when_pycode_is_disabled(tmp_path):
    from pymdl.subrs.embed import load_sidecar, sidecar_path
    src = tmp_path / "thing.99"
    src.write_text("<DEFINE F () 1>")
    with open(sidecar_path(src), "w") as f:
        f.write("raise AssertionError('must not run')\n")
    assert load_sidecar(_ip(allow_pycode=False), str(src)) is None
