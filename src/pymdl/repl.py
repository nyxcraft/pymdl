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

from .reader import Reader, ReadError, _SKIP
from .printer import unparse
from .env import MDLError
from . import new_interpreter, evaluate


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

    DEL = ("\x7f", "\x08")        # rubout / Backspace
    NUL = "\x00"                  # ^@  delete line
    CTRL_D = "\x04"               # retype line
    CTRL_L = "\x0c"               # clear screen + retype
    ESC = "\x1b"                  # evaluate (shown as $)
    ABORT = ("\x13", "\x0f")      # ^S / ^O  abort current input

    def __init__(self):
        self.buf: list[str] = []

    def feed(self, ch: str):
        buf = self.buf
        if ch == self.ESC:
            autopair = bool(buf) and buf[-1] == "!"
            if autopair:
                buf.pop()                                  # the ! is the pair signal
            src = "".join(buf)
            closers, in_str = _scan(src)
            if autopair:
                self.buf = []
                return [("echo", "$\n"), ("eval", src + closers)]
            if not closers and not in_str:                 # balanced -> evaluate
                self.buf = []
                return [("echo", "$\n"), ("eval", src)]
            return [("echo", "$")]                          # unclosed: wait for more
        if ch in self.DEL:
            if buf:
                buf.pop()
                return [("echo", "\b \b")]                  # erase on a display terminal
            return [("echo", "\n")]
        if ch == self.NUL:                                  # ^@
            self.buf = []
            return [("echo", "\n")]
        if ch in self.ABORT:                                # ^S / ^O (at the prompt)
            self.buf = []
            return [("echo", "\n")]
        if ch == self.CTRL_D:
            return [("echo", "\n" + "".join(buf))]
        if ch == self.CTRL_L:
            return [("echo", "\x1b[2J\x1b[H" + "".join(buf))]
        buf.append(ch)
        return [("echo", ch)]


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
            print(unparse(evaluate(interp, obj)), file=out)
        except MDLError as e:
            irr = " ".join(unparse(i) for i in e.irritants)
            print(f";ERROR: {e.message}{(' ' + irr) if irr else ''}", file=out)


def _fload_init(interp, out=sys.stdout) -> None:
    """FLOAD the startup init file if it exists (manual 1.3: MDL FLOADs ``MUDDLE
    INIT`` / ``MUDDLE.INIT`` at startup).  A no-op when absent; FLOAD resolves it
    as ``muddle.init`` under the file root.  Reports but does not propagate an
    error in the init file, so the listener still comes up."""
    from .reader import Reader
    try:
        evaluate(interp, Reader('<FLOAD "MUDDLE" "INIT">', interp).read())
    except MDLError as e:
        print(f";ERROR in MUDDLE INIT: {e.message}", file=out)


def _eval_print(interp, src, out) -> None:
    """Interpret the objects in ``src`` and print each result (PRIN1), MDL-style;
    errors are reported and the rest of the buffer is abandoned."""
    r = Reader(src, interp)
    try:
        while not r.at_end():
            obj = r.read()
            if obj is _SKIP:
                continue
            out.write(unparse(evaluate(interp, obj)) + "\n")
    except ReadError as e:
        out.write(f";READ-ERROR: {e}\n")
    except MDLError as e:
        irr = " ".join(unparse(i) for i in e.irritants)
        out.write(f"*ERROR*\r\n{e.message}{(' ' + irr) if irr else ''}\r\n"
                  "LISTENING-AT-LEVEL 1 PROCESS 1\r\n")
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
        _emit(interp, data, pair)                # redirected to a file/capture channel
    else:
        out.write(data); out.flush()


def interactive(interp, out=sys.stdout) -> None:
    """A char-level listener implementing MDL's input editing (manual 1.2).  Reads
    the terminal a character at a time in cbreak mode; the LineEditor handles the
    buffer and signals when to evaluate.  ^C (SIGINT) aborts a running evaluation
    and returns to listening."""
    import termios, tty
    fd = sys.stdin.fileno()
    ed = LineEditor()
    out.write("LISTENING-AT-LEVEL 1 PROCESS 1\r\n"); out.flush()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        # clear IXON so ^S/^O reach us as bytes instead of being eaten by the OS as
        # XOFF/XON flow control -- MDL runs the tty with flow control off so it can
        # read the interrupt characters itself (ch1.2).
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~termios.IXON
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        # the tty is now a live single-key stream: let program-level <TYI>/<TTYECHO>
        # read/control it directly (ch11.8) while we are blocked in _eval_print, and
        # arm the EVAL poll so a typed ^S/^O aborts a running evaluation (ch1.2).
        interp._tty_fd = fd
        from .subrs.interrupts import _arm
        _arm(interp)
        while True:
            try:
                ch = sys.stdin.read(1)
            except KeyboardInterrupt:                       # ^C while typing
                ed.buf = []; out.write("\r\n"); out.flush(); continue
            if not ch:                                      # EOF (^D at a true EOF)
                break
            for kind, data in ed.feed(ch):
                if kind == "echo":
                    _echo(interp, out, data)
                elif kind == "eval":
                    try:
                        _eval_print(interp, data, out)
                    except KeyboardInterrupt:               # ^C during evaluation
                        out.write("\r\n;ABORTED\r\nLISTENING-AT-LEVEL 1 PROCESS 1\r\n")
                        out.flush()
    finally:
        interp.__dict__.pop("_tty_fd", None)
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\n")


def main(argv=None) -> int:
    import os
    argv = list(argv if argv is not None else sys.argv[1:])
    interp = new_interpreter()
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
        if argv:
            for path in argv:
                with open(path, encoding="latin-1") as f:
                    run(f.read(), interp=interp)
            return 0
        # an interactive terminal gets the char-level listener (manual 1.2); piped or
        # redirected input falls back to the batch reader.
        try:
            istty = sys.stdin.isatty()
        except (ValueError, OSError):
            istty = False
        if istty:
            try:
                import termios  # noqa: F401  (POSIX only)
            except ImportError:
                istty = False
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
