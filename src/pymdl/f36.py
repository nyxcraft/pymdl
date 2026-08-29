"""PDP-10 single-precision float words: the era's own READ and PRINT.

pymdl's FLOATs are Python doubles (the recorded deliberate divergence),
but the era OBSERVABLES -- what a literal READs as, what a FLOAT PRINTs
as -- are word arithmetic, and both era routines are translated here
verbatim so the printed text matches MDL 55 across the value range:

- READ (reader.mcr342 FLOATIT/FLOATE): the digits accumulate as one
  integer, convert to a single via the FSC/FSC/FADR split (rounding in
  the FADR), then ONE rounded multiply or divide by the 10^|exp| table
  constant (TENTAB), with a 10^38 pre-step for larger exponents.
- PRINT (print.mcr334 PFLOAT/FLOATB, "stolen from DDT"): zero prints
  0.0000000; an UNNORMALIZED word (fraction MSB clear) punts to the
  octal #FLOAT form; fixed-point for 0.1 <= |v| < 1E8 -- integer digits,
  point, then TRUNCATING fraction digits, stopping early when the
  35-bit fraction is exhausted, eight significant digits total --
  and otherwise the E form: a compare-driven binary descent over
  10^{32,16,8,4,2,1} scales the mantissa (rounded multiplies by the
  INEXACT reciprocal singles, which is why the era prints
  0.99999998E+8 for an exactly-read 1E8), the mantissa prints through
  the same fixed-point code, then E, the sign, and the exponent.

All comparisons are word comparisons (CAM on positive normalized
singles is monotonic), all rounding is the KA's round-half-up on the
bits shifted out (the *R in FMPR/FDVR/FADR).
"""

from __future__ import annotations

W36 = (1 << 36) - 1
_M27 = (1 << 27) - 1


def _split(w):
    """Positive normalized single word -> (exp, frac 27 bits, frac MSB set)."""
    return ((w >> 27) & 0o777) - 128, w & _M27


def _join_round(exp, frac, bits):
    """Value = frac * 2^(exp-bits) -> normalized single word, rounding
    half-up on the shifted-out bits (the *R ops).  Returns 0 on underflow;
    raises OverflowError past the exponent range."""
    if frac == 0:
        return 0
    sh = frac.bit_length() - 27
    if sh > 0:
        f = (frac + (1 << (sh - 1))) >> sh  # round half up
        if f >> 27:  # rounding carried a bit
            f >>= 1
            sh += 1
    else:
        f = frac << (-sh)
    e_out = exp - bits + 27 + sh  # f * 2^(e_out-27) == the value
    if e_out < -128:
        return 0  # underflow (era traps; callers
    if e_out > 127:  # keep constants in range)
        raise OverflowError("PDP-10 single overflow")
    return (((e_out + 128) & 0o377) << 27) | (f & _M27)


def _neg(w):
    return (-w) & W36


def _mag(w):
    return _neg(w) if w & (1 << 35) else w


def fmpr(w1, w2):
    """Rounded single multiply on words."""
    if w1 == 0 or w2 == 0:
        return 0
    neg = (w1 & (1 << 35)) != (w2 & (1 << 35))
    e1, f1 = _split(_mag(w1))
    e2, f2 = _split(_mag(w2))
    w = _join_round(e1 + e2, f1 * f2, 54)
    return _neg(w) if neg and w else w


def fdvr(w1, w2):
    """Rounded single divide on words."""
    if w1 == 0:
        return 0
    neg = (w1 & (1 << 35)) != (w2 & (1 << 35))
    e1, f1 = _split(_mag(w1))
    e2, f2 = _split(_mag(w2))
    # quotient to 29 bits, then round in _join_round
    q, r = divmod(f1 << 29, f2)
    if r:
        q |= 1  # sticky bit keeps rounding honest
    w = _join_round(e1 - e2, q, 29)
    return _neg(w) if neg and w else w


def fadr(w1, w2):
    """Rounded SIGNED single add on words (FADR).

    This was positive-only -- READ's uses never see a sign -- until the
    interpreter's FLOAT arithmetic moved here (mdl105 differential,
    2026-08-29): now signs ride bit 35, a mixed-sign add subtracts the
    smaller magnitude, and the larger-magnitude WORD is what survives the
    far-apart early-out (the old code returned the first argument even
    when the second was the big one).
    """
    if w1 == 0:
        return w2
    if w2 == 0:
        return w1
    n1, n2 = bool(w1 & (1 << 35)), bool(w2 & (1 << 35))
    e1, f1 = _split(_mag(w1))
    e2, f2 = _split(_mag(w2))
    if (e1, f1) < (e2, f2):
        (e1, f1, n1, w1), (e2, f2, n2, w2) = (e2, f2, n2, w2), (e1, f1, n1, w1)
    sh = e1 - e2
    if sh > 30:
        return w1  # the larger-magnitude word, sign and all
    f = (f1 << sh) + f2 if n1 == n2 else (f1 << sh) - f2
    if f == 0:
        return 0
    r = _join_round(e1, f, 27 + sh)
    return _neg(r) if n1 and r else r


