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
from .subrs.arith import _HALF, wrap_fix as _wrap
from .subrs.pred import TRUE as _TRUE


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


def _decl_args(interp, decls, names, args, ):
    """Check each parameter against its #DECL Pattern, as `decl.check_args`
    does -- but at VALUES level, because a compiled function's parameters are
    Python locals and never bound for `interp.lval` to find.

    The Pattern matcher, the parse and the error shape are all the
    interpreter's (`decl.matches`, `parse_decl`, `type_mismatch`), so a
    violation gets the same TYPE-MISMATCH banner it would interpreted, blaming
    EVAL.  Gated on interp.enforce_decl exactly as the interpreter is: 14.7.1's
    "when DECL checking is on"."""
    if not decls or not getattr(interp, "enforce_decl", False):
        return
    from .decl import matches, type_mismatch
    for nm, val in zip(names, args):
        pat = decls.get(nm)
        if pat is not None and not matches(interp, val, pat):
            raise type_mismatch(T.Atom(nm), pat, val, "EVAL")


def _decl_value(interp, decls, val):
    """14.7.1: the value a FUNCTION returns is checked against its (VALUE)
    DECL.  `decl.check_value` already gates on nothing, so the gate is here."""
    if not decls or not getattr(interp, "enforce_decl", False):
        return val
    from .decl import check_value
    return check_value(interp, decls, val, "FUNCTION")


def _index(interp, idx, args, form):
    """An index application, through the interpreter's own `_apply_index`.

    `form` is passed only for the EVAL-versus-APPLY distinction in the banner:
    the compiled code IS evaluating a form, so it blames EVAL, matching what
    the interpreter says for the same source."""
    from .eval import _apply_index
    return _apply_index(interp, idx, args, call_form=form)


def _mklist(parts):
    """A LIST literal's parts, through the interpreter's own
    `eval.list_from_parts` -- 7.6's trailing-SEGMENT sharing included."""
    from .eval import list_from_parts
    return list_from_parts(parts)


def _splice(parts):
    from .eval import splice_parts
    return splice_parts(parts)


def _mkuv(vals):
    """A UVECTOR literal's elements, through the engine's own uniformity check
    so compiled and interpreted cannot disagree about it."""
    from .eval import uvector_from_values
    return uvector_from_values(vals)


class _Return(Exception):
    """A compiled <RETURN>.  Tagged with the activation it belongs to, and a
    class of our own so a transfer aimed at an INTERPRETED enclosing PROG
    passes straight through us."""
    def __init__(self, value, tag):
        self.value, self.tag = value, tag


class _Again(Exception):
    def __init__(self, tag):
        self.tag = tag


# --- inlined two-argument FIX arithmetic ------------------------------------
#
# The profile says the cost is DISPATCH, not the arithmetic: for <LOOP 20000>,
# apply_evaluated is ~0.66s cumulative against ~0.23s for s_add itself.  So the
# win is skipping gval + apply_evaluated + the argcheck wrapper + the frame for
# operations cheap enough to do here.
#
# The fast path is deliberately TOTAL and error-free: it returns only when the
# answer is certain, and DELEGATES otherwise -- wrong types, wrong arity, a
# FLOAT operand, a retyped WORD, or a result outside the 36-bit range all go to
# the real SUBR, which raises with its own frame and honours interp._overflow.
# That is what keeps it from becoming a second, subtly different arithmetic.

def _fix2(a, b):
    """Both operands as plain 36-bit FIX values, or None.

    Exactly `arith._num`'s rule: only TYPE FIX is a number -- a WORD or BITS is
    a retyped T.Fix and is NOT one (ch18.1) -- and the stored value is read
    through `wrap_fix`, because a FIX made by CHTYPE can carry the reader's
    unsigned octal (#OPCODE *550000000000* is negative on the PDP-10)."""
    if (isinstance(a, T.Fix) and a.type_name == "FIX"
            and isinstance(b, T.Fix) and b.type_name == "FIX"):
        return _wrap(a.value), _wrap(b.value)
    return None


def _arith2(interp, name, a, b, f):
    p = _fix2(a, b)
    if p is not None:
        v = f(p[0], p[1])
        if -_HALF <= v < _HALF:            # in range: no error path to lose
            return T.Fix(v)
    return _call(interp, _gv(interp, name), [a, b])


