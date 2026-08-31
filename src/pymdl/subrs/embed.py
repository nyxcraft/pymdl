"""Embedding Python in MDL source -- the pymdl analog of ch19 compiled RSUBRs.

On the PDP-10, an RSUBR's "code vector" is machine code compiled from MDL.  In
pymdl the host language is Python, so the faithful analog of compiled code is a
Python callable, and these SUBRs let *new* MDL source embed one inline:

    <SETG SQUARE <PYCODE "lambda interp, args: T.Fix(args[0].value ** 2)">>
    <SQUARE 7>                                   ; => 49

    <PYDEFINE CUBE (N) "return T.Fix(args[0].value ** 3)">
    <CUBE 3>                                     ; => 27

The result is a genuine RSUBR (ch19): APPLICABLE, TYPE? RSUBR, applied via its
code slot.  This is purely additive -- no authentic game file calls PYCODE or
PYDEFINE, so existing loads are unaffected; it coexists with the per-version
pymac side-load (src/zork/<version>/py/pymac/) rather than replacing it.

The embedded code runs with these names in scope:
    interp     the interpreter            T          pymdl.types
    args       evaluated argument list    MDLError   the error type
A callable takes ``(interp, args)`` (args already EVAL'd) and returns an MDL
object.  Disabled unless ``interp.allow_pycode`` is true (default true); set it
false to refuse embedded Python (e.g. when loading untrusted source).
"""

from __future__ import annotations

import os

from .. import types as T
from ..env import MDLError
from .registry import subr


def _ns(interp):
    """The namespace exposed to embedded Python."""
    return {"T": T, "MDLError": MDLError, "interp": interp, "__builtins__": __builtins__}


def _as_rsubr(callable_, name, interp):
    """Wrap a Python ``f(interp, args)`` as an RSUBR (ch19): a VECTOR
    [code name decl] CHTYPEd to RSUBR, whose code slot is a PYCODE.

    PYCODE, not SUBR: this is code, and an era RSUBR's code slot answers
    CODE rather than the type a builtin answers.  It was a plain SUBR until
    pycomp's slots got their own type, which left the two Python code paths
    reporting differently for the same kind of thing."""
    code = T.PyCode(name, lambda i, a: callable_(i, a))
    decl = T.False_()
    return T.Vector([code, T.Atom(name), decl]).chtype("RSUBR")


def _guard(interp):
    if not getattr(interp, "allow_pycode", True):
        raise MDLError("PYCODE is disabled (interp.allow_pycode is false)")


def sidecar_path(mdl_path):
    """The Python sidecar path for an MDL source file: ``<path>.py`` (e.g.
    ``rooms.99`` -> ``rooms.99.py``).  The full name is suffixed so it is
    unambiguous with MDL's version-numbered extensions."""
    return str(mdl_path) + ".py"


def load_sidecar(interp, mdl_path):
    """Autodetect and run a Python sidecar for an MDL source file -- the per-file,
    automatic analog of the per-version pymac side-load.  Returns the sidecar path
    if one was run, else None.

    For source file <path> the sidecar is <path>.py.  It runs with these names in
    scope: ``interp``, ``T`` (pymdl.types), ``MDLError``, and ``subr``/``fsubr``
    decorators that install a SUBR/FSUBR into THIS interpreter.  Module-level code
    runs immediately; if the sidecar defines ``install(interp)`` it is then called
    (pymac style).  Honors ``interp.allow_pycode`` (default true).

    Purely additive: no authentic game file has a sidecar, so existing loads are
    unaffected.  Run after the MDL file so a sidecar can override its definitions."""
    if not getattr(interp, "allow_pycode", True):
        return None
    sidecar = sidecar_path(mdl_path)
    if not os.path.exists(sidecar):
        return None

    def _subr(name):
        def deco(fn):
            interp.gvals[(name, None)] = T.Subr(name, fn)
            return fn

        return deco

    def _fsubr(name):
        def deco(fn):
            interp.gvals[(name, None)] = T.Fsubr(name, fn)
            return fn

        return deco

    ns = {
        "interp": interp,
        "T": T,
        "MDLError": MDLError,
        "subr": _subr,
        "fsubr": _fsubr,
        "__builtins__": __builtins__,
        "__file__": sidecar,
        "__name__": "_sidecar",
    }
    with open(sidecar, encoding="utf-8") as f:
        src = f.read()
    exec(compile(src, sidecar, "exec"), ns)
    inst = ns.get("install")
    if callable(inst):
        inst(interp)
    return sidecar


@subr("PYCODE")
def s_pycode(interp, args):
    """<PYCODE expr-string> -- EVAL a Python expression that yields a callable
    ``f(interp, args)`` and return it CHTYPEd to an RSUBR (ch19 analog)."""
    _guard(interp)
    if not args or not isinstance(args[0], T.String):
        raise MDLError("PYCODE needs a STRING of Python source", *args)
    src = args[0].value
    try:
        fn = eval(src, _ns(interp))
    except Exception as e:
        raise MDLError(f"PYCODE compile error: {e}", args[0])
    if not callable(fn):
        raise MDLError("PYCODE expression must yield a callable", args[0])
    name = args[1].name if len(args) > 1 and isinstance(args[1], T.Atom) else "PYCODE"
    return _as_rsubr(fn, name, interp)


