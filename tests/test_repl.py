"""REPL startup behavior (manual 1.3) and interactive input editing (manual 1.2)."""
import os

import pymdl
from pymdl.repl import _fload_init, LineEditor, _scan
from pymdl.printer import unparse


def _feed(s):
    """Feed string s to a fresh LineEditor; return (editor, all-actions)."""
    ed = LineEditor()
    acts = []
    for c in s:
        acts += ed.feed(c)
    return ed, acts


def _evals(acts):
    return [d for k, d in acts if k == "eval"]


def test_scan_bracket_balance():
    assert _scan("<+ 1 2>") == ("", False)
    assert _scan("<+ 1 <* 2") == (">>", False)
    assert _scan("(a [b") == ("])", False)
    assert _scan('<PRINC "ab') == (">", True)        # open string
    assert _scan('<PRINC "a>b">') == ("", False)     # bracket inside string ignored


def test_editor_eval_on_balanced_esc():
    ed, acts = _feed("<+ 1 2>\x1b")
    assert _evals(acts) == ["<+ 1 2>"]
    assert ed.buf == []                               # buffer reset after eval


def test_editor_unclosed_esc_waits():
    ed, acts = _feed("<+ 1 2\x1b")
    assert _evals(acts) == []                         # no eval -- unclosed
    assert "".join(ed.buf) == "<+ 1 2"                # buffer kept


def test_editor_bang_esc_autopairs():
    ed, acts = _feed("<+ 1 <* 3 4!\x1b")
    assert _evals(acts) == ["<+ 1 <* 3 4>>"]          # ! + ESC pairs the brackets
    assert ed.buf == []


def test_editor_rubout_and_clear():
    ed, _ = _feed("abc\x7f")
    assert "".join(ed.buf) == "ab"                    # rubout deletes last
    ed, _ = _feed("abc\x08")
    assert "".join(ed.buf) == "ab"                    # Backspace too
    ed, _ = _feed("abc\x00")
    assert ed.buf == []                               # ^@ clears the line


def test_editor_ctrl_d_retypes():
    ed, acts = _feed("ab\x04")
    assert any(k == "echo" and d.endswith("ab") for k, d in acts)   # ^D retypes buffer
    assert "".join(ed.buf) == "ab"                    # buffer unchanged


def test_fload_init_loads_muddle_init(tmp_path):
    # manual 1.3: at startup MDL FLOADs MUDDLE INIT / MUDDLE.INIT if it exists.
    (tmp_path / "muddle.init").write_text("<SETG INIT-RAN 42>")
    i = pymdl.new_interpreter()
    i._file_root = str(tmp_path)
    _fload_init(i)
    assert unparse(pymdl.evaluate_str("<GASSIGNED? INIT-RAN>", i)) == "T"
    assert unparse(pymdl.evaluate_str(",INIT-RAN", i)) == "42"


def test_fload_init_no_file_is_noop(tmp_path):
    # absent init file -> a clean no-op (FLOAD returns DONE for a missing file).
    i = pymdl.new_interpreter()
    i._file_root = str(tmp_path)
    _fload_init(i)                                   # must not raise
    assert unparse(pymdl.evaluate_str("<GASSIGNED? INIT-RAN>", i)) == "#FALSE ()"


def test_random_signed_deterministic_and_seedable():
    # manual 3.5: RANDOM spans the whole (signed) FIX range and, by default, a fresh
    # interpreter reproduces the same sequence; seed_random() switches to varied play.
    a = pymdl.new_interpreter(); b = pymdl.new_interpreter()
    seqa = [pymdl.evaluate_str("<RANDOM>", a).value for _ in range(50)]
    seqb = [pymdl.evaluate_str("<RANDOM>", b).value for _ in range(50)]
    assert seqa == seqb                                   # deterministic by default
    big = [pymdl.evaluate_str("<RANDOM>", a).value for _ in range(3000)]
    assert any(v < 0 for v in big) and all(-(2**35) <= v <= 2**35 - 1 for v in big)
    # <MOD <RANDOM> n> stays 0..n-1 (number-theoretic MOD), so picks are positive
    picks = [pymdl.evaluate_str("<+ 1 <MOD <RANDOM> 10>>", a).value for _ in range(200)]
    assert all(1 <= p <= 10 for p in picks)
    c = pymdl.new_interpreter(); pymdl.seed_random(c, 42)
    assert [pymdl.evaluate_str("<RANDOM>", c).value for _ in range(5)] != seqa[:5]
