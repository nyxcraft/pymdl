"""A READ-EVAL-PRINT loop (Phase 2).

Reads objects from a string or stdin, evaluates each, and prints the result.
MDL errors are reported and evaluation of the remaining input continues (a
simplified stand-in for real LISTEN levels, which arrive later).

At a real terminal, ``main`` runs an interactive char-level listener that
implements MDL's input editing (manual 1.2): ESC (shown as ``$``) evaluates the
buffer, ``!``+ESC auto-pairs unclosed brackets first, rubout/Backspace deletes,
``^@`` clears the line, ``^D`` retypes it, ``^L`` clears the screen and retypes.
Piped/redirected input falls back to the batch reader.
"""

from __future__ import annotations

import sys

from . import evaluate, new_interpreter
from .env import MDLError
from .env import RestoreTransfer as _RestoreTransfer
from .printer import unparse
from .reader import _SKIP, Reader, ReadError

# --- input editing (manual 1.2) --------------------------------------------

_OPEN = {"<": ">", "(": ")", "[": "]", "{": "}"}
_CLOSE = set(_OPEN.values())


def _scan(src: str):
    """Return (closer-string, in-string?) for ``src``: the brackets still open
    (innermost last, so the string closes them in order), and whether it ends
    inside an unterminated STRING.  String contents and ``\\`` escapes are
    skipped so brackets inside "..." don't count."""
    stack, in_str, esc = [], False, False
    for c in src:
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c in _OPEN:
            stack.append(_OPEN[c])
        elif c in _CLOSE:
            if stack and stack[-1] == c:
                stack.pop()
    return "".join(reversed(stack)), in_str


class LineEditor:
    """MDL's input-editing buffer as a pure state machine (manual 1.2): feed it
    one input character at a time; it returns a list of actions for the driver to
    perform -- ``("echo", str)`` to print, ``("eval", src)`` to interpret.  No
    I/O, so it is unit-testable; the tty driver just wraps it."""

    DEL = ("\x7f", "\x08")  # rubout / Backspace
    NUL = "\x00"  # ^@  delete line
    CTRL_D = "\x04"  # retype line
    CTRL_G = "\x07"  # act as if an error occurred (manual 1.2)
    CTRL_L = "\x0c"  # clear screen + retype
    ESC = "\x1b"  # evaluate (shown as $)
    ABORT = ("\x13", "\x0f")  # ^S / ^O  abort current input

    def __init__(self, printing=False):
        self.buf: list[str] = []
        self.printing = printing  # hardcopy terminal: rubout echoes the
        self._rub_open = False  # deleted chars between backslashes

    def _close_rub(self):
        if self._rub_open:
            self._rub_open = False
            return "\\"
        return ""

    def feed(self, ch: str):
        buf = self.buf
        if ch == self.ESC:
            autopair = bool(buf) and buf[-1] == "!"
            if autopair:
                buf.pop()  # the ! is the pair signal
            src = "".join(buf)
            closers, in_str = _scan(src)
            if autopair:
                self.buf = []
                return [("echo", "$\n"), ("eval", src + closers)]
            if not closers and not in_str:  # balanced -> evaluate
                self.buf = []
                return [("echo", "$\n"), ("eval", src)]
            return [("echo", "$")]  # unclosed: wait for more
        if ch in self.DEL:
            if buf:
                gone = buf.pop()
                if self.printing:
                    # a printing terminal cannot erase ink: echo the deleted
                    # character, opening with a backslash (the ITS convention;
                    # normal input closes the run with another backslash)
                    pre = "" if self._rub_open else "\\"
                    self._rub_open = True
                    return [("echo", pre + gone)]
                return [("echo", "\b \b")]  # erase on a display terminal
            return [("echo", "\n")]
        if ch == self.NUL:  # ^@
            self.buf = []
            return [("echo", "\n")]
        if ch in self.ABORT:  # ^S / ^O (ch16.8)
            # not merely "flush the typed line": 16.8 says ^S "causes it to stop
            # what is happening and return to the FRAME .LERR!-INTERRUPTS,
            # returning the ATOM T" -- the driver fires the "CHAR" interrupt so
            # QUITTER does exactly that (a recoverable <ERRET T .LERR>).
            self.buf = []
            return [("echo", "\n"), ("quit", ch)]
        if ch == self.CTRL_G:
            # ^G acts as if an error had occurred (manual 1.2): the CONTROL-G
            # error banner, then a fresh listen prompt
            self.buf = []
            return [("echo", "^G\n"), ("control-g", "")]
        if ch == self.CTRL_D:
            return [("echo", "\n" + "".join(buf))]
        if ch == self.CTRL_L:
            return [("echo", "\x1b[2J\x1b[H" + "".join(buf))]
        if ch in ("\r", "\n"):
            # the Teco rule (ch11.8): a typed carriage-return enters CR+LF, so
            # a lone CR is typed as carriage-return followed by rubout
            buf.extend(("\r", "\n"))
            return [("echo", self._close_rub() + "\r\n")]
        buf.append(ch)
        return [("echo", self._close_rub() + ch)]


