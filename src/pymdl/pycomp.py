"""A NATIVE compiler: MDL FUNCTION -> Python source.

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

MEASURED AGAINST THE ERA COMPILER, 2026-08-31, and it narrows the claim above.
A FUNCTION LITERAL that reads a local of the function it sits in is this
compiler's single largest refusal -- 54 of 140 over MDLLIB -- and the refusal
is a limitation HERE, not a semantic the era shared.  Asked the era compiler
(which pymdl hosts) about exactly that shape:

    <DEFINE FLIT ("AUX" (ANY <>))
            <MAPF <> <FUNCTION (X) <SET ANY .X>> (1 2 3)> .ANY>

    era compile   "DONE", TYPE=RSUBR
    interpreted   <FLIT> -> 3
    era-compiled  <FLIT> -> 3

So the era compiled it AND kept the answer -- presumably by compiling the
literal against the RSUBR's own frame rather than leaving it a constant the
interpreter applies later, which is what we did.  The note elsewhere that
Zork's INVENT "would be the UNSPECIAL-locals divergence turned into a wrong
answer" was true of THAT strategy and is not a fact about compiling the shape.

ACTED ON, same day.  A local that a FUNCTION literal, a QUOTEd form, a retyped
structure literal or a binding SUBR (<ASSIGNED? X> and friends) names is now
declared SPECIAL by the compiler (`_dyn_names`), which puts it on the control
stack where the interpreter resolves it -- the era's own remedy, the thing an
era programmer wrote `<SPECIAL X>` for, applied automatically because the
compiler can see which locals need it.  Over MDLLIB's 439 top-level DEFINEs:

    before   299 compiled (68.1%), 140 refused
    after    372 compiled (84.7%),  67 refused

and the two buckets that motivated it went 54 -> 6 and 17 -> 3.  (The 6 was
not the same refusal at all -- see _closed, which reported one of its two
reasons for both; the FUNCTION-literal bucket went to ZERO.)

Later rounds, to the CLOSING figure of 413 compiled (94.1%), added the
computed-atom SET, 9.7.1's `<LVAL atom env>` / `<SET atom value env>`, named
PROG/REPEAT and FUNCTION activations, `<UNWIND>`, computed heads, activation
PUBLICATION (a real interpreter ACTIVATION bound for interpreted literals and
callees to transfer through -- FEATURE?, MEND1), dynamic transfer targets,
and sequential SPECIAL binding (each pushed as its parameter binds, 9.2's
order, so a later initialiser reads an earlier SPECIAL through the
interpreter).  None was a semantic question: each was a form the interpreter
already had machinery for and pycomp had no case for.  Several announced
themselves only when the previous one landed, the FUNCTION having refused at
the earlier site.

THE 26 REMAINING REFUSALS ARE THE FLOOR, each defensible on its own line:

 11  "ARGS" argument-list markers, and
 11  QUOTEd parameters -- both need the argument FORMS at the callee, which
     the RSUBR calling convention does not carry.  The interpreter itself
     (era-measured, 9.2) calls evaluated application of these
     MEANINGLESS-PARAMETER-DECLARATION, and the ERA COMPILER'S OWN OUTPUT for
     a QUOTEd parameter is WRONG (era_refusals.py probe QUOTEDP: interpreted
     FORM, era-compiled FIX).  Refusal here is the faithful behaviour, not a
     limitation.
  3  `<READ chan '<RETURN>>` -- READ's eof form, whose bare RETURN reaches
     for LPROG through a SUBR call; interpreted PROGs bind LPROG and
     compiled ones deliberately do not (round 50), so compiling the caller
     would change where the eof lands.
  1  a TUPLE/ITUPLE initialiser (9.2's aux-list dummy).

Correctness held the whole way: the entire suite run with EVERY function
compiled (PYMDL_PYCOMPILE_ALL) stayed at ZERO differing answers, and each
round's cases were asserted against the INTERPRETED answer of the same
source, banners and printed output included.

The UNWIND round is the one that needed work OUTSIDE this file: the era
compiler's output for it could not RUN here until pdp10.py serviced
IUNWIN/POPUNW/UNWIN2, so the bucket looked like an emulator limit rather than
ours.  Measuring the era first is what told us which.  Correctness is not argued from
that count: the whole test suite run with EVERY function compiled
(PYMDL_PYCOMPILE_ALL, test_comprehensive_bars) stays at its bar of ZERO
differing answers, and the three era-compiler configurations stay 14/14.

OUTCHAN AND INCHAN ARE PROMOTED WHEREVER A FUNCTION BINDS THEM, and that is
not part of the scan above: the I/O SUBRs read them IMPLICITLY -- `<PRINC x>`
with no channel writes to `,OUTCHAN` -- so no form NAMES them and no scan of
the source can find them.  A FUNCTION that binds one is redirecting every
unqualified read or write in its dynamic extent, and left UNSPECIAL the
compiled body uses the AMBIENT channel instead.

libmud's WRITE-PACKAGE is the case that taught it, and the failure had no
error anywhere near the cause: it took OUTCHAN as a parameter, PRINCed the
package definition into it, ran to completion, wrote NOTHING to the library,
and a later <USE> answered PACKAGE NOT-FOUND.  It surfaced only when named
FUNCTION activations let WRITE-PACKAGE compile at all, and only under the
whole-suite compiled bar.

Worth recording how nearly it was misdiagnosed: disabling the promotion made
the failing tests pass, which read as "the promotion is buggy".  It was not.
Disabling it makes WRITE-PACKAGE REFUSE (a literal reads a promoted name), so
the function stayed interpreted and the tests passed for a reason that had
nothing to do with the fault.  A bisect that toggles COMPILATION cannot
measure a fault in compiled behaviour.

Over-promotion is deliberate: the scan is name-based and scope-blind, so it
can declare a local SPECIAL that did not need it.  That costs a stack bind and
never an answer, because a SPECIAL local behaves as the INTERPRETER's does.
Under-promotion would be a wrong answer, so the error is taken on that side --
and the emission sites still REFUSE what promotion did not reach.
"""

from __future__ import annotations


def record(interp, name, ok, reason=None):
    """Note one compile attempt in the interpreter's RECORD (env-manual 5.1.1).

    FILE-COMPILE "maintains a RECORD file which contains all of the messages,
    warnings and error messages produced by the compiler", and a FUNCTION that
    did not compile is "left unchanged in the output file".  pymdl's native
    path had the second half and not the first: a refusal answered
    `#FALSE (reason)` and the reason was dropped on the floor, so "deliberately
    partial" was a claim with no number behind it.

    Entries accumulate per interpreter, oldest first, and <PYCOMPILE-RECORD>
    reads them.  Recording is not compiling: a caller that only wants to know
    what WOULD happen (PYCOMPILE-SOURCE) does not write here.
    """
    interp.__dict__.setdefault("_pycomp_record", []).append(
        (name, bool(ok), None if reason is None else str(reason))
    )


def record_of(interp):
    """The RECORD so far: a list of (name, ok, reason-or-None), oldest first."""
    return list(interp.__dict__.get("_pycomp_record", ()))


from . import types as T
from .env import UNASSIGNED, MDLError
from .subrs.arith import _HALF
from .subrs.arith import wrap_fix as _wrap
from .subrs.pred import TRUE as _TRUE


class Source:
    """What `python_source` produces.

    An object rather than a widening tuple: this grew from 3 fields to 5 as
    DECL enforcement and inner-PROG DECLs arrived, and each time every caller's
    positional unpack broke at run time instead of at the edit."""

    __slots__ = ("src", "consts", "params", "decls", "decl_tables", "arity")

    def __init__(self, src, consts, params, decls, decl_tables, arity=None):
        self.arity = arity
        self.src, self.consts, self.params = src, consts, params
        self.decls, self.decl_tables = decls, decl_tables


class Unsupported(Exception):
    """This form is outside the compiled subset; leave the FUNCTION interpreted."""


# --- the runtime the generated code calls -----------------------------------


def _gv(interp, name, oblist=None):
    """A late-bound callee: looked up when the call runs (the era's unlinked
    mode), so redefining the callee takes effect as it does interpreted.

    `oblist` is part of the ATOM's identity and must travel with the name."""
    return interp.gval(name, oblist)


def _gvat(interp, atom):
    """A late-bound callee named by its ATOM, oblist read at CALL time.

    The name alone is not the identity -- ,LOOK!-WORDS and ,LOOK are
    different atoms -- but neither is the (name, oblist) pair frozen when the
    caller was compiled.  `<ENTRY ...>` RE-HOMES an atom, and a package puts
    its ENTRY after the DEFINEs that use it, so a callee compiled against the
    package's internal oblist is looked up there forever while the value has
    moved to the package's own.  RDB is the case that found it: compiled
    IRFREEZE looked for ('RUNBREAK', 'IRDB') while RUNBREAK had become
    ('RUNBREAK', 'RDB'), and four tests died on an atom that was plainly
    assigned.

    Interpreted code does not have this problem because the FORM holds the
    ATOM and reads `.oblist` when the call happens.  So does this."""
    return interp.gval(atom.name, getattr(atom, "oblist", None))


_EV = None  # the eval module, bound once (see _call)


def _rsubr_code(fn):
    """The code-slot applicable of a plainly-shaped RSUBR, cached on it.

    Reaching a compiled RSUBR's code costs TWO full apply_evaluated
    dispatches -- one for the RSUBR, then a re-entry "via code slot"
    (ch19) -- and each walks the type ladder and builds fn.items again.
    That was ~2 us of a ~4 us compiled call (2026-08-29).  The code slot
    of an RSUBR pycomp emitted never changes, so resolve it once.

    Returns None -- meaning "take the general path, unchanged" -- for every
    shape whose resolution is NOT fixed: an ATOM target (a GVAL lookup that
    can be redefined), CODE and PCODE (the emulator's own paths), and any
    ENTRY offset (ch19.7), whose target depends on the parent vector.  The
    caller additionally refuses the fast path when APPLYTYPEs or pymac
    overrides are in play, since both can redirect an application.
    """
    # VALIDATED, not just cached: an RSUBR is a VECTOR and a program may PUT
    # a new code slot into it (RSUBR-LINK does exactly that), so the cached
    # answer is checked against the live slot -- one identity test on the
    # backing store, which costs nothing and avoids rebuilding .items.
    c = fn.__dict__.get("_pyc_code")
    if c is not None:
        try:
            if fn.store[fn.offset] is c:
                return c
        except (AttributeError, IndexError):
            pass
        del fn.__dict__["_pyc_code"]
    if getattr(fn, "_entry_offset", 0):
        return None
    items = fn.items if isinstance(fn, T._Seq) else None
    if not items:
        return None
    target = items[0]
    if isinstance(target, T.Atom) or getattr(target, "type_name", None) in ("CODE", "PCODE"):
        return None
    fn._pyc_code = target
    return target


def _call(interp, fn, args):
    # `from . import eval as _ev` USED TO RUN HERE, on every compiled call --
    # an import statement in the hottest function compiled code has.  It is
    # deferred (eval imports this module) but it need only happen once.
    global _EV
    _ev = _EV
    if _ev is None:
        from . import eval as _ev

        _EV = _ev
    tn = getattr(fn, "type_name", None)
    if (
        tn in T._RSUBR_TYPES
        and not interp._applytypes
        and not interp.__dict__.get("_pymac_overrides")
    ):
        code = _rsubr_code(fn)
        if code is not None:
            # ONE dispatch instead of two: see _rsubr_code
            return _ev.apply_evaluated(interp, code, args)
    if tn == "MACRO":
        # A late-bound callee that turned out to be a MACRO.  The known-at-
        # compile-time case is inlined (ch17.2); this one could not be,
        # because the callee was UNDEFINED when the caller compiled -- PPRINT
        # defines FORM-PPRINT five hundred lines after FORMS calls it.
        #
        # The arguments are already EVALUATED, and handing them to the macro
        # as its "raw" forms evaluates them AGAIN when the expansion runs:
        # FORM-PPRINT spliced the value `<USE "TEMHLP">` into a PROG binding
        # init, the init re-ran the USE, and USE's return value -- the ATOM
        # USE -- became NORMFORM's argument, dying `<1 USE>` far away.  So
        # each value travels inside a QUOTE: a quoted macro parameter gets a
        # form that evaluates to exactly the value, an unquoted one gets the
        # value itself back from its first EVAL, and nothing runs twice.
        raw = [T.Form([T.Atom("QUOTE"), a]) for a in args]
        return _ev._apply_macro(interp, fn, raw, None)
    return _ev.apply_evaluated(interp, fn, args)


def _true(v):
    return not T.is_false(v)


def _decl_args(interp, decls, pairs):
    """Check each BOUND name against its #DECL Pattern, as `decl.check_args`
    does -- but at VALUES level, because a compiled function's parameters are
    Python locals and never bound for `interp.lval` to find.

    `pairs` is (name, value) for every bound name, "AUX" ones included, because
    that is what `check_args` walks.  An UNASSIGNED one is SKIPPED, matching its
    `interp.assigned(name)` guard -- there is no value to check yet.

    The Pattern matcher, the parse and the error shape are all the
    interpreter's (`decl.matches`, `parse_decl`, `type_mismatch`), so a
    violation gets the same TYPE-MISMATCH banner it would interpreted, blaming
    EVAL.  Gated on interp.enforce_decl exactly as the interpreter is: 14.7.1's
    "when DECL checking is on"."""
    if not decls or not getattr(interp, "enforce_decl", False):
        return
    from .decl import matches, type_mismatch

    for nm, val in pairs:
        if val is UNASSIGNED:
            continue
        pat = decls.get(nm)
        if pat is not None and not matches(interp, val, pat):
            raise type_mismatch(T.Atom(nm), pat, val, "EVAL")