def from_int(n):
    """READ's integer-to-single (FSC/FSC/FADR): exact halves combined with
    one rounded add -- the era's own conversion of the digit accumulator."""
    if n == 0:
        return 0
    neg = n < 0
    n = abs(n)
    hi, lo = n >> 17, n & ((1 << 17) - 1)
    a = _join_round(17 + 27, hi, 27) if hi else 0  # hi * 2^17, exact
    b = _join_round(27, lo, 27) if lo else 0  # lo, exact
    w = fadr(a, b)
    return _neg(w) if neg else w


# The era's own constant words, read VERBATIM out of MIT's dumped image
# (ts.mud55; addresses from ddt.syms55) -- not regenerated, because the
# rounding of MIDAS's literal conversion is itself an observable (the
# 10^-8 constant sits below the true reciprocal, which is why an
# exactly-read 1E8 prints 0.99999998E+8).
# reader.mcr342 TENTAB (720360): 10^0 .. 10^38
_TENTAB = [
    0o201400000000,
    0o204500000000,
    0o207620000000,
    0o212764000000,
    0o216470400000,
    0o221606500000,
    0o224750220000,
    0o230461132000,
    0o233575360400,
    0o236734654500,
    0o242452013710,
    0o245564416672,
    0o250721522451,
    0o254443023471,
    0o257553630410,
    0o262706576512,
    0o266434157116,
    0o271543212741,
    0o274674055532,
    0o300425434430,
    0o303532743536,
    0o306661534466,
    0o312417031702,
    0o315522640262,
    0o320647410336,
    0o324410545213,
    0o327512676456,
    0o332635456171,
    0o336402374714,
    0o341503074077,
    0o344623713116,
    0o347770675742,
    0o353473426555,
    0o356612334311,
    0o361755023373,
    0o365464114135,
    0o370601137164,
    0o373741367021,
    0o377454732313,
]
# print.mcr334 FT tables (727175/727204): 10^{32,16,8,4,2,1} and inverses
_FT_POS = [
    0o353473426555,
    0o266434157116,
    0o233575360400,
    0o216470400000,
    0o207620000000,
    0o204500000000,
]
_FT_NEG = [
    0o026637304365,
    0o113715126246,
    0o146527461670,
    0o163643334273,
    0o172507534122,
    0o175631463146,
]
_FT8 = 0o233575360400
_FT01 = 0o175631463146


def read_float(dnum, dexp):
    """reader.mcr342 FLOATE: the digit accumulator times 10^dexp, as the
    era computed it.  Returns the single word, or None when the era would
    signal NUMBER-OUT-OF-RANGE (callers keep the double)."""
    b = from_int(dnum)
    if b == 0:
        return 0
    a = abs(dexp)
    try:
        if a > 38:
            e38 = _TENTAB[38]
            a -= 38
            if a > 38:
                return None
            b = fdvr(b, e38) if dexp < 0 else fmpr(b, e38)
        t = _TENTAB[a]
        b = fdvr(b, t) if dexp < 0 else fmpr(b, t)
    except OverflowError:
        return None
    return b


def print_float(w):
    """print.mcr334 PFLOAT: the era text for a single word, or None for an
    unnormalized nonzero word (the #FLOAT octal punt is the caller's)."""
    w &= W36
    if w == 0:
        return "0.0000000"
    if not (_mag(w) & (1 << 26)):  # TLNN E,400: unnormalized
        return None
    out = []
    if w & (1 << 35):
        out.append("-")
        w = _neg(w)

    def fp3(v):
        """Fixed-point: integer digits, '.', truncating fraction digits;
        8 significant digits total, early stop on an exhausted fraction."""
        exp, frac = _split(v)
        full = frac << (exp + 8)  # value * 2^35 (exp >= -3 here)
        ipart = full >> 35
        f35 = full & ((1 << 35) - 1)
        digs = str(ipart)
        sig = 0 if ipart == 0 else len(digs)
        out.append(digs)
        out.append(".")
        budget = 8 - sig
        while True:  # do-while: always one digit
            f35 *= 10
            out.append(chr(ord("0") + (f35 >> 35)))
            f35 &= (1 << 35) - 1
            budget -= 1
            if f35 == 0 or budget <= 0:
                break

    if _FT01 <= w < _FT8:  # word compares ARE float compares
        fp3(w)
    else:
        big = w >= _FT8
        f = 0
        for i in range(6):
            f = 2 * f + 1
            if (w >= _FT_POS[i]) if big else (w <= _FT_NEG[i]):
                w = fmpr(w, _FT_NEG[i] if big else _FT_POS[i])
            else:
                f -= 1
        fp3(w)
        out.append("E")
        out.append("+" if big else "-")
        out.append(str(f))
    return "".join(out)
