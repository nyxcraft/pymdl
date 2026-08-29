"""Arithmetic SUBRs: + - * / MOD MIN MAX ABS, and FIX/FLOAT coercion."""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr

_BITS = 36
_MOD = 1 << _BITS
_HALF = 1 << (_BITS - 1)


def wrap_fix(x: int) -> int:
    """Two's-complement wrap to a 36-bit signed integer (MDL FIX semantics)."""
    return ((int(x) + _HALF) % _MOD) - _HALF


def _num(o, err="arithmetic on non-number"):
    # only TYPE FIX / FLOAT are numbers: a WORD/BITS (or any other PRIMTYPE WORD
    # object) cannot be an argument to +,-,*,/ etc. -- it must be CHTYPEd to FIX
    # first (ch18.1).  WORD/BITS are T.Fix instances retyped, so check type_name.
    if isinstance(o, T.Fix) and o.type_name == "FIX":
        # read the WORD as the 36-bit machine does: a FIX made by CHTYPE
        # from an OPCODE/WORD can carry the reader's UNSIGNED octal value
        # (#OPCODE *550000000000* is negative on the PDP-10), and treating
        # it as a large positive here made the assembler's opcode sums
        # "overflow" where the era's ADD is comfortably in range
        return wrap_fix(o.value), False
    if isinstance(o, T.Float) and o.type_name == "FLOAT":
        return o.value, True
    raise MDLError(err, o)


def _result(val, is_float):
    return T.Float(val) if is_float else T.Fix(wrap_fix(val))


def _checked(interp, val, is_float):
    """Result for + - * / : when OVERFLOW is enabled (default; ch16.9), signal an
    error if a FIX result leaves the 36-bit signed range, instead of wrapping
    silently.  (Bit ops and MIN/MAX/ABS keep plain wrapping -- not in scope.)"""
    if not is_float and getattr(interp, "_overflow", True) and not (-_HALF <= val < _HALF):
        raise MDLError("ARITHMETIC-OVERFLOW", T.Fix(wrap_fix(val)))
    return _result(val, is_float)


def _f36_fold(vals, op36):
    """FLOAT arithmetic at the era's own width: every operand becomes a
    36-bit single (FIXes via f36.from_int, the era's FLOAT conversion) and
    the ops are f36's word-level FADR/FMPR/FDVR with the KA round-half-up.
    The host-double path answered one ulp low wherever the dropped half-bit
    pattern splits round-half-up from the double's round-to-even --
    <+ 0.1 0.2> printed 0.29999999 where MDL 105 itself prints 0.30000000
    (mdl105-under-apsim differential, 2026-08-29)."""
    from .. import f36

    ws = [f36.from_int(v) if not f else T.float_to_word(float(v)) for v, f in vals]
    accw = ws[0]
    for x in ws[1:]:
        accw = op36(accw, x)
    return T.Float(T.word_to_float(accw))


def _fold(interp, args, op, ident, unary=None, op36=None):
    if not args:
        return T.Fix(ident)
    vals = [_num(a) for a in args]
    if len(vals) == 1 and unary is not None:
        v, f = vals[0]
        return _checked(interp, unary(v), f)
    acc, isf = vals[0]
    for v, f in vals[1:]:
        isf = isf or f
        acc = op(acc, v)
    if isf and op36 is not None:
        return _f36_fold(vals, op36)
    return _checked(interp, acc, isf)


@subr("+")
def s_add(interp, args):
    from .. import f36

    return _fold(interp, args, lambda a, b: a + b, 0, op36=f36.fadr)


@subr("-")
def s_sub(interp, args):
    from .. import f36

    return _fold(
        interp,
        args,
        lambda a, b: a - b,
        0,
        unary=lambda v: -v,
        op36=lambda a, b: f36.fadr(a, f36._neg(b)),
    )


@subr("*")
def s_mul(interp, args):
    from .. import f36

    return _fold(interp, args, lambda a, b: a * b, 1, op36=f36.fmpr)


@subr("/")
def s_div(interp, args):
    if not args:
        return T.Fix(1)
    vals = [_num(a) for a in args]
    if len(vals) == 1:  # <// N> acts as <// 1 N> (manual 3.5)
        vals = [(1, False)] + vals
    acc, isf = vals[0]
    anyf = isf or any(f for _v, f in vals[1:])
    if anyf:
        from .. import f36

        return _f36_fold(vals, f36.fdvr)
    for v, f in vals[1:]:
        if v == 0:
            raise MDLError("division by zero")
        acc = int(acc / v)  # truncate toward zero
    return _checked(interp, acc, isf)


@subr("MOD")
def s_mod(interp, args):
    if len(args) != 2:
        raise MDLError("MOD needs 2 arguments")
    # 3.1: MOD "requires FIXes" -- a FLOAT is FIRST/SECOND-ARG-WRONG-TYPE (the 55)
    if not (isinstance(args[0], T.Fix) and args[0].type_name == "FIX"):
        raise MDLError("FIRST-ARG-WRONG-TYPE", args[0])
    if not (isinstance(args[1], T.Fix) and args[1].type_name == "FIX"):
        raise MDLError("SECOND-ARG-WRONG-TYPE", args[1])
    a, _ = _num(args[0])
    b, _ = _num(args[1])
    if b == 0:
        raise MDLError("MOD by zero")
    # ARITH MBD092's own rule (verified at :213): IDIV's remainder takes the
    # sign of the DIVIDEND, then "Only return positive remainders" ADDs the
    # DIVISOR whenever it is negative.  For a positive divisor that is the
    # number-theoretic residue (<MOD <RANDOM> n> is 0..n-1); for a negative
    # divisor the correction runs the era's way (<MOD -7 -3> is -4), which
    # Python's flooring % does not reproduce.
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    r = a - q * b
    if r < 0:
        r += b
    return T.Fix(wrap_fix(r))