def _pushdecl(interp, decls):
    """Publish this binder's #DECL frame to the INTERPRETER, the way applying a
    FUNCTION or running a PROG does (control._run_prog pushes the same table).

    Only meaningful once the binder has SPECIAL locals: `<GET-DECL <LLOC A>>`
    finds a local's Pattern by walking `interp._decl_stack` for the NAME
    (14.7.3), and it can only reach a local that is on the interpreter's
    binding stack at all.  Without this, promoting A to SPECIAL made
    `<LLOC A>` compile and then answer #FALSE where interpreted it answers
    LIST -- caught by the whole-suite compiled bar, not by inspection."""
    if decls:
        interp._decl_stack.append(decls)
        return True
    return False


def _popdecl(interp, pushed):
    if pushed:
        interp._decl_stack.pop()


def _decl_set(interp, pat, name, val):
    """Check a <SET> against the binder's #DECL Pattern, blaming SET as
    `control.s_set` does.  Same matcher and same error builder."""
    if not getattr(interp, "enforce_decl", False):
        return val
    from .decl import matches, type_mismatch

    if not matches(interp, val, pat):
        raise type_mismatch(T.Atom(name), pat, val, "SET")
    return val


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


def _const_true(test):
    """Is this COND test a TRUE CONSTANT?  Only the two the era writes: the
    ATOM T and the ATOM ELSE, which are self-evaluating and never #FALSE.
    Deliberately narrow -- a FIX or STRING literal is also never false, but
    nobody writes those as an else, and a wrong answer here would silently
    drop the clauses that follow."""
    return type(test) is T.Atom and test.name in ("T", "ELSE") and test.oblist is None


def _op_add(x, y):
    return x + y


def _op_sub(x, y):
    return x - y


def _op_mul(x, y):
    return x * y


def _op_lt(x, y):
    return x < y


def _op_gt(x, y):
    return x > y


def _fix2(a, b):
    """Both operands as plain 36-bit FIX values, or None.

    Exactly `arith._num`'s rule: only TYPE FIX is a number -- a WORD or BITS is
    a retyped T.Fix and is NOT one (ch18.1) -- and the stored value is read
    through `wrap_fix`, because a FIX made by CHTYPE can carry the reader's
    unsigned octal (#OPCODE *550000000000* is negative on the PDP-10)."""
    if (
        isinstance(a, T.Fix)
        and a.type_name == "FIX"
        and isinstance(b, T.Fix)
        and b.type_name == "FIX"
    ):
        return _wrap(a.value), _wrap(b.value)
    return None


def _arith2(interp, name, a, b, f):
    """The general two-argument arithmetic path (still used by callers that
    have an operator function in hand)."""
    p = _fix2(a, b)
    if p is not None:
        v = f(p[0], p[1])
        if -_HALF <= v < _HALF:  # in range: no error path to lose
            return T.Fix(v)
    return _call(interp, _gv(interp, name), [a, b])


# The FIX/FIX fast path is written out PER OPERATOR rather than reached
# through _arith2: that route cost a lambda call, a tuple build and its
# indexing, and a helper hop on top of the work itself -- ~0.42 us an
# operation, three of them per fib call (2026-08-29 measurement).  The
# type test is _fix2's rule inline: only TYPE FIX is a number, and the
# value is read through wrap_fix because a CHTYPEd FIX can carry the
# reader's unsigned octal.
def _add2(interp, a, b):
    if type(a) is T.Fix and type(b) is T.Fix and a.type_name == "FIX" and b.type_name == "FIX":
        v = _wrap(a.value) + _wrap(b.value)
        if -_HALF <= v < _HALF:
            return T.Fix(v)
    return _arith2(interp, "+", a, b, _op_add)


def _sub2(interp, a, b):
    if type(a) is T.Fix and type(b) is T.Fix and a.type_name == "FIX" and b.type_name == "FIX":
        v = _wrap(a.value) - _wrap(b.value)
        if -_HALF <= v < _HALF:
            return T.Fix(v)
    return _arith2(interp, "-", a, b, _op_sub)


def _mul2(interp, a, b):
    if type(a) is T.Fix and type(b) is T.Fix and a.type_name == "FIX" and b.type_name == "FIX":
        v = _wrap(a.value) * _wrap(b.value)
        if -_HALF <= v < _HALF:
            return T.Fix(v)
    return _arith2(interp, "*", a, b, _op_mul)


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
    if type(a) is T.Fix and type(b) is T.Fix:
        return _TRUE if a.value < b.value else T.False_()
    return _ordered2(interp, "L?", a, b, _op_lt)


def _gt2(interp, a, b):
    if type(a) is T.Fix and type(b) is T.Fix:
        return _TRUE if a.value > b.value else T.False_()
    return _ordered2(interp, "G?", a, b, _op_gt)


def _le2(interp, a, b):
    return _ordered2(interp, "L=?", a, b, lambda x, y: x <= y)


def _ge2(interp, a, b):
    return _ordered2(interp, "G=?", a, b, lambda x, y: x >= y)


def _same2(interp, name, a, b, want):
    """==? / N==? for two FIXes -- eq_exact's scalar rule, type_name included.

    Only T.Fix is fast-pathed: FLOAT equality, CHARACTERs, ATOMs and structures
    all go to the SUBR, where the rest of eq_exact's cases live."""
    if type(a) is T.Fix and type(b) is T.Fix and a.type_name == b.type_name:
        return _TRUE if ((a.value == b.value) is want) else T.False_()
    return _call(interp, _gv(interp, name), [a, b])


def _eqeq2(interp, a, b):
    return _same2(interp, "==?", a, b, True)


def _neqeq2(interp, a, b):
    return _same2(interp, "N==?", a, b, False)


def _type_p_g(interp, name, oblist, types):
    """`<TYPE? ,X t...>` where X is a GLOBAL -- open coded, as the era's
    compiler open codes it.

    Disassembling the era's own PPRINT (7005458/mudbug/pprint.nbin, with the
    era's UNASSM) showed the shape: `MOVE A,[RGLOC]` / `GETYP O,(A)` /
    `CAIN O,<type>`.  It reads the TYPE WORD of the global's value cell and
    never materialises the value, so an UNASSIGNED cell cannot signal -- it
    simply holds `#UNBOUND *777777777777*`, whose type matches nothing being
    tested, and the test is false.

    Interpreted, the same form signals UNASSIGNED-VARIABLE, because `,X` is
    evaluated before TYPE? sees it.  That difference is the era's, not ours:
    it is why PPRINT's FRAMES worked compiled and dies interpreted on a
    `,FUNF` that nothing in the archive ever SETGs.  pycomp emitted an
    ordinary GVAL here and so signalled in BOTH modes, which broke era code
    that relies on the compiled behaviour.
    """
    if not interp.gassigned(name, oblist):
        return T.False_()
    v = interp.gval(name, oblist)
    for ty in types:
        if v.type_name == ty.name:
            return ty
    return T.False_()


_INLINE2 = {
    "+": "_add2",
    "-": "_sub2",
    "*": "_mul2",
    "L?": "_lt2",
    "G?": "_gt2",
    "L=?": "_le2",
    "G=?": "_ge2",
    "==?": "_eqeq2",
    "N==?": "_neqeq2",
}


def _ret(value, tag):
    """RETURN as an EXPRESSION.  `raise` is a statement, and <RETURN> can
    appear in argument position (`<+ 1 <RETURN 2>>` is legal), so the
    generator emits a call that raises."""
    raise _Return(value, tag)


def _again(tag):
    raise _Again(tag)


# SUBRs that address a VARIABLE by name through the interpreter's binding
# stacks.  A compiled local is a Python local and is on no stack, so
# <ASSIGNED? X> answered #FALSE where interpreted it answers T -- the same
# invisibility a FUNCTION literal suffers, and the same remedy applies.
# GDECL/SPECIAL/UNSPECIAL are NOT here: they are declaration machinery, not a
# read of this binding, and promoting a local because its own code declares it
# UNSPECIAL would be perverse.
_VAR_SUBRS = ("ASSIGNED?", "BOUND?", "UNASSIGN", "LLOC", "SETLOC", "VALUE")