def prin1_text(interp, obj) -> str:
    """What the listener PRIN1s for a value: through the interpreter, so a
    TYPE's PRINTTYPE how applies (the era REP prints 5000 for a TIME whose
    PRINTTYPE is FIX; ch6.4.4)."""
    from .subrs.io import _render

    return _render(interp, unparse, obj)


def run(source=None, out=sys.stdout, interp=None) -> None:
    text = source if source is not None else sys.stdin.read()
    interp = interp or new_interpreter()
    interp.out = out
    reader = Reader(text)
    while not reader.at_end():
        try:
            obj = reader.read()
        except ReadError as e:
            print(f";READ-ERROR: {e}", file=out)
            return
        try:
            print(prin1_text(interp, evaluate(interp, obj)), file=out)
        except MDLError as e:
            irr = " ".join(unparse(i) for i in e.irritants)
            print(f";ERROR: {e.message}{(' ' + irr) if irr else ''}", file=out)
        except _RestoreTransfer:
            # a completed <RESTORE> (11.6.2): the restored world's <SAVE>
            # returns again with "RESTORED"; later forms run in the new state
            print('"RESTORED"', file=out)


def _fload_init(interp, out=sys.stdout) -> None:
    """FLOAD the startup init file if it exists (manual 1.3: MDL FLOADs ``MUDDLE
    INIT`` / ``MUDDLE.INIT`` at startup).  A no-op when absent; FLOAD resolves it
    as ``muddle.init`` under the file root.  Reports but does not propagate an
    error in the init file, so the listener still comes up."""

    try:
        evaluate(interp, Reader('<FLOAD "MUDDLE" "INIT">', interp).read())
    except MDLError as e:
        # no init file is the ordinary case (manual 1.3: FLOADed "if it
        # exists") -- silent; a broken one is reported
        # "if it exists": FLOAD's absent-file error is the era's
        # FILE-SYSTEM-ERROR (it was FILE-NOT-FOUND here until 2026-08-30, which
        # is RESTORE's name), so match both -- a startup that reported "no init
        # file" as a broken one would be the loudest possible regression.
        msg = str(getattr(e, "message", ""))
        if "FILE-SYSTEM-ERROR" in msg or "FILE-NOT-FOUND" in msg:
            return
        print(f";ERROR in MUDDLE INIT: {e.message}", file=out)


def _eval_print(interp, src, out) -> None:
    """Interpret the objects in ``src`` and print each result (PRIN1), MDL-style;
    errors are reported and the rest of the buffer is abandoned."""
    from . import types as T
    from .env import RestoreTransfer

    r = Reader(src, interp)
    try:
        while not r.at_end():
            obj = r.read()
            if obj is _SKIP:
                continue
            try:
                out.write(prin1_text(interp, evaluate(interp, obj)) + "\n")
            except RestoreTransfer:
                # a completed <RESTORE>: the restored world's <SAVE> returns
                # again at this listener, with the value "RESTORED" (11.6.2)
                out.write('"RESTORED"\n')
    except ReadError as e:
        out.write(f";READ-ERROR: {e}\n")
    except MDLError as e:
        if getattr(e, "message", None) == "ERRET-TO-TOP-LEVEL":
            # <ERRET v> at level 1: the REP's LISTEN returns and TOPLEVEL
            # calls it again -- the banner reappears (era main.mcr342)
            out.write("LISTENING-AT-LEVEL 1 PROCESS 1\r\n")
        else:
            # An error that escaped the level machinery -- a READ-time one has
            # no frame to signal at, so it arrives here.  The era reports it
            # like any other: EACH irritant on its own line, an ERRORS-oblist
            # ATOM PRINCed without its trailer, and a NEW level (MDL 55,
            # 2026-08-16: 34359738368 answers NUMBER-OUT-OF-RANGE / READ and
            # leaves you at LISTENING-AT-LEVEL 2).
            from .subrs.builtins2 import canonical_args
            from .subrs.errctl import _error_level

            try:
                args = list(canonical_args(interp, e))
            except Exception:
                args = [T.Atom(e.message)] + list(e.irritants)
            if getattr(interp, "interactive_errors", False):
                saved, interp.out = interp.out, out
                try:
                    _error_level(interp, args, is_error=True)
                finally:
                    interp.out = saved
            else:
                from .subrs.errctl import _level_banner

                saved, interp.out = interp.out, out
                try:
                    _level_banner(interp, args, True)
                finally:
                    interp.out = saved
                out.write("LISTENING-AT-LEVEL 1 PROCESS 1\r\n")
    out.flush()


