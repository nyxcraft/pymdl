"""In-process PDP-10 emulator: RSUBR machine code executes against pymdl's
heap -- authentic era binaries, run rather than reimplemented.

The emulated address space is virtual over pymdl: user space (code, stacks,
argument blocks, rendered data) lives below the interpreter; addresses in
interpreter space are the release's own symbol addresses (MUDSAV;SQUOZE
TAB55 -- the same table SQUOTA answers from), and jumping or PUSHJing to one
traps into a Python *service* operating on pymdl's real objects.  pymdl IS
the interpreter the code thinks it is calling into.

Machine model: 36-bit words, 16 accumulators (addresses 0-15 read the ACs,
as on the real machine), 18-bit effective addresses with indexing and
indirection, no paging or PI system.  The instruction families MDL code uses
are implemented whole (full/half-word moves, the 64 booleans, the 64 tests,
arithmetic, shifts, skips/jumps, stack and byte instructions); anything else
raises UnimplementedInstruction with the octal opcode, which is the signal
to grow the set.

The MDL calling convention (as the assembler's own output witnesses --
muddle/hasher.ujil05): AB holds the argument-block pointer (two words per
argument: [type,,extra][value]); TP is the value stack, M the code base
register (label references are M-indexed), P the machine stack.  A result
returns in A (type word) and B (value word) via the FINIS service; the
MPOPJ service undoes the SUBM M,(P) return-address convention of GLUEable
INTERNAL-ENTRYs.

This file is the PROCESSOR.  Two companions hold what is not:
``pdp10_word`` the word format everything is built on, and ``pdp10_its`` the
operating system the code runs under -- reached from exactly one place here,
the UUO 043 trap, which is the whole of the boundary between a machine and
the system it is running on."""

from __future__ import annotations

import os

from . import types as T
from .env import MDLError, _lkey
from .pdp10_its import _its_call
from .pdp10_word import W18, W36, _dw_get, _dw_put, _sgn, _word
from .subrs.spec_subrs import _BUILTIN_PRIMTYPE

# MDL runtime accumulators (octal), from the OP package's definitions
AC_A, AC_B, AC_C, AC_D, AC_E = 0o01, 0o02, 0o03, 0o04, 0o05
AC_AB, AC_TB, AC_TP = 0o11, 0o12, 0o13
AC_FRM = 0o14  # the compiled FRAME register: BTB;OPHACK's
# own table names AC 14 octal FRM (and
# FRM* = 600000000, its AC field), which
# is what FMPOPJ/NFPOPJ unwind
AC_M, AC_R, AC_P = 0o15, 0o16, 0o17  # R: the RSUBR reference-vector base

# Stack-frame offsets on TB -- muddle.mcr291 "SYMBLOS ASSOCIATED WITH STACK
# FRAMES": "TB POINTS TO CURRENT FRAME, THE SYMBOLS BELOW ARE OFFSETS ON TB"
# (TB sits one word ABOVE the frame's last word: DMCALL's HRRI TB,(TP) then
# AOBJP TB,.+1).  OTBSAV == -6 is confirmed for THIS release by MUDSAV;SQUOZE
# TAB55, whose export carries it (compiled code bakes it in: newrep.mud's
# MOVE TB,OTBSAV(TB) resolves through SQUOTA).
FRAMLN = 7
FSAV, OTBSAV, ABSAV, SPSAV = -7, -6, -5, -4
PSAV, TPSAV, PCSAV = -3, -2, -1
# BFRAME marks its funny frame FSAV with MOVSI A,TCBLK.  TCBLK's numeric
# value is not in any source or symbol export at hand, and nothing in a
# compiled run ever reads it back (only interpreter frame-walkers -- gchack,
# primit's FRAME SUBRs -- test it, and those never execute here); the value
# below is a placeholder holding the frame SHAPE, marked unmeasured.
TCBLK_UNMEASURED = 0o777

# 7-bit byte positions: P-field -> character index; shifts per index (mdlsave)
_SH = (29, 22, 15, 8, 1)
_BP_POS = {0o44: 0, 0o35: 1, 0o26: 2, 0o17: 3, 0o10: 4, 0o01: 5}


def _swap(w):
    return ((w << 18) | (w >> 18)) & W36


class Halt(Exception):
    """Execution finished (a service ended the run)."""

    def __init__(self, reason):
        self.reason = reason


class UnimplementedInstruction(MDLError):
    def __init__(self, op, pc):
        super().__init__("PDP-10 opcode %03o not implemented (PC=%o)" % (op, pc))
        self.op = op


# ---------------------------------------------------------------------------
# Floating point (140-177).  Format: sign in bit 0, an 8-bit excess-200 octal
# exponent in bits 1-8, a 27-bit fraction in bits 9-35 with the point just left
# of bit 9, so a normalised fraction is in [0.5, 1).  The detail that trips up
# every implementation: a NEGATIVE value is the two's complement of the WHOLE
# 36-bit word, not a sign-magnitude form -- so unpacking negates the word first
# and packing negates it last.  Floating zero is all 36 bits zero.
#
# Arithmetic runs on a magnitude scaled up by _FP_GUARD extra fraction bits, so
# exponent alignment keeps the bits it would otherwise drop.
#
# Ported from apsim's implementation, which is verified against SIMH, and then
# checked against it instruction by instruction (tools/apsim_difftest.py).  Its
# own note is worth carrying: the R variants' exact corner-case rounding is not
# verified against hardware, so agreement here means agreement with apsim.
#
# WHERE THE ORACLES ARE, and it changed twice -- because "checked against
# apsim" and even "checked against SIMH" mean different things per opcode
# and per PROCESSOR, and the difference is invisible until measured:
#
#   * THE WHOLE 140-177 SET NOW ANSWERS AS A KL10 on the default model:
#     register-level ports (kx10_cpu.c's KL arms) validated at ZERO divergence
#     against a local pdp10-kl build across every form, long forms included
#     (tools/kl10_difftest.py).  Agreement with apsim is therefore no longer
#     expected wherever apsim's exact arithmetic or KS-faithful rules differ
#     from the KL -- those divergences are the fidelity.
#   * The long forms 141/151/161/171 are KS10-only MUUOs, NOT KL10 ones:
#     a pdp10-kl build EXECUTES FADL, and the earlier claim here that "a KL10
#     traps these" was apsim's comment, inherited and wrong.  On cpu_ka they
#     run the software-format path backed by 720 pdp10-ka cases; on the KL
#     they run the register algorithms -- the split is real, apsim's KA-fitted
#     FDVL differs from a KL build in 4 of 12 (a different quotient/remainder
#     split, the apsim session's measurement).
#   * THE GAP-66 BORROW IS A KS/KL SPLIT: the KS10 borrows for a residue the
#     KL10's finite guard has already discarded (both measured; the pinned
#     case in tests/test_pdp10.py carries both answers).  _fp_add's floor rule
#     is KS-faithful and now serves only the KA model's software-format path.
#   * FLOATING DIVIDE NO LONGER FOLLOWS APSIM: _kl_fdv below is the KL10
#     register algorithm, so this emulator now sides with SIMH's kx10 (and a
#     local pdp10-kl build) against apsim's guard-bit division in the ~2-in-5
#     of cases where they disagree by one ULP.  A future differential against
#     apsim WILL show the FDV family differing -- that is the fidelity, not a
#     regression.  History: this port originally inherited apsim's division
#     ("not a pymdl bug to hunt"), until reading kx10_cpu.c showed the machine
#     develops a 29-bit quotient and rounds it through a specific shift
#     sequence -- the hardware is inexact, and exact division was unfaithful.
#
#     The rate was first recorded here as "roughly one in a hundred", from a
#     sweep drawing 350 opcodes at random where each FDV form came up two or
#     three times per run.  A rarely-DRAWN instruction reads as a rarely-FAILING
#     one, and the difference is invisible unless the sample size per opcode is
#     stated.  Corrected by the apsim session on measurement -- worth keeping
#     because the same arithmetic silently understates any per-opcode rate
#     taken from that sweep.
#
#   * FIXED, and it was in the code this file ported: alignment in _fp_add lost
#     a borrow.  The machine truncates the TWO'S-COMPLEMENT sum toward minus
#     infinity; working in magnitude truncates toward zero, and the two differ
#     by one ULP exactly when a residue was lost from a NEGATIVE operand.  Two
#     plausible rules are wrong -- see the comment at _fp_add.  Found by the
#     apsim session while checking that the FDVL fix had disturbed nothing;
#     pymdl's FSB/FSBM/FSBB carried it, and FADL/FSBL did not, because the
#     long-mode path already aligned stickily on the signed value.
#   * RESOLVED: an operand of exactly 400000000000 (the sign-only word) is a
#     DEFINED value in the register algorithms -- the sign smear gives it a
#     nonzero working form in the adds, and the divide reads it explicitly as
#     BIT9 with the exponent adjusted (apsim raised a spurious divide check on
#     it as a divisor; the KS and KL both divide).  This file's earlier note
#     called it "unresolved in both"; the resolution was reading the register
#     shape instead of unpacking to (sign, exponent, fraction), which is the
#     step that threw the value away.
_FP_GUARD, _FP_FBITS, _FP_BIAS = 32, 27, 0o200
_FP_TOPBIT = _FP_FBITS - 1 + _FP_GUARD
# the long forms carry 54 exact bits, so their top magnitude bit is 53
_FP_LONGTOP = 2 * _FP_FBITS - 1
_FP_FMASK = (1 << _FP_FBITS) - 1


def _fp_unpack(w):
    """(neg, exp, frac) for a floating word."""
    mag = w & W36
    neg = bool(mag & (1 << 35))
    if neg:
        mag = (-mag) & W36  # the WHOLE word, not just the fraction
    if mag == 0:
        return False, 0, 0
    return neg, (mag >> _FP_FBITS) & 0o377, mag & ((1 << _FP_FBITS) - 1)


def _fp_pack(neg, exp, mag, rnd, m=None):
    """Normalise a guard-scaled magnitude and pack it back into a word.

    ``m`` is the machine, so exponent overflow and underflow can raise the
    flags a program tests for them.
    """
    if mag == 0:
        return 0
    top = mag.bit_length() - 1
    if top > _FP_TOPBIT:
        mag >>= top - _FP_TOPBIT
        exp += top - _FP_TOPBIT
    elif top < _FP_TOPBIT:
        mag <<= _FP_TOPBIT - top
        exp -= _FP_TOPBIT - top
    if rnd:
        mag += 1 << (_FP_GUARD - 1)
        if mag.bit_length() - 1 > _FP_TOPBIT:
            mag >>= 1
            exp += 1
    # On overflow AND on underflow the processor stores the exponent field
    # WRAPPED rather than delivering zero, leaving the program to notice via
    # the flags.  Returning zero on underflow would throw away a value the
    # program may still use.  Underflow raises FXU BESIDE FOV, not instead.
    if m is not None:
        if exp > 0o377:
            m.f_fov = 1
            m.f_arov = m.f_trap1 = 1
        elif exp < 0:
            m.f_fov = 1
            m.f_arov = m.f_trap1 = 1
            m.f_fxu = 1
    exp &= 0o377
    w = ((exp & 0o377) << _FP_FBITS) | ((mag >> _FP_GUARD) & ((1 << _FP_FBITS) - 1))
    return ((-w) & W36) if neg else w


def _fp_add(a, b, sub, rnd, m=None):
    """KA-model single add, and the KA-side helper of _fp_long.

    The DEFAULT (KL10) model no longer comes through here -- its adds are the
    register-level _kl_fp1 -- so this serves cpu_ka and the software-format
    long forms.  The floor-borrow rule below was measured against SIMH's KS10
    and later shown to be a KS/KL SPLIT (the KL's finite guard absorbs the
    gap-66 residue the KS borrows for; tests/test_pdp10.py carries both
    answers).  For the KA model it stands on the original apsim-vs-SIMH
    measurement and the 720 pdp10-ka long-form cases.
    """
    an, ae, af = a
    bn, be, bf = b
    if sub:
        bn = not bn
    if af == 0 and ae == 0:
        an, ae, af = bn, be, bf
        bf, be = 0, 0
    e = ae if ae > be else be
    ua = 0 if af == 0 else af << _FP_GUARD
    ub = 0 if bf == 0 else bf << _FP_GUARD
    sha, shb = e - ae, e - be
    # ALIGNMENT LOSES A BORROW, and the rule is about the SIGNED value.  What
    # the machine truncates is the two's-complement result, toward minus
    # infinity -- it drops the low guard bits and never looks at the sign --
    # where working in magnitude truncates toward ZERO.  The two differ by one
    # in the last place exactly when a residue was lost from a NEGATIVE
    # operand: with true value s + d for a signed residue d, d > 0 leaves
    # floor(s + d) = s and d < 0 makes it s - 1.  So ONE decrement of the
    # signed sum covers both signs of result, and for a negative result
    # "s - 1" is a magnitude one HIGHER, which no magnitude rule can express.
    #
    # Two attempts that look right and are not, from the apsim session which
    # found this and tried both: OR-ing a sticky bit into the shifted operand,
    # and applying a borrow whenever a residue opposes the RESULT's sign.  Each
    # fixes FSBB and breaks FAD and FADB, because a positive residue under a
    # negative result must NOT borrow -- floor of a value slightly above -Y is
    # -Y.  Their measured pair: ac0 220563670467 - C(E) 116670357576 at gap 66
    # borrows; ac14 120705206345 + C(E) 546200075174 at gap 73 does not.
    lost_a = (ua != 0) if sha >= 64 else (bool(ua & ((1 << sha) - 1)) if sha > 0 else False)
    lost_b = (ub != 0) if shb >= 64 else (bool(ub & ((1 << shb) - 1)) if shb > 0 else False)
    ua = 0 if sha >= 64 else ua >> sha
    ub = 0 if shb >= 64 else ub >> shb
    t = (-ua if an else ua) + (-ub if bn else ub)
    if (lost_a and an) or (lost_b and bn):
        t -= 1  # floor, not truncate
    if t == 0:
        return 0
    return _fp_pack(t < 0, e, -t if t < 0 else t, rnd, m)


def _dw_put_gap(v):
    """(hi, lo) for a double-length value where the low word's bit 0 is a GAP.

    THE CONVENTION IS PER-INSTRUCTION, NOT PER-FORMAT, which is the thing worth
    knowing here.  _dw_put copies the high word's sign down into bit 0 of the
    low word, and that is RIGHT for a double-length PRODUCT -- MUL and DIV
    depend on it, and this file's IMUL reasoning rests on it -- and wrong for
    the double MOVES, where that bit is not part of the number.  DMOVN of the
    pair (1, 0), value 2^35, must give a low word of 0; copying the sign down
    gives 400000000000.  SIMH says 0.  Found by the apsim session extending its
    sweep into this block, where the same defect sat in DMOVN and DMOVNM.
    """
    return (v >> 35) & W36, v & _DW_MAG


# ---------------------------------------------------------------------------
# Double precision floating point (110-113, KI10 and later).  Two words: the
# first is exactly a single precision number -- sign, excess-200 exponent, 27
# fraction bits -- and the second carries 35 MORE fraction bits in its bits
# 1-35, sixty-two in all.  Bit 0 of the low word is not part of the number.
#
# THIS IS A REGISTER-LEVEL PORT OF THE KL10 ALGORITHM, and being one is the
# whole point.  The first implementation here computed exactly -- unbounded
# integers, truncated -- and agreed with apsim's u128 version while both
# differed from SIMH's kx10 in the last place: -1 on the adds, +1..+3 on
# multiply and divide.  Reading kx10_cpu.c (Cornwell; the KL arms) settled it
# the way FDVL was settled, one level up: THE HARDWARE IS INEXACT AND EXACT
# ARITHMETIC IS UNFAITHFUL.  The machine's multiply is a 62-step shift-add
# that CLEARS its low accumulator at step 35 -- the low partial products are
# never formed -- with a one-bit round off the guard; the add aligns one bit
# at a time through a 35-BIT guard register and ROUNDS off its top with an
# asymmetric negative rule; the divide develops 63 quotient bits and rounds
# the positive case.  None of that is invented here: each oddity below --
# the (MQ ^ CMASK) + 0400 low-word negation, the fast-shift's zeroing of
# nine low ones, the special minus case -- is the reference's, kept
# deliberately, validated instruction by instruction against a pdp10-kl
# build (tools/apsim_difftest.py kl10_dfp()).
#
# Register model: a 64-bit working register whose top bits carry the smeared
# sign, mantissa in the low 62; MQ the guard register.
# format facts the G code and the double moves still need
_DW_MAG = (1 << 35) - 1  # bits 1-35 of the low word
_DFP_M72 = (1 << 72) - 1

_FP64 = (1 << 64) - 1
_FPHBIT = 1 << 63
_FPSBIT = 1 << 62
_FPNBIT = 1 << 61
_KCMASK = (1 << 35) - 1  # kx10 CMASK: the low word's 35 fraction bits
_KSMASK = 1 << 35
_KBIT1 = 1 << 34
_KBIT8 = 1 << 27
_KMMASK = (1 << 27) - 1


def _kget_expo(w):
    return (0o377 if w & _KSMASK else 0) ^ ((w >> 27) & 0o377)


def _ksmear(w):
    """Replace the exponent field with sign extension (kx10 SMEAR_SIGN)."""
    return (w | (0o377 << 27)) if w & _KSMASK else (w & _KMMASK)


def _kreg(hi, lo):
    """(exp, 64-bit working register) for a pair, kx10's load sequence."""
    return _kget_expo(hi), ((_ksmear(hi) << 35) | (lo & _KCMASK)) & _FP64


def _kpack(mach, ar, mq, sc, flag1, fxu_hold):
    """The common tail: extract the pair, set the flags, add the exponent."""
    lo = ar & _KCMASK
    hi = (ar >> 35) & _KMMASK
    if flag1:
        hi |= _KSMASK
    if sc & 0o400:
        mach.f_fov = mach.f_arov = 1
        if not fxu_hold:
            mach.f_fxu = 1
    scad = sc ^ (0o377 if hi & _KSMASK else 0)
    hi &= _KSMASK | _KMMASK
    if hi or lo:
        hi |= (scad & 0o377) << 27
    return hi, lo


def _kl_dfad(mach, ahi, alo, mhi, mlo, sub):
    """DFAD / DFSB, the KL10 register algorithm (kx10_cpu.c case 0110)."""
    sc, br = _kreg(mhi, mlo)
    fe, ar = _kreg(ahi, alo)
    if sub:
        br = (br ^ _FP64) + 1 & _FP64
    if fe > sc:
        ar, br = br, ar
        sc, fe = fe, sc
    scad = sc - fe
    mq = 0
    if scad > 0:  # align one bit at a time through the guard register
        if scad > 64:
            ar = 0
        else:
            for _ in range(scad):
                mq >>= 1
                if ar & 1:
                    mq |= _KSMASK
                ar = (ar & (_FPHBIT | _FPSBIT)) | (ar >> 1)
    ar = (ar + br) & _FP64
    flag1 = bool(ar & _FPHBIT)
    nrf = False
    fxu_hold = False
    while True:  # dpnorm
        while (bool(ar & _FPHBIT)) != (bool(ar & _FPSBIT)):
            sc += 1
            mq >>= 1
            if ar & 1:
                mq |= _KSMASK
            ar = (ar & _FPHBIT) | (ar >> 1)
        if (bool(sc & 0o400)) != (bool(sc & 0o200)):
            fxu_hold = True
        if ar:
            while ar and (
                (ar & (_FPSBIT | _FPNBIT)) == (_FPSBIT | _FPNBIT) or not (ar & (_FPSBIT | _FPNBIT))
            ):
                sc -= 1
                ar = (ar << 1) & _FP64
                if mq & _KSMASK:
                    ar |= 1
                mq = (mq << 1) & _FP64
            if ar == (_FPHBIT | _FPSBIT):  # special minus case
                sc += 1
                ar = (ar & _FPHBIT) | (ar >> 1)
        else:
            ar = mq = 0
            sc = 0
        # round off the guard's top bit; negative needs residue past it
        if (
            not nrf
            and mq & _KSMASK
            and (not ar & _FPSBIT or (ar & _FPSBIT and mq & 0o377700000000))
        ):
            ar += 1
            nrf = True
            if not ar & _FPHBIT:
                continue  # renormalize after the round carried
        break
    return _kpack(mach, ar, mq, sc, flag1, fxu_hold)


def _kl_dfmp(mach, ahi, alo, mhi, mlo):
    """DFMP, the KL10 register algorithm (kx10_cpu.c case 0112).

    The 62-step shift-add CLEARS ITS LOW ACCUMULATOR AT STEP 35 -- the low
    partial products are never formed, which is why an exact multiply is one
    to three last-place units HIGH against the machine.
    """
    sc, ar = _kreg(ahi, alo)
    fe, br = _kreg(mhi, mlo)
    mq = alo & _KCMASK  # the C code's MQ still holds the low word here
    flag1 = False
    if ar & _FPSBIT:
        ar = ((ar ^ _FP64) + 1) & _FP64
        flag1 = True
    if br & _FPSBIT:
        br = ((br ^ _FP64) + 1) & _FP64
        flag1 = not flag1
    sc = sc + fe - 0o200
    arx = 0
    for step in range(62):
        if step == 35:  # the low product digits the hardware never keeps
            mq = 0
        if br & 1:
            arx = (arx + ar) & _FP64
        mq >>= 1
        if arx & 1:
            mq |= _KBIT1
        arx >>= 1
        br >>= 1
    ar = arx
    if flag1:
        mq = ((mq ^ _KCMASK) + 0o400) & _FP64
        ar = ar ^ _FP64
        if mq & _KSMASK:
            ar = (ar + 1) & _FP64
            mq &= W36
        if (ar & (_FPHBIT | _FPSBIT)) == _FPHBIT:  # overflowed the negate
            sc += 1
            mq >>= 1
            if ar & 1:
                mq |= _KBIT1
            ar = (ar >> 1) | (_FPHBIT & ar)
    fxu_hold = False
    if ar:
        # fast shift when the high 29 bits are pure sign extension
        if (ar & ~_KMMASK & _FP64) == 0 or ((ar & ~_KMMASK & _FP64) + _KBIT8) & _FP64 == 0:
            sc -= 35
            ar = ((ar << 35) | (mq & _KCMASK)) & _FP64
            mq = 0
            if (ar & 0o777) == 0o777:
                ar &= (_FP64 << 8) & _FP64
        while (ar & (_FPSBIT | _FPNBIT)) == (_FPSBIT | _FPNBIT) or not (ar & (_FPSBIT | _FPNBIT)):
            sc -= 1
            ar = (ar << 1) & _FP64
            if mq & _KBIT1:
                ar |= 1
            mq = (mq << 1) & W36
            # (the C sets nrf here too; nothing in DFMP ever reads it)
        if ar == (_FPHBIT | _FPSBIT):  # special minus case
            sc += 1
            if ar & 1:
                mq |= _KSMASK
            mq >>= 1
            ar = (ar & _FPHBIT) | (ar >> 1)
        if (bool(sc & 0o400)) != (bool(sc & 0o200)):
            fxu_hold = True
    else:
        mq = 0
        sc = 0
        flag1 = False
    if mq & _KBIT1:  # round off the guard
        ar += 1
    return _kpack(mach, ar, mq, sc, flag1, fxu_hold)


def _kl_dfdv(mach, ahi, alo, mhi, mlo):
    """DFDV, the KL10 register algorithm (kx10_cpu.c case 0113): 63 quotient
    bits (the KL's extra one), positive-case rounding, or None twice over --
    a divide check (flags, nothing stored) and the ZERO DIVIDEND, which also
    stores nothing on this machine."""
    sc, ar = _kreg(ahi, alo)
    fe, br = _kreg(mhi, mlo)
    ar = (ar << 1) & _FP64  # the KL's extra bit
    br = (br << 1) & _FP64
    flag1 = False
    if ar & _FPHBIT:
        ar = ((ar ^ _FP64) + 1) & _FP64
        flag1 = True
    if br & _FPHBIT:
        br = ((br ^ _FP64) + 1) & _FP64
        flag1 = not flag1
    if ar >= ((br << 1) & _FP64):  # divide check
        mach.f_arov = mach.f_fov = mach.f_nodiv = 1
        return None
    if ar == 0:  # a zero dividend stores nothing either
        return None
    sc = sc - fe + 0o201
    if ar < br:
        ar = (ar << 1) & _FP64
        sc -= 1
    fxu_hold = False
    if sc < 0:
        mach.f_fxu = mach.f_arov = mach.f_fov = 1
    ad = 0
    for _ in range(63):
        ad = (ad << 1) & _FP64
        if ar >= br:
            ar = ar - br
            ad |= 1
        ar = (ar << 1) & _FP64
    ar = ad
    if flag1:
        ar = ((ar ^ _FP64) + 1) & _FP64
    else:
        ar += 1  # round, on the KL and KS
    ar = (ar & _FPHBIT) | (ar >> 1)  # remove the extra bit
    if (bool(sc & 0o400)) != (bool(sc & 0o200)) or sc == 0o600:
        fxu_hold = True
    while (bool(ar & _FPHBIT)) != (bool(ar & _FPSBIT)):
        sc += 1
        ar = (ar & _FPHBIT) | (ar >> 1)
    return _kpack(mach, ar, 0, sc, flag1, fxu_hold)


# ---------------------------------------------------------------------------
# G format floating point (102/103/106/107, KL10 model B).  The same 72-bit
# two's-complement shape as D format, but three fraction bits are traded to
# the exponent: 11 bits excess-2000 in bits 1-11, and 59 of fraction -- 24 in
# the high word, 35 in the low.  Unlike the D instructions the G arithmetic
# ROUNDS, to nearest with ties away from zero.
#
# STATUS OF THE SINGLE/DOUBLE FP PORTS (the _kl_* routines above): values
# validated against pdp10-kl, values AND FLAGS against KLH10 for normalized
# operands (tools/kl10_difftest.py flags_group; the flags had never been
# compared against anything before 2026-08-28).  On UNNORMALIZED operands
# kx10 and KLH10 disagree with each other in FAD/FSB/FDVR/DFMP/DFDV/UFA;
# these ports follow kx10 except where a document picked a side -- the FDV
# family's negative-quotient rule (the PRM 2-23 Note, KLX edit 37) and FSC's
# sign-only operand are KLH10's, see those sites.  Era MDL cannot make an
# unnormalized float through the FP instructions, so the open conflict is
# outside every reachable program's domain.
#
# STATUS OF G: VALIDATED AGAINST KLH10, zero divergence on all four operations
# with tiny, negative and close-exponent operands drawn deliberately
# (tools/kl10_difftest.py g_group; the console-driven harness, build notes
# there).  This block said "no oracle anywhere" for months; a source check
# (2026-08-28) found KLH10 implements GFAD/GFSB/GFMP/GFDV for the KL series
# (GFIX/GFLTR left to the monitors, exactly the history), it built in an
# hour, and its first sweep found FOUR defects both emulators had agreed on:
# the D-format gap bit alive in the G copy, a multiply that discarded 27
# low bits before normalising, a divide without the KL's chop/refuse/
# store-zero rules, and GF_DPOSSETUP's left-half-only carry test -- see the
# notes at each site.  kx10's KL build MUUOs the G arithmetic, so pdp10-kl
# is NOT an oracle here.  KLH10's author calls the KL's handling of
# unnormalised G operands "miserable lossage" and emulates it; that is what
# this now matches.  This also means _gfp_add keeps
# MAGNITUDE alignment even though the D unit was measured to floor the signed
# sum (_dfp_add): the borrow rule was MEASURED there and is unmeasurable here,
# and both emulators would rather share a stated reading than diverge over an
# unwitnessed one.  Nothing in the corpus executes any of this; it exists so
# a /GFLOAT-compiled program does not stop at its first add.
_GFP_FBITS, _GFP_GUARD = 59, 32
_GFP_TOPBIT = _GFP_FBITS - 1 + _GFP_GUARD
_GFP_HIF = (1 << 24) - 1  # the 24 fraction bits in the high word
_GFP_BIAS, _GFP_EMAX = 0o2000, 0o3777


def _gfp_unpack(hi, lo):
    """(neg, exp, frac) for a G format pair."""
    all_ = ((hi & W36) << 36) | (lo & W36)
    neg = bool(hi & (1 << 35))
    if neg:
        all_ = (~all_ + 1) & _DFP_M72
    if all_ == 0:
        return False, 0, 0
    exp = (all_ >> 60) & _GFP_EMAX
    frac = (((all_ >> 36) & _GFP_HIF) << 35) | (all_ & _DW_MAG)
    return neg, exp, frac


def _gfp_pack(neg, exp, mag, m=None, rnd=True):
    """Normalise, ROUND (ties away from zero -- half the guard added to a
    magnitude is exactly that; the arithmetic always rounds, the conversions
    marked "exact" do not), and pack into a G pair."""
    if mag == 0:
        return 0, 0
    top = mag.bit_length() - 1
    if top != _GFP_TOPBIT:
        mag = mag >> (top - _GFP_TOPBIT) if top > _GFP_TOPBIT else mag << (_GFP_TOPBIT - top)
        exp += top - _GFP_TOPBIT
    if rnd:
        mag += 1 << (_GFP_GUARD - 1)
        if mag.bit_length() - 1 > _GFP_TOPBIT:
            mag >>= 1
            exp += 1
    if exp > _GFP_EMAX or exp < 0:
        if m is not None:
            m.f_fov = m.f_arov = m.f_trap1 = 1
            if exp < 0:
                m.f_fxu = 1
        exp &= _GFP_EMAX  # the field wraps, as the other formats' do
    f = mag >> _GFP_GUARD
    all_ = ((exp & _GFP_EMAX) << 60) | (((f >> 35) & _GFP_HIF) << 36) | (f & _DW_MAG)
    if neg:
        # BIT 35 OF THE PAIR IS A GAP HERE TOO -- the same defect _dfp_pack
        # had, found the same way one format over: negating all 72 bits sets
        # the low word's sign position as a two's-complement artifact, and
        # the first real G oracle (KLH10, the first thing G was ever diffed
        # against) answered every negative-result case one bit apart, always
        # bit 35 of the low word.  apsim shares the defect, which is why the
        # emulator-vs-emulator sweep was clean: both derived from the same
        # reading, and agreement between derivations is not correctness.
        all_ = ((~all_ + 1) & _DFP_M72) & ~(1 << 35)
    return (all_ >> 36) & W36, all_ & W36


def _gfp_add(a, b, sub, m=None):
    """GFAD / GFSB -- magnitude alignment, deliberately: see the block note."""
    an, ae, af = a
    bn, be, bf = b
    if sub:
        bn = not bn
    if af == 0 and ae == 0:
        an, ae, af = bn, be, bf
        bf, be = 0, 0
    e = ae if ae > be else be
    sha, shb = e - ae, e - be
    ua = 0 if af == 0 else af << _GFP_GUARD
    ub = 0 if bf == 0 else bf << _GFP_GUARD
    ua = 0 if sha >= 127 else ua >> sha
    ub = 0 if shb >= 127 else ub >> shb
    t = (-ua if an else ua) + (-ub if bn else ub)
    return _gfp_pack(t < 0, e, -t if t < 0 else t, m)


def _gfp_mul(m, ahi, alo, bhi, blo):
    """GFMP at the word level: KLH10's operand setup (see _gf_possetup), the
    FULL product handed to the pack so unnormalised operands lose nothing,
    and the exponent compensated DOWN by 27 for the unshifted product.
    Getting that compensation took three oracle-graded tries: +27 was 54 too
    high, none was 27 too high -- the sign of a compensation is exactly what
    a prose-derived identity gets backwards."""
    sa, ea, amag = _gf_possetup(ahi, alo)
    sb, eb, bmag = _gf_possetup(bhi, blo)
    if amag == 0 or bmag == 0:
        return 0, 0
    return _gfp_pack(sa != sb, ea + eb - _GFP_BIAS - (_GFP_FBITS - _GFP_GUARD), amag * bmag, m)


def _gf_possetup(hi, lo):
    """(sign, exp, magnitude) for a G operand, KLH10's GF_DPOSSETUP.

    The negative path is NOT a plain pair-negate: the exponent is read as the
    ONES-COMPLEMENT of the field, the sign is propagated THROUGH the
    sign+exponent bits before the 72-bit negate (so the borrow ripples
    correctly out of the fraction), and a negate that carries clear out of
    the fraction bumps the exponent and reseats the top fraction bit.  A
    tuple unpack that negates the pair and then reads fields got every
    normalised case right and the unnormalised-negative corner wrong -- the
    last 3-of-30 in both multiply and divide were all this path.
    """
    expf = (hi >> 24) & 0o7777
    if expf & 0o4000:
        exp = (expf ^ 0o7777) & 0o3777
        hi |= 0o7777 << 24
        v = (~((hi << 36) | lo) + 1) & _DFP_M72
        hi, lo = (v >> 36) & W36, v & W36
        # THE CARRY-OUT TEST LOOKS ONLY AT THE LEFT HALF'S FRACTION BITS
        # (B12-B17), and the fixup REPLACES the left half with B12 while the
        # right half rides along untouched (op10m_tlnn(GFFMASK) / LHSET).
        # For a deeply unnormalised negative -- magnitude too small to reach
        # the left half -- that reads as a false carry: exponent bumped, top
        # fraction bit forced, low pattern preserved.  Bisecting a failing
        # GFMP case found exactly that shape in KLH10's answer (0.5 x B came
        # back as B's own fraction bits with the exponent moved), and this
        # line is why.  Kept as the oracle has it: KLH10 is the reference of
        # record for G, and its author's comments say the KL's own handling
        # of unnormalised G operands is "miserable lossage" being emulated.
        if (hi & (0o77 << 18)) == 0:
            exp += 1
            hi = (hi & 0o777777) | (1 << 23)
        sign = True
    else:
        exp = expf
        sign = False
    return sign, exp, ((hi & ((1 << 24) - 1)) << 35) | (lo & ((1 << 35) - 1))


def _gfp_div(m, ahi, alo, bhi, blo):
    """GFDV at the word level, following KLH10's op10gfdv (the first G
    oracle), whose KL quirks a tuple-unpacking version cannot express:

    * the dividend's exponent bits are CHOPPED after negation, so an
      unnormalised negative like 777000,,0 contributes NO fraction bits;
    * a dividend still negative after the pair-negate (sign-only patterns)
      is a No Divide, not a value;
    * a zero-fraction dividend STORES ZERO (unlike the single FDV, where it
      stores nothing);
    * the divide check is the pre-multiply shape: double the divisor once,
      and only a dividend still >= it refuses;
    * the quotient is normalised GENERALLY afterwards, so unnormalised
      operands lose nothing (3 of 25 mixed draws differed until this).

    Returns (hi, lo), or None for No Divide -- the reference "returns the
    original operand", which for these SAC-only opcodes is observably a
    no-store."""

    def dmovn(hi, lo):
        v = (~((hi << 36) | lo) + 1) & _DFP_M72
        return (v >> 36) & W36, v & ~(1 << 35) & W36

    sign, expb, bmag = _gf_possetup(bhi, blo)
    if bmag == 0:
        m.f_arov = m.f_fov = m.f_nodiv = 1
        return None
    if ahi >> 35:
        ahi, alo = dmovn(ahi, alo)
        if ahi >> 35:  # still negative: the KL refuses
            m.f_arov = m.f_fov = m.f_nodiv = 1
            return None
        sign = not sign
    expa = (ahi >> 24) & 0o3777
    amag = ((ahi & ((1 << 24) - 1)) << 35) | (alo & ((1 << 35) - 1))
    if amag == 0:
        return 0, 0  # no fraction bits: a STORED zero
    exp = expa + _GFP_BIAS - expb
    if amag >= bmag:
        bmag <<= 1
        exp += 1
        if amag >= bmag:
            m.f_arov = m.f_fov = m.f_nodiv = 1
            return None
    q = (amag << 60) // bmag
    # no exp -= 1: KLH10's --exp compensates for ITS 61-step quotient sitting
    # one bit wider than this floor division's -- copying the adjustment
    # without the extra bit moved every quotient one exponent (27 of 30)
    if q == 0:
        return 0, 0
    return _gfp_pack(sign, exp, q << (_GFP_GUARD - 1), m)


def _gfp_fix(hi, lo, roundpos, dbl):
    """G to integer, single (71 bits down to 36) or double, or None when it
    will not fit -- including by rounding, which the final range check is for.
    Truncation toward zero; rounding as FIXR, an exact half toward positive."""
    neg, exp, frac = _gfp_unpack(hi, lo)
    if frac == 0 and exp == 0:
        return 0
    if exp > _GFP_BIAS + (70 if dbl else 35):
        return None
    shift = exp - _GFP_BIAS - _GFP_FBITS
    rem = half = 0
    if shift >= 0:
        m = frac << shift  # at most eleven places
    elif -shift >= 120:
        m = 0
    else:
        m = frac >> (-shift)
        rem = frac & ((1 << (-shift)) - 1)
        half = 1 << (-shift - 1)
    r = -m if neg else m
    if roundpos and half:
        if not neg and rem >= half:
            r += 1
        elif neg and rem > half:
            r -= 1
    lim = 1 << (70 if dbl else 35)
    if r >= lim or r < -lim:
        return None  # too big to fix
    return r


def _fp_fix(w, roundpos):
    """FIX / FIXR: the integer part of a float, or None when it will not fit.

    None means the exponent puts the value past 2^35, where the processor
    stores NOTHING and raises AROV -- a magnitude a 36-bit accumulator cannot
    hold, which the program is expected to notice from the flag.

    FIXR rounds to nearest with an exact half going toward POSITIVE, which is
    not symmetric and is the part worth stating: the signed value has already
    truncated toward zero, so a positive number goes up FROM a half while a
    negative one goes down only PAST it.  -1.5 fixes to -1 and -1.6 to -2.
    Adding one to a negative at the half instead takes -1.5 to 0.  (apsim's
    first implementation had that wrong and SIMH caught it; the edge is
    oracle-checked there, which is why it is written out rather than inferred.)
    """
    if w == 0o400000000000:
        # The self-negating word: bits 1-8 are 0, and a NEGATIVE float's
        # exponent is their ones' complement -- 255, a magnitude far past
        # 2^35.  Unpacking through negation reads it as zero instead (the
        # negation is a fixed point).  KLH10: AC untouched, AROV, for FIX
        # and FIXR both (2026-08-28).
        return None
    neg, exp, frac = _fp_unpack(w)
    if frac == 0 and exp == 0:
        return 0
    if exp > _FP_BIAS + 35:
        return None
    shift = exp - _FP_BIAS - _FP_FBITS  # the fraction scaled by 2^shift
    if shift >= 0:
        m = 0 if shift >= 63 else frac << shift
    elif -shift >= 63:
        m = 0
    else:
        m = frac >> (-shift)
    r = -m if neg else m
    if roundpos and shift < 0 and -shift < 63:
        rem = frac & ((1 << (-shift)) - 1)
        half = 1 << (-shift - 1)
        if not neg and rem >= half:
            r += 1  # 1.5 -> 2
        elif neg and rem > half:
            r -= 1  # -1.6 -> -2, but -1.5 -> -1
    return _word(r)


def _fp_fltr(w):
    """FLTR: integer to float, ROUNDED -- the integer is the fraction scaled
    by 2^27, so the exponent is the bias plus the fraction width.

    THIS WAS THE ONE PLACE THIS EMULATOR DISAGREED WITH APSIM, and the only
    time the disagreement has run that direction.  apsim's fp_fltr shifted the
    integer magnitude up by FP_GUARD (32) into a uint64_t, so an integer
    needing more than 32 bits lost its top bits: 372444064340, a 35-bit value,
    came back 89% low -- 89 of 150 random cases, common rather than a corner.
    Verified rather than argued: masking the shifted value to 64 bits
    reproduced apsim's answer exactly, and Python's unbounded ints are the only
    reason it was visible from here at all.

    FIXED THERE NOW (2455883's sibling), and fixed by widening the accumulator
    to unsigned __int128 rather than patching the site, so the whole class is
    gone instead of the instance.  Kept written down because the reason it
    survived matters more than the bug: FLTR is 0127, inside the 0100-0131
    block the SIMH differential excludes as "KL additions" -- but a KS10 HAS
    FLTR, so the oracle existed and a range boundary is the only thing that
    hid an 89%-wrong instruction.  The test below still asserts against
    ARITHMETIC rather than a simulator, since that is what caught it.
    """
    i = _sgn(w)
    if i == 0:
        return 0
    neg = i < 0
    return _fp_pack(neg, _FP_BIAS + _FP_FBITS, (-i if neg else i) << _FP_GUARD, 1)


def _fp_mul(a, b, rnd, m=None):
    an, ae, af = a
    bn, be, bf = b
    if af == 0 or bf == 0:
        return 0
    prod = (af * bf) << (_FP_GUARD - _FP_FBITS)
    return _fp_pack(an != bn, ae + be - _FP_BIAS, prod, rnd, m)


def _kl_fp1(m, op, acw, memw):
    """FAD/FSB/FMP families -- the KL10 register algorithm (kx10_cpu.c, the
    fadd/fnorm path, KL arms only).

    Returns (result_word, low_word_or_None): the low word is present exactly
    for the LONG forms (index 1), already in the era software format (its
    exponent 27 below the high word's, always positive).

    WHAT THE REGISTER SHAPE BUYS over the exact arithmetic it replaced,
    measured against a pdp10-kl build before the port: one-ULP divergences on
    CLOSE-EXPONENT adds (the machine truncates its working register to a
    finite guard -- the `&= ~077` below keeps "one extra bit", not every
    bit), and the SIGN-ONLY operand 400000000000, which exact unpacking
    reads as zero and the machine reads as a real value (the sign smear
    gives it a nonzero working form; a sign-only MULTIPLY operand is
    explicitly BIT9 with the exponent bumped).  The rounding forms' negative
    tie exclusions are the reference's, kept verbatim.

    Register model: 64-bit working register, mantissa scaled << 34 -- one
    LESS than the D group's 35, which is why this function does not share
    _kl_dfad's helpers.
    """
    FMASK = W36
    SMASK, MMASK = 1 << 35, (1 << 27) - 1
    BIT9 = 1 << 26
    FPS, FPN, FP1 = 1 << 62, 1 << 61, 1 << 60
    FPRMASK = (1 << 34) - 1
    FPRBIT1, FPRBIT2 = 1 << 34, 1 << 33
    RMASK, RSIGN = (1 << 18) - 1, 1 << 17
    F64 = (1 << 64) - 1
    fam = (op - 0o140) >> 3
    idx = op & 7
    rnd = bool(op & 4)
    flag1 = False
    # (the C also keeps flag3, the shifted-out bit -- only the PDP-6 arms
    # ever read it back, so the KL port does not carry it)
    nrf = False
    sc = 0
    mq = 0

    def smear(w):
        return (w | (0o377 << 27)) if w & SMASK else (w & MMASK)

    if fam == 2:  # FMP: exponents summed, operands made positive
        br, ar = acw, memw
        sc = ((0o777 if br & SMASK else 0) ^ (br >> 27)) & 0o777
        scad = ((0o777 if ar & SMASK else 0) ^ (ar >> 27)) & 0o777
        if sc & 0o400:
            sc |= 0o777000
        if scad & 0o400:
            scad |= 0o777000
        sc = (sc + scad + (RMASK ^ 0o200) + 1) & RMASK
        if ar & SMASK:
            if (ar & MMASK) == 0:
                ar = BIT9
                sc += 1
            else:
                ar = ((ar ^ FMASK) + 1) & FMASK
            flag1 = True
        if br & SMASK:
            if (br & MMASK) == 0:
                br = BIT9
                sc += 1
            else:
                br = ((br ^ FMASK) + 1) & FMASK
            flag1 = not flag1
        ar = ((ar & MMASK) * (br & MMASK)) << 7
        if flag1:
            ar = ((ar ^ F64) + 1) & F64
    else:  # FAD, or FSB as FAD of the negated memory operand
        br, ar = acw, memw
        if fam == 1:
            br, ar = ((ar ^ FMASK) + 1) & FMASK, br
        # which operand shifts, decided in 9-bit exponent arithmetic
        sc = (br >> 27) & 0o777
        if (br & SMASK) == (ar & SMASK):
            scad = sc + (((ar >> 27) & 0o777) ^ 0o777) + 1
        else:
            scad = sc + ((ar >> 27) & 0o777)
        scad &= 0o777
        if bool(br & SMASK) == bool(scad & 0o400):
            ar, br = br, ar
        if (scad & 0o400) == 0:
            if (ar & SMASK) == (br & SMASK):
                scad = ((scad ^ 0o777) + 1) & 0o777
            else:
                scad ^= 0o777
        elif (ar & SMASK) != (br & SMASK):
            scad = (scad + 1) & 0o777
        sc = (0o377 if ar & SMASK else 0) ^ ((ar >> 27) & 0o377)
        if sc & 0o400:
            sc |= 0o777000
        ar = smear(ar) << 34 & F64
        br = smear(br) << 34 & F64
        if scad & 0o400:  # shift the smaller right, sign-filling
            scad = 0o1000 - scad
            if scad < 61:
                fill = F64 if br & FPS else 0
                br = ((br >> scad) | (fill << (61 - scad))) & F64
            elif scad < 65:
                br = F64 if br & FPS else 0
            else:
                br = 0
        ar = (ar + br) & F64
        flag1 = bool(ar & FPS)

    # fnorm
    if bool(ar & FPS) != bool(ar & FPN):
        sc += 1
        ar = (ar & (1 << 63)) | (ar >> 1)
    if ar:
        # The reference's guard truncation, kept verbatim -- and, on these KL
        # arms, PROVABLY OUTPUT-INVISIBLE, which a mutation test flagged and
        # analysis confirmed rather than excused: bits 0-5 of the working
        # register are nonzero only when the exponent gap is >= 29 (both
        # operands arrive shifted << 34, so smaller gaps leave zeros there),
        # while reaching the result needs a left-normalisation of >= 28,
        # which requires NEAR-EQUAL operands -- the two conditions cannot
        # hold at once, and the long forms' low word discards its bottom
        # seven bits anyway (mq >>= 7).  Probed at gaps 29-34 against the
        # pdp10-kl build: identical with and without.  It stays because the
        # C keeps it for all CPUs and dropping reference lines that "cannot
        # matter" is how ports drift.
        ar &= ~0o77 & F64
        if op != 0o130:  # UFA stops unnormalised
            while True:
                while ar and bool(ar & FPS) == bool(ar & FPN) == bool(ar & FP1):
                    sc -= 1
                    ar = (ar << 1) & F64
                if (ar & 0o000777777777600000000000) == (FPS | FPN):
                    sc += 1
                    ar = (ar & (1 << 63)) | (ar >> 1)
                if not nrf and rnd and ar & FPRBIT2:
                    # FADR/FSBR/FMPR do not round a negative at an exact tie
                    if not ar & FPS or (ar & FPRMASK) != FPRBIT2:
                        f = bool(ar & FP1)
                        ar += FPRBIT1
                        nrf = True
                        ar &= ~FPRMASK & F64
                        if bool(ar & FP1) != f:
                            sc += 1
                            ar = (ar & (1 << 63)) | (ar >> 1)
                        continue
                break
        mq = ar & FPRMASK
        ar >>= 34
        if flag1:
            ar |= SMASK
    else:
        ar = mq = 0
        sc = 0
    if sc & 0o400:
        m.f_arov = m.f_fov = m.f_trap1 = 1
        if sc & RSIGN:
            m.f_fxu = 1
    scad = sc ^ (0o377 if ar & SMASK else 0)
    ar &= SMASK | MMASK
    ar |= (scad & 0o377) << 27
    lo = None
    if idx == 1:  # the LONG forms' low word, era software format
        sc = (sc + (0o777 ^ 26)) & 0o777
        if sc & 0o400:
            mq = 0
        mq = (mq >> 7) & MMASK
        if mq:
            mq |= (sc & 0o377) << 27
        lo = mq
    if (ar & MMASK) == 0:
        ar = 0
    return ar & FMASK, lo


def _kl_fdvl(m, brw, mqw, arw):
    # ORACLE NOTE (2026-08-28): pdp10-kl, and only pdp10-kl.  KLH10's
    # FDVL is a synthesis -- op10dfdv plus a KA-format conversion -- whose
    # "remainder" is not the mathematical remainder; this port's answer
    # IS dividend - q*divisor exactly (rational-arithmetic check, 20/20),
    # so the KLH10 divergence there is KLH10's, by construction.
    """FDVL -- the KA/KI/KL register algorithm (kx10_cpu.c case 0171's shared
    arm; only the KS traps it and only the PDP-6 has a different one).

    ``brw``/``mqw`` are the double dividend (AC, AC+1), ``arw`` the divisor;
    returns (quotient, remainder) or None for the divide check, which stores
    nothing.  This exists because a KA-FITTED long divide is not a KL one:
    apsim's software-format FDVL, exact against 720 pdp10-ka cases, differs
    from a pdp10-kl build in 4 of 12 -- a different quotient/remainder SPLIT,
    not a rounding gap (measured by the apsim session).  pymdl's KA model
    keeps the pdp10-ka-fitted path; the KL model gets this one.
    """
    FMASK = W36
    SMASK, MMASK = 1 << 35, (1 << 27) - 1
    BIT8, BIT9 = 1 << 27, 1 << 26
    flag1 = flag3 = False
    br, mq, ar = brw, mqw, arw
    sc = ((0o777 if br & SMASK else 0) ^ (br >> 27)) & 0o777
    sc += ((0 if ar & SMASK else 0o777) ^ (ar >> 27)) & 0o777
    sc = (sc + 0o201) & 0o777
    fe = (((0o777 if br & SMASK else 0) ^ (br >> 27)) & 0o777) - 26
    if br & SMASK:
        mq = (((mq ^ FMASK) & FMASK) + 1) & MMASK
        br = (br ^ FMASK) & FMASK
        if mq == 0:
            br = br + 1
        flag1 = flag3 = True
    mq &= MMASK
    if ar & SMASK:
        ar = (((ar ^ FMASK) & FMASK) + 1) & FMASK
        flag1 = not flag1
    ar &= MMASK
    br &= MMASK
    if br >= (ar << 1):  # divide check: three flags, nothing stored
        m.f_arov = m.f_nodiv = m.f_fov = m.f_trap1 = 1
        return None
    br = (br << 27) + mq
    ar <<= 27
    ad = 0
    if br < ar:
        br <<= 1
        sc -= 1
        fe -= 1
    for _ in range(27):
        ad <<= 1
        if br >= ar:
            br -= ar
            ad |= 1
        br <<= 1
    mq = br >> 28
    ar = ad
    sc += 1
    fxu_hold = False
    if ar != 0:
        if ar & BIT8:
            sc += 1
            fe += 1
            ar >>= 1
        while not ar & BIT9:
            ar <<= 1
            sc -= 1
        if (bool(sc & 0o400)) != (bool(sc & 0o200)):
            fxu_hold = True
        if flag1:
            ar = ((ar ^ MMASK) + 1) | SMASK
    elif flag1:
        fe = sc = 0
    else:
        ar = 0
        sc = 0
        fe = 0
    if sc & 0o400:
        m.f_arov = m.f_fov = m.f_trap1 = 1
        if not fxu_hold:
            m.f_fxu = 1
    scad = sc ^ (0o377 if ar & SMASK else 0)
    ar &= SMASK | MMASK
    ar |= (scad & 0o377) << 27
    if mq != 0:
        mq &= MMASK
        if flag3:
            mq = ((mq ^ MMASK) + 1) | SMASK
        if fe < 0:
            mq = 0
            fe = 0
        elif flag3:
            fe ^= 0o377
        mq |= (fe & 0o377) << 27
    return ar & FMASK, mq & FMASK


def _kl_fdv(m, br, ar, rnd):
    """FDV family, the KL10 register algorithm (kx10_cpu.c case 0170, KL arms).

    ``br`` is the dividend word (the AC), ``ar`` the divisor word; the return
    is the quotient word, or None when the machine STORES NOTHING -- which is
    two distinct cases: the divide check (dividend fraction at least twice the
    divisor's; three flags say so) and a ZERO-FRACTION DIVIDEND, which simply
    ends the instruction with no store and no flags.

    This replaced an exact division with guard bits.  apsim's note had already
    measured that version one ULP off SIMH in about two of five cases --
    "the machine develops a 27-bit quotient directly and decides the last bit
    from the remainder it still holds" -- and the reference shows the actual
    shape: a 29-bit quotient, an arithmetic shift, the R-forms' round whose
    lost low bit is RE-INJECTED once if normalization shifts left, and the
    sign-only operand 400000000000 DEFINED as a power of two (BIT9 with the
    exponent decremented) rather than treated as garbage.  Reachability note:
    unlike the D group, which MDL cannot emit (FLOAT is one word), ANY MDL
    float division lands here -- over a measured 197M-instruction MDL+game
    run the floating point count was zero, but a program that divides floats
    has no other door.
    """
    SMASK, MMASK = 1 << 35, (1 << 27) - 1
    BIT9 = 1 << 26
    RMASK, RSIGN = (1 << 18) - 1, 1 << 17
    flag1 = False
    sc = ((0o777 if br & SMASK else 0) ^ (br >> 27)) & 0o777
    scad = ((0o777 if ar & SMASK else 0) ^ (ar >> 27)) & 0o777
    if (br & MMASK) == 0 and br != 0:
        if br == SMASK:  # sign-only: defined, a negative power of two
            br = BIT9
            sc -= 1
        elif m.cpu_ka:
            # the KA build stores NOTHING for a zero-fraction dividend, junk
            # exponent bits and all; the KL (KLH10) stores the quotient 0 --
            # each model pinned to its own oracle
            return None
        # any other zero fraction flows through and stores the quotient 0,
        # junk exponent bits and all -- KLH10's shape; kx10 stores NOTHING
        # here and the old pin followed it (the two disagree, undocumented
        # either way; the emulator with edit 37 and the PRM Note on its
        # side wins the tie)
    if br & SMASK:
        br = ((br ^ W36) + 1) & W36
        flag1 = True
    if ar & SMASK:
        if (ar & MMASK) == 0:
            ar = BIT9
            sc -= 1
        else:
            ar = ((ar ^ W36) + 1) & W36
        flag1 = not flag1
    # the KL's 18-bit exponent arithmetic, signs extended
    if sc & 0o400:
        sc |= 0o777000
    if scad & 0o400:
        scad |= 0o777000
    sc = (sc + ((RMASK ^ scad) + 1) + 0o201) & RMASK
    ar &= MMASK
    br &= MMASK
    if br >= (ar << 1):  # divide check
        m.f_arov = m.f_nodiv = m.f_fov = m.f_trap1 = 1
        return None
    # The quotient is developed POSITIVE at full precision and the
    # normalized 27-bit window is taken from it -- everything below the
    # window, plus the division remainder, is the remainder for the sign
    # rule.  (A first port kept kx10's shift sequence with the negate
    # removed and LOST the lowest true bit whenever the quotient needed a
    # left normalize: two right-shifts dropped it and the normalize injected
    # a zero, one ulp against KLH10 on a fifth of normalized divides.)
    #
    # The sign lands at the very end, by the rule in the Processor
    # Reference Manual's Note to FDV (p. 2-23): on a KL (and KS) a negative
    # quotient with a NONZERO remainder is the ONES' complement of the
    # magnitude -- the high-order part of the infinite-precision quotient,
    # exactly as KLX microcode edit 37 words it -- and the two's complement
    # only when the division was exact.  On a KA or KI it is always the
    # two's complement.  kx10's KL arm negates FIRST and shifts after,
    # which is the KA/KI rule: pdp10-kl agreed with pymdl here because
    # both were wrong the same way, one ulp toward zero on most negative
    # quotients (KLH10 flags differential + the microcode revision history,
    # 2026-08-28).  FDVR rounds the MAGNITUDE half-up and takes the two's
    # complement always.
    qfull, remainder = divmod(br << 60, ar)
    if qfull != 0:
        t = qfull.bit_length() - 1
        if rnd:
            q = (qfull >> (t - 26)) + ((qfull >> (t - 27)) & 1)
            if q >> 27:  # rounding carried past the top: renormalize down
                q >>= 1
                t += 1
        else:
            q = qfull >> (t - 26)
            remainder |= qfull & ((1 << (t - 26)) - 1)
        sc += t - 60
    else:
        q = 0
        sc = 0
        flag1 = False
    if sc & 0o400:
        m.f_arov = m.f_fov = m.f_trap1 = 1
        if sc & RSIGN:
            m.f_fxu = 1
    q |= (sc & 0o377) << 27
    if flag1 and q:
        if rnd or remainder == 0 or m.cpu_ka:
            # two's complement -- FDVR always, an exact division always, and
            # the KA ALWAYS: the Note's own sentence is "on KA+KI it is
            # always the two's complement", and pdp10-ka answers toward zero
            # on every normalized negative draw (7/12 differed until gated)
            q = ((q ^ W36) + 1) & W36
        else:
            q = q ^ W36  # ones' complement: the floor, per the Note (KL, KS)
    return q & W36


# The PC-word flags (Processor Reference Manual, "Program Flags").  They live
# in the LEFT half of the word JSR/JSP/JSA/PUSHJ store and JRSTF restores, and
# they are the whole reason those instructions were agreeing with apsim only by
# accident: pymdl modelled none of them, so it stored a zero left half and every
# comparison happened to start with no flag set.
#
# CRY1 is the carry out of bit 1 (into the sign), CRY0 the carry out of bit 0;
# their DISAGREEMENT is arithmetic overflow, which is why they are kept
# separately rather than derived.
_FL_AROV = 0o400000
_FL_CRY0 = 0o200000
_FL_CRY1 = 0o100000
_FL_FOV = 0o040000
_FL_FPD = 0o020000
_FL_USER = 0o010000
# No Divide is PC-word bit 000040.  This said 000400 -- which is TRP2 -- so
# every divide check set the Trap-2 flag and left No Divide clear: a program
# testing a stored PC word for a failed divide would find nothing there and a
# spurious trap request beside it.  The same wrong bit sat in apsim, found
# when its -x mode learned to print the flags (kx10_defs.h carries the PC-word
# positions: NODIV 000040, TRP2 000400).  TRP1/TRP2 are not modelled here.
_FL_NODIV = 0o000040
_FL_FXU = 0o000100
_FL_TRP1 = 0o000200  # arithmetic overflow trap request: set WITH AROV
_FL_TRP2 = 0o000400  # pushdown overflow trap request -- NOT AROV (KLH10)


class Machine:
    def __init__(self, services=None, budget=5_000_000):
        self.ac = [0] * 16
        self.core = {}  # addr -> 36-bit word
        self.pc = 0
        # the program flags; see _FL_* above.  Kept as plain ints so a handler
        # can set one without ceremony, packed only when an instruction stores
        # or reads them.
        self.f_arov = self.f_cry0 = self.f_cry1 = 0
        self.f_fov = self.f_fpd = self.f_nodiv = self.f_fxu = 0
        self.f_trap1 = self.f_trap2 = 0
        self._irw = 0
        # WHICH PROCESSOR THIS IS, and the default is load-bearing rather
        # than arbitrary: a KL10, the machine the era compiler's output was
        # built for.  The per-model differences are real -- POP into its own
        # pointer, the long-form FP arithmetic (software-format on the KA,
        # register-level on the KL), the alignment guard at long range (a
        # measured KS/KL split sits in tests/test_pdp10.py).  One inherited
        # claim died here: this comment first said a KL10 TRAPS FADL and
        # friends and that diagnostics detect the machine that way -- a
        # pdp10-kl build EXECUTES them, and the trap note is the KS10's.
        # Refusing what the modelled machine refuses still matters; the list
        # of what it refuses has to come from measurement, not comments.
        #
        # THE KA MODEL HAS ITS OWN FLAGS DIFFERENTIAL since 2026-08-28
        # (tools/kl10_difftest.py ka_flags_group, against a pdp10-ka build),
        # which split eight more behaviours by model or fixed them outright:
        # JRSTF/JEN restore from the address chain (a pymdl defect on both
        # models); the KA multiply mill and its -2^35 non-commutativity; the
        # KA's full-word 1,,1 stack step with the carry between halves; BLT
        # leaving the accumulator; 133 meaning IBP whatever the AC field;
        # sign-plus-magnitude shift counts; FDV negative quotients toward
        # zero and no store for a zero-fraction dividend; no trap flags in a
        # KA PC word.  DFN turned out identical on both models (surgery),
        # retiring an apsim-derived KA arm.  Each is noted at its site and
        # pinned in tests/test_pdp10.py.
        self.cpu_ka = False
        self.services = services or {}  # addr -> fn(machine)
        self.uuo = None  # fn(machine, op, ac, e) for opcodes 1-77
        # JSYS (0104) is to a Tenex/TOPS-20 program what .CALL is to an ITS
        # one, and it gets the same shape: a hook the host installs, a named
        # fault when nothing has.  pymdl is the superset of ITS v55 and Tenex
        # v105, so the door is load-bearing even while nothing walks through
        # it -- a Tenex-side host supplies the monitor, the engine only
        # supplies the instruction.  fn(machine, e) -> bool, like _its_call.
        self.jsys = None
        self.breaks = None  # set of PC breakpoints (the mini-DDT's)
        self.on_break = None  # fn(machine) -- the DDT stop
        self._bp_skip = None  # resume past a just-hit breakpoint
        self.budget = budget
        self.steps = 0
        self._wr_journal = None  # armed per outermost entry: addresses
        # written while compiled code can run,
        # so the exit reflect touches only them
        # ITS paging, as far as CORBLK exposes it (see _its_corblk).  Empty
        # for every run that never maps a page, which is nearly all of them --
        # the truth test below costs one dict lookup and keeps rd/wr flat.
        self.pagemap = {}  # page -> the page it is mapped ONTO
        self.shared = set()  # pages a CORBLK made shared

    # -- memory (addresses 0-15 are the ACs, as on the machine) -------------
    def rd(self, a):
        a &= W18
        if a < 16:
            return self.ac[a]
        if self.pagemap:
            a = self._through(a)
        return self.core.get(a, 0)

    def wr(self, a, w):
        a &= W18
        if a < 16:
            self.ac[a] = w & W36
        else:
            if self.pagemap:
                a = self._through(a)
            self.core[a] = w & W36
            j = self._wr_journal
            if j is not None:
                j.add(a)

    def _through(self, a):
        """Resolve an address through the CORBLK page map.  A mapped page is
        an ALIAS, not a copy: ITS maps the same physical page into both names,
        so a write through either is visible through the other."""
        p = self.pagemap.get(a >> 10)
        return a if p is None else ((p << 10) | (a & 0o1777))

    # -- effective address ---------------------------------------------------
    # A KA10 chases indirect addresses forever, and so did this: an unbounded
    # `while True`.  Faithful, and a terrible failure mode for an emulator used
    # as an ORACLE -- a word whose indirect bit points at itself turns a bug
    # into a silent hang with no information in it.  That is not hypothetical:
    # the era-compiled code for an "ARGS" function reaches
    # `PUSHJ P,@0(A)` with A holding the address of that very instruction, and
    # the whole thing presented as "the run timed out".  Locating it took an
    # afternoon; the bound below would have named it in seconds.
    #
    # 64 is far past any legitimate chain (the era's own code nests two or
    # three deep) and the error says WHERE, so the diagnosis is the message
    # rather than a timeout somebody has to reconstruct.
    _EA_LIMIT = 64

    def ea(self, i, x, y):
        e = (y + (self.rd(x) if x else 0)) & W18
        if not i:
            return e  # the common case, with no counter in it
        n = 0
        while True:
            w = self.rd(e)
            n += 1
            if n > self._EA_LIMIT:
                raise MDLError(
                    "PDP-10 indirect address chain does not terminate "
                    "(PC=%o, @%o = %012o)" % ((self.pc - 1) & W18, e, w)
                )
            i, x, y = (w >> 22) & 1, (w >> 18) & 0o17, w & W18
            e = (y + (self.rd(x) if x else 0)) & W18
            if not i:
                return e

    # -- stacks (both-halves increment, the AOBJN-counter convention) -------
    def _halves_step(self, w, d):
        """Add d to each half of w -- per-half on the KI and later, ONE
        36-bit add of d,,d on the KA10, where a carry out of the right half
        propagates into the left.

        The per-half rule was matched to apsim/SIMH first ("0o400000,,0 pops
        to 377777,,777777, not 377776,,777777") and is right for the KL; the
        KA flags differential then showed pdp10-ka answering 177776,,777777
        for 200000,,0 minus 1,,1 -- the carry DOES propagate there, the
        documented KA/KI split that era MACRO code leaned on.  Shared by
        PUSH, POP, PUSHJ, AOBJP and AOBJN: five instructions on one model
        question, now split by cpu_ka.
        """
        if self.cpu_ka:
            return _word(w + d * 0o1000001)
        return _word((((w >> 18) + d) & W18) << 18 | (((w & W18) + d) & W18))

    def _push(self, sp_ac, w):
        sp = self._halves_step(self.ac[sp_ac], 1)
        # The store lands BEFORE the pointer writes back: a stack pointer
        # aimed into the accumulators ends as the POINTER, not the pushed
        # word -- KLH10 leaves 1,,3 in AC3 after PUSH 3, with 0,,2 there
        # (flags differential, 2026-08-28).  The old order gave the word.
        self.wr(sp & W18, w)
        self.ac[sp_ac] = sp
        if (sp >> 18) == 0:
            # Pushdown overflow raises the TRAP 2 request and nothing else --
            # NOT arithmetic overflow.  KLH10: flags stay clear of AROV when
            # the count crosses zero (flags differential, 2026-08-28); this
            # set f_arov, so a JSP after a full stack claimed an overflow the
            # machine never had.
            self.f_trap2 = 1

    def _pop(self, sp_ac):
        sp = self.ac[sp_ac]
        w = self.rd(sp & W18)
        self.ac[sp_ac] = self._halves_step(sp, -1)
        return w

    # -- byte pointers -------------------------------------------------------
    @staticmethod
    def _bp_fields(bp):
        return (bp >> 30) & 0o77, (bp >> 24) & 0o77, bp

    def _bp_incr(self, bp):
        p, s, w = self._bp_fields(bp)
        p -= s
        if p < 0:
            p = 36 - s
            w = (w & ~W18 & W36) | ((w + 1) & W18)
        return (w & ~(0o77 << 30) & W36) | ((p & 0o77) << 30)

    def _bp_load(self, bp):
        p, s, _ = self._bp_fields(bp)
        e = self.ea((bp >> 22) & 1, (bp >> 18) & 0o17, bp & W18)
        return (self.rd(e) >> p) & ((1 << s) - 1)

    def _bp_deposit(self, bp, val):
        p, s, _ = self._bp_fields(bp)
        e = self.ea((bp >> 22) & 1, (bp >> 18) & 0o17, bp & W18)
        mask = ((1 << s) - 1) << p
        self.wr(e, (self.rd(e) & ~mask & W36) | ((val << p) & mask))

    # -- run loop ------------------------------------------------------------
    def run(self):
        try:
            while True:
                svc = self.services.get(self.pc)
                if svc is not None:
                    svc(self)
                    continue
                if self.breaks:
                    # a DDT breakpoint (ch7.2 RBREAK): stop BEFORE the
                    # instruction; _bp_skip lets the proceed execute it
                    if self.pc in self.breaks and self.pc != self._bp_skip:
                        self._bp_skip = self.pc
                        if self.on_break is not None:
                            self.on_break(self)
                    elif self._bp_skip is not None and self.pc != self._bp_skip:
                        self._bp_skip = None
                self.step()
        except Halt as h:
            return h.reason

    def jump(self, addr):
        addr &= W18
        self.pc = addr

    def step(self):
        self.steps += 1
        if self.steps > self.budget:
            raise MDLError("PDP-10 execution exceeded its instruction budget")
        w = self.rd(self.pc)
        self.pc = (self.pc + 1) & W18
        op = (w >> 27) & 0o777
        ac = (w >> 23) & 0o17
        self._irw = w  # JRSTF re-walks this word's address chain for flags
        e = self.ea((w >> 22) & 1, (w >> 18) & 0o17, w & W18)
        self.exec_op(op, ac, e)

    # -- program flags --------------------------------------------------------
    def _ea_flags_word(self):
        """The left half of the LAST word in the effective-address
        calculation: the final indirect word, else the final index register,
        else the instruction word itself -- which is where JRSTF (and JEN)
        find the flags they restore (Processor Reference Manual, JRST).

        pymdl read C(E) instead, so `JRSTF @777' restored the flags from
        whatever word 777 POINTED AT -- the next instruction, in the KA
        differential's layout, which is how this surfaced: every KA row
        differed in the JSP-stored flags word at once (2026-08-28).  The KL
        flags harness never caught it because its pymdl side preloaded the
        flags directly instead of executing the JRSTF.
        """
        w = self._irw
        i, x, y = (w >> 22) & 1, (w >> 18) & 0o17, w & W18
        last = w
        while i:
            e = (y + (self.rd(x) if x else 0)) & W18
            last = self.rd(e)
            i, x, y = (last >> 22) & 1, (last >> 18) & 0o17, last & W18
        if x:
            last = self.rd(x)
        return (last >> 18) & W18

    def flags_pack(self):
        """The flags as the left half of a stored PC word.

        USER is always set: this is a user-mode machine, exactly as apsim's is,
        and era code stored by JSR/JSP sees itself running as a user.
        """
        f = _FL_USER
        for bit, on in (
            (_FL_AROV, self.f_arov),
            (_FL_CRY0, self.f_cry0),
            (_FL_CRY1, self.f_cry1),
            (_FL_FOV, self.f_fov),
            (_FL_FPD, self.f_fpd),
            (_FL_NODIV, self.f_nodiv),
            (_FL_FXU, self.f_fxu),
        ):
            if on:
                f |= bit
        if not self.cpu_ka:  # the KA10 has no trap flags in its PC word
            for bit, on in ((_FL_TRP1, self.f_trap1), (_FL_TRP2, self.f_trap2)):
                if on:
                    f |= bit
        return f

    def flags_unpack(self, f):
        """Restore the flags from a stored PC word's left half (JRSTF)."""
        self.f_arov = 1 if f & _FL_AROV else 0
        self.f_cry0 = 1 if f & _FL_CRY0 else 0
        self.f_cry1 = 1 if f & _FL_CRY1 else 0
        self.f_fov = 1 if f & _FL_FOV else 0
        self.f_fpd = 1 if f & _FL_FPD else 0
        self.f_nodiv = 1 if f & _FL_NODIV else 0
        self.f_fxu = 1 if f & _FL_FXU else 0
        self.f_trap1 = 1 if f & _FL_TRP1 else 0
        self.f_trap2 = 1 if f & _FL_TRP2 else 0

    def _add36(self, a, b, cin=0):
        """a + b + cin, setting CRY0, CRY1 and AROV.

        The carry in is how the machine subtracts and negates: SUB adds the
        ONES' complement plus one and takes the carries from THAT addition, so
        X - 0 sets CRY0 and CRY1 where forming the two's complement first
        gives X + 0 and sets neither.  Measured against SIMH once apsim's -x
        printed the flags: MOVN of zero answers 310000, not 010000.
        """
        cry1 = ((a & ~(1 << 35) & W36) + (b & ~(1 << 35) & W36) + cin) >> 35 & 1
        sa = 1 if a & (1 << 35) else 0
        sb = 1 if b & (1 << 35) else 0
        cry0 = (sa + sb + cry1) >> 1
        # The carry flags are STICKY: an instruction can set them and nothing
        # but JFCL/JRSTF (or a stored-PC restore) clears them.  This assigned
        # them, so an ADD with no carry erased a CRY1 an earlier one had left
        # -- the first thing the KLH10 flags differential saw (2026-08-28).
        self.f_cry1 |= cry1
        self.f_cry0 |= cry0
        if cry0 != cry1:
            self.f_arov = self.f_trap1 = 1
        return (a + b + cin) & W36

    def _sub36(self, a, b):
        """a - b: the ones' complement and a carry in.

        This subsumes the -2^35 case that used to be special-cased here: the
        complement of 400000000000 is 377777777777, the carry in makes 2^35,
        CRY1 disagrees with CRY0, and AROV follows -- what the manual asserts,
        arrived at rather than hand-coded.
        """
        return self._add36(a, (~b) & W36, 1)

    def _neg36(self, a):
        """-a: the machine negates the way it subtracts, so the -2^35 flags
        (CRY1 without CRY0, hence AROV) FALL OUT of the general rule instead
        of being asserted from the manual."""
        return self._add36(0, (~a) & W36, 1)

    # -- instruction dispatch -------------------------------------------------
    def exec_op(self, op, ac, e):
        """Dispatch one instruction to its family handler.

        This was a 317-line if/elif chain of 83 comparisons.  The families are
        DISJOINT -- 35 handlers claiming 309 of the 512 opcodes with zero
        overlap, verified by evaluating each test over the whole opcode space
        -- so a table is exactly equivalent to the chain and cannot reorder
        anything.  The win is readability: each family is a named method you
        can find by octal opcode, the way a PDP-10 reference is indexed.

        The win is ONLY readability, and two earlier claims about the speed
        were both wrong.  The chain was frequency-ordered (the full-word MOVE
        class first), so "every instruction averaged ~40 tests" -- which this
        docstring used to say -- was never true.  Nor is the table 25% slower,
        which the commit that introduced it reported from two samples.
        Measured properly, interleaved A/B over the era compiles, n=16 each:

          median +0.2%, mean +1.4%, permutation p = 0.43

        i.e. nothing.  The reason nothing was ever going to show up here is
        the shape of the workload, not the tightness of the dispatch: across
        those compiles the emulator runs 1,860,240 instructions, and exec_op
        plus every handler is 5.8% of total time (1.25s chain vs 1.21s table).
        A dispatch change cannot move the total by more than about 1.5% even
        if it were dramatically worse, so this is not a place to optimise --
        it is a place to be readable.  Measure before believing either claim.

        CORROBORATED 2026-08-29 by an independent instrument,
        tools/emubench.py: a callback-free instruction loop runs at 0.62
        us/instruction, against the 0.65 us this docstring's A/B implies --
        and an EC_RAW era build executes 972,593 instructions, so the WHOLE
        EMULATOR is ~0.6s of a ~10s build, about 6%.  Beware the opposite
        error to this docstring's: a cProfile reads as though the emulator
        were HALF the build, because step() is re-entrant (emulated code
        calls back into MDL) and cumulative time charges every callback's
        interpreter work here.
        """
        # the UUO trap is the one test that is NOT pure opcode dispatch: it
        # depends on whether a UUO handler is installed, so it stays a guard.
        if 1 <= op <= 63 and self.uuo is not None:
            return self._op_uuo(op, ac, e)
        h = _OP_DISPATCH.get(op)
        if h is not None:
            return h(self, op, ac, e)
        # (op, pc) -- NOT a preformatted string.  e4b4b39's dispatch-table
        # rewrite passed one argument to a two-argument constructor, so for a
        # month every unimplemented opcode raised TypeError from inside the
        # exception instead of the named error whose whole purpose is to say
        # WHICH opcode is missing.  Nothing caught it because no test reaches
        # for an opcode pymdl lacks; the apsim instruction differential did,
        # by reaching for 36 of them.
        raise UnimplementedInstruction(op, (self.pc - 1) & W18)

    # full-word move class: 200-217 (MOVE/MOVS/MOVN/MOVM x -/I/M/S).
    # Basic/immediate transform C(E)/0,,E into AC; to-memory (M) writes
    # the transform of C(AC); self (S) transforms C(E) in place.
    def _op_200_217(self, op, ac, e):
        A = self.ac
        fam, var = (op >> 2) & 3, op & 3

        def _xf(w):
            if fam == 1:
                return _swap(w)
            if fam == 2:
                # MOVN negates the way SUB subtracts, flags included: zero
                # answers CRY0+CRY1, the minimum answers AROV+CRY1 (KLH10
                # flags differential, 2026-08-28 -- this class set NO flags).
                return self._neg36(w)
            if fam == 3:
                # MOVM negates only a negative word, and only then flags
                return self._neg36(w) if w >> 35 else w
            return w

        if var == 0:
            A[ac] = _xf(self.rd(e))
        elif var == 1:
            A[ac] = _xf(e & W18)
        elif var == 2:
            self.wr(e, _xf(A[ac]))
        else:
            w = _xf(self.rd(e))
            self.wr(e, w)
            if ac:
                A[ac] = w
        return

    # halfword class: 500-577
    def _op_500_577(self, op, ac, e):
        A = self.ac
        n = op - 0o500
        dest_right = bool(n & 0o40)
        src_right = dest_right ^ bool(n & 0o04)
        mode = (n >> 3) & 3
        var = n & 3
        if var == 2:  # to-memory: source is AC
            srcw, dst = A[ac], self.rd(e)
        elif var == 1:  # immediate: source word 0,,E
            srcw, dst = e & W18, A[ac]
        elif var == 3:  # SELF: the source IS the destination, C(E)
            # pymdl took the destination from A[ac] here, so HLLS wrote the
            # accumulator's right half into E instead of leaving E's own alone,
            # and HRRS wrote its left half.  Only the mode-0 forms showed it --
            # HLLZS and the rest take `other` from a constant and never read
            # the destination at all, which is why four instructions were wrong
            # and twelve of their neighbours were not.
            srcw = dst = self.rd(e)
        else:
            srcw, dst = self.rd(e), A[ac]
        half = (srcw & W18) if src_right else (srcw >> 18)
        if mode == 1:
            other = 0
        elif mode == 2:
            other = W18
        elif mode == 3:
            other = W18 if half & 0o400000 else 0
        else:
            other = (dst >> 18) if dest_right else (dst & W18)
        new = ((other << 18) | half) if dest_right else ((half << 18) | other)
        if var == 2:
            self.wr(e, new)
        elif var == 3:
            self.wr(e, new)
            if ac:
                A[ac] = new
        else:
            A[ac] = new
        return

    # boolean class: 400-477 (16 functions x -/I/M/B).  fn bit k is the
    # output for inputs (a,m) = (k>>1, k&1), so the word-level result is
    # the OR of the four input-pattern masks the function selects.
    def _op_400_477(self, op, ac, e):
        A = self.ac
        fn, var = (op - 0o400) >> 2, op & 3
        a = A[ac]
        m = (e & W18) if var == 1 else self.rd(e)
        na, nm = ~a & W36, ~m & W36
        r = 0
        if fn & 1:
            r |= a & m  # AND is fn 1
        if fn & 2:
            r |= na & m  # ANDCA is fn 2
        if fn & 4:
            r |= a & nm  # ANDCM is fn 4
        if fn & 8:
            r |= na & nm  # ANDCB is fn 8
        if var in (0, 1):
            A[ac] = r
        elif var == 2:
            self.wr(e, r)
        else:
            # The B forms write the accumulator UNCONDITIONALLY.  pymdl guarded
            # on `if ac`, which is the right rule for the half-word SELF forms
            # (where AC field 0 really does mean "memory only") and the wrong
            # one here -- accumulator 0 is an accumulator like any other.
            # ANDCAB, ORCMB and SETCMB with an AC field of 0 left it untouched.
            self.wr(e, r)
            A[ac] = r
        return

    # test class: 600-677
    def _op_600_677(self, op, ac, e):
        A = self.ac
        n = op - 0o600
        left = bool(n & 1)
        memsrc = bool(n & 0o10)
        skipmode = (n >> 1) & 3
        modify = (n >> 4) & 3
        if memsrc:
            mask = self.rd(e)
            if left:  # S: swapped
                mask = _swap(mask)
        else:
            mask = (e & W18) << 18 if left else (e & W18)
        a = A[ac]
        masked = a & mask
        if modify == 1:
            A[ac] = a & ~mask & W36
        elif modify == 2:
            A[ac] = a ^ mask
        elif modify == 3:
            A[ac] = a | mask
        if (skipmode == 1 and masked == 0) or skipmode == 2 or (skipmode == 3 and masked != 0):
            self.pc = (self.pc + 1) & W18
        return

    # arithmetic
    def _op_270_273(self, op, ac, e):
        A = self.ac
        m = (e & W18) if op == 0o271 else self.rd(e)
        r = self._add36(A[ac], m)
        if op in (0o270, 0o271):
            A[ac] = r
        elif op == 0o272:
            self.wr(e, r)
        else:
            self.wr(e, r)
            A[ac] = r
        return

    def _op_274_277(self, op, ac, e):
        A = self.ac
        m = (e & W18) if op == 0o275 else self.rd(e)
        if op == 0o276:  # SUBM: C(E) <- C(AC) - C(E)
            self.wr(e, self._sub36(A[ac], self.rd(e)))
            return
        r = self._sub36(A[ac], m)
        if op == 0o277:
            self.wr(e, r)
        A[ac] = r
        return

    def _ka_mul(self, op, ac, e):
        """The KA10 multiply, register-level from kx10_cpu.c (case 0220, the
        KA arms): magnitudes multiplied 18 bits at a time through AR and MQ,
        the sign in a flip-flop -- and the un-negatable -2^35 goes through
        the mill AS 400000000000, with the KA's own quirk that a -2^35 in
        the AC flips the sign flag ONCE MORE (the KS flips only when both
        operands are -2^35; the KL answers the double-format value).  The
        result is therefore NOT COMMUTATIVE around -2^35 -- pdp10-ka: IMUL
        of -2^35 in the AC by 3 answers 0, of 3 in the AC by -2^35 answers
        400000000000 -- which is the machine being modelled, not an accident
        kept.  In range, every model agrees.
        """
        A = self.ac
        SMASK, CMASK, RMASK = 1 << 35, (1 << 35) - 1, (1 << 18) - 1
        ar = (e & W18) if op in (0o221, 0o225) else self.rd(e)
        br = A[ac]
        flag3 = 0
        if ar & SMASK:
            ar = ((ar ^ W36) + 1) & W36
            flag3 = 1
        if br & SMASK:
            br = ((br ^ W36) + 1) & W36
            flag3 = 1 - flag3
        if ar == 0 or br == 0:
            arh = mq = 0
            flag3 = 0
        else:
            if br == SMASK:  # the KA quirk
                flag3 = 1 - flag3
            mq = ar * (br & RMASK)
            arh = ar * ((br >> 18) & RMASK)
            mq += (arh & RMASK) << 18
            arh >>= 18
            arh = (arh << 1) + (mq >> 35)
            mq &= CMASK
        if op < 0o224:  # IMUL family: the low word only
            if arh > flag3:
                self.f_arov = self.f_trap1 = 1
            if flag3:
                mq = ((mq ^ CMASK) + 1) | SMASK
            r = mq & W36
            if op in (0o220, 0o221):
                A[ac] = r
            elif op == 0o222:
                self.wr(e, r)
            else:
                self.wr(e, r)
                A[ac] = r
            return
        if arh & SMASK:
            self.f_arov = self.f_trap1 = 1
        if flag3:
            arh ^= W36
            mq = (mq ^ CMASK) + 1
            if mq & SMASK:
                arh += 1
                mq &= CMASK
        arh &= W36
        mq = (mq & CMASK) | (arh & SMASK)
        if op == 0o226:
            self.wr(e, arh)
        elif op == 0o227:
            A[ac] = arh
            A[(ac + 1) & 0o17] = mq
            self.wr(e, arh)
        else:
            A[ac] = arh
            A[(ac + 1) & 0o17] = mq
        return

    def _op_220_223(self, op, ac, e):
        if self.cpu_ka:
            return self._ka_mul(op, ac, e)
        A = self.ac
        # 0,,E for the immediate form -- POSITIVE.  Sign-extending E made
        # <IMULI ac,400000> multiply by -262144 where the machine multiplies by
        # +131072, and the sign of the product came out wrong.  apsim's XWD(0,
        # e) is the shape; found once the differential compared accumulators
        # rather than only the PC.
        m = (e & W18) if op == 0o221 else _sgn(self.rd(e))
        p = _sgn(A[ac]) * m
        if p > 0o377777777777 or p < -0o400000000000:
            self.f_arov = self.f_trap1 = 1
        # THE LOW WORD OF THE DOUBLE-LENGTH PRODUCT, which is NOT the low 36
        # bits of the integer: in a double word bit 0 of the low half is a copy
        # of the sign and only bits 1-35 are magnitude, so a product needing
        # bit 35 leaves nothing but the sign behind.  2^34 * 2 answers ZERO.
        #
        # pymdl kept `_word(p)` on the strength of the manual's phrase "the low
        # order 36 bits of the product", which is the natural reading and is
        # not what the machine does.  Settled by SIMH V3.8-1 at the request of
        # the pdp10-xdev session, which ran eight cases including 2^34*2,
        # -1*-2^35 and controls that fit; apsim and SIMH agree on all of them,
        # in AC and in memory, across IMUL/IMULI/IMULM/IMULB.
        _hi, r = _dw_put(p)
        if op in (0o220, 0o221):
            A[ac] = r
        elif op == 0o222:
            self.wr(e, r)
        else:
            self.wr(e, r)
            A[ac] = r
        return

    def _op_224_227(self, op, ac, e):
        """MUL / MULI / MULM / MULB -- the full 72-bit product.

        Unlike IMUL, which keeps only the low word, the product is DOUBLE
        LENGTH wherever it lands: MULB writes both accumulators as well as
        memory, and only MULM leaves the accumulators alone.  Writing just AC
        would leave a stale low word behind.

        Semantics taken from apsim's implementation (which is verified against
        SIMH) rather than from a reading of the manual, and then checked
        against it instruction by instruction -- see tools/apsim_difftest.py.
        pymdl models no arithmetic flags, so the -2^35 * -2^35 overflow that
        sets AROV there is simply not represented here.
        """
        if self.cpu_ka:
            return self._ka_mul(op, ac, e)
        A = self.ac
        b = (e & W18) if op == 0o225 else self.rd(e)
        if A[ac] == (1 << 35) and b == (1 << 35):
            self.f_arov = self.f_trap1 = 1  # -2^35 * -2^35 = 2^70 does not fit
        hi, lo = _dw_put(_sgn(A[ac]) * _sgn(b))
        if op == 0o226:
            self.wr(e, hi)
        elif op == 0o227:
            A[ac] = hi
            A[(ac + 1) & 0o17] = lo
            self.wr(e, hi)
        else:
            A[ac] = hi
            A[(ac + 1) & 0o17] = lo
        return

    def _op_234_237(self, op, ac, e):
        """DIV / DIVI / DIVM / DIVB -- a 72-bit dividend in AC and AC+1.

        The quotient truncates toward zero and the remainder takes the
        DIVIDEND's sign, which is C's division and not Python's flooring one.

        DIVERGENCE FROM APSIM, deliberate and forced: on a zero divisor, or a
        quotient too large to represent, the hardware sets Arithmetic Overflow
        and No Divide and executes nothing, leaving the accumulators alone --
        so era code can test the flag and carry on.  pymdl has no flags at all,
        so it cannot offer that; it raises, as the IDIV path beside it already
        did.  A stop that says what happened beats a silently wrong quotient.
        """
        A = self.ac
        b = (e & W18) if op == 0o235 else self.rd(e)
        d = _sgn(b)
        if d == 0:
            self.f_arov = self.f_trap1 = 1
            self.f_nodiv = 1
            return
        n = _dw_get(A[ac], A[(ac + 1) & 0o17])
        q = abs(n) // abs(d)  # truncate toward zero, as C does
        if (n < 0) != (d < 0):
            q = -q
        r = n - q * d
        if q > 0o377777777777 or q < -0o400000000000:
            self.f_arov = self.f_trap1 = 1
            self.f_nodiv = 1
            return
        qq, rr = _word(q), _word(r)
        if op == 0o236:
            self.wr(e, qq)
        elif op == 0o237:
            A[ac] = qq
            A[(ac + 1) & 0o17] = rr
            self.wr(e, qq)
        else:
            A[ac] = qq
            A[(ac + 1) & 0o17] = rr
        return

    def _op_230_233(self, op, ac, e):
        A = self.ac
        m = _sgn(e & W18) if op == 0o231 else _sgn(self.rd(e))
        if m == 0:
            # A DIVIDE CHECK stores nothing at all, leaving the accumulators
            # for the program to inspect, and raises the flags it tests.  This
            # used to raise MDLError, which pymdl had to do while it modelled
            # no flags -- there was otherwise no way for a program to tell a
            # refused division from a completed one.
            self.f_arov = self.f_trap1 = 1
            self.f_nodiv = 1
            return
        a = _sgn(A[ac])
        q = abs(a) // abs(m)  # truncate toward zero
        if (a < 0) != (m < 0):
            q = -q
        r = a - q * m
        if op in (0o230, 0o231):
            A[ac] = _word(q)
            A[(ac + 1) & 0o17] = _word(r)
        elif op == 0o232:
            self.wr(e, _word(q))
        else:
            self.wr(e, _word(q))
            A[ac] = _word(q)
            A[(ac + 1) & 0o17] = _word(r)
        return

    def _op_244_246(self, op, ac, e):
        """ASHC / ROTC / LSHC -- the shifts over the AC,AC+1 pair.

        LSHC and ROTC treat the pair as a flat 72 bits; ASHC treats it as a
        DOUBLE LENGTH number, so bit 0 of the high word is the sign and a left
        shift does not touch it -- what passes bit 1 is lost.  Letting the
        value grow instead turns 377777777777,,377777777777 shifted left eight
        into a negative number, where the machine leaves the high word alone.

        Semantics from apsim's implementation, which carries that example in
        its own comment, then verified against it case by case.
        """
        A = self.ac
        cnt = self._shift_count(e)
        right, n = cnt < 0, abs(cnt)
        hi, lo = A[ac], A[(ac + 1) & 0o17]
        if op == 0o246:  # LSHC: flat 72 bits
            v = (hi << 36) | lo
            v = 0 if n >= 72 else (v >> n) if right else (v << n)
            A[ac] = (v >> 36) & W36
            A[(ac + 1) & 0o17] = v & W36
        elif op == 0o245:  # ROTC: cyclic over 72
            v = (hi << 36) | lo
            c = n % 72
            if right:
                c = (72 - c) % 72
            if c:
                v = ((v << c) | (v >> (72 - c))) & ((1 << 72) - 1)
            A[ac] = (v >> 36) & W36
            A[(ac + 1) & 0o17] = v & W36
        else:  # ASHC: arithmetic, the sign held in bit 0 of the high word
            # A shift of NO places changes nothing, and must not round-trip
            # the pair through _dw_get/_dw_put: bit 35 of the low word is a
            # gap in the 70-bit magnitude, so the round trip normalises it
            # away.  SIMH leaves it alone -- measured, count 0 on a low word
            # of 400000000000 (apsim 232cf2a found the same in itself).
            if n == 0:
                return
            v = _dw_get(hi, lo)
            n = min(n, 70)
            if right:
                v >>= n
            else:
                # Overflow when a bit unlike the sign leaves bit 1, as ASH
                # already flags for one word.  This was left undone on the
                # grounds that nothing read the flag -- and nothing read it
                # BECAUSE nothing implemented it, an instrument's scope
                # closing on itself.  SIMH sets AROV here.
                mag = v & ((1 << 70) - 1)
                sb = 1 if v < 0 else 0
                for i in range(min(n, 70)):
                    if ((mag >> (69 - i)) & 1) != sb:
                        self.f_arov = self.f_trap1 = 1
                        break
                v = (mag << n) & ((1 << 70) - 1) | ((-1 if v < 0 else 0) << 70)
            A[ac], A[(ac + 1) & 0o17] = _dw_put(v)
        return

    def _op_243(self, op, ac, e):
        A = self.ac
        a = A[ac]
        if a == 0:
            A[(ac + 1) & 0o17] = 0
        else:
            A[(ac + 1) & 0o17] = 35 - a.bit_length() + 1
            self.jump(e)
        return

    # shifts / rotates (E is a signed 18-bit count, mod 256 like the KA)
    def _shift_count(self, e):
        """The shift count in E: bits 28-35 with bit 18 as the sign, read as
        a NINE-BIT TWO'S COMPLEMENT number, -256..+255.

        Two earlier readings, each corrected by an oracle.  pymdl first
        sign-extended all 18 bits, so E=400 shifted by 256 where the machine
        shifts by zero (found against apsim).  It then took an 8-bit MAGNITUDE
        under the sign, which agrees with the two's complement reading for
        every count except a negative one whose low byte is zero: E=777400 or
        E=400000 is -256 on the machine and was zero here, so ASH left the
        accumulator alone where KLH10 shifted it clear (the flags
        differential, 2026-08-28, tools/kl10_difftest.py flags_group).
        kx10's KL build takes the 8-bit magnitude and DISAGREES with KLH10 on
        exactly this case; KLH10 is the oracle of record for the KL here (its
        SC is a 9-bit two's complement register), and the KS question is open.
        """
        low = e & 0o377
        if not (e & 0o400000):
            return low
        if self.cpu_ka:
            # the KA reads sign-plus-magnitude: a negative count's magnitude
            # is 256 minus the low byte, so a zero low byte is a count of
            # ZERO (pdp10-ka: ASH 777400 leaves the accumulator alone; the
            # KL clears it)
            return -((256 - low) & 0o377)
        return low - 256

    def _op_240_242(self, op, ac, e):
        A = self.ac
        cnt = self._shift_count(e)
        a = A[ac]
        if op == 0o241:  # ROT (cyclic: count mod 36)
            c = cnt % 36
            A[ac] = ((a << c) | (a >> (36 - c))) & W36 if c else a
        elif op == 0o242:  # LSH
            cnt = max(-72, min(72, cnt))
            A[ac] = _word(a << cnt) if cnt >= 0 else (a >> -cnt)
        else:  # ASH -- arithmetic, and the SIGN BIT IS NOT SHIFTED INTO
            if cnt >= 0:
                # A left shift moves bits 1-35 and leaves bit 0 alone; what
                # passes bit 1 is lost.  pymdl used to compute the shift on the
                # sign-extended value and mask, which lets a magnitude bit
                # climb into bit 0 and flip the sign -- 89 of 2400 cases
                # against apsim, e.g. E=177 (a count of 127).  Same mistake
                # apsim documents for ASHC in its own comment.
                sign = a & (1 << 35)
                mag = a & ~(1 << 35) & W36
                sb = 1 if sign else 0
                for i in range(min(cnt, 35)):
                    if ((mag >> (34 - i)) & 1) != sb:
                        self.f_arov = self.f_trap1 = 1  # a bit unlike the sign left bit 1
                        break
                mag = 0 if cnt >= 35 else ((mag << cnt) & (W36 & ~(1 << 35)))
                A[ac] = sign | mag
            else:
                A[ac] = _word(_sgn(a) >> min(-cnt, 35))
        return

    # compares / skips / jumps-with-count
    def _op_300_317(self, op, ac, e):
        A = self.ac
        m = (e & W18) if op <= 0o307 else self.rd(e)
        self._skip_if(op & 7, _sgn(A[ac]) - _sgn(m))
        return

    def _op_330_337(self, op, ac, e):
        A = self.ac
        m = self.rd(e)
        if ac:
            A[ac] = m
        self._skip_if(op & 7, _sgn(m))
        return

    def _op_340_347(self, op, ac, e):
        A = self.ac
        A[ac] = self._add36(A[ac], 1)
        self._jump_if(op & 7, _sgn(A[ac]), e)
        return

    def _op_360_367(self, op, ac, e):
        A = self.ac
        A[ac] = self._sub36(A[ac], 1)
        self._jump_if(op & 7, _sgn(A[ac]), e)
        return

    def _op_350_357(self, op, ac, e):
        A = self.ac
        m = self._add36(self.rd(e), 1)
        self.wr(e, m)
        if ac:
            A[ac] = m
        self._skip_if(op & 7, _sgn(m))
        return

    def _op_370_377(self, op, ac, e):
        A = self.ac
        m = self._sub36(self.rd(e), 1)
        self.wr(e, m)
        if ac:
            A[ac] = m
        self._skip_if(op & 7, _sgn(m))
        return

    def _op_320_327(self, op, ac, e):
        A = self.ac
        self._jump_if(op & 7, _sgn(A[ac]), e)
        return

    def _op_252(self, op, ac, e):
        A = self.ac
        A[ac] = self._halves_step(A[ac], 1)
        if not A[ac] & (1 << 35):
            self.jump(e)
        return

    def _op_253(self, op, ac, e):
        A = self.ac
        A[ac] = self._halves_step(A[ac], 1)
        if A[ac] & (1 << 35):
            self.jump(e)
        return

    def _op_254(self, op, ac, e):
        """JRST and its variants, selected by the AC field.

        0/1 plain jump (1 is PORTAL), 2 is JRSTF -- which RESTORES the flags
        from the left half of the word AT E, the counterpart of the flags JSR
        and JSP store -- 4 is HALT, 012 is JEN.  Everything else is privileged.
        pymdl used to treat any AC with bit 4 as HALT, so JRST 6, halted here
        where the machine faults, and JRSTF was a plain jump that silently
        dropped the flags it was asked to restore.
        """
        if ac in (0, 1):
            self.jump(e)
        elif ac in (2, 0o12):  # JRSTF; JEN restores the same way (no PI here)
            self.flags_unpack(self._ea_flags_word())
            self.jump(e)
        elif ac == 4:
            raise Halt("HALT")
        else:
            raise MDLError("PDP-10 JRST %o, is privileged (PC=%o)" % (ac, self.pc))
        return

    def _op_255(self, op, ac, e):
        """JFCL -- jump on any of the selected flags, CLEARING those it saw.

        The AC field selects: 10 AROV, 4 CRY0, 2 CRY1, 1 FOV.  This was a
        no-op, which was correct only while pymdl had no flags to test: JFCL 0,
        (the AC field zero) really is a no-op and is how the era writes a
        two-word NOP, but JFCL 17, is how it CLEARS them.
        """
        hit = 0
        for bit, name in ((0o10, "f_arov"), (0o4, "f_cry0"), (0o2, "f_cry1"), (0o1, "f_fov")):
            if (ac & bit) and getattr(self, name):
                hit = 1
                setattr(self, name, 0)
        if hit:
            self.jump(e)
        return

    def _op_260(self, op, ac, e):
        """PUSHJ -- the pushed word carries the flags too."""
        self._push(ac, _word((self.flags_pack() << 18) | (self.pc & W18)))
        self.jump(e)
        return

    def _op_261(self, op, ac, e):
        self._push(ac, self.rd(e))
        return

    def _op_262(self, op, ac, e):
        """POP -- and E == AC is a real KA10/KL10 divergence, not a corner.

        `POP P,P`, popping a stack pointer into itself, leaves the POPPED VALUE
        on a KA10: the store lands after the decrement and wins.  A KL10 and
        later decrement what was stored, so the pointer ends one lower in both
        halves.  Measured on both, one instruction at a time:

            stack word   123456654321,  P = 777770,,3000
            KA10      -> 123456654321       (the popped word, untouched)
            KL10      -> 123455654320       (both halves decremented)

        MDL CARED ABOUT THIS.  mud54.init carries `MOVE TP,(TP)` patches that
        exist because code depended on the KA reading (apsim's note against the
        same case).  So it is era-relevant rather than trivia -- but no era
        binary in this corpus executes the form: instrumented across the whole
        EC_RAW gate, 1036 POPs, 203282 PUSHes, and ZERO with E == AC.

        pymdl did the KA thing unconditionally while calling itself a KL10,
        which is the inconsistency this fixes.  The default follows the
        machine this interpreter actually targets -- v55 and an April 1981
        compiler, i.e. a KL10 -- and because the divergent form is unreached,
        changing it cannot move the corpus.
        """
        sp = self.ac[ac]
        w = self.rd(sp & W18)
        if self.cpu_ka:
            self.ac[ac] = self._halves_step(sp, -1)
            self.wr(e, w)  # the store lands AFTER the decrement and wins
        else:
            self.wr(e, w)  # the store lands first...
            self.ac[ac] = self._halves_step(self.ac[ac], -1)  # ...and is decremented
        return

    def _op_263(self, op, ac, e):
        self.jump(self._pop(ac) & W18)
        return

    def _op_132(self, op, ac, e):
        """FSC -- scale the exponent by the shift count in E.

        The sign-only word 400000000000 is DEFINED here, not garbage: its
        exponent field reads (complemented) as 255 and its fraction as -0.25,
        which the scale normalizes to -0.5 with the exponent up one -- so the
        result is -0.5 * 2^(256+count-128), the exponent taken mod 256 with
        AROV+FOV exactly when 256+count exceeds 255, i.e. for every
        non-negative count.  Probed seven counts against KLH10 (2026-08-28):
        count 0 answers 777400000000 with AROV+FOV, -3 answers 402400000000
        clean, -256 answers 777400000000 clean.  Unpacking through negation
        read the word as zero and stored 0.
        """
        A = self.ac
        if A[ac] == 0o400000000000:
            ex = 256 + self._shift_count(e)
            if ex > 255:
                self.f_arov = self.f_fov = self.f_trap1 = 1
            A[ac] = ((((ex & 0o377) << 27) | (1 << 26)) ^ W36) + 1 & W36
            return
        neg, exp, frac = _fp_unpack(A[ac])
        if frac == 0 and exp == 0:
            A[ac] = 0
            return
        A[ac] = _fp_pack(neg, exp + self._shift_count(e), frac << _FP_GUARD, 0, self)
        return

    def _op_110_113(self, op, ac, e):
        """DFAD / DFSB / DFMP / DFDV -- double precision, AC and AC+1.

        The KL10 register algorithms (see the block comment above them): a
        divide check stores NOTHING, and so does a zero dividend -- both
        return None from _kl_dfdv."""
        self._kl_only(op)
        A = self.ac
        ahi, alo = A[ac], A[(ac + 1) & 0o17]
        mhi, mlo = self.rd(e), self.rd((e + 1) & W18)
        if op in (0o110, 0o111):
            r = _kl_dfad(self, ahi, alo, mhi, mlo, op == 0o111)
        elif op == 0o112:
            r = _kl_dfmp(self, ahi, alo, mhi, mlo)
        else:
            r = _kl_dfdv(self, ahi, alo, mhi, mlo)
            if r is None:
                return
        A[ac], A[(ac + 1) & 0o17] = r

    def _op_100(self, op, ac, e):
        """UJEN -- dismiss a user interrupt: an EXEC-mode instruction.

        A user program has no business with it and the machine traps it as an
        MUUO.  pymdl is always user mode -- there is no exec mode and no
        monitor above this machine -- so the trap is not a shortfall, it is
        what a KL10 does to this program.  The named message is the point:
        "not implemented" would say pymdl is missing something, where the
        truth is the instruction is refusing the caller.
        """
        raise MDLError(
            "UJEN at %o: an exec-mode instruction (dismiss user interrupt) "
            "traps as an MUUO in user mode, and this machine is always user "
            "mode" % ((self.pc - 1) & W18)
        )

    def _op_104(self, op, ac, e):
        """JSYS -- the TOPS-20 system call, ITS's .CALL worn Tenex-side.

        Dispatched to the jsys hook when a host has installed one; a named
        fault otherwise, because a JSYS reaching this machine means someone is
        running Tenex-side era code and should hear that the monitor is the
        missing piece, not the instruction.
        """
        if self.jsys is not None and self.jsys(self, e):
            return
        raise MDLError(
            "JSYS %o at %o: a TOPS-20 program calling its monitor, and no "
            "monitor is installed on this machine (Machine.jsys is the hook, "
            "as Machine.uuo is for ITS's .CALL)" % (e, (self.pc - 1) & W18)
        )

    def _op_257(self, op, ac, e):
        """MAP -- read the page map: User In-Out privilege, which no one here
        has.

        Legal in user mode only with User In-Out, which an ordinary job does
        not get, so a real KL traps it as an MUUO -- a program that really
        wanted the answer would have to be its own monitor.  There is no page
        map behind this machine to read in any case, and inventing one would
        be a lie with 36 bits of precision.
        """
        raise MDLError(
            "MAP at %o: reading the page map needs User In-Out privilege; a "
            "KL10 traps this as an MUUO for an ordinary job, and this machine "
            "has no page map behind it" % ((self.pc - 1) & W18)
        )

    def _op_102_107(self, op, ac, e):
        """GFAD / GFSB / GFMP / GFDV -- G format, KL10 model B microcode.

        A KA10 traps them; so does a model A KL10, but pymdl's cpu model has
        two states and "KL10" here means the model B, which is the machine a
        Tenex-side MDL would meet latest in the era.
        """
        self._kl_only(op)
        A = self.ac
        a = _gfp_unpack(A[ac], A[(ac + 1) & 0o17])
        b = _gfp_unpack(self.rd(e), self.rd((e + 1) & W18))
        if op == 0o102:
            r = _gfp_add(a, b, 0, self)
        elif op == 0o103:
            r = _gfp_add(a, b, 1, self)
        elif op == 0o106:
            r = _gfp_mul(self, A[ac], A[(ac + 1) & 0o17], self.rd(e), self.rd((e + 1) & W18))
        else:
            r = _gfp_div(self, A[ac], A[(ac + 1) & 0o17], self.rd(e), self.rd((e + 1) & W18))
            if r is None:
                return  # No Divide: the original operand stays
        A[ac], A[(ac + 1) & 0o17] = r

    def _dadd71(self, ua, ub, cin):
        """The 71-bit add behind DADD and DSUB: sign at bit 70, carries out of
        bits 70 and 71, exactly as _add36 keeps them out of 35 and 36."""
        SIGN, M71 = 1 << 70, (1 << 71) - 1
        cry1 = ((ua & ~SIGN & M71) + (ub & ~SIGN & M71) + cin) >> 70 & 1
        sa = 1 if ua & SIGN else 0
        sb = 1 if ub & SIGN else 0
        cry0 = (sa + sb + cry1) >> 1
        self.f_cry1 |= cry1  # sticky, as in _add36
        self.f_cry0 |= cry0
        if cry0 != cry1:
            self.f_arov = self.f_trap1 = 1
        r = (ua + ub + cin) & M71
        return r - (1 << 71) if r & SIGN else r

    def _op_114_115(self, op, ac, e):
        """DADD / DSUB -- double length two's complement, AC and AC+1.

        The same shape _dw_get and _dw_put already keep for MUL and DIV: sign
        and 35 bits in the high word, 35 more in the low, whose bit 0 repeats
        the sign rather than carrying magnitude.
        """
        self._kl_only(op)
        A = self.ac
        x = _dw_get(A[ac], A[(ac + 1) & 0o17])
        y = _dw_get(self.rd(e), self.rd((e + 1) & W18))
        # As SUB: the ones' complement and a carry in, so CRY0/CRY1/AROV are
        # the machine's own carries out of bits 70 and 71 -- a range test set
        # AROV right and the carries never (apsim 232cf2a, against SIMH).
        M71 = (1 << 71) - 1
        if op == 0o114:
            r = self._dadd71(x & M71, y & M71, 0)
        else:
            r = self._dadd71(x & M71, (~y) & M71, 1)
        A[ac], A[(ac + 1) & 0o17] = _dw_put(r)

    def _op_116(self, op, ac, e):
        """DMUL -- 70 x 70 -> 140 bits, FOUR words of result in AC..AC+3.

        The 140-bit two's complement value in 35-bit chunks, bit 0 of every one
        of the four words a copy of the sign: the double word's own convention,
        doubled.  So the result is not a pair of pairs -- reading it as two
        independent doubles gets the sign bits wrong.
        """
        self._kl_only(op)
        A = self.ac
        x = _dw_get(A[ac], A[(ac + 1) & 0o17])
        y = _dw_get(self.rd(e), self.rd((e + 1) & W18))
        neg = (x < 0) != (y < 0) and x != 0 and y != 0
        # ZERO HAS NO SIGN: 0 * -n once answered 400000000000 in all four
        # words -- a negative zero the machine cannot produce (KLH10 flags
        # differential, 2026-08-28).
        m = abs(x) * abs(y)
        M35, M70 = (1 << 35) - 1, (1 << 70) - 1
        lo, hi = m & M70, (m >> 70) & M70
        if neg:
            lo = (-lo) & M70
            hi = (~hi + (1 if lo == 0 else 0)) & M70
        t = hi >> 69
        if t and t != (1 if neg else 0):
            self.f_arov = self.f_trap1 = 1
        for i, w in enumerate(((hi >> 35) & M35, hi & M35, (lo >> 35) & M35, lo & M35)):
            A[(ac + i) & 0o17] = w | ((1 << 35) if neg else 0)

    def _op_117(self, op, ac, e):
        """DDIV -- a 140-bit dividend in AC..AC+3 over a 70-bit divisor.

        Quotient to AC and AC+1, remainder to AC+2 and AC+3, the remainder
        taking the DIVIDEND's sign.  Refused -- nothing stored, AROV and NODIV
        -- for a zero divisor and when the dividend's high half is not less
        than the divisor, which is the condition for the quotient to fit 70
        bits, the same shape as the floating divide check.
        """
        self._kl_only(op)
        A = self.ac
        M35, M70 = (1 << 35) - 1, (1 << 70) - 1
        dv = _dw_get(self.rd(e), self.rd((e + 1) & W18))
        if dv == 0:
            # REDUNDANT AND KEPT DELIBERATELY: `dh >= vm` below is always true
            # when vm is zero, so a zero divisor never reaches the division
            # either way -- the same subsumption FDVL's divide check has.  Kept
            # because it names the case, and because relying on the other
            # check to cover it makes a later change to that check silently
            # reintroduce a division by zero.  A mutation deleting this one is
            # undetectable by construction, which the test says out loud rather
            # than claiming coverage it does not have.
            self.f_arov = self.f_nodiv = self.f_trap1 = 1
            return
        dneg = bool(A[ac] & (1 << 35))
        dh = ((A[ac] & M35) << 35) | (A[(ac + 1) & 0o17] & M35)
        dl = ((A[(ac + 2) & 0o17] & M35) << 35) | (A[(ac + 3) & 0o17] & M35)
        if dneg:  # the magnitude of a 140-bit two's complement value
            dl = (-dl) & M70
            dh = (~dh + (1 if dl == 0 else 0)) & M70
        vneg = dv < 0
        vm = -dv if vneg else dv
        if dh >= vm:
            self.f_arov = self.f_nodiv = self.f_trap1 = 1
            return
        qm, rm = divmod((dh << 70) | dl, vm)
        if dneg != vneg:
            nq = (-qm) & M70
            A[ac] = ((nq >> 35) & M35) | (1 << 35)
            A[(ac + 1) & 0o17] = (nq & M35) | (1 << 35)
        else:
            A[ac] = (qm >> 35) & M35
            A[(ac + 1) & 0o17] = qm & M35
        if dneg and rm:
            nr = (-rm) & M70
            A[(ac + 2) & 0o17] = ((nr >> 35) & M35) | (1 << 35)
            A[(ac + 3) & 0o17] = (nr & M35) | (1 << 35)
        else:
            A[(ac + 2) & 0o17] = (rm >> 35) & M35
            A[(ac + 3) & 0o17] = rm & M35

    def _ka_only(self, op):
        """Refuse an instruction only the KA10/KI10 have; a KL10 traps it."""
        if not self.cpu_ka:
            raise UnimplementedInstruction(op, (self.pc - 1) & W18)

    # -- EXTEND (0123): the KL10 extended instruction set ---------------------
    #
    # The word at E -- E0 -- carries the real opcode; its own address field,
    # evaluated like any effective address, is E1: an offset, or where a
    # translation table lives.  Operands sit in AC through AC+4, and the words
    # after E0 are constants of the instruction -- E0+1 the fill character,
    # E0+2 EDIT's floating character, E0+1+m EDIT's message characters.
    # Counts are 27 bits under three flag bits: S (significance started),
    # N (nonzero), M (negative).
    #
    # STATUS: the string ops (xop 001-020) are VALIDATED AGAINST KLH10, zero
    # divergence on all sixteen over two seeds with the region-wide compare
    # (tools/kl10_difftest.py extend_group).  This block used to claim an
    # oracle CHAIN -- apsim diffed against a SIMH "checked against KS10
    # ucode" -- and the first direct diff (2026-08-28) found four behaviours
    # every link of that chain had agreed on and the KL does otherwise: the
    # CMPS fill word compared whole, MOVSRJ into a zero-length destination
    # skipping, CVTBD setting N and M when the number will not fit, MOVST's
    # skip reading the length and not the flags.  Each is noted at its site.
    # kx10's KL build serves as a SECOND oracle since 2026-08-29 (its
    # "every EXTEND lands at PC 0" was two harness bugs: an operand block
    # laid for AC 0 under an instruction naming AC 3 -- which kx10 MUUOs by
    # design, strict length-AC form checks -- and no slot for the skip);
    # 12 of 16 rows corroborate independently, every CMPS row included.
    # The G CONVERSIONS (xop 021-031) split the same way
    # the real KL did: GSNGL, GDBLE, DGFLTR, GFLTR and GFSC were microcode and
    # KLH10 executes them -- VALIDATED, zero divergence on two seeds -- while
    # GFIX, GFIXR, DGFIX and DGFIXR trapped and the monitor simulated them,
    # and KLH10 keeps them under `#if 0` ("currently simulated in T10+T20
    # monitors"), so the fix family has no executable oracle and remains
    # manual-derived on every side.  A program cannot tell, and pymdl is the
    # monitor here.

    _X_S = 0o400000000000  # significance (CVTBD reads it as L, "fill")
    _X_N = 0o200000000000
    _X_M = 0o100000000000
    _X_FLAGS = 0o700000000000
    _X_LNT = 0o777777777

    def _op_123(self, op, ac, e):
        """EXTEND -- dispatch on E0's opcode field."""
        self._kl_only(op)
        ext = self.rd(e)
        xop = (ext >> 27) & 0o777
        if xop == 0o20:
            return self._ext_xblt(ac)
        if 0o21 <= xop <= 0o31:
            return self._ext_gcvt(xop, ac, ext)
        if ((ext >> 23) & 0o17) or xop == 0 or xop > 0o17:
            # E0's AC field must be zero, and an unassigned xop is an MUUO
            raise UnimplementedInstruction(op, (self.pc - 1) & W18)
        if xop in (0o10, 0o11):
            return self._ext_cvtdb(xop, ac, e, ext)
        if xop in (0o12, 0o13):
            return self._ext_cvtbd(xop, ac, e, ext)
        if 1 <= xop <= 7 and xop != 4:
            return self._ext_cmps(xop, ac, e)
        if 0o14 <= xop <= 0o17:
            return self._ext_movs(xop, ac, e, ext)
        return self._ext_edit(ac, e, ext)  # xop 4

    def _ext_e1(self, ext):
        """E1: the EXTEND word's own address field, evaluated like any
        effective address -- indexing and indirection included."""
        return self.ea((ext >> 22) & 1, (ext >> 18) & 0o17, ext & W18)

    @staticmethod
    def _ext_off(e1):
        """E1 as a signed 18-bit offset, sign-extended across the word."""
        return (e1 | 0o777777000000) if (e1 & 0o400000) else e1

    def _ext_xblt(self, ac):
        """XBLT -- block transfer by signed count; E is ignored.

        A negative count runs the transfer backwards from one below each
        pointer, which is how a block moves UP in memory without eating its
        own tail.
        """
        A = self.ac
        a1, a2 = (ac + 1) & 0o17, (ac + 2) & 0o17
        n = _sgn(A[ac])
        src, dst = A[a1] & W18, A[a2] & W18
        while n > 0:
            self.wr(dst, self.rd(src))
            src, dst = (src + 1) & W18, (dst + 1) & W18
            n -= 1
        while n < 0:
            src, dst = (src - 1) & W18, (dst - 1) & W18
            self.wr(dst, self.rd(src))
            n += 1
        A[ac] = 0
        A[a1] = (A[a1] & ~W18 & W36) | src
        A[a2] = (A[a2] & ~W18 & W36) | dst

    def _ext_gcvt(self, xop, ac, ext):
        """The G format conversions, xop 021-031.  E1 addresses the operand;
        the result lands in the EXTEND's own AC (and AC+1 for a double)."""
        A = self.ac
        e1 = self._ext_e1(ext)
        aa = (ac + 1) & 0o17
        if xop == 0o21:  # GSNGL: G -> single, rounded
            neg, exp, frac = _gfp_unpack(self.rd(e1), self.rd((e1 + 1) & W18))
            if frac == 0 and exp == 0:
                A[ac] = 0
                return
            nexp = exp - _GFP_BIAS + _FP_BIAS
            if nexp < 0:
                self.f_fov = self.f_arov = self.f_fxu = self.f_trap1 = 1
                return  # AC untouched
            if nexp > 0o377:
                self.f_fov = self.f_arov = self.f_trap1 = 1
                return
            # a normalised G fraction sits exactly where _fp_pack wants its
            # magnitude: 59 bits against 27 plus the 32-bit guard
            A[ac] = _fp_pack(neg, nexp, frac, 1, self)
        elif xop == 0o22:  # GDBLE: single -> G, exact
            neg, exp, frac = _fp_unpack(self.rd(e1))
            if frac == 0 and exp == 0:
                A[ac] = A[aa] = 0
                return
            A[ac], A[aa] = _gfp_pack(neg, exp - _FP_BIAS + _GFP_BIAS, frac << 64, self, rnd=False)
        elif xop in (0o23, 0o25):  # GDFIX / GDFIXR: G -> double integer
            r = _gfp_fix(self.rd(e1), self.rd((e1 + 1) & W18), xop == 0o25, 1)
            if r is None:
                self.f_arov = self.f_trap1 = 1
                return
            A[ac], A[aa] = _dw_put(r)
        elif xop in (0o24, 0o26):  # GFIX / GFIXR: G -> integer
            r = _gfp_fix(self.rd(e1), self.rd((e1 + 1) & W18), xop == 0o26, 0)
            if r is None:
                self.f_arov = self.f_trap1 = 1
                return
            A[ac] = _word(r)
        elif xop == 0o27:  # DGFLTR: double integer -> G (70 into 59: rounds)
            v = _dw_get(self.rd(e1), self.rd((e1 + 1) & W18))
            if v == 0:
                A[ac] = A[aa] = 0
                return
            A[ac], A[aa] = _gfp_pack(v < 0, _GFP_BIAS + 70, abs(v) << 21, self)
        elif xop == 0o30:  # GFLTR: integer -> G, exact
            v = _sgn(self.rd(e1))
            if v == 0:
                A[ac] = A[aa] = 0
                return
            A[ac], A[aa] = _gfp_pack(v < 0, _GFP_BIAS + 35, abs(v) << 56, self, rnd=False)
        else:  # 031 GFSC: scale the exponent; E1 is an 11-bit signed count
            cnt = e1 & 0o3777
            if e1 & 0o400000:
                cnt -= 0o4000
            if A[ac] == 0:
                A[ac] = A[aa] = 0
                return
            neg, exp, frac = _gfp_unpack(A[ac], A[aa])
            if frac == 0:
                A[ac] = A[aa] = 0
                return
            A[ac], A[aa] = _gfp_pack(neg, exp + cnt, frac << _GFP_GUARD, self, rnd=False)

    def _ext_cvtdb(self, xop, ac, e, ext):
        """CVTDBO / CVTDBT -- decimal string to double binary in AC+3,AC+4.

        The O form adds E1 to each byte -- minus 60, so ASCII digits come out
        as numbers -- and implies significance from the start; the T form
        looks each byte up in the halfword table at E1, whose entry carries
        operation bits and the digit, and until an entry starts significance
        the bytes count for nothing, which is how leading spaces read as part
        of a number.  A byte that does not make a digit ends the instruction
        WITHOUT the skip, and it stays consumed.  Running out of count is the
        success, with a skip, and M then makes the answer negative.  S already
        set means a continuation: the double in AC+3,AC+4 is kept and built
        upon.
        """
        A = self.ac
        a1, a3, a4 = (ac + 1) & 0o17, (ac + 3) & 0o17, (ac + 4) & 0o17
        e1 = self._ext_e1(ext)
        flags = A[ac] & self._X_FLAGS
        length = A[ac] & self._X_LNT
        off = self._ext_off(e1)
        failed = False
        if not (flags & self._X_S):
            A[a3] = A[a4] = 0
        if xop == 0o10:
            flags |= self._X_S
        hi, lo = A[a3], A[a4] & _DW_MAG
        while length:
            A[a1] = self._bp_incr(A[a1])
            b = self._bp_load(A[a1])
            length -= 1
            if xop == 0o10:
                d = (b + off) & W36
            else:
                t = self.rd((e1 + (b >> 1)) & W18)
                h = (t & W18) if (b & 1) else (t >> 18)
                fn = (h >> 15) & 7
                if fn == 1:
                    failed = True
                elif fn == 2:
                    flags &= ~self._X_M
                elif fn == 3:
                    flags |= self._X_M
                elif fn == 4:
                    flags |= self._X_S | self._X_N
                elif fn == 5:
                    flags |= self._X_N
                    failed = True
                elif fn == 6:
                    flags = (flags | self._X_S | self._X_N) & ~self._X_M
                elif fn == 7:
                    flags |= self._X_S | self._X_N | self._X_M
                if failed:
                    break
                d = (h & 0o17) if (flags & self._X_S) else 0
            if d > 9:
                failed = True
                break
            lo = lo * 10 + d
            hi = (hi * 10 + (lo >> 35)) & W36
            lo &= _DW_MAG
        if not failed and (flags & self._X_M):  # minus
            lo = (-lo) & _DW_MAG
            hi = (~hi + (1 if lo == 0 else 0)) & W36
        if hi & (1 << 35):
            lo |= 1 << 35
        A[a3], A[a4] = hi, lo
        A[ac] = flags | length
        if not failed:
            self.pc = (self.pc + 1) & W18

    def _ext_cvtbd(self, xop, ac, e, ext):
        """CVTBDO / CVTBDT -- the double in AC,AC+1 becomes decimal digits
        through AC+4's pointer, most significant first.

        The O form adds E1 to each digit -- 60 makes ASCII, and this is how
        FORMAT prints an integer.  The T form indexes the word table at E1:
        every digit takes the right halfword except the LAST digit of a
        negative number, which takes the left -- how COBOL overpunches a
        trailing sign.  A number too big for the count fails without a skip,
        the number and pointer untouched -- but N and M in AC+3 are set first
        (KLH10: 12345 into a count of 3 leaves 200000000003; -12345 leaves
        300000000003; 0 into a count of 0 leaves 0), so the flags describe
        the number even when nothing was printed.  Pinned 2026-08-28; this
        used to leave AC+3 alone on the failure.  The L flag (bit 0 of AC+3) asks for
        leading fill from E0+1; without it the digits just land at the pointer
        and the count is used up either way.  N and M are left saying what the
        number was, and the number itself is gone.
        """
        A = self.ac
        a1, a3, a4 = (ac + 1) & 0o17, (ac + 3) & 0o17, (ac + 4) & 0o17
        e1 = self._ext_e1(ext)
        off = self._ext_off(e1)
        flags = A[a3] & self._X_FLAGS
        length = A[a3] & self._X_LNT
        v = _dw_get(A[ac], A[a1])
        m = abs(v)
        digits = []
        while True:
            digits.append(m % 10)
            m //= 10
            if not m:
                break
        if v < 0:
            flags |= self._X_M
        if v != 0:
            flags |= self._X_N
        if len(digits) > length:
            A[a3] = flags | length  # will not fit: flags set, count kept, no skip
            return
        if len(digits) < length and (flags & self._X_S):
            fillw = self.rd((e + 1) & W18)
            for _ in range(length - len(digits)):
                A[a4] = self._bp_incr(A[a4])
                self._bp_deposit(A[a4], fillw)
        for i in range(len(digits) - 1, -1, -1):
            if xop == 0o12:
                bv = (digits[i] + off) & W36
            else:
                t = self.rd((e1 + digits[i]) & W18)
                bv = (t >> 18) if (i == 0 and (flags & self._X_M)) else (t & W18)
            A[a4] = self._bp_incr(A[a4])
            self._bp_deposit(A[a4], bv)
        A[ac] = A[a1] = 0
        A[a3] = flags  # count used up
        self.pc = (self.pc + 1) & W18

    def _ext_cmps(self, xop, ac, e):
        """CMPSL/E/LE/GE/N/G -- compare the string at AC/AC+1 with the one at
        AC+3/AC+4 and skip if the named relation holds.

        A shorter string is extended with fill -- the FIRST string's fill is
        at E0+1 and the SECOND's at E0+2, and the fill word is compared WHOLE,
        not trimmed to the pointer's byte size: KLH10 answers "not equal" for
        a 7-bit 'A' against a fill of 1000101, and so did this once it stopped
        masking (2026-08-28; the masking was a reading pymdl and apsim shared,
        and the mutation that removed it was the one that AGREED with the
        oracle).  The instruction stops at the first inequality with the
        counts and pointers left where they got to, so it can be interrupted
        and resumed; the same here rather than restoring them, because a
        program may read them afterwards.  (apsim's note: LINK-10 compares
        symbol names this way, and refusing the instruction stopped it before
        it had loaded anything.)
        """
        A = self.ac
        a1, a3, a4 = (ac + 1) & 0o17, (ac + 3) & 0o17, (ac + 4) & 0o17
        if (A[ac] | A[a3]) & 0o777000000000:
            raise UnimplementedInstruction(0o123, (self.pc - 1) & W18)
        n1, n2 = A[ac] & self._X_LNT, A[a3] & self._X_LNT
        f1 = self.rd((e + 1) & W18)  # whole word, see above
        f2 = self.rd((e + 2) & W18)
        rel = 0
        while (n1 or n2) and not rel:
            b1, b2 = f1, f2
            if n1:
                A[a1] = self._bp_incr(A[a1])
                b1 = self._bp_load(A[a1])
                n1 -= 1
            if n2:
                A[a4] = self._bp_incr(A[a4])
                b2 = self._bp_load(A[a4])
                n2 -= 1
            if b1 != b2:
                rel = -1 if b1 < b2 else 1
        A[ac], A[a3] = n1, n2
        if (
            (xop == 1 and rel < 0)
            or (xop == 2 and rel == 0)
            or (xop == 3 and rel <= 0)
            or (xop == 5 and rel >= 0)
            or (xop == 6 and rel != 0)
            or (xop == 7 and rel > 0)
        ):
            self.pc = (self.pc + 1) & W18

    def _ext_movs(self, xop, ac, e, ext):
        """MOVSO / MOVST / MOVSLJ / MOVSRJ -- move AC's count of bytes from
        AC+1's pointer to AC+3's count at AC+4's pointer.

        A short source is extended with the fill at E0+1; a long one moves
        until the destination is full and then stops WITHOUT the skip, counts
        and pointers left where they got to.  MOVSLJ is what FOROTS uses to
        lay out a FORMAT.  MOVSO adds E1 to every byte and gives up, no skip,
        on a result too wide for the destination byte; MOVSRJ right-justifies,
        stepping over extra leading source unread or padding first; MOVST
        translates through the halfword table at E1, whose operation bits run
        the S, N and M flags in AC, and a byte before significance is consumed
        but stores nothing -- how leading zeros are stripped.
        """
        A = self.ac
        a1, a3, a4 = (ac + 1) & 0o17, (ac + 3) & 0o17, (ac + 4) & 0o17
        fillw = self.rd((e + 1) & W18)
        xflgs = off = dmask = 0
        e1 = 0
        failed = False
        if A[a3] & 0o777000000000:
            raise UnimplementedInstruction(0o123, (self.pc - 1) & W18)
        dlen = A[a3] & self._X_LNT
        slen = A[ac] & self._X_LNT
        if xop == 0o15:
            e1 = self._ext_e1(ext)
            xflgs = A[ac] & self._X_FLAGS
        elif xop == 0o14:
            off = self._ext_off(self._ext_e1(ext))
            ds = (A[a4] >> 24) & 0o77
            dmask = (1 << min(ds, 36)) - 1 if ds else 0
        elif xop == 0o17:
            # right-justify before the move proper: extra leading source is
            # stepped over unread, or the padding goes in first
            if dlen == 0:
                # A zero-length destination SKIPS whatever the source count,
                # and touches nothing -- KLH10 leaves AC and the pointer as
                # they were and skips (MOVSLJ in the same state does not: its
                # leftover source is unmoved, MOVSRJ's is stepped over by
                # definition).  Pinned 2026-08-28; this used to skip only on
                # an empty source.
                self.pc = (self.pc + 1) & W18
                return
            while slen > dlen:
                A[a1] = self._bp_incr(A[a1])
                slen -= 1
            while dlen > slen:
                A[a4] = self._bp_incr(A[a4])
                self._bp_deposit(A[a4], fillw)
                dlen -= 1
        if dlen == 0:
            A[ac] = xflgs | slen
            A[a3] = 0  # the justify may have used it up
            if not slen:  # the LENGTH decides, not MOVST's flags (KLH10)
                self.pc = (self.pc + 1) & W18
            return
        while dlen and not failed:
            b = fillw
            store = True
            if slen:
                A[a1] = self._bp_incr(A[a1])
                b = self._bp_load(A[a1])
                slen -= 1
                if xop == 0o14:
                    b = (b + off) & W36
                    if b & ~dmask & W36:
                        failed = True
                        store = False
                elif xop == 0o15:
                    t = self.rd((e1 + (b >> 1)) & W18)
                    h = (t & W18) if (b & 1) else (t >> 18)
                    fn = (h >> 15) & 7
                    if fn == 1:
                        failed = True
                    elif fn == 2:
                        xflgs &= ~self._X_M
                    elif fn == 3:
                        xflgs |= self._X_M
                    elif fn == 4:
                        xflgs |= self._X_S | self._X_N
                    elif fn == 5:
                        xflgs |= self._X_N
                        failed = True
                    elif fn == 6:
                        xflgs = (xflgs | self._X_S | self._X_N) & ~self._X_M
                    elif fn == 7:
                        xflgs |= self._X_S | self._X_N | self._X_M
                    if failed:
                        store = False
                    elif xflgs & self._X_S:
                        b = h & 0o7777
                    else:
                        store = False
            if store:
                A[a4] = self._bp_incr(A[a4])
                self._bp_deposit(A[a4], b)
                dlen -= 1
        A[ac] = xflgs | slen
        A[a3] = dlen
        if not failed and slen == 0:
            self.pc = (self.pc + 1) & W18

    def _ext_edit(self, ac, e, ext):
        """EDIT -- a pattern of 9-bit operators drives bytes from AC+1's
        pointer through the translation table at E1 to AC+4's pointer.

        Four operators to a word at AC's address, the current one numbered by
        AC bits 4-5.  Until significance starts, selected bytes and message
        characters come out as the fill at E0+1 (or nothing, if that is
        zero); the operator or table entry that starts it first saves the
        destination pointer at the mark address in AC+3 -- so the program can
        come back and plant a sign -- and lays down the floating character at
        E0+2.  This is COBOL's money printer: leading zeros become spaces and
        the dollar sign floats up against the first real digit.  The pattern
        advances past the operator that ends things, STOP (skip) or a
        terminating SELECT (no skip).
        """
        A = self.ac
        a1, a3, a4 = (ac + 1) & 0o17, (ac + 3) & 0o17, (ac + 4) & 0o17
        e1 = self._ext_e1(ext)
        xflgs = A[ac] & self._X_FLAGS
        if A[ac] & 0o047777000000:
            raise UnimplementedInstruction(0o123, (self.pc - 1) & W18)

        def emit_fill():
            f1 = self.rd((e + 1) & W18)
            if f1:
                A[a4] = self._bp_incr(A[a4])
                self._bp_deposit(A[a4], f1)

        def start_significance():
            # the float character at E0+2, and the mark: the destination
            # pointer saved where AC+3 points, so a sign can be planted later
            f2 = self.rd((e + 2) & W18)
            self.wr(A[a3] & W18, A[a4])
            if f2:
                A[a4] = self._bp_incr(A[a4])
                self._bp_deposit(A[a4], f2)

        while True:
            pw = self.rd(A[ac] & W18)
            byn = (A[ac] >> 30) & 3
            pat = (pw >> (27 - byn * 9)) & 0o777
            ppi, done, doskip = 1, False, False
            group = pat if pat < 0o100 else ((pat >> 6) + 0o100)
            if group == 0:  # STOP
                done = doskip = True
            elif group == 1:  # SELECT a source byte
                A[a1] = self._bp_incr(A[a1])
                b = self._bp_load(A[a1])
                t = self.rd((e1 + (b >> 1)) & W18)
                h = (t & W18) if (b & 1) else (t >> 18)
                fn = (h >> 15) & 7
                if fn & 2:
                    xflgs = (xflgs | self._X_M) if (fn & 1) else (xflgs & ~self._X_M)
                if fn in (0, 2, 3):
                    if xflgs & self._X_S:
                        A[a4] = self._bp_incr(A[a4])
                        self._bp_deposit(A[a4], h & 0o7777)
                    else:
                        emit_fill()
                elif fn == 1:
                    done = True
                elif fn == 5:
                    xflgs |= self._X_N
                    done = True
                else:  # 4, 6, 7: a digit that starts significance
                    xflgs |= self._X_N
                    if not (xflgs & self._X_S):
                        start_significance()
                        xflgs |= self._X_S
                    A[a4] = self._bp_incr(A[a4])
                    self._bp_deposit(A[a4], h & 0o7777)
            elif group == 2:  # start significance
                if not (xflgs & self._X_S):
                    start_significance()
                    xflgs |= self._X_S
            elif group == 3:  # field separator
                xflgs = 0
            elif group == 4:  # exchange mark and destination pointer
                ma = A[a3] & W18
                t = self.rd(ma)
                self.wr(ma, A[a4])
                A[a4] = t
            elif group == 0o101:  # message character m
                if xflgs & self._X_S:
                    mc = self.rd((e + (pat & 0o77) + 1) & W18)
                    A[a4] = self._bp_incr(A[a4])
                    self._bp_deposit(A[a4], mc)
                else:
                    emit_fill()
            elif group == 0o105:  # skip m+1 if M
                if xflgs & self._X_M:
                    ppi = (pat & 0o77) + 2
            elif group == 0o106:  # skip m+1 if N
                if xflgs & self._X_N:
                    ppi = (pat & 0o77) + 2
            elif group == 0o107:  # skip m+1 always
                ppi = (pat & 0o77) + 2
            # advance the pattern: the operator number rides AC bits 4-5 and
            # its carry, bit 3, bumps the address
            A[ac] = (A[ac] + ((ppi & 3) << 30)) & W36
            A[ac] = (A[ac] + (ppi >> 2) + (1 if A[ac] & 0o040000000000 else 0)) & W36
            A[ac] = xflgs | (A[ac] & ~(0o047777000000 | self._X_FLAGS) & W36)
            if done:
                if doskip:
                    self.pc = (self.pc + 1) & W18
                return

    def _op_130(self, op, ac, e):
        """UFA -- unnormalised floating add, the result to AC+1.

        The answer goes to AC+1 and AC is left alone, and there is exactly ONE
        allowed normalising shift.  A program using UFA wants the bits where
        they fell.

        BOTH MODELS EXECUTE IT.  This first trapped on the KL, from the shared
        opcode table's cpus=ai -- but the KLX microcode listing
        (BB-AS80B-SM_1985) has a dedicated UFA/DFN section, KLH10 implements
        them for the KL series, and a pdp10-kl build executes them.  Three
        references against one table field.  The KL model runs the register
        path (_kl_fp1 carries kx10's if-not-UFA normalisation guard); the KA
        model keeps the KA-style body below, fitted against apsim --cpu ka.
        """
        A = self.ac
        if not self.cpu_ka:
            r, _lo = _kl_fp1(self, 0o130, A[ac], self.rd(e))
            A[(ac + 1) & 0o17] = r
            return
        an, ae, af = _fp_unpack(A[ac])
        bn, be, bf = _fp_unpack(self.rd(e))
        E = ae if ae > be else be
        sa = -af if an else af
        sb = -bf if bn else bf
        sh = E - ae
        sa = 0 if sh > 64 else sa >> (63 if sh > 63 else sh)
        sh = E - be
        sb = 0 if sh > 64 else sb >> (63 if sh > 63 else sh)
        f = sa + sb
        if f == 0:
            A[(ac + 1) & 0o17] = 0
            return
        neg = f < 0
        m = -f if neg else f
        if m >> _FP_FBITS:  # the one allowed shift
            m >>= 1
            E += 1
        w = ((E & 0o377) << _FP_FBITS) | (m & _FP_FMASK)
        A[(ac + 1) & 0o17] = (-w) & W36 if neg else w

    def _op_131(self, op, ac, e):
        """DFN -- negate the double in AC and C(E), the era's software format.

        The rule reads oddly and the reason is the format: a negative double is
        a negative (two's complement) HIGH word plus a small POSITIVE low word,
        so negating the pair moves one ulp across the boundary.  With a nonzero
        low fraction the high word is ONE'S-complemented rather than negated,
        and the low fraction becomes its complement 27 exponents down; with a
        zero low fraction there is no ulp to move and the high word is simply
        negated.

        Executes on BOTH models, and IDENTICALLY: pure word surgery (kx10
        case 0131, shared by its KA and KL builds; the KA differential
        answered the same on every draw, 2026-08-28).  The low word's TOP
        NINE BITS ARE PRESERVED VERBATIM -- DFN does not understand
        exponents at all.  Negate the low, keep its bits 27-35, one's-
        complement the high (+1 exactly when the negated low's mantissa is
        zero).  A "KA-fitted" arm recomputing the low exponent as ehi-27
        lived here until the KA differential ran: apsim's reading, never
        pinned to a KA oracle, wrong against pdp10-ka in 12 of 12.
        """
        A = self.ac
        hi, lo = A[ac], self.rd(e)
        nlo = ((lo ^ W36) + 1) & W36
        nhi = ((hi ^ W36) + (1 if (nlo & _FP_FMASK) == 0 else 0)) & W36
        nlo = (nlo & _FP_FMASK) | (lo & ~_FP_FMASK & W36)
        A[ac] = nhi
        self.wr(e, nlo)

    def _kl_only(self, op):
        """Refuse an instruction the KA10 does not have.

        The double-word group, the conversions and ADJSP all arrived with the
        KI10 or KL10; a KA10 traps them as MUUOs.  Gating them is the same
        argument as cpu_ka in __init__ -- a machine that answers an instruction
        it does not have misreports itself to anything that asks.
        """
        if self.cpu_ka:
            raise UnimplementedInstruction(op, (self.pc - 1) & W18)

    def _op_105(self, op, ac, e):
        """ADJSP -- add E to BOTH halves of a stack pointer at once.

        The count and the address move together, which is how a program takes
        several words of stack in one go instead of pushing them one at a time;
        each half wraps within itself.  E is an eighteen-bit SIGNED number, so
        a negative adjustment gives the stack back.
        """
        self._kl_only(op)
        n = (e & W18) - (1 << 18) if (e & 0o400000) else (e & W18)
        A = self.ac
        lh = ((A[ac] >> 18) + n) & W18
        rh = (A[ac] + n) & W18
        A[ac] = _word((lh << 18) | rh)
        if lh == 0:
            self.f_arov = self.f_trap1 = 1  # pushdown overflow, exactly as PUSH signals it

    def _op_120(self, op, ac, e):
        """DMOVE -- a two-word operand into AC and AC+1."""
        self._kl_only(op)
        A = self.ac
        A[ac] = self.rd(e)
        A[(ac + 1) & 0o17] = self.rd((e + 1) & W18)

    def _op_121(self, op, ac, e):
        """DMOVN -- the pair, NEGATED as one 72-bit two's-complement number.

        Not two independent negations: the sign lives in bit 0 of the high word
        and the low word carries magnitude, so negating means negating the
        whole double.  _dw_get/_dw_put are the pair-to-integer conversion the
        double-length multiply and divide already use.
        """
        self._kl_only(op)
        A = self.ac
        A[ac], A[(ac + 1) & 0o17] = _dw_put_gap(-_dw_get(self.rd(e), self.rd((e + 1) & W18)))

    def _op_124(self, op, ac, e):
        """DMOVEM -- the pair from AC and AC+1 out to E and E+1."""
        self._kl_only(op)
        A = self.ac
        self.wr(e, A[ac])
        self.wr((e + 1) & W18, A[(ac + 1) & 0o17])

    def _op_125(self, op, ac, e):
        """DMOVNM -- the pair out to memory, negated."""
        self._kl_only(op)
        A = self.ac
        hi, lo = _dw_put_gap(-_dw_get(A[ac], A[(ac + 1) & 0o17]))
        self.wr(e, hi)
        self.wr((e + 1) & W18, lo)

    def _op_122_126(self, op, ac, e):
        """FIX / FIXR -- float to integer, truncating toward zero or rounding.

        A value too large to hold stores NOTHING and raises AROV; returning a
        clamped integer would be indistinguishable to a program that checks the
        flag but not the value, which is the same reasoning as the divide check
        in _fp_long_div.
        """
        self._kl_only(op)
        r = _fp_fix(self.rd(e), op == 0o126)
        if r is None:
            self.f_arov = self.f_trap1 = 1
            return
        self.ac[ac] = r

    def _op_127(self, op, ac, e):
        """FLTR -- integer to float, rounded."""
        self._kl_only(op)
        self.ac[ac] = _fp_fltr(self.rd(e))

    def _fp_long(self, fam, ac, e):
        """FADL / FSBL / FMPL / FDVL -- the KA10/KI10 long forms, index 1.

        A full double-length result in the era's software format: the high word
        in AC as usual, and 27 exponents below it a low word holding the
        fraction bits a single word would have dropped.  Exact in 54 bits, so
        there is no rounding variant and no rounding here.

        THE LOW WORD IS ALWAYS POSITIVE, which is the detail that makes this
        more than "compute in double and split".  A negative result is the
        two's complement of the whole high word, so the low fraction cannot
        simply carry the sign: one ulp crosses over into the high word and the
        low fraction becomes its complement.  An underflowed low exponent
        stores ZERO rather than a wrapped exponent -- the opposite of what
        _fp_pack does for the high word, where a program is expected to read
        the flags.

        Ported from apsim, whose implementation is fitted to 60 KA10 oracle
        cases and whose alignment boundary was measured at every distance from
        50 to 76 -- so the sticky shift below (a negative shifted down leaves
        -1 ulp out to 64, and the operand vanishes from 65) is measured
        behaviour, not a plausible rule.  Python's >> on a negative int floors,
        which is the same arithmetic shift, so the stickiness comes for free.
        """
        A = self.ac
        xn, xe, xf = _fp_unpack(A[ac])
        yn, ye, yf = _fp_unpack(self.rd(e))
        if fam == 3:
            return self._fp_long_div(ac, xn, xe, xf, yn, ye, yf)
        if fam == 2:  # FMPL
            neg = xn != yn
            E = xe + ye - _FP_BIAS
            m = xf * yf  # exact in 54 bits
        else:  # FADL / FSBL
            if fam == 1:
                yn = not yn
            E = max(xe, ye) + _FP_FBITS
            sa = -(xf << _FP_FBITS) if xn else (xf << _FP_FBITS)
            sb = -(yf << _FP_FBITS) if yn else (yf << _FP_FBITS)
            sh = E - _FP_FBITS - xe
            sa = 0 if sh > 64 else sa >> (63 if sh > 63 else sh)
            sh = E - _FP_FBITS - ye
            sb = 0 if sh > 64 else sb >> (63 if sh > 63 else sh)
            f = sa + sb
            neg = f < 0
            m = -f if neg else f
            E -= _FP_FBITS
        if m == 0:
            A[ac] = A[(ac + 1) & 0o17] = 0
            return
        top = m.bit_length() - 1
        if top != _FP_LONGTOP:  # normalise the top magnitude bit to 53
            m = m >> (top - _FP_LONGTOP) if top > _FP_LONGTOP else m << (_FP_LONGTOP - top)
            E += top - _FP_LONGTOP
        hi, lo = m >> _FP_FBITS, m & _FP_FMASK
        if neg and lo:
            hi += 1  # one ulp crosses over into the high word
            if hi >> _FP_FBITS:
                hi >>= 1
                E += 1
            lo = (1 << _FP_FBITS) - lo
        hiw = ((E & 0o377) << _FP_FBITS) | (hi & _FP_FMASK)
        A[ac] = (-hiw) & W36 if neg else hiw
        A[(ac + 1) & 0o17] = (
            ((((E - _FP_FBITS) & 0o377) << _FP_FBITS) | lo) if (lo and E - _FP_FBITS >= 0) else 0
        )

    def _fp_long_div(self, ac, negd, ed, xf, yn, ye, dv):
        """FDVL -- the dividend is the DOUBLE-length number in AC and AC+1.

        The quotient is one word; the remainder comes back in AC+1 with the
        dividend's sign, 27 exponents down, and STORED RAW -- unnormalised.
        apsim's note is the one worth carrying: that was fitted to 60 KA10
        oracle cases exactly and no normalising rule fits any of them.

        The hardware keeps the quotient inside 27 bits by PRE-shifting the
        dividend, losing its low bit, rather than by folding a quotient bit
        back afterwards; the era's remainders are what show the difference.
        """
        A = self.ac
        if xf >= (dv << 1):
            # THE DIVIDE CHECK, and three details of it matter.  It tests the
            # dividend's HIGH fraction against TWICE the divisor's, both with
            # exponents cleared and magnitudes taken; it happens BEFORE the
            # double-length dividend is assembled; and nothing is stored.
            # Cornwell's kx10_cpu.c case 0171 is the rule -- `if (BR >= (AR <<
            # 1)) { FLAGS |= OVR|NODIV|FLTOVR|TRP1; break; }` ahead of `BR =
            # (BR << 27) + MQ` -- read out by the apsim session, which had the
            # source but not a runnable binary.  TRP1 is not modelled here.
            #
            # It subsumes a zero divisor: dv == 0 makes the test always true.
            # And it is what makes the single pre-shift below EXACTLY
            # sufficient rather than merely usually so -- a dividend under
            # twice the divisor goes under it in one shift, so the quotient
            # fits in 27 bits and cannot overflow the shift by _FP_GUARD.
            self.f_fov = self.f_arov = self.f_nodiv = self.f_trap1 = 1
            return
        lf = _fp_unpack(A[(ac + 1) & 0o17])[2]
        md = (xf << _FP_FBITS) + (-lf if (negd and lf) else lf)
        eq = ed - ye + _FP_BIAS
        sh = 0
        if (md >> _FP_FBITS) >= dv:
            md >>= 1
            eq += 1
            sh = 1
        q, rm = divmod(md, dv)
        # q fits in 27 bits because the divide check above guarantees it, so
        # this shift stays inside 64 bits.  apsim's did NOT, before that check
        # was there: an unnormalised divisor let q reach 33 bits, q << 32
        # needed 65, and its uint64_t accumulator dropped the top one.  That
        # divergence is how the missing check was found -- see
        # tests/test_pdp10.py and apsim 2455883.
        A[ac] = _fp_pack(negd != yn, eq, q << _FP_GUARD, 0, self)
        el = ed - _FP_FBITS + sh
        if rm and el >= 0:
            r = ((el & 0o377) << _FP_FBITS) | (rm & _FP_FMASK)
            A[(ac + 1) & 0o17] = (-r) & W36 if negd else r
        else:
            A[(ac + 1) & 0o17] = 0

    def _op_140_177(self, op, ac, e):
        """FAD / FSB / FMP / FDV -- four families of eight.

        Within a family: index 0 is the plain form, 2 stores to memory, 3 to
        both, and 4-7 repeat those ROUNDED, with 5 taking its operand as the
        immediate word E,,0.  Index 1 is the KA/KI-only LONG form (FADL and
        friends), which a KL10 traps -- see _fp_long, and cpu_ka in __init__ for
        why the default processor must refuse them rather than compute them.

        I FIRST RECORDED HERE THAT CLOSING INDEX 1 NEEDED AN ORACLE WE DID NOT
        HAVE, reasoning that apsim could not help because these are illegal on
        a KL10.  Wrong: apsim implements them behind its own --cpu ka, fitted
        to 720 cases against Cornwell's pdp10-ka with no divergence, so the
        oracle existed and was one question away.  The error was inferring the
        state of another tool from what its default configuration does.

        NOTHING IN THE CORPUS EXECUTES FLOATING POINT AT ALL, long mode or
        otherwise -- zero FP instructions of any family across the whole era
        gate.  So this group is coverage against a file someone assembles later
        rather than something the gates exercise, which is worth knowing before
        trusting it.

        THAT CLAIM WAS FIRST MADE WITH A BLIND INSTRUMENT and is worth the
        warning.  Wrapping Machine._op_140_177 after import measures nothing:
        _OP_DISPATCH captures the function objects at module load, so a
        monkeypatch on the class is never consulted.  The first probe reported
        zero FP -- and also zero POP, on a gate that executes 1036 of them,
        which is what gave it away.  Re-run against _OP_DISPATCH with a
        self-check that must fire before the result counts, the FP answer held.
        Patch the TABLE, and make any probe prove it can see before believing
        its silence.

        On a DIVIDE CHECK nothing is stored -- neither accumulator nor memory
        -- and FOV, AROV and NODIV say why, which is what the program tests.
        This used to raise, because pymdl modelled no flags and a silent refusal
        would have been indistinguishable from a completed division.
        """
        fam, idx = (op - 0o140) >> 3, op & 7
        if idx == 1:
            # THE LONG FORMS ARE KS10-ONLY MUUOS, NOT KL10 ONES.  This gate
            # first read "a KL10 traps these" from apsim's comment; a local
            # pdp10-kl build EXECUTES FADL (1.0+1.0 -> 2.0, measured), and
            # DEC's KS10 note is the real source of the trap story.  So the
            # KA model keeps its pdp10-ka-fitted software-format path, and
            # the KL model computes them through the register algorithm,
            # whose MQ tail is exactly the long forms' low word.
            if self.cpu_ka:
                return self._fp_long(fam, ac, e)
            if fam == 3:
                r = _kl_fdvl(self, self.ac[ac], self.ac[(ac + 1) & 0o17], self.rd(e))
                if r is None:
                    return  # divide check: nothing stored
                self.ac[ac], self.ac[(ac + 1) & 0o17] = r
                return
            r, lo = _kl_fp1(self, op, self.ac[ac], self.rd(e))
            self.ac[ac] = r
            self.ac[(ac + 1) & 0o17] = lo if lo is not None else 0
            return
        rnd, mode = idx >= 4, idx & 3
        A = self.ac
        bw = ((e & W18) << 18) if mode == 1 else self.rd(e)
        if fam == 3:
            r = _kl_fdv(self, A[ac], bw, rnd)
            if r is None:
                return  # divide check OR zero dividend: NOTHING is stored
        else:
            r, _lo = _kl_fp1(self, op, A[ac], bw)
        if mode == 2:
            self.wr(e, r)
        elif mode == 3:
            A[ac] = r
            self.wr(e, r)
        else:
            A[ac] = r
        return

    def _op_256(self, op, ac, e):
        """XCT -- execute the instruction at E, without moving the PC past it.

        A one-line recursion: decode the word and dispatch it, exactly as step
        would.  The depth guard is apsim's (64) and exists because an XCT
        pointing at itself is otherwise an unbounded recursion in the host.

        There were briefly TWO of these: pymdl already had an unguarded XCT and
        ec69393 added this one, because the apsim differential listed XCT among
        the raising instructions and I read that as "not implemented".  It was
        the random INNER instruction raising -- XCT propagates it, correctly.
        The duplicate survived ruff (F811 does not look inside a class body) and
        the suite (Python takes the second definition, which was this one).
        Kept this rather than the original for the depth guard; the original's
        save-and-restore of the PC was a no-op, since reading a word does not
        move it.
        """
        d = getattr(self, "_xdepth", 0)
        if d > 64:
            raise MDLError("PDP-10 XCT chain too deep (PC=%o)" % self.pc)
        w = self.rd(e)
        self._xdepth = d + 1
        self._irw = w  # a JRSTF under XCT walks the XCT'd word's chain
        try:
            self.exec_op(
                (w >> 27) & 0o777,
                (w >> 23) & 0o17,
                self.ea((w >> 22) & 1, (w >> 18) & 0o17, w & W18),
            )
        finally:
            self._xdepth = d
        return

    def _op_264(self, op, ac, e):
        """JSR -- save the return at E, enter at E+1.

        The saved word is XWD(flags, PC): the program flags in the left half,
        which is what makes JSR a subroutine call a handler can return through
        with JRSTF.  pymdl stored a zero left half while it modelled no flags,
        and that was a real divergence -- USER alone is 010000, so even with
        nothing else set the halves differ.
        """
        self.wr(e, _word((self.flags_pack() << 18) | (self.pc & W18)))
        self.jump((e + 1) & W18)
        return

    def _op_266(self, op, ac, e):
        """JSA -- E gets the accumulator, the accumulator gets (E,,PC)."""
        A = self.ac
        self.wr(e, A[ac])
        A[ac] = _word(((e & W18) << 18) | (self.pc & W18))
        self.jump((e + 1) & W18)
        return

    def _op_267(self, op, ac, e):
        """JRA -- the inverse of JSA: restore the accumulator from where its
        own left half points, then jump to E."""
        A = self.ac
        A[ac] = self.rd((A[ac] >> 18) & W18)
        self.jump(e)
        return

    def _op_265(self, op, ac, e):
        """JSP -- the return in the accumulator, flags in its left half."""
        A = self.ac
        A[ac] = _word((self.flags_pack() << 18) | (self.pc & W18))
        self.jump(e)
        return

    # byte instructions
    def _op_133(self, op, ac, e):
        """IBP when the AC field is zero, ADJBP otherwise (KL/KS).

        pymdl treated every AC field as IBP, so `ADJBP 6,ptr' incremented the
        pointer in memory and left the accumulator holding whatever it had.

        ADJBP moves a byte pointer by the SIGNED count in the accumulator and
        answers the adjusted pointer THERE, leaving memory alone.  The KL
        PRESERVES THE POINTER'S OWN ALIGNMENT CLASS: the rung ladder is
        res, res+S, res+2S, ... with res = P mod S -- NOT re-anchored at the
        right edge, which is what this did before (a pointer at P=17, S=8
        adjusted by a whole number of words came back at P=20).  Capacity is
        the number of rungs that fit, (36 - res) div S; when it is zero (the
        byte cannot fit at this alignment -- P=18 S=36, or any S > 36) the
        KL raises AROV/TRAP1 and stores nothing.  An OVERHANGING P (rung
        index past the top, e.g. P=35 S=9) is a valid position one byte
        BEFORE the word's ladder: adjust by zero from 35@X answers 8@X-1.
        Derived from a 42-cell KLH10 probe table (S=9, six P classes, seven
        adjustments) and re-swept afterwards; a byte size of zero is
        returned unaltered.
        """
        if ac == 0 or self.cpu_ka:  # ADJBP does not exist on a KA10
            self.wr(e, self._bp_incr(self.rd(e)))
            return
        A = self.ac
        bp = self.rd(e)
        pos, size = (bp >> 30) & 0o77, (bp >> 24) & 0o77
        if size == 0:
            A[ac] = bp
            return
        res = pos % size
        per = (36 - res) // size
        if per <= 0:
            # AROV and NO DIVIDE both: the microcode divides by the capacity,
            # and the capacity is zero (KLH10, S=44 probe: flags 400040)
            self.f_arov = self.f_trap1 = self.f_nodiv = 1
            return  # no store
        idx = (pos - res) // size
        n = (bp & W18) * per + (per - 1 - idx) + _sgn(A[ac])
        naddr, r = divmod(n, per)  # Python divmod floors: backward wraps land right
        npos = res + size * (per - 1 - r)
        A[ac] = _word((bp & ~((0o77 << 30) | W18)) | (npos << 30) | (naddr & W18))
        return

    def _op_134(self, op, ac, e):
        A = self.ac
        bp = self._bp_incr(self.rd(e))
        self.wr(e, bp)
        A[ac] = self._bp_load(bp)
        return

    def _op_135(self, op, ac, e):
        A = self.ac
        A[ac] = self._bp_load(self.rd(e))
        return

    def _op_136(self, op, ac, e):
        A = self.ac
        bp = self._bp_incr(self.rd(e))
        self.wr(e, bp)
        self._bp_deposit(bp, A[ac])
        return

    def _op_137(self, op, ac, e):
        A = self.ac
        self._bp_deposit(self.rd(e), A[ac])
        return

    def _op_250(self, op, ac, e):
        A = self.ac
        A[ac], m = self.rd(e), A[ac]
        self.wr(e, m)
        return

    def _op_251(self, op, ac, e):
        """BLT -- block transfer, ending when a word has been moved INTO E.

        Three things pymdl was missing, all of which apsim documents against
        SIMH and against programs that depend on them:

        THE EMPTY CASE.  If the destination already lies above E the count is
        zero: nothing moves and the accumulator is left alone.  pymdl always
        moved at least one word.  BASIC inserts a directory line by shifting
        the directory down one, and the first line typed shifts a directory
        that is still empty -- source and destination at the top of core with E
        one BELOW the destination.  Moving a word there walks out of the job.

        THE POINTER WRITE-BACK.  The updated (source+1,,destination+1) goes
        back into the accumulator.  pymdl never wrote it.

        UNLESS THE TRANSFER WROTE THE ACCUMULATOR ITSELF, in which case what
        was moved there stays.  `BLT 17,17' is how a program restores all
        sixteen accumulators at once, and the stack pointer it puts back in
        AC17 is the last word moved; storing a pointer over it leaves the
        program returning through a stack that is not there.
        """
        A = self.ac
        src, dst = A[ac] >> 18, A[ac] & W18
        d0 = dst
        if dst > (e & W18):
            return
        while True:
            self.wr(dst, self.rd(src))
            if dst == (e & W18):
                break
            src, dst = (src + 1) & W18, (dst + 1) & W18
        if not self.cpu_ka and not (d0 <= ac <= (e & W18)):
            # the KA10 leaves the accumulator as it was (pdp10-ka, every
            # draw); the PRM calls the final AC indeterminate, so each model
            # is pinned to its own oracle -- KL writes back source+1,,dest+1
            A[ac] = _word((((src + 1) & W18) << 18) | ((dst + 1) & W18))
        return

    def _op_uuo(self, op, ac, e):
        self.uuo(self, op, ac, e)
        return

    def _skip_if(self, cond, diff):
        # cond: 0 never, 1 <, 2 =, 3 <=, 4 always, 5 >=, 6 !=, 7 >
        if (
            (cond == 1 and diff < 0)
            or (cond == 2 and diff == 0)
            or (cond == 3 and diff <= 0)
            or cond == 4
            or (cond == 5 and diff >= 0)
            or (cond == 6 and diff != 0)
            or (cond == 7 and diff > 0)
        ):
            self.pc = (self.pc + 1) & W18

    def _jump_if(self, cond, val, e):
        if (
            (cond == 1 and val < 0)
            or (cond == 2 and val == 0)
            or (cond == 3 and val <= 0)
            or cond == 4
            or (cond == 5 and val >= 0)
            or (cond == 6 and val != 0)
            or (cond == 7 and val > 0)
        ):
            self.jump(e)


# opcode -> family handler, built from the disjoint families above.
_OP_DISPATCH = {}
for _ops, _nm in (
    ((0o132,), "_op_132"),
    (range(0o140, 0o200), "_op_140_177"),
    (range(0o200, 0o220), "_op_200_217"),
    (range(0o500, 0o600), "_op_500_577"),
    (range(0o400, 0o500), "_op_400_477"),
    (range(0o600, 0o700), "_op_600_677"),
    (range(0o270, 0o274), "_op_270_273"),
    (range(0o274, 0o300), "_op_274_277"),
    (range(0o220, 0o224), "_op_220_223"),
    (range(0o224, 0o230), "_op_224_227"),
    (range(0o230, 0o234), "_op_230_233"),
    (range(0o234, 0o240), "_op_234_237"),
    ((0o243,), "_op_243"),
    (range(0o240, 0o243), "_op_240_242"),
    (range(0o244, 0o247), "_op_244_246"),
    (range(0o300, 0o320), "_op_300_317"),
    (range(0o330, 0o340), "_op_330_337"),
    (range(0o340, 0o350), "_op_340_347"),
    (range(0o360, 0o370), "_op_360_367"),
    (range(0o350, 0o360), "_op_350_357"),
    (range(0o370, 0o400), "_op_370_377"),
    (range(0o320, 0o330), "_op_320_327"),
    ((0o252,), "_op_252"),
    ((0o253,), "_op_253"),
    ((0o254,), "_op_254"),
    ((0o255,), "_op_255"),
    ((0o260,), "_op_260"),
    ((0o261,), "_op_261"),
    ((0o262,), "_op_262"),
    ((0o263,), "_op_263"),
    ((0o256,), "_op_256"),
    ((0o264,), "_op_264"),
    ((0o265,), "_op_265"),
    ((0o266,), "_op_266"),
    ((0o267,), "_op_267"),
    ((0o105,), "_op_105"),
    ((0o100,), "_op_100"),
    ((0o102, 0o103, 0o106, 0o107), "_op_102_107"),
    ((0o104,), "_op_104"),
    ((0o123,), "_op_123"),
    ((0o257,), "_op_257"),
    (range(0o110, 0o114), "_op_110_113"),
    ((0o114, 0o115), "_op_114_115"),
    ((0o116,), "_op_116"),
    ((0o117,), "_op_117"),
    ((0o130,), "_op_130"),
    ((0o131,), "_op_131"),
    ((0o120,), "_op_120"),
    ((0o121,), "_op_121"),
    ((0o124,), "_op_124"),
    ((0o125,), "_op_125"),
    ((0o122, 0o126), "_op_122_126"),
    ((0o127,), "_op_127"),
    ((0o133,), "_op_133"),
    ((0o134,), "_op_134"),
    ((0o135,), "_op_135"),
    ((0o136,), "_op_136"),
    ((0o137,), "_op_137"),
    ((0o250,), "_op_250"),
    ((0o251,), "_op_251"),
):
    for _o in _ops:
        _OP_DISPATCH[_o] = getattr(Machine, _nm)
del _ops, _nm, _o


# ---------------------------------------------------------------------------
# The MDL bridge: marshal pymdl objects into the machine, run, unmarshal.
# ---------------------------------------------------------------------------

# type codes (muddle.mcr324's TYPMAK census; see subrs/nlibdb.py)
TFIX, TCHSTR, TATOM, TWORD, TFALSE, TFLOAT = 1, 38, 39, 56, 17, 2

_CODE_BASE = 0o040000  # code REGION base: blocks load once
# at stable bases growing upward from
# here (a PURVEC analogue); the region
# runs to _DATA_BASE
_P_BASE = 0o002000
_TP_BASE = 0o006000
_DATA_BASE = 0o440000  # marshal heap: above the code region,
# below the interpreter's 7xxxxx
# service space.  Persistent-machine
# era: one heap for the session.
# 0o400000 starved the CODE region:
# the raw compiler's lazily-loaded
# fbins alone total 113,823 words by
# the 13th sample (measured; no
# fragmentation -- the bump is words
# + 8/block) and DBL's next block
# crossed the old ceiling.  One notch
# up gives code 131,072 words; the
# heap keeps 81,408 against a 66,039
# peak over the full 14-sample sweep.
_GCTOP = 0o677000  # the heap's FRETOP: the last address
# below the interpreter's own cells
# ($TLOSE at 0o700000, GCDUMP, the
# service space).  alloc() past this
# trampled the $T type-word cells.

# Boundary coherence bookkeeping.  The full per-entry sweeps (every
# registered vector re-rendered, every atom handle probed, every rendered
# cell read back) were 95% of a compile's wall-clock -- the era had no
# boundary at all, one address space, so the sweeps are pure emulation tax
# and cutting them changes no semantics.  Interp->machine staleness is
# tracked by MUTATION GENERATIONS: types._Seq.set/putrest bump a global
# counter per backing store, and the refresh re-renders a vector only when
# its store's generation moved since that vector's last render.
# Generations, never a clearable dirty set: an id-reuse or a second
# machine can only cause an extra render, not a stale one.
# PYMDL_FULL_BOUNDARY=1 restores the full sweeps for differential debugging.
_FULL_BOUNDARY = bool(os.environ.get("PYMDL_FULL_BOUNDARY"))
_STORE_GEN = {}  # id(store) -> generation at last mutation
_STORE_GEN_N = [0]
_TRACK_STORES = [False]  # armed at first machine build


def _touch_store(store):
    if _TRACK_STORES[0]:
        _STORE_GEN_N[0] += 1
        _STORE_GEN[id(store)] = _STORE_GEN_N[0]


def _vec_reach(orig):
    """The generation record a vector render depends on: its own store and
    each DIRECT element's store -- exactly the one level the full sweep's
    per-element re-pair used to guarantee (strings rebuilt in place, a
    replaced element re-pointed).  Deeper list content was never refreshed
    by the sweep either (the documented read-only-cells gap)."""
    d = {id(orig.store): _STORE_GEN.get(id(orig.store), 0)}
    for el in orig.items:
        st = getattr(el, "store", None)
        if type(st) is list:
            d[id(st)] = _STORE_GEN.get(id(st), 0)
    return d


# RMCALL's SAVM cell and the address its PUSHJ returns to.  SAVM is one word,
# as in uuoh.mcr147 -- the era's RMCALL is not reentrant either.  The tail
# address is synthetic: no release symbol names RMCALL's second half, and this
# emulator dispatches a service by the PC it lands on.
_SAVM = 0o004777
_RMCALL_TAIL = 0o004776
_LISTYP_SVC = 0o004775
_UTYPE_SVC = 0o004774
_CHRDON_SVC = 0o004773  # STRING-walk row (eval.mcr111:1810)
_1CHGT_SVC = 0o004772
_1CHINC_SVC = 0o004771


def _symbol_addresses(interp):
    """name -> address over the release symbol table (SQUOTA's own)."""
    from .subrs.nlibdb import _squoze_table

    CH = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"
    out = {}
    for sq, addr in _squoze_table(interp).items():
        v, name = sq, ""
        for _ in range(6):
            v, d = divmod(v, 40)
            name = CH[d] + name
        out[name.strip()] = addr & W18
    return out


class _Marshal:
    """Renders pymdl objects into machine words in the data region."""

    def __init__(self, m):
        self.m = m
        self.free = _GCTOP  # grows DOWN; see alloc
        self.handles = {}  # id(obj) -> handle address
        self.uvecs = []  # (addr, n, uvector) regions
        self.vecs = []  # (addr, n, vector) pair regions
        m._objects = {}  # handle address -> pymdl object
        m._list_cells = {}  # cell address -> (list obj, index)
        self.glotop = {}  # (name, oblist) -> slot offset
        self.glotop_base = None  # the cell region, alloc'd on first RGLOC
        m._cell_w0 = {}  # cell address -> the [type,,next] we wrote
        m._cell_w1 = {}  # cell address -> the value word we wrote (reclaim sweep)
        m._marshal = self
        self.owner = {}  # cell addr -> ("glo", key) | ("vec", i)
        # | ("uvec", i): the reflect's reverse map
        self.vec_gen = []  # parallel to vecs: store generation at
        # last render (refresh skips unmoved)
        self.pending_links = {}  # ATOM key -> handle addr whose oblist
        # link is still zero (swept, not scanned)
        T._Seq._mut_hook = _touch_store
        _TRACK_STORES[0] = True

    def alloc(self, n):
        # The heap grows DOWN from _GCTOP while the code region grows UP from
        # _CODE_BASE, so the two share one span and collide only when the
        # machine is genuinely full.  A FIXED boundary at _DATA_BASE could not
        # serve both configurations, because they want opposite splits of the
        # same 256K: measured, EC_RAW loads 83,231+ words of fbin code and
        # peaks at 37,657 heap words, while the interpreted default loads
        # ~9,300 words of code and needs 77,438 heap -- against a fixed
        # 81,408.  Sizing the constant for RAW (which does need the code) is
        # what starved default's heap by exactly the margin cargen's
        # PRED:BRANCH:GEN wanted.  Neither mode is short of MACHINE; they were
        # short of their side of a line drawn once.
        self.free -= n
        floor = getattr(self.m, "_code_next", _CODE_BASE)
        # LOC-registered objects (nlibdb's ILOC, for SUBRFY's rewritten code)
        # are planted at 0o360000 and grow UP.  They used to be safely inside
        # the code region, below a heap that began at _DATA_BASE; a heap that
        # descends from _GCTOP would walk into them, so they raise the floor
        # too.  The code loader already caps ITSELF below the lowest of them.
        _ip = getattr(self.m, "_interp", None)
        _loc = _ip is not None and _ip.__dict__.get("_loc_free")
        if _loc:
            floor = max(floor, _loc[0])
        if self.free < floor:
            # FRETOP, exactly the boundary the era's GC defended -- now the
            # real one: the heap has walked into the loaded code.  Crossing
            # it silently trampled the $T cells at 0o700000 (a compile run's
            # boundary refreshes re-marshalled the big tables until the bump
            # pointer walked into them); fail the way the era fails, loudly.
            raise MDLError("PDP-10 bridge: marshal heap exhausted (FRETOP)")
        return self.free

    def pair(self, obj):
        """The (type-word, value-word) pair for an MDL object.  Objects the
        machine has no word rendering for become HANDLES: an allocated
        address memoized both ways, so a value that merely flows through
        registers/stack and back into interpreter services keeps identity.

        One test per TYPE, in order, each handing off to the ``_pair_*`` method
        that renders it; the tail below is the fallback that makes a handle.
        The tests stay HERE rather than moving with their bodies -- the order
        is load-bearing (a CHANNEL must be caught by the VECTOR test before
        the generic tail, a PCODE before the FIX test) and reading them as one
        list is how you can see that."""
        if getattr(obj, "type_name", None) == "PCODE":
            return self._pair_pcode(obj)
        if isinstance(obj, T.String):
            return self._pair_string(obj)
        if isinstance(obj, T.Atom) and (
            getattr(obj, "_frame", None) is not None
            or getattr(obj, "_activation", None) is not None
            or getattr(obj, "_env_frame", None) is not None
        ):
            return self._pair_atom_interned(obj)
        if isinstance(obj, T.Atom):
            return self._pair_atom(obj)
        if isinstance(obj, T.Vector) and (
            obj.type_name in ("VECTOR", "TUPLE", "CHANNEL")
            or (getattr(obj, "primtype", None) == "VECTOR" and getattr(self.m, "_deep", False))
        ):
            return self._pair_vector(obj)
        if isinstance(obj, T._Seq) and obj.primtype == "LIST":
            return self._pair_list(obj)
        if isinstance(obj, T.Uvector) and obj.type_name == "UVECTOR":
            return self._pair_uvector(obj)
        if isinstance(obj, T.Fix) and (
            obj.type_name in ("FIX", "WORD")
            or _BUILTIN_PRIMTYPE.get(obj.type_name) == "WORD"
            or obj.type_name in _newtype_words(self.m)
        ):
            return self._pair_fix(obj)
        if isinstance(obj, T.Float):
            return self._pair_float(obj)
        if isinstance(obj, T.Character):
            return self._pair_character(obj)
        if isinstance(obj, T.Locative) and obj.type_name == "LOCR" and obj.kind == "dict":
            return self._pair_locr(obj)
        if isinstance(obj, (T.Subr, T.Fsubr)):
            return self._pair_subr(obj)
        # the object's OWN type first, its PRIMTYPE only as a fallback: a
        # CHANNEL is TCHAN (22), not the TVEC (21) of its PRIMTYPE, and
        # compiled code dispatches on the type word it is handed (BOPHAC's
        # OPCS reads .INCHAN and calls CNXTC1 with that pair).  A NEWTYPE
        # whose code the session KNOWS (seeded from era evidence, e.g.
        # pcomp.55save's AC=103/DATUM=104) marshals with that code -- era
        # pure code CAIEs against exactly it.
        tn = getattr(obj, "type_name", None)
        sess = getattr(getattr(self.m, "_interp", None), "_type_codes", None)
        code = ((sess.get(tn) if sess else None) or _TYPE_CODES.get(tn)) or _TYPE_CODES.get(
            getattr(obj, "primtype", None), 0
        )
        if isinstance(obj, T.Fix) and tn in ("ACTIVATION", "FRAME"):
            # era STACK types: one word of data, and the word IS the
            # identity (MAKACT's time,,TB).  A handle per crossing pinned
            # every SPECBIND round-trip's stand-in forever -- 71k dead
            # ACTIVATIONs were 99% of a compile's FRETOP exhaustion.
            # The code lives in _TYPMAK_CODE (43/37), NOT _TYPE_CODES --
            # the sess/_TYPE_CODES lookup above answers 0 for these.
            from .subrs.spec_subrs import _TYPMAK_CODE as _TMC5

            icode = code or _TMC5.get(tn, 0)
            if icode:
                return icode << 18, obj.value & W36
        key = id(obj)
        addr = self.handles.get(key)
        if addr is None:
            addr = self.alloc(1)
            self.handles[key] = addr
            self.m._objects[addr] = obj
        return code << 18, addr

    def _pair_pcode(self, obj):
        # a PCODE is a CHTYPE'd word (its Python class is Fix): the Fix
        # branch below would marshal it as a bare number, and an RSUBR
        # vector's code slot round-trips back as Fix 0 -- eval's PCODE
        # dispatch then cannot see it (round 86, the marshal/reflect
        # frontier).  A typed handle keeps identity: TPCODE (census 79)
        # over a registered heap word.
        key = id(obj)
        addr = self.handles.get(key)
        if addr is None:
            addr = self.alloc(1)
            self.handles[key] = addr
            self.m._objects[addr] = obj
            self.m.wr(addr, obj.value & W36)
        return (79 << 18), addr

    def _pair_string(self, obj):
        # cached by identity: an MDL STRING's length never changes (PUT
        # replaces characters), so the words are rebuilt in place on a
        # re-marshal.  Allocating fresh per pair() call let the boundary
        # refresh burn the heap linearly across a compile run.
        s = obj.value
        nw = (len(s) + 4) // 5 or 1
        key = id(obj)
        addr = self.handles.get(key)
        if addr is None:
            addr = self.alloc(nw)
            self.handles[key] = addr
            self.m._objects[addr] = obj
        for k in range(nw):
            w = 0
            for j, ch in enumerate(s[5 * k : 5 * k + 5]):
                w |= (ord(ch) & 0x7F) << _SH[j]
            self.m.wr(addr + k, w)
        # 440700,,addr: "before the first byte of word addr" -- the first
        # ILDB steps P to 29 and reads char 0 from addr itself (mdlsave's
        # decode convention, run in reverse)
        bp = (0o44 << 30) | (0o07 << 24) | (addr & W18)
        return (TCHSTR << 18) | len(s), bp

    def _pair_atom_interned(self, obj):
        # a FRAME / ACTIVATION / ENVIRONMENT object (an ATOM in Python
        # only): its identity is the frame it names, so it crosses as
        # an identity handle under its own type code -- keyed by the
        # atom's NAME it would come back as the bare atom, and the
        # compiled frame printer's CFUNCT/CARGS (MUDBUG;FR&) would
        # then be handed EVAL the atom for #FRAME EVAL.
        from .subrs.spec_subrs import _TYPMAK_CODE as _TMC6

        key = id(obj)
        addr = self.handles.get(key)
        if addr is None:
            addr = self.alloc(1)
            self.handles[key] = addr
            self.m._objects[addr] = obj
        return _TMC6.get(obj.type_name, 37) << 18, addr

    def _pair_atom(self, obj):
        # a real atom block: [value cell: 2][oblist link: 1][ASCIZ pname
        # words] -- the TATOM value word is an AOBJN -(len),,addr, which
        # is exactly what the era HASHER's <ADD A [3,,3]> then AOBJN
        # over the pname counts on.
        # keyed by VALUE (name, oblist), not id: an ATOM is one identity
        # per oblist, and services minting transient T.Atom results
        # (_skip_return paths) burned a fresh block per call -- 85% of
        # the compile's heap went to duplicate atom renders.
        key = ("ATOM", obj.name, getattr(obj, "oblist", None))
        addr = self.handles.get(key)
        npn = len(obj.name) // 5 + 1
        blocklen = 3 + npn
        if addr is None:
            addr = self.alloc(blocklen)
            self.handles[key] = addr
            self.m._objects[addr] = obj
            for k in range(0, npn):
                w = 0
                for j, ch in enumerate(obj.name[5 * k : 5 * k + 5]):
                    w |= (ord(ch) & 0x7F) << _SH[j]
                self.m.wr(addr + 3 + k, w)
        # word 2 is the OBLIST link: compiled <OBLIST? atm> reads it
        # directly -- cup's compiled body is SKIPN B,2(atom) / JRST
        # no-oblist / JUMPL B,direct / ADD B,C(7) / MOVE B,(B): a ZERO
        # link answers FALSE, a NEGATIVE link is the oblist pointer
        # ITSELF, and a POSITIVE link is an offset dereferenced through
        # location 7.  Write a negative-left-half link over the OBLIST's
        # handle so the JUMPL path takes it whole.  Repaired on every
        # marshal: an atom is often rendered before its OBLIST object
        # exists (DECLARE!-OP's first render precedes the CODING loads
        # that create OP).
        if self.m.rd(addr + 2) == 0:
            interp5 = getattr(self.m, "_interp", None)
            obls = getattr(interp5, "oblists", None) if interp5 else None
            obname = getattr(obj, "oblist", None) or "ROOT"
            oblobj = obls.get(obname) if obls else None
            if oblobj is not None:
                vw5 = self.pair(oblobj)[1] & W18
                self.m.wr(addr + 2, ((-1 << 18) & W36) | vw5)
                self.pending_links.pop(key, None)
            else:
                # still unresolvable: the boundary sweeps THIS list, not
                # every handle (10k+ probes per entry was measurable)
                self.pending_links[key] = addr
        return (TATOM << 18), _word((-blocklen) << 18) | addr

    def _pair_vector(self, obj):
        # NEWTYPE vectors get the real layout unless _deep_newtypes is
        # turned OFF.  It was once off by default, on the theory that
        # rendering a node graph per call was prohibitive where nothing
        # read the slots -- but a caller cannot know that, and measuring
        # it (era compiler recompiling its own CARANA, six functions, the
        # same work both ways) showed no difference in time at all while
        # the shallow rendering lost two of them outright.
        #
        # The cost is not time, it is HEAP, and on a big module it bites:
        # compiling CODGEN's SEQ-GEN renders node graphs enough to exhaust
        # FRETOP, and because alloc() is a bump pointer with nothing to
        # reclaim it, every LATER compile in that image then fails at once.
        # Shallow got one function further there -- but by reading past a
        # handle, which is the unsoundness this replaces (its own failures
        # there are OUT-OF-BOUNDS).  The real defect is the missing
        # reclamation, not the faithful layout; measured both ways so the
        # trade is on the record rather than assumed away.
        # a real vector: contiguous (type,value) pairs, AOBJN -(2n),,addr;
        # element writes reflect back after the run, and a returned
        # mid-vector AOBJN unmarshals as a view of the original.
        #
        # A TUPLE gets the same layout, and must: a TUPLE *is* an argument
        # block of pairs, and compiled code walks it inline.  Rendered as a
        # one-word handle instead, COMCOD's <DEFINE ADDRESS:C ("TUPLE" T)
        # <CHTYPE (!.T) ADDRESS:C>> splices nothing and every instruction
        # the assembler builds through it loses its address part.
        key = id(obj)
        addr = self.handles.get(key)
        items = list(obj.items)
        n = len(items)
        if addr is None:
            # era vector = elements + TWO DOPE WORDS (appendix 1):
            # [400000(vector)|40000(bit),,grow][length-incl-dope,,gc].
            # They are load-bearing: CUP threads its entry-relocation
            # list through an EMPTY #RSUBR-ENTRY []'s dope words (writes
            # a next link into word 0 and reads word pairs as cells) --
            # without them the walk ran into the next heap object and
            # the code list went circular.
            addr = self.alloc(2 * n + 2)
            self.handles[key] = addr
            self.m._objects[addr] = obj
            for k, el in enumerate(items):
                tw, vw = self.pair(el)
                self.m.wr(addr + 2 * k, tw)
                self.m.wr(addr + 2 * k + 1, vw)
            self.m.wr(addr + 2 * n, _word(0o440000 << 18))
            self.m.wr(addr + 2 * n + 1, _word((2 * n + 2) << 18))
            self.vecs.append((addr, n, obj))
            self.vec_gen.append(_vec_reach(obj))
            vi = len(self.vecs) - 1
            for a in range(addr, addr + 2 * n):
                self.owner[a] = ("vec", vi)
        # the census's own codes: TVEC for a plain VECTOR, TARGS for a
        # TUPLE, and the SESSION code for a vector-primtype NEWTYPE --
        # era-compiled code reads such objects' slots DIRECTLY (PASS1's
        # NODE-TYPE fetch is MOVE C,1(A) on the NODE's AOBJN), so an
        # opaque handle puts garbage where a slot belongs.  Round 50's
        # TUPLE lesson, generalized.
        tn3 = obj.type_name
        if tn3 == "VECTOR":
            tcode = 21
        elif tn3 == "TUPLE":
            tcode = 34
        else:
            interp3 = getattr(self.m, "_interp", None)
            sess3 = getattr(interp3, "_type_codes", {}) if interp3 else {}
            from .subrs.spec_subrs import _TYPMAK_CODE as _TMC3

            tcode = sess3.get(tn3) or _TMC3.get(tn3) or _TYPE_CODES.get(tn3) or 21
        return (tcode << 18), _word((-2 * n) << 18) | addr

    def _pair_list(self, obj):
        # real list cells: [eltype,,next][value] per node, TDEFER
        # indirection for elements whose type word carries data in its
        # right half (strings) -- compiled code walks these inline
        # (HRRZ next / MOVE 1(cell)).  Read-only rendering: identity is
        # preserved on the way back through the cell map.
        key = id(obj)
        addr = self.handles.get(key)
        # the SESSION code first: a LIST-primtype NEWTYPE (the
        # compiler's DATUM, ADDRESS:C, OFFPTR...) must keep its own
        # code or every compiled TYPE? dispatch on it falls through
        # (round 86: comcod's ADDR:VALUE1 "BAD ADDRESS" on a
        # round-tripped address object) -- same chain the
        # uvector branch above uses
        interp2 = getattr(self.m, "_interp", None)
        sess2 = getattr(interp2, "_type_codes", {}) if interp2 else {}
        from .subrs.spec_subrs import _TYPMAK_CODE as _TMC2

        code = (
            sess2.get(obj.type_name)
            or _TMC2.get(obj.type_name)
            or _TYPE_CODES.get(obj.type_name)
            or 11
        )  # TLIST
        if isinstance(obj, T.False_):
            code = TFALSE
        elif obj.type_name == "FORM":
            code = 12
        if addr is not None:
            return (code << 18), addr
        items = list(obj.items)
        n = len(items)
        if n == 0:
            return (code << 18), 0
        # per-NODE cells: every cons cell of the chain gets ONE machine
        # image, keyed by node identity, so a REST tail marshals to the
        # SAME address the parent chain's walk reaches -- compiled CAME
        # on list tails is address equality, the era's own semantics
        # (CODGEN's STACK:L walks .STK toward a tail stored in ADDR-SYM;
        # a separately-rendered tail never compares equal and the walk
        # RESTs off the end into CERR2).  Rendering node-by-node also
        # unifies chains shared through PUTREST in either render order.
        node = obj
        head_addr = 0
        prev = None
        for k in range(n):
            naddr = self.handles.get(id(node)) if (node is not None and node is not obj) else None
            if naddr is not None:  # tail already rendered: link it
                if prev is not None:
                    self.m.wr(prev, (self.m.rd(prev) & ~W18 & W36) | naddr)
                    self.m._cell_w0[prev] = self.m.rd(prev)
                else:
                    head_addr = naddr
                break
            here = self.alloc(2)
            if node is not None:
                self.handles[id(node)] = here
                self.m._objects[here] = node
            if prev is None:
                head_addr = here
            else:
                self.m.wr(prev, (self.m.rd(prev) & ~W18 & W36) | here)
                self.m._cell_w0[prev] = self.m.rd(prev)
            tw, vw = self.pair(items[k])
            if tw & W18:
                blk = self.alloc(2)
                self.m.wr(blk, tw)
                self.m.wr(blk + 1, vw)
                self.m.wr(here, (18 << 18))  # TDEFER
                self.m.wr(here + 1, blk)
            else:
                self.m.wr(here, (tw & ~W18 & W36))
                self.m.wr(here + 1, vw)
            self.m._list_cells[here] = (obj, k)
            self.m._cell_w0[here] = self.m.rd(here)  # to detect splices
            self.m._cell_w1[here] = self.m.rd(here + 1)
            prev = here
            nxt_node = node._rest() if hasattr(node, "_rest") else None
            node = nxt_node
        self.handles[key] = head_addr
        return (code << 18), head_addr

    def _pair_uvector(self, obj):
        # a uniform vector: AOBJN pointer -(n),,addr, ONE WORD per element.
        # For words the element word is the value itself (written back
        # after the run; a returned AOBJN into the region unmarshals as a
        # VIEW).  For structured elements the word is the element's VALUE
        # WORD -- its pointer -- with the type carried by the UTYPE, which
        # is how the era stores ![...!] of NEWTYPE vectors: COMPDEC's
        # ALLACS is a UVECTOR of ACs, and CACS's REACS walks it doing
        # MOVE 1,(2) / SETZM 17(1) on each AC's fields.  Writing zeros for
        # such elements sent AC1=0 and the SETZM cleared address 17 -- the
        # P register.
        items = obj.items
        n = len(items)
        # cached by identity (a UVECTOR's length is fixed); elements are
        # rewritten in place on every marshal so the machine view stays
        # current.  Fresh-per-call allocation burned the heap: a compile
        # run's boundary refreshes re-marshalled ALLACS and the template
        # tables until the bump pointer walked into the $T region.
        key = id(obj)
        addr = self.handles.get(key)
        fresh = addr is None
        if fresh:
            addr = self.alloc(max(1, n) + 1)  # +1: the UTYPE dope word
            self.handles[key] = addr
            self.m._objects[addr] = obj
        allfix = all(isinstance(x, T.Fix) for x in items)
        for k, x in enumerate(items):
            if isinstance(x, T.Fix):
                self.m.wr(addr + k, x.value & W36)
            else:
                self.m.wr(addr + k, self.pair(x)[1] & W36)
        # the dope word one past the elements: its GETYP field is the
        # uniform type -- eval.mcr111:1833's UTYPE does HLRE A,D / SUBM
        # D,A / GETYP A,(A), i.e. reads exactly this word.  The element
        # type resolves through the same tables the marshaller uses.
        ut = 1 if allfix else 0
        if items and not allfix:
            tn2 = getattr(items[0], "type_name", None)
            interp2 = getattr(self.m, "_interp", None)
            sess2 = getattr(interp2, "_type_codes", {}) if interp2 else {}
            from .subrs.spec_subrs import _TYPMAK_CODE as _TMC

            ut = sess2.get(tn2) or _TMC.get(tn2) or _TYPE_CODES.get(tn2, 0)
        self.m.wr(addr + n, _word((ut & 0o17777) << 18))
        if allfix and fresh:
            self.uvecs.append((addr, n, obj))  # write-back only for words
            ui = len(self.uvecs) - 1
            for a in range(addr, addr + n):
                self.owner[a] = ("uvec", ui)
        return (19 << 18), _word((-n << 18)) | addr  # TUVEC

    def _pair_fix(self, obj):
        # ANY object of PRIMTYPE WORD marshals as its own word, never as a
        # handle: compiled code reads such a constant for its VALUE.
        # BOPHAC's OPCS ends MOVSI A,@13(R) -- indirect through its
        # %<TYPE-C OPCODE WORD> reference item -- so that item's value word
        # has to BE the type code, not the address of a handle.
        if obj.type_name == "FIX":
            code = TFIX
        else:
            code = (
                _TYPE_CODES.get(obj.type_name) or _newtype_words(self.m).get(obj.type_name) or TWORD
            )
        return code << 18, _word(obj.value)

    def _pair_float(self, obj):
        return TFLOAT << 18, T.float_to_word(obj.value)

    def _pair_character(self, obj):
        # TCHRS: the character's own code in the value word.  Compiled code
        # compares it against literals -- BOPHAC's OPCS classifies what
        # CNXTC1 hands back with CAIN B,50 / CAIG B,132 and only consumes
        # (CREDC1) when it is a name character.  A handle here makes every
        # such test read an address.
        return (3 << 18), _word(ord(obj.ch) if hasattr(obj, "ch") else ord(str(obj)[-1]))

    def _pair_locr(self, obj):
        # %<RGLOC atom T> (ch19.4): in the era a global value lives in a
        # two-word cell of the GLOTOP table, and the RGLOC vector item's
        # VALUE IS the slot offset -- compiled code does
        #     MOVE 1,55(R) / ADD 1,GLOTOP+1 / PUSH TP,1(1)
        # (PASS1's (VARTBL ,LVARTBL) binding), and compiled SETG stores
        # through the same cell.  Back it with a real region: allocate the
        # table on first use, point C(GLOTOP)/C(GLOTOP+1) at it, give each
        # atom a cell initialized from its GVAL, and let execute_rsubr
        # reflect writes back after the run.
        key = obj.key
        off = self.glotop.get(key)
        if off is None:
            if self.glotop_base is None:
                self.glotop_base = self.alloc(1024)
                ga = getattr(self.m, "_glotop_addr", None)
                if ga:
                    self.m.wr(ga, self.glotop_base)
                    self.m.wr(ga + 1, self.glotop_base)
                # code from ANOTHER era image reads the base from ITS OWN
                # GLOTOP cell: the extracted 1977 TELL does ADD C,1373 --
                # the 54 image's GLOTOP+1 (build54/ours.syms: GLOTOP=1372)
                # -- and with only the 55 cell served it added 0, fetched
                # zeros, and SIOTed to channel 0: ran faultlessly, printed
                # nothing (zork-player, 2026-09-05).  Serve any registered
                # image's cell too (register_era_symbols).
                era = getattr(getattr(self.m, "_interp", None), "_era_syms", None) or {}
                ea = era.get("GLOTOP")
                if ea:
                    self.m.wr(ea, self.glotop_base)
                    self.m.wr(ea + 1, self.glotop_base)
            off = 2 * len(self.glotop) + 2
            self.glotop[key] = off
            self.owner[self.glotop_base + off] = ("glo", key)
            self.owner[self.glotop_base + off + 1] = ("glo", key)
            cur = obj.container.get(key)
            # an UNASSIGNED global's cell holds the era's all-ones word
            # (env.gunbound: #UNBOUND *777777777777*), NOT zeros: the
            # extracted 1977 TELL gates its scripting copy on SKIPL of the
            # SCRIPT-CHANNEL cell, and a zero cell read as "scripting on"
            # doubled every console line (zork-player Dec-04, 2026-09-05)
            tw, vw = self.pair(cur) if cur is not None else (W36, W36)
            self.m.wr(self.glotop_base + off, tw)
            self.m.wr(self.glotop_base + off + 1, vw)
        return (40 << 18), off  # TLOCD,,slot-offset

    def _pair_subr(self, obj):
        # A SUBR carries its name below its block.  COMPIL;SBRNAM's
        # IHACK-NAME is the whole protocol:
        #
        #     MOVSI A,<TYPE-CODE ATOM> / HRRZ B,(TP) / MOVE B,@-1(B)
        #
        # -- the word at (subr)-1 points at a cell holding the ATOM, and
        # the pair returned is (TATOM, that word).  PASS1's SUBR-NAME asks
        # every SUBR call node its name this way, so a bare handle leaves
        # the compiler analysing a nameless ATOM: CARANA's <MEMQ .S '![MAX
        # MIN * / - +!]> then misses and its GET-DF indexes with 0.
        key = id(obj)
        addr = self.handles.get(key)
        if addr is None:
            block = self.alloc(2)  # [name-link][the SUBR itself]
            addr = block + 1
            self.handles[key] = addr
            self.m._objects[addr] = obj
            cell = self.alloc(1)
            self.m.wr(cell, self.pair(T.Atom(obj.name, None))[1])
            self.m.wr(block, cell)
        return (5 if isinstance(obj, T.Subr) else 6) << 18, addr


# MCALL entry-name -> the pymdl SUBR it is (witnessed in era code:
# FOPEN/FCLOSE are the OPEN/CLOSE SUBR entries, EVECTO/EUVECT the
# evaluated VECTOR/UVECTOR builders; unknown names error loudly)
_MCALL_SUBRS = {
    "UNASSI": "UNASSIGN",  # subrad.nbin (mudbug's subrfy) calls it; eval.mcr111 MFUNCTION UNASSIGN
    "FOPEN": "OPEN",
    "FCLOSE": "CLOSE",
    "PARSE": "PARSE",
    "EQUAL": "=?",
    "NEQUAL": "N=?",
    "GUNASS": "GUNASSIGN",
    "EVAL": "EVAL",
    "LIST": "LIST",
    "EVECTO": "VECTOR",
    "EUVECT": "UVECTOR",
    "FREAD": "READ",
    "FPRINT": "PRINT",
    "ERROR%": "ERROR",
    # main.mid.352: `IMFUNCTION ERROR%,SUBR,ERROR` is immediately followed by
    # `RERR1: ENTRY`, the DEFAULT error entry.  The ERROR MFUNCTION above it
    # reads ,ERROR's own GVAL and `JRST RERR1` when it is still the
    # unchanged SUBR, so compiled code arriving at RERR1 is an MDL ERROR
    # being signalled with no user handler in the way -- the same SUBR.
    # Without this the signal itself failed ("MCALL RERR1: no bridge for
    # this entry yet") and hid whatever error was actually being reported.
    "RERR1": "ERROR",
    # fopen.mid.62:241 -- `MFUNCTION FOPEN,SUBR,[OPEN]` falls straight into
    # `FOPEN1: ENTRY`, and `MFUNCTION NFOPEN,SUBR,[OPEN-NR]` reaches it with a
    # JRST, so FOPEN1 is the shared body of both.  Same shape as RERR1.
    "FOPEN1": "OPEN",
    "UVECTO": "UVECTOR",
    # round 85: the six unresolved MCALL names from the round-84
    # census.  Each is the six-char SQUOZE of its SUBR's atom --
    # except MRETUR, which is the assembly LABEL: eval.mcr111:3105
    # MFUNCTION MRETUR,SUBR,[RETURN]
    "APPLIC": "APPLICABLE?",
    "PRIMTY": "PRIMTYPE",
    "PRINTT": "PRINTTYPE",
    "GETDEC": "GET-DECL",
    "MRETUR": "RETURN",
    "DISMIS": "DISMISS",
    # the assembly LABEL of PRINTSTRING's entry (its atom SQUOZEs past six
    # characters); the July 1977 Zork TELL's <MCALL 2 PRINTSTRING> carries it
    "PSTRNG": "PRINTSTRING",
}


_MCALL_LABEL_INV = {}


def _resolve_mcall(interp, nm):
    """The pymdl SUBR an MCALL entry name means: the explicit map first,
    then the symbol's own name (most SUBR entries are named after their
    SUBR: LVAL, MAX, LOOKUP...), then the C-prefixed arithmetic entries
    (CEXP -> EXP)."""
    t = _MCALL_SUBRS.get(nm)
    if t is not None:
        return t
    # The release table is keyed by the era ASSEMBLY LABEL, and 108 SUBRs are
    # declared `MFUNCTION label,SUBR,name` with a label that is NOT the name
    # (MRETUR/RETURN, GASCII/ASCII, PLUS/+, %TYPEQ/TYPE?, ...).  SUBR_LABELS
    # is that harvest; inverted it resolves every one of them, where the map
    # above had to name each by hand.
    from .subrs.squoze import SUBR_LABELS

    _inv = _MCALL_LABEL_INV
    if not _inv:
        for _name, _label in SUBR_LABELS.items():
            _inv.setdefault(_label, _name)
    t = _inv.get(nm)
    if t is not None and getattr(interp.gvals.get((t, None)), "type_name", None) in (
        "SUBR",
        "FSUBR",
    ):
        return t
    for cand in (nm, nm[1:] if nm.startswith("C") else None):
        if not cand:
            continue
        v = interp.gvals.get((cand, None))
        if v is not None and getattr(v, "type_name", None) in ("SUBR", "FSUBR"):
            return cand
    return None


def register_era_symbols(interp, mapping):
    """Serve interpreter entries at ANOTHER era image's absolute addresses.

    Era machine code runs against the interpreter that assembled it: the 1977
    Zork RSUBRs (built on the MDL 54 image) jump to FINIS at 703036 and MPOPJ
    at 760454 and MCALL PSTRNG at 757151, where squoze.tab55 -- the symbol
    table this machine is built from -- places the same entries elsewhere.
    Register that image's {name: addr} (zork-mdl's build54/ours.syms is one
    source; only the names the code reaches are needed): a name this machine
    SERVICES (FINIS, MPOPJ, ...) gets the same service at the given address,
    and any other name becomes an MCALL/ACALL callee there, resolved to its
    SUBR by _resolve_mcall (PSTRNG -> PRINTSTRING).

    Merges into interp._era_syms for machines not yet built, and patches a
    live machine in place, so the call works before or after the first RSUBR
    executes."""
    d = getattr(interp, "_era_syms", None)
    if d is None:
        d = interp._era_syms = {}
    add = {str(k): int(v) & W18 for k, v in mapping.items()}
    d.update(add)
    m = getattr(interp, "_pdp10_m", None)
    if m is not None:
        rev = m.uuo.__self__.rev
        for nm, ad in add.items():
            fn = m.services.get(m._syms[nm]) if nm in m._syms else None
            if fn is not None:
                m.services[ad] = fn
            else:
                rev.setdefault(ad, nm)
        # a registered GLOTOP names the other image's base cell (see
        # _pair_locr); if the glotop table already exists, serve it there now
        ea = add.get("GLOTOP")
        base = getattr(getattr(m, "_marshal", None), "glotop_base", None)
        if ea and base is not None:
            m.wr(ea, base)
            m.wr(ea + 1, base)


# TYPMAK codes for handle marshalling (primtype/type -> code)
_TYPE_CODES = {
    "LIST": 11,
    "FORM": 12,
    "VECTOR": 21,
    "UVECTOR": 19,
    "ATOM": TATOM,
    "CHANNEL": 22,
    "OBLIST": 20,
    "TEMPLATE": 21,
}


def _newtype_words(m):
    """NEWTYPEs of PRIMTYPE WORD -> the code pymdl allocated for each.  A
    compiled constant like %<TYPE-C OPCODE WORD> is one of these, and it must
    marshal as a word (see _Marshal.pair)."""
    interp = getattr(m, "_interp", None)
    if interp is None:
        return {}
    out = {}
    for name, prim in getattr(interp, "newtypes", {}).items():
        if prim == "WORD":
            out[name] = interp.__dict__.get("_type_codes", {}).get(name, TWORD)
    return out


class NoEmulator(Exception):
    """PYMDL_NO_PDP10=1: the PDP-10 emulator is switched off.

    The project's destination is a PURE PYTHON MDL -- the emulator is backward
    compatibility for era-authored artifacts, not the goal.  This
    switch measures how far off that destination we are: with it set, every
    door into the emulator refuses, and whatever still fails is exactly the
    work left.  Off by default; nothing in an ordinary run sets it."""


def _no_emulator(door):

    if os.environ.get("PYMDL_NO_PDP10"):
        raise NoEmulator("PDP-10 emulator disabled (PYMDL_NO_PDP10): " + door)


def _chain_intact(m, head):
    """True when a rendered LIST's cells still hold the [type,,next] words we
    wrote.  Compiled code splices lists in place -- MDLLIB's IF-NOT builds
    (<NOT .PRED>) and then HRRMs .BODY into the cell's rest -- so a memoized
    Python object is only still the truth if nothing rewrote the chain."""
    rec = getattr(m, "_cell_w0", None)
    if not rec:
        return True
    cell, seen = head & W18, 0
    while cell and seen < 100000:
        w0 = rec.get(cell)
        if w0 is None or m.rd(cell) != w0:
            return False
        cell = w0 & W18
        seen += 1
    return True


_LIST_FAMILY_NAMES = {
    11: "LIST",
    12: "FORM",
    13: "SEGMENT",
    14: "FUNCTION",
    17: "FALSE",
    68: "DECL",
}


def _family_view(obj, code):
    """An identity hit must honor a LIST-FAMILY type word too: chkdcl's
    PUT-IN builds LISTs sharing a FORM's tail cells, so whichever holder
    unmarshals FIRST registers the cells under ITS type -- and SYMANA's
    `<OR ATOM FALSE>` result-type then came back as the LIST (OR ATOM
    FALSE).  DTMATCH's `<TYPE? .PAT FORM SEGMENT>` missed, TYPE-AND
    answered #FALSE (BAD-SYNTAX), and COND-GEN called every non-last
    clause NON REACHABLE.  The fix is era CHTYPE: a shared view
    (_share_as -- same cells, twins kept in step).  Two exemptions:
    SEGMENT halves stay as cached (compiled CDR hands back rest-tails
    under a SEGMENT half -- round 89), and FALSE stays as cached (a
    _share_as FALSE would not be a T.False_ instance, and truth tests
    isinstance on it)."""
    want = _LIST_FAMILY_NAMES.get(code)
    if want is None or code in (13, 17):
        return obj
    if getattr(obj, "type_name", None) == want:
        return obj
    if isinstance(obj, T._ConsList) and not isinstance(obj, T.False_):
        try:
            return obj._share_as(want)
        except Exception:
            return obj
    return obj


def _rebuild_list_in_place(m, obj, k, cell):
    """A registered chain whose cells no longer hold the [type,,next] words we
    wrote: compiled code PUTRESTed it in place (PASS1's PUT-DCL commute-inserts
    each required argument's SYMTAB at BNDL:TOP's head cell).  Rebuild the
    OWNING Python list's items from the machine chain IN PLACE -- same object,
    same handle, so the next render reuses the same cells and every pointer
    compiled code saved across the mutation stays live.  Building a fresh
    object here instead migrated the header to a new address at every
    boundary, and a chain saved before the migration stayed frozen at its
    first generation: BINDING-STRUCTURE kept exactly one SYMTAB per compile
    and BIND-CODE's per-variable walk ran off the end (CERR2 on any FUNCTION
    with two required arguments).  Re-registering the walked cells to this
    owner also migrates tail views (BNDL:BOT) onto the same store -- the
    era's cell identity IS that share."""
    busy = m.__dict__.setdefault("_list_rebuilding", set())
    if cell in busy:
        return None
    busy.add(cell)
    try:
        try:
            node0 = obj.view(k) if k else obj
        except Exception:
            return None
        if not hasattr(node0, "_rest"):
            return None
        items, addrs, c, seen = [], [], cell, 0
        while c and seen < 100000:
            w0 = m.rd(c)
            w1 = m.rd(c + 1)
            ec = (w0 >> 18) & 0o17777
            addrs.append((c, w0))
            if ec == 18:  # TDEFER: real pair elsewhere
                items.append(_unmarshal(m, m.rd(w1 & W18), m.rd((w1 & W18) + 1)))
            else:
                items.append(_unmarshal(m, (ec << 18), w1))
            c = w0 & W18
            seen += 1
        if c:  # cycle or over-long chain: not ours to repair
            return None
        # node surgery, not store surgery: these are cons-lists, and the
        # chain may already carry _cdr splices.  Rebuild by REUSING the node
        # object already registered at each cell -- the era's semantics is
        # that the cell IS the node, so every Python object holding a tail
        # (BSTB against codgen's STK model) keeps its identity AND its
        # machine address.  Fresh tail nodes here carried no handles, the
        # next render re-allocated the tail at new cells, and STACK:L's
        # tail-identity walk ran past its stop, over-counting the argument
        # segment: MOVE B,2(TP) where era pass1's own QUOTCH reads 0(TP).
        # Links go through putrest, not a raw _cdr poke: the relink must
        # bump the cons generation and reach CHTYPEd twins, or stale _flat
        # caches serve the old spine (the truncated MACROS expansions).
        mar = getattr(m, "_marshal", None)
        chain = []
        for i, (ca, w0) in enumerate(addrs):
            if i == 0:
                nd = node0
            else:
                nd = m._objects.get(ca)
                if not (isinstance(nd, T._ConsList) and not nd._empty()):
                    nd = T.List([items[i]])
            chain.append(nd)
        empty_tail = T.List([])
        for i, nd in enumerate(chain):
            nd.set(1, items[i])
            nxt = chain[i + 1] if i + 1 < len(chain) else empty_tail
            if nd._rest() is not nxt:
                nd.putrest(nxt)
        for i, ((ca, w0), nd) in enumerate(zip(addrs, chain)):
            m._list_cells[ca] = (obj, k + i)
            m._cell_w0[ca] = w0
            m._cell_w1[ca] = m.rd(ca + 1)
            m._objects.setdefault(ca, nd)
            if mar is not None:
                mar.handles.setdefault(id(nd), ca)
        return node0
    finally:
        busy.discard(cell)


def _code_type_name(m, code):
    """The TYPE name a type-word code denotes, if the session knows one."""
    nm = _LIST_FAMILY_NAMES.get(code)
    if nm is not None:
        return nm
    interp = getattr(m, "_interp", None)
    for k, c in getattr(interp, "_type_codes", {}).items() if interp else ():
        if c == code:
            return k
    from .subrs.spec_subrs import _TYPMAK_CODE as _TMC6

    for k, c in _TMC6.items():
        if c == code:
            return k
    return None


def _unmarshal_list_family(m, code, value):
    # 68 is TDECL -- a DECL's PRIMTYPE is LIST (the census's own comment),
    # and PASS1 hands the function's #DECL across the bridge
    cell = value & W18
    hit = getattr(m, "_list_cells", {}).get(cell)
    if hit is not None and not _chain_intact(m, cell):
        rb = _rebuild_list_in_place(m, hit[0], hit[1], cell)
        if rb is not None:
            # the TYPE WORD of THIS read still governs -- FOSE's
            # <CHTYPE (...) FORM> came back a LIST through this exact
            # hole and chkdcl rejected the "LIST pattern" as
            # BAD-SYNTAX.  Only the DELIBERATE-CHTYPE codes retype
            # (FORM/FUNCTION/DECL): 11 is the neutral code compiled
            # cell walks use over any owner, and 13/17 are already
            # exempt in _family_view (the CDR encoding; FALSE truth
            # tests).
            return rb if code == 11 else _family_view(rb, code)
        hit = None
    if hit is not None:
        obj, k = hit
        return _family_view(obj.view(k) if k else obj, code)
    items = []
    addrs = []
    seen = 0
    while cell and seen < 100000:
        w0 = m.rd(cell)
        w1 = m.rd(cell + 1)
        ec = (w0 >> 18) & 0o17777
        addrs.append((cell, w0))
        if ec == 18:  # TDEFER: real pair elsewhere
            items.append(_unmarshal(m, m.rd(w1 & W18), m.rd((w1 & W18) + 1)))
        else:
            items.append(_unmarshal(m, (ec << 18), w1))
        cell = w0 & W18
        seen += 1
    if code == 12:
        out = T.Form(items)
    elif code == 17:
        out = T.False_(items)
    else:
        out = T.List(items)
        if code in (13, 14, 68):
            out.type_name = {13: "SEGMENT", 14: "FUNCTION", 68: "DECL"}[code]
    # close the identity circle for a machine-born chain: remember these
    # CELLS as this object's own render, per node, both directions --
    # the next unmarshal of any tail returns the same object, and a
    # re-marshal reuses the same addresses.  Without this, every
    # boundary crossing re-rendered the chain and a stored tail address
    # (CODGEN's ADDR-SYM keeps tails of the .STK stack model; STACK:L's
    # walk compares addresses) never matched the fresh cells.
    mar = getattr(m, "_marshal", None)
    if mar is not None and items:
        node = out
        for k, (ca, w0) in enumerate(addrs):
            m._list_cells.setdefault(ca, (out, k))
            m._cell_w0.setdefault(ca, w0)
            m._cell_w1.setdefault(ca, m.rd(ca + 1))
            if node is not None:
                # register the id ONLY when _objects actually takes the
                # node (holding it alive): a transient node registered
                # by id but not held dies, its id gets reused by an
                # unrelated object, and that object then marshals to a
                # stale list cell -- nondeterministic corruption.
                if ca not in m._objects:
                    m._objects[ca] = node
                    mar.handles[id(node)] = ca
                node = node._rest() if hasattr(node, "_rest") else None
    return out


def _unmarshal_atom(m, code, value):
    addr = value & W18
    obj = getattr(m, "_objects", {}).get(addr)
    if obj is not None:
        return obj
    out = []  # rebuild from the ASCIZ pname
    a = addr + 3
    for _ in range(40):
        w = m.rd(a)
        done = False
        for sh in _SH:
            c = (w >> sh) & 0x7F
            if c == 0:
                done = True
                break
            out.append(chr(c))
        if done or not w:
            break
        a += 1
    return T.Atom("".join(out))


def _unmarshal_vector(m, code, value):
    n2 = ((1 << 18) - (value >> 18)) & W18
    addr = value & W18
    mar = getattr(m, "_marshal", None)
    if mar is not None:
        for base, size, orig in mar.vecs:
            if base <= addr <= base + 2 * size and addr - base + n2 <= 2 * size:
                off = (addr - base) // 2
                return orig.view(off) if off else orig
    # MACHINE-BORN vector: compiled code IBLOCKs it zeroed, constructs
    # an object from it, and fills the slots by MOVEMs AFTERWARDS
    # (construct-then-fill; codgen's RSUBR-ENTRY outputs work this
    # way).  The interp-side copy must stay LIVE: register it once,
    # and on every later unmarshal hit refresh its items in place
    # from memory, so machine stores since the last read are visible.
    # Registering in mar.vecs also gives it boundary refresh/reflect.
    born = m.__dict__.setdefault("_machine_born", {})
    npairs = n2 // 2
    hit = born.get(addr)
    if hit is not None and len(hit.items) == npairs:
        for k in range(npairs):
            try:
                hit.set(k + 1, _unmarshal(m, m.rd(addr + 2 * k), m.rd(addr + 2 * k + 1)))
            except MDLError:
                pass
        return hit
    v = T.Vector([_unmarshal(m, m.rd(addr + 2 * k), m.rd(addr + 2 * k + 1)) for k in range(npairs)])
    born[addr] = v
    if mar is not None:
        mar.vecs.append((addr, npairs, v))
        mar.vec_gen.append(_vec_reach(v))
        vi = len(mar.vecs) - 1
        for a in range(addr, addr + 2 * npairs):
            mar.owner[a] = ("vec", vi)
        m._objects.setdefault(addr, v)
    return v


def _unmarshal_uvector(m, code, value):
    n = ((1 << 18) - (value >> 18)) & W18
    addr = value & W18
    mar = getattr(m, "_marshal", None)
    if mar is not None:
        for base, size, orig in mar.uvecs:
            if base <= addr <= base + size and addr - base + n <= size:
                off = addr - base
                v = object.__new__(T.Uvector)
                v.store = orig.store
                v.offset = orig.offset + off
                v.type_name = "UVECTOR"
                return v
    # elements by the DOPE word's uniform type, not blindly as FIXes:
    # a uvector of structured objects carries their VALUE WORDS (handle
    # addresses), and rebuilding those as FIXes is how ALLACS -- a
    # uvector of #AC vectors with an RGLOC cell -- came back from
    # GLOTOP reflection as ![66782 66783 ...!] and the register
    # allocator lost every AC (round 86's BAD ADDRESS root).
    dope = ((m.rd(addr + n) >> 18) & 0o17777) if n else 0
    objs = getattr(m, "_objects", {})
    els = []
    for k in range(n):
        w = m.rd(addr + k) & W36
        hit = objs.get(w) if (w >> 18) == 0 and w else None
        if hit is not None:
            els.append(hit)
        elif 1 < dope < 0o200 and dope != 56:  # plausible structured
            # uniform type code -- an in-machine AOBJN or stack word in
            # the dope slot (left half -2 etc.) must NOT be treated as
            # a type
            els.append(_unmarshal(m, (dope << 18), w & W18))
        else:
            els.append(T.Fix(_sgn(w)))
    return T.Uvector(els)


def _unmarshal_newtype(m, code, value, typeword, interp):
    key = None
    if interp is not None:
        for k2, c in interp.__dict__.get("_type_codes", {}).items():
            if c == code:
                key = k2
                break
    if key is None:
        from .subrs.spec_subrs import _TYPMAK_CODE as _TMC4

        for k2, c in _TMC4.items():
            if c == code:
                key = k2
                break
    if key is not None:
        from .subrs.spec_subrs import _BUILTIN_PRIMTYPE, _primtype_of

        prim = _BUILTIN_PRIMTYPE.get(key) if interp is None else _primtype_of(interp, key)
        if prim in ("WORD", "FIX"):
            return T.Fix(value & W36).chtype(key)
        inner = _unmarshal(m, (_TYPE_CODES.get(prim, 0) << 18) | (typeword & W18), value)
        if getattr(inner, "type_name", None) == key:
            return inner  # identity preserved (e.g. an
            # RSUBR-ENTRY's _entry_offset)
        return inner.chtype(key)


def _unmarshal(m, typeword, value):
    obj = getattr(m, "_objects", {}).get(value)
    if obj is not None:
        if not (isinstance(obj, T._Seq) and obj.primtype == "LIST" and not _chain_intact(m, value)):
            # the identity hit must still honor a NEWTYPE type word:
            # compiled DEALLOCATE conses its expansion (cells registered as
            # LIST nodes) and returns it CHTYPEd -- (TSPLIC,,head-cell).
            # Returning the cached LIST here dropped the SPLICE, and the
            # assembler then swap-processed the instruction as a plain
            # list: the half-transposed SUB TP,13(M), the last defect
            # between a compiled RSUBR and a callable one.  Same data,
            # retyped shared view, exactly what era CHTYPE means.
            # ONLY NEWTYPE codes: the built-in list-family halves are
            # overloaded by compiled cell encodings (a compiled CDR hands
            # back its rest-tail under a SEGMENT half), so those keep the
            # cached identity as before.
            code0 = (typeword >> 18) & 0o17777
            if code0 and code0 not in _LIST_FAMILY_NAMES:
                want = _code_type_name(m, code0)
                if want and want != getattr(obj, "type_name", None) and isinstance(obj, T._Seq):
                    from .subrs.type_ops import _share_data_part

                    return _share_data_part(obj).chtype(want)
            if code0 in _LIST_FAMILY_NAMES:
                return _family_view(obj, code0)
            return obj
    code = (typeword >> 18) & 0o17777
    if code == 20:
        # TOBLS: the value may be an atom's oblist LINK word -- a negative
        # left half over the handle address (the JUMPL-direct shape compiled
        # OBLIST? passes through whole).  Resolve by the address half.
        obj = getattr(m, "_objects", {}).get(value & W18)
        if obj is not None:
            return obj
    if code == 34 and (value >> 18) >= 0o400000:
        # TARGS: a stack TUPLE block -- AOBJN -(2n),,addr over (type,value)
        # pair words.  Without this branch the pair fell through to a stray
        # object and comcod's <EMIT <INSTRUCTION ALLOCATE:SLOTS !.TSLOTS>>
        # spliced NOTHING: the emitted form lost its required slot atom and
        # the count-indexed dispatch indexed past its own pointer table.
        cnt = (0o1000000 - (value >> 18)) & W18
        addr2 = value & W18
        els = [_unmarshal(m, m.rd(addr2 + 2 * k), m.rd(addr2 + 2 * k + 1)) for k in range(cnt // 2)]
        return T.Vector(els).chtype("TUPLE")
    if code in (11, 12, 13, 14, 68) or (code == 17 and value):  # list-family: walk the cells
        return _unmarshal_list_family(m, code, value)
    if code == 17:
        return T.False_()
    if code == TATOM:  # value = AOBJN -(len),,addr
        return _unmarshal_atom(m, code, value)
    if code == 21:  # TVEC: AOBJN -(2n),,addr
        return _unmarshal_vector(m, code, value)
    if code == 19:  # TUVEC: AOBJN -(n),,addr
        return _unmarshal_uvector(m, code, value)
    if code == 0:
        # TLOSE with a payload: a #LOSE word, the census's type 0 -- what an
        # <IUVECTOR n> element is before anything is stored in it (they print
        # #LOSE *000000000000*), and what era-compiled frame temporaries carry
        # before first assignment.  (A fully zero pair still falls through to
        # no longer an error: fresh IBLOCK vectors are all zeros.)
        return T.Fix(_sgn(value)).chtype("LOSE")
    if code == 7:
        # TUNBOU -- "TYPE GIVEN TO UNBOUND OR UNASSIGNED ATOM" (the census).
        # Era-compiled code traffics in [TUNBOU,,0][-1] pairs for unsupplied
        # OPTIONALs (RET-TMP-AC's prologue synthesizes one), and such a pair
        # can cross back into pymdl as an MCALL argument or a returned value.
        # It maps to the binding sentinel: a pymdl SUBR receiving it behaves
        # as the era SUBR did receiving TUNBOU.
        from .env import UNASSIGNED

        return UNASSIGNED
    if code == TFIX:
        return T.Fix(_sgn(value))
    if code == TWORD:
        return T.Fix(_sgn(value)).chtype("WORD")
    if code == TFLOAT:
        return T.Float(T.word_to_float(value))
    if code == 3:  # TCHRS: a CHARACTER word
        return T.Character(chr(value & 0x7F))
    if code == TCHSTR:
        count = typeword & W18
        out = []
        p = (value >> 30) & 0o77
        addr = value & W18
        start = _BP_POS.get(p, 0)
        for k in range(count):
            i = start + k
            out.append(chr((m.rd(addr + i // 5) >> _SH[i % 5]) & 0x7F))
        return T.String("".join(out))
    # a NEWTYPE's code: assembled code carries it from <TYPE-CODE type>, which
    # answers the very code pymdl allocated, so the type word maps straight back
    interp = getattr(m, "_interp", None)
    nt = _unmarshal_newtype(m, code, value, typeword, interp)
    if nt is not None:
        return nt
    if code == 40:
        # TLOCD: pair() renders a GVAL locative as (TLOCD,,GLOTOP-slot-offset)
        # -- rebuild the locative to that atom's global slot.  The compiler
        # itself makes these: a compile-time GLOC of a referenced global
        # (codgen's CGLOC flow) hands the LOCD straight back through MCALL.
        mar40 = getattr(m, "_marshal", None)
        if mar40 is not None:
            off40 = value & W18
            for key40, o40 in mar40.glotop.items():
                if o40 == off40:
                    return T.Locative("dict", m._interp.gvals, key40, "LOCD")
    raise MDLError("PDP-10 bridge: cannot unmarshal type code %d yet" % code)


def _pure_block(interp, name):
    """The pure-code block a PCODE names, out of the era SAV database.  A
    purified RSUBR keeps no code of its own (ch19.4): its first slot is
    %<PCODE sav-file offset>, and every FBIN begins with a <<PCODE file>> form
    naming the SAV 'file' its code lives in (ch4.2.4).  Cached per name."""
    cache = interp.__dict__.setdefault("_pcode_blocks", {})
    if name not in cache:
        from .subrs.nlibdb import s_sav_block

        try:
            blk = s_sav_block(interp, [T.String(name), T.String("MUDSAV;SAV FILE")])
        except Exception:
            blk = None
        if blk is None or isinstance(blk, T.False_):
            blk = None
        else:
            # ch19.9: apply the block's fixup record.  At the release the
            # block was dumped for (the record's own head word) every delta is
            # zero and this is a no-op -- "they can be completely ignored when
            # an RSUBR is loaded into the same release" -- but a block carried
            # forward from another release needs its interpreter references
            # moved, exactly as the era loader did.
            from .subrs.nlibdb import fixup_record

            try:
                fx = fixup_record(interp, name)
            except Exception:
                fx = None
            if fx is not None:
                apply_fixups(interp, blk, fx)
        cache[name] = blk
    return cache[name]


def execute_pcode(interp, rsubr, args, pcode, entry=None):
    """APPLY a purified RSUBR: fetch its block from the SAV database and enter
    it at the PCODE's offset -- or at ``entry`` when an RSUBR-ENTRY supplies
    its own (ch19.7's ENTRY-LOC; the era fbins put a whole package in one
    block, the parent at the PCODE offset and each entry at its own)."""
    _no_emulator("execute_pcode -- a purified RSUBR from a SAV database")
    name = getattr(pcode, "_pcode_name", "")
    block = _pure_block(interp, name)
    if block is None:
        raise MDLError("PURE-CODE-NOT-FOUND", T.String(name))
    base = getattr(pcode, "_pcode_offset", 0)
    return execute_rsubr(
        interp, rsubr, args, code=block, entry=(entry if entry is not None else base), m_base=base
    )


class _Services:
    """The service routines compiled code calls back into.

    These were 82 closures nested inside `_machine_for`, which made that
    function 1,683 lines long and every one of them invisible to a grep for
    `def`.  They close over the same six things -- the Machine, the
    interpreter, the marshaller, the symbol table, the running RSUBR's
    reference-area cell, and the reverse symbol map -- so they are that
    object's methods, and `_machine_for` is once again just the wiring."""

    def __init__(self, m, interp, mar, syms, refbase):
        self.m = m
        self.interp = interp
        self.mar = mar
        self.syms = syms
        self.refbase = refbase
        self.rev = {}  # addr -> name; filled by _machine_for once built

    def finis(self, mach):
        """FINIS (uuoh.mcr147 CNTIN1/CONTIN): pop the current frame and
        resume at the popped-to frame's saved PC.  A funny frame built by
        BFRAME ends its activated PROG/REPEAT here mid-run -- control
        continues at the EXIT tag BFRAME planted in the outer frame's PCSAV
        (flagged 400000+M, i.e. index-field M makes it M-relative).  Only
        the synthetic bottom frame ends the run."""
        tb = mach.ac[AC_TB] & W18
        if tb == getattr(mach, "_tb_bottom", None):
            raise Halt("FINIS")
        # CNTIN1: HRRZS C,OTBSAV(TB) / HRRI TB,(C) -- pop one frame
        prev = mach.rd(tb + OTBSAV) & W18
        if not prev:
            raise Halt("FINIS")
        # SPECIAL bindings made inside the popped frame unbind with it
        # (CONTIN's CAME SP,SPSAV(TB) / PUSHJ P,SPECSTO)
        marks = getattr(mach, "_bind_marks", [])
        if marks and marks[-1][0] == tb:
            _tbm, depth = marks.pop()
            while len(mach._bindings) > depth:
                try:
                    _e = mach._bindings.pop()
                    if isinstance(_e, tuple):
                        st = getattr(mach, "_spec_cells", {}).get(_lkey(_e[1]))
                        if st and _e[0] in st:
                            st.remove(_e[0])
                    self.interp.unbind(_e[1] if isinstance(_e, tuple) else _e)
                except Exception:
                    pass
        mach.ac[AC_TB] = _word((mach.rd(tb + OTBSAV) & ~W18) | prev)
        tb = prev
        # CONTIN: restore the world from the now-current frame
        mach.ac[AC_TP] = mach.rd(tb + TPSAV)
        mach.ac[AC_P] = mach.rd(tb + PSAV)
        mach.ac[AC_AB] = mach.rd(tb + ABSAV)
        pc = mach.rd(tb + PCSAV)
        if (pc & W18) == self.syms.get("FINIS", -1):
            raise Halt("FINIS")  # the bottom frame's sentinel
        tgt = pc & W18
        idx = (pc >> 18) & 0o17  # 400000+M: index through M
        if idx:
            tgt = (tgt + mach.ac[idx]) & W18
        mach.jump(tgt)

    def mpopj(self, mach):
        top = mach._pop(AC_P)
        mach.jump(_word(mach.ac[AC_M] - top) & W18)

    def rmcall(self, mach):
        """RMCALL/NSPOPJ-family: the SUBR-tier return.  The SUBRFYed
        prologue rewrote SUBM M,(P) to either JFCL (raw return address on
        P) or MOVNS (P) (NEGATED return address, the SKIP-RET convention);
        return to the magnitude either way."""
        top = mach._pop(AC_P)
        if top & (1 << 35):
            top = (-top) & W36
        mach.jump(top & W18)

    def _popj_return(self, mach, result):
        """A PUSHJ-called service returning an MDL value in A/B."""
        tw, vw = self.mar.pair(result)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def cframe(self, mach):
        """CFRAME (main.mcr342 FRM1): the FRAME SUBR's internal.  A=0 is
        the no-argument call -- the LERR level's frame, <FRAME> -- else
        (A,B) carries a FRAME/PROCESS/ACTIVATION pair.  Same python as
        the FRAME SUBR; POPJ return.  First witnessed by MUDBUG;FR& NBIN
        (the compiled frame printer)."""
        from .subrs.control import s_frame

        a = _word(mach.ac[AC_A])
        args = [] if not a else [_unmarshal(mach, a, mach.ac[AC_B] & W18)]
        self._popj_return(mach, s_frame(self.interp, args))

    def cargs(self, mach):
        """CARGS (main.mcr342): the ARGS SUBR's internal -- (A,B) a
        FRAME pair, answer its argument TUPLE."""
        from .subrs.control import s_args

        arg = _unmarshal(mach, _word(mach.ac[AC_A]), mach.ac[AC_B] & W18)
        self._popj_return(mach, s_args(self.interp, [arg]))

    def cfunct(self, mach):
        """CFUNCT (main.mcr342): the FUNCT SUBR's internal -- (A,B) a
        FRAME pair, answer the ATOM whose application built the frame."""
        from .subrs.control import s_funct

        arg = _unmarshal(mach, _word(mach.ac[AC_A]), mach.ac[AC_B] & W18)
        self._popj_return(mach, s_funct(self.interp, [arg]))

    def cifltz(self, mach):
        """CIFLTZ (print.mcr334): compiled FLATSIZE -- C the radix, D the
        maximum, (A,B) the object.  Skip-return with the TFIX count when
        the object flattens within the maximum; plain return (the
        caller's JRST right after) when it does not.  Witnessed by
        MUDBUG;FR& NBIN sizing each frame line."""
        from .subrs.spec_subrs import s_flatsize

        ret = mach._pop(AC_P) & W18
        obj = _unmarshal(mach, _word(mach.ac[AC_A]), mach.ac[AC_B] & W18)
        mx = _sgn(mach.ac[AC_D])
        radix = _sgn(mach.ac[AC_C]) or 10
        res = s_flatsize(self.interp, [obj, T.Fix(mx), T.Fix(radix)])
        if isinstance(res, T.Fix):
            mach.ac[AC_A] = _word(TFIX << 18)
            mach.ac[AC_B] = _word(res.value)
            mach.jump((ret + 1) & W18)
        else:
            mach.jump(ret)

    def cilval(self, mach):
        """CILVAL: B holds the ATOM; return its local value in A/B
        (the compiled .VAR -- the census's most-demanded call service).
        A SPECBOUND atom's value lives in its binding CELL on TP: era
        compiled code stores through the triplet's value pair directly
        (round 86's GFRMID: <SET GFRMID 0> is a MOVEM, not a service
        call), so a live cell outranks the interp-level binding.  A cell
        still holding TUNBOU falls through to interp.lval, which raises
        the unassigned error with the right name."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        if not isinstance(atom, T.Atom):
            raise MDLError("CILVAL: B is not an ATOM handle")
        cells = getattr(mach, "_spec_cells", {}).get(_lkey(atom))
        if cells:
            b = cells[-1]
            tw = mach.rd(b + 2)
            if ((tw >> 18) & 0o17777) != 7 and tw:
                self._popj_return(mach, _unmarshal(mach, tw, mach.rd(b + 3)))
                return
        self._popj_return(mach, self.interp.lval_dynamic(atom))

    def cimemq(self, mach):
        """CIMEMQ: item pair in (A,B), structure pair in (C,D); skip-return
        (return address + 1) when the item is in the structure (compiled
        MEMQ -- witnessed in STRSRC's character-set search)."""
        ret = mach._pop(AC_P) & W18
        tw_s, vw_s = mach.ac[AC_C], mach.ac[AC_D]
        found = False
        if ((tw_s >> 18) & 0o17777) == TCHSTR:
            n = tw_s & W18
            bp = vw_s
            ch = mach.ac[AC_B] & 0x7F
            for _ in range(n):
                bp = mach._bp_incr(bp)
                if mach._bp_load(bp) == ch:
                    found = True
                    break
        else:
            item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
            struct = _unmarshal(mach, tw_s, vw_s)
            r = self._apply_subr("MEMQ", [item, struct])
            if not isinstance(r, T.False_):
                found = True
                # the VALUE -- the rest-tail from the match -- goes back
                # in (A,B), exactly as CIMEMB's callers require
                tw2, vw2 = self.mar.pair(r)
                mach.ac[AC_A] = _word(tw2)
                mach.ac[AC_B] = _word(vw2)
        if not found:
            # era CIMEMQ's not-found JUMPEs to NOM: #FALSE () in (A,B)
            mach.ac[AC_A] = _word(TFALSE << 18)
            mach.ac[AC_B] = 0
        mach.jump(ret + (1 if found else 0))

    def rtfals(self, mach):
        """RTFALS: load #FALSE () into A/B and return (PUSHJ'd right after
        a skip-return service's not-found path)."""
        mach.ac[AC_A] = TFALSE << 18
        mach.ac[AC_B] = 0
        mach.jump(mach._pop(AC_P) & W18)

    def _cerr(self, name):
        """The compiled error traps (mudits.mcr130), reached by JUMPcc from an
        inline bounds or type check.  Each carries its OWN error ATOM:

            CERR1:   MOVE A,EQUOTE NTH-BY-A-NEGATIVE-NUMBER
            CERR2:   MOVE A,EQUOTE NTH-REST-PUT-OUT-OF-RANGE
            CERR3:   MOVE A,EQUOTE UVECTOR-PUT-TYPE-VIOLATION
            COMPERR: MOVE A,EQUOTE ERROR-IN-COMPILED-CODE

        Reporting one message for all four says nothing about what the compiled
        code actually objected to."""

        def fn(mach):
            raise MDLError(name)

        return fn

    def ciequa(self, mach):
        """CIEQUA: pairs in (A,B) and (C,D); skip-return when =?.
        primit.mcr310:1092 -- "COMPILER'S ENTRY TO =? AND N=?" -- PUSHJes
        IEQUAL, the STRUCTURAL comparison (CINEQU shares the tail).  Identity
        here was too strict: codgen's <=? .AC-HACK '(STACK)> compared a
        machine-side copy against its reference-vector constant, got FALSE,
        and every argument reference fell into SPEC:REFERENCE:STACK's
        FRM-relative branch -- operands era CODGEN never emits for a
        (STACK)-called function (zero x=14 words in all of 2PASS1/3CACS)."""
        x = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        y = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        self._skip_return(mach, self._apply_subr("=?", [x, y]))

    def _channel_of(self, mach):
        ch = None
        try:
            ch = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        except MDLError:
            pass
        if getattr(ch, "type_name", None) != "CHANNEL":
            try:
                ch = self.interp.gval("OUTCHAN")
            except Exception:
                ch = None
        return ch

    def _apply_subr(self, name, args):
        from . import eval as _ev

        return _ev.apply_evaluated(self.interp, self.interp.gval(name), args)

    def _resync(self, obj):
        """Re-render ONE registered vector into machine memory.

        `_boundary_refresh` is outermost-ENTRY coherence (`m._depth == 1`), so
        a service that calls OUT and mutates interp state leaves the machine's
        copy stale for the rest of the run -- and era-compiled code reads a
        vector's slots DIRECTLY.  The printing services move a CHANNEL's
        column (io._track_column, slot 14), and MUDBUG;FR& NBIN reads it back
        with `MOVE AC2, 33(AC1)` / `CAIL AC2, 15` to decide whether to emit a
        second TAB -- traced 2026-08-17.  Reading the entry-time column there
        prints `0  LISTEN<TAB><TAB>[]` where the 55 prints one TAB.

        One vector, not a sweep: the full boundary sweep was 95% of a
        compile's wall-clock (see the module comment)."""
        mar2 = getattr(self.m, "_marshal", None)
        if mar2 is None or obj is None:
            return
        for i, (base, size, orig) in enumerate(mar2.vecs):
            if orig is not obj:
                continue
            try:
                for k in range(size):
                    tw, vw = mar2.pair(orig.nth(k + 1))
                    self.m.wr(base + 2 * k, tw)
                    self.m.wr(base + 2 * k + 1, vw)
                mar2.vec_gen[i] = _vec_reach(orig)
            except Exception:
                pass
            return

    def cicrlf(self, mach):
        """CICRLF: channel pair in (A,B); print a CRLF on it."""
        ch = self._channel_of(mach)
        self._apply_subr("CRLF", [ch] if ch is not None else [])
        self._resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpch(self, mach):
        """CPCH: channel pair in (A,B), character CODE in D; print it."""
        ch = self._channel_of(mach)
        c = T.Character(chr(mach.ac[AC_D] & 0x7F))
        self._apply_subr("PRINC", [c] + ([ch] if ch is not None else []))
        self._resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpcstr(self, mach):
        """CPCSTR: channel pair in (A,B), string pair in (C,D); PRINC it."""
        ch = self._channel_of(mach)
        st = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        self._apply_subr("PRINC", [st] + ([ch] if ch is not None else []))
        self._resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cassq(self, mach):
        """CASSQ: the compiled ASSIGNED? -- SUBRTY: (,ASSIGNED?!- '(1 2)
        '<OR ATOM FALSE> () ((ATOM ,AC-B)) T |CASSQ): the ATOM's value word
        in B, skip-return with the LVAL in (A,B) when assigned."""
        ret = mach._pop(AC_P) & W18
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        if isinstance(atom, T.Atom):
            # cell-first, like CILVAL: a SPECBOUND atom's live value is its
            # binding cell on TP, and compiled code fills it with a MOVEM
            # after the bind (era SPECBIND pushes TUNBOU first).  Reading
            # only the interp binding answered NO for SYMANA's PNOD --
            # bound, then initialized by a store the interp never saw --
            # and every RETURN in a REPEAT analyzed as NOT IN PROG/REPEAT.
            cells = getattr(mach, "_spec_cells", {}).get(_lkey(atom))
            if cells:
                b = cells[-1]
                tw = mach.rd(b + 2)
                if ((tw >> 18) & 0o17777) != 7 and tw:
                    mach.ac[AC_A] = _word(tw)
                    mach.ac[AC_B] = _word(mach.rd(b + 3))
                    mach.jump(ret + 1)
                    return
                mach.jump(ret)  # bound but TUNBOU: not assigned
                return
            if self.interp.assigned_dynamic(atom):
                tw, vw = self.mar.pair(self.interp.lval_dynamic(atom))
                mach.ac[AC_A] = _word(tw)
                mach.ac[AC_B] = _word(vw)
                mach.jump(ret + 1)
                return
        mach.jump(ret)

    def cgassq(self, mach):
        """CGASSQ: ATOM in B; skip-return with its GVAL in (A,B) when
        globally assigned, plain return when not."""
        ret = mach._pop(AC_P) & W18
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        v = self.interp.gvals.get((atom.name, atom.oblist)) if isinstance(atom, T.Atom) else None
        if v is None and isinstance(atom, T.Atom):
            v = self.interp.gvals.get((atom.name, None))
        if v is None:
            mach.jump(ret)
            return
        tw, vw = self.mar.pair(v)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def ciget(self, mach):
        """CIGET: item pair (A,B), indicator pair (C,D) -> <GET item ind>
        in (A,B); skip-return on found, FALSE without skip otherwise."""
        ret = mach._pop(AC_P) & W18
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ind = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        r = self._apply_subr("GET", [item, ind])
        if isinstance(r, T.False_):
            mach.ac[AC_A] = TFALSE << 18
            mach.ac[AC_B] = 0
            mach.jump(ret)
            return
        tw, vw = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def ciput(self, mach):
        """CIPUT: item pair (A,B), indicator pair (C,D), the VALUE pair on
        top of TP (popped) -> <PUT item ind value>; item stays in (A,B).

        The interp PUT alone is not enough: compiled readers in the SAME
        machine run read the item's RENDERED cells, not interp state, and
        list cells are rendered once and never refreshed (see
        `_refresh_registered`).  CUP's compiled PASS:1 did
        <PUT .MODEL 1 frame> and its
        compiled PASS:2 read <1 .MODEL> from the untouched cell -- a
        pristine () where the frame belonged.  Write the element through
        to the machine image, preserving the cell's next link."""
        vw = mach._pop(AC_TP)
        tw = mach._pop(AC_TP)
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ind = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        val = _unmarshal(mach, tw, vw)
        self._apply_subr("PUT", [item, ind, val])
        i = getattr(ind, "index", None) or getattr(ind, "value", None)
        if isinstance(i, int) and i >= 1 and isinstance(item, T._Seq):
            if getattr(item, "primtype", None) == "LIST" and hasattr(item, "_rest"):
                node = item
                try:
                    for _ in range(i - 1):
                        node = node._rest()
                except Exception:
                    node = None
                ca = self.mar.handles.get(id(node)) if node is not None else None
                if ca:
                    etw, evw = self.mar.pair(val)
                    w0 = mach.rd(ca)
                    if etw & W18:  # TDEFER indirection
                        blk = self.mar.alloc(2)
                        mach.wr(blk, etw)
                        mach.wr(blk + 1, evw)
                        mach.wr(ca, (18 << 18) | (w0 & W18))
                        mach.wr(ca + 1, blk)
                    else:
                        mach.wr(ca, (etw & ~W18 & W36) | (w0 & W18))
                        mach.wr(ca + 1, evw)
                    mach._cell_w0[ca] = mach.rd(ca)
                    mach._cell_w1[ca] = mach.rd(ca + 1)
            else:
                base = self.mar.handles.get(id(item))
                if base:  # vector pair region
                    etw, evw = self.mar.pair(val)
                    mach.wr(base + 2 * (i - 1), _word(etw))
                    mach.wr(base + 2 * (i - 1) + 1, _word(evw))
        mach.jump(mach._pop(AC_P) & W18)

    def cicons(self, mach):
        """CICONS/C1CONS: value pair in (C,D), REST-cell address in E -> a new
        LIST cell, answered in (A,B).

        stbuil.mcr003's ICONS is the authority: it reads the value's type from
        C and the value from D, and takes the rest pointer in E -- ``HRRI C,(E)
        / MOVEM C,(B) / MOVEM D,1(B)``, with INCONS entering at ``MOVEI E,0``
        to cons onto nothing.  (A,B) at entry is whatever the caller last
        computed, NOT the list."""
        item = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        e = mach.ac[0o05] & W18
        old = _unmarshal(mach, (11 << 18), e) if e else T.List([])
        if not (isinstance(old, T._Seq) and old.primtype == "LIST"):
            old = T.List([])
        new = self._apply_subr("CONS", [item, old])
        tw, vw = self.mar.pair(new)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def ciprn1(self, mach):
        """CIPRN1: channel pair (A,B), object pair (C,D); PRIN1 it."""
        ch = self._channel_of(mach)
        obj = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        self._apply_subr("PRIN1", [obj] + ([ch] if ch is not None else []))
        mach.jump(mach._pop(AC_P) & W18)

    def ciprnc(self, mach):
        """CIPRNC: channel pair (A,B), object pair (C,D); PRINC it."""
        ch = self._channel_of(mach)
        obj = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        self._apply_subr("PRINC", [obj] + ([ch] if ch is not None else []))
        self._resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpcatm(self, mach):
        """CPCATM: channel pair (A,B), ATOM value word in D; print its PNAME."""
        ch = self._channel_of(mach)
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_D] & W18)
        pn = T.String(atom.name if isinstance(atom, T.Atom) else "?")
        self._apply_subr("PRINC", [pn] + ([ch] if ch is not None else []))
        self._resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def ciset(self, mach):
        """CISET: value pair in (A,B), ATOM value word in C; <SET atom val>.

        A SPECBOUND atom's live value is its binding CELL on TP -- CILVAL
        reads the cell FIRST -- so the SET must land there too, exactly as
        the era's SETLOC stores through the binding.  Writing only the
        interp binding froze every compiled REPEAT whose loop variable
        advances by <SET X ...>: the next CILVAL re-read the stale cell
        and the loop never terminated (CUP's cleanup pass spun 2.2M
        iterations over the same five structures)."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_C] & W18)
        val = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        if not isinstance(atom, T.Atom):
            raise MDLError("CISET: C is not an ATOM handle (%o)" % (mach.ac[AC_C] & W18))
        self._apply_subr("SET", [atom, val])
        cells = getattr(mach, "_spec_cells", {}).get(_lkey(atom))
        if cells:
            tw, vw = mach.ac[AC_A] & W36, mach.ac[AC_B] & W36
            mach.wr(cells[-1] + 2, _word(tw))
            mach.wr(cells[-1] + 3, _word(vw))
        mach.jump(mach._pop(AC_P) & W18)

    def _tp_pairs(self, mach, n):
        """POP the top n (type,value) pairs off TP, first-pushed first.

        The builders consume their arguments: stbuil.mcr003's IILST is a
        POP TP,D / POP TP,C loop, so a caller that goes on doing TP-relative
        arithmetic after the call (MDLLIB's IF-NOT does) counts on the stack
        having shrunk by 2n words."""
        out = []
        for _ in range(n):
            vw = mach._pop(AC_TP)
            tw = mach._pop(AC_TP)
            out.append(_unmarshal(mach, tw, vw))
        out.reverse()
        return out

    def _builder(self, ctor):
        def fn(mach):
            n = mach.ac[AC_A] & W18
            elems = self._tp_pairs(mach, n)
            tw, vw = self.mar.pair(ctor(elems))
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            mach.jump(mach._pop(AC_P) & W18)

        return fn

    def chkab(self, mach):
        """CHKAB: JSP E,CHKAB from compiled loops -- revalidates AB after a
        possible GC.  No GC moves anything here; return through E."""
        mach.jump(mach.ac[0o05] & W18)

    def typseg(self, mach):
        """TYPSEG (eval.mcr111:1672): classify the structure in (A,B) for the
        compiled iteration protocol.  TYPSGR leaves C = the kind index (0
        LIST, 1 VECTOR, 2 UVECTOR, 3 STRING...), D = the walking pointer, E =
        the saved type word; the compiled loop then XCTs one instruction per
        step from the TESTR/TYPG/VALG/INCR1 template tables, indexed by C --
        which execute_rsubr materializes at their interpreter addresses."""
        tw, vw = mach.ac[AC_A], mach.ac[AC_B]
        code2 = (tw >> 18) & 0o17777
        obj = _unmarshal(mach, tw, vw)
        prim = getattr(obj, "primtype", None)
        if code2 in (0, 11, 12, 13, 14, 68) or prim == "LIST":
            # 0 = TLOSE: its SAT is the 2-word class, which TYPSGR maps to
            # the LIST walk -- and a zero D ends it at the first TESTR
            mach.ac[AC_C] = 0
        elif prim == "VECTOR" or code2 == 21:
            mach.ac[AC_C] = 1
        elif prim == "UVECTOR" or code2 == 19:
            mach.ac[AC_C] = 2
        elif code2 == TCHSTR or prim == "STRING":
            # kind 3: the STRING walk -- D is the byte pointer (a TCHSTR's
            # value word IS one) and the REMAINING COUNT lives in the
            # interpreter's DSTORE cell (era TYPSGR sets it; CHRDON tests
            # it, 1CHINC counts it down -- eval.mcr111:1810/1824)
            mach.ac[AC_C] = 3
            dst = self.syms.get("DSTORE")
            if dst:
                # the WHOLE type word, count in its right half -- because the
                # compiled generic loop (MAPF ,STRING over a structure of
                # unknown type, era_oracle MQ6) writes DSTORE straight back
                # over the pair's type word after each element (MOVE 0,DSTORE
                # / MOVEM 0,-1(C)) and re-enters TYPSEG on it next time round.
                # Storing the bare count made that type word 0, which TYPSGR
                # takes for a LIST, and the walk fell apart after one
                # character (measured 2026-09-09: STRING got a CHARACTER and
                # a LOSE).  CHRDON and 1CHINC only ever read and decrement
                # the right half.
                mach.wr(dst, tw & W36)
        else:
            raise MDLError("TYPSEG: unhandled segment kind %d" % code2)
        mach.ac[AC_D] = vw & W36
        mach.ac[0o05] = tw & W36  # E: saved type word
        mach.jump(mach._pop(AC_P) & W18)

    def listyp(self, mach):
        """LISTYP: element type of the list cell D points at -- the cell's
        type field, dereferencing a TDEFER indirection -- MOVSI-style in A."""
        d = mach.ac[AC_D] & W18
        w0 = mach.rd(d)
        code2 = (w0 >> 18) & 0o17777
        if code2 == 18:  # TDEFER: real pair elsewhere
            ptr = mach.rd(d + 1) & W18
            code2 = (mach.rd(ptr) >> 18) & 0o17777
        mach.ac[AC_A] = _word(code2 << 18)
        mach.jump(mach._pop(AC_P) & W18)

    def chrdon(self, mach):
        """CHRDON (eval.mcr111:1810): the STRING-walk TESTR -- skip-return
        while DSTORE (the remaining count) is nonzero."""
        ret = mach._pop(AC_P) & W18
        dst = self.syms.get("DSTORE")
        cnt = mach.rd(dst) & W18 if dst else 0
        mach.jump(ret + (1 if cnt else 0))

    def chgt1(self, mach):
        """1CHGT: MOVE B,D / ILDB B,B -- load the NEXT character (through a
        COPY of the byte pointer; D itself does not advance) as a 7-bit
        code in B."""
        bp = mach._bp_incr(mach.ac[AC_D])
        mach.ac[AC_B] = _word(mach._bp_load(bp) & 0x7F)
        mach.jump(mach._pop(AC_P) & W18)

    def chinc1(self, mach):
        """1CHINC: IBP D and count DSTORE down."""
        mach.ac[AC_D] = _word(mach._bp_incr(mach.ac[AC_D]))
        dst = self.syms.get("DSTORE")
        if dst:
            mach.wr(dst, (mach.rd(dst) - 1) & W36)
        mach.jump(mach._pop(AC_P) & W18)

    def utype(self, mach):
        """UTYPE (eval.mcr111:1833): HLRE A,D / SUBM D,A / GETYP A,(A) -- the
        uniform type lives in the GETYP field of the dope word one past the
        vector's elements, which the marshaller now writes."""
        d = mach.ac[AC_D]
        cnt = _sgn(_word(d) >> 18 << 18) >> 18  # sign-extended left half
        dope = ((d & W18) - cnt) & W18
        code2 = (mach.rd(dope) >> 18) & 0o17777
        mach.ac[AC_A] = _word(code2 << 18)
        mach.jump(mach._pop(AC_P) & W18)

    def citype(self, mach):
        """CITYPE: the compiled TYPE -- SUBRTY: (,TYPE!- 1 ATOM
        ((,AC-A DONT-CARE))): the TYPE WORD alone arrives in A (B is
        explicitly DONT-CARE), so answer from the code, not the value."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = None
        for k, v in self.interp.__dict__.get("_type_codes", {}).items():
            if v == code2:
                name = k
                break
        if name is None:
            from .subrs.spec_subrs import _TYPMAK_CODE

            for k, v in _TYPMAK_CODE.items():
                if v == code2:
                    name = k
                    break
        if name is None:
            raise MDLError("CITYPE: unknown type code %d" % code2)
        self._popj_return(mach, T.Atom(name))

    def seglst(self, mach):
        """SEGLST (eval.mcr111:1851): the direct-LIST terminator.  TYPSEG
        classifies the segment in (A,B); for a LIST (kind 0, JUMPN C not
        taken) the era does NOT copy -- SEGLS1 conses the caller's COUNT
        pairs off TP directly ONTO the segment, MOVEI E,(B): the trailing
        LIST segment is SHARED, ch7's own rule.  CODGEN counts on it:
        (0 !.STK) leaves .STK as the new model's literal tail, so the
        tails ADDR-SYM stores stay ==? (address-equal) to what STACK:L's
        walk reaches; a copied tail sent the walk off the end into CERR2.
        A non-LIST segment (SEGLS2) walks NXTELM copying elements, then
        conses onto ()."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        share = isinstance(obj, T._Seq) and obj.primtype == "LIST" and not isinstance(obj, T.String)
        if share:
            tail = obj
            extra = 0
        else:
            if isinstance(obj, T.String):
                items = [T.Character(c) for c in obj.value]
            else:
                items = list(getattr(obj, "items", []))
            for el in items:
                tw, vw = self.mar.pair(el)
                mach._push(AC_TP, _word(tw))
                mach._push(AC_TP, _word(vw))
            tail = T.List([])
            extra = len(items)
        cnt_addr = (mach.ac[AC_P] - 2) & W18
        total = _sgn(mach.rd(cnt_addr)) + extra
        elems = self._tp_pairs(mach, max(0, total))
        mach.wr(cnt_addr, _word(-1))
        out = tail
        for el in reversed(elems):
            out = self._apply_subr("CONS", [el, out])
        self._popj_return(mach, out)

    def cinser(self, mach):
        """CINSER: the compiled INSERT -- SUBRTY: (,INSERT!- 2 ATOM ()
        ((,AC-A ,AC-B) (OBLIST ,AC-C)) <> |CINSER): the name pair in (A,B),
        the OBLIST's value word alone in C (static type), the ATOM back."""
        nm = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        obl = _unmarshal(mach, (20 << 18), mach.ac[AC_C])
        self._popj_return(mach, self._apply_subr("INSERT", [nm, obl]))

    def ciuprs(self, mach):
        """CIUPRS: the compiled UNPARSE entry -- SUBRTY: (,UNPARSE!- 2 STRING
        () ((,AC-A ,AC-B) (FIX ,AC-C)) <> |CIUPRS): the object pair in (A,B),
        an optional radix FIX in C, the STRING pair back in (A,B)."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        args = [obj]
        radix = _sgn(mach.ac[AC_C])
        if radix:
            args.append(T.Fix(radix))
        self._popj_return(mach, self._apply_subr("UNPARSE", args))

    def cipnam(self, mach):
        """CIPNAM: the compiled PNAME entry -- SUBRTY declares it
        (,PNAME!- 1 STRING () ((ATOM ,AC-A)) <> |CIPNAM): the ATOM pair
        arrives in (A,B), the STRING pair returns in (A,B)."""
        # ((ATOM ,AC-A)): the VALUE WORD alone arrives in A -- the type is
        # static -- unlike the ((,AC-A ,AC-B)) pair convention elsewhere
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_A])
        if not isinstance(atom, T.Atom):
            raise MDLError("CIPNAM: not an ATOM")
        self._popj_return(mach, T.String(atom.name))

    def cspnam(self, mach):
        """CSPNAM (atomhk.mcr137:811) -- the guts of the SPNAME SUBR, which
        calls it as

            MOVE  B,1(AB)
            PUSHJ P,CSPNAM

        so the ATOM's VALUE WORD arrives in B (not A, as CIPNAM's
        ((ATOM ,AC-A)) convention has it), and the STRING pair comes back in
        (A,B).  The routine walks the atom block -- ADD B,[3,,3] steps over
        the value cell and the OBLIST link, PNMCNT counts the characters --
        and hands back a TCHSTR whose byte pointer aims INTO the pname
        words: SPNAME shares the atom's storage, which is why a PUT into the
        result is ATTEMPT-TO-MUNG-ATOMS-PNAME.  `_atom_pname` is how pymdl's
        own SPNAME records that, so this marks the string the same way
        rather than handing back an ordinary copy.

        Unimplemented, the address held a zero word and compiled code that
        reached it died as `PDP-10 opcode 000 not implemented (PC=707503)`.
        """
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B])
        if not isinstance(atom, T.Atom):
            raise MDLError("CSPNAM: B is not an ATOM")
        s = T.String(atom.name)
        s._atom_pname = True
        self._popj_return(mach, s)

    def iblock(self, mach, elements=False):
        """IBLOCK / IBLOK1 (stbuil.mcr003:1483): the interpreter's vector
        allocator, reached by RCALL from compiled structure-builders.  IBLOK1
        takes an ELEMENT count in A (ASH A,1 then falls into IBLOCK); IBLOCK
        takes words.  The block gets two dope words below; the return is
        B = AOBJN -(words),,addr and A = the MOVSI type word (TVEC from this
        entry -- the uniform allocator enters elsewhere).  Fresh contents are
        zeros."""
        n = mach.ac[AC_A] & W18
        if elements:
            n *= 2
        base = mach._marshal.alloc(max(1, n + 2)) + 2  # two dope words below
        for k in range(n):
            mach.wr(base + k, 0)
        mach.ac[AC_A] = 21 << 18  # TVEC
        mach.ac[AC_B] = _word((-n) << 18) | base
        mach.jump(mach._pop(AC_P) & W18)

    def iunwin(self, mach):
        """IUNWIN -- open an UNWIND: "run this cleanup if we leave abnormally".

        The compiler's protocol, read off its own output for
        `<UNWIND <+ .C 1> <PRINC "">>`:

            MOVEI C,22(M)      the cleanup's address ...
            SUBI  C,0(M)       ... RELATIVIZED to M, as GOTUND does
            PUSHJ P,IUNWIN
            ... the body ...
            PUSHJ P,POPUNW     normal completion: forget the cleanup
            JRST  30(M)        and jump PAST it
            ... the cleanup ...
            JRST  UNWIN2       cleanup done: resume the exit

        The era keeps this as a $TUNWIN word chained through SP and walks it
        in CHUNW/GOTUND (eval.mcr349:3232).  This bridge does not model that
        chain -- but it does not have to, because a non-local exit out of
        emulated code IS a Python exception here, so the frame can live on a
        stack beside the machine and the exit can be routed through the
        cleanup by the run loop.  What must match the era is the ORDER and the
        guarantee: innermost first, and the exit continues afterwards."""
        rel = _sgn(mach.ac[AC_C])
        m_base = mach.ac[AC_M] & W18
        # TEN WORDS GO ON TP, and the count is not decorative: POPUNW does
        # NOT pop them (eval.mid.125:3503 only unchains SP), so the compiled
        # epilogue's own `SUB TP,34(M) / SUB TP,35(M)` is what removes them.
        # Push nothing and that subtraction takes ten words of somebody
        # else's stack -- which is how the first version of this ran the
        # cleanup on the NORMAL path and then failed unmarshalling the frame
        # boundary it had landed on.
        #
        #   PUSH TP,$TTB / [0] / [0] / [0]      destination frame + args
        #   PUSH TP,$TUNWIN                     the chain word
        #   PUSH TP,TB / $TTP / [0]
        #   PUSH TP,C                           TPDL,,cleanup offset
        #   PUSH TP,P
        #
        # The VALUES are ours: the era's are read only by its own SP walk,
        # which this bridge replaces with the Python exception path.  The
        # SHAPE is what the compiled code depends on.
        for w in (0, 0, 0, 0, 0, mach.ac[AC_TB], 0, 0, _word(rel), mach.ac[AC_P]):
            mach._push(AC_TP, w)
        mach._unwinds.append(
            {
                "pc": (m_base + rel) & W18,
                # AFTER the pushes: the cleanup runs with its own frame in
                # place, which is where the era's UNWIN2 reads -7/-10/-11(TP)
                "tp": mach.ac[AC_TP],
                "p": mach.ac[AC_P],
                "frm": mach.ac[AC_FRM],
                "tb": mach.ac[AC_TB],
            }
        )
        mach.jump(mach._pop(AC_P) & W18)

    def popunw(self, mach):
        """POPUNW -- the body finished normally, so the cleanup does NOT run.

        Pops only what this machine opened: a stray POPUNW with nothing open
        is a bridge bug, not something to paper over."""
        if not mach._unwinds:
            raise MDLError("PDP-10 bridge: POPUNW with no UNWIND open")
        mach._unwinds.pop()  # TP is left alone: the epilogue's SUB TP does it
        mach.jump(mach._pop(AC_P) & W18)

    def unwin2(self, mach):
        """UNWIN2 -- the cleanup has run; carry on leaving.

        Re-raises the exception the exit was made of, which the run loop
        catches again: if another UNWIND is open it runs that cleanup too,
        which is the era's "ANY MORE TO UNWIND?" loop at the end of UNWIN2."""
        exc = mach._pending_unwind
        mach._pending_unwind = None
        if exc is None:
            raise MDLError("PDP-10 bridge: UNWIN2 with no exit in progress")
        raise exc

    def maktu2(self, mach):
        """MAKTU2 (eval.mcr111:2280) -- "ARRIVE HERE TO COMPLETE A COMPILER
        GENERATED TUPLE".  The compiled code has already pushed the elements on
        TP as (type,value) pairs and left the element count one word below the
        P top:

            MAKTU2: MOVE D,-1(P) / ASH D,1 / PUSHJ P,MAKTUP
                    PUSH TP,A / PUSH TP,B / POPJ P,
            MAKTUP: HRLI D,TINFO / PUSH TP,D            ; the fence post
                    HRROI B,(TP) / SUBI B,(D) / TLC B,-1(D)   ; AOBJN the pairs
                    PUSHJ P,TBTOTP / PUSH TP,D          ; TB-relative distance
                    HLRZ A,OTBSAV(TB) / HRLI A,TARGS

        The elements STAY where they are -- the TUPLE aliases them in place --
        and four words go on top: the fence post, the TB-relative distance, and
        the TUPLE's own pair.  That count is what the caller's later SUB TP is
        compiled for, so all four are pushed here too."""
        p = mach.ac[AC_P] & W18
        self._make_tuple(mach, _sgn(mach.rd((p - 1) & W18)), push_pair=True)

    def maktup(self, mach):
        """MAKTUP -- the entry MAKTU2 itself calls, once the element count is
        in D as 2n (`MOVE D,-1(P) / ASH D,1 / PUSHJ P,MAKTUP`).

        The compiler emits a direct call here when it already knows the count,
        which is what `<ITUPLE 2 0>` in an "AUX" initialiser compiles to.  It
        was not serviced, so the PUSHJ landed on an address holding zero and
        the emulator reported `opcode 000 not implemented` -- which reads like
        a missing INSTRUCTION and is really a missing interpreter ENTRY POINT.

        The difference from MAKTU2 is only where the count comes from and who
        pushes the result: MAKTUP leaves the TUPLE's pair in A/B and its
        CALLER does `PUSH TP,A / PUSH TP,B`."""
        self._make_tuple(mach, _sgn(mach.ac[AC_D]) // 2, push_pair=False)

    def _make_tuple(self, mach, n, push_pair):
        """The body both share.  The elements STAY where they are -- the TUPLE
        aliases them in place -- and the fence post and TB-relative distance go
        on top of them; *push_pair* adds the TUPLE's own pair, which is
        MAKTU2's two extra instructions."""
        tp = mach.ac[AC_TP] & W18
        # THE ERA'S PAIR, not a copy: HRROI B,(TP) / SUBI B,(D) / TLC B,-1(D)
        # makes B an AOBJN pointer -(2n),,first-pair-word OVER THE PUSHED
        # PAIRS, and A is TARGS -- the TUPLE aliases the stack in place.  An
        # earlier version unmarshalled the elements into a VECTOR-typed TUPLE
        # and marshalled THAT into the heap, so the pair pointed nowhere near
        # the stack: a function returning its own "TUPLE" parameter handed
        # back a live copy where MDL 55 hands back a dead block (<DEFINE GHTA
        # ("TUPLE" T) .T>, ILLEGAL-ARGUMENT-BLOCK there, measured
        # 2026-09-09).  _unmarshal's TARGS branch reads the alias; the return
        # boundary marks one that outlived its frame.
        first = (tp - 2 * n + 1) & W18
        mach._push(AC_TP, _word((52 << 18) | (2 * n)))  # TINFO,,length
        mach._push(AC_TP, 0)  # TBTOTP's distance
        tw = _word(34 << 18)  # TARGS
        vw = _word(((-(2 * n)) << 18) | first) if n else _word(0)
        mach.ac[AC_A], mach.ac[AC_B] = tw, vw
        if push_pair:
            mach._push(AC_TP, _word(tw))
            mach._push(AC_TP, _word(vw))
        mach.jump(mach._pop(AC_P) & W18)

    def _stack_subr(self, subr_name):
        """A SUBR entry declared with COMPIL;SUBRTY's STACK convention: the
        arguments arrive as (type,value) pairs on TP with the count in A, and
        the result comes back in A/B.  SUBRTY names the whole family and says
        which SUBR each one is --

            (,*!- ... STACK <> |CTIMES)   (,+!- ... STACK <> |CPLUS)
            (,/!- ... STACK <> |CDIVID)   (,-!- ... STACK <> |CMINUS)
            (,MAX!- ... STACK <> |CMAX)   (,MIN!- ... STACK <> |CMIN)
            (,STRING!- ... STACK <> |CISTNG)  (,SUBSTRUC!- ... STACK <> |CSBSTR)

        -- so they are all this one bridge over pymdl's own SUBRs, which are
        the interpreter these entries call into."""

        def fn(mach):
            n = mach.ac[AC_A] & W18
            self._popj_return(mach, self._apply_subr(subr_name, self._tp_pairs(mach, n)))

        return fn

    def _stack_pred(self, subr_name):
        """The same convention with SUBRTY's predicate flag set -- its sixth
        field T, as on (,MEMQ!- ... T |CIMEMQ) and (,TYPE?!- ANY '<OR ATOM
        FALSE> () STACK T |CTYPEQ).  A predicate SKIP-returns when it is true
        (and leaves the value in A/B); a false answer returns without skipping,
        which is how the caller's JUMPcc reads it."""

        def fn(mach):
            n = mach.ac[AC_A] & W18
            args = self._tp_pairs(mach, n)
            ret = mach._pop(AC_P) & W18
            r = self._apply_subr(subr_name, args)
            if isinstance(r, T.False_):
                mach.jump(ret)
                return
            tw, vw = self.mar.pair(r)
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            mach.jump(ret + 1)

        return fn

    def _skip_return(self, mach, r):
        """The SUBRTY predicate protocol outside the STACK convention: a
        true answer SKIP-returns with the value in (A,B); a FALSE answer
        returns straight to the PUSHJ's return address -- WITH #FALSE ()
        loaded into (A,B).  primit.mcr310's NOM/NO does exactly that
        (MOVSI A,TFALSE / MOVEI B,0 / POPJ), and compiled callers rely on
        it: VARS' <SET ACC <AND ... <N=? .NOA '(STACK)>>> MOVEMs the
        answer pair into ACC's slot, so leaving the ARGUMENT pair in
        (A,B) stored (STACK) -- truthy -- where era stores FALSE.  ACC
        came out TRUE, DOREG's COOL arm was rejected, ADDR-SYM took the
        last-ELSE's IOFF=2, and every compiled required-arg read landed
        two words high."""
        ret = mach._pop(AC_P) & W18
        if isinstance(r, T.False_):
            mach.ac[AC_A] = _word(TFALSE << 18)
            mach.ac[AC_B] = 0
            mach.jump(ret)
            return
        tw, vw = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def _pair_subr(self, subr_name, nargs=1, pred=False):
        """SUBRTY's AC-pair convention: the first argument's (type,value)
        pair in (A,B), a second one in (C,D); the result in (A,B).  T-flag
        entries (pred) use the skip-return predicate protocol."""

        def fn(mach):
            args = [_unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])]
            if nargs == 2:
                args.append(_unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D]))
            r = self._apply_subr(subr_name, args)
            if pred:
                self._skip_return(mach, r)
            else:
                self._popj_return(mach, r)

        return fn

    def ciputp(self, mach):
        """CIPUTP: <PUTPROP item indicator value> as strgen's IPUT-GEN lays it
        out -- (A,B) the item, (C,D) the indicator, the value's pair on TP
        (STACK:ARGUMENT); the result in (A,B)."""
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ind = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        val = self._tp_pairs(mach, 1)[0]
        self._popj_return(mach, self._apply_subr("PUTPROP", [item, ind, val]))

    def _typc_name(self, code2):
        """Type NAME for a session or census code -- CITYPE's lookup,
        shared by the typeword-alone entries below."""
        for k, v in self.interp.__dict__.get("_type_codes", {}).items():
            if v == code2:
                return k
        from .subrs.spec_subrs import _TYPMAK_CODE

        for k, v in _TYPMAK_CODE.items():
            if v == code2:
                return k
        return None

    def cistru(self, mach):
        """CISTRU: (,STRUCTURED?!- 1 '<OR FALSE ATOM> ()
        ((,AC-A DONT-CARE)) T |CISTRU): the TYPE WORD alone arrives in A --
        structured-ness is a property of the type, answered through
        TYPEPRIM of its name."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = self._typc_name(code2)
        if name is None:
            raise MDLError("CISTRU: unknown type code %d" % code2)
        prim = self._apply_subr("TYPEPRIM", [T.Atom(name)])
        ok = getattr(prim, "name", None) in (
            "LIST",
            "VECTOR",
            "UVECTOR",
            "STRING",
            "BYTES",
            "TUPLE",
            "TEMPLATE",
        )
        self._skip_return(mach, T.Atom("T") if ok else T.False_())

    def cptype(self, mach):
        """CPTYPE: (,PRIMTYPE!- 1 ATOM () ((,AC-A DONT-CARE)) <> |CPTYPE):
        the TYPE WORD alone in A; PRIMTYPE of an object is TYPEPRIM of its
        type's name."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = self._typc_name(code2)
        if name is None:
            raise MDLError("CPTYPE: unknown type code %d" % code2)
        self._popj_return(mach, self._apply_subr("TYPEPRIM", [T.Atom(name)]))

    def ctypep(self, mach):
        """CTYPEP: (,TYPEPRIM!- 1 ATOM () ((ATOM ,AC-B)) <> |CTYPEP): the
        ATOM's value word alone in B."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        self._popj_return(mach, self._apply_subr("TYPEPRIM", [atom]))

    def cvtype(self, mach):
        """CVTYPE: (,VALID-TYPE? 1 '<OR FALSE TYPE-C> () ((ATOM ,AC-B)) T
        |CVTYPE): the ATOM's value word alone in B; skip-return."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        self._skip_return(mach, self._apply_subr("VALID-TYPE?", [atom]))

    def ctypec(self, mach):
        """CTYPEC: (,TYPE-C '(1 2) TYPE-C (ANY) ((ATOM ,AC-B)(ATOM ,AC-C))
        <> |CTYPEC): atom value words alone in B and (optionally) C.  A
        1-arg call leaves C outside the marshalled handles; treat that as
        the argument being absent."""
        args = [_unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)]
        c = mach.ac[AC_C] & W18
        if c:
            try:
                a2 = _unmarshal(mach, (TATOM << 18), c)
                if isinstance(a2, T.Atom):
                    args.append(a2)
            except Exception:
                pass
        self._popj_return(mach, self._apply_subr("TYPE-C", args))

    def ciback(self, mach):
        """CIBACK: (,BACK!- '(1 2) ,PFIRST-ARG (1) ((,AC-A ,AC-B)
        (FIX ,AC-C)) <> |CIBACK): the structure pair in (A,B), the FIX
        value word alone in C (the compiled call loads the 1 default)."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        self._popj_return(mach, self._apply_subr("BACK", [obj, T.Fix(_sgn(mach.ac[AC_C]))]))

    def cp1atm(self, mach):
        """CP1ATM: IPRINTERS[5] in cprint.mud -- the PRIN1-of-an-ATOM
        printer.  Channel pair in (A,B), the ATOM's value word in D, like
        its neighbours CPCATM/CPCSTR; returns the object printed."""
        ch = self._channel_of(mach)
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_D] & W18)
        self._apply_subr("PRIN1", [atom] + ([ch] if ch is not None else []))
        mach.jump(mach._pop(AC_P) & W18)

    def csetg(self, mach):
        """CSETG (eval.mcr111:2910): the value pair in (A,B), the ATOM's
        value word in C; stores through the atom's global cell and returns
        with (A,B) untouched.  The bridge SETGs at the interpreter level
        AND refreshes the atom's marshalled GLOTOP cell, so the post-run
        reflection (which reads a cell differing from a fresh pair of the
        current gval as a compiled write) doesn't see the stale cell and
        undo this store."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_C] & W18)
        val = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        if isinstance(atom, T.Atom):
            self._apply_subr("SETG", [atom, val])
            if self.mar.glotop_base is not None:
                key = (atom.name, getattr(atom, "oblist", None))
                off = self.mar.glotop.get(key)
                if off is None:
                    off = next(
                        (o for (nm, _ob), o in self.mar.glotop.items() if nm == atom.name), None
                    )
                if off is not None:
                    mach.wr(self.mar.glotop_base + off, _word(mach.ac[AC_A]))
                    mach.wr(self.mar.glotop_base + off + 1, _word(mach.ac[AC_B]))
        mach.jump(mach._pop(AC_P) & W18)

    def bframe(self, mach):
        """BFRAME (uuoh.mcr147:317), "ENTRY TO BUILD A FRAME (USED BY SOME
        COMPILED PROG/REPEAT)".  A arrives holding the EXIT tag, already
        M-relative (BUILD:FRAME emits MOVEI A,tag / SUB A,M / PUSHJ
        P,BFRAME).  The current frame gets the state save -- PCSAV = A
        flagged 400000+M, TPSAV = TP, SPSAV = SP -- then FRAMLN words go on
        TP and the funny frame is built above them: FSAV = TCBLK,,R,
        OTBSAV = the old TB (time in its left half), ABSAV = AB.  The
        PUSHJ's return address pops to A, the remaining P is saved in the
        OLD frame's PSAV, and TB advances to one above the new frame
        (HRRI TB,(TP) / AOBJN TB,.+1 also counts the left half up)."""
        old_tb = mach.ac[AC_TB] & W18
        a = mach.ac[AC_A]
        if not mach.rd(_SAVM):  # SKIPN SAVM / HRLI A,400000+M
            a = _word(((0o400000 | AC_M) << 18) | (a & W18))
        mach.wr(old_tb + PCSAV, a)
        mach.wr(old_tb + TPSAV, mach.ac[AC_TP])
        mach.wr(old_tb + SPSAV, 0)  # no live SP stack here
        old_tb_word = mach.ac[AC_TB]
        mach.ac[AC_TP] = _word(mach.ac[AC_TP] + ((FRAMLN << 18) | FRAMLN))
        new_tb = ((mach.ac[AC_TP] & W18) + 1) & W18
        mach.wr(new_tb + FSAV, _word((TCBLK_UNMEASURED << 18) | (mach.ac[AC_R] & W18)))
        mach.wr(new_tb + OTBSAV, old_tb_word)
        mach.wr(new_tb + ABSAV, mach.ac[AC_AB])
        for _o in (SPSAV, PSAV, TPSAV, PCSAV):  # era leaves stale words;
            mach.wr(new_tb + _o, 0)  # zeros are deterministic
        ret = mach._pop(AC_P) & W18  # POP P,A
        mach.wr(old_tb + PSAV, mach.ac[AC_P])
        mach.ac[AC_TB] = _word(((old_tb_word & ~W18) + (1 << 18)) | new_tb)
        if not hasattr(mach, "_bind_marks"):
            mach._bind_marks = []
        mach._bind_marks.append((new_tb, len(mach._bindings)))
        mach.jump(ret)

    def makact(self, mach):
        """MAKACT (eval.mcr111:1371): MOVEI B,(TB) / MOVSI A,TACT / MOVE
        PVP,PVSTOR+1 / HRRI A,PVLNT*2+1(PVP) / HLL B,OTBSAV(B) -- an
        ACTIVATION pair for the current frame: A = TACT,,process-vector,
        B = time,,TB.  One process runs here, so the process half stays 0;
        a consumer that tries to unmarshal the TACT pair will fail loudly
        at that point, naming the real work."""
        tb = mach.ac[AC_TB] & W18
        mach.ac[AC_A] = _word(43 << 18)  # TACT (census code 43)
        mach.ac[AC_B] = _word((mach.rd(tb + OTBSAV) & ~W18) | tb)
        mach.jump(mach._pop(AC_P) & W18)

    def makenv(self, mach):
        """MAKENV (eval.mcr111:1378): MOVSI A,TENV / HRRZ B,OTBSAV(TB) /
        JRST MAKAC1 -- an ENVIRONMENT pair for the CALLER's frame: A =
        TENV(42),,process (0 here, as MAKACT), B = time,,previous-TB from
        the caller frame's own OTBSAV.  Witnessed by MUDDLE;DOCTOR NBIN
        (ELIZA) in the corpus sweep."""
        tb = mach.ac[AC_TB] & W18
        prev = mach.rd(tb + OTBSAV) & W18
        mach.ac[AC_A] = _word(42 << 18)  # TENV (census code 42)
        mach.ac[AC_B] = _word((mach.rd(prev + OTBSAV) & ~W18) | prev)
        mach.jump(mach._pop(AC_P) & W18)

    def cchuty(self, mach):
        """CCHUTY (main.mcr342:1917): the CHUTYPE SUBR's internal -- at
        entry A = the UVECTOR's value word, B = the TYPE ATOM's value word
        (the SUBR's own call site: MOVE A,1(AB) / MOVE B,3(AB) / PUSHJ).
        The python CHUTYPE does the SAT checks and retypes in place; the
        identity-unmarshalled uvector shares storage, so the effect lands.
        Witnessed by LIBRM1;CALTOP FBIN in the corpus sweep."""
        from .subrs.type_ops import s_chutype

        uv = _unmarshal(mach, (19 << 18), _word(mach.ac[AC_A]))  # TUVEC pair
        atom = _unmarshal(mach, (39 << 18), mach.ac[AC_B] & W18)
        s_chutype(self.interp, [uv, atom])
        mach.jump(mach._pop(AC_P) & W18)

    def cirmv(self, mach):
        """CIRMV (atomhk.mcr137:533): compiled REMOVE -- (A,B) the
        string-or-atom pair, C the OBLIST value word (IRMV pushes $TOBLS,C
        unconditionally; the atom path ignores it).  Witnessed by
        MUDDLE;DOCTOR NBIN, one stop past MAKENV."""
        from .subrs.oblist import s_remove

        arg = _unmarshal(mach, _word(mach.ac[AC_A]), _word(mach.ac[AC_B]))
        args = [arg]
        if not isinstance(arg, T.Atom):
            args.append(_unmarshal(mach, (20 << 18), _word(mach.ac[AC_C])))
        self._popj_return(mach, s_remove(self.interp, args))

    def atosq(self, mach):
        """ATOSQ (mudsqu.mcr025:70) -- "GIVEN LOCN OF SUBR RET SQUO NAME ARG
        AND VAL IN E", the reverse of SQUOTA.  It walks the squoze table
        comparing E against each entry's value half; on a hit it returns that
        entry's SQUOZE name in E and SKIP-returns (ATOSQ1's AOS -2(P)), and a
        miss returns without skipping."""
        from .subrs.nlibdb import _squoze_table

        want = mach.ac[0o05] & W18  # E is AC 5
        hit = next(
            (sq for sq, ad in _squoze_table(self.interp).items() if (ad & W18) == want), None
        )
        if hit is None:
            # ATOSQ is really asking "which symbol is the SUBR at this
            # location", and a pymdl SUBR is not AT a release symbol -- it is a
            # marshalled block carrying its own name (see _Marshal.pair).
            # Answer from the name, but only when that name is a symbol SQUOTA
            # can resolve: ATOSQ saying "found" and SQUOTA then saying "not
            # found" is worse than a clean miss, and CODING calls both.
            obj = getattr(mach, "_objects", {}).get(want)
            nm = getattr(obj, "name", None) if isinstance(obj, (T.Subr, T.Fsubr)) else None
            if nm:
                # .subrs.squoze, not .subrs.system: SQUOZE moved modules and
                # this reference was left behind, so ATOSQ raised ImportError
                # instead of answering.  It is on the ERA COMPILER's own path
                # -- CODING calls ATOSQ -- which is how five probes of
                # tools/era_refusals.py came back "the era produced no RSUBR"
                # when the era had produced nothing because pymdl crashed.
                from .subrs.squoze import s_squoze, subr_label

                # ask under the era's ASSEMBLY LABEL, which is what the
                # release symbol table is keyed by: #SUBR RETURN is MRETUR
                # there and #SUBR ASCII is GASCII, so asking by the MDL name
                # missed on all 108 SUBRs whose label differs -- a clean miss
                # that comcod's unguarded <CHTYPE <ATOSQ ,.ITM> MUDREF> turns
                # into STORAGE-TYPES-DIFFER.
                for cand in (subr_label(nm), nm):
                    w = s_squoze(self.interp, [T.String(cand), T.Fix(0), T.Atom("T")])
                    v = getattr(w, "value", None)
                    if v is not None and v in _squoze_table(self.interp):
                        hit = v
                        break
        # CLOSED (it was a known divergence, pass1's SUBR-NAME, and the note
        # is kept because the reasoning is what closed it).  A name of more
        # than SIX characters has no SQUOZE at all -- radix-40 packs six --
        # so <SQUOZE "HACK-NAME"> is #FALSE and there is nothing for this to
        # answer with.  That is correct, and in the era it never came up for
        # HACK-NAME, because SBRNAM was an RSUBR there and coding.mud:847
        # only takes the ATOSQ path for an interpreter SUBR:
        #
        #   <COND (<AND <GASSIGNED? .FCN> <TYPE? <SET TMP ,.FCN> FSUBR SUBR>>
        #          <ADD-TO-FIXUPS .FCN .COUNT .SWAP T>)     ; WIN? -> ATOSQ
        #
        # pymdl served HACK-NAME natively, as a SUBR, so the test passed, the
        # ATOSQ path was taken, and ADD-TO-B-FIXUPS' unguarded
        # <CHTYPE <ATOSQ ,.ITM> MUDREF> met a #FALSE: STORAGE-TYPES-DIFFER.
        # This note used to end by saying the cure was to stop pymdl's native
        # era routines answering <TYPE? x SUBR>, which was more than one
        # function warranted.  It did not need that.  HACK-NAME alone had to
        # stop being a SUBR, and the era's own SBRNAM assembly is vendored --
        # era_compiler now assembles it at the END of its load, where the
        # assemble succeeds (beside <USE "CODING"> it answers TYPE-MISMATCH,
        # silently, which is why this looked immovable for so long).  With
        # HACK-NAME an RSUBR the era's branch is taken and SUBR-NAME compiles.
        ret = mach._pop(AC_P) & W18
        if hit is None:
            mach.jump(ret)
            return
        mach.ac[0o05] = _word(hit)
        mach.jump(ret + 1)

    def ntpalo(self, mach):
        """NTPALO (eval.mcr111:2317): allocate AC0 zeroed slots on TP (the
        compiled frame's temporaries).  The era loop is a DO-while --
        PUSH TP,[0] / SOJG 0,.-1 -- so the first push is UNCONDITIONAL and
        a zero count still pushes ONE word.  Modeling it as a while pushed
        nothing for n=0 and shifted every later stack offset by one word
        (round 86's poisoned slot 6026: a TYPE word where compiled code
        expected its pair's VALUE word)."""
        n = mach.ac[0] & W18
        for _ in range(max(1, n)):
            mach._push(AC_TP, 0)
        mach.jump(mach._pop(AC_P) & W18)

    def rcall(self, mach):
        """RCALL, i.e. RMCALL (uuoh.mcr147:729) -- "ROUTINE TO DO AN RCALL FOR
        SUBRIFIED GOODIES", the trampoline compiled code uses to reach an
        interpreter routine indirectly through AC 0:

            RMCALL: MOVEM   M,SAVM          ; save M
                    SUBM    M,(P)           ; caller's return -> M-relative
                    MOVEI   M,0             ; the callee runs with no RSUBR base
                    PUSHJ   P,@0            ; a SECOND word on P
                    MOVE    M,SAVM
                    SETZM   SAVM
                    SUBM    M,(P)           ; and back to absolute
                    POPJ    P,

        That second word is load-bearing.  A routine reached this way sees its
        own return at (P), the caller's at (P)-1, and the caller's frame from
        (P)-2 down -- which is the depth SEGMNT's ``AOS (P)-2`` on the argument
        count is written for.  Dispatching the callee directly, without the
        PUSHJ, leaves every such offset one word short."""
        tgt = mach.ac[0] & W18
        svc = mach.services.get(tgt)
        if svc is None:
            nm = self.rev.get(tgt, "%o" % tgt)
            raise MDLError("RCALL to unbridged routine %s" % nm)
        mach.wr(_SAVM, mach.ac[AC_M])  # MOVEM M,SAVM
        p = mach.ac[AC_P] & W18
        mach.wr(p, _word(mach.ac[AC_M] - _sgn(mach.rd(p))))  # SUBM M,(P)
        mach.ac[AC_M] = 0  # MOVEI M,0
        mach._push(AC_P, _RMCALL_TAIL)  # PUSHJ P,@0
        svc(mach)

    def rmcall_tail(self, mach):
        """RMCALL's second half: restore M and undo the M-relative conversion.
        The callee POPJs here off the word RCALL pushed."""
        mach.ac[AC_M] = mach.rd(_SAVM)  # MOVE M,SAVM
        mach.wr(_SAVM, 0)  # SETZM SAVM
        p = mach.ac[AC_P] & W18
        mach.wr(p, _word(mach.ac[AC_M] - _sgn(mach.rd(p))))  # SUBM M,(P)
        mach.jump(mach._pop(AC_P) & W18)  # POPJ P,

    def cinth(self, mach):
        """CINTH (primit.mcr310:1981): structure pair in (A,B) -- CPTYEE
        reads the TYPE from A and dispatches NTHTBL on it -- and the index
        in C (HRRES C / SOJL C).  The old bridge read (D,C)+B, a layout no
        era call site uses; round 86's session-coded stacks exposed it.

        VECTOR-primtype structures answer from the MACHINE IMAGE: era NTH
        reads memory, and compiled PUTs into a node's slots land there
        first -- the Python view refreshes only at the outermost exit.
        Reading Python here handed PROG-REP-GEN a stale #FALSE for the
        REPEAT node's TMPLS slot and <3 <TMPLS .PNOD>> died out of range."""
        tw, vw = mach.ac[AC_A], mach.ac[AC_B]
        n = _sgn(mach.ac[AC_C])
        cnt = (0o1000000 - ((vw >> 18) & W18)) & W18 if (vw >> 18) else 0
        st = _unmarshal(mach, tw, vw)
        if getattr(st, "primtype", None) == "VECTOR" and n >= 1 and cnt and 2 * n <= cnt:
            a2 = (vw & W18) + 2 * (n - 1)
            mach.ac[AC_A] = _word(mach.rd(a2))
            mach.ac[AC_B] = _word(mach.rd(a2 + 1))
            mach.jump(mach._pop(AC_P) & W18)
            return
        r = self._apply_subr("NTH", [st, T.Fix(n)])
        tw2, vw2 = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw2)
        mach.ac[AC_B] = _word(vw2)
        mach.jump(mach._pop(AC_P) & W18)

    def cirest(self, mach):
        """CIREST (primit.mcr310): same CPTYEE layout as CINTH -- structure
        pair (A,B), count in C."""
        st = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        n = _sgn(mach.ac[AC_C])
        r = self._apply_subr("REST", [st, T.Fix(n)])
        tw, vw = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def citerp(self, mach):
        """CITERP: channel pair in (A,B); TERPRI on it."""
        ch = self._channel_of(mach)
        self._apply_subr("TERPRI", [ch] if ch is not None else [])
        mach.jump(mach._pop(AC_P) & W18)

    def cimemb(self, mach):
        """CIMEMB: like CIMEMQ but structural =? (MEMBER).  The found path
        must ANSWER THE VALUE -- MEMBER's rest-tail from the match -- in
        (A,B) before the skip-return: cup's ALLOCATE:SLOTS does
        <2 <MEMQ .ATM ,TMPLST>> and NTHs whatever the service left there
        (leaving the item pair sent FRM1!-TMP into the NTH)."""
        ret = mach._pop(AC_P) & W18
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        struct = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        r = self._apply_subr("MEMBER", [item, struct])
        if isinstance(r, T.False_):
            # era CIMEMB's not-found JUMPEs to NOM: #FALSE () in (A,B)
            mach.ac[AC_A] = _word(TFALSE << 18)
            mach.ac[AC_B] = 0
            mach.jump(ret)
            return
        tw, vw = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def specbn(self, mach):
        """SPECBIND (eval.mcr111:1872): "SPECBIND IS PROVIDED WITH A
        CONTIGUOUS SET OF TRIPLETS ON TP" -- each ID triplet six words,

            [BNDA=[TATOM,,-1]][atom][value type][value][zero][zero]

        (BNDA1 = TATOM,,-2 for the UNSPECIAL-check variant; the trailing
        zero pair is scratch SPECBIND itself clobbers with the decl/restore
        cells).  Interleaved with them may be NONID blocks of FOUR words,

            [BNDV=[TVEC,,-1]][vector ptr][type][value]

        whose semantics are an EXCHANGE: the block's (type,value) swaps with
        the vector's first two words (compiled "AUX" stack-vector bindings).
        The scan runs top-down trying each kind exactly as BINDLP does; a
        one-kind parser misaligns on a mix and reads the scratch zeros as a
        value pair.  ID headers are restamped TBIND, as the era does, so a
        rescan stops; SSPECS (or the run's end) unwinds the bindings."""
        ret = mach._pop(AC_P) & W18
        sp = mach.ac[AC_TP] & W18
        BNDV = (21 << 18) | 0o777777
        blocks = []  # (kind, base)
        while True:
            w4 = mach.rd(sp - 3)
            if (w4 & W36) == BNDV:  # NONID: 4-word vector bind
                blocks.append(("vec", sp - 3))
                sp -= 4
                continue
            w0 = mach.rd(sp - 5)
            if (w0 >> 18) & 0o17777 == TATOM and (w0 & W18) in (0o777777, 0o777776):
                blocks.append(("id", sp - 5))
                sp -= 6
                continue
            break
        for kind, b in reversed(blocks):  # bind in push order
            if kind == "vec":
                vp = mach.rd(b + 1) & W18
                t0, v0 = mach.rd(vp), mach.rd(vp + 1)
                mach.wr(vp, mach.rd(b + 2))
                mach.wr(vp + 1, mach.rd(b + 3))
                mach.wr(b + 2, t0)
                mach.wr(b + 3, v0)
                continue
            aaddr = mach.rd(b + 1) & W18
            atom = _unmarshal(mach, (TATOM << 18), aaddr)
            val = _unmarshal(mach, mach.rd(b + 2), mach.rd(b + 3))
            if isinstance(atom, T.Atom):
                self.interp.bind(atom, val)
                # era SPECBIND is SHALLOW binding: the atom's VALUE CELL
                # (block words 0/1) takes the new pair, restored on unbind.
                # Compiled free-variable reads and ASSIGNED? tests go
                # through the cell INLINE -- PROGCHK's <ASSIGNED? PNOD>
                # answered false with the binding up because the cell
                # still held zeros.
                old0, old1w = mach.rd(aaddr), mach.rd(aaddr + 1)
                mach.wr(aaddr, mach.rd(b + 2))
                mach.wr(aaddr + 1, mach.rd(b + 3))
                mach._bindings.append((b, atom, aaddr, old0, old1w))
                mach.__dict__.setdefault("_spec_cells", {}).setdefault(_lkey(atom), []).append(b)
            mach.wr(b, 8 << 18)  # TBIND: block consumed
        mach.jump(ret)

    def ibind(self, mach):
        """IBIND (eval.mcr111:2001): "ENTRY FROM COMPILER TO SET UP A
        BINDING" -- one binding, its triplet built IN THE FRAME'S spec
        slots.  At entry A/B = the value pair, C = the atom's value word,
        D = the decl's value word, E = the slot area's first word (the
        era's SUBI/HRLI/ADD dance nets E+5 -- the triplet's LAST word --
        and the MOVEMs land at E..E+5).  Era then falls into SPECB1;
        here the bind and the TBIND restamp mirror specbn's one-block
        path, so SSPECS and the exit unwind treat both alike.  Era also
        reloads SP from SPSTOR+1 and leaves it there; our compiled
        callers re-derive FRM themselves, so SP is left alone.  This was
        the 745350 hole every COND/loop/recursion sample compile fell
        into: CODGEN's own SPECIALs (tags, activation cells) bind
        through STORE:BIND's PUSHJ |IBIND."""
        ret = mach._pop(AC_P) & W18
        e = mach.ac[AC_E] & W18
        mach.wr(e, (TATOM << 18) | 0o777777)  # BNDA
        mach.wr(e + 1, mach.ac[AC_C])
        mach.wr(e + 2, mach.ac[AC_A])
        mach.wr(e + 3, mach.ac[AC_B])
        mach.wr(e + 4, 11 << 18)  # TLIST decl header
        mach.wr(e + 5, mach.ac[AC_D])
        aaddr = mach.ac[AC_C] & W18
        atom = _unmarshal(mach, (TATOM << 18), aaddr)
        val = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        if isinstance(atom, T.Atom):
            self.interp.bind(atom, val)
            old0, old1w = mach.rd(aaddr), mach.rd(aaddr + 1)
            mach.wr(aaddr, mach.ac[AC_A] & W36)
            mach.wr(aaddr + 1, mach.ac[AC_B] & W36)
            mach._bindings.append((e, atom, aaddr, old0, old1w))
            mach.__dict__.setdefault("_spec_cells", {}).setdefault(_lkey(atom), []).append(e)
        mach.wr(e, 8 << 18)  # TBIND: consumed
        mach.jump(ret)

    def sspecs(self, mach):
        """SSPECS (eval.mcr111:2174, "FUNNY COMPILER UNBIND (1)"):
        MOVEI E,(TP) then STLOOP -- restore every SP binding whose block
        sits ABOVE the current TP top.  The compiled code pops its binding
        blocks off TP FIRST and then calls this: the stack cut itself
        decides what unbinds.  No frame mark is involved -- the earlier
        mark-based reading was wrong, and unbinding everything (the
        version before that) took the caller's own SPECIALs mid-run."""
        self._unbind_above(mach, (mach.ac[AC_TP] & W18) + 1)
        mach.jump(mach._pop(AC_P) & W18)

    def sspec1(self, mach):
        """SSPEC1 (eval.mcr111:2187, "FUNNY COMPILER UNBIND (2)"): the
        same restore with an explicit boundary in E (SUBI E,1 -- E's own
        block included), then SP resets to TP."""
        self._unbind_above(mach, mach.ac[0o05] & W18)
        mach.jump(mach._pop(AC_P) & W18)

    def _unbind_above(self, mach, boundary):
        keep = []
        for ent in mach._bindings:
            addr = ent[0] if isinstance(ent, tuple) else None
            if addr is not None and addr >= boundary:
                self._drop_cell(mach, ent)
                try:
                    self.interp.unbind(ent[1])
                except Exception:
                    pass
            else:
                keep.append(ent)
        mach._bindings[:] = keep

    def _drop_cell(self, mach, ent):
        if isinstance(ent, tuple):
            st = getattr(mach, "_spec_cells", {}).get(_lkey(ent[1]))
            if st and ent[0] in st:
                st.remove(ent[0])
            if len(ent) >= 5:  # shallow-bind: restore the cell
                mach.wr(ent[2], ent[3])
                mach.wr(ent[2] + 1, ent[4])

    def clooku(self, mach):
        """CLOOKU: string pair in (A,B), OBLIST value word in C ->
        <LOOKUP str oblist>; skip-return with the ATOM pair in (A,B)."""
        ret = mach._pop(AC_P) & W18
        st = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ob = getattr(mach, "_objects", {}).get(mach.ac[AC_C] & W18)
        r = T.False_()
        if ob is not None:
            try:
                r = self._apply_subr("LOOKUP", [st, ob])
            except MDLError:
                r = T.False_()
        if isinstance(r, T.False_):
            mach.jump(ret)
            return
        tw, vw = self.mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def _c1(self, subr_name):
        """A one-argument compiled entry.  COMPIL;SUBRTY declares this shape as
        ``(,NAME!- 1 ANY () ((,AC-A ,AC-B)) <> |Cxxx)`` -- the lone argument
        arrives as a (type,value) pair in A/B -- and reader.mcr342 confirms it:
        CNXTC1 pushes exactly A then B on TP before PUSHJing INXTRD.

        But INXTRD/IREADC then take the channel from the VALUE word ALONE
        (``MOVE B,(TP)``); the type word is never looked at.  BOPHAC's OPCS
        scan loop counts on that: it PUSHJs CREDC1 with A still holding the
        TCHRS type word of the character CNXTC1 just returned, reloading
        only B (SKIPA B,0(TP)).  Honoring the A word there built a CHARACTER
        instead of the channel, READCHR never consumed, and the scan spun
        until the budget killed the fload -- silently, mid-file (comcod's
        MAKE:TAG and everything after its first ``|``-literal never loaded).
        Resolve era-style: the value word IS the channel."""

        def svc(mach):
            arg = _unmarshal(mach, (_TYPE_CODES["CHANNEL"] << 18), mach.ac[AC_B])
            self._popj_return(mach, self._apply_subr(subr_name, [arg]))

        return svc

    def segmnt(self, mach):
        """SEGMNT (eval.mcr111): splice a segment's elements onto TP for a
        compiled call.

        The structure arrives as a (type,value) pair in (A,B) -- TYPSGR's
        ``MOVE E,A`` / ``MOVE D,B`` -- each element goes onto TP as its own
        pair (NXTELM's ``PUSH TP,A`` / ``PUSH TP,B``), and the caller's
        argument count, two words below the P top, is bumped once per element
        ("INCREMENT COMPILER'S COUNT").  A and B come back zero, as SEGLP1's
        ``SETZB A,B`` leaves them.  MDLLIB's compiled CASE is the witnessed
        caller."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        if isinstance(obj, T.String):
            items = [T.Character(c) for c in obj.value]
        else:
            items = list(getattr(obj, "items", []))
        for el in items:
            tw, vw = self.mar.pair(el)
            mach._push(AC_TP, _word(tw))
            mach._push(AC_TP, _word(vw))
            # SEGLOP's "INCREMENT COMPILER'S COUNT" -- AOS (P)-2, once per
            # element.  Reached through RMCALL, (P) is RMCALL's own return and
            # (P)-1 the caller's, so (P)-2 is the count word the caller PUSHed
            # before its MOVEI/PUSHJ pair.  MDLLIB's CASE pushes 1 for the head
            # of its inner <FORM COND ...> and lets each spliced clause bump it.
            cnt = (mach.ac[AC_P] - 2) & W18
            mach.wr(cnt, _word(_sgn(mach.rd(cnt)) + 1))
        mach.ac[AC_A] = 0
        mach.ac[AC_B] = 0
        mach.jump(mach._pop(AC_P) & W18)

    def fmpopj(self, mach):
        """FMPOPJ/NFPOPJ (uuoh.mcr147): drop this frame, then return MPOPJ-style.

            MOVE TP,FRM / MOVE FRM,(TP) / HRLS C,-1(TP) / SUB TP,C
            SUBM M,(P) / POPJ P,

        FRM is AC 14 octal -- BTB;OPHACK's opcode table names it, alongside
        FRM* = 600000000 for its AC field -- not TB.  The saved frame link sits
        at the frame top and the slot count in the RIGHT half of the word
        below it -- HRLS is Half-Right-to-Left-Same, duplicating C(E)'s RIGHT
        half into both halves of C so the SUB adjusts TP's AOBJN counter and
        address together.  Reading the LEFT half here cost round 86 a
        one-word-misaligned stack whenever the halves differed (the audit
        ledger's odd -31 TP move).  The last two instructions are
        MPOPJ verbatim, so the return is M-relative."""
        tb = mach.ac[AC_FRM] & W18
        if tb > _TP_BASE:  # a frame was actually established
            mach.ac[AC_TP] = mach.ac[AC_FRM]
            mach.ac[AC_FRM] = mach.rd(tb)
            c = mach.rd((tb - 1) & W18) & W18
            mach.ac[AC_C] = _word((c << 18) | c)
            mach.ac[AC_TP] = _word(mach.ac[AC_TP] - mach.ac[AC_C])
        # else: execute_rsubr does not build a compiled frame (TB stays 0), so
        # there is nothing to unwind -- take just the return, and leave TP where
        # the callee left it.  Modelling the compiled frame here is UNDONE, and
        # no era difference has been witnessed from its absence -- the
        # unwind above covers the case that has.
        top = mach._pop(AC_P)
        mach.jump(_word(mach.ac[AC_M] - top) & W18)

    def cigval(self, mach):
        """CIGVAL: B holds the ATOM; return its global value in A/B."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        if not isinstance(atom, T.Atom):
            raise MDLError("CIGVAL: B is not an ATOM handle")
        self._popj_return(mach, self.interp.gval(atom.name, atom.oblist))

    def uuo(self, mach, op, ac, e):
        if op == 0o043:  # ITS .CALL: the OS layer
            return _its_call(mach, e)
        if op not in (0o002, 0o003):
            raise UnimplementedInstruction(op, (mach.pc - 1) & W18)
        # .MCALL n,X carries the argument count in the AC FIELD; .ACALL
        # ac,X (uuoh's DACALL, opcode 003) takes it from the REGISTER --
        # SEGMENT:FINAL emits POP P,A / ACALL A,SUBR after splicing, so
        # the count is only known at run time
        count = ac if op == 0o002 else (mach.ac[ac] & W18)
        # COMCAL saves the PRE-ARGS TP into TPSAV(TB) on EVERY call
        # (SUBM TP,C / MOVEM C,TPSAV(TB)) -- compiled code restores TP
        # from that slot after the call, popping the args implicitly.
        # Never writing it hands the next MOVE TP,TPSAV(TB) a stale or
        # zeroed word, and TP dies (round 86: TP=7,,777775 after IIFORM).
        _pre = (mach.ac[AC_TP] - 2 * count) & W18
        mach.wr((mach.ac[AC_TB] & W18) + TPSAV, (mach.ac[AC_TP] & ~W18) | _pre)
        if (
            self.refbase[0] is not None
            and self.m._cur_rsubr is not None
            and self.refbase[0] <= e < self.refbase[0] + 2 * self.m._cur_rsubr.length()
        ):
            # MCALL n,off(R): the callee is a REFERENCE-VECTOR element --
            # compiled code calling another user function (possibly itself
            # compiled: execution recurses through APPLY)
            idx = (e - self.refbase[0]) // 2 + 1
            target = self.m._cur_rsubr.nth(idx)
            if isinstance(target, T.Atom):
                target = self.interp.gvals.get((target.name, target.oblist)) or self.interp.gval(
                    target.name
                )
            vals = []
            for _ in range(count):
                vw = mach._pop(AC_TP)
                tw = mach._pop(AC_TP)
                vals.append(_unmarshal(mach, tw, vw))
            vals.reverse()
            from . import eval as _ev

            result = _ev.apply_evaluated(self.interp, target, vals)
            tw, vw = self.mar.pair(result)
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            return
        nm = self.rev.get(e)
        if nm is None:
            raise MDLError("MCALL to unknown interpreter address %o" % e)
        target = _resolve_mcall(self.interp, nm)
        if target is None:
            raise MDLError("MCALL %s: no bridge for this entry yet" % nm)
        vals = []
        for _ in range(count):
            vw = mach._pop(AC_TP)
            tw = mach._pop(AC_TP)
            vals.append(_unmarshal(mach, tw, vw))
        vals.reverse()
        try:
            subr = self.interp.gval(target)
        except Exception:
            raise MDLError("MCALL %s: no %s SUBR here" % (nm, target))
        from . import eval as _ev

        result = _ev.apply_evaluated(self.interp, subr, vals)
        tw, vw = self.mar.pair(result)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)


def _machine_for(interp):
    """The interpreter's ONE persistent Machine: heap, marshalled identity,
    services, and loaded code blocks live for the SESSION, and execute_rsubr
    re-enters it per call rather than building a fresh one.  Built lazily.

    The per-call model it replaced re-rendered every reachable object into a
    fresh heap on each call, so identity, mutation and cross-call state
    survived only as well as the reflection covered them -- nine engine bugs
    fell in that seam.  Here an object marshals ONCE and its machine words
    are its long-term representation; entry refreshes them from interp state,
    exit reflects writes back."""
    _no_emulator("_machine_for -- a PDP-10 machine instance")
    m = getattr(interp, "_pdp10_m", None)
    if m is not None:
        return m
    m = Machine(budget=0)
    m._interp = interp  # the bridge resolves NEWTYPE codes here
    m._bindings = []
    m._bind_marks = []
    m._depth = 0
    m._blocks = {}  # id(code uvector) -> stable base
    m._block_objs = {}  # keep those objects alive (id reuse)
    m._code_next = _CODE_BASE
    m._unwinds = []  # open UNWINDs (IUNWIN/POPUNW); see Services.iunwin
    m._pending_unwind = None  # the exit whose cleanups are being run
    m._refareas = {}  # (id(rsubr), id(code)) -> ref-area addr
    m._refobjs = {}
    refbase = [None]  # the RUNNING rsubr's reference area
    m._refbase = refbase
    m._cur_rsubr = None
    m._deep = bool(getattr(interp, "_deep_newtypes", False))
    # the render discipline is FIXED at machine build: flipping the flag
    # mid-session mixed shallow one-word handles with deep vector renders
    # over one handles map (the PDEFAULT corruption).  fbin mode sets the
    # flag BEFORE load (era_compiler ccmode); the standard config stays
    # shallow, where the full boundary loops stay affordable.

    # interpreter space: every release symbol is a potential service address
    syms = _symbol_addresses(interp)
    m._syms = syms
    m._glotop_addr = syms.get("GLOTOP")
    mar = _Marshal(m)
    m._marshal = mar
    sv = _Services(m, interp, mar, syms, refbase)

    # -- round 85: the batchable named entries from the round-84 census.
    # Every convention below is read straight off its COMPIL;SUBRTY line
    # (quoted at each registration), except CSETG (eval.mcr111:2910) and
    # CP1ATM (cprint.mud's IPRINTERS table).

    m._unbind_above = sv._unbind_above  # execute_rsubr's machine-AGAIN path
    m._svc_finis = sv.finis  # execute_rsubr's machine-RETURN path (era CHFINI)

    services = {}
    for nm, fn in (
        ("FINIS", sv.finis),
        ("MPOPJ", sv.mpopj),
        ("RMCALL", sv.rmcall),
        ("NSPOPJ", sv.rmcall),
        # FMPOPJ/NFPOPJ (uuoh.mcr147) drop the current frame and then
        # return the MPOPJ way -- they END in SUBM M,(P) / POPJ P,
        # which is MPOPJ verbatim.  The frame unwinding walks the FRM
        # register, which this emulator does not model; the return
        # itself is M-relative, so use MPOPJ's convention rather than
        # the raw pop-and-jump of the RMCALL family.
        ("FMPOPJ", sv.fmpopj),
        ("NFPOPJ", sv.fmpopj),
        ("CILVAL", sv.cilval),
        ("CIGVAL", sv.cigval),
        ("CIMEMQ", sv.cimemq),
        ("RTFALS", sv.rtfals),
        ("CERR1", sv._cerr("NTH-BY-A-NEGATIVE-NUMBER")),
        ("CERR2", sv._cerr("NTH-REST-PUT-OUT-OF-RANGE")),
        ("CERR3", sv._cerr("UVECTOR-PUT-TYPE-VIOLATION")),
        ("ERROR%", sv._cerr("ERROR-IN-COMPILED-CODE")),
        ("CIEQUA", sv.ciequa),
        ("CICRLF", sv.cicrlf),
        ("CPCH", sv.cpch),
        ("CPCSTR", sv.cpcstr),
        ("CGASSQ", sv.cgassq),
        ("CASSQ", sv.cassq),
        ("CIGET", sv.ciget),
        ("CIPUT", sv.ciput),
        ("CICONS", sv.cicons),
        ("C1CONS", sv.cicons),
        ("CIPRN1", sv.ciprn1),
        ("CIPRNC", sv.ciprnc),
        ("CPCATM", sv.cpcatm),
        ("CISET", sv.ciset),
        ("NTPALO", sv.ntpalo),
        ("CLOOKU", sv.clooku),
        ("CINTH", sv.cinth),
        ("SPECBN", sv.specbn),
        ("SSPECS", sv.sspecs),
        ("IBIND", sv.ibind),
        ("SSPEC1", sv.sspec1),
        ("CIREST", sv.cirest),
        ("CITERP", sv.citerp),
        ("CIMEMB", sv.cimemb),
        ("COMPER", sv._cerr("ERROR-IN-COMPILED-CODE")),
        ("RCALL", sv.rcall),
        # the character-input family (reader.mcr342): the compiler
        # emits these for <NEXTCHR ch> / <READCHR ch>
        ("CNXTC1", sv._c1("NEXTCHR")),
        ("CREDC1", sv._c1("READCHR")),
        ("SEGMNT", sv.segmnt),
        ("IILIST", sv._builder(T.List)),
        ("IIFORM", sv._builder(T.Form)),
        ("CIVEC", sv._builder(T.Vector)),
        ("MAKTU2", sv.maktu2),
        ("MAKTUP", sv.maktup),
        ("IUNWIN", sv.iunwin),
        ("POPUNW", sv.popunw),
        ("UNWIN2", sv.unwin2),
        ("ATOSQ", sv.atosq),
        ("IBLOCK", sv.iblock),
        ("CIPNAM", sv.cipnam),
        ("CSPNAM", sv.cspnam),
        ("CIUPRS", sv.ciuprs),
        ("CINSER", sv.cinser),
        ("SEGLST", sv.seglst),
        ("CITYPE", sv.citype),
        ("TYPSEG", sv.typseg),
        ("CHKAB", sv.chkab),
        ("IBLOK1", lambda mach: sv.iblock(mach, elements=True)),
        # GIBLOK (stbuil.mcr003:1484): IBLOCK with the "funny bit" left on in
        # A for GCHACK's dope word -- the same allocation here.  SUBSTRUC on
        # a VECTOR RCALLs it (era_oracle SB4).
        ("GIBLOK", sv.iblock),
        # SUBRTY's STACK family, each named there with the
        # SUBR it is an entry to
        ("CISTNG", sv._stack_subr("STRING")),
        # codgen.mud's GETGET, ![|CIGETP |CIGTPR |CIGETL |CIGET!] indexed by
        # GETTERS ![,GET ,GETL ,GETPROP ,GETPL!] from the end: item in (A,B),
        # indicator in (C,D), skip-return when found with the value in (A,B)
        # -- the compiled caller's SKIPA/branch supplies the third argument
        # only when the entry did NOT skip.  era_oracle AS3 (GETPROP).
        ("CIGTPR", sv._pair_subr("GETPROP", 2, True)),
        ("CIGETP", sv._pair_subr("GETPL", 2, True)),
        ("CIGETL", sv._pair_subr("GETL", 2, True)),
        # (CIGET, GET's, has its own service above)
        # strgen.mud's IPUT-GEN, the 3-argument PUTPROP: item in (A,B),
        # indicator in (C,D), the VALUE pushed on TP -- era_oracle AS3
        ("CIPUTP", sv.ciputp),
        ("CPLUS", sv._stack_subr("+")),
        ("CMINUS", sv._stack_subr("-")),
        ("CTIMES", sv._stack_subr("*")),
        ("CDIVID", sv._stack_subr("/")),
        ("CMAX", sv._stack_subr("MAX")),
        ("CMIN", sv._stack_subr("MIN")),
        ("CSBSTR", sv._stack_subr("SUBSTRUC")),
        ("CTYPEQ", sv._stack_pred("TYPE?")),
        # round 85: the AC-pair convention family, each named on
        # its SUBRTY line --
        # (,LENGTH!- 1 FIX () ((,AC-A ,AC-B)) <> |CILNT)
        ("CILNT", sv._pair_subr("LENGTH")),
        # (,EMPTY?!- 1 '<OR FALSE ATOM> () ((,AC-A ,AC-B)) T ...)
        ("CEMPTY", sv._pair_subr("EMPTY?", pred=True)),
        # (,LEGAL?!- 1 ... ((,AC-A ,AC-B)) T |CILEGQ)
        ("CILEGQ", sv._pair_subr("LEGAL?", pred=True)),
        # (,MONAD?!- 1 ... ((,AC-A ,AC-B)) T |CIMON)
        ("CIMON", sv._pair_subr("MONAD?", pred=True)),
        # (,G?/G=?/L?/L=?/N=?!- 2 ... ((,AC-A ,AC-B)(,AC-C ,AC-D)) T)
        ("CGQ", sv._pair_subr("G?", 2, True)),
        ("CGEQ", sv._pair_subr("G=?", 2, True)),
        ("CLQ", sv._pair_subr("L?", 2, True)),
        ("CLEQ", sv._pair_subr("L=?", 2, True)),
        ("CINEQU", sv._pair_subr("N=?", 2, True)),
        # (,STRCOMP!- 2 FIX () ((,AC-A ,AC-B)(,AC-C ,AC-D)) <>)
        ("ISTRCM", sv._pair_subr("STRCOMP", 2)),
        # (,SQRT!- 1 FLOAT () ((,AC-A ,AC-B)) <> |CSQRT) -- era_oracle GX22
        ("CSQRT", sv._pair_subr("SQRT")),
        # strgen.mud's IREMAS-GEN, beside CIPUT/CIPUTP: the
        # 2-argument PUTPROP -- remove the association
        ("CIREMA", sv._pair_subr("PUTPROP", 2)),
        # (,UVECTOR!- ANY UVECTOR () STACK <> |CIUVEC)
        ("CIUVEC", sv._builder(T.Uvector)),
        ("CISTRU", sv.cistru),
        ("CPTYPE", sv.cptype),
        ("CTYPEP", sv.ctypep),
        ("CVTYPE", sv.cvtype),
        ("CTYPEC", sv.ctypec),
        ("CIBACK", sv.ciback),
        ("CP1ATM", sv.cp1atm),
        ("CSETG", sv.csetg),
        ("BFRAME", sv.bframe),
        ("MAKACT", sv.makact),
        ("CFRAME", sv.cframe),
        ("CARGS", sv.cargs),
        ("CFUNCT", sv.cfunct),
        ("CIFLTZ", sv.cifltz),
        ("MAKENV", sv.makenv),
        ("CCHUTY", sv.cchuty),
        ("CIRMV", sv.cirmv),
    ):
        if nm in syms:
            services[syms[nm]] = fn
    services[_RMCALL_TAIL] = sv.rmcall_tail
    services[_LISTYP_SVC] = sv.listyp
    services[_UTYPE_SVC] = sv.utype
    services[_CHRDON_SVC] = sv.chrdon
    services[_1CHGT_SVC] = sv.chgt1
    services[_1CHINC_SVC] = sv.chinc1
    m.services = services

    # MCALL (UUO 002): AC = argument count, E = the callee's interpreter
    # address.  Reverse-map E through the symbol table to NAME the callee
    # and apply pymdl's own SUBR to the (type,value) pairs on TP -- pymdl
    # is the interpreter this code is calling into.
    rev = {}
    for nm, ad in syms.items():
        rev.setdefault(ad, nm)

    # Symbols from ANOTHER era image (register_era_symbols): era code
    # assembled against a different interpreter build calls these entries at
    # THAT image's absolute addresses -- the 1977 Zork RSUBRs carry the MDL 54
    # build's FINIS/MPOPJ/PSTRNG, not squoze.tab55's.  A name this machine
    # services gets the same service at the other image's address; any other
    # name becomes an MCALL/ACALL callee there.
    for nm, ad in (getattr(interp, "_era_syms", None) or {}).items():
        fn = services.get(syms[nm]) if nm in syms else None
        if fn is not None:
            services[ad] = fn
        else:
            rev.setdefault(ad, nm)

    sv.rev = rev
    m.uuo = sv.uuo

    # The compiled-iteration template tables (eval.mcr111:1753): one
    # instruction per structure kind, XCTed by compiled MAPF/segment loops as
    # TESTR(C)/TYPG(C)/VALG(C)/INCR1(C).  Materialize the LIST/VECTOR/UVECTOR
    # rows as real words at their interpreter addresses; the STRING/BYTES rows
    # stay absent and name themselves if reached.
    # The $T type-word constant cells: one per census type at $TLOSE+code,
    # each holding [code,,0] -- proven self-indexing by the four exported
    # symbols ($TLOSE=700000, $TTP=+29, $TAB=+35, $TTB=+36, each offset
    # equal to its own census code).  Era compiled/assembler code reads
    # type-word constants straight from them (PUSH TP,$TATOM); unmapped
    # zeros here became round 86's #LOSE-wrapped bare type words inside
    # the emitted-instruction lists.
    _tbase = syms.get("$TLOSE", 0o700000)
    for _code in range(80):
        m.wr(_tbase + _code, _word(_code << 18))

    _tt = {k: syms.get(k) for k in ("TESTR", "TYPG", "VALG", "INCR1")}
    if all(_tt.values()):
        c22 = 0o5000 - 4  # literal cells below the P base
        m.wr(c22, 0o000002000002)
        m.wr(c22 + 1, 0o000001000001)
        pj = (0o260 << 27) | (0o17 << 23)
        m.wr(_tt["TESTR"] + 0, (0o336 << 27) | AC_D)  # SKIPN D
        m.wr(_tt["TESTR"] + 1, (0o331 << 27) | AC_D)  # SKIPL D
        m.wr(_tt["TESTR"] + 2, (0o331 << 27) | AC_D)
        m.wr(_tt["TYPG"] + 0, pj | _LISTYP_SVC)  # PUSHJ LISTYP
        m.wr(_tt["TYPG"] + 1, (0o554 << 27) | (AC_A << 23) | (AC_D << 18))
        m.wr(_tt["TYPG"] + 2, pj | _UTYPE_SVC)  # PUSHJ UTYPE
        m.wr(_tt["VALG"] + 0, (0o200 << 27) | (AC_B << 23) | (AC_D << 18) | 1)
        m.wr(_tt["VALG"] + 1, (0o200 << 27) | (AC_B << 23) | (AC_D << 18) | 1)
        m.wr(_tt["VALG"] + 2, (0o200 << 27) | (AC_B << 23) | (AC_D << 18))
        m.wr(_tt["INCR1"] + 0, (0o550 << 27) | (AC_D << 23) | (AC_D << 18))
        m.wr(_tt["INCR1"] + 1, (0o270 << 27) | (AC_D << 23) | c22)
        m.wr(_tt["INCR1"] + 2, (0o270 << 27) | (AC_D << 23) | (c22 + 1))
        # row 3, the STRING walk (era: PUSHJ CHRDON / MOVSI A,TCHRS /
        # PUSHJ 1CHGT / PUSHJ 1CHINC)
        m.wr(_tt["TESTR"] + 3, pj | _CHRDON_SVC)
        m.wr(_tt["TYPG"] + 3, (0o205 << 27) | (AC_A << 23) | 3)  # MOVSI A,TCHRS(=3)
        m.wr(_tt["VALG"] + 3, pj | _1CHGT_SVC)
        m.wr(_tt["INCR1"] + 3, pj | _1CHINC_SVC)

    # one-time constant regions ------------------------------------------
    # The $T... type words: one per type code ($TLOSE+code, self-indexed;
    # muddle.mid.346's TYPMAK emits `$!T!B=[T!B,,0]`).
    if "$TLOSE" in syms:
        for c in range(0o200):
            m.wr(syms["$TLOSE"] + c, c << 18)

    interp._pdp10_m = m
    return m


def _load_block(m, code):
    """The stable base for a #CODE uvector: loaded once, mapped forever."""
    key = id(code)
    base = m._blocks.get(key)
    if base is None:
        words = [(w.value if isinstance(w, T.Fix) else 0) & W36 for w in code.items]
        base = m._code_next
        # the ceiling is the marshal heap's LIVE FLOOR -- the heap grows down
        # from _GCTOP (see _Marshal.alloc), so code may climb until it meets
        # whatever the heap has actually taken, not a fixed _DATA_BASE.  That
        # constant now serves only as the reclamation anchor.  Except where a
        # LOC-registered absolute word (SUBRFY flows) sits lower; the
        # raw-compiler configuration has none, so the old fixed 0o360000
        # guard was giving away 8K words the deep compiles need
        _mar = getattr(m, "_marshal", None)
        limit = getattr(_mar, "free", _DATA_BASE) if _mar is not None else _DATA_BASE
        for a in getattr(m, "_interp", None) and getattr(m._interp, "_loc_objs", {}) or ():
            if 0o40000 < a < limit:
                limit = a
        if base + len(words) >= limit:
            raise MDLError("PDP-10 code region exhausted")
        for k, w in enumerate(words):
            m.wr(base + k, w)
        m._code_next = base + len(words) + 8
        m._blocks[key] = base
        m._block_objs[key] = code
    return base


def _boundary_refresh(interp, m, mar):
    """Outermost-entry coherence, interp -> machine: re-render the element
    words of registered vectors/uvectors and the GLOTOP cells from current
    interp state.

    LIST cells are NOT refreshed: they are rendered read-only, once.  An
    interp-side <PUT> into a list is therefore invisible to compiled code
    still running in the same machine entry -- CUP's compiled PASS:1/PASS:2
    hit exactly that (see `_render_item`).  Vectors and uvectors are
    refreshed here because their element words are addressable; making lists
    coherent means a dirty-set with mutation hooks on the T objects, which is
    the standing next step and has not been needed yet.

    Cost is O(live marshalled set) per boundary, not O(object graph)."""
    for i, (base, size, orig) in enumerate(list(mar.vecs)):
        reach = mar.vec_gen[i]
        if not _FULL_BOUNDARY and all(_STORE_GEN.get(s, 0) == g for s, g in reach.items()):
            continue  # nothing this render depends on has mutated
        try:
            for k in range(size):
                tw, vw = mar.pair(orig.nth(k + 1))
                m.wr(base + 2 * k, tw)
                m.wr(base + 2 * k + 1, vw)
            mar.vec_gen[i] = _vec_reach(orig)
        except Exception:
            pass
    for base, size, orig in list(mar.uvecs):
        try:
            st, off = orig.store, orig.offset
            for k in range(min(size, len(st) - off)):
                el = st[off + k]
                if isinstance(el, T.Fix):
                    m.wr(base + k, el.value & W36)
                else:
                    m.wr(base + k, mar.pair(el)[1] & W36)
        except Exception:
            pass
    if mar.glotop_base is not None:
        for key, off in list(mar.glotop.items()):
            cur = interp.gvals.get(key)
            try:
                tw, vw = mar.pair(cur) if cur is not None else (0, 0)
                m.wr(mar.glotop_base + off, tw)
                m.wr(mar.glotop_base + off + 1, vw)
            except Exception:
                pass
    # interpreter globals compiled code reads DIRECTLY, not through MCALL:
    # infcmp compiles <ALLTYPES> / <ROOT> / <ERRORS> / <INTERRUPTS> to
    # INFO-CODE reads of the |TYPVEC / |ROOT / |ERROBL / |INTOBL cells
    # (INFO-GET, infcmp.mud).  A zero TYPVEC made notana's
    # <MEMQ <NODE-NAME .N> <ALLTYPES>> walk nothing and every QUOTEd type
    # in a compiled TYPE? failed as "ARG TO TYPE? NOT A TYPE".
    from .subrs.registry import REGISTRY as _REG

    for cell, subr_name in (
        ("TYPVEC", "ALLTYPES"),
        ("ROOT", "ROOT"),
        ("ERROBL", "ERRORS"),
        ("INTOBL", "INTERRUPTS"),
    ):
        ad = m._syms.get(cell)
        if not ad:
            continue
        try:
            obj = _REG[subr_name].fn(interp, [])
            tw, vw = mar.pair(obj)
            m.wr(ad, tw)
            m.wr(ad + 1, vw)
        except Exception:
            pass
    # atom OBLIST links: an atom is often rendered before its OBLIST
    # object exists (DECLARE!-OP's first render precedes the CODING loads
    # that create OP), and the RVECTOR caches the pair so the in-pair()
    # repair never re-fires.  Sweep the zero links here -- the boundary is
    # exactly where interp state changes get reflected.
    obls = getattr(interp, "oblists", None)
    if obls:
        for key, addr in list(mar.pending_links.items()):
            if m.rd(addr + 2) != 0:
                del mar.pending_links[key]
                continue
            oblobj = obls.get(key[2] or "ROOT")
            if oblobj is not None:
                try:
                    m.wr(addr + 2, ((-1 << 18) & W36) | (mar.pair(oblobj)[1] & W18))
                    del mar.pending_links[key]
                except Exception:
                    pass


# what counts as a non-local EXIT for UNWIND purposes: an MDL error, and the
# control transfers.  A Python-level bug is NOT one of these and must not run
# cleanups on its way out -- it would look like the era's behaviour and be a
# fabrication.
def _unwindable_types():
    from .env import ErretTransfer, GoTransfer, _Transfer

    return (MDLError, _Transfer, GoTransfer, ErretTransfer)


_UNWINDABLE = None


def execute_rsubr(interp, rsubr, args, code=None, entry=0, m_base=None):
    global _UNWINDABLE
    if _UNWINDABLE is None:
        _UNWINDABLE = _unwindable_types()
    """APPLY an RSUBR whose code slot is real machine code (#CODE) on the
    interpreter's persistent Machine: re-entrant -- a nested call (compiled
    -> MCALL -> interp -> compiled) pushes its frame on the SAME stacks,
    exactly as era MCALL does -- with register file, running-rsubr identity,
    and the bottom-frame marker saved and restored around each entry.
    The value comes back through FINIS in (A, B).  ``entry`` is the word
    offset to start at, non-zero for pure code shared by a whole package."""
    _no_emulator("execute_rsubr -- an RSUBR whose code slot is machine CODE")
    if code is None:
        code = rsubr.items[0]
    if interp.__dict__.get("_resumable"):
        # machine state is not describable by resumable-frame records: the
        # whole corridor is opaque (a SAVE under it falls back honestly)
        from .resume import opaque

        with opaque(interp):
            return _execute_rsubr_1(interp, rsubr, args, code, entry, m_base)
    return _execute_rsubr_1(interp, rsubr, args, code, entry, m_base)


class _DeadActivation:
    """What a popped compiled frame's TUPLE answers to: dead."""

    dead = True


_DEAD_ACTIVATION = _DeadActivation()


def _execute_rsubr_1(interp, rsubr, args, code, entry, m_base):
    m = _machine_for(interp)
    mar = m._marshal
    syms = m._syms
    base = _load_block(m, code)

    # per-entry saved state: everything a suspended outer run needs back
    saved_ac = list(m.ac)
    saved = (m.pc, m._cur_rsubr, m._refbase[0], getattr(m, "_tb_bottom", None), m.budget)
    bind_mark = len(m._bindings)
    # UNWINDs opened by THIS entry.  The machine is shared and re-entrant, so a
    # nested execute_rsubr must not run -- or discard -- a cleanup its caller
    # opened.
    #
    # SET BEFORE THE `try`, because the `finally` reads it.  Assigned inside,
    # it was unbound for every exception raised earlier in the entry, and the
    # finally then raised UnboundLocalError *over the real error* -- masking
    # it.  The full suite, the compiled bar and all three era-compiler
    # configurations passed with that live; a sweep of the era compiler over
    # MDLLIB's 439 FUNCTIONs hit it on 390 of them.
    _unwind_floor = len(m._unwinds)
    marks_mark = len(m._bind_marks)
    m._depth += 1
    try:
        if m._depth == 1:
            _boundary_refresh(interp, m, mar)
            # SUBRFYed code is location-ABSOLUTE: every LOC-registered word
            # object must live AT its address (UNRELATE resolved against it)
            for addr, obj in getattr(interp, "_loc_objs", {}).items():
                if isinstance(obj, T._Seq) and all(
                    isinstance(x, T.Fix) for x in getattr(obj, "items", [])
                ):
                    for k, x in enumerate(obj.items):
                        m.wr(addr + k, x.value & W36)
            # from here to the exit reflect, every core write is machine-side
            # effect (compiled stores, service conses, nested marshals) --
            # journal them so the reflect touches only what actually changed
            m._wr_journal = set()
        m.budget = m.steps + getattr(interp, "_pdp10_budget", 5_000_000)

        # arguments live ON THE TP STACK (DMCALL's image, below) and die
        # with the frame, exactly the era's discipline -- a heap-allocated
        # copy here leaked 2N words per call and starved FRETOP on long
        # compiles (65k of the 71k-word heap was dead argument blocks)
        pairs = [mar.pair(a) for a in args]

        # the reference area: every RSUBR vector element as a (type,value)
        # pair over the 1-based elements; built ONCE per (rsubr, code) --
        # RFREEZE (ch7.2) replaces slot 1 with the frozen copy, and the
        # rebuilt area must carry the NEW code base in its TCODE pair
        rkey = (id(rsubr), id(code))
        ref = m._refareas.get(rkey)
        if ref is None:
            ref = mar.alloc(2 * rsubr.length())
            for k in range(1, rsubr.length() + 1):
                el = rsubr.nth(k)
                if el is code:
                    tw, vw = (58 << 18), base  # TCODE
                else:
                    tw, vw = mar.pair(el)
                m.wr(ref + 2 * (k - 1), tw)
                m.wr(ref + 2 * (k - 1) + 1, vw)
            m._refareas[rkey] = ref
            m._refobjs[rkey] = (rsubr, code)
        m.ac[AC_R] = ref
        m._refbase[0] = ref
        m._cur_rsubr = rsubr

        # M is the RSUBR's OWN base -- for an RSUBR-ENTRY into a shared pure
        # block, the PARENT's offset, not the entry point
        m.ac[AC_M] = base + (m_base if m_base is not None else entry)
        m.ac[AC_AB] = _word((-(2 * len(pairs)) << 18))
        if m._depth == 1:
            # fresh stacks with a synthetic caller frame; P gets two zeroed
            # words of caller room (SEGMNT writes below its own return)
            for _k in range(3):
                m.wr(_P_BASE + _k, 0)
            m.ac[AC_P] = _word((-0o1700 << 18)) | (_P_BASE + 2)
            m.ac[AC_TP] = _word((-0o24000 << 18)) | (_TP_BASE - 1)
        # else: NESTED entry -- continue on the CURRENT stacks, era MCALL
        # semantics; the suspended caller's state is in saved_ac
        # DMCALL's stack image: TBS boundary marker, the argument pairs ON
        # TP, AB an AOBJN over them there, the FRAMLN-word frame above, TB
        # one word past the frame top (era offsets FSAV..PCSAV = -7..-1)
        m._push(AC_TP, (49 << 18))  # the caller's TBS boundary
        _tp_args = (m.ac[AC_TP] & W18) + 1  # first argument word on TP
        for tw, vw in pairs:
            m._push(AC_TP, tw)
            m._push(AC_TP, vw)
        ab_tp = _word((-(2 * len(pairs)) << 18)) | _tp_args
        _tp_pre = m.ac[AC_TP]
        for _k in range(FRAMLN):
            m._push(AC_TP, 0)
        _tb = ((m.ac[AC_TP] & W18) + 1) & W18
        m.wr(_tb + FSAV, (4 << 18) | (base + entry))  # FSAV (TENTRY)
        m.wr(_tb + OTBSAV, 0)  # OTBSAV: no caller
        m.wr(_tb + ABSAV, ab_tp)  # ABSAV
        m.wr(_tb + SPSAV, 0)  # SPSAV
        m.wr(_tb + PSAV, m.ac[AC_P])  # PSAV
        m.wr(_tb + TPSAV, _tp_pre)  # TPSAV
        m.wr(_tb + PCSAV, _word((0o400000 << 18)) | (syms.get("FINIS", 0) & W18))  # PCSAV
        m.ac[AC_TB] = _word((m.ac[AC_TP] & ~W18) | _tb)
        m._tb_bottom = _tb
        m.ac[AC_AB] = ab_tp
        # AC 14 is SP (the OP package numbers AB=11 TB=12 TP=13 SP=14 M=15
        # R=16 P=17 -- there is no FRM; BTB;OPHACK's "FRM" is this same AC).
        # Era MCALL loads it at every call boundary (uuoh.mcr147:91, MOVE
        # SP,SPSTOR+1) before building the frame, and compiled code uses it
        # as its stack-frame base: codgen emits MOVE B,2(SP) for an AUX
        # local with NO SP setup of its own, which is only self-consistent
        # if SP == TP at entry.  execute_rsubr IS that call boundary, so set
        # it here; with it unset, compiled ONE read absolute address 2 and
        # returned 0 for <+ .A 0>.  (SPSAV in the frame still holds 0; the
        # era saves SP there -- refine when a frontier reads it back.)
        m.ac[AC_FRM] = m.ac[AC_TP]

        m.pc = base + entry
        from .env import AgainTransfer, ReturnTransfer

        while True:
            try:
                reason = m.run()
                break
            except ReturnTransfer as rt:
                # <RETURN val act> through a MACHINE activation (time,,TB).
                # Era MRETUR (eval.mcr111:3105) is CHFSWP / CHUNW / CHFINI:
                # verify the frame, run any open UNWINDs down to it, then
                # `JRST FINIS` ON THE TARGET FRAME -- the frame finishes
                # with the value in (A,B), returning through its own PCSAV.
                # Unhandled, the transfer propagated out of the machine and
                # surfaced as TOP-LEVEL-CONTROL-TRANSFER, which is how every
                # era abort -- MESSAGE's <RETURN " COMPILATION ABORTED "
                # .COMPILER> among them -- arrived as an exception instead
                # of as the compiler's own return value.
                tgt = getattr(rt, "activation", None)
                if not (
                    isinstance(tgt, T.Fix)
                    and getattr(tgt, "type_name", None) in ("ACTIVATION", "FRAME")
                ):
                    raise
                atb = tgt.value & W18
                if atb < (m._tb_bottom or 0):
                    raise  # an outer entry's frame claims it
                if len(m._unwinds) > _unwind_floor:
                    # era CHUNW: open cleanups run before the frame is left.
                    # Same mechanics as the _UNWINDABLE net below; the
                    # cleanup's JRST UNWIN2 re-raises this same transfer.
                    ent = m._unwinds.pop()
                    m._pending_unwind = rt
                    m.ac[AC_TP] = ent["tp"]
                    m.ac[AC_P] = ent["p"]
                    m.ac[AC_FRM] = ent["frm"]
                    m.ac[AC_TB] = ent["tb"]
                    m.jump(ent["pc"])
                else:
                    m._pending_unwind = None
                    # CONTIN's SPECSTO to the target's SPSAV: every binding
                    # made at or above the target frame unbinds (its own
                    # SPECIALs included -- the frame is being popped)
                    m._unbind_above(m, atb)
                    tw, vw = mar.pair(rt.value if rt.value is not None else T.Atom("T"))
                    m.ac[AC_A] = _word(tw)
                    m.ac[AC_B] = _word(vw)
                    m.ac[AC_TB] = _word(tgt.value)
                    try:
                        m._svc_finis(m)
                    except Halt:
                        reason = "FINIS"  # the target was the bottom frame:
                        break  # the run ends, value already in (A,B)
            except AgainTransfer as ag:
                # <AGAIN act> through a MACHINE activation (a compiled
                # PROG's MAKACT stand-in, time,,TB).  The entry whose
                # frames contain TB claims it; inner entries re-raise and
                # unwind normally (era AGAIN, eval.mcr111:3141).
                tgt = getattr(ag, "activation", None)
                if not (
                    isinstance(tgt, T.Fix)
                    and getattr(tgt, "type_name", None) in ("ACTIVATION", "FRAME")
                ):
                    raise
                atb = tgt.value & W18
                if atb < (m._tb_bottom or 0):
                    raise  # an outer entry's frame
                # The compiled activated-PROG frame shape (comcod.ucr044):
                # BUILD:FRAME leaves TP=TB-1; ACT:INITIAL pushes the
                # [TTP,,start-tag] word to TB+0 and a [0] placeholder to
                # TB+1; after the bindings, ACT:FINAL's MOVEM TP,1(TB)
                # overwrites the placeholder with the live TP.  Era AGAIN
                # (eval.mcr111 AGAD) reads the RET POINT from frame word 0
                # and the TP restore from word 1.
                saved_tp = m.rd(atb + 1)
                if not (saved_tp & W18):
                    raise MDLError("machine AGAIN: frame has no saved TP")
                pc2 = m.rd(atb) & W18
                if pc2 < _CODE_BASE:
                    # GLUE shape (ACT:INITIAL's MOVEI O,tag / SUB O,M):
                    # the tag is M-relative, resolved through the M register
                    # exactly as CONTIN's 400000+M flag resolves PCSAV --
                    # the nested finally restored this entry's ACs, so M is
                    # the target frame's own block M
                    pc2 = (pc2 + m.ac[AC_M]) & W18
                if pc2 < _CODE_BASE:
                    raise MDLError("machine AGAIN: unresolvable TTP tag")
                m._unbind_above(m, (saved_tp & W18) + 1)
                m.ac[AC_TB] = _word(tgt.value)
                m.ac[AC_TP] = _word(saved_tp)
                m.wr(atb + TPSAV, saved_tp)
                m.wr(atb + SPSAV, 0)
                father = m.rd(atb + OTBSAV) & W18
                pw = m.rd(father + PSAV) if father else m.ac[AC_P]
                m.ac[AC_P] = _word(pw)
                m.wr(atb + PSAV, pw)
                m.jump(pc2)
            except _UNWINDABLE as exc:
                # A NON-LOCAL EXIT out of emulated code, with an UNWIND open:
                # run its cleanup, then let the exit continue.  The era does
                # this by walking the $TUNWIN chain from SP (CHUNW/GOTUND);
                # here the exit IS this exception, so the cleanup is reached
                # by putting the machine back where IUNWIN saw it and jumping
                # to the cleanup the compiler relativized to M.
                #
                # The cleanup ends `JRST UNWIN2`, which re-raises -- so this
                # same handler runs the NEXT open cleanup, which is the era's
                # own "ANY MORE TO UNWIND?" loop.
                #
                # _unwind_floor keeps a nested entry from running a cleanup
                # its CALLER opened: that one belongs to the caller's run
                # loop, and it will see the exception next.
                if len(m._unwinds) <= _unwind_floor:
                    raise
                ent = m._unwinds.pop()
                m._pending_unwind = exc
                m.ac[AC_TP] = ent["tp"]
                m.ac[AC_P] = ent["p"]
                m.ac[AC_FRM] = ent["frm"]
                m.ac[AC_TB] = ent["tb"]
                m.jump(ent["pc"])
        if reason != "FINIS":
            raise MDLError("PDP-10 execution ended abnormally: %s" % reason)
        result = _unmarshal(m, m.ac[AC_A], m.ac[AC_B])
        _rb = m.ac[AC_B] & W18
        if (
            getattr(result, "type_name", None) == "TUPLE"
            and _TP_BASE <= _rb < _CODE_BASE  # on the TP stack at all --
            and _rb > (m.ac[AC_TP] & W18)  # not a heap-marshalled tuple
        ):  # (CARGS' frame-args tuples live in the heap; FR& prints them)
            # A TUPLE pointing ABOVE the live stack top is the callee's own
            # argument block, popped with its frame: MDL 55 prints it
            # ILLEGAL-ARGUMENT-BLOCK from compiled code exactly as from
            # interpreted (<DEFINE GHTA ("TUPLE" T) .T>, measured 2026-09-09).
            # Unmarshalling copied the words into a live VECTOR-typed TUPLE, so
            # ours printed [1 2].  Same marks the interpreter's dead
            # "TUPLE"-parameter tuples carry (printer.py).
            result._param_tuple = True
            result._activation = _DEAD_ACTIVATION
        if m._depth == 1:
            _boundary_reflect(interp, m, mar)
        return result
    finally:
        # The leak net belongs ONLY at the OUTERMOST exit.  Era SPECBINDs
        # live on the SP stack ACROSS MCALL boundaries: a nested entry's
        # bindings are unbound by the compiled epilogue's own SSPECS, not
        # by the call boundary -- and PRG-REP-ANA's ASSUM-OK? <AGAIN>
        # re-analysis exits its nested entry with PNOD deliberately still
        # bound.  Stripping at every nested exit took PNOD before the
        # second SEQ-AN pass and every RETURN in a REPEAT analyzed as
        # "NOT IN PROG/REPEAT".
        # an UNWIND this entry opened and did not close (the body left by a
        # path with no cleanup of its own) must not outlive the entry
        del m._unwinds[_unwind_floor:]
        m._pending_unwind = None
        if m._depth == 1:
            while len(m._bindings) > bind_mark:  # never leak past the run
                try:
                    _e = m._bindings.pop()
                    if isinstance(_e, tuple):
                        st = getattr(m, "_spec_cells", {}).get(_lkey(_e[1]))
                        if st and _e[0] in st:
                            st.remove(_e[0])
                        if len(_e) >= 5:
                            m.wr(_e[2], _e[3])
                            m.wr(_e[2] + 1, _e[4])
                    interp.unbind(_e[1] if isinstance(_e, tuple) else _e)
                except Exception:
                    pass
        del m._bind_marks[marks_mark:]
        m.ac[:] = saved_ac
        (m.pc, m._cur_rsubr, m._refbase[0], m._tb_bottom, m.budget) = saved
        m._depth -= 1
        if m._depth == 0:
            m._wr_journal = None
            _reclaim_if_full(interp, m)


_RECLAIM_AT = 0.75  # of the heap, measured at an outermost return


def _reflect_list_mutations(m):
    """Machine -> interp for LIST CELLS: eagerly rebuild every rendered list
    whose machine chain no longer matches what was written for it.

    This is the lazy `_unmarshal_list_family` repair run for EVERY owner at
    once instead of waiting for a read.  Laziness was correct while the
    machine was immortal -- an unread mutation stayed in core, and the next
    reader (compiled inline walk or unmarshal) found it there.  Discarding
    the machine breaks that: a mutation nothing has read yet dies with the
    core it lives in.  383c738 shipped exactly that bug and b8e34b2 has the
    four-line reproduction (a compiled splice into one of the era compiler's
    own tables, lost, the table reading back EMPTY).

    Both words matter.  `_cell_w0` catches PUTREST/splices (the [type,,next]
    word); `_cell_w1` catches a compiled in-place element store (MOVEM into
    1(cell)), which leaves the chain intact and so was invisible to
    `_chain_intact`.  The rebuild re-reads element values from core, so one
    repair covers both classes.  Returns the number of owners rebuilt."""
    cells = getattr(m, "_list_cells", None)
    if not cells:
        return 0
    w0s, w1s = m._cell_w0, m._cell_w1
    dirty = {}  # id(owner) -> (owner, min index seen)
    for ca, (obj, k) in list(cells.items()):
        try:
            if m.rd(ca) == w0s.get(ca) and m.rd(ca + 1) == w1s.get(ca, m.rd(ca + 1)):
                continue
        except Exception:
            continue
        cur = dirty.get(id(obj))
        if cur is None or k < cur[1]:
            dirty[id(obj)] = (obj, k)
    mar = getattr(m, "_marshal", None)
    rebuilt = 0
    for obj, _k in dirty.values():
        head = mar.handles.get(id(obj)) if mar is not None else None
        if head and head in cells:
            if _rebuild_list_in_place(m, obj, 0, head) is not None:
                rebuilt += 1
    return rebuilt


def _reclaim_if_full(interp, m):
    """Reclaim the marshal heap when it is nearly full, by DISCARDING the
    machine: the next call builds a fresh one.

    `alloc` is a bump pointer and the era's GC has no counterpart here, so a
    long session did not merely run out -- it STAYED out: the FRETOP error
    fires once and every later entry dies on its first render, turning one
    exhausted compile into an image that can no longer compile anything
    (symana function-by-function: 71 of 91 dead on FRETOP alone).

    The reclamation point is the OUTERMOST return -- no compiled frame, no
    open binding, no pending UNWIND, the result already unmarshalled.  What
    remains is rebuildable ONLY AFTER list mutations are reflected: compiled
    code splices and stores into rendered list cells in place, and those
    writes live in core until read.  383c738 discarded them with the machine
    (withdrawn in b8e34b2, four-line reproduction in the log); the
    `_reflect_list_mutations` sweep above is the missing half, run here
    before anything is dropped.  Vector/uvector/GLOTOP writes were already
    reflected by `_boundary_reflect` at each outermost exit.

    Dropping the WHOLE machine, never the heap under it, stays the rule:
    heap addresses are embedded in loaded code and recorded in the handle
    maps, so they are consistent only if they die together.  Threshold 0.75
    -- 0.50 was measured to change nothing (BIND-CODE needs more than the
    entire heap within a SINGLE entry, which no reclamation point reaches;
    that stays a known, local failure)."""
    mar = getattr(m, "_marshal", None)
    if mar is None or m._bindings or getattr(m, "_unwinds", None):
        return  # something is still live: not a safe point
    if getattr(m, "_pending_unwind", None) is not None:
        return
    # The heap grows DOWN, so its usage is _GCTOP - free.  The trigger keeps
    # its ORIGINAL absolute point -- 0.75 of the old fixed 81,408-word span --
    # rather than 0.75 of whatever is now reachable: the threshold was
    # measured at that value (0.50 was tried and changed nothing), and moving
    # the hard ceiling further away is no reason to start reclaiming later.
    span = _GCTOP - _DATA_BASE
    if (_GCTOP - mar.free) < _RECLAIM_AT * span:
        return
    _reflect_list_mutations(m)
    if interp.__dict__.get("_pdp10_m") is m:
        interp.__dict__["_pdp10_m"] = None  # env.py's own "not built yet"
        interp.__dict__["_pdp10_reclaims"] = interp.__dict__.get("_pdp10_reclaims", 0) + 1


def _boundary_reflect(interp, m, mar):
    """Outermost-exit coherence, machine -> interp: compiled SETGs through
    GLOTOP cells, vector element writes, uvector element writes -- the
    latter resolved through the handle map / element type, never blindly
    as FIXes (round 86's ALLACS lesson)."""
    j = m._wr_journal if not _FULL_BOUNDARY else None
    if j is not None:
        # the run journalled every core write -- reflect only the owners
        # actually touched instead of reading back every rendered cell
        tglo, tvec, tuvec = set(), set(), set()
        for a in j:
            o = mar.owner.get(a)
            if o is not None:
                kind, val = o
                if kind == "glo":
                    tglo.add(val)
                elif kind == "vec":
                    tvec.add(val)
                else:
                    tuvec.add(val)
        glo_iter = [(k, mar.glotop[k]) for k in tglo if k in mar.glotop]
        vec_iter = [mar.vecs[i] for i in sorted(tvec)]
        uvec_iter = [mar.uvecs[i] for i in sorted(tuvec)]
    else:
        glo_iter = list(mar.glotop.items())
        vec_iter = list(mar.vecs)
        uvec_iter = list(mar.uvecs)
    if mar.glotop_base is not None:
        for key, off in glo_iter:
            tw = m.core.get(mar.glotop_base + off)
            vw = m.core.get(mar.glotop_base + off + 1)
            if tw is None and vw is None:
                continue
            cur = interp.gvals.get(key)
            try:
                ctw, cvw = mar.pair(cur) if cur is not None else (0, 0)
                if (tw, vw) != (ctw, cvw):
                    interp.gvals[key] = _unmarshal(m, tw or 0, vw or 0)
            except Exception:
                pass
    for base, size, orig in vec_iter:
        for k in range(size):
            tw = m.core.get(base + 2 * k)
            vw = m.core.get(base + 2 * k + 1)
            if tw is None and vw is None:
                continue
            try:
                cur_tw, cur_vw = mar.pair(orig.nth(k + 1))
                if tw != cur_tw or vw != cur_vw:
                    orig.set(
                        k + 1,
                        _unmarshal(
                            m, tw if tw is not None else cur_tw, vw if vw is not None else cur_vw
                        ),
                    )
            except MDLError:
                pass
            except Exception:
                pass
    objs = getattr(m, "_objects", {})
    for base, size, orig in uvec_iter:
        st, off = orig.store, orig.offset
        for k in range(min(size, len(st) - off)):
            w = m.core.get(base + k)
            if w is None:
                continue
            cur = st[off + k]
            if isinstance(cur, T.Fix):
                if (cur.value & W36) != w:
                    hit = objs.get(w) if (w >> 18) == 0 and w else None
                    st[off + k] = hit if hit is not None else T.Fix(_sgn(w))
            else:
                try:
                    if (mar.pair(cur)[1] & W36) == w:
                        continue  # unchanged handle
                except Exception:
                    pass
                hit = objs.get(w) if (w >> 18) == 0 and w else None
                if hit is not None:
                    st[off + k] = hit
                # a changed word with no handle: leave the structured
                # element -- a raw overwrite would be the old degradation


def apply_fixups(interp, code, fixups):
    """Apply a ch19.9 fixup block to a #CODE uvector: for each symbol whose
    address the running interpreter knows (SQUOTA's table), add the delta
    between our address and the dumped one to the right half of every listed
    code word.  This is what the era loader did on every load -- it is how a
    binary compiled for one MUDDLE ran on the next.  Locations are 1-based;
    after [squoze][value,,loc1] further locations come packed two per word,
    zero-terminated.  Unknown symbols are left untouched (their sites keep
    the dumped addresses)."""
    _no_emulator("apply_fixups -- an NBIN's binary portions")
    from .subrs.nlibdb import _squoze_table

    tab = _squoze_table(interp)
    ws = fixups.items
    if not ws:
        return
    k = 1  # ws[0] is the dumped release
    n = len(ws)
    while k + 1 < n:
        sq = ws[k].value & W36
        vl = ws[k + 1].value & W36
        old, loc1 = vl >> 18, vl & W18
        k += 2
        locs = [loc1]
        while k < n:
            w = ws[k].value & W36
            k += 1
            if w == 0:
                break
            if w >> 18:
                locs.append(w >> 18)
            if w & W18:
                locs.append(w & W18)
            else:
                break
        new = tab.get(sq & ((1 << 32) - 1))
        if new is None or new == old:
            continue
        delta = new - old
        for loc in locs:
            if 1 <= loc <= code.length():
                cw = code.nth(loc).value & W36
                patched = (cw & ~W18 & W36) | ((cw + delta) & W18)
                code.set(loc, T.Fix(patched - (1 << 36) if patched & (1 << 35) else patched))