class _Gen:
    """Generates the body of one Python function."""

    def __init__(self, params, interp=None):
        self.interp = interp
        # Python locals that may hold the UNASSIGNED sentinel (a bare
        # "AUX"/"OPTIONAL" variable).  Reads of these -- and ONLY these -- get
        # a guard, so the common case pays nothing for the rare one.
        self.unassignable = set()
        # a STACK of scopes: MDL pname -> Python local.  PROG bindings shadow,
        # and popping the scope is what makes a local stop being visible after
        # the PROG -- MDL unbinds it there, so reading .X afterwards must not
        # silently find the Python variable that still exists.
        self.scopes = [{p: "L_%s" % _pyname(p) for p in params}]
        self.consts = []  # MDL objects the code references
        self.lines = []
        self.tmp = 0
        self.tags = []  # enclosing PROG/REPEAT activations
        self.decl_tables = []  # parsed #DECLs of inner PROG/REPEATs
        # #DECL scopes parallel to `scopes`.  A PROG's bindings are NOT checked
        # when bound -- <PROG (SLEN) #DECL ((SLEN) FIX) 1> is fine interpreted --
        # but a mid-body <SET> IS (control.py: "DECL-CHECK on: honor the active
        # ..."), so the patterns have to be reachable from `set_`.
        self.decl_scopes = [{}]
        # Names bound in each scope that live on the interpreter's CONTROL
        # STACK because their #DECL says <SPECIAL ...>.  A stack parallel to
        # `scopes`, not a flat set: an inner PROG may rebind an outer SPECIAL
        # name as an ordinary local (or the reverse), and the INNERMOST binding
        # decides how a read is compiled.
        self.special_scopes = [set()]
        self._closed_why = None  # which of _closed's two tests refused
        self.act_names = {}  # a NAMED PROG/REPEAT's activation -> its tag var
        self.published_acts = set()  # activation names bound as REAL interpreter
        # ACTIVATIONs at run time (see _pubact), so an interpreted FUNCTION
        # literal's <RETURN v .F> can reach them
        # names a FUNCTION literal / QUOTEd form in this body reads (_dyn_names)
        self.dyn_names = set()

    def is_special(self, name):
        """Is *name*'s innermost binding a SPECIAL one (on the control stack)?"""
        for i in range(len(self.scopes) - 1, -1, -1):
            if name in self.scopes[i]:
                return name in self.special_scopes[i]
        return False

    def decl_for(self, name):
        """The innermost #DECL Pattern covering *name*, or None.

        Innermost DECL, not innermost BINDER.  This used to return the DECL
        table of whichever scope BOUND the name, so an inner PROG that binds Y
        without a #DECL of its own hid the FUNCTION's `#DECL ((Y) FIX)` and
        the SET went unchecked -- where interpreted MDL answers TYPE-MISMATCH,
        because the check consults the active FUNCTION's #DECL.  A nested
        #DECL for the same name still wins, being found first.
        """
        for i in range(len(self.decl_scopes) - 1, -1, -1):
            pat = self.decl_scopes[i].get(name)
            if pat is not None:
                return pat
        return None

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

    def k_decls(self, decls):
        """A parsed #DECL table referenced by index, like a constant."""
        self.decl_tables.append(decls)
        return "DT[%d]" % (len(self.decl_tables) - 1)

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
        return self.k(obj)  # self-evaluating: FIX, STRING, ...

    def unwind(self, rest, indent):
        """<UNWIND normal cleanup> (16.6): run the cleanup ONLY on a non-local
        exit out of `normal`; on a normal return it is skipped.

        An FSUBR, so the generic call path is wrong for it -- but a Python
        try/except IS this shape, which is why it compiles at all.  The
        `except` and the bare `raise` are the whole semantic: catch, run the
        cleanup, and let the exit continue on its way.

        Matched to the INTERPRETER's own `errctl.f_unwind`, including its
        BaseException: compiled code that ran cleanups on a different set of
        exits than the interpreter does would be a divergence in exactly the
        construct whose job is to be dependable.

        Asked of the era compiler first (tools/era_refusals.py, probe FSUBRU):
        it compiled the shape and kept the answer, PRINTED output included --
        which is the only evidence a cleanup ran at all.  That measurement
        needed the emulator to service IUNWIN/POPUNW/UNWIN2 before it could be
        taken; before that this bucket looked like an emulator limit."""
        if len(rest) != 2:
            # argcheck: UNWIND takes two, and the second is not optional here
            raise Unsupported("UNWIND of %d forms" % len(rest))
        out = self.name()
        self.emit(indent, "try:")
        v = self.expr(rest[0], indent + 1)
        self.emit(indent + 1, "%s = %s" % (out, v))
        self.emit(indent, "except BaseException:")
        c = self.expr(rest[1], indent + 1)
        self.emit(indent + 1, "_ = %s" % c)
        self.emit(indent + 1, "raise")
        return out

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
                self.emit(indent + depth, "if %s_true(%s):" % ("" if is_and else "not ", out))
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
            # A RETYPED structure: 7.5 says it evaluates element-wise only if
            # its TYPE has an EVALTYPE saying so, and otherwise to ITSELF --
            # which depends on runtime state, so it cannot be folded here.  But
            # it does not have to be REFUSED for that: the literal itself is a
            # compile-time constant, and the one thing that varies is what
            # EVALuating it does.  So emit the constant and let the interpreter
            # evaluate it, which is exactly what interpreted code does with the
            # same subform -- for `#DECL (...)`, the commonest case by far, a
            # dict lookup and a return of the object itself.
            #
            # Worth the two lines: this was 10 of MDLLIB's 140 refusals
            # (BUILD-FAMILY, PSEUDO, TITLE, SYMDEF, INTGO, STACK, PARAMS ...),
            # and refusing a whole FUNCTION over a #DECL in its body is a poor
            # trade for a subform the interpreter handles in a dict lookup.
            self._closed_why = None
            if not self._closed(obj):
                # promotion (_dyn_names) normally puts these on the stack; if
                # something kept one a Python local, refuse rather than hand
                # the interpreter a literal whose `.X` it cannot resolve
                raise Unsupported("a retyped literal that %s" % self._closed_why)
            return "_evlit(interp, %s)" % self.k(obj)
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
            # <> is how MDL writes FALSE, and eval._eval_form answers the
            # SHARED T.EMPTY_FALSE for it -- so the constant must be that very
            # object, or <==? <> <>> would stop being T in compiled code.
            return self.k(T.EMPTY_FALSE)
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
            return "_index(interp, %d, %s, %s)" % (head.value, argexpr, self.k(form))
        if not isinstance(head, T.Atom):
            # A COMPUTED HEAD -- `<.CUR-SLOT .ML>` (mend.mud's MON-LIST-GC), a
            # form or LVAL worked out at run time.  The head expression is
            # OURS to compile; the ARGUMENTS are not ours to evaluate, because
            # the evaluation discipline depends on what the head turns out to
            # be -- a SUBR evaluates them, an FSUBR takes them raw, a FIX
            # indexes, an APPLYTYPE does whatever it registered.  So the arg
            # FORMS go to the interpreter as constants and `eval.apply` -- the
            # SAME function `_apply_form` calls after evaluating a non-ATOM
            # head -- makes every one of those decisions.
            #
            # That requires the arg forms to be interpretable HERE: any local
            # they read must be on the stack.  _dyn_names promotes them (same
            # rule as a FUNCTION literal's); what promotion did not reach is
            # refused rather than mis-scoped.
            #
            # Asked of the era compiler first (era_refusals.py, probe
            # COMPHEAD): DONE, answer matching interpreted.
            for a in items[1:]:
                self._closed_why = None
                if not self._closed(a):
                    raise Unsupported("a computed-head argument that %s" % self._closed_why)
            h = self.expr(head, indent)
            return "_applyhead(interp, %s, %s, %s)" % (
                h,
                self.k(T.List(list(items[1:]))),
                self.k(form),
            )
        op, rest = head.name, items[1:]
        if op == "LVAL":
            return self.lval(rest, indent)
        if op == "GVAL":
            return self.gval(rest, indent)
        if op == "TYPE?":
            open_coded = self.type_p(rest, indent)
            if open_coded is not None:
                return open_coded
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
            #
            # But it must be CLOSED over this function's locals.  A FUNCTION
            # literal is applied LATER (by MAPF, by a caller), and a `.X` in it
            # is resolved dynamically then -- so if X is one of OUR locals, it
            # is a Python local the interpreter cannot see, and the literal
            # would silently read the wrong binding or none.  Zork's INVENT is
            # exactly this: it binds ANY, then MAPFs a FUNCTION that does
            # `<SET ANY T>`.  Refusing keeps "partial is safe" true; compiling
            # it would be the UNSPECIAL-locals divergence turned into a wrong
            # answer instead of an honest refusal.
            from .subrs.control import _make_function

            self._closed_why = None
            if not self._closed(T.Form(list(rest)), hide_lprog=True):
                raise Unsupported("a FUNCTION literal that %s" % self._closed_why)
            return self.k(_make_function(list(rest)))
        if op == "QUOTE":
            # also an FSUBR and also pure: <QUOTE x> IS x, unevaluated
            if len(rest) != 1:
                raise Unsupported("QUOTE of %d objects" % len(rest))
            # same reasoning: a QUOTEd form that someone EVALs later would
            # resolve our locals dynamically (ordinary quoted DATA has no LVAL
            # forms in it, so this costs those nothing)
            self._closed_why = None
            if not self._closed(rest[0]):
                raise Unsupported("a QUOTEd form that %s" % self._closed_why)
            return self.k(rest[0])
        if op == "UNWIND":
            return self.unwind(rest, indent)
        if op in ("AND", "OR"):
            return self.andor(rest, indent, is_and=(op == "AND"))
        if op == "BIND":
            # 10.1.2: "identical to PROG except that BIND does not bind that
            # ATOM" -- so a BARE <RETURN>/<AGAIN> inside reaches the ENCLOSING
            # PROG (the 55: <PROG () <BIND () <RETURN 5>> 10> is 5).  Bare
            # transfers resolve against self.tags[-1], so the whole of the
            # difference is not pushing this activation onto that stack; a
            # NAMED target still works, resolving through act_names.
            return self.prog(rest, indent, loop=False, bind=True)
        if op in ("GO", "TAG", "ACTIVATE"):
            # GO needs body labels, TAG/ACTIVATE are activation plumbing --
            # each is a real construct, none is guessed
            raise Unsupported(op)
        return self.call(op, rest, indent, form, head.oblist)

    def lval(self, rest, indent=1):
        if len(rest) == 2:
            # 9.7.1's `<LVAL atom env>` -- read the binding in ANOTHER
            # ENVIRONMENT: a FRAME, an ACTIVATION, or (20.9) a PROCESS, whose
            # topmost frame's environment is then used.  mend.mud reads a
            # halted process's variables this way -- `<LVAL HALT
            # ,MEND-PROCESS>`, `<LVAL NEXT-COUNT ,MEND-PROCESS>` -- and
            # debugr.mud reads its resumer's, `<LVAL QUICK-RUN!-IEDIT
            # <RESUMER>>`.  7 MDLLIB FUNCTIONs refused for want of it, with
            # the message "LVAL of a non-ATOM", which named the wrong thing
            # entirely: the atom is right there, it is the ENV argument that
            # was unhandled.
            #
            # Asked of the era compiler first (tools/era_refusals.py, probe
            # LVALENV): DONE, and the answer matched interpreted.
            #
            # The ATOM goes through as a CONSTANT rather than being rebuilt
            # from its pname, because its OBLIST is part of its identity
            # (env._lkey) -- QUICK-RUN!-IEDIT is not QUICK-RUN.
            a = self.k(rest[0]) if isinstance(rest[0], T.Atom) else self.expr(rest[0], indent)
            e = self.expr(rest[1], indent)
            return "_lvenv(interp, %s, %s)" % (a, e)
        if len(rest) == 1 and not isinstance(rest[0], T.Atom):
            # `.<form>` -- the ATOM is COMPUTED, so the binding is looked up at
            # run time.  Mirror of the computed GVAL; mdllib uses it to read a
            # variable whose name it was handed.
            return "_lvatom(interp, %s)" % self.expr(rest[0], indent)
        if len(rest) != 1 or not isinstance(rest[0], T.Atom):
            raise Unsupported("LVAL of a non-ATOM")
        nm = rest[0].name
        if nm in self.published_acts:
            # a PUBLISHED activation has a real binding on the stack; read it
            return "_lvfree(interp, %r, %r)" % (nm, rest[0].oblist)
        if nm in self.act_names:
            # `.UP` where UP names one of OUR compiled activations.  The tag is
            # a Python object(), not an MDL ACTIVATION, so it cannot be handed
            # out as a value -- only RETURN and AGAIN can consume it, and they
            # resolve it themselves.  Refuse rather than read a binding that
            # was never made.
            raise Unsupported("the value of a compiled activation")
        if self.is_special(nm):
            return "_lvfree(interp, %r, %r)" % (nm, rest[0].oblist)
        py = self.lookup(nm)
        if py is None:
            # A FREE reference -- a variable this function does not bind.  There
            # is no Python local for it because there is no binding here to make
            # one from, so it is read at run time from the interpreter's binding
            # stack, which is exactly what interpreted code does and what the
            # era compiler does for a SPECIAL variable.
            #
            # This is NOT the unspecial-locals divergence.  That one is about
            # OUR locals being invisible to others; this is about reading
            # someone else's binding, which the stack has.  If the binder is
            # itself compiled and left its variable UNSPECIAL, this read does
            # not find it -- and neither would era-compiled code, for the same
            # reason.
            #
            # 131 of mdllib's 386 FUNCTIONs refused on this alone (.OBLIST,
            # .OUTCHAN, .FAMILY ...), against 4 in Zork: the library is written
            # to be compiled and uses SPECIAL variables, Zork is not and does
            # not.
            return "_lvfree(interp, %r, %r)" % (nm, rest[0].oblist)
        if py in self.unassignable:
            return "_ckasn(interp, %s, %r)" % (py, nm)
        return py

    def gval(self, rest, indent=1):
        if len(rest) == 1 and not isinstance(rest[0], T.Atom):
            # `,.FN` is <GVAL <LVAL FN>>: the ATOM is COMPUTED, so the read
            # happens at run time.  Zork's DA and FIND-ROOM do this to look a
            # global up by a name they were handed.
            inner = self.expr(rest[0], indent)
            return "_gvatom(interp, %s)" % inner
        if len(rest) != 1 or not isinstance(rest[0], T.Atom):
            raise Unsupported("GVAL of a non-ATOM")
        # the OBLIST is part of the identity: ,LOOK!-WORDS and ,LOOK are
        # different ATOMs, and `s_gval` passes `a.oblist` for exactly that
        # reason.  Zork puts its vocabulary, rooms and objects on their own
        # oblists, so dropping it reads the wrong global almost everywhere.
        a = rest[0]
        return "interp.gval(%r, %r)" % (a.name, getattr(a, "oblist", None))

    def type_p(self, rest, indent):
        """`<TYPE? ,X t...>` open coded, or None to compile it as a call.

        Only the GLOBAL case is open coded, and only when every type argument
        is a literal ATOM: that is the case where evaluating the argument
        first would signal where the era's compiled code did not.  Everything
        else -- a computed global, a type argument that is a form, TYPE? of a
        local or an expression -- goes through the ordinary call, where the
        argument genuinely should be evaluated.
        """
        if len(rest) < 2 or not isinstance(rest[0], T.Form):
            return None
        it = list(rest[0].items)
        if (
            len(it) != 2
            or not isinstance(it[0], T.Atom)
            or it[0].name != "GVAL"
            or not isinstance(it[1], T.Atom)
        ):
            return None
        if not all(isinstance(t, T.Atom) for t in rest[1:]):
            return None
        a = it[1]
        types = ", ".join(self.k(t) for t in rest[1:])
        return "_type_p_g(interp, %r, %r, (%s,))" % (a.name, getattr(a, "oblist", None), types)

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
        self.emit(indent, "%s = FALSE" % out)  # no clause wins -> #FALSE ()
        self._cond_clauses(list(clauses), out, indent)
        return out

    def _cond_clauses(self, clauses, out, indent):
        if not clauses:
            return
        cl, rest = clauses[0], clauses[1:]
        if not isinstance(cl, (T.List, T.Form)) or not cl.items:
            raise Unsupported("COND clause")
        test, body = cl.items[0], list(cl.items[1:])
        # A clause whose test is a CONSTANT TRUE -- the ELSE idiom, written
        # <T ...> or <ELSE ...> -- needs no runtime test and no else branch:
        # nothing after it can ever run.  It was emitting `_tN = K[i]` then
        # `if _true(_tN):` on the path taken by every non-trivial COND.
        if _const_true(test):
            if not body:
                self.emit(indent, "%s = %s" % (out, self.expr(test, indent)))
            else:
                for b in body[:-1]:
                    self.emit(indent, "_ = %s" % self.expr(b, indent))
                self.emit(indent, "%s = %s" % (out, self.expr(body[-1], indent)))
            return
        c = self.name()
        self.emit(indent, "%s = %s" % (c, self.expr(test, indent)))
        self.emit(indent, "if _true(%s):" % c)
        if not body:
            self.emit(indent + 1, "%s = %s" % (out, c))  # the test's own value
        else:
            for b in body[:-1]:
                self.emit(indent + 1, "_ = %s" % self.expr(b, indent + 1))
            self.emit(indent + 1, "%s = %s" % (out, self.expr(body[-1], indent + 1)))
        if rest:
            self.emit(indent, "else:")
            self._cond_clauses(rest, out, indent + 1)

    def _bindings(self, bindspec, scope, indent, keys=None):
        """A PROG/REPEAT binding list, in order -- each name is visible to the
        initialisers that follow it.

        *keys* collects each name's binding KEY while the ATOM is in hand, for
        the same reason the argument list does (env._lkey): a SPECIAL bound
        under a PACKAGE keys on the qualified name, and binding it bare would
        be a different cell from the one the interpreter reads."""
        from .env import _lkey

        bare = []
        for b in bindspec.items:
            if isinstance(b, T.Atom):
                # ch10.1: this list "looks exactly like that part of a
                # FUNCTION's argument LIST which follows an "AUX", and serves
                # exactly the same purpose", so a bare ATOM is bound
                # UNASSIGNED -- not to #FALSE ().  The same note that stands
                # over the "AUX" case below applies here word for word: FALSE
                # turns an UNASSIGNED-VARIABLE error into a silently wrong
                # value, and <ASSIGNED? X> into a lie.  Both this and the
                # interpreter's control._run_prog had it wrong the same way,
                # which is why the two agreed and BAREB passed.
                nm, init = b.name, "UNASSIGNED"
                bare.append(nm)
                if keys is not None:
                    keys[nm] = _lkey(b)
            elif isinstance(b, T._Seq) and b.items and isinstance(b.items[0], T.Atom):
                nm = b.items[0].name
                if keys is not None:
                    keys[nm] = _lkey(b.items[0])
                if len(b.items) > 2:
                    raise Unsupported("binding with more than an initialiser")
                if len(b.items) > 1:
                    init = self.expr(b.items[1], indent)
                else:  # a one-element LIST is a bare ATOM written the long way
                    init = "UNASSIGNED"
                    bare.append(nm)
            else:
                raise Unsupported("binding %r" % (b,))
            py = "L_%s__%d" % (_pyname(nm), len(self.scopes))
            self.emit(indent, "%s = %s" % (py, init))
            if nm in bare:
                self.unassignable.add(py)  # its reads get the guard
            scope[nm] = py  # visible to LATER initialisers

    def prog(self, rest, indent, loop, bind=False):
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
        # 10.2: an ATOM before the binding list NAMES this activation, so a
        # RETURN or AGAIN elsewhere in the body can target THIS loop rather
        # than the innermost one.  pdump.mud's BINSRCH is the shape -- an inner
        # <REPEAT ()> whose <RETURN <> .UP> exits the OUTER one -- and reading
        # that ATOM as the binding list is why it refused with "binding list",
        # a message about a thing that was not there.
        actname = actatom = None
        if isinstance(rest[0], T.Atom):
            if len(rest) < 2:
                raise Unsupported("%s with no binding list" % ("REPEAT" if loop else "PROG"))
            actatom = rest[0]
            actname, rest = rest[0].name, rest[1:]
        bindspec, body = rest[0], list(rest[1:])
        if not isinstance(bindspec, (T.List, T.Form)):
            raise Unsupported("binding list")
        # A #DECL in a PROG/REPEAT body is a DECLARATION, not a form to
        # evaluate -- `control._run_prog` pulls it out the same way.  Compiling
        # it as a value was a real defect: it reached `structure()` and got
        # refused as "retyped LIST literal", which is why 7 of Zork's FUNCTIONs
        # (RDCOM, DO-RESTORE, ...) refused for a reason that named the wrong
        # thing entirely.
        prog_decls = {}
        kept = []
        for b in body:
            if getattr(b, "type_name", None) == "DECL":
                from .decl import parse_decl

                prog_decls.update(parse_decl(b) or {})
            else:
                kept.append(b)
        body = kept
        if not body:
            raise Unsupported("empty body")
        tag, out = self.name(), self.name()
        self.emit(indent, "%s = object()          # this activation" % tag)
        prev_act = self.act_names.get(actname, _MISSING) if actname else None
        if actname:
            self.act_names[actname] = tag
        # push the scope BEFORE the initialisers run: a PROG binding list is
        # sequential, so <PROG ((A 2) (B <* .A 3>)) ...> must see .A in B's
        # initialiser, exactly as the interpreter does
        scope = {}
        pkeys = {}
        self.scopes.append(scope)
        self.decl_scopes.append(prog_decls)
        self.special_scopes.append(set())
        try:
            self._bindings(bindspec, scope, indent, pkeys)
        except Exception:
            self.scopes.pop()  # every refusal path unwinds the scope
            self.decl_scopes.pop()
            self.special_scopes.pop()
            raise
        # ch5 again, now for a PROG's own bindings: one whose #DECL says
        # <SPECIAL ...> goes on the CONTROL STACK so the forms that need to see
        # it can.  mdllib's COB does <PROG ((OBLIST ())) #DECL ((OBLIST)
        # <SPECIAL ANY>) <UNPARSE ...>> -- rebinding OBLIST is the whole point
        # of that PROG, and compiling it as a Python local left the
        # interpreter's OBLIST untouched.
        prog_specials = [n for n in scope if _is_special(prog_decls.get(n)) or n in self.dyn_names]
        for n in prog_specials:
            self.emit(
                indent,
                "_pb_%s_%d = _pushb(interp, %r, %s)"
                % (_pyname(n), len(self.scopes), pkeys.get(n, n), scope[n]),
            )
            self.special_scopes[-1].add(n)
        if prog_specials:
            self.emit(
                indent,
                "_dp_%d = _pushdecl(interp, %s)" % (len(self.scopes), self.k_decls(prog_decls)),
            )
        # PUBLISH a named PROG/REPEAT activation when interpreted code needs
        # it -- the same rule as a FUNCTION's (see _pubact): a literal reads
        # or transfers to it, or the compiled body reads it as a VALUE.
        # mend.mud's MEND1 is the case that demanded it: `<SET REP-LOOP
        # .MEND-LOOP>` stores the debugger's loop activation in a
        # <SPECIAL ACTIVATION> so OTHER functions can AGAIN into the loop.
        pub = False
        if actname:
            bused = set()
            for b in body:
                _names_used(b, bused)
            # ...and a #DECL that calls the ACTIVATION ITSELF <SPECIAL> is an
            # explicit statement that code OUTSIDE this function reaches it, so
            # it has to be published even though nothing in this body reads it.
            # pass1's PFORM is the case: <PROG APPLICATION ((APPLY <1 .OBJ>))
            # #DECL ((APPLICATION) <SPECIAL ACTIVATION>)>, whose activation
            # is re-entered by ATOM-FCN -- a DIFFERENT function -- with
            # <SET APPLY ,.AP> <AGAIN .APPLICATION>.  Unpublished, that .APPLICATION
            # found an OUTER, still-interpreted PFORM frame (PFORM recurses over
            # nested forms), so the AGAIN restarted the wrong analysis and the
            # compiler looped forever instead of erroring.
            pub = (
                actname in self.dyn_names
                or actname in bused
                or _is_special(prog_decls.get(actname))
            )
        prev_pub = actname in self.published_acts if actname else False
        depth0 = len(self.scopes)
        if pub:
            self.published_acts.add(actname)
            from .env import _lkey

            self.emit(
                indent,
                "_pa_%d, _pab_%d = _pubact(interp, %s)" % (depth0, depth0, self.k(actatom)),
            )
        self.emit(indent, "%s = FALSE" % out)
        self.emit(indent, "try:")
        self.emit(indent + 1, "while True:")
        self.emit(indent + 2, "_intgo(interp)")  # the era's INTGO
        self.emit(indent + 2, "try:")
        # BIND binds no LPROG, so a bare RETURN/AGAIN passes THROUGH it to
        # the enclosing PROG (10.1.2); only a NAMED target reaches it
        if not bind:
            self.tags.append(tag)
        try:
            for b in body[:-1]:
                self.emit(indent + 3, "_ = %s" % self.expr(b, indent + 3))
            last = self.expr(body[-1], indent + 3)
            if loop:
                self.emit(indent + 3, "_ = %s" % last)  # REPEAT: loop again
            else:
                self.emit(indent + 3, "%s = %s" % (out, last))
                self.emit(indent + 3, "break")
        finally:
            if actname:  # restore any outer activation of the same name
                if prev_act is _MISSING:
                    self.act_names.pop(actname, None)
                else:
                    self.act_names[actname] = prev_act
                if pub and not prev_pub:
                    self.published_acts.discard(actname)
            depth = len(self.scopes)
            self.scopes.pop()
            self.decl_scopes.pop()
            self.special_scopes.pop()
            if not bind:
                self.tags.pop()
        self.emit(indent + 2, "except _Again as _a:")
        self.emit(indent + 3, "if _a.tag is not %s:" % tag)
        self.emit(indent + 4, "raise")
        self.emit(indent + 3, "continue")
        if pub:
            # the INTERPRETER's transfers, aimed at the published activation
            self.emit(indent + 2, "except _RT as _r:")
            self.emit(indent + 3, "if _r.activation is not _pa_%d:" % depth0)
            self.emit(indent + 4, "raise")
            self.emit(indent + 3, "%s = _r.value" % out)
            self.emit(indent + 3, "break")
            self.emit(indent + 2, "except _AT as _a:")
            self.emit(indent + 3, "if _a.activation is not _pa_%d:" % depth0)
            self.emit(indent + 4, "raise")
            self.emit(indent + 3, "continue")
        self.emit(indent, "except _Return as _r:")
        self.emit(indent + 1, "if _r.tag is not %s:" % tag)
        self.emit(indent + 2, "raise")
        self.emit(indent + 1, "%s = _r.value" % out)
        if prog_specials or pub:
            # unbind on EVERY exit -- normal, RETURN, or an error unwinding
            # through us -- and in reverse binding order, BY ID
            self.emit(indent, "finally:")
            if pub:
                # pushed last, popped first; and DEAD, so a stored activation
                # answers <LEGAL?> #FALSE after the loop, as interpreted
                self.emit(indent + 1, "_pa_%d.dead = True" % depth0)
                from .env import _lkey

                self.emit(indent + 1, "_popb(interp, %r, _pab_%d)" % (_lkey(actatom), depth0))
            for n in reversed(prog_specials):
                self.emit(
                    indent + 1,
                    "_popb(interp, %r, _pb_%s_%d)" % (pkeys.get(n, n), _pyname(n), depth),
                )
            if prog_specials:
                self.emit(indent + 1, "_popdecl(interp, _dp_%d)" % depth)
        return out

    def set_(self, rest, indent):
        """<SET name value> -- an assignment when this function binds the name.

        Its VALUE is the value set (ch10), so the generated code keeps it."""
        if len(rest) == 3:
            # 9.7.1's `<SET atom value env>` -- the WRITE half of <LVAL atom
            # env>, and it appeared the moment the read half compiled: three
            # mend.mud FUNCTIONs set a halted process's variables the same way
            # they read them.  Same reasons throughout -- the ATOM as a
            # constant so its oblist survives, the ENV resolved by the SUBR
            # (eval._env_ref), arguments evaluated left to right.
            a = self.k(rest[0]) if isinstance(rest[0], T.Atom) else self.expr(rest[0], indent)
            v = self.expr(rest[1], indent)
            e = self.expr(rest[2], indent)
            return "_setenv(interp, %s, %s, %s)" % (a, v, e)
        if len(rest) == 2 and not isinstance(rest[0], T.Atom):
            # `<SET <form> v>` -- the ATOM is COMPUTED, so the assignment is
            # made at run time.  The exact mirror of the computed LVAL just
            # above (`.<form>` -> _lvatom), which this had been missing: the
            # library sets a variable whose name it was handed as often as it
            # reads one, `<SET .LATM (.GOODIE)>` in coding.mud's QUOTER,
            # `<SET .MSATOM <CHTYPE .MSL MSTACK>>` in mend.mud, `<SET .ATM
            # <REST .BUNCH>>` in pprint.mud -- 6 MDLLIB FUNCTIONs refused for
            # want of the half that was never written.
            #
            # Asked of the era compiler before building it (tools/
            # era_refusals.py, probe SETCOMP): it compiled the shape AND kept
            # the interpreted answer, so this is our limitation and not a
            # semantic the era shared.
            #
            # Argument order is the interpreter's: the atom form is evaluated
            # before the value, which is what Python's own left-to-right
            # argument evaluation gives here.
            a = self.expr(rest[0], indent)
            v = self.expr(rest[1], indent)
            return "_setatom(interp, %s, %s)" % (a, v)
        if len(rest) != 2 or not isinstance(rest[0], T.Atom):
            raise Unsupported("SET of a non-ATOM")
        py = self.lookup(rest[0].name)
        v = self.expr(rest[1], indent)
        # A SET of a name this FUNCTION declares is checked against that
        # #DECL whether or not the function BINDS it: `<DEFINE H ()
        # #DECL ((L) FIX) <SET L "x">>` is TYPE-MISMATCH interpreted, and
        # compiled it used to assign quietly -- the free paths below never
        # consulted the table.
        free_pat = self.decl_for(rest[0].name)
        if (self.is_special(rest[0].name) or py is None) and free_pat is not None:
            v = "_decl_set(interp, %s, %r, %s)" % (self.k(free_pat), rest[0].name, v)
        if self.is_special(rest[0].name):
            return "_setfree(interp, %r, %s, %r)" % (rest[0].name, v, rest[0].oblist)
        if py is None:
            # the same rule as a free LVAL: assign the dynamic binding, through
            # the SUBR so the #DECL check, SPECIAL-CHECK and the era's own
            # error banners all apply
            return "_setfree(interp, %r, %s, %r)" % (rest[0].name, v, rest[0].oblist)
        pat = self.decl_for(rest[0].name)
        if pat is not None:
            # 14.7.1: with DECL checking on, a <SET> is checked against the
            # binder's #DECL -- interpreted, <PROG ((X 1)) #DECL ((X) FIX)
            # <SET X "a">> is TYPE-MISMATCH.  (The BINDING itself is not
            # checked, which is why a bare <PROG (SLEN) #DECL ((SLEN) FIX) ...>
            # is legal and an entry check here was wrong.)
            v = "_decl_set(interp, %s, %r, %s)" % (self.k(pat), rest[0].name, v)
        self.emit(indent, "%s = %s" % (py, v))
        # ch10: a SET's VALUE is the value it set -- AT THAT MOMENT.  Returning
        # the variable instead reads it again later, which is a different
        # number as soon as the same expression sets it twice: the manual's own
        # 17.2.2 example, <DOUBLE <SET Y <+ 1 .Y>>> expanding to
        # <+ <SET Y ...> <SET Y ...>>, compiled to `_add2(L_Y, L_Y)` and
        # answered 6 where MDL answers 5 (2 + 3, not 3 + 3).
        t = self.name()
        self.emit(indent, "%s = %s" % (t, py))
        return t

    def _act_tag(self, form):
        """The tag variable for `.NAME` when NAME is a compiled PROG/REPEAT
        activation of OURS, else None.  Resolved statically: compiled code
        publishes no ACTIVATION object, so the only activations it can name
        are the ones it created itself."""
        items = getattr(form, "items", None)
        if (
            isinstance(form, T.Form)
            and items
            and len(items) == 2
            and isinstance(items[0], T.Atom)
            and items[0].name == "LVAL"
            and isinstance(items[1], T.Atom)
        ):
            return self.act_names.get(items[1].name)
        return None

    def return_(self, rest, indent):
        if len(rest) == 2:
            tag = self._act_tag(rest[1])
            if tag is not None:
                return "_ret(%s, %s)" % (self.expr(rest[0], indent), tag)
            # an explicit COMPUTED target that is not one of our compile-time
            # tags: `<RETURN <> .KSTAR>` where KSTAR is an activation some
            # INTERPRETED frame bound (GETKSTAR1, MEDIT's .COMMAND-LOOP,
            # PCOMP's .EX1).  Resolve it at RUN TIME and transfer through the
            # interpreter's own RETURN -- the transfer unwinds through our
            # compiled frames (the wrappers pass foreign activations) to
            # wherever it belongs, exactly as interpreted.  A target naming
            # one of OUR unpublished tags cannot reach here: lval refuses it
            # as "the value of a compiled activation".
            #
            # A BARE-ATOM target stays refused: `<RETURN .N ACT>` evaluates
            # ACT to the ATOM itself, which _target resolves through LPROG --
            # bound by interpreted PROGs, hidden by interpreted FUNCTION
            # application, and neither bound nor hidden by us.  The runtime
            # helper enforces the same line: a value _target would take to
            # the LPROG path raises the NOT-IN-PROG interpreted-us would
            # raise, instead of borrowing whatever LPROG the caller left.
            if isinstance(rest[1], T.Form):
                return "_xret(interp, %s, %s)" % (
                    self.expr(rest[0], indent),
                    self.expr(rest[1], indent),
                )
        if not self.tags:
            # a FUNCTION body is itself an activation on the era; compiling
            # that case needs the function-level frame, not this PROG's
            raise Unsupported("RETURN outside a compiled PROG/REPEAT")
        if len(rest) > 1:
            if len(rest) != 2:
                raise Unsupported("RETURN of %d objects" % len(rest))
            tag = self._act_tag(rest[1])
            if tag is None:
                raise Unsupported("RETURN with an explicit activation")
            return "_ret(%s, %s)" % (self.expr(rest[0], indent), tag)
        # a BARE <RETURN> answers T, not #FALSE (the 55: <PROG () <RETURN>>
        # -> T, <TYPE ...> -> ATOM).  Emitting FALSE here was a real
        # mis-compile, and an expensive one to see: npck.mud's ENDPACKAGE ends
        # two of its COND arms with a bare <RETURN> under a `(VALUE) ATOM`
        # DECL, so the wrong constant surfaced far away as TYPE-MISMATCH -- 23
        # of them across the suite, from this one word.
        v = self.expr(rest[0], indent) if rest else "TRUE"
        return "_ret(%s, %s)" % (v, self.tags[-1])

    def again(self, rest):
        if len(rest) == 1:
            tag = self._act_tag(rest[0])
            if tag is not None:
                return "_again(%s)" % tag
            # same as return_: `<AGAIN .THIS-LEVEL>` to an interpreted
            # frame's activation (edit.mud's CTRL-F-HANDLER, IRERROR)
            if isinstance(rest[0], T.Form):
                return "_xagn(interp, %s)" % self.expr(rest[0], 1)
        if not self.tags:
            raise Unsupported("AGAIN outside a compiled PROG/REPEAT")
        if rest:
            if len(rest) != 1:
                raise Unsupported("AGAIN of %d objects" % len(rest))
            tag = self._act_tag(rest[0])
            if tag is None:
                raise Unsupported("AGAIN with an explicit activation")
            return "_again(%s)" % tag
        return "_again(%s)" % self.tags[-1]

    def arglist(self, rest, indent):
        """(argument-list expression, the per-argument expressions or None).

        A SEGMENT among the arguments splices, so the count is only known at run
        time -- `<LIST !.L>` applies LIST to the ELEMENTS of .L.  Same rule as a
        literal's elements, and the same shared helper.  In that case there are
        no separable per-argument expressions and the second value is None.

        **Compiling an argument EMITS its side effects**, so it must happen
        exactly once.  This returns the pieces for the caller to reuse; asking
        for them again would run `<SET X ...>` in argument position twice, which
        is precisely the bug that made mdllib's COB loop forever (its
        `<NOT <SET FOO <OBLIST? .FOO>>>` advanced the oblist chain two steps per
        iteration and so never reached the ROOT that ends it)."""
        if any(getattr(a, "type_name", None) == "SEGMENT" for a in rest):
            parts = []
            for a in rest:
                if getattr(a, "type_name", None) == "SEGMENT":
                    parts.append("(True, %s)" % self.segment(a, indent))
                else:
                    parts.append("(False, %s)" % self.expr(a, indent))
            return "_splice([%s])" % ", ".join(parts), None
        # LEFT TO RIGHT, AND MADE TO STAY THAT WAY.  Compiling an argument
        # EMITS its statements immediately, while its VALUE is a string spliced
        # into the call line further down.  So an argument that needs a
        # statement runs BEFORE an earlier argument whose value is still inline
        # -- the evaluation order MDL guarantees, reversed.  varana's DOREG is
        # the case that found it:
        #
        #   <PUT <SET SYM <1 .BST>> ,CODE-SYM <SET COD <ABS <CODE-SYM .SYM>>>>
        #
        # compiled the third argument's `L_COD = ...` above the first
        # argument's <SET SYM>, so COD was computed from a SYM not yet set.
        # Minimal:
        #
        #   <PROG ((S <>) (C 0)) #DECL ((S) <SPECIAL ANY> (C) FIX)
        #     <VECTOR <SET S <1 .L>> "x" <SET C .S>> .C>
        #
        # answers 7 interpreted and raises TYPE-MISMATCH compiled.
        #
        # The rule: once ANY argument has emitted a statement, every argument
        # BEFORE it must already have been evaluated.  We cannot know in
        # advance which will, so force each non-trivial argument into a
        # temporary as it is generated.  A constant, a local or an existing
        # temporary is already a value and needs no temp -- that keeps the
        # common shapes (a call on locals and constants) exactly as before.
        args = []
        for a in rest:
            e = self.expr(a, indent)
            if len(rest) > 1 and not _is_pure_ref(e):
                t = self.name()
                self.emit(indent, "%s = %s" % (t, e))
                e = t
            args.append(e)
        return "[%s]" % ", ".join(args), args

    # SUBRs that address a variable BY NAME through the interpreter's binding
    # stacks.  A compiled local is a Python local and is on no such stack, so
    # handing one of these the ATOM of a local we bind answers about the wrong
    # binding (or none): <ASSIGNED? X> says #FALSE where interpreted it says T.
    # Same doctrine as the FUNCTION-literal rule -- refuse, do not diverge.
    _BINDING_SUBRS = _VAR_SUBRS + ("GDECL", "SPECIAL", "UNSPECIAL")

    def _closed(self, obj, hide_lprog=False):
        """True if evaluating *obj* interpreted, here, would see everything it
        needs -- i.e. it names no local this compiled FUNCTION binds.

        Conservative on purpose.  Any `.X` / `<SET X ..>` / `<SETLOC X ..>` /
        `<UNASSIGN X>` naming an in-scope local disqualifies it, as does any
        RETURN/AGAIN/GO, which would be a control transfer aimed at an
        activation the interpreter cannot see (a compiled PROG publishes none).

        A callee that reads its caller's local DYNAMICALLY is still not seen --
        but that is the UNSPECIAL-locals divergence that already applies to
        every compiled call (ch5), not a new exposure introduced here."""
        if isinstance(obj, T.Atom):
            return True
        items = getattr(obj, "items", None)
        if items is None:
            return True
        if isinstance(obj, T.Form) and items and isinstance(items[0], T.Atom):
            op = items[0].name
            if op == "GO":
                self._closed_why = "transfers control (GO) into a body it cannot see"
                return False
            if op in ("RETURN", "AGAIN"):
                # Which transfers an INTERPRETED literal can make safely:
                #
                # * one naming a PUBLISHED activation (_pubact binds a REAL
                #   ACTIVATION under the name; the wrapper catches the
                #   interpreter's transfer) -- FEATURE?'s `<RETURN T .F>`;
                # * one naming anything ELSE the interpreter can resolve -- a
                #   promoted local holding an activation, or a FREE name
                #   another (interpreted) frame bound; the transfer unwinds
                #   through us as an exception, exactly as era-compiled
                #   frames are unwound through;
                # * a BARE transfer, inside a FUNCTION LITERAL ONLY, with
                #   hide_lprog: MEASURED, a FUNCTION application hides LPROG
                #   (`<PROG () <MAPF <> <FUNCTION (X) <RETURN 99>> ...>>` is
                #   NOT-IN-PROG interpreted even with the PROG right there),
                #   so a literal's bare transfer resolves inside the
                #   literal's OWN PROGs or errors -- identically whether WE
                #   compiled or not.  critic.mud's BAD-DECL? is the shape.
                #
                # What still refuses: a bare transfer in a QUOTEd form (EVAL
                # hides nothing, so interpreted-us would supply an LPROG we
                # do not), and a target naming an UNPUBLISHED compiled
                # activation (an inner PROG's tag has no runtime binding).
                tgt = None
                if op == "RETURN" and len(items) == 3:
                    tgt = items[2]
                elif op == "AGAIN" and len(items) == 2:
                    tgt = items[1]
                if tgt is None:
                    if not hide_lprog:
                        self._closed_why = (
                            "transfers control (%s) to an activation compiled code "
                            "does not publish" % op
                        )
                        return False
                else:
                    titems = getattr(tgt, "items", None)
                    if (
                        isinstance(tgt, T.Form)
                        and titems
                        and len(titems) == 2
                        and isinstance(titems[0], T.Atom)
                        and titems[0].name == "LVAL"
                        and isinstance(titems[1], T.Atom)
                        and titems[1].name in self.act_names
                        and titems[1].name not in self.published_acts
                    ):
                        self._closed_why = (
                            "transfers control (%s) to an activation compiled code "
                            "does not publish" % op
                        )
                        return False
                # the target and value still scan below, so an UNSPECIAL
                # local read anywhere in them refuses through the LVAL rule
            if (
                op in ("LVAL", "SET", "SETLOC", "UNASSIGN")
                and len(items) > 1
                and isinstance(items[1], T.Atom)
            ):
                # a SPECIAL local IS on the control stack, so an interpreted
                # sub-form or a FUNCTION literal can see it -- that is what
                # declaring it SPECIAL is FOR
                if not self.is_special(items[1].name) and self.lookup(items[1].name) is not None:
                    self._closed_why = "reads this function's local %s" % items[1].name
                    return False
            if op == "FUNCTION":
                # entering a nested literal: applying it hides LPROG, so its
                # bare transfers are its own business from here down
                hide_lprog = True
        return all(self._closed(it, hide_lprog) for it in items)

    def call(self, op, rest, indent, form=None, oblist=None):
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
        if op in self._BINDING_SUBRS:
            for a in rest:
                if (
                    isinstance(a, T.Atom)
                    and not self.is_special(a.name)
                    and self.lookup(a.name) is not None
                ):
                    raise Unsupported("%s of a local this function binds" % op)
        cur = self.interp.gvals.get((op, oblist)) if self.interp else None
        if getattr(cur, "type_name", None) == "MACRO":
            # ch17.2: a MACRO is a COMPILE-TIME device.  Interpreted, the call
            # expands and the expansion is evaluated; compiling it as an
            # ordinary application calls the macro with EVALUATED arguments
            # and leaves the expansion unevaluated, which is not the same
            # program.  LUP's LENHACK is the case that found it -- a DEFMAC
            # with quoted parameters that reads and writes a length field, so
            # compiled GC-ALLOC never wrote the field back and LIB-GC rebuilt
            # the 1976 library wrong (302 packages / 2491 entries became
            # 368 / 1009) without erroring anywhere.
            #
            # So expand here and compile the expansion, which is what the era
            # compiler does with a macro too.
            from . import eval as _ev

            try:
                expansion = _ev._expand_macro(self.interp, cur, list(rest), form)
            except Exception as e:
                raise Unsupported("expanding the MACRO %s: %s" % (op, e))
            return self.expr(expansion, indent)
        if getattr(cur, "type_name", None) == "FUNCTION":
            need = _wants_unevaluated(cur)
            if need is not None:
                raise Unsupported("call to %s, which takes %s" % (op, need))
        if getattr(cur, "type_name", None) == "FSUBR":
            # ...unless the whole FORM is CLOSED over this function's locals,
            # in which case the interpreter can evaluate the original form in
            # place.  An FSUBR evaluates its arguments itself, in the caller's
            # environment; the only thing a compiled caller fails to provide is
            # its own locals, so a form that mentions none of them evaluates
            # identically interpreted.  That is the general rule, not a special
            # case: it is what lets 1977 Zork's TELL -- an FSUBR, and by far the
            # commonest call in the game -- compile at all.
            #
            # Slower than compiled code, but CORRECT, and it inherits the era
            # frame shape, resumability and every FSUBR's own semantics rather
            # than reimplementing them.
            if form is not None and self._closed(form):
                return "_evalform(interp, %s)" % self.k(form)
            raise Unsupported("call to the FSUBR %s" % op)
        argexpr, args = self.arglist(rest, indent)
        if args is None:  # a spliced argument list
            return "_call(interp, _gv(interp, %r, %r), %s)" % (op, oblist, argexpr)
        if len(args) == 2 and op in _INLINE2 and oblist is None:
            # OPEN CODED, and therefore NOT late bound for the case it answers
            # itself: with two FIXes in range, a redefined + is not seen (999
            # interpreted, 3 compiled -- measured, not assumed).  That is what
            # the era compiler does too, emitting an ADD instruction rather
            # than a call, so it is era-correct; it is also a real
            # compiled-vs-interpreted difference and is tested as one.
            return "%s(interp, %s, %s)" % (_INLINE2[op], args[0], args[1])
        head_atom = form.items[0] if form is not None and form.items else None
        if isinstance(head_atom, T.Atom) and head_atom.name == op:
            # carry the ATOM, so a later <ENTRY> that re-homes it is followed
            return "_call(interp, _gvat(interp, %s), [%s])" % (self.k(head_atom), ", ".join(args))
        return "_call(interp, _gv(interp, %r, %r), [%s])" % (op, oblist, ", ".join(args))