def _echo(interp, out, data):
    """Write line-editing echo to the channel INCHAN is ECHOPAIRed to (ch11.8.1).
    The default pairing is OUTCHAN (the terminal) -> stdout, unchanged; a program
    that ECHOPAIRs INCHAN to a file/capture CHANNEL redirects the echo there."""
    pair = None
    for get in (lambda: interp.lval("INCHAN"), lambda: interp.gval("INCHAN")):
        try:
            pair = getattr(get(), "_echopair", None)
        except Exception:
            pair = None
        if pair is not None:
            break
    if pair is not None and getattr(pair, "_wbuf", None) is not None:
        from .subrs.io import _emit

        _emit(interp, data, pair)  # redirected to a file/capture channel
    else:
        out.write(data)
        out.flush()


import contextlib


@contextlib.contextmanager
def tty_session(interp):
    """Put the controlling terminal in MDL's character mode for the duration:
    cbreak with flow control off, ``interp._tty_fd`` set so <TYI>/<TTYECHO> and
    the era line editor read and manage it directly (ch11.8), and the EVAL poll
    armed so typed interrupt characters reach a running program (ch1.2)."""
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        # clear IXON so ^S/^O reach us as bytes instead of being eaten by the OS
        # as XOFF/XON flow control -- MDL runs the tty with flow control off so
        # it can read the interrupt characters itself (ch1.2).
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~termios.IXON
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        interp._tty_fd = fd
        interp._tty_session = True  # the session owns the terminal modes
        # ch11.2.8.1: the console CHANNEL's geometry slots reflect the real
        # terminal -- 13 chars-per-line, 15 lines-per-page (MEND and PP size
        # their displays from these)
        try:
            import os as _os

            from . import types as _T

            sz = _os.get_terminal_size(fd)
            ch = interp.gval("OUTCHAN")
            # a pty with no size set reports 0 columns, and columns-1 = -1
            # would have PP wrapping against a negative width -- fall back to
            # the geometry the 55 boots with (<13 ,OUTCHAN> 80, <15 ...> 24)
            ch.set(13, _T.Fix(sz.columns - 1 if sz.columns > 1 else 80))
            ch.set(15, _T.Fix(sz.lines if sz.lines > 0 else 24))
        except Exception:
            pass
        from .subrs.interrupts import _arm

        _arm(interp)
        yield fd
    finally:
        interp.__dict__.pop("_tty_fd", None)
        interp.__dict__.pop("_tty_session", None)
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def is_printing_terminal(interp=None) -> bool:
    """A hardcopy-class terminal: rubout must echo deleted characters (ink
    cannot be erased).  Chosen by TERM, or forced via interp._printing_terminal."""
    import os

    if interp is not None and interp.__dict__.get("_printing_terminal") is not None:
        return bool(interp._printing_terminal)
    # NOTE: modern TERM=dumb means "no ANSI", not hardcopy -- only explicit
    # printing-terminal types (or the interp flag) select deleted-char echo
    return os.environ.get("TERM", "") in ("hardcopy", "tty33", "tty37", "lp")


def tty_readline(interp, out=None) -> str:
    """One line of console input through MDL's own editing (manual 1.2), for a
    program reading the terminal (Zork's command line) while a tty_session is
    active: rubout deletes (display-style erase; CRLF when the buffer is empty),
    ^@ kills the line, ^D retypes it, ^L clears the screen and retypes.  The
    line is activated by CR, returned without its terminator; echo goes through
    the INCHAN ECHOPAIRing and honors <TTYECHO> (the terminal ECHO bit)."""
    import os

    fd = interp._tty_fd
    out = out or sys.stdout
    buf: list[str] = []
    printing = is_printing_terminal(interp)
    rub_open = False
    while True:
        b = os.read(fd, 1)
        if not b:
            raise EOFError
        c = chr(b[0] & 0x7F)
        # in character mode the session owns the terminal's ECHO bit (off);
        # <TTYECHO channel pred> state lives on the input CHANNEL (ch11.8.2)
        echo_on = True
        for get in (lambda: interp.lval("INCHAN"), lambda: interp.gval("INCHAN")):
            try:
                echo_on = getattr(get(), "_ttyecho", True)
                break
            except Exception:
                continue
        if c in ("\r", "\n"):
            _echo(interp, out, ("\\" if rub_open else "") + "\r\n")
            return "".join(buf)
        if c in LineEditor.DEL:
            if buf:
                gone = buf.pop()
                if printing:
                    _echo(interp, out, ("" if rub_open else "\\") + gone)
                    rub_open = True
                else:
                    _echo(interp, out, "\b \b")
            else:
                _echo(interp, out, "\r\n")
            continue
        if c == LineEditor.NUL:  # ^@: kill the line
            buf = []
            _echo(interp, out, "\r\n")
            continue
        if c == LineEditor.CTRL_D:  # retype
            _echo(interp, out, "\r\n" + "".join(buf))
            continue
        if c == LineEditor.CTRL_L:  # clear screen + retype
            _echo(interp, out, "\x1b[2J\x1b[H" + "".join(buf))
            continue
        buf.append(c)
        if echo_on:
            _echo(interp, out, ("\\" if rub_open else "") + c)
        rub_open = False