def _add2(interp, a, b):
    return _arith2(interp, "+", a, b, lambda x, y: x + y)


def _sub2(interp, a, b):
    return _arith2(interp, "-", a, b, lambda x, y: x - y)


def _mul2(interp, a, b):
    return _arith2(interp, "*", a, b, lambda x, y: x * y)


# --- inlined two-argument comparisons ---------------------------------------
#
# THREE different guards, because the SUBRs genuinely differ and assuming they
# were symmetric would have produced a quiet bug in either direction:
#
#   arithmetic (arith._num)  only TYPE FIX counts, and the value is read
#                            through wrap_fix
#   L?/G?/L=?/G=? (pred._nv) ANY T.Fix or T.Float, whatever its type_name, and
#                            the RAW .value -- so a retyped WORD is not a
#                            number to + but IS comparable to L?
#   ==?/N==? (pred.eq_exact) both scalar, type() and type_name must MATCH, raw
#                            values -- so a WORD is never ==? to a FIX of the
#                            same value (the code cites CUP's ADDIT for why)

def _ordered2(interp, name, a, b, f):
    """L? G? L=? G=? -- pred._nv's rule: any Fix or Float, raw value."""
    if isinstance(a, (T.Fix, T.Float)) and isinstance(b, (T.Fix, T.Float)):
        return _TRUE if f(a.value, b.value) else T.False_()
    return _call(interp, _gv(interp, name), [a, b])


def _lt2(interp, a, b):
    return _ordered2(interp, "L?", a, b, lambda x, y: x < y)


def _gt2(interp, a, b):
    return _ordered2(interp, "G?", a, b, lambda x, y: x > y)


def _le2(interp, a, b):
    return _ordered2(interp, "L=?", a, b, lambda x, y: x <= y)


def _ge2(interp, a, b):
    return _ordered2(interp, "G=?", a, b, lambda x, y: x >= y)


def _same2(interp, name, a, b, want):
    """==? / N==? for two FIXes -- eq_exact's scalar rule, type_name included.

    Only T.Fix is fast-pathed: FLOAT equality, CHARACTERs, ATOMs and structures
    all go to the SUBR, where the rest of eq_exact's cases live."""
    if (type(a) is T.Fix and type(b) is T.Fix
            and a.type_name == b.type_name):
        return _TRUE if ((a.value == b.value) is want) else T.False_()
    return _call(interp, _gv(interp, name), [a, b])


def _eqeq2(interp, a, b):
    return _same2(interp, "==?", a, b, True)


def _neqeq2(interp, a, b):
    return _same2(interp, "N==?", a, b, False)


_INLINE2 = {"+": "_add2", "-": "_sub2", "*": "_mul2",
            "L?": "_lt2", "G?": "_gt2", "L=?": "_le2", "G=?": "_ge2",
            "==?": "_eqeq2", "N==?": "_neqeq2"}


def _ret(value, tag):
    """RETURN as an EXPRESSION.  `raise` is a statement, and <RETURN> can
    appear in argument position (`<+ 1 <RETURN 2>>` is legal), so the
    generator emits a call that raises."""
    raise _Return(value, tag)


def _again(tag):
    raise _Again(tag)