def _pyname(mdl_name):
    """An MDL ATOM pname as a Python identifier fragment.

    Accepts the ATOM as well as its pname: eval._param_parts hands back the
    ATOM now (its OBLIST is part of its identity -- see env._lkey), and the
    generated Python only ever wanted the spelling.
    """
    mdl_name = getattr(mdl_name, "name", mdl_name)
    return "".join(c if c.isalnum() else "_" for c in mdl_name)


_PURE_REF = __import__("re").compile(r"^(?:K\[\d+\]|L_[A-Za-z0-9_]+|_t\d+|FALSE|UNASSIGNED|None)$")


def _is_pure_ref(expr):
    """Is this generated expression already a VALUE -- no side effect, no read
    whose timing matters?  Constants, compiled locals and temporaries are; a
    call, a _setfree or an _lvfree is not."""
    return bool(_PURE_REF.match(expr.strip()))


class _ArgSpec:
    """A FUNCTION's argument list, split by mode.

    `required` is a list of names; `optional` and `aux` are (name, default)
    pairs where a default of None means the parameter is BOUND BUT UNASSIGNED
    -- `eval.py`'s `push(name, _eval_param_init(...) if pay is not None else
    UNASSIGNED)`.  That distinction is not cosmetic: binding a bare "AUX"
    variable to #FALSE instead would make `<ASSIGNED? X>` answer T and turn an
    UNASSIGNED-VARIABLE error into a silently wrong value."""

    def __init__(self):
        self.required, self.optional, self.aux = [], [], []
        self.tuple_name = None  # "TUPLE": the rest, as a TUPLE
        # 9.8: `"NAME" ACT` (or its alias `"ACT"`) in the argument list names
        # this FUNCTION's own activation.  It is the SAME feature as the
        # <FUNCTION ACT (args) ...> spelling, which arrives as fn.actname, so
        # it feeds the same machinery rather than a second one.  Not a value
        # parameter: it takes no argument and is not in `names`.
        self.act_name = None
        self.act_atom = None
        # pname -> the key its LOCAL cell lives under (env._lkey).  The
        # compiler works in pnames because they become Python identifiers,
        # but a SPECIAL is bound on the INTERPRETER's stack and has to land
        # in the cell the interpreter reads: `LIFE!-IMAPA`, not `LIFE`.
        self.keys = {}

    @property
    def names(self):
        return (
            list(self.required)
            + [n for n, _ in self.optional]
            + ([self.tuple_name] if self.tuple_name else [])
            + [n for n, _ in self.aux]
        )


