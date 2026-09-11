"""The book's examples are tests (docs/pymdl/PLAN.md, decision 3).

Every fenced block marked ``mdl`` in docs/pymdl/*.md is a sequence of examples
against ONE fresh interpreter, so state threads through a block the way it
does in a session.  An example is a form and its printed result:

    ```mdl
    <SET FOO (1 2 3)>            ⇒ (1 2 3)
    <REST .FOO>                  ⇒ (2 3)
    <PRINC "hi">                 ⇒ "hi"   ; prints hi
    ```

The arrow is ``⇒`` (or ``=>``); what follows it, up to an optional ``;``
comment, is compared with the UNPARSE of the value.  A line without an arrow
is evaluated for its effect.  A result written as ``*ERROR* NAME`` expects an
MDLError whose message begins with NAME.  Blocks marked ``mdl-x`` are shown
but not run (transcripts, interactive sessions, era-machine output).

No chapter, no examples, and one sanity test keeps the runner honest."""

import glob
import os
import re
import shutil

import pytest

import pymdl
from pymdl import evaluate, unparse
from pymdl.env import MDLError
from pymdl.reader import Reader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "docs", "pymdl")
_FENCE = re.compile(r"^```mdl\s*\n(.*?)^```", re.S | re.M)
_ARROW = re.compile(r"\s(?:⇒|=>)\s")


_OPEN, _CLOSE = "<([", ">)]"


def _unbalanced(text):
    """True while ``text`` has an unclosed bracket or STRING -- the same test
    the listener makes before it evaluates what you typed (manual 1.2).

    The manual's examples define FUNCTIONs across several lines, comments and
    all, so a line is not a form; a form ends where its brackets close.
    """
    depth, i, in_str = 0, 0, False
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "\\":  # \c and !\c are one character, brackets included
            i += 2
            continue
        elif c in _OPEN:
            depth += 1
        elif c in _CLOSE:
            depth -= 1
        i += 1
    return in_str or depth > 0


def blocks(text):
    """[(lineno, [(form, expected-or-None), ...]), ...] for the mdl blocks of a chapter."""
    out = []
    # a block inside a "> **Measured**" box is quoted line by line; the quote
    # marks are not part of the example
    text = re.sub(r"^> ?", "", text, flags=re.M)
    for m in _FENCE.finditer(text):
        lineno = text.count("\n", 0, m.start()) + 1
        pairs = []
        held = ""  # a form still waiting for its closing bracket
        for ln in m.group(1).splitlines():
            ln = ln.rstrip()
            if held:
                held += "\n" + ln
                if _unbalanced(held):
                    continue
                ln, held = held, ""
            elif not ln.strip() or ln.lstrip().startswith(";"):
                continue
            elif _unbalanced(ln):
                held = ln
                continue
            parts = _ARROW.split(ln, maxsplit=1)
            form = parts[0].strip()
            exp = None
            if len(parts) == 2:
                exp = parts[1].split(" ;")[0].strip()
            pairs.append((form, exp))
        if pairs:
            out.append((lineno, pairs))
    return out


EXAMPLES = os.path.join(BOOK, "examples")


def run_block(pairs, root=None):
    """Run one block against a fresh interpreter.  ``root`` is the file root
    the block's FLOAD, FILE-ASSEMBLE and friends see; the test gives each
    block a scratch copy of docs/pymdl/examples/, so a chapter can ship the
    files its examples read and an example can write beside them."""
    ip = pymdl.new_interpreter()
    if root is not None:
        ip._file_root = root
    for form, exp in pairs:
        if exp is not None and exp.startswith("*ERROR*"):
            want = exp[len("*ERROR*") :].strip()
            with pytest.raises(MDLError) as ei:
                evaluate(ip, Reader(form, ip).read())
            assert str(ei.value).startswith(want), "%s: %r, book says *ERROR* %s" % (
                form,
                str(ei.value),
                want,
            )
            continue
        got = unparse(evaluate(ip, Reader(form, ip).read()), ip)
        if exp is not None:
            assert got == exp, "%s ⇒ %r, book says %r" % (form, got, exp)


def _cases():
    cases = []
    for path in sorted(glob.glob(os.path.join(BOOK, "*.md"))):
        text = open(path, encoding="utf-8").read()
        for lineno, pairs in blocks(text):
            cases.append(pytest.param(pairs, id="%s:%d" % (os.path.basename(path), lineno)))
    return cases


@pytest.mark.parametrize("pairs", _cases())
def test_book_example_block(pairs, tmp_path, monkeypatch):
    # the book describes the defaults: no compiler switch, no compile-all
    # harness leaking in from another test's process environment
    for var in ("PYMDL_ERA_COMPILER", "PYMDL_PYCOMPILE_ALL", "PYMDL_PYCOMPILE_ONLY"):
        monkeypatch.delenv(var, raising=False)
    root = tmp_path / "examples"
    shutil.copytree(EXAMPLES, root) if os.path.isdir(EXAMPLES) else root.mkdir()
    run_block(pairs, str(root))


def test_the_runner_itself():
    text = (
        "text\n```mdl\n<SET FOO (1 2 3)>  ⇒ (1 2 3)\n"
        "<REST .FOO> => (2 3)  ; a comment\n<1 ()> ⇒ *ERROR* OUT-OF-BOUNDS\n"
        # a form continued over three lines, with a STRING comment holding a
        # bracket -- the manual writes its FUNCTIONs this way
        '<DEFINE SQ (X)\n   ;"squares .X > 0 too"\n   <* .X .X>>  ⇒ SQ\n'
        "<SQ 7> ⇒ 49\n```\n"
        "```mdl-x\nnot run\n```\n"
    )
    bl = blocks(text)
    assert len(bl) == 1 and len(bl[0][1]) == 5
    assert bl[0][1][3][0].count("\n") == 2  # the three lines came back as one form
    run_block(bl[0][1])