@subr("PYDEFINE")
def s_pydefine(interp, args):
    """<PYDEFINE name (params) body-string> -- like DEFINE, but BODY is Python.
    The body runs with ``args`` (evaluated MDL objects), ``interp``, ``T`` and
    ``MDLError`` in scope, and returns an MDL object.  SETGs *name* to the RSUBR
    and returns *name* (DEFINE semantics)."""
    _guard(interp)
    if len(args) < 3 or not isinstance(args[0], T.Atom) or not isinstance(args[-1], T.String):
        raise MDLError('PYDEFINE needs: name (params) "python body"', *args)
    name = args[0]
    body = args[-1].value
    # compile the body into a function f(interp, args)
    src = "def _f(interp, args):\n"
    for line in body.splitlines() or [""]:
        src += "    " + line + "\n"
    ns = _ns(interp)
    try:
        exec(src, ns)
    except Exception as e:
        raise MDLError(f"PYDEFINE compile error: {e}", args[-1])
    rsubr = _as_rsubr(ns["_f"], name.name, interp)
    interp.setg(name.name, rsubr, name.oblist)
    return name


@subr("PYCOMPILE")
def s_pycompile(interp, args):
    """<PYCOMPILE atom-or-function> -- compile to PYTHON (pymdl/pycomp.py).

    A SEPARATE entry point from `<USE "COMPILE">`, and the one that is always
    native: PYCOMPILE never drives the era compiler, so a caller who wants
    Python can say so in one word without touching any switch.

    COMPILE chooses.  It began as the ERA path only -- real PDP-10 code for
    the in-process emulator, which is what the era-compiler bars measure --
    and was made native BY DEFAULT when the package had to stand alone, since
    the era path needs material a package does not ship.  Which one runs is
    now a switch rather than a fact: an OPTIONAL argument to COMPILE and
    FILE-COMPILE, else the `COMPILER` GVAL (ERA or NATIVE), else ERA when
    PYMDL_ERA_COMPILER points at a checkout's tools/ and NATIVE otherwise.
    That is GROUP-DUMP's own idiom -- `(PRINTER ,PPRINT)`, an optional
    defaulted from a GVAL.

    An ATOM compiles its GVAL and replaces it in place, answering the ATOM --
    DEFINE's shape, and what makes the compiled definition reachable by the
    late-bound recursive call inside itself.  A FUNCTION answers the RSUBR and
    binds nothing.

    A form outside the compiled subset answers `#FALSE (reason)` and changes
    nothing, so the FUNCTION stays interpreted.  That is ch5.1.1's behaviour --
    "failures stay unchanged in the output" -- and it is why a partial compiler
    is usable rather than dangerous.
    """
    _guard(interp)
    from .. import pycomp

    if not args:
        raise MDLError("PYCOMPILE needs an ATOM or a FUNCTION")
    target = args[0]
    name, fn = None, target
    if isinstance(target, T.Atom):
        name = target.name
        fn = interp.gval(name)
    try:
        rs = pycomp.compile_function(interp, fn, name or "PYCOMPILE")
    except pycomp.Unsupported as e:
        pycomp.record(interp, name or "<FUNCTION>", False, e)
        return T.False_([T.String(str(e))])
    pycomp.record(interp, name or "<FUNCTION>", True)
    if name is None:
        return rs
    interp.setg(name, rs)
    return target


@subr("PYCOMPILE-RECORD")
def s_pycompile_record(interp, args):
    """<PYCOMPILE-RECORD [flush?]> -- what the native compiler has done here.

    The env manual's FILE-COMPILE "maintains a RECORD file which contains all
    of the messages, warnings and error messages produced by the compiler"
    (5.1.1), because a compiler that leaves what it cannot do "unchanged in the
    output" is only usable if it SAYS SO.  pymdl had the leaving-unchanged and
    not the saying: every refusal answered `#FALSE (reason)` and the reason was
    discarded, so how much of a corpus compiles was a claim and not a number.

    Answers a LIST, oldest first, of two-element VECTORs:

        [FOO T]                  compiled
        [BAR "a QUOTEd parameter"]   refused, with the reason

    so <LENGTH> of the whole and of the refusals is the coverage.  With a
    non-FALSE argument the RECORD is emptied after being answered, which is how
    a caller measures one load rather than the session so far.
    """
    _guard(interp)
    from .. import pycomp

    entries = pycomp.record_of(interp)
    if args and not T.is_false(args[0]):
        interp.__dict__["_pycomp_record"] = []
    out = []
    for name, ok, reason in entries:
        why = T.Atom("T") if ok else T.String(reason or "refused")
        out.append(T.Vector([T.Atom(str(name)), why]))
    return T.List(out)


@subr("PYCOMPILE-SOURCE")
def s_pycompile_source(interp, args):
    """<PYCOMPILE-SOURCE atom-or-function> -- the Python a compile WOULD emit,
    as a STRING, or `#FALSE (reason)`.

    The era compiler produced an assembler listing; this is the same courtesy,
    and the way a mis-compile gets diagnosed.  Nothing is compiled or bound.

    An ALREADY-COMPILED RSUBR answers the source it was compiled from, which is
    when a listing is most wanted -- after the fact, looking at what ran.
    """
    _guard(interp)
    from .. import pycomp

    if not args:
        raise MDLError("PYCOMPILE-SOURCE needs an ATOM or a FUNCTION")
    target = args[0]
    name, fn = None, target
    if isinstance(target, T.Atom):
        name = target.name
        fn = interp.gval(name)
    kept = getattr(fn, "_pycomp_source", None)
    if kept is not None:
        return T.String(kept)
    try:
        src = pycomp.python_source(interp, fn, name or "PYCOMPILE").src
    except pycomp.Unsupported as e:
        return T.False_([T.String(str(e))])
    return T.String(src)