def _wants_unevaluated(fn):
    """Does this callee need its arguments UNEVALUATED?

    A `"ARGS"` parameter takes the caller's argument list itself -- sharing
    the caller's FORM, which is how `<PUT .A 1 99>` rewrites the call site --
    and a QUOTEd parameter takes its form.  Compiled code has neither to give:
    it calls with evaluated arguments, and the era answers
    MEANINGLESS-PARAMETER-DECLARATION for exactly that (measured: `<APPLY
    <FUNCTION ("ARGS" A) .A> 1 2>`).

    So a FUNCTION that calls one of these cannot be compiled, for the same
    reason a call to an FSUBR cannot: the caller would have to hand over
    something it no longer has.
    """
    from .eval import _param_parts  # module-local there, as in _params

    spec = getattr(fn, "arglist", None)
    for a in getattr(spec, "items", []):
        if isinstance(a, T.String) and a.value in ("ARGS", "CALL"):
            return a.value
        try:
            _n, _d, quoted = _param_parts(a)
        except MDLError:
            continue  # not a parameter shape we know
        if quoted:
            return "a QUOTEd parameter"
    return None


def _params(arglist):
    """Parse an argument list, or Unsupported for a mode not yet compiled.

    The marker names and their aliases are the INTERPRETER's tables
    (`eval._MARKERS`, `eval._MARKER_ALIAS`) and each parameter is split by the
    interpreter's own `_param_parts`, so "OPT"/"EXTRA" and the `(X init)` form
    cannot drift between the two implementations.

    Still refused: "ARGS"/"TUPLE"/"CALL"/"BIND"/"NAME" (they change how the
    arguments ARRIVE, or hand out an ENVIRONMENT that a Python local cannot be
    a member of) and QUOTEd parameters (they need the unevaluated form, which a
    compiled caller no longer has)."""
    from .eval import _MARKER_ALIAS, _MARKERS, _param_parts

    spec = _ArgSpec()
    mode = "required"
    for a in getattr(arglist, "items", []):
        # the markers are STRINGS in the argument list, not ATOMs (9.2)
        if isinstance(a, T.String):
            if a.value not in _MARKERS:
                raise Unsupported('argument-list marker "%s"' % a.value)
            m = _MARKER_ALIAS.get(a.value, a.value)
            if m not in ("OPTIONAL", "AUX", "TUPLE", "NAME"):
                raise Unsupported('argument-list marker "%s"' % a.value)
            mode = m
            continue
        if mode == "NAME":
            # the ATOM after "NAME"/"ACT" is the activation, not a parameter
            if not isinstance(a, T.Atom):
                raise Unsupported('a "NAME" activation that is not an ATOM')
            if spec.act_name is not None:
                raise Unsupported('a second "NAME" activation')
            spec.act_atom, spec.act_name = a, a.name
            mode = "required"  # 9.8: ordinary parameters may follow
            continue
        try:
            name, default, quoted = _param_parts(a)
        except MDLError:
            raise Unsupported("parameter of type %s" % _typename(a))
        # _param_parts hands back the ATOM (its oblist is part of its identity,
        # env._lkey); the compiler works in PNAMES -- they become Python
        # identifiers and dict keys here.  KNOWN GAP: a SPECIAL bound by
        # compiled code therefore keys on the bare pname, so compiled code
        # inside a PACKAGE would bind a different cell from the one the
        # interpreter reads -- so the KEY is recorded here, while the ATOM is
        # still in hand, and the SPECIAL bind emits it (see _pushb below).
        from .env import _lkey

        _key = _lkey(name)
        name = getattr(name, "name", name)
        spec.keys[name] = _key
        if quoted:
            raise Unsupported("a QUOTEd parameter")
        if default is not None and _is_tuple_init(default):
            # TUPLE/ITUPLE are DUMMY SUBRs that mean something only while an
            # aux list is being bound (eval._eval_param_init); compiling one as
            # an ordinary call would reach the dummy and error NOT-IN-AUX-LIST
            raise Unsupported("a TUPLE/ITUPLE initialiser")
        if mode == "TUPLE":
            if default is not None or spec.tuple_name is not None:
                raise Unsupported('a "TUPLE" parameter with an initialiser')
            spec.tuple_name = name
            mode = "required"  # 9.2: only AUX may follow
            continue
        if mode == "required":
            if default is not None:
                raise Unsupported("a required parameter with an initialiser")
            spec.required.append(name)
        elif mode == "OPTIONAL":
            spec.optional.append((name, default))
        else:
            spec.aux.append((name, default))
    return spec


