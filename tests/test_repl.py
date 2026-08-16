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


def test_random_matches_mdl_generator():
    # RANDOM is MDL's exact generator (mdl-1971-1987 mudsys/arith.mbd092): a two-word
    # shift-XOR recurrence seeded with that module's default RHI/RLOW (267762113337,
    # 155256071112 octal).  A fresh interpreter reproduces MDL's default sequence
    # bit-for-bit; these values are computed directly from the assembly.
    ip = pymdl.new_interpreter()
    seq = [pymdl.evaluate_str("<RANDOM>", ip).value for _ in range(6)]
    assert seq == [-17002352646, -5008989035, 3493507944,
                   33193902370, 33598445718, 17446139911]
    # <RANDOM s1 s2> resets both seeds (s1->RHI, s2->RLOW) then returns the first draw
    d = pymdl.new_interpreter()
    assert pymdl.evaluate_str("<RANDOM 1 2>", d).value == \
        pymdl.evaluate_str("<RANDOM 1 2>", pymdl.new_interpreter()).value


def test_tyi_reads_live_key_in_interactive_mode():
    # ch11.8.3: with the tty in cbreak (the interactive listener sets interp._tty_fd),
    # <TYI> reads one raw key directly instead of waiting for ESC; outside interactive
    # mode there is no _tty_fd and TYI falls back to READCHR.
    i = pymdl.new_interpreter()
    r, w = os.pipe()
    i._tty_fd = r                                  # stand in for the cbreak tty
    os.write(w, b"XYZ")
    assert unparse(pymdl.evaluate_str("<TYI>", i)) == "!\\X"
    assert unparse(pymdl.evaluate_str("<TYI ,INCHAN>", i)) == "!\\Y"   # explicit terminal chan
    assert unparse(pymdl.evaluate_str("<TYI>", i)) == "!\\Z"
    os.close(w)                                    # EOF -> the eof routine
    assert unparse(pymdl.evaluate_str("<TYI ,INCHAN '<+ 7 0>>", i)) == "7"
    os.close(r)


def test_echopair_routes_line_editing_echo():
    # ch11.8.1: ECHOPAIR ties INCHAN to the output CHANNEL its line-editing echo
    # goes to.  Default is OUTCHAN (-> stdout); a program can redirect the echo to a
    # capture/file CHANNEL.  The listener routes its LineEditor echo through this.
    import io as _io
    from pymdl.repl import _echo
    from pymdl.subrs.system import _channel
    i = pymdl.new_interpreter()
    assert unparse(pymdl.evaluate_str("<==? <ECHOPAIR ,INCHAN ,OUTCHAN> ,INCHAN>", i)) == "T"
    out = _io.StringIO(); _echo(i, out, "hi")
    assert out.getvalue() == "hi"                          # default pairing -> stdout
    cap = _channel(); cap._wbuf = []; cap._wpos = 0        # a capture/file channel
    i.lval("INCHAN")._echopair = cap
    out2 = _io.StringIO(); _echo(i, out2, "xy")
    assert "".join(cap._wbuf) == "xy" and out2.getvalue() == ""   # redirected there


def test_ctrl_c_batch_exits_cleanly(monkeypatch, tmp_path):
    # ^C (KeyboardInterrupt) outside the interactive listener exits neatly -- the
    # conventional SIGINT status 130, no Python traceback -- rather than propagating.
    import pymdl.repl as R

    def _boom(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(R, "run", _boom)
    f = tmp_path / "p.mud"; f.write_text("<+ 1 2>")
    assert R.main([str(f)]) == 130            # caught; no KeyboardInterrupt escapes


def test_control_s_stops_a_running_eval_and_returns_t_to_lerr():
    # ch16.8: a typed ^S/^O "causes it to stop what is happening and return to
    # the FRAME .LERR!-INTERRUPTS, returning the ATOM T" -- a RECOVERABLE
    # <ERRET T .LERR>, not an abort to level 1 (MDL 55, 2026-08-16: at level 2
    # <ERRET 10 .LERR!-INTERRUPTS> resumes the erring call with 10).  The eval
    # poll reads the live tty (interp._tty_fd), delivers active characters as
    # the "CHAR" interrupt (the appendix-5 QUITTER handler), and buffers the
    # rest for <TYI>.
    import pytest
    from pymdl.env import ErretTransfer, MDLError
    from pymdl.subrs.interrupts import _poll, _arm
    i = pymdl.new_interpreter()
    r, w = os.pipe()
    i._tty_fd = r
    _arm(i)                                       # a live tty arms the eval poll
    # a non-active char typed during eval is buffered, not lost, and read by TYI
    os.write(w, b"X")
    _poll(i)
    assert unparse(pymdl.evaluate_str("<TYI>", i)) == "!\\X"
    # ^S is active -> QUITTER returns T to .LERR (here: the REP's own LISTEN)
    os.write(w, b"\x13")
    with pytest.raises(ErretTransfer) as ei:
        _poll(i)
    assert unparse(ei.value.value) == "T"
    os.close(r); os.close(w)
    # end to end: a ^S pending on the tty stops a running loop.  With no error
    # level open, .LERR is the REP's LISTEN, so an API-driven eval surfaces the
    # strip-to-top-level carrying the T (the same route <ERRET T> takes)
    j = pymdl.new_interpreter()
    r2, w2 = os.pipe(); j._tty_fd = r2; _arm(j)
    os.write(w2, b"\x13")
    with pytest.raises(MDLError) as ej:
        pymdl.evaluate_str(
            "<REPEAT ((N 0)) <COND (<G? .N 5000000> <RETURN>)> <SET N <+ .N 1>>>", j)
    assert ej.value.message == "ERRET-TO-TOP-LEVEL"
    assert unparse(ej.value.irritants[0]) == "T"
    os.close(r2); os.close(w2)


def test_ctrl_g_recoverable_interrupt_resumes():
    # ch1.2: ^G is a *recoverable* interrupt -- it stops a running eval into a nested
    # LISTEN level; <ERRET value> exits that level and the interrupted computation
    # RESUMES (unlike ^S/^O, which abort).
    import io
    from pymdl.subrs.interrupts import _arm
    i = pymdl.new_interpreter()
    r, w = os.pipe(); i._tty_fd = r; _arm(i)
    i.out = io.StringIO()                                   # capture the banner
    i.input_lines = ["<SETG SAW <+ 40 2>>", "<ERRET T>"]   # done in the ^G listener
    os.write(w, b"\x07")                                    # ^G pending
    res = pymdl.evaluate_str(
        "<REPEAT ((N 0)) <COND (<G? .N 100000> <RETURN .N>)> <SET N <+ .N 1>>>", i)
    assert unparse(res) == "100001"                         # loop resumed and finished
    assert unparse(pymdl.evaluate_str(",SAW", i)) == "42"   # nested listener ran
    assert "LISTENING-AT-LEVEL 2" in i.out.getvalue()
    os.close(r); os.close(w)


def test_ttyecho_toggles_terminal_echo_in_interactive_mode():
    import pty, termios
    i = pymdl.new_interpreter()
    m, s = pty.openpty()
    try:
        i._tty_fd = s
        assert termios.tcgetattr(s)[3] & termios.ECHO          # echo on initially
        pymdl.evaluate_str("<TTYECHO ,INCHAN <>>", i)
        assert not (termios.tcgetattr(s)[3] & termios.ECHO)    # turned off
        pymdl.evaluate_str("<TTYECHO ,INCHAN T>", i)
        assert termios.tcgetattr(s)[3] & termios.ECHO          # back on
    finally:
        os.close(m); os.close(s)