def tty_read_form(interp, out=None) -> str:
    """One ESC-activated form from the console for a nested LISTEN/ERROR
    level (16.1): the same LineEditor discipline as the level-1 listener --
    rubout/^@/^D/^L editing, ESC (echoed as $) evaluates once the brackets
    balance -- reading interp._tty_fd directly."""
    import os

    fd = interp._tty_fd
    out = out or sys.stdout
    ed = LineEditor(printing=is_printing_terminal(interp))
    while True:
        b = os.read(fd, 1)
        if not b:
            raise EOFError
        for kind, data in ed.feed(chr(b[0] & 0x7F)):
            if kind == "echo":
                _echo(interp, out, data)
            elif kind == "quit":
                _fire_quit(interp, data)  # ^S: <ERRET T .LERR> (16.8)
            elif kind == "eval":
                return data


def fire_quit(interp, ch, out=None):
    """Deliver a typed ^S/^O as the "CHAR" interrupt it is (ch21.8.1), so the
    installed handler runs -- QUITTER's <ERRET T .LERR\\ !-INTERRUPTS> (16.8),
    or whatever handler the user put in front of it.

    QUITTER's ERRET makes the level it names RETURN, and at top level that is
    the REP's own LISTEN -- so the value lands where the REP prints values.
    MDL 55 (2026-08-31) shows exactly that: a typed ^S answers

        T

    with no banner, where an evaluated <ERRET 0> at the same level answers the
    LISTENING-AT-LEVEL line instead.  The transfer used to escape into
    `interactive`'s bare `except BaseException: pass` and nothing printed at
    all.  Catching it HERE, where the console event is handled, keeps that
    difference: this is a return INTO the listener, not a form the listener
    evaluated."""
    from . import types as _T
    from .env import ErretTransfer
    from .subrs import interrupts as _int
    from .subrs.assoc import getprop

    try:
        chan = interp.gval("INCHAN")
        ih = getprop(interp, chan, _T.Atom("INTERRUPT"))
    except Exception:
        chan, ih = None, None
    dest = out if out is not None else interp.out
    try:
        if ih is not None and getattr(ih, "type_name", None) == "IHEADER":
            _int._fire(interp, ih, [_T.Character(ch), chan])
        else:
            _int.s_quitter(interp, [_T.Character(ch), None])
    except ErretTransfer as e:
        if e.target is not getattr(interp, "_listen_act", None):
            # A real error LEVEL is the target: QUITTER's ERRET RESUMES the
            # erring call with T, and the value belongs to that computation --
            # ^S at a level 2 opened inside
            #   <PROG () <PRINC "B2"> <PRINC .A> <PRINC "A2"> 7>
            # makes <PRINC .A> answer T and the transcript reads TA27
            # (test_control_s_at_an_error_level_returns_t_to_lerr, measured
            # 2026-08-16).  Only the TOP-level case lands here.
            raise
        val = e.value if e.value is not None else _T.False_()
        dest.write(prin1_text(interp, val) + "\n")


_fire_quit = fire_quit  # the name the char-level driver has always used