# 0-arg identities are FLOATs (arith.mbd092 DEFVAL/DEFTYP): MIN -> the greatest
# FLOAT (word 0377777777777), MAX -> the least FLOAT (word 0400000000001).  Decode
# the exact words so <CHTYPE <MIN> FIX> reinterprets back to 2^35-1 (Zork's BIGFIX).
_MIN_FLOAT = T.word_to_float(0o377777777777)
_MAX_FLOAT = T.word_to_float(0o400000000001)


@subr("MIN")
def s_min(interp, args):
    if not args:  # manual 3.5 / arith.mbd092: the greatest FLOAT
        return T.Float(_MIN_FLOAT)
    vals = [_num(a) for a in args]
    best = min(v for v, _ in vals)
    return _result(best, any(f for _, f in vals))


@subr("MAX")
def s_max(interp, args):
    if not args:  # manual 3.5 / arith.mbd092: the least FLOAT
        return T.Float(_MAX_FLOAT)
    vals = [_num(a) for a in args]
    best = max(v for v, _ in vals)
    return _result(best, any(f for _, f in vals))


@subr("ABS")
def s_abs(interp, args):
    # the 55: <ABS "A"> is FIRST-ARG-WRONG-TYPE ABS, where the variadic
    # arithmetic SUBRs say a plain ARG-WRONG-TYPE (2026-08-16)
    v, f = _num(args[0], "FIRST-ARG-WRONG-TYPE")
    return _result(abs(v), f)


@subr("FIX")
def s_fix(interp, args):
    """<FIX x>: MDL 55 FLOORS -- its KA10 has no FIX instruction, and
    ARITH MBD092's BFIX drops fraction bits with an ARITHMETIC right
    shift of the two's-complement float, which rounds toward negative
    infinity by construction (<FIX -3.7> is -4).  The differential
    oracle's first run caught pymdl truncating toward zero."""
    import math

    v, _ = _num(args[0])
    return T.Fix(wrap_fix(math.floor(v)))


@subr("FLOAT")
def s_float(interp, args):
    v, _ = _num(args[0])
    return T.Float(float(v))


# --- bitwise (operate on the 36-bit word) ----------------------------------

_MASK36 = _MOD - 1


# ch18 bit ops take any PRIMTYPE WORD (FIX/WORD/BITS/CHARACTER) and return a WORD.
def _ubits(o, err=None):
    if isinstance(o, T.Character):
        return ord(o.ch) & _MASK36
    if isinstance(o, T.Float):  # a FLOAT is PRIMTYPE WORD too (18.1):
        w = getattr(o, "_word", None)  # its bits, as the 55's <ANDB 1.0 3>
        return (w if w is not None else T.float_to_word(o.value)) & _MASK36
    v = getattr(o, "value", None)
    if isinstance(v, int):
        return v & _MASK36
    if err is not None:
        # the fixed-arity shifts name the POSITION -- MDL 55 (2026-08-16):
        # <LSH "A" 1> is FIRST-ARG-WRONG-TYPE LSH and <ROT "A" 1>
        # FIRST-ARG-WRONG-TYPE ROT, while the variadic ANDB/ORB/XORB/EQVB say
        # a plain ARG-WRONG-TYPE
        e = MDLError(err[0], T.Atom(err[1]))
        e._era_args = [T.Atom(err[0], "ERRORS"), T.Atom(err[1])]
        raise e
    raise MDLError("bit operation needs a PRIMTYPE WORD", o)


def _word(v):
    """A fresh object of TYPE WORD holding the low 36 bits of v (ch18)."""
    return T.Fix(wrap_fix(v & _MASK36)).chtype("WORD")


@subr("ANDB")
def s_andb(interp, args):
    acc = _MASK36
    for a in args:
        acc &= _ubits(a)
    return _word(acc)


@subr("ORB")
def s_orb(interp, args):
    acc = 0
    for a in args:
        acc |= _ubits(a)
    return _word(acc)


@subr("XORB")
def s_xorb(interp, args):
    acc = 0
    for a in args:
        acc ^= _ubits(a)
    return _word(acc)


@subr("EQVB")
def s_eqvb(interp, args):
    """EQV folded LEFT, not "NOT of the XOR of all" -- the two agree at two
    arguments and part company at three.  MDL 55 (2026-08-16):
    <EQVB 5> is 5 (the identity), <EQVB 12 10 0> is *...006* and
    <EQVB 5 3 1> is *...007*; pymdl's fold answered *...771* and *...770*."""
    if not args:
        return _word(_MASK36)
    acc = _ubits(args[0])
    for a in args[1:]:
        acc = (acc ^ _ubits(a)) ^ _MASK36
    return _word(acc)


@subr("LSH")
def s_lsh(interp, args):
    """<LSH from amount> (ch18.6) -- the hardware takes the shift count from
    the low 8 bits of the effective address, signed ("mod 256")."""
    val = _ubits(args[0], ("FIRST-ARG-WRONG-TYPE", "LSH"))
    n = ((args[1].value & 0o377) ^ 0o200) - 0o200
    res = (val << n) if n >= 0 else (val >> -n)
    return _word(res & _MASK36)