class _Gen:
    """Generates the body of one Python function."""

    def __init__(self, params, interp=None):
        self.interp = interp
        # a STACK of scopes: MDL pname -> Python local.  PROG bindings shadow,
        # and popping the scope is what makes a local stop being visible after
        # the PROG -- MDL unbinds it there, so reading .X afterwards must not
        # silently find the Python variable that still exists.
        self.scopes = [{p: "L_%s" % _pyname(p) for p in params}]
        self.consts = []                  # MDL objects the code references
        self.lines = []
        self.tmp = 0
        self.tags = []                    # enclosing PROG/REPEAT activations

    def lookup(self, name):
        for sc in reversed(self.scopes):
            if name in sc:
                return sc[name]
        return None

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
        if getattr(obj, "type_name", None) == "SEGMENT":
            # a SEGMENT only means something in a SPLICING context (a literal's
            # elements, or an argument list); on its own it is not a value
            raise Unsupported("SEGMENT outside a splicing context")
        if isinstance(obj, (T.List, T.Vector, T.Uvector)):
            return self.structure(obj, indent)
        return self.k(obj)                # self-evaluating: FIX, STRING, ...

    def andor(self, rest, indent, is_and):
        """AND / OR.  They are FSUBRs and they SHORT CIRCUIT, so they cannot go
        through the generic call path twice over: that path would evaluate every
        argument (wrong) and then hand an FSUBR already-evaluated values (which
        the engine refuses outright, APPLY-OR-STACKFORM-OF-FSUBR).

        <AND> is T and <OR> is #FALSE (); otherwise the value is the last
        argument evaluated -- the first FALSE for AND, the first true for OR."""
        out = self.name()
        if not rest:
            self.emit(indent, "%s = %s" % (out, "TRUE" if is_and else "FALSE"))
            return out
        self.emit(indent, "%s = %s" % (out, "FALSE"))
        depth = 0
        for i, a in enumerate(rest):
            self.emit(indent + depth, "%s = %s" % (out, self.expr(a, indent + depth)))
            if i < len(rest) - 1:
                # AND keeps going while true; OR keeps going while false
                self.emit(indent + depth,
                          "if %s_true(%s):" % ("" if is_and else "not ", out))
                depth += 1
        return out

    def structure(self, obj, indent):
        """A LIST, VECTOR or UVECTOR written directly: its elements are
        EVALuated and a new structure of the same kind is built (7.5).

        Two refusals, both because the behaviour is not the literal's own:

        - a trailing SEGMENT SHARES the tail rather than copying it -- 7.6, "(!.L)
          is .L, uncopied", which CODGEN's ADD:STACK depends on.  Splicing is
          not compiled at all, so this cannot get it subtly wrong.
        - a RETYPED structure (`#GRITCH (A 1)`) is evaluated element-wise only
          if its TYPE has an EVALTYPE saying so, and otherwise evaluates to
          ITSELF (7.5).  That depends on runtime state, so only the three base
          types are compiled.
        """
        base = {T.List: "LIST", T.Vector: "VECTOR", T.Uvector: "UVECTOR"}[type(obj)]
        if obj.type_name != base:
            raise Unsupported("retyped %s literal (#%s)" % (base, obj.type_name))
        parts = []
        for i in obj.items:
            if type(i) is T.ReadEval and getattr(i, "discard", False):
                # %%form evaluates for effect and splices nothing; the ordering
                # against the other elements is its whole point, so not guessed
                raise Unsupported("%%%%form in a %s literal" % base)
            if getattr(i, "type_name", None) == "SEGMENT":
                parts.append("(True, %s)" % self.segment(i, indent))
            else:
                parts.append("(False, %s)" % self.expr(i, indent))
        joined = "[%s]" % ", ".join(parts)
        if base == "LIST":
            # eval.list_from_parts, so 7.6's trailing-SEGMENT SHARING is the
            # interpreter's own and cannot drift
            return "_mklist(%s)" % joined
        if base == "UVECTOR":
            return "_mkuv(_splice(%s))" % joined
        return "T.Vector(_splice(%s))" % joined

    def segment(self, seg, indent):
        """A SEGMENT's VALUE (the thing spliced).

        The reader gives a segment the FORM's items -- `!.L` arrives as items
        ['LVAL', 'L'] and `!<REST .L>` as ['REST', '.L'] -- which is exactly
        what `_segment_value` applies, so compiling it is compiling that form."""
        items = list(seg.items)
        if not items:
            raise Unsupported("empty SEGMENT")
        if len(items) == 1:
            return self.expr(items[0], indent)
        return self.form(T.Form(items), indent)

    def form(self, form, indent):
        items = list(form.items)
        if not items:
            raise Unsupported("empty FORM")
        head = items[0]
        if type(head) is T.Fix and head.type_name == "FIX":
            # <2 .L> is NTH and <2 .L .V> is PUT -- an INDEX APPLICATION.  Round
            # 46 measured this operation's error banners exactly (one argument
            # lets NTH blame itself; two is eval.mcr111's PUT hack, where the
            # 55 catches a bad structure in the dispatcher before PUT runs; and
            # OUT-OF-BOUNDS blames NTH or PUT, never the dispatcher), so the
            # generated code CALLS eval._apply_index rather than repeating any
            # of it.
            if not items[1:]:
                raise Unsupported("index applied to nothing")
            argexpr, _n = self.arglist(items[1:], indent)
            return "_index(interp, %d, %s, %s)" % (
                head.value, argexpr, self.k(form))
        if not isinstance(head, T.Atom):
            raise Unsupported("head is a %s, not an ATOM"
                              % getattr(head, "type_name", type(head).__name__))
        op, rest = head.name, items[1:]
        if op == "LVAL":
            return self.lval(rest)
        if op == "GVAL":
            return self.gval(rest)
        if op == "COND":
            return self.cond(rest, indent)
        if op in ("PROG", "REPEAT"):
            return self.prog(rest, indent, loop=(op == "REPEAT"))
        if op == "SET":
            return self.set_(rest, indent)
        if op == "RETURN":
            return self.return_(rest, indent)
        if op == "AGAIN":
            return self.again(rest)
        if op == "FUNCTION":
            # an FSUBR, but a PURE one: control.f_function is
            # `_make_function(forms)` -- built from the unevaluated forms with
            # no interpreter state -- so the FUNCTION is a compile-time
            # CONSTANT, exactly the object the interpreter would build.
            #
            # MDL FUNCTIONs are not closures, so nothing is captured; a `.X` in
            # the body resolves dynamically when it is applied, which is the
            # unspecial-locals divergence already documented and not a new one.
            from .subrs.control import _make_function
            return self.k(_make_function(list(rest)))
        if op == "QUOTE":
            # also an FSUBR and also pure: <QUOTE x> IS x, unevaluated
            if len(rest) != 1:
                raise Unsupported("QUOTE of %d objects" % len(rest))
            return self.k(rest[0])
        if op in ("AND", "OR"):
            return self.andor(rest, indent, is_and=(op == "AND"))
        if op in ("BIND", "GO", "TAG", "ACTIVATE"):
            # BIND does not bind LPROG, GO needs body labels, TAG/ACTIVATE are
            # activation plumbing -- each is a real construct, none is guessed
            raise Unsupported(op)
        return self.call(op, rest, indent)

    def lval(self, rest):
        if len(rest) != 1 or not isinstance(rest[0], T.Atom):
            raise Unsupported("LVAL of a non-ATOM")
        nm = rest[0].name
        py = self.lookup(nm)
        if py is None:
            # a local this function did not bind: the interpreter's binding
            # stacks own it, so it is not a Python local
            raise Unsupported("LVAL of a local this function does not bind: %s" % nm)
        return py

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

    def _bindings(self, bindspec, scope, indent):
        """A PROG/REPEAT binding list, in order -- each name is visible to the
        initialisers that follow it."""
        for b in bindspec.items:
            if isinstance(b, T.Atom):
                nm, init = b.name, "FALSE"          # bare ATOM: bound to #FALSE ()
            elif isinstance(b, T._Seq) and b.items and isinstance(b.items[0], T.Atom):
                nm = b.items[0].name
                if len(b.items) > 2:
                    raise Unsupported("binding with more than an initialiser")
                init = (self.expr(b.items[1], indent) if len(b.items) > 1
                        else "FALSE")
            else:
                raise Unsupported("binding %r" % (b,))
            py = "L_%s__%d" % (_pyname(nm), len(self.scopes))
            self.emit(indent, "%s = %s" % (py, init))
            scope[nm] = py                          # visible to LATER initialisers

    def prog(self, rest, indent, loop):
        """PROG / REPEAT.

        Bindings become Python locals -- the era compiler's ch5 scoping change.
        The activation is a fresh `object()` used as an identity tag; RETURN and
        AGAIN raise transfers carrying it, so they work from ANY position
        including inside a call argument.

        What this does NOT do, deliberately: bind LPROG on the interpreter's
        stack.  A bare <RETURN> inside an INTERPRETED callee therefore does not
        find this activation.  That is era-correct rather than a shortcut --
        compiled code pushes one opaque frame and does not publish a PROG
        activation for the interpreter to find.
        """
        if not rest:
            raise Unsupported("%s with no binding list" % ("REPEAT" if loop else "PROG"))
        bindspec, body = rest[0], list(rest[1:])
        if not isinstance(bindspec, (T.List, T.Form)):
            raise Unsupported("binding list")
        if not body:
            raise Unsupported("empty body")
        tag, out = self.name(), self.name()
        self.emit(indent, "%s = object()          # this activation" % tag)
        # push the scope BEFORE the initialisers run: a PROG binding list is
        # sequential, so <PROG ((A 2) (B <* .A 3>)) ...> must see .A in B's
        # initialiser, exactly as the interpreter does
        scope = {}
        self.scopes.append(scope)
        try:
            self._bindings(bindspec, scope, indent)
        except Exception:
            self.scopes.pop()             # every refusal path unwinds the scope
            raise
        self.emit(indent, "%s = FALSE" % out)
        self.emit(indent, "try:")
        self.emit(indent + 1, "while True:")
        self.emit(indent + 2, "try:")
        self.tags.append(tag)
        try:
            for b in body[:-1]:
                self.emit(indent + 3, "_ = %s" % self.expr(b, indent + 3))
            last = self.expr(body[-1], indent + 3)
            if loop:
                self.emit(indent + 3, "_ = %s" % last)      # REPEAT: loop again
            else:
                self.emit(indent + 3, "%s = %s" % (out, last))
                self.emit(indent + 3, "break")
        finally:
            self.scopes.pop()
            self.tags.pop()
        self.emit(indent + 2, "except _Again as _a:")
        self.emit(indent + 3, "if _a.tag is not %s:" % tag)
        self.emit(indent + 4, "raise")
        self.emit(indent + 3, "continue")
        self.emit(indent, "except _Return as _r:")
        self.emit(indent + 1, "if _r.tag is not %s:" % tag)
        self.emit(indent + 2, "raise")
        self.emit(indent + 1, "%s = _r.value" % out)
        return out

    def set_(self, rest, indent):
        """<SET name value> -- an assignment when this function binds the name.

        Its VALUE is the value set (ch10), so the generated code keeps it."""
        if len(rest) != 2 or not isinstance(rest[0], T.Atom):
            raise Unsupported("SET of a non-ATOM")
        py = self.lookup(rest[0].name)
        if py is None:
            raise Unsupported("SET of a local this function does not bind: %s"
                              % rest[0].name)
        v = self.expr(rest[1], indent)
        self.emit(indent, "%s = %s" % (py, v))
        return py

    def return_(self, rest, indent):
        if not self.tags:
            # a FUNCTION body is itself an activation on the era; compiling
            # that case needs the function-level frame, not this PROG's
            raise Unsupported("RETURN outside a compiled PROG/REPEAT")
        if len(rest) > 1:
            raise Unsupported("RETURN with an explicit activation")
        v = self.expr(rest[0], indent) if rest else "FALSE"
        return "_ret(%s, %s)" % (v, self.tags[-1])

    def again(self, rest):
        if not self.tags:
            raise Unsupported("AGAIN outside a compiled PROG/REPEAT")
        if rest:
            raise Unsupported("AGAIN with an explicit activation")
        return "_again(%s)" % self.tags[-1]

    def arglist(self, rest, indent):
        """(python expression for the argument list, exact count or None).

        A SEGMENT among the arguments splices, so the count is only known at
        run time -- `<LIST !.L>` applies LIST to the ELEMENTS of .L.  Same rule
        as a literal's elements, and the same shared helper."""
        if any(getattr(a, "type_name", None) == "SEGMENT" for a in rest):
            parts = []
            for a in rest:
                if getattr(a, "type_name", None) == "SEGMENT":
                    parts.append("(True, %s)" % self.segment(a, indent))
                else:
                    parts.append("(False, %s)" % self.expr(a, indent))
            return "_splice([%s])" % ", ".join(parts), None
        return "[%s]" % ", ".join(self.expr(a, indent) for a in rest), len(rest)

    def call(self, op, rest, indent):
        # An FSUBR takes its arguments UNEVALUATED, so the generic call path is
        # wrong for it twice over -- it would evaluate them, and then hand an
        # FSUBR evaluated values, which the engine refuses outright
        # (APPLY-OR-STACKFORM-OF-FSUBR).  The ones worth compiling are special
        # forms above; the rest are refused HERE, at compile time, rather than
        # left to fail at run time.
        #
        # This is decided from the GVAL as it stands now, which is what a
        # compiler can know.  A name that becomes an FSUBR later would still be
        # called the compiled way -- the same exposure the era compiler has, and
        # the same one open-coded arithmetic has for a redefined +.
        cur = self.interp.gvals.get((op, None)) if self.interp else None
        if getattr(cur, "type_name", None) == "FSUBR":
            raise Unsupported("call to the FSUBR %s" % op)
        argexpr, count = self.arglist(rest, indent)
        if count is None:                    # a spliced argument list
            return "_call(interp, _gv(interp, %r), %s)" % (op, argexpr)
        args = [self.expr(a, indent) for a in rest]
        if len(args) == 2 and op in _INLINE2:
            # OPEN CODED, and therefore NOT late bound for the case it answers
            # itself: with two FIXes in range, a redefined + is not seen (999
            # interpreted, 3 compiled -- measured, not assumed).  That is what
            # the era compiler does too, emitting an ADD instruction rather
            # than a call, so it is era-correct; it is also a real
            # compiled-vs-interpreted difference and is tested as one.
            return "%s(interp, %s, %s)" % (_INLINE2[op], args[0], args[1])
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
    # a #DECL is a DECLARATION, not a body form to evaluate -- but it is
    # ENFORCED, because pymdl's DECL-CHECK is on by default and the interpreter
    # raises TYPE-MISMATCH for a violating argument.  Ignoring it would be the
    # era's CAREFUL-off behaviour, which is a SETTING and not the default.
    decls = {}
    body = []
    for b in fn.body:
        if getattr(b, "type_name", None) == "DECL":
            from .decl import parse_decl
            decls.update(parse_decl(b))
        else:
            body.append(b)
    if not body:
        raise Unsupported("empty body")
    g = _Gen(params, interp)
    g.emit(1, "if len(args) != %d:" % len(params))
    g.emit(2, "raise _arity(%r, len(args), %d)" % (name, len(params)))
    for i, p in enumerate(params):
        g.emit(1, "L_%s = args[%d]" % (_pyname(p), i))
    if decls:
        g.emit(1, "_decl_args(interp, DECLS, %r, args)" % (params,))
    for b in body[:-1]:
        v = g.expr(b, 1)
        g.emit(1, v if v.startswith("_t") else "_ = %s" % v)
    last = g.expr(body[-1], 1)
    if decls:
        g.emit(1, "return _decl_value(interp, DECLS, %s)" % last)
    else:
        g.emit(1, "return %s" % last)
    src = "def _compiled(interp, args):\n" + "\n".join(g.lines) + "\n"
    return src, g.consts, params, decls