def fire_control_g(interp, out=None):
    """^G: "acts as if an error had occurred" (manual 1.2) -- and on the era
    that means a REAL error, not a printed imitation of one.  MDL 55, asked at
    a terminal (2026-08-31):

        ^G   ->  *ERROR*
                 CONTROL-G?
                 LISTENING-AT-LEVEL 2 PROCESS 1

    the appendix-4 atom, PRINCed off the ERRORS oblist like any other, and a
    NEW listener level you can <ERRET> out of.  This used to write one fixed
    string: the wrong atom (`CONTROL-G!-ERRORS` -- a trailer the banner never
    prints, since ERRORS atoms PRINC bare) and no level at all, so ^G left you
    at level 1 with a banner that only looked like an error.

    Shared with tools/mdl55_errhandler.py's driver, so the differential
    exercises this path rather than a copy of it."""
    from .reader import _intern
    from .subrs.errctl import _error_level
    from .subrs.oblist import get_oblist

    atom = _intern(get_oblist(interp, "ERRORS"), "CONTROL-G?")
    saved = interp.out
    if out is not None:
        interp.out = out
    try:
        return _error_level(interp, [atom], is_error=True)
    finally:
        interp.out = saved


def interactive(interp, out=sys.stdout) -> None:
    """A char-level listener implementing MDL's input editing (manual 1.2).  Reads
    the terminal a character at a time in cbreak mode; the LineEditor handles the
    buffer and signals when to evaluate.  ^C (SIGINT) aborts a running evaluation
    and returns to listening.  Errors enter nested LISTEN levels (ch16) that
    read the console the same way."""
    ed = LineEditor()
    interp.interactive_errors = True  # ERROR -> LISTENING-AT-LEVEL 2 (16.2)
    out.write("LISTENING-AT-LEVEL 1 PROCESS 1\r\n")
    out.flush()
    with tty_session(interp):
        while True:
            try:
                ch = sys.stdin.read(1)
            except KeyboardInterrupt:  # ^C while typing
                ed.buf = []
                out.write("\r\n")
                out.flush()
                continue
            if not ch:  # EOF (^D at a true EOF)
                break
            for kind, data in ed.feed(ch):
                if kind == "echo":
                    _echo(interp, out, data)
                elif kind == "quit":
                    # at level 1 .LERR is the REP's own LISTEN, so <ERRET T
                    # .LERR> is "abandon what is being typed/run and re-prompt"
                    try:
                        _fire_quit(interp, data)
                    except BaseException:
                        pass
                elif kind == "control-g":
                    try:
                        fire_control_g(interp, out)
                    except BaseException:
                        pass
                    out.flush()
                elif kind == "eval":
                    try:
                        _eval_print(interp, data, out)
                    except KeyboardInterrupt:  # ^C during evaluation
                        out.write("\r\n;ABORTED\r\nLISTENING-AT-LEVEL 1 PROCESS 1\r\n")
                        out.flush()
    out.write("\n")


def main(argv=None) -> int:
    import os

    argv = list(argv if argv is not None else sys.argv[1:])
    interp = new_interpreter()
    # an interactive session gets full ch11.6.2 SAVE semantics: a
    # mid-program SAVE parks a live world for a later RESTORE to resume
    # (parked.py) AND, when the pending control stack is fully described
    # by resumable-frame records (resume.py), the save file itself
    # carries the recursion -- resumable ACROSS reboots
    interp._park_saves = True
    interp._resumable = True
    interp._rstack = []
    interp._opaque = 0
    # --random[=seed]: switch RANDOM off its deterministic default for varied play
    # (manual 3.5; deterministic is otherwise the default).
    rnd = [a for a in argv if a == "--random" or a.startswith("--random=")]
    for a in rnd:
        argv.remove(a)
        from .subrs.system import seed_random

        _, _, s = a.partition("=")
        seed_random(interp, int(s) if s.strip() else None)
    # An interactive MDL session loads from the current directory; enable that
    # (FLOAD is a no-op without a file root), then FLOAD the user's init file.
    if getattr(interp, "_file_root", None) is None:
        interp._file_root = os.getcwd()
    # ^C anywhere outside the interactive listener (which recovers it itself) exits
    # neatly -- no Python traceback -- with the conventional SIGINT status (130).
    try:
        _fload_init(interp)
        # an interactive terminal gets MDL's character mode (manual 1.2) -- for
        # the listener AND for a program run from files whose console reads
        # then go through the era line editor; piped or redirected input falls
        # back to the batch reader.
        try:
            istty = sys.stdin.isatty()
        except (ValueError, OSError):
            istty = False
        if istty:
            try:
                import termios
            except ImportError:
                istty = False
        if argv:

            def _run_files():
                for path in argv:
                    with open(path, encoding="latin-1") as f:
                        run(f.read(), interp=interp)

            if istty:
                with tty_session(interp):
                    _run_files()
            else:
                _run_files()
            return 0
        if istty:
            interactive(interp)
        else:
            run(interp=interp)
        return 0
    except KeyboardInterrupt:
        sys.stderr.write("\n")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