def _is_tuple_init(form):
    return (
        isinstance(form, T.Form)
        and form.items
        and isinstance(form.items[0], T.Atom)
        and form.items[0].name in ("TUPLE", "ITUPLE")
    )


def _typename(obj):
    """An MDL TYPE name for a diagnostic, never a Python repr: an address in a
    refusal message tells the reader nothing and differs run to run."""
    ty = getattr(obj, "type_name", None)
    if ty:
        return str(ty)
    return type(obj).__name__.upper()


def python_source(interp, fn, name="PYCOMP"):
    """A `Source` for FUNCTION *fn*, or raise Unsupported."""
    if not isinstance(fn, T.Function):
        kept = getattr(fn, "_pycomp_fn", None)  # an RSUBR the DEFINE hook made
        if isinstance(kept, T.Function):
            fn = kept
        else:
            raise Unsupported("not a FUNCTION")
    spec = _params(fn.arglist)
    params = spec.names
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
    # `<FUNCTION ACT (args) ...>` puts the activation on the FUNCTION;
    # `(... "NAME" ACT)` puts it in the argument list.  Same activation.
    fn_act = getattr(fn, "actname", None) or spec.act_name
    g = _Gen([], interp)
    g.decl_scopes[0] = decls  # the FUNCTION's own #DECL, outermost
    for b in body:
        _dyn_names(b, g.dyn_names)
    # ...and the ARGLIST: grload.mud's GROUP-DUMP has `<ASSIGNED? NM>` inside
    # a later AUX initialiser -- `(NAM <COND (<ASSIGNED? NM> .NM) ...>)` --
    # which is as much a read of NM's BINDING as one in the body
    _dyn_names(fn.arglist, g.dyn_names)
    # OUTCHAN and INCHAN are read IMPLICITLY by the I/O SUBRs -- <PRINC x>
    # with no channel writes to `,OUTCHAN`, <READ> reads `,INCHAN` -- so a
    # FUNCTION that BINDS one is redirecting every unqualified read or write
    # in its dynamic extent.  No form NAMES them, so _dyn_names cannot see
    # them, and left UNSPECIAL the compiled body writes to the AMBIENT
    # channel instead of the one it bound.
    #
    # libmud's WRITE-PACKAGE is exactly this: it takes OUTCHAN as a parameter
    # and PRINCs the package definition into it.  Compiled without this, it
    # ran to completion and wrote NOTHING to the library -- an empty file and
    # a later <USE> answering PACKAGE NOT-FOUND, with no error anywhere near
    # the cause.
    g.dyn_names.update(n for n in spec.names if n in ("OUTCHAN", "INCHAN"))
    nreq, nopt = len(spec.required), len(spec.optional)
    # 9.2: too few is an error; too many is an error too (primit.mcr310's TMA
    # -- surplus arguments are NOT silently dropped) once OPTIONAL has absorbed
    # what it can.
    if spec.tuple_name:
        # a "TUPLE" absorbs everything left, so there is no upper bound
        g.emit(1, "if len(args) < %d:" % nreq)
    elif nopt:
        g.emit(1, "if len(args) < %d or len(args) > %d:" % (nreq, nreq + nopt))
    else:
        g.emit(1, "if len(args) != %d:" % nreq)
    g.emit(2, "raise _arity(%r, len(args), %d)" % (name, nreq))
    g.emit(1, "_intgo(interp)")  # INTGO after the prologue, as the era emits
    # ...and record it, so the dispatcher can refuse the call BEFORE entering
    # the body.  It has to: the era blames the APPLIER for an arity error --
    # EVAL when a FORM was being evaluated, APPLY otherwise -- and a compiled
    # prologue cannot know which path reached it.  Interpreted, that naming
    # comes from eval._dispatch_error; compiled, it used to name the function
    # and carry no era arguments at all.
    g.arity = (nreq, None if spec.tuple_name else nreq + nopt)
    # Bind IN ORDER, and push each SPECIAL AS ITS PARAMETER IS BOUND -- the
    # interpreter's own sequential order (9.2's `binds` loop).  The pushes
    # used to happen after ALL the initialisers, which broke any later
    # initialiser that reads an earlier SPECIAL through the interpreter:
    # edit.mud's EDIT has `(WHERE <LLOC EDIT-ITEM>)` with EDIT-ITEM DECLared
    # SPECIAL two entries up, and coding.mud's FILE-ASSEMBLE probes
    # `<ASSIGNED? OUTFIL>` in a later default.  With the push deferred,
    # is_special was FALSE while those initialisers compiled and the whole
    # FUNCTION refused (or, promoted-but-unpushed, would have read a binding
    # that did not exist yet).
    specials = [n for n in spec.names if _is_special(decls.get(n)) or n in g.dyn_names]
    special_set = set(specials)
    pushed = []

    def _bind_special(p):
        if p in special_set:
            g.emit(
                1,
                "_b_%s = _pushb(interp, %r, L_%s)" % (_pyname(p), spec.keys.get(p, p), _pyname(p)),
            )
            g.special_scopes[0].add(p)
            pushed.append(p)

    scope = g.scopes[0]
    for i, p in enumerate(spec.required):
        g.emit(1, "L_%s = args[%d]" % (_pyname(p), i))
        scope[p] = "L_%s" % _pyname(p)
        _bind_special(p)
    for j, (p, default) in enumerate(spec.optional):
        py = "L_%s" % _pyname(p)
        g.emit(1, "if len(args) > %d:" % (nreq + j))
        g.emit(2, "%s = args[%d]" % (py, nreq + j))
        g.emit(1, "else:")
        if default is None:
            g.emit(2, "%s = UNASSIGNED" % py)
            g.unassignable.add(py)
        else:
            v = g.expr(default, 2)
            g.emit(2, "%s = %s" % (py, v))
        scope[p] = py
        _bind_special(p)
    if spec.tuple_name:
        py = "L_%s" % _pyname(spec.tuple_name)
        g.emit(1, "_act = _activation()")
        g.emit(1, "_tsp = interp.__dict__.get('_tuple_sp', 0)")
        g.emit(1, "%s = _mktuple(interp, args[%d:], _act)" % (py, nreq + nopt))
        scope[spec.tuple_name] = py
        _bind_special(spec.tuple_name)
    for p, default in spec.aux:
        py = "L_%s" % _pyname(p)
        if default is None:
            g.emit(1, "%s = UNASSIGNED" % py)
            g.unassignable.add(py)
        else:
            v = g.expr(default, 1)
            g.emit(1, "%s = %s" % (py, v))
        scope[p] = py
        _bind_special(p)
    specials = pushed  # the finally pops what was actually pushed, in reverse
    if decls:
        # every BOUND name is checked, not just the arguments -- decl.check_args
        # walks `bound_names`, which includes AUX -- and an UNASSIGNED one is
        # skipped there (`interp.assigned(name)`), so it is skipped here too.
        pairs = ", ".join("(%r, L_%s)" % (p, _pyname(p)) for p in spec.names)
        g.emit(
            1, "_decl_args(interp, DECLS, (%s%s))" % (pairs, "," if len(spec.names) == 1 else "")
        )
    # A "TUPLE" parameter is a view of tuple-stack words, so the body runs
    # under a try/finally that pops the stack pointer and marks the TUPLE's
    # activation dead -- 9.2.1's lifetime, which is what makes <LEGAL? .T>
    # answer #FALSE afterwards.  Only emitted when there IS such a parameter.
    if specials:
        g.emit(1, "_dpushed = _pushdecl(interp, DECLS)")
    # PUBLISH the FUNCTION's activation when interpreted code needs to see it:
    # a FUNCTION literal (applied later, by MAPF, in the INTERPRETER) doing
    # `<RETURN T .F>` needs `.F` to resolve to a REAL ACTIVATION and needs the
    # interpreter's own ReturnTransfer to land here.  fn_act in dyn_names is
    # exactly "a literal or quoted form reads it".  FEATURE? is the shape, and
    # 11 MDLLIB FUNCTIONs refused on it.
    pub_act = bool(fn_act) and fn_act in g.dyn_names
    if fn_act and not pub_act:
        # ... or the compiled body itself reads `.F` as a VALUE -- handing the
        # activation to a callee (`<THROWER .H>`, mend.mud's SCANNER/MEND1
        # shapes).  The callee is interpreted, so the same real ACTIVATION
        # serves; compiled <RETURN v .F> sites still resolve statically to
        # the tag and never touch the binding.
        used = set()
        for b in body:
            _names_used(b, used)
        pub_act = fn_act in used
        if pub_act:
            g.published_acts.add(fn_act)
    if pub_act:
        g.published_acts.add(fn_act)
        g.emit(
            1,
            "_fnact, _bact = _pubact(interp, %s)"
            % g.k(getattr(fn, "actatom", None) or spec.act_atom or T.Atom(fn_act)),
        )
    needs_fin = spec.tuple_name or specials or pub_act
    bi = 2 if needs_fin else 1
    if needs_fin:
        g.emit(1, "try:")
    want_act = bool(fn_act)
    if want_act:
        g.emit(bi, "%s = object()          # this FUNCTION's activation" % _FN_TAG)
        g.emit(bi, "while True:")
        g.emit(bi + 1, "try:")
        g.act_names[fn_act] = _FN_TAG
        bi += 2
    for b in body[:-1]:
        v = g.expr(b, bi)
        g.emit(bi, v if v.startswith("_t") else "_ = %s" % v)
    last = g.expr(body[-1], bi)
    if decls:
        g.emit(bi, "return _decl_value(interp, DECLS, %s)" % last)
    else:
        g.emit(bi, "return %s" % last)
    if want_act:
        bi -= 2
        g.emit(bi + 1, "except _Return as _r:")
        g.emit(bi + 2, "if _r.tag is not %s:" % _FN_TAG)
        g.emit(bi + 3, "raise")
        if decls:
            g.emit(bi + 2, "return _decl_value(interp, DECLS, _r.value)")
        else:
            g.emit(bi + 2, "return _r.value")
        g.emit(bi + 1, "except _Again as _a:")
        g.emit(bi + 2, "if _a.tag is not %s:" % _FN_TAG)
        g.emit(bi + 3, "raise")
        g.emit(bi + 2, "continue")
        if pub_act:
            # the INTERPRETER's transfers, from a literal applied over there
            g.emit(bi + 1, "except _RT as _r:")
            g.emit(bi + 2, "if _r.activation is not _fnact:")
            g.emit(bi + 3, "raise")
            if decls:
                g.emit(bi + 2, "return _decl_value(interp, DECLS, _r.value)")
            else:
                g.emit(bi + 2, "return _r.value")
            g.emit(bi + 1, "except _AT as _a:")
            g.emit(bi + 2, "if _a.activation is not _fnact:")
            g.emit(bi + 3, "raise")
            g.emit(bi + 2, "continue")
    if needs_fin:
        g.emit(1, "finally:")
        if pub_act:
            # pushed LAST, popped FIRST -- and dead, so a stored `.F` cannot
            # be returned-to after this call, as with the interpreter's own
            g.emit(2, "_fnact.dead = True")
            g.emit(2, "_popb(interp, %r, _bact)" % _actkey(fn))
        if spec.tuple_name:
            g.emit(2, "_act.dead = True")
            g.emit(2, "interp._tuple_sp = _tsp")
        for n in reversed(specials):  # unwind in reverse binding order
            g.emit(2, "_popb(interp, %r, _b_%s)" % (spec.keys.get(n, n), _pyname(n)))
        if specials:
            g.emit(2, "_popdecl(interp, _dpushed)")
    src = "def _compiled(interp, args):\n" + "\n".join(g.lines) + "\n"
    return Source(src, g.consts, params, decls, g.decl_tables, getattr(g, "arity", None))