def _arity(name, got, want):
    return MDLError("TOO-FEW-ARGUMENTS-SUPPLIED" if got < want
                    else "TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom(name))


def compile_function(interp, fn, name="PYCOMP"):
    """FUNCTION -> an RSUBR whose code slot is generated Python.

    Raises `Unsupported` for anything outside the subset, so a caller can leave
    the FUNCTION interpreted -- ch5.1.1's "failures stay unchanged in the
    output"."""
    src, consts, _params_, decls = python_source(interp, fn, name)
    ns = {"T": T, "K": consts, "_call": _call, "_gv": _gv, "_true": _true,
          "_arity": _arity, "FALSE": T.False_(), "MDLError": MDLError,
          "_ret": _ret, "_again": _again, "_Return": _Return, "_Again": _Again,
          "_add2": _add2, "_sub2": _sub2, "_mul2": _mul2,
          "_lt2": _lt2, "_gt2": _gt2, "_le2": _le2, "_ge2": _ge2,
          "_eqeq2": _eqeq2, "_neqeq2": _neqeq2, "_mkuv": _mkuv,
          "_index": _index, "_mklist": _mklist, "_splice": _splice,
          "_decl_args": _decl_args, "_decl_value": _decl_value,
          "DECLS": decls, "TRUE": _TRUE}
    try:
        exec(compile(src, "<pycomp:%s>" % name, "exec"), ns)   # noqa: S102
    except SyntaxError as e:                     # a generator bug, not a user's
        raise Unsupported("generated source did not compile: %s" % e)
    code = T.Subr(name, ns["_compiled"])
    rs = T.Vector([code, T.Atom(name), T.False_()]).chtype("RSUBR")
    rs._pycomp_source = src                      # inspectable, like a listing
    return rs
