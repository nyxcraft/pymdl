"""A NATIVE compiler: MDL FUNCTION -> Python source (docs/mdl-environment/native.md).

The era toolchain compiled FUNCTIONs to PDP-10 assembler and assembled them
into RSUBRs.  pymdl already runs that authentic path -- the era compiler in a
companion session, emitting real machine code for the in-process emulator --
but that is *compatibility*: compiled code there is slower than interpreting,
because every instruction is emulated.  This is the other target: Python is
this machine's code, so compiling means emitting Python.

The BACK end already existed (`subrs/embed.py`): an RSUBR is a VECTOR
[code name decl] whose code slot holds an applicable, and `eval.apply`
dispatches through it -- "ch19: via code slot".  So this module is only a front
end, and what it produces is the same shape `<PYCODE>` produces.

**Deliberately partial, and that is safe.**  `compile_function` raises
`Unsupported` for anything outside the subset it handles, and the caller then
leaves the FUNCTION interpreted -- which is era behaviour: ch5.1.1's compiler
left failures unchanged in the output and noted them in the RECORD file.  So a
narrow subset is a working compiler, not a broken one.

What increment 1 handles, chosen so a differential harness has something real
to compare: constants, an argument read (`.X`), a global read (`,X`), COND,
and calls -- which is enough for the recursive arithmetic the era compiler's
own test corpus uses.

Two semantics worth stating, because they are choices and not accidents:

- **Calls stay LATE BOUND through GVAL**, the era's unlinked mode: the callee
  is looked up when the call runs, so redefining it takes effect, exactly as
  in interpreted code.  (`RSUBR-LINK` is where a linked mode would cache it.)
- **Arguments become Python locals.**  This is the era compiler's documented
  scoping change (ch5): an UNSPECIAL local is invisible to callees.  A
  FUNCTION whose callee reads its caller's `.X` therefore behaves differently
  compiled -- on the era too.  Nothing here pretends otherwise; the harness
  compares functions that do not depend on it.
"""
from __future__ import annotations

from . import types as T
from .env import MDLError


class Unsupported(Exception):
    """This form is outside the compiled subset; leave the FUNCTION interpreted."""


# --- the runtime the generated code calls -----------------------------------

def _gv(interp, name):
    """A late-bound callee: looked up when the call runs (the era's unlinked
    mode), so redefining the callee takes effect as it does interpreted."""
    return interp.gval(name)


def _call(interp, fn, args):
    from . import eval as _ev
    return _ev.apply_evaluated(interp, fn, args)


def _true(v):
    return not T.is_false(v)


class _Gen:
    """Generates the body of one Python function."""

    def __init__(self, params):
        self.params = list(params)
        self.consts = []                  # MDL objects the code references
        self.lines = []
        self.tmp = 0

    # -- helpers
    def k(self, obj):
        """Reference a constant by index rather than re-constructing it: an MDL
        object is not a Python literal, and sharing matches what a code vector's
        reference area does."""
        self.consts.append(obj)
        return "K[%d]" % (len(self.consts) - 1)

    def name(self):
        self.tmp += 1
        return "_t%d" % self.tmp

    def emit(self, indent, text):
        self.lines.append("    " * indent + text)

    # -- expressions
    def expr(self, obj, indent):
        """Python source for one MDL object in value position."""
        if isinstance(obj, T.Atom):
            # an ATOM is SELF-EVALUATING in MDL -- that is why <COND (T ...)>
            # is idiomatic and why .X / ,X have to be written explicitly
            return self.k(obj)
        if isinstance(obj, T.Form):
            return self.form(obj, indent)
        if isinstance(obj, T.Segment):
            raise Unsupported("SEGMENT")
        if isinstance(obj, (T.List, T.Vector, T.Uvector)):
            # a structure literal would have to be BUILT, and its elements
            # EVALed; out of the increment-1 subset
            raise Unsupported("structure literal")
        return self.k(obj)                # self-evaluating: FIX, STRING, ...

    def form(self, form, indent):
        items = list(form.items)
        if not items:
            raise Unsupported("empty FORM")
        head = items[0]
        if not isinstance(head, T.Atom):
            raise Unsupported("computed head")
        op, rest = head.name, items[1:]
        if op == "LVAL":
            return self.lval(rest)
        if op == "GVAL":
            return self.gval(rest)
        if op == "COND":
            return self.cond(rest, indent)
        return self.call(op, rest, indent)

    def lval(self, rest):
        if len(rest) != 1 or not isinstance(rest[0], T.Atom):
            raise Unsupported("LVAL of a non-ATOM")
        nm = rest[0].name
        if nm not in self.params:
            # a local this function did not bind: the interpreter's binding
            # stacks own it, so it is not a Python local
            raise Unsupported("LVAL of a non-argument: %s" % nm)
        return "L_" + _pyname(nm)

    def gval(self, rest):
        if len(rest) != 1 or not isinstance(rest[0], T.Atom):
            raise Unsupported("GVAL of a non-ATOM")
        return "interp.gval(%r)" % rest[0].name

    def cond(self, clauses, indent):
        """COND as NESTED if/else, not an if/elif chain.

        A clause's test can itself need statements (a nested COND, a temp), and
        those statements have to land where the test is actually evaluated.  An
        if/elif chain cannot express that -- the second test's statements would
        have to sit between the first block and its `elif`, which is not Python.
        Nesting also preserves the semantics that matters: a COND evaluates
        tests only until one wins.
        """
        if not clauses:
            raise Unsupported("COND with no clauses")
        out = self.name()
        self.emit(indent, "%s = FALSE" % out)      # no clause wins -> #FALSE ()
        self._cond_clauses(list(clauses), out, indent)
        return out

    def _cond_clauses(self, clauses, out, indent):
        if not clauses:
            return
        cl, rest = clauses[0], clauses[1:]
        if not isinstance(cl, (T.List, T.Form)) or not cl.items:
            raise Unsupported("COND clause")
        test, body = cl.items[0], list(cl.items[1:])
        c = self.name()
        self.emit(indent, "%s = %s" % (c, self.expr(test, indent)))
        self.emit(indent, "if _true(%s):" % c)
        if not body:
            self.emit(indent + 1, "%s = %s" % (out, c))     # the test's own value
        else:
            for b in body[:-1]:
                self.emit(indent + 1, "_ = %s" % self.expr(b, indent + 1))
            self.emit(indent + 1, "%s = %s" % (out, self.expr(body[-1], indent + 1)))
        if rest:
            self.emit(indent, "else:")
            self._cond_clauses(rest, out, indent + 1)

    def call(self, op, rest, indent):
        args = [self.expr(a, indent) for a in rest]
        return "_call(interp, _gv(interp, %r), [%s])" % (op, ", ".join(args))