def _arity(name, got, want):
    return MDLError(
        "TOO-FEW-ARGUMENTS-SUPPLIED" if got < want else "TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom(name)
    )


def _intgo(interp):
    """The era compiler's `INTGO`: poll interrupts at a well-defined point.

    MDL delivers an interrupt "at well-defined points" (ch21.7.1), and the
    interpreter's are inside `evaluate`.  Compiled code does not go through
    `evaluate` for its own control flow, so a compiled REPEAT is a Python
    `while` that never yields -- an armed timer or an IPC message waits until
    the loop finishes, which for a busy computation is forever.

    The era compiler had the same problem and the same answer: disassembling
    MIT's own compiled UNRELATE shows `<INTGO>` immediately after the
    prologue and again at the top of its loop.  This emits it in both places.
    """
    # Interpreter.__init__ sets _int_armed and _int_tick, so this is a plain
    # attribute read on the common (unarmed) path -- getattr-with-default
    # here cost ~0.35 us on EVERY compiled call, and the deferred import ran
    # inside the armed branch each time (2026-08-29).
    if interp._int_armed:
        global _EV
        _ev = _EV
        if _ev is None:
            from . import eval as _ev

            _EV = _ev
        interp._int_tick = interp._int_tick + 1
        if not (interp._int_tick & 63) and _ev._int_poll is not None:
            _ev._int_poll(interp)


def _evalform(interp, form):
    """Interpret one FORM in place -- the compiler's fallback for a sub-form it
    cannot compile but has PROVEN independent of this function's locals."""
    from . import eval as _ev

    return _ev.evaluate(interp, form)


def _mktuple(interp, vals, act):
    """A "TUPLE" parameter's value, through the interpreter's own
    `eval._stack_tuple` -- so 9.2.1's storage rule is shared rather than
    reimplemented: the TUPLE is a VIEW of tuple-stack words, and one that
    outlives its frame reads whatever later frames put there.

    `act` is the Activation the TUPLE belongs to; marking it dead on exit is
    what makes <LEGAL? .T> answer #FALSE afterwards, as it does interpreted."""
    from .eval import _stack_tuple

    t = _stack_tuple(interp, list(vals))
    t._activation = act
    t._param_tuple = True
    return t


def _pubact(interp, atom):
    """Publish a FUNCTION's named activation: a REAL Activation, bound on the
    interpreter's stack under the activation atom's own key, exactly as
    `_apply_function` binds one for an interpreted FUNCTION.  An interpreted
    literal's `<RETURN v .F>` then resolves `.F` to it and raises the
    interpreter's ReturnTransfer, which the compiled wrapper catches."""
    from .env import _lkey
    from .eval import Activation, _act_obj

    act = Activation(getattr(atom, "name", str(atom)))
    act._actatom = atom if isinstance(atom, T.Atom) else None
    bid = interp.bind(_lkey(atom) if isinstance(atom, T.Atom) else str(atom), _act_obj(act))
    return act, bid


def _actkey(fn):
    """The binding key of *fn*'s activation atom (env._lkey), for the _popb."""
    from .env import _lkey

    a = getattr(fn, "actatom", None)
    return _lkey(a) if a is not None else getattr(fn, "actname", None)


def _activation():
    """A bare Activation, only so a "TUPLE" parameter has something to die
    with.  Compiled code publishes no PROG activation (round 50), and this one
    is not published either -- it is a lifetime marker, not a transfer target."""
    from .eval import Activation

    return Activation(None)


_MISSING = object()
_FN_TAG = "_fact"  # the generated name of a FUNCTION's own activation tag


def _dyn_names(obj, out):
    """Collect every name a FUNCTION literal or QUOTEd form inside *obj* reads
    or sets -- i.e. every local of ours that must be visible to the INTERPRETER
    when that literal is applied or EVALed later.

    ch5 makes an UNSPECIAL local a Python local, which the interpreter cannot
    see; a `.X` inside a FUNCTION literal is resolved dynamically at APPLY
    time, so such a local is exactly the case that would read the wrong binding
    or none.  Naming them here lets the binder declare them SPECIAL instead --
    the era's own remedy, and the thing an era programmer wrote `<SPECIAL X>`
    for -- rather than refusing the whole FUNCTION.

    Deliberately name-based and scope-blind: over-promotion costs a stack bind
    and never an answer, since a SPECIAL local behaves as the INTERPRETER's
    would.  Under-promotion would be a wrong answer, so err the other way."""
    items = getattr(obj, "items", None)
    if items is None:
        return
    if isinstance(obj, T.Form) and items and isinstance(items[0], T.Atom):
        if items[0].name in ("FUNCTION", "QUOTE"):
            _names_used(obj, out)
            return
        if items[0].name == "SET" and len(items) > 3 and isinstance(items[1], T.Atom):
            out.add(items[1].name)  # <SET X v env> resolves X in the interpreter too
        if items[0].name == "LVAL" and len(items) > 2 and isinstance(items[1], T.Atom):
            # <LVAL X env> resolves X in the INTERPRETER, so if X is one of
            # our locals it has to be on the stack -- same reason as a binding
            # SUBR's argument, below
            out.add(items[1].name)
        if items[0].name in _VAR_SUBRS:
            # <ASSIGNED? X> reads X's BINDING, so X has to be on the stack --
            # the ATOM arguments only; a computed one is a run-time lookup that
            # this cannot see and does not claim to
            for a in items[1:]:
                if isinstance(a, T.Atom):
                    out.add(a.name)
    if isinstance(obj, T.Form) and items and not isinstance(items[0], (T.Atom, T.Fix)):
        # a COMPUTED-HEAD call: the argument forms are evaluated by the
        # INTERPRETER (see the emission in form()), so a local they name must
        # be on the stack -- the head expression stays ours and needs nothing
        for a in items[1:]:
            _names_used(a, out)
        _dyn_names(items[0], out)  # the head's SUBFORMS may hide more
        return
    if not isinstance(obj, T.Form) and getattr(obj, "type_name", None) not in (
        None,
        "LIST",
        "VECTOR",
        "UVECTOR",
    ):
        # a RETYPED structure literal: 7.5 lets its TYPE carry an EVALTYPE that
        # evaluates the ELEMENTS, and that evaluation happens in the
        # interpreter, so anything it names has to be visible there too
        _names_used(obj, out)
        return
    for it in items:
        _dyn_names(it, out)


def _names_used(obj, out):
    """Every ATOM whose BINDING *obj* would read when the interpreter
    evaluates it: LVAL/SET/SETLOC/UNASSIGN positions, and the arguments of
    the binding SUBRs (_VAR_SUBRS -- ASSIGNED?, LLOC, ...).

    The second class was MISSING: grload.mud's GROUP-DUMP has `<ASSIGNED? NM>`
    inside a FUNCTION literal, `_dyn_names` routed the literal here, this
    never collected NM, NM stayed a Python local, and the literal's
    interpreted ASSIGNED? would have answered about a binding that does not
    exist.  The refusal that caught it blamed the wrong thing ("a binding
    SUBR on our local" names the COMPILED case), but it did refuse."""
    items = getattr(obj, "items", None)
    if items is None:
        return
    if isinstance(obj, T.Form) and items and isinstance(items[0], T.Atom):
        if (
            items[0].name in ("LVAL", "SET", "SETLOC", "UNASSIGN")
            and len(items) > 1
            and isinstance(items[1], T.Atom)
        ):
            out.add(items[1].name)
        if items[0].name in _VAR_SUBRS:
            for a in items[1:]:
                if isinstance(a, T.Atom):
                    out.add(a.name)
    for it in items:
        _names_used(it, out)


def _is_special(pat):
    """True if a #DECL Pattern wraps its type in <SPECIAL ...>."""
    return (
        isinstance(pat, T.Form)
        and pat.items
        and isinstance(pat.items[0], T.Atom)
        and pat.items[0].name == "SPECIAL"
    )


def _pushb(interp, name, value):
    """Bind a SPECIAL local on the interpreter's control stack.

    ch5: "SPECIAL variables are bound on the control stack, just as all
    variables are in interpreted code" -- which is what makes them visible to a
    callee, an FSUBR argument or a FUNCTION literal.  An UNSPECIAL local stays a
    Python local and is visible only here.

    Not optional for real library code: mdllib's purity.mud DECLares
    `(CHN) <SPECIAL <OR CHANNEL FALSE>>` precisely so its callees can read
    `.CHN`, and compiling CHN as a Python local made the library's own tests
    fail with "LVAL of unassigned atom: CHN"."""
    return interp.bind(name, value)


def _popb(interp, name, bid):
    interp.unbind(name, bid)  # by ID: see env.bind's docstring


def _setenv(interp, atom, value, env):
    """<SET atom value env> -- assign the binding in another ENVIRONMENT
    (9.7.1), the write half of `_lvenv` and through the SUBR for the same
    reasons."""
    from .subrs.control import s_set

    return s_set(interp, [atom, value, env])


def _lvenv(interp, atom, env):
    """<LVAL atom env> -- read the binding in another ENVIRONMENT (9.7.1).

    Through the SUBR, so the environment argument is resolved by
    `eval._env_ref` -- which is what accepts a FRAME, an ACTIVATION or a
    PROCESS (20.9) and finds the right threshold -- rather than by a second
    copy of that rule living here."""
    from .subrs.control import s_lval

    return s_lval(interp, [atom, env])


def _applyhead(interp, app, arg_forms, form):
    """A computed-head call: the head is already evaluated (by compiled code),
    the ARGUMENT FORMS are not.  `eval.apply` is exactly what `_apply_form`
    runs after evaluating a non-ATOM head, so the argument discipline --
    SUBR/FSUBR/FIX-index/APPLYTYPE -- and every banner are the interpreter's."""
    from . import eval as _ev

    return _ev.apply(interp, app, list(arg_forms.items), call_form=form)


def _xck(act):
    """The runtime half of the dynamic-transfer rule: the value must be one
    `_target` accepts EXPLICITLY (an ACTIVATION, or a machine FRAME).  For
    anything else _target falls to its LPROG path -- and LPROG is bound by
    interpreted PROGs, HIDDEN by interpreted FUNCTION application (measured),
    and neither bound nor hidden by compiled code, so following it here would
    borrow whatever LPROG the CALLER left where interpreted-us would answer
    NOT-IN-PROG.  Raise that instead."""
    if hasattr(act, "_activation") or getattr(act, "type_name", None) in ("ACTIVATION", "FRAME"):
        return act
    raise MDLError("NOT-IN-PROG")


def _xret(interp, value, act):
    """<RETURN value act> with the activation resolved at RUN TIME, through
    the interpreter's own RETURN so its validity rules and banners apply."""
    from .subrs.control import s_return

    return s_return(interp, [value, _xck(act)])


def _xagn(interp, act):
    from .subrs.control import s_again

    return s_again(interp, [_xck(act)])


def _lvatom(interp, atom):
    """<LVAL <form>> -- the ATOM is computed, so the lookup is at run time.
    Through the SUBR, so a non-ATOM gets the era's banner."""
    from .subrs.control import s_lval

    return s_lval(interp, [atom])


def _setatom(interp, atom, value):
    """<SET <form> v> -- the ATOM is computed, so the assignment happens at run
    time.  Mirror of `_lvatom`, and through the SUBR for the same reason: the
    #DECL check, SPECIAL-CHECK and the era's own banners (a non-ATOM gets
    FIRST-ARG-WRONG-TYPE) are then the interpreter's, not a second copy."""
    from .subrs.control import s_set

    return s_set(interp, [atom, value])


def _evlit(interp, obj):
    """EVAL a literal the compiler kept as a constant (7.5's retyped
    structures).  The object is fixed at compile time; what EVALuating it does
    is not -- a later <EVALTYPE> can make the same literal evaluate
    element-wise -- so the decision stays where the interpreter makes it.
    Returning the interpreter's own answer also keeps the sharing right: an
    inert literal evaluates to ITSELF, the same object each time, which is what
    interpreted code sees."""
    from . import eval as _ev

    return _ev.evaluate(interp, obj)


def _lvfree(interp, name, oblist=None):
    r"""Read a FREE variable -- one this compiled function does not bind -- from
    the interpreter's binding stack, through the SUBR so the ch21.8.9 READ
    monitor and the era's UNBOUND/UNASSIGNED banners are the interpreter's.

    The OBLIST rides along because it is part of the atom's IDENTITY
    (env._lkey): rebuilding the atom bare read a different variable, which is
    how compiled FRAMES missed the `LERR\ !-INTERRUPTS` that interpreted
    FRAMESP had just bound for it.  The default keeps recipes compiled before
    this change loadable."""
    from .subrs.control import s_lval

    return s_lval(interp, [T.Atom(name, oblist)])


def _setfree(interp, name, val, oblist=None):
    """Assign a FREE variable, through the SUBR so the active #DECL, the
    SPECIAL-CHECK path and the error banners are all the interpreter's.
    The OBLIST is the atom's identity -- see _lvfree."""
    from .subrs.control import s_set

    return s_set(interp, [T.Atom(name, oblist), val])


def _gvatom(interp, atom):
    """<GVAL <form>> -- the ATOM is computed, so the lookup is at run time.
    Goes through the SUBR's own argument check so a non-ATOM gets the banner
    the interpreter gives, rather than a Python AttributeError."""
    from .subrs.control import s_gval

    return s_gval(interp, [atom])


def _ckasn(interp, val, name):
    """Reading a BOUND BUT UNASSIGNED local -- a bare "AUX"/"OPTIONAL" variable
    before anything SETs it -- is UNASSIGNED-VARIABLE, not #FALSE.

    The error comes from the interpreter's own `_no_lval(name, bound=True)`, so
    the banner is the one `.X` gives interpreted.  Emitted only for locals that
    CAN be unassigned, so a parameter or an initialised local costs nothing."""
    if val is UNASSIGNED:
        raise interp._no_lval(name, True)
    return val


def compile_function(interp, fn, name="PYCOMP"):
    """FUNCTION -> an RSUBR whose code slot is generated Python.

    Raises `Unsupported` for anything outside the subset, so a caller can leave
    the FUNCTION interpreted -- ch5.1.1's "failures stay unchanged in the
    output"."""
    r = python_source(interp, fn, name)
    rs = rsubr_from_source(
        interp, name, r.src, r.consts, r.decls, r.decl_tables, getattr(r, "arity", None)
    )
    # keep the FUNCTION.  Under PYMDL_PYCOMPILE_ALL every DEFINE is compiled
    # on the spot, so a later <COMPILE FOO> -- or FILE-COMPILE's walk -- finds
    # an RSUBR where it needs the FUNCTION.  The harness must be transparent
    # to the compiler: carrying the source FUNCTION lets a driver see through
    # the transformation instead of refusing its own input "not a FUNCTION".
    rs._pycomp_fn = fn
    return rs


def rsubr_from_source(interp, name, src, consts, decls, decl_tables=(), arity=None):
    """Build the ch19 RSUBR from generated Python plus its constant table.

    Split out of `compile_function` so an OBJECT FILE can rebuild one: the
    generated source is text, and the constants and #DECL patterns are MDL
    objects that round-trip through `unparse`/read, so the pair is all a
    compiled FUNCTION needs to be reconstituted in another session."""
    decl_tables = list(decl_tables)
    from . import env as _env_mod

    ns = {
        "T": T,
        "K": consts,
        "_call": _call,
        "_gv": _gv,
        "_true": _true,
        "_arity": _arity,
        "FALSE": T.False_(),
        "MDLError": MDLError,
        "_ret": _ret,
        "_again": _again,
        "_Return": _Return,
        "_pubact": _pubact,
        "_xret": _xret,
        "_xagn": _xagn,
        # the INTERPRETER's transfer classes, for a published activation's
        # catch clauses (a literal's RETURN travels as one of these)
        "_RT": _env_mod.ReturnTransfer,
        "_AT": _env_mod.AgainTransfer,
        "_Again": _Again,
        "_add2": _add2,
        "_sub2": _sub2,
        "_mul2": _mul2,
        "_lt2": _lt2,
        "_gt2": _gt2,
        "_le2": _le2,
        "_ge2": _ge2,
        "_eqeq2": _eqeq2,
        "_neqeq2": _neqeq2,
        "_mkuv": _mkuv,
        "_type_p_g": _type_p_g,
        "_gvat": _gvat,
        "_intgo": _intgo,
        "_index": _index,
        "_mklist": _mklist,
        "_splice": _splice,
        "_decl_args": _decl_args,
        "_pushdecl": _pushdecl,
        "_popdecl": _popdecl,
        "_decl_value": _decl_value,
        "UNASSIGNED": UNASSIGNED,
        "_ckasn": _ckasn,
        "_evalform": _evalform,
        "DECLS": decls,
        "DT": decl_tables,
        "_gvatom": _gvatom,
        "_mktuple": _mktuple,
        "_activation": _activation,
        "_decl_set": _decl_set,
        "_evlit": _evlit,
        "_setatom": _setatom,
        "_lvenv": _lvenv,
        "_applyhead": _applyhead,
        "_setenv": _setenv,
        "_lvfree": _lvfree,
        "_setfree": _setfree,
        "_lvatom": _lvatom,
        "_pushb": _pushb,
        "_popb": _popb,
        "TRUE": _TRUE,
    }
    try:
        exec(compile(src, "<pycomp:%s>" % name, "exec"), ns)
    except SyntaxError as e:  # a generator bug, not a user's
        raise Unsupported("generated source did not compile: %s" % e)
    code = T.PyCode(name, ns["_compiled"])
    # A SAVE pickles the world, and `_compiled` is a function this call just
    # exec'd -- pickle cannot reach it by module lookup, so a SAVE taken with
    # any compiled FUNCTION alive died "Can't pickle <function _compiled>".
    # It does not have to be pickled: the generated source and the constants
    # ARE the RSUBR (that is what lets an object file carry one), so the Subr
    # travels as its recipe and is rebuilt on the way in.  This is the answer
    # for SAVE of the same question ch19 asks about GROUP-DUMP and PURIFY.
    code._pycomp_recipe = (name, src, consts, decls, decl_tables)
    if arity is not None:
        code._pycomp_arity = arity  # (min, max-or-None), see eval.apply
    rs = T.Vector([code, T.Atom(name), T.False_()]).chtype("RSUBR")
    rs._pycomp_source = src  # inspectable, like a listing
    return rs


def _rebuild_pycomp_subr(name, src, consts, decls, decl_tables):
    """Reconstitute a compiled FUNCTION's code SUBR after a RESTORE."""
    rs = rsubr_from_source(None, name, src, consts, decls, decl_tables)
    return rs.items[0]