def _pyname(mdl_name):
    """An MDL ATOM pname as a Python identifier fragment."""
    return "".join(c if c.isalnum() else "_" for c in mdl_name)


def _params(arglist):
    """The required positional parameters, or Unsupported for anything fancier.

    OPTIONAL/AUX/TUPLE/ARGS/CALL and quoted or DECLed parameters all change how
    the arguments arrive; increment 1 takes only the flat required case."""
    out = []
    for a in getattr(arglist, "items", []):
        if not isinstance(a, T.Atom):
            raise Unsupported("parameter %r" % (a,))
        if a.name.startswith('"') or a.name in (
                "OPTIONAL", "OPT", "AUX", "EXTRA", "TUPLE", "ARGS", "CALL",
                "BIND", "NAME", "ACT"):
            raise Unsupported("argument-list marker %s" % a.name)
        out.append(a.name)
    return out


def python_source(interp, fn, name="PYCOMP"):
    """(source, constants, params) for FUNCTION *fn*, or raise Unsupported."""
    if not isinstance(fn, T.Function):
        raise Unsupported("not a FUNCTION")
    params = _params(fn.arglist)
    body = list(fn.body)
    if not body:
        raise Unsupported("empty body")
    g = _Gen(params)
    g.emit(1, "if len(args) != %d:" % len(params))
    g.emit(2, "raise _arity(%r, len(args), %d)" % (name, len(params)))
    for i, p in enumerate(params):
        g.emit(1, "L_%s = args[%d]" % (_pyname(p), i))
    for b in body[:-1]:
        v = g.expr(b, 1)
        g.emit(1, v if v.startswith("_t") else "_ = %s" % v)
    last = g.expr(body[-1], 1)
    g.emit(1, "return %s" % last)
    src = "def _compiled(interp, args):\n" + "\n".join(g.lines) + "\n"
    return src, g.consts, params


def _arity(name, got, want):
    return MDLError("TOO-FEW-ARGUMENTS-SUPPLIED" if got < want
                    else "TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom(name))


def compile_function(interp, fn, name="PYCOMP"):
    """FUNCTION -> an RSUBR whose code slot is generated Python.

    Raises `Unsupported` for anything outside the subset, so a caller can leave
    the FUNCTION interpreted -- ch5.1.1's "failures stay unchanged in the
    output"."""
    src, consts, _params_ = python_source(interp, fn, name)
    ns = {"T": T, "K": consts, "_call": _call, "_gv": _gv, "_true": _true,
          "_arity": _arity, "FALSE": T.False_(), "MDLError": MDLError}
    try:
        exec(compile(src, "<pycomp:%s>" % name, "exec"), ns)   # noqa: S102
    except SyntaxError as e:                     # a generator bug, not a user's
        raise Unsupported("generated source did not compile: %s" % e)
    code = T.Subr(name, ns["_compiled"])
    rs = T.Vector([code, T.Atom(name), T.False_()]).chtype("RSUBR")
    rs._pycomp_source = src                      # inspectable, like a listing
    return rs
