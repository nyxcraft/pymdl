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
INTERNAL-ENTRYs."""
from __future__ import annotations

import os

from . import types as T
from .env import MDLError
from .subrs.spec_subrs import _BUILTIN_PRIMTYPE

W36 = (1 << 36) - 1
W18 = (1 << 18) - 1

# MDL runtime accumulators (octal), from the OP package's definitions
AC_A, AC_B, AC_C, AC_D, AC_E = 0o01, 0o02, 0o03, 0o04, 0o05
AC_AB, AC_TB, AC_TP = 0o11, 0o12, 0o13
AC_FRM = 0o14                           # the compiled FRAME register: BTB;OPHACK's
                                        # own table names AC 14 octal FRM (and
                                        # FRM* = 600000000, its AC field), which
                                        # is what FMPOPJ/NFPOPJ unwind
AC_M, AC_R, AC_P = 0o15, 0o16, 0o17     # R: the RSUBR reference-vector base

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


def _sgn(w):
    w &= W36
    return w - (1 << 36) if w & (1 << 35) else w


def _word(v):
    return v & W36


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


class Machine:
    def __init__(self, services=None, budget=5_000_000):
        self.ac = [0] * 16
        self.core = {}                 # addr -> 36-bit word
        self.pc = 0
        self.services = services or {}  # addr -> fn(machine)
        self.uuo = None                # fn(machine, op, ac, e) for opcodes 1-77
        self.breaks = None             # set of PC breakpoints (the mini-DDT's)
        self.on_break = None           # fn(machine) -- the DDT stop
        self._bp_skip = None           # resume past a just-hit breakpoint
        self.budget = budget
        self.steps = 0
        self._wr_journal = None        # armed per outermost entry: addresses
                                       # written while compiled code can run,
                                       # so the exit reflect touches only them
        # ITS paging, as far as CORBLK exposes it (see _its_corblk).  Empty
        # for every run that never maps a page, which is nearly all of them --
        # the truth test below costs one dict lookup and keeps rd/wr flat.
        self.pagemap = {}              # page -> the page it is mapped ONTO
        self.shared = set()            # pages a CORBLK made shared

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
    def ea(self, i, x, y):
        while True:
            e = (y + (self.rd(x) if x else 0)) & W18
            if not i:
                return e
            w = self.rd(e)
            i = (w >> 22) & 1
            x = (w >> 18) & 0o17
            y = w & W18

    # -- stacks (both-halves increment, the AOBJN-counter convention) -------
    def _push(self, sp_ac, w):
        sp = _word(self.ac[sp_ac] + 0o000001000001)
        self.ac[sp_ac] = sp
        self.wr(sp & W18, w)

    def _pop(self, sp_ac):
        sp = self.ac[sp_ac]
        w = self.rd(sp & W18)
        self.ac[sp_ac] = _word(sp - 0o000001000001)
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
                    elif self._bp_skip is not None and \
                            self.pc != self._bp_skip:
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
        e = self.ea((w >> 22) & 1, (w >> 18) & 0o17, w & W18)
        self.exec_op(op, ac, e)

    # -- instruction dispatch -------------------------------------------------
    def exec_op(self, op, ac, e):
        A = self.ac

        # full-word move class: 200-217 (MOVE/MOVS/MOVN/MOVM x -/I/M/S).
        # Basic/immediate transform C(E)/0,,E into AC; to-memory (M) writes
        # the transform of C(AC); self (S) transforms C(E) in place.
        if 0o200 <= op <= 0o217:
            fam, var = (op >> 2) & 3, op & 3

            def _xf(w):
                if fam == 1:
                    return _swap(w)
                if fam == 2:
                    return _word(-_sgn(w))
                if fam == 3:
                    return _word(abs(_sgn(w)))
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
        if 0o500 <= op <= 0o577:
            n = op - 0o500
            dest_right = bool(n & 0o40)
            src_right = dest_right ^ bool(n & 0o04)
            mode = (n >> 3) & 3
            var = n & 3
            if var == 2:                       # to-memory: source is AC
                srcw, dst = A[ac], self.rd(e)
            elif var == 1:                     # immediate: source word 0,,E
                srcw, dst = e & W18, A[ac]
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
        if 0o400 <= op <= 0o477:
            fn, var = (op - 0o400) >> 2, op & 3
            a = A[ac]
            m = (e & W18) if var == 1 else self.rd(e)
            na, nm = ~a & W36, ~m & W36
            r = 0
            if fn & 1:
                r |= a & m                     # AND is fn 1
            if fn & 2:
                r |= na & m                    # ANDCA is fn 2
            if fn & 4:
                r |= a & nm                    # ANDCM is fn 4
            if fn & 8:
                r |= na & nm                   # ANDCB is fn 8
            if var in (0, 1):
                A[ac] = r
            elif var == 2:
                self.wr(e, r)
            else:
                self.wr(e, r)
                if ac:
                    A[ac] = r
            return

        # test class: 600-677
        if 0o600 <= op <= 0o677:
            n = op - 0o600
            left = bool(n & 1)
            memsrc = bool(n & 0o10)
            skipmode = (n >> 1) & 3
            modify = (n >> 4) & 3
            if memsrc:
                mask = self.rd(e)
                if left:                       # S: swapped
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
            if (skipmode == 1 and masked == 0) or skipmode == 2 \
                    or (skipmode == 3 and masked != 0):
                self.pc = (self.pc + 1) & W18
            return

        # arithmetic
        if 0o270 <= op <= 0o273:               # ADD/ADDI/ADDM/ADDB
            m = (e & W18) if op == 0o271 else self.rd(e)
            r = _word(A[ac] + m)
            if op in (0o270, 0o271):
                A[ac] = r
            elif op == 0o272:
                self.wr(e, r)
            else:
                self.wr(e, r); A[ac] = r
            return
        if 0o274 <= op <= 0o277:               # SUB/SUBI/SUBM/SUBB
            m = (e & W18) if op == 0o275 else self.rd(e)
            if op == 0o276:                    # SUBM: C(E) <- C(AC) - C(E)
                self.wr(e, _word(A[ac] - self.rd(e)))
                return
            r = _word(A[ac] - m)
            if op == 0o277:
                self.wr(e, r)
            A[ac] = r
            return
        if 0o220 <= op <= 0o223:               # IMUL/IMULI/IMULM/IMULB
            m = _sgn(e & W18) if op == 0o221 else _sgn(self.rd(e))
            r = _word(_sgn(A[ac]) * m)
            if op in (0o220, 0o221):
                A[ac] = r
            elif op == 0o222:
                self.wr(e, r)
            else:
                self.wr(e, r); A[ac] = r
            return
        if 0o230 <= op <= 0o233:               # IDIV/IDIVI/IDIVM/IDIVB
            m = _sgn(e & W18) if op == 0o231 else _sgn(self.rd(e))
            if m == 0:
                raise MDLError("PDP-10 division by zero (PC=%o)" % self.pc)
            a = _sgn(A[ac])
            q = abs(a) // abs(m)               # truncate toward zero
            if (a < 0) != (m < 0):
                q = -q
            r = a - q * m
            if op in (0o230, 0o231):
                A[ac] = _word(q); A[(ac + 1) & 0o17] = _word(r)
            elif op == 0o232:
                self.wr(e, _word(q))
            else:
                self.wr(e, _word(q)); A[ac] = _word(q); A[(ac + 1) & 0o17] = _word(r)
            return

        if op == 0o243:                        # JFFO
            a = A[ac]
            if a == 0:
                A[(ac + 1) & 0o17] = 0
            else:
                A[(ac + 1) & 0o17] = 35 - a.bit_length() + 1
                self.jump(e)
            return

        # shifts / rotates (E is a signed 18-bit count, mod 256 like the KA)
        if op in (0o240, 0o241, 0o242):
            cnt = e - (1 << 18) if e & 0o400000 else e
            a = A[ac]
            if op == 0o241:                    # ROT (cyclic: count mod 36)
                c = cnt % 36
                A[ac] = ((a << c) | (a >> (36 - c))) & W36 if c else a
            elif op == 0o242:                  # LSH
                cnt = max(-72, min(72, cnt))
                A[ac] = _word(a << cnt) if cnt >= 0 else (a >> -cnt)
            else:                              # ASH (arithmetic, sign held)
                cnt = max(-72, min(72, cnt))
                s = _sgn(a)
                A[ac] = _word(s * (1 << cnt)) if cnt >= 0 else _word(s >> -cnt)
            return

        # compares / skips / jumps-with-count
        if 0o300 <= op <= 0o317:               # CAI-- / CAM--
            m = (e & W18) if op <= 0o307 else self.rd(e)
            self._skip_if(op & 7, _sgn(A[ac]) - _sgn(m))
            return
        if 0o330 <= op <= 0o337:               # SKIP--
            m = self.rd(e)
            if ac:
                A[ac] = m
            self._skip_if(op & 7, _sgn(m))
            return
        if 0o340 <= op <= 0o347:               # AOJ--
            A[ac] = _word(A[ac] + 1)
            self._jump_if(op & 7, _sgn(A[ac]), e)
            return
        if 0o360 <= op <= 0o367:               # SOJ--
            A[ac] = _word(A[ac] - 1)
            self._jump_if(op & 7, _sgn(A[ac]), e)
            return
        if 0o350 <= op <= 0o357:               # AOS--
            m = _word(self.rd(e) + 1)
            self.wr(e, m)
            if ac:
                A[ac] = m
            self._skip_if(op & 7, _sgn(m))
            return
        if 0o370 <= op <= 0o377:               # SOS--
            m = _word(self.rd(e) - 1)
            self.wr(e, m)
            if ac:
                A[ac] = m
            self._skip_if(op & 7, _sgn(m))
            return
        if 0o320 <= op <= 0o327:               # JUMP--
            self._jump_if(op & 7, _sgn(A[ac]), e)
            return

        if op == 0o252:                        # AOBJP
            A[ac] = _word(A[ac] + 0o000001000001)
            if not A[ac] & (1 << 35):
                self.jump(e)
            return
        if op == 0o253:                        # AOBJN
            A[ac] = _word(A[ac] + 0o000001000001)
            if A[ac] & (1 << 35):
                self.jump(e)
            return

        if op == 0o254:                        # JRST (AC bits: 4 = HALT)
            if ac & 4:
                raise Halt("HALT")
            self.jump(e)
            return
        if op == 0o255:                        # JFCL: no flags here -> no-op
            return
        if op == 0o256:                        # XCT
            save = self.pc
            w = self.rd(e)
            self.pc = save
            self.exec_op((w >> 27) & 0o777, (w >> 23) & 0o17,
                         self.ea((w >> 22) & 1, (w >> 18) & 0o17, w & W18))
            return
        if op == 0o260:                        # PUSHJ
            self._push(ac, self.pc & W18)
            self.jump(e)
            return
        if op == 0o261:                        # PUSH
            self._push(ac, self.rd(e))
            return
        if op == 0o262:                        # POP
            self.wr(e, self._pop(ac))
            return
        if op == 0o263:                        # POPJ
            self.jump(self._pop(ac) & W18)
            return
        if op == 0o265:                        # JSP
            A[ac] = self.pc & W18
            self.jump(e)
            return

        # byte instructions
        if op == 0o133:                        # IBP
            self.wr(e, self._bp_incr(self.rd(e)))
            return
        if op == 0o134:                        # ILDB
            bp = self._bp_incr(self.rd(e))
            self.wr(e, bp)
            A[ac] = self._bp_load(bp)
            return
        if op == 0o135:                        # LDB
            A[ac] = self._bp_load(self.rd(e))
            return
        if op == 0o136:                        # IDPB
            bp = self._bp_incr(self.rd(e))
            self.wr(e, bp)
            self._bp_deposit(bp, A[ac])
            return
        if op == 0o137:                        # DPB
            self._bp_deposit(self.rd(e), A[ac])
            return

        if op == 0o250:                        # EXCH
            A[ac], m = self.rd(e), A[ac]
            self.wr(e, m)
            return
        if op == 0o251:                        # BLT
            src, dst = A[ac] >> 18, A[ac] & W18
            while True:
                self.wr(dst, self.rd(src))
                if dst >= e:
                    break
                src, dst = (src + 1) & W18, (dst + 1) & W18
            return

        if 0o001 <= op <= 0o077 and self.uuo is not None:
            # the MDL UUOs (MCALL and friends) -- dispatched by the bridge
            self.uuo(self, op, ac, e)
            return

        raise UnimplementedInstruction(op, (self.pc - 1) & W18)

    def _skip_if(self, cond, diff):
        # cond: 0 never, 1 <, 2 =, 3 <=, 4 always, 5 >=, 6 !=, 7 >
        if ((cond == 1 and diff < 0) or (cond == 2 and diff == 0)
                or (cond == 3 and diff <= 0) or cond == 4
                or (cond == 5 and diff >= 0) or (cond == 6 and diff != 0)
                or (cond == 7 and diff > 0)):
            self.pc = (self.pc + 1) & W18

    def _jump_if(self, cond, val, e):
        if ((cond == 1 and val < 0) or (cond == 2 and val == 0)
                or (cond == 3 and val <= 0) or cond == 4
                or (cond == 5 and val >= 0) or (cond == 6 and val != 0)
                or (cond == 7 and val > 0)):
            self.jump(e)


# ---------------------------------------------------------------------------
# The MDL bridge: marshal pymdl objects into the machine, run, unmarshal.
# ---------------------------------------------------------------------------

# type codes (muddle.mcr324's TYPMAK census; see subrs/nlibdb.py)
TFIX, TCHSTR, TATOM, TWORD, TFALSE, TFLOAT = 1, 38, 39, 56, 17, 2

_CODE_BASE = 0o040000                   # code REGION base: blocks load once
                                        # at stable bases growing upward from
                                        # here (a PURVEC analogue); the region
                                        # runs to _DATA_BASE
_P_BASE = 0o002000
_TP_BASE = 0o006000
_DATA_BASE = 0o440000                   # marshal heap: above the code region,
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
_GCTOP = 0o677000                       # the heap's FRETOP: the last address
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
_STORE_GEN = {}                         # id(store) -> generation at last mutation
_STORE_GEN_N = [0]
_TRACK_STORES = [False]                 # armed at first machine build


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
_CHRDON_SVC = 0o004773                  # STRING-walk row (eval.mcr111:1810)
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
        self.free = _DATA_BASE
        self.handles = {}              # id(obj) -> handle address
        self.uvecs = []                # (addr, n, uvector) regions
        self.vecs = []                 # (addr, n, vector) pair regions
        m._objects = {}                # handle address -> pymdl object
        m._list_cells = {}             # cell address -> (list obj, index)
        self.glotop = {}               # (name, oblist) -> slot offset
        self.glotop_base = None        # the cell region, alloc'd on first RGLOC
        m._cell_w0 = {}                # cell address -> the [type,,next] we wrote
        m._marshal = self
        self.owner = {}                # cell addr -> ("glo", key) | ("vec", i)
                                       # | ("uvec", i): the reflect's reverse map
        self.vec_gen = []              # parallel to vecs: store generation at
                                       # last render (refresh skips unmoved)
        self.pending_links = {}        # ATOM key -> handle addr whose oblist
                                       # link is still zero (swept, not scanned)
        T._Seq._mut_hook = _touch_store
        _TRACK_STORES[0] = True

    def alloc(self, n):
        a = self.free
        self.free += n
        if self.free > _GCTOP:
            # the marshal heap runs [_DATA_BASE, _GCTOP) -- FRETOP, exactly
            # the boundary the era's GC defended.  Crossing it silently
            # trampled the $T cells at 0o700000 (a compile run's boundary
            # refreshes re-marshalled the big tables until the bump pointer
            # walked into them); fail the way the era fails, loudly.
            raise MDLError("PDP-10 bridge: marshal heap exhausted (FRETOP)")
        return a

    def pair(self, obj):
        """The (type-word, value-word) pair for an MDL object.  Objects the
        machine has no word rendering for become HANDLES: an allocated
        address memoized both ways, so a value that merely flows through
        registers/stack and back into interpreter services keeps identity."""
        if getattr(obj, "type_name", None) == "PCODE":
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
        if isinstance(obj, T.String):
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
                for j, ch in enumerate(s[5 * k:5 * k + 5]):
                    w |= (ord(ch) & 0x7F) << _SH[j]
                self.m.wr(addr + k, w)
            # 440700,,addr: "before the first byte of word addr" -- the first
            # ILDB steps P to 29 and reads char 0 from addr itself (mdlsave's
            # decode convention, run in reverse)
            bp = (0o44 << 30) | (0o07 << 24) | (addr & W18)
            return (TCHSTR << 18) | len(s), bp
        if isinstance(obj, T.Atom) and (
                getattr(obj, "_frame", None) is not None
                or getattr(obj, "_activation", None) is not None
                or getattr(obj, "_env_frame", None) is not None):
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
        if isinstance(obj, T.Atom):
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
                    for j, ch in enumerate(obj.name[5 * k:5 * k + 5]):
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
        if isinstance(obj, T.Vector) and (
                obj.type_name in ("VECTOR", "TUPLE", "CHANNEL")
                or (getattr(obj, "primtype", None) == "VECTOR"
                    and getattr(self.m, "_deep", False))):
            # NEWTYPE vectors get the real layout only under _deep_newtypes
            # (the fbin configuration, where compiled code reads their slots
            # directly -- round 82).  Rendering every node graph per call is
            # prohibitive for configurations that never read the slots; the
            # durable answer is a persistent machine with a shared heap, the
            # era's own model, recorded as the next architectural step.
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
                tcode = (sess3.get(tn3) or _TMC3.get(tn3)
                         or _TYPE_CODES.get(tn3) or 21)
            return (tcode << 18), _word((-2 * n) << 18) | addr
        if isinstance(obj, T._Seq) and obj.primtype == "LIST":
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
            code = (sess2.get(obj.type_name) or _TMC2.get(obj.type_name)
                    or _TYPE_CODES.get(obj.type_name) or 11)   # TLIST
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
                naddr = (self.handles.get(id(node))
                         if (node is not None and node is not obj) else None)
                if naddr is not None:       # tail already rendered: link it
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
                    self.m.wr(here, (18 << 18))                # TDEFER
                    self.m.wr(here + 1, blk)
                else:
                    self.m.wr(here, (tw & ~W18 & W36))
                    self.m.wr(here + 1, vw)
                self.m._list_cells[here] = (obj, k)
                self.m._cell_w0[here] = self.m.rd(here)   # to detect splices
                prev = here
                nxt_node = node._rest() if hasattr(node, "_rest") else None
                node = nxt_node
            self.handles[key] = head_addr
            return (code << 18), head_addr
        if isinstance(obj, T.Uvector) and obj.type_name == "UVECTOR":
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
                addr = self.alloc(max(1, n) + 1)   # +1: the UTYPE dope word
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
                self.uvecs.append((addr, n, obj))   # write-back only for words
                ui = len(self.uvecs) - 1
                for a in range(addr, addr + n):
                    self.owner[a] = ("uvec", ui)
            return (19 << 18), _word((-n << 18)) | addr        # TUVEC
        if isinstance(obj, T.Fix) and (
                obj.type_name in ("FIX", "WORD")
                or _BUILTIN_PRIMTYPE.get(obj.type_name) == "WORD"
                or obj.type_name in _newtype_words(self.m)):
            # ANY object of PRIMTYPE WORD marshals as its own word, never as a
            # handle: compiled code reads such a constant for its VALUE.
            # BOPHAC's OPCS ends MOVSI A,@13(R) -- indirect through its
            # %<TYPE-C OPCODE WORD> reference item -- so that item's value word
            # has to BE the type code, not the address of a handle.
            if obj.type_name == "FIX":
                code = TFIX
            else:
                code = (_TYPE_CODES.get(obj.type_name)
                        or _newtype_words(self.m).get(obj.type_name) or TWORD)
            return code << 18, _word(obj.value)
        if isinstance(obj, T.Float):
            return TFLOAT << 18, T.float_to_word(obj.value)
        if isinstance(obj, T.Character):
            # TCHRS: the character's own code in the value word.  Compiled code
            # compares it against literals -- BOPHAC's OPCS classifies what
            # CNXTC1 hands back with CAIN B,50 / CAIG B,132 and only consumes
            # (CREDC1) when it is a name character.  A handle here makes every
            # such test read an address.
            return (3 << 18), _word(ord(obj.ch) if hasattr(obj, "ch")
                                    else ord(str(obj)[-1]))
        if isinstance(obj, T.Locative) and obj.type_name == "LOCR" \
                and obj.kind == "dict":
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
                off = 2 * len(self.glotop) + 2
                self.glotop[key] = off
                self.owner[self.glotop_base + off] = ("glo", key)
                self.owner[self.glotop_base + off + 1] = ("glo", key)
                cur = obj.container.get(key)
                tw, vw = self.pair(cur) if cur is not None else (0, 0)
                self.m.wr(self.glotop_base + off, tw)
                self.m.wr(self.glotop_base + off + 1, vw)
            return (40 << 18), off                     # TLOCD,,slot-offset
        if isinstance(obj, (T.Subr, T.Fsubr)):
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
                block = self.alloc(2)          # [name-link][the SUBR itself]
                addr = block + 1
                self.handles[key] = addr
                self.m._objects[addr] = obj
                cell = self.alloc(1)
                self.m.wr(cell, self.pair(T.Atom(obj.name, None))[1])
                self.m.wr(block, cell)
            return (5 if isinstance(obj, T.Subr) else 6) << 18, addr
        # the object's OWN type first, its PRIMTYPE only as a fallback: a
        # CHANNEL is TCHAN (22), not the TVEC (21) of its PRIMTYPE, and
        # compiled code dispatches on the type word it is handed (BOPHAC's
        # OPCS reads .INCHAN and calls CNXTC1 with that pair).  A NEWTYPE
        # whose code the session KNOWS (seeded from era evidence, e.g.
        # pcomp.55save's AC=103/DATUM=104) marshals with that code -- era
        # pure code CAIEs against exactly it.
        tn = getattr(obj, "type_name", None)
        sess = getattr(getattr(self.m, "_interp", None), "_type_codes", None)
        code = ((sess.get(tn) if sess else None)
                or _TYPE_CODES.get(tn)) or \
            _TYPE_CODES.get(getattr(obj, "primtype", None), 0)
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


# MCALL entry-name -> the pymdl SUBR it is (witnessed in era code:
# FOPEN/FCLOSE are the OPEN/CLOSE SUBR entries, EVECTO/EUVECT the
# evaluated VECTOR/UVECTOR builders; unknown names error loudly)
_MCALL_SUBRS = {"FOPEN": "OPEN", "FCLOSE": "CLOSE", "PARSE": "PARSE",
                "EQUAL": "=?", "NEQUAL": "N=?", "GUNASS": "GUNASSIGN",
                "EVAL": "EVAL", "LIST": "LIST", "EVECTO": "VECTOR",
                "EUVECT": "UVECTOR", "FREAD": "READ", "FPRINT": "PRINT",
                "ERROR%": "ERROR", "UVECTO": "UVECTOR",
                # round 85: the six unresolved MCALL names from the round-84
                # census.  Each is the six-char SQUOZE of its SUBR's atom --
                # except MRETUR, which is the assembly LABEL: eval.mcr111:3105
                # MFUNCTION MRETUR,SUBR,[RETURN]
                "APPLIC": "APPLICABLE?", "PRIMTY": "PRIMTYPE",
                "PRINTT": "PRINTTYPE", "GETDEC": "GET-DECL",
                "MRETUR": "RETURN", "DISMIS": "DISMISS"}


def _resolve_mcall(interp, nm):
    """The pymdl SUBR an MCALL entry name means: the explicit map first,
    then the symbol's own name (most SUBR entries are named after their
    SUBR: LVAL, MAX, LOOKUP...), then the C-prefixed arithmetic entries
    (CEXP -> EXP)."""
    t = _MCALL_SUBRS.get(nm)
    if t is not None:
        return t
    for cand in (nm, nm[1:] if nm.startswith("C") else None):
        if not cand:
            continue
        v = interp.gvals.get((cand, None))
        if v is not None and getattr(v, "type_name", None) in ("SUBR", "FSUBR"):
            return cand
    return None


# TYPMAK codes for handle marshalling (primtype/type -> code)
_TYPE_CODES = {"LIST": 11, "FORM": 12, "VECTOR": 21, "UVECTOR": 19,
               "ATOM": TATOM, "CHANNEL": 22, "OBLIST": 20, "TEMPLATE": 21}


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


# .CALL argument-word flags, its/src/sysen2/name.559: CIMM==1000,,0
# CRET==2000,,0 CERR==3000,,0 CTL==4000,,0 CTLI==5000,,0
_ITS_FLD = 0o7000           # the field those five names live in
_ITS_CIMM = 0o1000          # the RIGHT half IS the value
_ITS_CRET = 0o2000          # deliver the result here
_ITS_CERR = 0o3000          # deliver the error code here
_ITS_CTL = 0o4000           # control bits, fetched
_ITS_CTLI = 0o5000          # control bits, immediate
_ITS_LAST = 0o400000        # last argument word

# IOT per-transfer control bits for terminals (_calls.127, "ITS TTY"), in the
# n.m notation: group n of nine bits, bit m within it, counting from the
# right.  The same bit means different things by DIRECTION.
_TJSIO = 0o2000             # 2.2 out: super-image, no padding or cursor work
_TIPEK = 0o20000            # 2.5 in:  peek -- don't remove the char

# OPEN control bits (_calls.127): 1.1 read/write, 1.2 unit/block, 1.3
# ascii/image, and for the DSK device 2.7 %DOWOV, write-over
_OP_WRITE, _OP_BLOCK, _OP_IMAGE = 0o1, 0o2, 0o4
_OP_WOV = 0o100000

# CORBLK, SYSTEM;CORE core.83.  Mode bits -- the caller writes them in the
# RIGHT half and the kernel XORs it into the left before decoding (NCORBL's
# TSC A,CTLBTS(U) / TLC A,(A)), which is why %CB==0,,525252 exists.
_CB_WRT, _CB_RED, _CB_NDW = 0o400000, 0o200000, 0o100000
_CB_PUB, _CB_PRV, _CB_NDR = 0o40000, 0o20000, 0o10000
_CB_CPY, _CB_LOK, _CB_ULK = 0o4000, 0o2000, 0o1000

# job specs (core.83); %JSNUL and %JSALL are documented "NOT VALID FOR CORBLK"
_JS_SELF, _JS_TVB, _JS_NUL = -1, -2, -3
_JS_ALL, _JS_NEW, _JS_ABS = -4, -5, -6

ITS_PAGE = 1 << 10          # words per page: the era's own CORE-BLOCK turns a
                            # block number into an address with LSH B,10
ITS_PAGES = 1 << 8          # pages in a user's 18-bit address space

# "Time the system has been up" has no better reading here than the time this
# engine has been up (SSTATU val 5).
import time as _time_mod                                            # noqa: E402
_ENGINE_UP = _time_mod.monotonic()


def _sixbit(w):
    return "".join(chr(((w >> (30 - 6 * k)) & 0o77) + 0o40) for k in range(6)).strip()


class _CallArg:
    """One .CALL argument word, resolved.

    name.559 names the flag field; the kernel's own decoder is NCORBL's
    ``TLNE C,1000 / TLZA C,-1 / UMOVE C,(C)``.  Bit 1000 in the LEFT half
    (CIMM) means the right half IS the value; otherwise the word is an
    ordinary effective-address spec -- indirect bit, index field, address --
    and the value is what that address holds.

    Both shapes are live in the corpus, which is why reading the word itself
    as the value is not good enough: MUDSAV;SUBRAD writes ``CIMM 777777``
    while the MDL CORE-BLOCK RSUBR (MPROG;CORBLK) writes ``1(AB)``, an index
    off the argument-block register.
    """
    __slots__ = ("word", "kind", "addr", "last")

    def __init__(self, mach, word):
        lh = word >> 18
        self.word = word
        self.kind = lh & _ITS_FLD
        self.last = bool(lh & _ITS_LAST)
        self.addr = (None if self.kind == _ITS_CIMM
                     else mach.ea((lh >> 4) & 1, lh & 0o17, word & W18))

    def value(self, mach):
        return self.word & W18 if self.addr is None else mach.rd(self.addr)

    def signed(self, mach):
        """The value as an integer.  An immediate carries 18 bits (the kernel
        reaches it with TLZA C,-1, so -1 arrives as 0,,777777 and is compared
        against %JSELF==,,-1); a fetched word carries all 36."""
        v = self.value(mach)
        if self.addr is None:
            return v - (1 << 18) if v & (1 << 17) else v
        return v - (1 << 36) if v & (1 << 35) else v

    def store(self, mach, w):
        if self.addr is not None:
            mach.wr(self.addr, w)


def _call_args(mach, block):
    """The block's argument words: everything after the header and the SIXBIT
    name, up to and including the one flagged LAST."""
    args = []
    for k in range(2, 20):
        a = _CallArg(mach, mach.rd(block + k))
        args.append(a)
        if a.last:
            break
    return args


def _page_clear(mach, page):
    """Leave nothing at this page: drop its mapping AND its own words.  ITS
    leaves the address unmapped and a reference faults; this machine's core is
    a sparse dict, so an absent word reads as zero.

    Both halves are needed.  Dropping only the mapping would expose whatever
    the page held BEFORE it was aliased, which is neither a deleted page nor
    NCORB5's fresh one.  The page it was mapped ONTO is untouched -- that is
    the other name for the same physical page, and it survives."""
    mach.shared.discard(page)
    mach.pagemap.pop(page, None)
    base = page << 10
    for a in range(base, base + ITS_PAGE):
        mach.core.pop(a, None)


def _chan_wordpos(ch):
    """A channel's access pointer, in WORDS.  pymdl rides word positions on
    the character position at five characters per word -- MYIOT's convention
    (subrs/nlibdb.py), which is the evacuated-text rendering's own."""
    pos = getattr(ch, "_wordpos", None)
    if pos is not None:
        return pos
    return (getattr(ch, "_filepos", 0) or 0) // 5


def _set_chan_wordpos(ch, w):
    if getattr(ch, "_era_store", None) is not None:
        ch._wordpos = w
    else:
        ch._filepos = w * 5
    try:
        from .subrs.io import _sync_access
        _sync_access(ch)                     # slot 17, the access pointer
    except Exception:
        pass


def _map_file_page(mach, dest, store, filepage):
    """Read one page of the FILE into the destination page.  False when that
    page is past end of file (NCORE8's "REACHED EOF, CAN'T INSERT PAGE").

    Read EAGERLY, not held as a reference to the open channel: MDL maps its
    pure library and then CLOSES the channel while the mapping lives on, so
    the words have to be here already.  (%CBCPY, "make a copy -- disk files
    only", is therefore not observably different from a plain map here.)"""
    off = filepage * ITS_PAGE
    if off >= len(store):
        return False
    _page_clear(mach, dest)                  # a new mapping replaces any old
    base = dest << 10
    for k in range(ITS_PAGE):
        i = off + k
        if i >= len(store):
            break
        w = getattr(store[i], "value", 0) & W36
        if w:
            mach.core[base + k] = w
    return True


def _corblk_done(disk, last):
    """"When disk file pages are inserted, the access pointer is left
    pointing after the last word of the last page inserted" (_calls.127,
    arg 4)."""
    if disk is not None and last is not None:
        _set_chan_wordpos(disk, (last + 1) * ITS_PAGE)
    return True


def _its_corblk(mach, args):
    """CORBLK -- map, share or delete a page (SYSTEM;CORE core.83).

    (mode, into-job, into-page, from-job, from-page).  A missing 4th argument
    means the 2nd ("IF NO 4TH ARG, SAME AS 2ND"), a missing 5th the 3rd.  The
    3rd argument's LEFT half, when negative, is a BLOCK count: NCORX repeats
    the mapping with ``ADD C,[1,,1]`` and writes both page numbers back
    through SRN3/SRN4 each pass -- the 5th only if it was given.

    The source may also be a DISK CHANNEL -- "GET N'TH PAGE IN FILE"
    (NCORQ1) -- which is how MDL brings in its pure library.  Those pages are
    read EAGERLY rather than kept as a reference to the open file, because
    MDL closes the channel while the mapping lives on.
    """
    if len(args) < 3:
        return False
    mode = args[0].value(mach)
    flags = ((mode >> 18) ^ (mode & W18)) & W18       # "RH XOR'D INTO LH"
    if flags & _CB_NDW:                               # NCORB9: force write
        flags |= _CB_WRT                              # implies write
    into = args[1].signed(mach)
    src_job = args[3].signed(mach) if len(args) > 3 else into
    if into in (_JS_NUL, _JS_ALL) or src_job in (_JS_NUL, _JS_ALL):
        return False                                  # "NOT VALID FOR CORBLK"
    if into != _JS_SELF:
        raise MDLError("ITS .CALL CORBLK: into %s not bridged"
                       % _js_name(into))
    disk = store = None
    if src_job >= 0:
        # A non-negative source is a CHANNEL number.  _calls.127's error 14
        # is BAD CHANNEL NUMBER for a source that is not one.
        disk = _its_channel(mach, src_job & W18)
        if disk is None:
            return False
        try:
            from .subrs.nlibdb import _db_words
            store = _db_words(disk)
        except Exception:
            return False                              # error 34, WRONG TYPE
    elif src_job not in (_JS_SELF, _JS_NEW):
        raise MDLError("ITS .CALL CORBLK: from %s not bridged"
                       % _js_name(src_job))
    c = args[2].value(mach)
    if len(args) > 4:
        e = args[4].value(mach) & W18
    elif disk is not None:
        # "If source is a disk file, the current access pointer rounded down
        # to a page boundary is the default" (_calls.127 arg 5).
        e = _chan_wordpos(disk) // ITS_PAGE
    else:
        e = c & W18
    last = None                              # the last FILE page inserted
    while True:
        # The destination page must be in range, on BOTH paths: core.83
        # guards the insert (NCORL) and the delete (NCORD) with the same
        # TRNE C,-400 / JRST OPNL33, and _calls.127 lists it as error 33,
        # MEANINGLESS ARGS.
        #
        # The 55 answers <CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1 300> with
        # 307200 -- a success -- and round 40 deleted this check on the
        # strength of that.  That measurement was an APSIM artifact: its
        # CORBLK does `if (p < 0 || p >= C10_NPAGES) break;`, quietly
        # dropping out of the page loop and reporting success where ITS
        # refuses the call.  The kernel is the authority; the oracle here
        # is MDL 55 on a SIMULATED ITS, and the simulation is what differed.
        dest, src = c & W18, e & W18
        if dest >= ITS_PAGES:
            return False
        if flags == 0:                                # NCORB9's JUMPE A,NCORD
            _page_clear(mach, dest)
        elif disk is not None:
            if _map_file_page(mach, dest, store, src):
                last = src
            else:
                # NCORE8/NCORE6: past EOF, the page cannot be inserted.  The
                # request becomes a DELETE -- unless the caller INSISTED on
                # access, in which case it fails (OPNL32, "can't grant
                # access to page", _calls.127 error 32).
                if flags & (_CB_NDR | _CB_NDW | _CB_PUB | _CB_PRV
                            | _CB_LOK | _CB_ULK):
                    return False
                _page_clear(mach, dest)
        elif src_job == _JS_NEW:
            # core.83's three way.  Every address on this core is readable
            # and writable, so a page "exists" always and is read-only never;
            # what is left of the three arms is the one distinction this
            # machine can make.  Shared -> NCORB5's "JUST REPLACE WITH FRESH
            # PAGE"; unshared -> NCORF0, which documents the kernel's own bug
            # that a fresh page is RE-USED IN PLACE, contents and all.
            if dest in mach.shared or dest in mach.pagemap:
                _page_clear(mach, dest)
        elif dest != src:
            mach.pagemap[dest] = mach.pagemap.get(src, src)
            mach.shared.add(dest)
            mach.shared.add(src)
        else:
            # MAPPUR's me->me CORBLK: the page does not move, it becomes
            # SHARED, which is what makes the next %JSNEW replace it.
            if flags & _CB_RED:
                mach.shared.add(dest)
        if not c & (1 << 35):                # NCORX's JUMPGE C: LH positive,
            return _corblk_done(disk, last)  # so not block mode -- done
        c = (c + 0o000001000001) & W36       # ADD C,[1,,1]: count and page
        e = (e + 1) & W36                    # ADDI E,1
        args[2].store(mach, c)
        if len(args) > 4:                    # "REWRITE 5TH ARG ONLY IF GIVEN"
            args[4].store(mach, e)
        if not c & (1 << 35):
            return _corblk_done(disk, last)


def _js_name(spec):
    return {_JS_SELF: "%JSELF", _JS_TVB: "%JSTVB", _JS_NUL: "%JSNUL",
            _JS_ALL: "%JSALL", _JS_NEW: "%JSNEW",
            _JS_ABS: "%JSABS"}.get(spec, "job/channel %d" % spec)


def _its_channel(mach, num):
    """The pymdl CHANNEL whose ITS channel number is `num`.

    A CHANNEL's slot 1 IS that number (ch11.2.1), and pymdl already hands out
    distinct ones -- OUTCHAN 1, INCHAN 2, opened files from 8 up -- so the
    lookup is the channel list itself rather than a second registry that
    could drift out of step with it."""
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return None
    chans = list(getattr(interp, "_channels", []))
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            chans.append(interp.gval(nm))
        except Exception:
            pass
    for ch in chans:
        if getattr(ch, "type_name", None) != "CHANNEL":
            continue
        try:
            if int(getattr(ch.nth(1), "value", -1)) == num:
                return ch
        except Exception:
            continue
    return None


def _deliver(mach, args, values):
    """Fill the CRET slots, in order, with the call's return values.

    ITS returns "val 1, val 2, ..." into whichever argument words the caller
    flagged CRET (name.559), so a caller wanting only the first writes only
    one -- which is exactly what MBPROG;HOSTS does with FILLEN, while
    COMBAT;PRIVAT writes three for RFNAME."""
    it = iter(values)
    for a in args:
        if a.kind != _ITS_CRET:
            continue
        try:
            a.store(mach, next(it) & W36)
        except StopIteration:
            return


def _its_fillen(mach, args):
    """FILLEN -- get file length (its/doc/sysdoc/_calls.127):

        arg 1   disk channel number
        val 1   file length in bytes of the size the channel is open in
        val 2   the size of those bytes
        val 3   length in the size it was WRITTEN in
        val 4   the size of those bytes

    pymdl's own FILE-LENGTH already draws val 1's distinction -- WORDS on a
    binary channel, characters rounded up to a multiple of five on a text one
    (11.7.5) -- so this reads it rather than measuring the file a second and
    differently-wrong way.  Vals 3 and 4 repeat 1 and 2, which is what the
    kernel's NFILL2 does when the written size is the current size.
    """
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    if ch is None:
        return False                         # NFILLEN's OPNL34: "NOT A FILE"
    from .subrs.builtins2 import s_file_length
    interp = getattr(mach, "_interp", None)
    try:
        n = int(getattr(s_file_length(interp, [ch]), "value", 0))
    except Exception:
        return False
    mode = ch.nth(2)
    binary = isinstance(mode, T.String) and mode.value.endswith("B")
    bits = 36 if binary else 7
    _deliver(mach, args, [n, bits, n, bits])
    return True


def _date_word(lt):
    """The DSK-format date word, timrts.42's field table: year-1900 at
    177000,,0, month at 740,,0, day at 37,,0, and seconds-since-midnight
    DOUBLED in the right half at 777776, low bit the Daylight Savings bit.

    RQDATE and RFDATE share it -- _calls.127 describes RFDATE's fields
    separately (4.7-4.1 year, 3.9-3.6 month, 3.5-3.1 day, 2.9-1.1 the time in
    half-seconds) and they are the same bits.  Its "year (mod 100.)" wording
    and the kernel's year-1900 cannot be told apart from any date the era
    could produce, and the field is 7 bits, which reaches 2027; the kernel is
    the better authority, so year-1900 it is, for both."""
    lh = ((((lt.tm_year - 1900) & 0o177) << 9) | ((lt.tm_mon & 0o17) << 5)
          | (lt.tm_mday & 0o37))
    secs = lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec
    return ((lh & W18) << 18) | ((secs << 1) & 0o777776)


def _its_iot(mach, args):
    """IOT -- input/output transfer (_calls.127).

        cbits   per-IOT mode bits, device dependent (a CTL/CTLI argument)
        arg 1   channel number; its LEFT half is XOR'd with the control bits
        arg 2   location for the transfer.  "May not be immediate."  "For
                unit mode, this is the word to output from or read into."
        arg 3   (optional) device-independent bits, "not currently used"

    Unit mode moves ONE BYTE of the channel's byte size, right-justified in
    that word: a character on a text channel, a word on a binary one -- the
    distinction FILLEN already draws from the same channel.  (Block mode,
    where arg 2 is an AOBJN pointer to a buffer, is pymdl's MYIOT.)

    Of the terminal control bits only %TJSIO has a referent here: "super-image
    output.  No padding or cursor control is performed", which selects the raw
    emit over the one that renders control characters as ^X (ch11.8).  %TIPEK
    maps onto NEXTCHR.  The rest -- echo mode, line continuation, **MORE**
    processing, activation characters -- describe a real terminal's behaviour
    and are accepted and ignored rather than refused, since ITS applies them
    to the channel and hands back the same transfer either way.
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = 0, []
    for a in args:
        if a.kind == _ITS_CTLI:
            ctl ^= a.word & W18
        elif a.kind == _ITS_CTL:
            ctl ^= a.value(mach) & W18
        elif a.kind != _ITS_CRET:
            plain.append(a)
    if len(plain) < 2:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18                  # "LH XOR'd with control bits"
    loc = plain[1]
    if loc.addr is None:
        return False        # error 33: "The second argument was immediate."
    ch = _its_channel(mach, cw & W18)
    if ch is None:
        return False                         # error 14, BAD CHANNEL NUMBER
    mode = ch.nth(2)
    mode = mode.value if isinstance(mode, T.String) else ""
    out = mode.startswith("PRINT")
    if mode.endswith("B"):                   # 36-bit bytes: one WORD
        try:
            from .subrs.nlibdb import _db_words, _sfix
            store = _db_words(ch)
        except Exception:
            return False
        pos = _chan_wordpos(ch)
        if out:
            while len(store) <= pos:
                store.append(T.Fix(0))
            store[pos] = _sfix(mach.rd(loc.addr))
        else:
            if pos >= len(store):
                return False                 # end of file
            mach.wr(loc.addr, getattr(store[pos], "value", 0) & W36)
        _set_chan_wordpos(ch, pos + 1)
        return True
    if out:                                  # 7-bit bytes: one CHARACTER
        from .subrs.io import _emit
        _emit(interp, chr(mach.rd(loc.addr) & 0o177), ch,
              display=bool(ctl & _TJSIO))
        return True
    from .subrs.io import _read_char
    c = _read_char(interp, [ch, T.False_()], peek=bool(ctl & _TIPEK))
    if not isinstance(c, T.Character):
        return False                         # end of file
    mach.wr(loc.addr, ord(c.ch))
    return True


def _iot_setup(mach, args):
    """The (control bits, positional arguments) an IOT-family call starts
    from: cbits arrive as CTL/CTLI words and the channel's own LEFT half is
    XOR'd in on top ("both before and after the IOT")."""
    ctl, plain = 0, []
    for a in args:
        if a.kind == _ITS_CTLI:
            ctl ^= a.word & W18
        elif a.kind == _ITS_CTL:
            ctl ^= a.value(mach) & W18
        elif a.kind != _ITS_CRET:
            plain.append(a)
    return ctl, plain


def _its_siot(mach, args):
    """SIOT -- byte-string in/out transfer (_calls.127).

        cbits   same as for IOT
        arg 1   I/O channel number
        arg 2   byte pointer to the string ("must not be indexed or indirect")
        arg 3   count of bytes to be transferred
        arg 4   (optional) device-independent special mode bits

    "The second and third arguments are updated as the transfer proceeds.
    If an end of file condition occurs … they may not be fully counted out."
    That write-back is the substance of the call, not a formality: it is how
    the caller learns how much moved.

    The byte SIZE comes from the pointer itself rather than from the channel,
    which is what makes SIOT "notably efficient for … TTY superimage output".
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = _iot_setup(mach, args)
    if len(plain) < 3:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18
    ch = _its_channel(mach, cw & W18)
    if ch is None:
        return False                         # error 14, BAD CHANNEL NUMBER
    bp_arg, n_arg = plain[1], plain[2]
    if bp_arg.addr is None or n_arg.addr is None:
        return False                         # both are UPDATED: both need one
    bp = mach.rd(bp_arg.addr)
    if (bp >> 22) & 1 or (bp >> 18) & 0o17:
        return False                         # "must not be indexed or indirect"
    n = mach.rd(n_arg.addr) & W36
    mode = ch.nth(2)
    mode = mode.value if isinstance(mode, T.String) else ""
    out = mode.startswith("PRINT")
    from .subrs.io import _emit, _read_char
    moved = 0
    while moved < n:
        if out:
            bp = mach._bp_incr(bp)            # ILDB order: step, then load
            _emit(interp, chr(mach._bp_load(bp) & 0o177), ch,
                  display=bool(ctl & _TJSIO))
        else:
            # read BEFORE stepping, so end of file leaves the pointer at the
            # last byte actually deposited rather than one past it
            c = _read_char(interp, [ch, T.False_()], peek=False)
            if not isinstance(c, T.Character):
                break
            bp = mach._bp_incr(bp)
            mach._bp_deposit(bp, ord(c.ch))
        moved += 1
    mach.wr(bp_arg.addr, bp)
    mach.wr(n_arg.addr, (n - moved) & W36)
    return True


def _its_open(mach, args):
    """OPEN -- open a file (_calls.127).

        cbits   1.1 0=read 1=write, 1.2 0=unit 1=block, 1.3 0=ascii 1=image,
                2.7 %DOWOV write-over mode
        arg 1   channel number; its LEFT half is XOR'd with the control bits
        arg 2   left-justified device name
        arg 3   file name 1        arg 4   file name 2
        arg 5   sname; "if not present, defaults to executing job's current
                sname"

    The bits become pymdl's mode STRING: 1.3 is READ vs READB, 1.1 is READ vs
    PRINT, and 2.7 selects the write mode that keeps the existing file rather
    than replacing it.  Unit versus block (1.2) does not change what the file
    IS, only how IOT moves through it, so it does not appear in the string.

    ITS opens on the channel number the CALLER names, where pymdl's own OPEN
    hands out the next free one.  The opened channel's slot 1 is therefore set
    to the requested number -- that is what every later IOT, CLOSE, FILLEN and
    CORBLK looks it up by -- and whatever was on that number is closed first,
    as opening over a live channel would otherwise leave two claiming it.
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = _iot_setup(mach, args)
    if len(plain) < 4:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18
    num = cw & W18
    dev = _sixbit(plain[1].value(mach))
    fn1 = _sixbit(plain[2].value(mach))
    fn2 = _sixbit(plain[3].value(mach))
    if len(plain) > 4:
        sname = _sixbit(plain[4].value(mach))
    else:
        from .subrs.builtins2 import s_sname
        sname = getattr(s_sname(interp, []), "value", "")
    if ctl & _OP_WRITE:
        mode = "PRINTO" if ctl & _OP_WOV else "PRINT"    # %DOWOV keeps the file
    else:
        mode = "READ"
    if ctl & _OP_IMAGE:
        mode += "B"
    old = _its_channel(mach, num)
    if old is not None:
        from .subrs.system import s_close
        try:
            s_close(interp, [old])
        except MDLError:
            return False                     # the TTY is not ours to reopen
    from .subrs.system import s_open
    try:
        ch = s_open(interp, [T.String(mode), T.String(fn1), T.String(fn2),
                             T.String(dev), T.String(sname)])
    except MDLError:
        return False
    if getattr(ch, "type_name", None) != "CHANNEL":
        return False                         # #FALSE: the file did not open
    ch.set(1, T.Fix(num))                    # the channel number ITS was given
    return True


def _its_close(mach, args):
    """CLOSE -- close an input/output channel (_calls.127, arg 1 the channel
    number)."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None:
        return False                         # error 14, BAD CHANNEL NUMBER
    from .subrs.system import s_close
    try:
        s_close(getattr(mach, "_interp", None), [ch])
    except MDLError:
        return False                         # closing the TTY is an error here
    return True


def _its_demsig(mach, args):
    """DEMSIG -- demon signal (_calls.127).

        arg 1   SIXBIT name of the demon to signal
        arg 2   optional: zero => signal once only; positive => signal
                repeatedly every 2*n minutes; negative => load the demon but
                do not signal

    pymdl has no system job to create a demon out of SYS:ATSIGN <name>, but it
    has the registry <DEMSIG> itself answers from, so the two agree by
    construction.  A negative arg 2 asks to LOAD without signalling, which
    here is exactly the "does it exist" question and no signal.
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    name = _sixbit(plain[0].value(mach))
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    if len(plain) > 1 and plain[1].signed(mach) < 0:
        return name in (getattr(interp, "daemons", None) or {})
    from .subrs.system import s_demsig
    return not T.is_false(s_demsig(interp, [T.String(name)]))


def _its_rcpos(mach, args):
    """RCPOS -- read cursor position (ITS TTY, _calls.127).

        arg 1   <TTY> or <JOBDEV>
        val 1   main program area cursor position
        val 2   echo area cursor position

    "the vertical position in the left half and the horizontal position in
    the right half" -- pymdl keeps both on the channel, slot 16 the line on
    the page and slot 14 the column.

    There is no echo area here (it is SCML that sets one up), so a caller
    asking for val 2 gets the failure arm rather than an invented zero, which
    would read as "the echo-area cursor is at home".
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None:
        return False
    if sum(1 for a in args if a.kind == _ITS_CRET) > 1:
        return False                         # val 2: no echo area exists
    try:
        vert = int(getattr(ch.nth(16), "value", 0))
        horiz = int(getattr(ch.nth(14), "value", 0))
    except Exception:
        return False
    _deliver(mach, args, [((vert & W18) << 18) | (horiz & W18)])
    return True


# TTYSTS bits TTYSET "may not alter", _calls.127: %TSFRE 4.9, %TSHDX 4.7,
# %TSLCZ 3.3, %TSCNS 3.1, "nor may the RH" (the controlling job's user index)
_TS_FRE, _TS_HDX, _TS_LCZ, _TS_CNS = 1 << 35, 1 << 33, 1 << 20, 1 << 18
_TS_PROTECTED = _TS_FRE | _TS_HDX | _TS_LCZ | _TS_CNS | W18


def _is_tty(interp, ch):
    """True for the console channels.  TTYGET and friends are documented to
    answer error 34, WRONG TYPE DEVICE, for anything else."""
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            if interp.gval(nm) is ch:
                return True
        except Exception:
            pass
    return False


def _tty_vars(ch):
    """The ITS terminal variables this machine keeps for a console.

    None of the echo, activation and interrupt bits DO anything here -- there
    is no per-character-class terminal behind them.  What the corpus actually
    does with them is MPROG;TTY's TTY-GET / TTY-SET pair, which reads the
    three words into a <UVECTOR [3 <PRIMTYPE WORD>]>, changes some bits and
    writes them back; keeping the words makes that round trip exact, which is
    the observable the era code depends on.

    Screen size is NOT kept here -- that is real, and lives where MDL already
    keeps it, in the channel's own slots 15 and 13.
    """
    v = getattr(ch, "_its_tty", None)
    if v is None:
        v = ch._its_tty = {"ST1": 0, "ST2": 0,
                           "STS": _TS_CNS,       # it is a console, not a device
                           "TCTYP": 0,           # %TNPRT, a printing terminal
                           "TTYCOM": 0}
    return v


def _tty_call(mach, args, want):
    """(interp, channel, positional args) for a TTY call, or None when the
    channel is not a console."""
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return None
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 1:
        return None
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or not _is_tty(interp, ch):
        return None                              # error 34, WRONG TYPE DEVICE
    if sum(1 for a in args if a.kind == _ITS_CRET) > want:
        return None
    return interp, ch, plain


def _its_ttyget(mach, args):
    """TTYGET -- read TTYST1, TTYST2, TTYSTS (ITS TTY, _calls.127).

    Vals 4 and 5 are TTYTYP and TCTYP, of which the document itself says they
    "probably should not be depended upon"; a caller asking for them gets the
    failure arm rather than an answer this machine would be making up."""
    got = _tty_call(mach, args, 3)
    if got is None:
        return False
    _interp, ch, _plain = got
    v = _tty_vars(ch)
    _deliver(mach, args, [v["ST1"], v["ST2"], v["STS"]])
    return True


def _its_ttyset(mach, args):
    """TTYSET -- set TTYST1, TTYST2, TTYSTS (ITS TTY, _calls.127).

    "%TSFRE, %TSHDX, %TSLCZ, and %TSCNS may not be altered, nor may the RH" --
    so those bits of TTYSTS are carried over from the current value rather
    than taken from the caller.  The third word is optional."""
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, ch, plain = got
    if len(plain) < 3:
        return False
    v = _tty_vars(ch)
    v["ST1"] = plain[1].value(mach) & W36
    v["ST2"] = plain[2].value(mach) & W36
    if len(plain) > 3:
        sts = plain[3].value(mach) & W36
        v["STS"] = (sts & ~_TS_PROTECTED & W36) | (v["STS"] & _TS_PROTECTED)
    return True


def _its_cnsget(mach, args):
    """CNSGET -- get console parameters (ITS TTY, _calls.127).

        val 1   vertical screen size      val 2   horizontal screen size
        val 3   TCTYP                     val 4   TTYCOM

    The screen sizes are real: MDL keeps them on the channel itself, slot 15
    lines-per-page and slot 13 line-length, and PAGLNT/LINLNT are the same
    numbers.  TCTYP and TTYCOM are kept for the round trip."""
    got = _tty_call(mach, args, 4)
    if got is None:
        return False
    _interp, ch, _plain = got
    v = _tty_vars(ch)
    try:
        vert = int(getattr(ch.nth(15), "value", 0))
        horiz = int(getattr(ch.nth(13), "value", 0))
    except Exception:
        return False
    _deliver(mach, args, [vert, horiz, v["TCTYP"], v["TTYCOM"]])
    return True


def _its_cnsset(mach, args):
    """CNSSET -- set console parameters (ITS TTY, _calls.127).

        arg 2   vertical screen size (negative => no change)
        arg 3   horizontal screen size (negative => no change)
        arg 4   TCTYP (negative => no change)      arg 5   TTYCOM
    """
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, ch, plain = got
    v = _tty_vars(ch)
    if len(plain) > 1 and plain[1].signed(mach) >= 0:
        ch.set(15, T.Fix(plain[1].signed(mach)))
    if len(plain) > 2 and plain[2].signed(mach) >= 0:
        ch.set(13, T.Fix(plain[2].signed(mach)))
    if len(plain) > 3 and plain[3].signed(mach) >= 0:
        v["TCTYP"] = plain[3].value(mach) & W36
    if len(plain) > 4:
        v["TTYCOM"] = plain[4].value(mach) & W36
    return True


def _its_scml(mach, args):
    """SCML -- set the number of TTY command lines (ITS TTY, _calls.127).

        arg 2   number of command lines; "if zero, no echo area"

    An echo area is a region of a DISPLAY screen.  This terminal is a stream,
    and reports itself as %TNPRT, a printing terminal, so zero -- no echo
    area -- is the truth and succeeds, while a request to set one up takes
    the failure arm.  That is the same answer RCPOS gives when asked for the
    echo-area cursor, and the two would be inconsistent if this one pretended.
    """
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, _ch, plain = got
    if len(plain) < 2:
        return False
    return plain[1].signed(mach) == 0


def _its_pgwrit(mach, args):
    """PGWRIT -- cause a page to be written to disk (_calls.127).

        arg 1   (optional) a <JOB>; "if there is only one argument, it is
                arg 2", and the job defaults to the caller
        arg 2   virtual page number, "a number from 0 to 377"
        cbits   1.1 don't wait; 1.2 unlock the page

    "The disk copy of the specified page is brought up to date."  This core
    has no disk behind it -- there is no swapping and no second copy -- so the
    postcondition holds the moment it is asked for, and the honest answer is
    success without doing anything.  That is not the same as pretending: a
    caller's reason for issuing PGWRIT is to know the page is safe, and here
    it always was.  The page number is still range-checked, since 0-377 is
    documented and out of range means the caller is confused.
    """
    ctl, plain = _iot_setup(mach, args)
    if not plain:
        return False
    page = plain[-1].signed(mach)                # the LAST is always arg 2
    if len(plain) > 1 and plain[0].signed(mach) not in (_JS_SELF,):
        raise MDLError("ITS .CALL PGWRIT: %s not bridged"
                       % _js_name(plain[0].signed(mach)))
    return 0 <= page < ITS_PAGES


def _dump_bit(ch, value=None):
    """A file's DUMP CHECK bit, which the magtape backup system used to track
    what had been written to tape.  Nothing here writes tapes, so the bit is
    per-channel state that reads back what was set; a file this engine just
    made has not been backed up, so it starts 0 -- which is the state the era
    directory listing shows as a "!" before the date."""
    if value is not None:
        ch._its_dumpbit = value & 1
    return getattr(ch, "_its_dumpbit", 0)


def _its_rdmpbt(mach, args):
    """RDMPBT -- read dump bit (_calls.127): "a word, all zero, except with
    the dump check bit for the file in bit 1.1"."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or getattr(ch, "_rpath", None) is None:
        return False                             # not a disk file
    _deliver(mach, args, [_dump_bit(ch)])
    return True


def _its_sdmpbt(mach, args):
    """SDMPBT -- set dump bit (_calls.127): arg 2 is "a word with the new
    value for the dump check bit in bit 1.1"."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 2:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or getattr(ch, "_rpath", None) is None:
        return False
    _dump_bit(ch, plain[1].value(mach))
    return True


def _its_login(mach, args):
    """LOGIN -- log in a job tree (_calls.127).

        arg 1   sixbit name to log in under; " " (0) and "___xxx" (-1 in the
                left half) are illegal
        arg 2   sixbit name of the "terminal" -- "not required for hard-wired
                terminals", which is what this one is
        arg 3   sixbit XUNAME, "normally the same as arg 1", used for
                accounting

    This one has a real referent: the uname and xuname are MDL's own <UNAME>
    and <XUNAME>, so logging in changes what those answer, exactly as it did
    on ITS where LOGIN replaced the initial "___nnn".
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    w = plain[0].value(mach) & W36
    if w == 0 or (w >> 18) == W18:               # " " and "___xxx" are illegal
        return False
    uname = _sixbit(w)
    if not uname:
        return False
    xuname = _sixbit(plain[2].value(mach)) if len(plain) > 2 else uname
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    interp._uname = uname                    # what <UNAME> reads; SETGing the
    interp._xuname = xuname or uname         # atom would clobber the SUBR
    return True


def _demon_status(interp, name):
    st = interp.__dict__.setdefault("_its_demst", {})
    return st.setdefault(name, {"interval": 0, "pending": 0, "next": 0})


def _demon_index(interp, name):
    """A user index for a demon.  ITS numbers jobs; this engine has one job
    and a registry, so the index is the daemon's position in it -- a handle,
    the same kind of thing a channel number is, and stable while it lives."""
    names = sorted(getattr(interp, "daemons", None) or {})
    return names.index(name) + 1 if name in names else None


def _its_rddmst(mach, args):
    """RDDMST -- read demon status (_calls.127).

        arg 1   either the sixbit NAME or the USER INDEX of a demon job
        val 1   if arg 1 was the name, the user index; if the index, the name
        val 2   4.9-3.1 the interval in two-minute ticks, 2.9-1.1 the number
                of requests pending
        val 3   time until the next automatic signal
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    w = plain[0].value(mach) & W36
    names = sorted(getattr(interp, "daemons", None) or {})
    if w >> 18:                                  # a SIXBIT name has a left half
        name = _sixbit(w)
        if name not in names:
            return False
        first = _demon_index(interp, name)
    else:
        idx = w & W18
        if not 1 <= idx <= len(names):
            return False
        name = names[idx - 1]
        first = _sixbit_of(name) or 0
    st = _demon_status(interp, name)
    _deliver(mach, args, [first,
                          ((st["interval"] & W18) << 18) | (st["pending"] & W18),
                          st["next"]])
    return True


def _its_stdmst(mach, args):
    """STDMST -- set demon status (_calls.127).

        arg 2   if NEGATIVE, flush all requests for the demon; otherwise
                4.9-3.1 the interval in two-minute ticks between automatic
                signals, 2.9-1.1 the number of requests pending
        arg 3   time until the next automatic signal (meaningful only when
                the interval is non-zero)
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 2:
        return False
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    w = plain[0].value(mach) & W36
    names = sorted(getattr(interp, "daemons", None) or {})
    if w >> 18:
        name = _sixbit(w)
    else:
        idx = w & W18
        if not 1 <= idx <= len(names):
            return False
        name = names[idx - 1]
    if name not in names:
        return False
    st = _demon_status(interp, name)
    v = plain[1].signed(mach)
    if v < 0:                                    # "flush all requests"
        st["interval"] = st["pending"] = st["next"] = 0
        return True
    st["interval"] = (plain[1].value(mach) >> 18) & W18
    st["pending"] = plain[1].value(mach) & W18
    if len(plain) > 2:
        st["next"] = plain[2].value(mach) & W36
    return True


def _its_sstatu(mach, args):
    """SSTATU -- get system status variables (_calls.127).

        val 1   time until the system goes down, "-1 if the system does not
                intend to go down"                          -> -1, true here
        val 2   non-zero if the system is being debugged     -> 0, true here
        val 3   number of logged-in console-controlled job trees   -> 1
        val 4   sum of parity and nxm memory errors          -> 0, true here
        val 5   time the system has been up, in thirtieths of a second

    The first four are not placeholders: they are what this engine's answers
    genuinely are.  Val 5 is measured from when this engine started, the
    closest true reading of "the system has been up".

    Vals 6-8 are the machine's SIXBIT name (one of AI, ML, MC, MD, MX …), the
    system version number and the number of free job slots.  This is not one
    of those machines and has no job slots, so a caller asking for them gets
    the failure arm rather than an answer picked from a list.
    """
    if sum(1 for a in args if a.kind == _ITS_CRET) > 5:
        return False
    import time as _time
    up = int((_time.monotonic() - _ENGINE_UP) * 30)
    _deliver(mach, args, [(1 << 36) - 1, 0, 1, 0, up])
    return True


def _its_rqdate(mach, args):
    """RQDATE -- the current date and time as the DSK-format word."""
    import time as _time
    _deliver(mach, args, [_date_word(_time.localtime())])
    return True


def _its_rfdate(mach, args):
    """RFDATE -- read file creation date (_calls.127):

        arg 1   disk channel number
        val 1   the creation date of the file, packed as _date_word

    ITS has one date per file; a host filesystem has three, and the closest
    to "creation" that is portable is st_mtime -- st_ctime is inode change on
    Linux, which a mere chmod moves."""
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    path = getattr(ch, "_rpath", None) if ch is not None else None
    if not path:
        return False                         # not a file -> the caller's arm
    import os as _os
    import time as _time
    try:
        st = _os.stat(path)
    except OSError:
        return False
    _deliver(mach, args, [_date_word(_time.localtime(st.st_mtime))])
    return True


def _sixbit_of(s):
    """SIXBIT for an ITS name: six characters, blank-padded.

    None when the string cannot BE one -- longer than six, or holding a
    character outside SIXBIT's printable range (ASCII 40 through 137, so
    lower case is out).  That is not a limitation to work around by
    truncating: a pymdl channel opened on a host path carries the whole path
    in its name slot, and six characters of it would be a plausible-looking
    lie where a failure is the truth."""
    if len(s) > 6:
        return None
    w = 0
    for c in (s + "      ")[:6]:
        v = ord(c) - 0o40
        if not 0 <= v <= 0o77:
            return None
        w = (w << 6) | v
    return w


def _its_rfname(mach, args):
    """RFNAME -- read the name of the file a channel is open to (_calls.127):

        arg 1   <JOB> whose channel should be read (OPTIONAL; self if omitted)
        arg 2   channel number
        arg 3   optional byte pointer to store an ASCIZ filename through
        arg 4   optional maximum number of characters to store
        val 1   fullword SIXBIT name of the DEVICE open on the channel
        val 2   the first file name          val 3   the second
        val 4   the directory name           val 5   the mode it is open in

    pymdl's channel slots 3-6 hold exactly vals 2, 3, 1 and 4 -- an ITS-style
    <OPEN "READ" "FOO" "BAR" "DSK" "MYDIR"> gives them back verbatim.

    Two shapes are refused rather than approximated: the byte-pointer form
    (args 3-4), and any caller wanting val 5, which is an ITS open-mode word
    this machine has no faithful value for.  Both take the failure arm, so
    the caller finds out."""
    inputs = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not inputs:
        return False
    # The job argument is optional and comes FIRST, so tell them apart by
    # shape: a job spec is negative (%JSELF) or carries %JSNUM's 400000,
    # where a channel number is a small non-negative integer.
    first = inputs[0].signed(mach)
    if first < 0 or (first & 0o400000):
        if first != _JS_SELF:
            raise MDLError("ITS .CALL RFNAME: %s not bridged"
                           % _js_name(first))
        inputs = inputs[1:]
    if len(inputs) != 1:
        return False                         # the ASCIZ byte-pointer form
    ch = _its_channel(mach, inputs[0].signed(mach) & W18)
    if ch is None:
        return False
    if sum(1 for a in args if a.kind == _ITS_CRET) > 4:
        return False                         # val 5 is the open mode
    vals = []
    for slot in (5, 3, 4, 6):                # device, name1, name2, directory
        try:
            s = ch.nth(slot)
        except Exception:
            return False
        w = _sixbit_of(s.value if isinstance(s, T.String) else "")
        if w is None:
            return False
        vals.append(w)
    _deliver(mach, args, vals)
    return True


def _its_access(mach, args):
    """ACCESS -- set the file access pointer (_calls.127):

        arg 1   channel number
        arg 2   new access pointer, the number of BYTES from the beginning of
                the file of the next byte to be processed.  "Note that in
                block mode, even ASCII block mode, a byte is always a full
                word" -- which is the distinction pymdl's own ACCESS SUBR
                already draws for an era binary channel.

    Its documented error 14 is BAD CHANNEL NUMBER, so an unknown channel
    fails rather than silently doing nothing."""
    if len(args) < 2:
        return False
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    if ch is None:
        return False
    from .subrs.builtins2 import s_access
    s_access(getattr(mach, "_interp", None),
             [ch, T.Fix(args[1].signed(mach))])
    return True


_ITS_CALLS = {"RQDATE": _its_rqdate, "CORBLK": _its_corblk,
              "FILLEN": _its_fillen, "RFDATE": _its_rfdate,
              "ACCESS": _its_access, "RFNAME": _its_rfname,
              "IOT": _its_iot, "SIOT": _its_siot,
              "CLOSE": _its_close, "DEMSIG": _its_demsig,
              "RCPOS": _its_rcpos, "OPEN": _its_open,
              "TTYGET": _its_ttyget, "TTYSET": _its_ttyset,
              "CNSGET": _its_cnsget, "CNSSET": _its_cnsset,
              "SCML": _its_scml, "PGWRIT": _its_pgwrit,
              "RDMPBT": _its_rdmpbt, "SDMPBT": _its_sdmpbt,
              "LOGIN": _its_login, "RDDMST": _its_rddmst,
              "STDMST": _its_stdmst, "SSTATU": _its_sstatu}



class NoEmulator(Exception):
    """PYMDL_NO_PDP10=1: the PDP-10 emulator is switched off.

    The project's destination is a PURE PYTHON MDL -- the emulator is backward
    compatibility for era-authored artifacts, not the goal.  This
    switch measures how far off that destination we are: with it set, every
    door into the emulator refuses, and whatever still fails is exactly the
    work left.  Off by default; nothing in an ordinary run sets it."""


def _no_emulator(door):
    import os
    if os.environ.get("PYMDL_NO_PDP10"):
        raise NoEmulator("PDP-10 emulator disabled (PYMDL_NO_PDP10): " + door)


def _its_call(mach, block):
    """The ITS .CALL (the OP package's *CALL, opcode 043).

    Block layout: word 0 the header, word 1 the SIXBIT function name, then
    argument words -- see _CallArg for how one resolves.  ITS SKIPS the
    following instruction on success, which is why every call site has its
    failure path immediately after (timrts.42's SYSCAL RQDATE,[CRET A] / JSR
    SYSLOS, and MPROG;CORBLK's *CALL CORE / JRST FAIL).

    Two calls are bridged, RQDATE and CORBLK.  `tools/callscan.py`
    reads the other 23 names the corpus uses out of the binaries themselves;
    each of those still stops with the call NAMED, which is the point -- an
    invented answer would be worse than a stop that says what is missing."""
    name = _sixbit(mach.rd(block + 1))
    fn = _ITS_CALLS.get(name)
    if fn is None:
        raise MDLError("ITS .CALL %s: no OS bridge for this call yet" % name)
    if fn(mach, _call_args(mach, block)):
        mach.pc = (mach.pc + 1) & W18        # ITS skips on success
    return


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


_LIST_FAMILY_NAMES = {11: "LIST", 12: "FORM", 13: "SEGMENT", 14: "FUNCTION",
                      17: "FALSE", 68: "DECL"}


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
            if ec == 18:                        # TDEFER: real pair elsewhere
                items.append(_unmarshal(m, m.rd(w1 & W18), m.rd((w1 & W18) + 1)))
            else:
                items.append(_unmarshal(m, (ec << 18), w1))
            c = w0 & W18
            seen += 1
        if c:                   # cycle or over-long chain: not ours to repair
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
        if c == code and not k.startswith("PRIM:"):
            return k
    from .subrs.spec_subrs import _TYPMAK_CODE as _TMC6
    for k, c in _TMC6.items():
        if c == code:
            return k
    return None


def _unmarshal(m, typeword, value):
    obj = getattr(m, "_objects", {}).get(value)
    if obj is not None:
        if not (isinstance(obj, T._Seq) and obj.primtype == "LIST"
                and not _chain_intact(m, value)):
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
                if want and want != getattr(obj, "type_name", None) \
                        and isinstance(obj, T._Seq):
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
        els = [_unmarshal(m, m.rd(addr2 + 2 * k), m.rd(addr2 + 2 * k + 1))
               for k in range(cnt // 2)]
        return T.Vector(els).chtype("TUPLE")
    if code in (11, 12, 13, 14, 68) or \
            (code == 17 and value):             # list-family: walk the cells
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
            if ec == 18:                        # TDEFER: real pair elsewhere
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
                out.type_name = {13: "SEGMENT", 14: "FUNCTION",
                                 68: "DECL"}[code]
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
    if code == 17:
        return T.False_()
    if code == TATOM:                           # value = AOBJN -(len),,addr
        addr = value & W18
        obj = getattr(m, "_objects", {}).get(addr)
        if obj is not None:
            return obj
        out = []                                # rebuild from the ASCIZ pname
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
    if code == 21:                              # TVEC: AOBJN -(2n),,addr
        n2 = ((1 << 18) - (value >> 18)) & W18
        addr = value & W18
        mar = getattr(m, "_marshal", None)
        if mar is not None:
            for base, size, orig in mar.vecs:
                if base <= addr <= base + 2 * size and \
                        addr - base + n2 <= 2 * size:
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
                    hit.set(k + 1, _unmarshal(m, m.rd(addr + 2 * k),
                                              m.rd(addr + 2 * k + 1)))
                except MDLError:
                    pass
            return hit
        v = T.Vector([_unmarshal(m, m.rd(addr + 2 * k), m.rd(addr + 2 * k + 1))
                      for k in range(npairs)])
        born[addr] = v
        if mar is not None:
            mar.vecs.append((addr, npairs, v))
            mar.vec_gen.append(_vec_reach(v))
            vi = len(mar.vecs) - 1
            for a in range(addr, addr + 2 * npairs):
                mar.owner[a] = ("vec", vi)
            m._objects.setdefault(addr, v)
        return v
    if code == 19:                              # TUVEC: AOBJN -(n),,addr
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
            elif 1 < dope < 0o200 and dope != 56:   # plausible structured
                # uniform type code -- an in-machine AOBJN or stack word in
                # the dope slot (left half -2 etc.) must NOT be treated as
                # a type
                els.append(_unmarshal(m, (dope << 18), w & W18))
            else:
                els.append(T.Fix(_sgn(w)))
        return T.Uvector(els)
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
    if code == 3:                               # TCHRS: a CHARACTER word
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
    if True:
        key = None
        if interp is not None:
            for k2, c in interp.__dict__.get("_type_codes", {}).items():
                if c == code and not k2.startswith("PRIM:"):
                    key = k2
                    break
        if key is None:
            from .subrs.spec_subrs import _TYPMAK_CODE as _TMC4
            for k2, c in _TMC4.items():
                if c == code:
                    key = k2
                    break
        if key is not None:
            from .subrs.spec_subrs import _primtype_of, _BUILTIN_PRIMTYPE
            prim = (_BUILTIN_PRIMTYPE.get(key) if interp is None
                    else _primtype_of(interp, key))
            if prim in ("WORD", "FIX"):
                return T.Fix(value & W36).chtype(key)
            inner = _unmarshal(m, (_TYPE_CODES.get(prim, 0) << 18) |
                               (typeword & W18), value)
            if getattr(inner, "type_name", None) == key:
                return inner          # identity preserved (e.g. an
                                      # RSUBR-ENTRY's _entry_offset)
            return inner.chtype(key)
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
    _no_emulator('execute_pcode -- a purified RSUBR from a SAV database')
    name = getattr(pcode, "_pcode_name", "")
    block = _pure_block(interp, name)
    if block is None:
        raise MDLError("PURE-CODE-NOT-FOUND", T.String(name))
    base = getattr(pcode, "_pcode_offset", 0)
    return execute_rsubr(interp, rsubr, args, code=block,
                         entry=(entry if entry is not None else base),
                         m_base=base)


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
    _no_emulator('_machine_for -- a PDP-10 machine instance')
    m = getattr(interp, "_pdp10_m", None)
    if m is not None:
        return m
    m = Machine(budget=0)
    m._interp = interp                  # the bridge resolves NEWTYPE codes here
    m._bindings = []
    m._bind_marks = []
    m._depth = 0
    m._blocks = {}                      # id(code uvector) -> stable base
    m._block_objs = {}                  # keep those objects alive (id reuse)
    m._code_next = _CODE_BASE
    m._refareas = {}                    # (id(rsubr), id(code)) -> ref-area addr
    m._refobjs = {}
    refbase = [None]                    # the RUNNING rsubr's reference area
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

    def finis(mach):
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
                        st = getattr(mach, "_spec_cells", {}).get(_e[1])
                        if st and _e[0] in st:
                            st.remove(_e[0])
                    interp.unbind(_e[1] if isinstance(_e, tuple) else _e)
                except Exception:
                    pass
        mach.ac[AC_TB] = _word((mach.rd(tb + OTBSAV) & ~W18) | prev)
        tb = prev
        # CONTIN: restore the world from the now-current frame
        mach.ac[AC_TP] = mach.rd(tb + TPSAV)
        mach.ac[AC_P] = mach.rd(tb + PSAV)
        mach.ac[AC_AB] = mach.rd(tb + ABSAV)
        pc = mach.rd(tb + PCSAV)
        if (pc & W18) == syms.get("FINIS", -1):
            raise Halt("FINIS")                 # the bottom frame's sentinel
        tgt = pc & W18
        idx = (pc >> 18) & 0o17                 # 400000+M: index through M
        if idx:
            tgt = (tgt + mach.ac[idx]) & W18
        mach.jump(tgt)

    def mpopj(mach):
        top = mach._pop(AC_P)
        mach.jump(_word(mach.ac[AC_M] - top) & W18)

    def rmcall(mach):
        """RMCALL/NSPOPJ-family: the SUBR-tier return.  The SUBRFYed
        prologue rewrote SUBM M,(P) to either JFCL (raw return address on
        P) or MOVNS (P) (NEGATED return address, the SKIP-RET convention);
        return to the magnitude either way."""
        top = mach._pop(AC_P)
        if top & (1 << 35):
            top = (-top) & W36
        mach.jump(top & W18)

    def _popj_return(mach, result):
        """A PUSHJ-called service returning an MDL value in A/B."""
        tw, vw = mar.pair(result)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def cframe(mach):
        """CFRAME (main.mcr342 FRM1): the FRAME SUBR's internal.  A=0 is
        the no-argument call -- the LERR level's frame, <FRAME> -- else
        (A,B) carries a FRAME/PROCESS/ACTIVATION pair.  Same python as
        the FRAME SUBR; POPJ return.  First witnessed by MUDBUG;FR& NBIN
        (the compiled frame printer)."""
        from .subrs.control import s_frame
        a = _word(mach.ac[AC_A])
        args = [] if not a else [_unmarshal(mach, a, mach.ac[AC_B] & W18)]
        _popj_return(mach, s_frame(interp, args))

    def cargs(mach):
        """CARGS (main.mcr342): the ARGS SUBR's internal -- (A,B) a
        FRAME pair, answer its argument TUPLE."""
        from .subrs.control import s_args
        arg = _unmarshal(mach, _word(mach.ac[AC_A]), mach.ac[AC_B] & W18)
        _popj_return(mach, s_args(interp, [arg]))

    def cfunct(mach):
        """CFUNCT (main.mcr342): the FUNCT SUBR's internal -- (A,B) a
        FRAME pair, answer the ATOM whose application built the frame."""
        from .subrs.control import s_funct
        arg = _unmarshal(mach, _word(mach.ac[AC_A]), mach.ac[AC_B] & W18)
        _popj_return(mach, s_funct(interp, [arg]))

    def cifltz(mach):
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
        res = s_flatsize(interp, [obj, T.Fix(mx), T.Fix(radix)])
        if isinstance(res, T.Fix):
            mach.ac[AC_A] = _word(TFIX << 18)
            mach.ac[AC_B] = _word(res.value)
            mach.jump((ret + 1) & W18)
        else:
            mach.jump(ret)

    def cilval(mach):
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
        cells = getattr(mach, "_spec_cells", {}).get(atom.name)
        if cells:
            b = cells[-1]
            tw = mach.rd(b + 2)
            if ((tw >> 18) & 0o17777) != 7 and tw:
                _popj_return(mach, _unmarshal(mach, tw, mach.rd(b + 3)))
                return
        _popj_return(mach, interp.lval_dynamic(atom.name))

    def cimemq(mach):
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
            r = _apply_subr("MEMQ", [item, struct])
            if not isinstance(r, T.False_):
                found = True
                # the VALUE -- the rest-tail from the match -- goes back
                # in (A,B), exactly as CIMEMB's callers require
                tw2, vw2 = mar.pair(r)
                mach.ac[AC_A] = _word(tw2)
                mach.ac[AC_B] = _word(vw2)
        if not found:
            # era CIMEMQ's not-found JUMPEs to NOM: #FALSE () in (A,B)
            mach.ac[AC_A] = _word(TFALSE << 18)
            mach.ac[AC_B] = 0
        mach.jump(ret + (1 if found else 0))

    def rtfals(mach):
        """RTFALS: load #FALSE () into A/B and return (PUSHJ'd right after
        a skip-return service's not-found path)."""
        mach.ac[AC_A] = TFALSE << 18
        mach.ac[AC_B] = 0
        mach.jump(mach._pop(AC_P) & W18)

    def _cerr(name):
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

    def ciequa(mach):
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
        _skip_return(mach, _apply_subr("=?", [x, y]))

    def _channel_of(mach):
        ch = None
        try:
            ch = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        except MDLError:
            pass
        if getattr(ch, "type_name", None) != "CHANNEL":
            try:
                ch = interp.gval("OUTCHAN")
            except Exception:
                ch = None
        return ch

    def _apply_subr(name, args):
        from . import eval as _ev
        return _ev.apply_evaluated(interp, interp.gval(name), args)

    def _resync(obj):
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
        mar2 = getattr(m, "_marshal", None)
        if mar2 is None or obj is None:
            return
        for i, (base, size, orig) in enumerate(mar2.vecs):
            if orig is not obj:
                continue
            try:
                for k in range(size):
                    tw, vw = mar2.pair(orig.nth(k + 1))
                    m.wr(base + 2 * k, tw)
                    m.wr(base + 2 * k + 1, vw)
                mar2.vec_gen[i] = _vec_reach(orig)
            except Exception:
                pass
            return

    def cicrlf(mach):
        """CICRLF: channel pair in (A,B); print a CRLF on it."""
        ch = _channel_of(mach)
        _apply_subr("CRLF", [ch] if ch is not None else [])
        _resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpch(mach):
        """CPCH: channel pair in (A,B), character CODE in D; print it."""
        ch = _channel_of(mach)
        c = T.Character(chr(mach.ac[AC_D] & 0x7F))
        _apply_subr("PRINC", [c] + ([ch] if ch is not None else []))
        _resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpcstr(mach):
        """CPCSTR: channel pair in (A,B), string pair in (C,D); PRINC it."""
        ch = _channel_of(mach)
        st = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        _apply_subr("PRINC", [st] + ([ch] if ch is not None else []))
        _resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cassq(mach):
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
            cells = getattr(mach, "_spec_cells", {}).get(atom.name)
            if cells:
                b = cells[-1]
                tw = mach.rd(b + 2)
                if ((tw >> 18) & 0o17777) != 7 and tw:
                    mach.ac[AC_A] = _word(tw)
                    mach.ac[AC_B] = _word(mach.rd(b + 3))
                    mach.jump(ret + 1)
                    return
                mach.jump(ret)          # bound but TUNBOU: not assigned
                return
            if interp.assigned_dynamic(atom.name):
                tw, vw = mar.pair(interp.lval_dynamic(atom.name))
                mach.ac[AC_A] = _word(tw)
                mach.ac[AC_B] = _word(vw)
                mach.jump(ret + 1)
                return
        mach.jump(ret)

    def cgassq(mach):
        """CGASSQ: ATOM in B; skip-return with its GVAL in (A,B) when
        globally assigned, plain return when not."""
        ret = mach._pop(AC_P) & W18
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        v = interp.gvals.get((atom.name, atom.oblist)) if isinstance(atom, T.Atom) \
            else None
        if v is None and isinstance(atom, T.Atom):
            v = interp.gvals.get((atom.name, None))
        if v is None:
            mach.jump(ret)
            return
        tw, vw = mar.pair(v)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def ciget(mach):
        """CIGET: item pair (A,B), indicator pair (C,D) -> <GET item ind>
        in (A,B); skip-return on found, FALSE without skip otherwise."""
        ret = mach._pop(AC_P) & W18
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ind = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        r = _apply_subr("GET", [item, ind])
        if isinstance(r, T.False_):
            mach.ac[AC_A] = TFALSE << 18
            mach.ac[AC_B] = 0
            mach.jump(ret)
            return
        tw, vw = mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def ciput(mach):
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
        _apply_subr("PUT", [item, ind, val])
        i = getattr(ind, "index", None) or getattr(ind, "value", None)
        if isinstance(i, int) and i >= 1 and isinstance(item, T._Seq):
            if getattr(item, "primtype", None) == "LIST" \
                    and hasattr(item, "_rest"):
                node = item
                try:
                    for _ in range(i - 1):
                        node = node._rest()
                except Exception:
                    node = None
                ca = mar.handles.get(id(node)) if node is not None else None
                if ca:
                    etw, evw = mar.pair(val)
                    w0 = mach.rd(ca)
                    if etw & W18:                       # TDEFER indirection
                        blk = mar.alloc(2)
                        mach.wr(blk, etw)
                        mach.wr(blk + 1, evw)
                        mach.wr(ca, (18 << 18) | (w0 & W18))
                        mach.wr(ca + 1, blk)
                    else:
                        mach.wr(ca, (etw & ~W18 & W36) | (w0 & W18))
                        mach.wr(ca + 1, evw)
                    mach._cell_w0[ca] = mach.rd(ca)
            else:
                base = mar.handles.get(id(item))
                if base:                               # vector pair region
                    etw, evw = mar.pair(val)
                    mach.wr(base + 2 * (i - 1), _word(etw))
                    mach.wr(base + 2 * (i - 1) + 1, _word(evw))
        mach.jump(mach._pop(AC_P) & W18)

    def cicons(mach):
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
        new = _apply_subr("CONS", [item, old])
        tw, vw = mar.pair(new)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def ciprn1(mach):
        """CIPRN1: channel pair (A,B), object pair (C,D); PRIN1 it."""
        ch = _channel_of(mach)
        obj = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        _apply_subr("PRIN1", [obj] + ([ch] if ch is not None else []))
        mach.jump(mach._pop(AC_P) & W18)

    def ciprnc(mach):
        """CIPRNC: channel pair (A,B), object pair (C,D); PRINC it."""
        ch = _channel_of(mach)
        obj = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        _apply_subr("PRINC", [obj] + ([ch] if ch is not None else []))
        _resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def cpcatm(mach):
        """CPCATM: channel pair (A,B), ATOM value word in D; print its PNAME."""
        ch = _channel_of(mach)
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_D] & W18)
        pn = T.String(atom.name if isinstance(atom, T.Atom) else "?")
        _apply_subr("PRINC", [pn] + ([ch] if ch is not None else []))
        _resync(ch)
        mach.jump(mach._pop(AC_P) & W18)

    def ciset(mach):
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
            raise MDLError("CISET: C is not an ATOM handle (%o)"
                           % (mach.ac[AC_C] & W18))
        _apply_subr("SET", [atom, val])
        cells = getattr(mach, "_spec_cells", {}).get(atom.name)
        if cells:
            tw, vw = mach.ac[AC_A] & W36, mach.ac[AC_B] & W36
            mach.wr(cells[-1] + 2, _word(tw))
            mach.wr(cells[-1] + 3, _word(vw))
        mach.jump(mach._pop(AC_P) & W18)

    def _tp_pairs(mach, n):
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

    def _builder(ctor):
        def fn(mach):
            n = mach.ac[AC_A] & W18
            elems = _tp_pairs(mach, n)
            tw, vw = mar.pair(ctor(elems))
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            mach.jump(mach._pop(AC_P) & W18)
        return fn

    def chkab(mach):
        """CHKAB: JSP E,CHKAB from compiled loops -- revalidates AB after a
        possible GC.  No GC moves anything here; return through E."""
        mach.jump(mach.ac[0o05] & W18)

    def typseg(mach):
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
            dst = syms.get("DSTORE")
            if dst:
                mach.wr(dst, tw & W18)
        else:
            raise MDLError("TYPSEG: unhandled segment kind %d" % code2)
        mach.ac[AC_D] = vw & W36
        mach.ac[0o05] = tw & W36                   # E: saved type word
        mach.jump(mach._pop(AC_P) & W18)

    def listyp(mach):
        """LISTYP: element type of the list cell D points at -- the cell's
        type field, dereferencing a TDEFER indirection -- MOVSI-style in A."""
        d = mach.ac[AC_D] & W18
        w0 = mach.rd(d)
        code2 = (w0 >> 18) & 0o17777
        if code2 == 18:                            # TDEFER: real pair elsewhere
            ptr = mach.rd(d + 1) & W18
            code2 = (mach.rd(ptr) >> 18) & 0o17777
        mach.ac[AC_A] = _word(code2 << 18)
        mach.jump(mach._pop(AC_P) & W18)

    def chrdon(mach):
        """CHRDON (eval.mcr111:1810): the STRING-walk TESTR -- skip-return
        while DSTORE (the remaining count) is nonzero."""
        ret = mach._pop(AC_P) & W18
        dst = syms.get("DSTORE")
        cnt = mach.rd(dst) & W18 if dst else 0
        mach.jump(ret + (1 if cnt else 0))

    def chgt1(mach):
        """1CHGT: MOVE B,D / ILDB B,B -- load the NEXT character (through a
        COPY of the byte pointer; D itself does not advance) as a 7-bit
        code in B."""
        bp = mach._bp_incr(mach.ac[AC_D])
        mach.ac[AC_B] = _word(mach._bp_load(bp) & 0x7F)
        mach.jump(mach._pop(AC_P) & W18)

    def chinc1(mach):
        """1CHINC: IBP D and count DSTORE down."""
        mach.ac[AC_D] = _word(mach._bp_incr(mach.ac[AC_D]))
        dst = syms.get("DSTORE")
        if dst:
            mach.wr(dst, (mach.rd(dst) - 1) & W36)
        mach.jump(mach._pop(AC_P) & W18)

    def utype(mach):
        """UTYPE (eval.mcr111:1833): HLRE A,D / SUBM D,A / GETYP A,(A) -- the
        uniform type lives in the GETYP field of the dope word one past the
        vector's elements, which the marshaller now writes."""
        d = mach.ac[AC_D]
        cnt = _sgn(_word(d) >> 18 << 18) >> 18     # sign-extended left half
        dope = ((d & W18) - cnt) & W18
        code2 = (mach.rd(dope) >> 18) & 0o17777
        mach.ac[AC_A] = _word(code2 << 18)
        mach.jump(mach._pop(AC_P) & W18)

    def citype(mach):
        """CITYPE: the compiled TYPE -- SUBRTY: (,TYPE!- 1 ATOM
        ((,AC-A DONT-CARE))): the TYPE WORD alone arrives in A (B is
        explicitly DONT-CARE), so answer from the code, not the value."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = None
        for k, v in interp.__dict__.get("_type_codes", {}).items():
            if v == code2 and not k.startswith("PRIM:"):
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
        _popj_return(mach, T.Atom(name))

    def seglst(mach):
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
        share = (isinstance(obj, T._Seq) and obj.primtype == "LIST"
                 and not isinstance(obj, T.String))
        if share:
            tail = obj
            extra = 0
        else:
            if isinstance(obj, T.String):
                items = [T.Character(c) for c in obj.value]
            else:
                items = list(getattr(obj, "items", []))
            for el in items:
                tw, vw = mar.pair(el)
                mach._push(AC_TP, _word(tw))
                mach._push(AC_TP, _word(vw))
            tail = T.List([])
            extra = len(items)
        cnt_addr = (mach.ac[AC_P] - 2) & W18
        total = _sgn(mach.rd(cnt_addr)) + extra
        elems = _tp_pairs(mach, max(0, total))
        mach.wr(cnt_addr, _word(-1))
        out = tail
        for el in reversed(elems):
            out = _apply_subr("CONS", [el, out])
        _popj_return(mach, out)

    def cinser(mach):
        """CINSER: the compiled INSERT -- SUBRTY: (,INSERT!- 2 ATOM ()
        ((,AC-A ,AC-B) (OBLIST ,AC-C)) <> |CINSER): the name pair in (A,B),
        the OBLIST's value word alone in C (static type), the ATOM back."""
        nm = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        obl = _unmarshal(mach, (20 << 18), mach.ac[AC_C])
        _popj_return(mach, _apply_subr("INSERT", [nm, obl]))

    def ciuprs(mach):
        """CIUPRS: the compiled UNPARSE entry -- SUBRTY: (,UNPARSE!- 2 STRING
        () ((,AC-A ,AC-B) (FIX ,AC-C)) <> |CIUPRS): the object pair in (A,B),
        an optional radix FIX in C, the STRING pair back in (A,B)."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        args = [obj]
        radix = _sgn(mach.ac[AC_C])
        if radix:
            args.append(T.Fix(radix))
        _popj_return(mach, _apply_subr("UNPARSE", args))

    def cipnam(mach):
        """CIPNAM: the compiled PNAME entry -- SUBRTY declares it
        (,PNAME!- 1 STRING () ((ATOM ,AC-A)) <> |CIPNAM): the ATOM pair
        arrives in (A,B), the STRING pair returns in (A,B)."""
        # ((ATOM ,AC-A)): the VALUE WORD alone arrives in A -- the type is
        # static -- unlike the ((,AC-A ,AC-B)) pair convention elsewhere
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_A])
        if not isinstance(atom, T.Atom):
            raise MDLError("CIPNAM: not an ATOM")
        _popj_return(mach, T.String(atom.name))

    def iblock(mach, elements=False):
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
        base = mach._marshal.alloc(max(1, n + 2)) + 2   # two dope words below
        for k in range(n):
            mach.wr(base + k, 0)
        mach.ac[AC_A] = (21 << 18)                # TVEC
        mach.ac[AC_B] = _word((-n) << 18) | base
        mach.jump(mach._pop(AC_P) & W18)

    def maktu2(mach):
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
        n = _sgn(mach.rd((p - 1) & W18))
        tp = mach.ac[AC_TP] & W18
        elems = []
        for k in range(n):
            base = (tp - 2 * (n - k) + 1) & W18
            elems.append(_unmarshal(mach, mach.rd(base), mach.rd((base + 1) & W18)))
        tup = T.Vector(elems).chtype("TUPLE")
        mach._push(AC_TP, _word((52 << 18) | (2 * n)))   # TINFO,,length
        mach._push(AC_TP, 0)                             # TBTOTP's distance
        tw, vw = mar.pair(tup)
        mach._push(AC_TP, _word(tw))
        mach._push(AC_TP, _word(vw))
        mach.jump(mach._pop(AC_P) & W18)

    def _stack_subr(subr_name):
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
            _popj_return(mach, _apply_subr(subr_name, _tp_pairs(mach, n)))
        return fn

    def _stack_pred(subr_name):
        """The same convention with SUBRTY's predicate flag set -- its sixth
        field T, as on (,MEMQ!- ... T |CIMEMQ) and (,TYPE?!- ANY '<OR ATOM
        FALSE> () STACK T |CTYPEQ).  A predicate SKIP-returns when it is true
        (and leaves the value in A/B); a false answer returns without skipping,
        which is how the caller's JUMPcc reads it."""
        def fn(mach):
            n = mach.ac[AC_A] & W18
            args = _tp_pairs(mach, n)
            ret = mach._pop(AC_P) & W18
            r = _apply_subr(subr_name, args)
            if isinstance(r, T.False_):
                mach.jump(ret)
                return
            tw, vw = mar.pair(r)
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            mach.jump(ret + 1)
        return fn

    # -- round 85: the batchable named entries from the round-84 census.
    # Every convention below is read straight off its COMPIL;SUBRTY line
    # (quoted at each registration), except CSETG (eval.mcr111:2910) and
    # CP1ATM (cprint.mud's IPRINTERS table).

    def _skip_return(mach, r):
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
        tw, vw = mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def _pair_subr(subr_name, nargs=1, pred=False):
        """SUBRTY's AC-pair convention: the first argument's (type,value)
        pair in (A,B), a second one in (C,D); the result in (A,B).  T-flag
        entries (pred) use the skip-return predicate protocol."""
        def fn(mach):
            args = [_unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])]
            if nargs == 2:
                args.append(_unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D]))
            r = _apply_subr(subr_name, args)
            if pred:
                _skip_return(mach, r)
            else:
                _popj_return(mach, r)
        return fn

    def _typc_name(code2):
        """Type NAME for a session or census code -- CITYPE's lookup,
        shared by the typeword-alone entries below."""
        for k, v in interp.__dict__.get("_type_codes", {}).items():
            if v == code2 and not k.startswith("PRIM:"):
                return k
        from .subrs.spec_subrs import _TYPMAK_CODE
        for k, v in _TYPMAK_CODE.items():
            if v == code2:
                return k
        return None

    def cistru(mach):
        """CISTRU: (,STRUCTURED?!- 1 '<OR FALSE ATOM> ()
        ((,AC-A DONT-CARE)) T |CISTRU): the TYPE WORD alone arrives in A --
        structured-ness is a property of the type, answered through
        TYPEPRIM of its name."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = _typc_name(code2)
        if name is None:
            raise MDLError("CISTRU: unknown type code %d" % code2)
        prim = _apply_subr("TYPEPRIM", [T.Atom(name)])
        ok = getattr(prim, "name", None) in (
            "LIST", "VECTOR", "UVECTOR", "STRING", "BYTES", "TUPLE",
            "TEMPLATE")
        _skip_return(mach, T.Atom("T") if ok else T.False_())

    def cptype(mach):
        """CPTYPE: (,PRIMTYPE!- 1 ATOM () ((,AC-A DONT-CARE)) <> |CPTYPE):
        the TYPE WORD alone in A; PRIMTYPE of an object is TYPEPRIM of its
        type's name."""
        code2 = (mach.ac[AC_A] >> 18) & 0o17777
        name = _typc_name(code2)
        if name is None:
            raise MDLError("CPTYPE: unknown type code %d" % code2)
        _popj_return(mach, _apply_subr("TYPEPRIM", [T.Atom(name)]))

    def ctypep(mach):
        """CTYPEP: (,TYPEPRIM!- 1 ATOM () ((ATOM ,AC-B)) <> |CTYPEP): the
        ATOM's value word alone in B."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        _popj_return(mach, _apply_subr("TYPEPRIM", [atom]))

    def cvtype(mach):
        """CVTYPE: (,VALID-TYPE? 1 '<OR FALSE TYPE-C> () ((ATOM ,AC-B)) T
        |CVTYPE): the ATOM's value word alone in B; skip-return."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        _skip_return(mach, _apply_subr("VALID-TYPE?", [atom]))

    def ctypec(mach):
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
        _popj_return(mach, _apply_subr("TYPE-C", args))

    def ciback(mach):
        """CIBACK: (,BACK!- '(1 2) ,PFIRST-ARG (1) ((,AC-A ,AC-B)
        (FIX ,AC-C)) <> |CIBACK): the structure pair in (A,B), the FIX
        value word alone in C (the compiled call loads the 1 default)."""
        obj = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        _popj_return(mach, _apply_subr(
            "BACK", [obj, T.Fix(_sgn(mach.ac[AC_C]))]))

    def cp1atm(mach):
        """CP1ATM: IPRINTERS[5] in cprint.mud -- the PRIN1-of-an-ATOM
        printer.  Channel pair in (A,B), the ATOM's value word in D, like
        its neighbours CPCATM/CPCSTR; returns the object printed."""
        ch = _channel_of(mach)
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_D] & W18)
        _apply_subr("PRIN1", [atom] + ([ch] if ch is not None else []))
        mach.jump(mach._pop(AC_P) & W18)

    def csetg(mach):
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
            _apply_subr("SETG", [atom, val])
            if mar.glotop_base is not None:
                key = (atom.name, getattr(atom, "oblist", None))
                off = mar.glotop.get(key)
                if off is None:
                    off = next((o for (nm, _ob), o in mar.glotop.items()
                                if nm == atom.name), None)
                if off is not None:
                    mach.wr(mar.glotop_base + off, _word(mach.ac[AC_A]))
                    mach.wr(mar.glotop_base + off + 1,
                            _word(mach.ac[AC_B]))
        mach.jump(mach._pop(AC_P) & W18)

    def bframe(mach):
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
        if not mach.rd(_SAVM):                   # SKIPN SAVM / HRLI A,400000+M
            a = _word(((0o400000 | AC_M) << 18) | (a & W18))
        mach.wr(old_tb + PCSAV, a)
        mach.wr(old_tb + TPSAV, mach.ac[AC_TP])
        mach.wr(old_tb + SPSAV, 0)               # no live SP stack here
        old_tb_word = mach.ac[AC_TB]
        mach.ac[AC_TP] = _word(mach.ac[AC_TP] +
                               ((FRAMLN << 18) | FRAMLN))
        new_tb = ((mach.ac[AC_TP] & W18) + 1) & W18
        mach.wr(new_tb + FSAV,
                _word((TCBLK_UNMEASURED << 18) | (mach.ac[AC_R] & W18)))
        mach.wr(new_tb + OTBSAV, old_tb_word)
        mach.wr(new_tb + ABSAV, mach.ac[AC_AB])
        for _o in (SPSAV, PSAV, TPSAV, PCSAV):   # era leaves stale words;
            mach.wr(new_tb + _o, 0)              # zeros are deterministic
        ret = mach._pop(AC_P) & W18              # POP P,A
        mach.wr(old_tb + PSAV, mach.ac[AC_P])
        mach.ac[AC_TB] = _word(((old_tb_word & ~W18) + (1 << 18)) | new_tb)
        if not hasattr(mach, "_bind_marks"):
            mach._bind_marks = []
        mach._bind_marks.append((new_tb, len(mach._bindings)))
        mach.jump(ret)

    def makact(mach):
        """MAKACT (eval.mcr111:1371): MOVEI B,(TB) / MOVSI A,TACT / MOVE
        PVP,PVSTOR+1 / HRRI A,PVLNT*2+1(PVP) / HLL B,OTBSAV(B) -- an
        ACTIVATION pair for the current frame: A = TACT,,process-vector,
        B = time,,TB.  One process runs here, so the process half stays 0;
        a consumer that tries to unmarshal the TACT pair will fail loudly
        at that point, naming the real work."""
        tb = mach.ac[AC_TB] & W18
        mach.ac[AC_A] = _word(43 << 18)          # TACT (census code 43)
        mach.ac[AC_B] = _word((mach.rd(tb + OTBSAV) & ~W18) | tb)
        mach.jump(mach._pop(AC_P) & W18)

    def makenv(mach):
        """MAKENV (eval.mcr111:1378): MOVSI A,TENV / HRRZ B,OTBSAV(TB) /
        JRST MAKAC1 -- an ENVIRONMENT pair for the CALLER's frame: A =
        TENV(42),,process (0 here, as MAKACT), B = time,,previous-TB from
        the caller frame's own OTBSAV.  Witnessed by MUDDLE;DOCTOR NBIN
        (ELIZA) in the corpus sweep."""
        tb = mach.ac[AC_TB] & W18
        prev = mach.rd(tb + OTBSAV) & W18
        mach.ac[AC_A] = _word(42 << 18)          # TENV (census code 42)
        mach.ac[AC_B] = _word((mach.rd(prev + OTBSAV) & ~W18) | prev)
        mach.jump(mach._pop(AC_P) & W18)

    def cchuty(mach):
        """CCHUTY (main.mcr342:1917): the CHUTYPE SUBR's internal -- at
        entry A = the UVECTOR's value word, B = the TYPE ATOM's value word
        (the SUBR's own call site: MOVE A,1(AB) / MOVE B,3(AB) / PUSHJ).
        The python CHUTYPE does the SAT checks and retypes in place; the
        identity-unmarshalled uvector shares storage, so the effect lands.
        Witnessed by LIBRM1;CALTOP FBIN in the corpus sweep."""
        from .subrs.type_ops import s_chutype
        uv = _unmarshal(mach, (19 << 18), _word(mach.ac[AC_A]))  # TUVEC pair
        atom = _unmarshal(mach, (39 << 18), mach.ac[AC_B] & W18)
        s_chutype(interp, [uv, atom])
        mach.jump(mach._pop(AC_P) & W18)

    def cirmv(mach):
        """CIRMV (atomhk.mcr137:533): compiled REMOVE -- (A,B) the
        string-or-atom pair, C the OBLIST value word (IRMV pushes $TOBLS,C
        unconditionally; the atom path ignores it).  Witnessed by
        MUDDLE;DOCTOR NBIN, one stop past MAKENV."""
        from .subrs.oblist import s_remove
        arg = _unmarshal(mach, _word(mach.ac[AC_A]), _word(mach.ac[AC_B]))
        args = [arg]
        if not isinstance(arg, T.Atom):
            args.append(_unmarshal(mach, (20 << 18), _word(mach.ac[AC_C])))
        _popj_return(mach, s_remove(interp, args))

    def atosq(mach):
        """ATOSQ (mudsqu.mcr025:70) -- "GIVEN LOCN OF SUBR RET SQUO NAME ARG
        AND VAL IN E", the reverse of SQUOTA.  It walks the squoze table
        comparing E against each entry's value half; on a hit it returns that
        entry's SQUOZE name in E and SKIP-returns (ATOSQ1's AOS -2(P)), and a
        miss returns without skipping."""
        from .subrs.nlibdb import _squoze_table
        want = mach.ac[0o05] & W18                 # E is AC 5
        hit = next((sq for sq, ad in _squoze_table(interp).items()
                    if (ad & W18) == want), None)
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
                from .subrs.system import s_squoze
                w = s_squoze(interp, [T.String(nm), T.Fix(0), T.Atom("T")])
                v = getattr(w, "value", None)
                if v is not None and v in _squoze_table(interp):
                    hit = v
        ret = mach._pop(AC_P) & W18
        if hit is None:
            mach.jump(ret)
            return
        mach.ac[0o05] = _word(hit)
        mach.jump(ret + 1)

    def ntpalo(mach):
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

    def rcall(mach):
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
            nm = rev.get(tgt, "%o" % tgt)
            raise MDLError("RCALL to unbridged routine %s" % nm)
        mach.wr(_SAVM, mach.ac[AC_M])                     # MOVEM M,SAVM
        p = mach.ac[AC_P] & W18
        mach.wr(p, _word(mach.ac[AC_M] - _sgn(mach.rd(p))))   # SUBM M,(P)
        mach.ac[AC_M] = 0                                 # MOVEI M,0
        mach._push(AC_P, _RMCALL_TAIL)                    # PUSHJ P,@0
        svc(mach)

    def rmcall_tail(mach):
        """RMCALL's second half: restore M and undo the M-relative conversion.
        The callee POPJs here off the word RCALL pushed."""
        mach.ac[AC_M] = mach.rd(_SAVM)                    # MOVE M,SAVM
        mach.wr(_SAVM, 0)                                 # SETZM SAVM
        p = mach.ac[AC_P] & W18
        mach.wr(p, _word(mach.ac[AC_M] - _sgn(mach.rd(p))))   # SUBM M,(P)
        mach.jump(mach._pop(AC_P) & W18)                  # POPJ P,

    def cinth(mach):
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
        if getattr(st, "primtype", None) == "VECTOR" and n >= 1 \
                and cnt and 2 * n <= cnt:
            a2 = (vw & W18) + 2 * (n - 1)
            mach.ac[AC_A] = _word(mach.rd(a2))
            mach.ac[AC_B] = _word(mach.rd(a2 + 1))
            mach.jump(mach._pop(AC_P) & W18)
            return
        r = _apply_subr("NTH", [st, T.Fix(n)])
        tw2, vw2 = mar.pair(r)
        mach.ac[AC_A] = _word(tw2)
        mach.ac[AC_B] = _word(vw2)
        mach.jump(mach._pop(AC_P) & W18)

    def cirest(mach):
        """CIREST (primit.mcr310): same CPTYEE layout as CINTH -- structure
        pair (A,B), count in C."""
        st = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        n = _sgn(mach.ac[AC_C])
        r = _apply_subr("REST", [st, T.Fix(n)])
        tw, vw = mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(mach._pop(AC_P) & W18)

    def citerp(mach):
        """CITERP: channel pair in (A,B); TERPRI on it."""
        ch = _channel_of(mach)
        _apply_subr("TERPRI", [ch] if ch is not None else [])
        mach.jump(mach._pop(AC_P) & W18)

    def cimemb(mach):
        """CIMEMB: like CIMEMQ but structural =? (MEMBER).  The found path
        must ANSWER THE VALUE -- MEMBER's rest-tail from the match -- in
        (A,B) before the skip-return: cup's ALLOCATE:SLOTS does
        <2 <MEMQ .ATM ,TMPLST>> and NTHs whatever the service left there
        (leaving the item pair sent FRM1!-TMP into the NTH)."""
        ret = mach._pop(AC_P) & W18
        item = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        struct = _unmarshal(mach, mach.ac[AC_C], mach.ac[AC_D])
        r = _apply_subr("MEMBER", [item, struct])
        if isinstance(r, T.False_):
            # era CIMEMB's not-found JUMPEs to NOM: #FALSE () in (A,B)
            mach.ac[AC_A] = _word(TFALSE << 18)
            mach.ac[AC_B] = 0
            mach.jump(ret)
            return
        tw, vw = mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def specbn(mach):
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
        blocks = []                              # (kind, base)
        while True:
            w4 = mach.rd(sp - 3)
            if (w4 & W36) == BNDV:               # NONID: 4-word vector bind
                blocks.append(("vec", sp - 3))
                sp -= 4
                continue
            w0 = mach.rd(sp - 5)
            if (w0 >> 18) & 0o17777 == TATOM and \
                    (w0 & W18) in (0o777777, 0o777776):
                blocks.append(("id", sp - 5))
                sp -= 6
                continue
            break
        for kind, b in reversed(blocks):         # bind in push order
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
                interp.bind(atom.name, val)
                # era SPECBIND is SHALLOW binding: the atom's VALUE CELL
                # (block words 0/1) takes the new pair, restored on unbind.
                # Compiled free-variable reads and ASSIGNED? tests go
                # through the cell INLINE -- PROGCHK's <ASSIGNED? PNOD>
                # answered false with the binding up because the cell
                # still held zeros.
                old0, old1w = mach.rd(aaddr), mach.rd(aaddr + 1)
                mach.wr(aaddr, mach.rd(b + 2))
                mach.wr(aaddr + 1, mach.rd(b + 3))
                mach._bindings.append((b, atom.name, aaddr, old0, old1w))
                mach.__dict__.setdefault("_spec_cells", {}) \
                    .setdefault(atom.name, []).append(b)
            mach.wr(b, 8 << 18)                 # TBIND: block consumed
        mach.jump(ret)

    def ibind(mach):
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
        mach.wr(e, (TATOM << 18) | 0o777777)          # BNDA
        mach.wr(e + 1, mach.ac[AC_C])
        mach.wr(e + 2, mach.ac[AC_A])
        mach.wr(e + 3, mach.ac[AC_B])
        mach.wr(e + 4, 11 << 18)                      # TLIST decl header
        mach.wr(e + 5, mach.ac[AC_D])
        aaddr = mach.ac[AC_C] & W18
        atom = _unmarshal(mach, (TATOM << 18), aaddr)
        val = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        if isinstance(atom, T.Atom):
            interp.bind(atom.name, val)
            old0, old1w = mach.rd(aaddr), mach.rd(aaddr + 1)
            mach.wr(aaddr, mach.ac[AC_A] & W36)
            mach.wr(aaddr + 1, mach.ac[AC_B] & W36)
            mach._bindings.append((e, atom.name, aaddr, old0, old1w))
            mach.__dict__.setdefault("_spec_cells", {}) \
                .setdefault(atom.name, []).append(e)
        mach.wr(e, 8 << 18)                           # TBIND: consumed
        mach.jump(ret)

    def sspecs(mach):
        """SSPECS (eval.mcr111:2174, "FUNNY COMPILER UNBIND (1)"):
        MOVEI E,(TP) then STLOOP -- restore every SP binding whose block
        sits ABOVE the current TP top.  The compiled code pops its binding
        blocks off TP FIRST and then calls this: the stack cut itself
        decides what unbinds.  No frame mark is involved -- the earlier
        mark-based reading was wrong, and unbinding everything (the
        version before that) took the caller's own SPECIALs mid-run."""
        _unbind_above(mach, (mach.ac[AC_TP] & W18) + 1)
        mach.jump(mach._pop(AC_P) & W18)

    def sspec1(mach):
        """SSPEC1 (eval.mcr111:2187, "FUNNY COMPILER UNBIND (2)"): the
        same restore with an explicit boundary in E (SUBI E,1 -- E's own
        block included), then SP resets to TP."""
        _unbind_above(mach, mach.ac[0o05] & W18)
        mach.jump(mach._pop(AC_P) & W18)

    def _unbind_above(mach, boundary):
        keep = []
        for ent in mach._bindings:
            addr = ent[0] if isinstance(ent, tuple) else None
            if addr is not None and addr >= boundary:
                _drop_cell(mach, ent)
                try:
                    interp.unbind(ent[1])
                except Exception:
                    pass
            else:
                keep.append(ent)
        mach._bindings[:] = keep

    def _drop_cell(mach, ent):
        if isinstance(ent, tuple):
            st = getattr(mach, "_spec_cells", {}).get(ent[1])
            if st and ent[0] in st:
                st.remove(ent[0])
            if len(ent) >= 5:               # shallow-bind: restore the cell
                mach.wr(ent[2], ent[3])
                mach.wr(ent[2] + 1, ent[4])

    m._unbind_above = _unbind_above     # execute_rsubr's machine-AGAIN path

    def clooku(mach):
        """CLOOKU: string pair in (A,B), OBLIST value word in C ->
        <LOOKUP str oblist>; skip-return with the ATOM pair in (A,B)."""
        ret = mach._pop(AC_P) & W18
        st = _unmarshal(mach, mach.ac[AC_A], mach.ac[AC_B])
        ob = getattr(mach, "_objects", {}).get(mach.ac[AC_C] & W18)
        r = T.False_()
        if ob is not None:
            try:
                r = _apply_subr("LOOKUP", [st, ob])
            except MDLError:
                r = T.False_()
        if isinstance(r, T.False_):
            mach.jump(ret)
            return
        tw, vw = mar.pair(r)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
        mach.jump(ret + 1)

    def _c1(subr_name):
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
            arg = _unmarshal(mach, (_TYPE_CODES["CHANNEL"] << 18),
                             mach.ac[AC_B])
            _popj_return(mach, _apply_subr(subr_name, [arg]))
        return svc

    def segmnt(mach):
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
            tw, vw = mar.pair(el)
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

    def fmpopj(mach):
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
        if tb > _TP_BASE:            # a frame was actually established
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

    def cigval(mach):
        """CIGVAL: B holds the ATOM; return its global value in A/B."""
        atom = _unmarshal(mach, (TATOM << 18), mach.ac[AC_B] & W18)
        if not isinstance(atom, T.Atom):
            raise MDLError("CIGVAL: B is not an ATOM handle")
        _popj_return(mach, interp.gval(atom.name, atom.oblist))

    services = {}
    for nm, fn in (("FINIS", finis), ("MPOPJ", mpopj),
                   ("RMCALL", rmcall), ("NSPOPJ", rmcall),
                   # FMPOPJ/NFPOPJ (uuoh.mcr147) drop the current frame and then
                   # return the MPOPJ way -- they END in SUBM M,(P) / POPJ P,
                   # which is MPOPJ verbatim.  The frame unwinding walks the FRM
                   # register, which this emulator does not model; the return
                   # itself is M-relative, so use MPOPJ's convention rather than
                   # the raw pop-and-jump of the RMCALL family.
                   ("FMPOPJ", fmpopj), ("NFPOPJ", fmpopj),
                   ("CILVAL", cilval), ("CIGVAL", cigval),
                   ("CIMEMQ", cimemq), ("RTFALS", rtfals),
                   ("CERR1", _cerr("NTH-BY-A-NEGATIVE-NUMBER")),
                   ("CERR2", _cerr("NTH-REST-PUT-OUT-OF-RANGE")),
                   ("CERR3", _cerr("UVECTOR-PUT-TYPE-VIOLATION")),
                   ("ERROR%", _cerr("ERROR-IN-COMPILED-CODE")),
                   ("CIEQUA", ciequa), ("CICRLF", cicrlf),
                   ("CPCH", cpch), ("CPCSTR", cpcstr),
                   ("CGASSQ", cgassq), ("CASSQ", cassq), ("CIGET", ciget),
                   ("CIPUT", ciput), ("CICONS", cicons),
                   ("C1CONS", cicons), ("CIPRN1", ciprn1),
                   ("CIPRNC", ciprnc), ("CPCATM", cpcatm),
                   ("CISET", ciset), ("NTPALO", ntpalo),
                   ("CLOOKU", clooku), ("CINTH", cinth),
                   ("SPECBN", specbn), ("SSPECS", sspecs),
                   ("IBIND", ibind),
                   ("SSPEC1", sspec1),
                   ("CIREST", cirest), ("CITERP", citerp),
                   ("CIMEMB", cimemb), ("COMPER", _cerr("ERROR-IN-COMPILED-CODE")),
                   ("RCALL", rcall),
                   # the character-input family (reader.mcr342): the compiler
                   # emits these for <NEXTCHR ch> / <READCHR ch>
                   ("CNXTC1", _c1("NEXTCHR")), ("CREDC1", _c1("READCHR")),
                   ("SEGMNT", segmnt),
                   ("IILIST", _builder(T.List)),
                   ("IIFORM", _builder(T.Form)),
                   ("CIVEC", _builder(T.Vector)),
                   ("MAKTU2", maktu2), ("ATOSQ", atosq),
                   ("IBLOCK", iblock), ("CIPNAM", cipnam), ("CIUPRS", ciuprs), ("CINSER", cinser), ("SEGLST", seglst), ("CITYPE", citype), ("TYPSEG", typseg), ("CHKAB", chkab),
                   ("IBLOK1", lambda mach: iblock(mach, elements=True)),
                   # SUBRTY's STACK family, each named there with the
                   # SUBR it is an entry to
                   ("CISTNG", _stack_subr("STRING")),
                   ("CPLUS", _stack_subr("+")),
                   ("CMINUS", _stack_subr("-")),
                   ("CTIMES", _stack_subr("*")),
                   ("CDIVID", _stack_subr("/")),
                   ("CMAX", _stack_subr("MAX")),
                   ("CMIN", _stack_subr("MIN")),
                   ("CSBSTR", _stack_subr("SUBSTRUC")),
                   ("CTYPEQ", _stack_pred("TYPE?")),
                   # round 85: the AC-pair convention family, each named on
                   # its SUBRTY line --
                   # (,LENGTH!- 1 FIX () ((,AC-A ,AC-B)) <> |CILNT)
                   ("CILNT", _pair_subr("LENGTH")),
                   # (,EMPTY?!- 1 '<OR FALSE ATOM> () ((,AC-A ,AC-B)) T ...)
                   ("CEMPTY", _pair_subr("EMPTY?", pred=True)),
                   # (,LEGAL?!- 1 ... ((,AC-A ,AC-B)) T |CILEGQ)
                   ("CILEGQ", _pair_subr("LEGAL?", pred=True)),
                   # (,MONAD?!- 1 ... ((,AC-A ,AC-B)) T |CIMON)
                   ("CIMON", _pair_subr("MONAD?", pred=True)),
                   # (,G?/G=?/L?/L=?/N=?!- 2 ... ((,AC-A ,AC-B)(,AC-C ,AC-D)) T)
                   ("CGQ", _pair_subr("G?", 2, True)),
                   ("CGEQ", _pair_subr("G=?", 2, True)),
                   ("CLQ", _pair_subr("L?", 2, True)),
                   ("CLEQ", _pair_subr("L=?", 2, True)),
                   ("CINEQU", _pair_subr("N=?", 2, True)),
                   # (,STRCOMP!- 2 FIX () ((,AC-A ,AC-B)(,AC-C ,AC-D)) <>)
                   ("ISTRCM", _pair_subr("STRCOMP", 2)),
                   # strgen.mud's IREMAS-GEN, beside CIPUT/CIPUTP: the
                   # 2-argument PUTPROP -- remove the association
                   ("CIREMA", _pair_subr("PUTPROP", 2)),
                   # (,UVECTOR!- ANY UVECTOR () STACK <> |CIUVEC)
                   ("CIUVEC", _builder(T.Uvector)),
                   ("CISTRU", cistru), ("CPTYPE", cptype),
                   ("CTYPEP", ctypep), ("CVTYPE", cvtype),
                   ("CTYPEC", ctypec), ("CIBACK", ciback),
                   ("CP1ATM", cp1atm), ("CSETG", csetg),
                   ("BFRAME", bframe), ("MAKACT", makact),
                   ("CFRAME", cframe), ("CARGS", cargs),
                   ("CFUNCT", cfunct), ("CIFLTZ", cifltz),
                   ("MAKENV", makenv), ("CCHUTY", cchuty),
                   ("CIRMV", cirmv)):
        if nm in syms:
            services[syms[nm]] = fn
    services[_RMCALL_TAIL] = rmcall_tail
    services[_LISTYP_SVC] = listyp
    services[_UTYPE_SVC] = utype
    services[_CHRDON_SVC] = chrdon
    services[_1CHGT_SVC] = chgt1
    services[_1CHINC_SVC] = chinc1
    m.services = services

    # MCALL (UUO 002): AC = argument count, E = the callee's interpreter
    # address.  Reverse-map E through the symbol table to NAME the callee
    # and apply pymdl's own SUBR to the (type,value) pairs on TP -- pymdl
    # is the interpreter this code is calling into.
    rev = {}
    for nm, ad in syms.items():
        rev.setdefault(ad, nm)

    def uuo(mach, op, ac, e):
        if op == 0o043:                       # ITS .CALL: the OS layer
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
        mach.wr((mach.ac[AC_TB] & W18) + TPSAV,
                (mach.ac[AC_TP] & ~W18) | _pre)
        if refbase[0] is not None and m._cur_rsubr is not None and \
                refbase[0] <= e < refbase[0] + 2 * m._cur_rsubr.length():
            # MCALL n,off(R): the callee is a REFERENCE-VECTOR element --
            # compiled code calling another user function (possibly itself
            # compiled: execution recurses through APPLY)
            idx = (e - refbase[0]) // 2 + 1
            target = m._cur_rsubr.nth(idx)
            if isinstance(target, T.Atom):
                target = interp.gvals.get((target.name, target.oblist)) or \
                    interp.gval(target.name)
            vals = []
            for _ in range(count):
                vw = mach._pop(AC_TP)
                tw = mach._pop(AC_TP)
                vals.append(_unmarshal(mach, tw, vw))
            vals.reverse()
            from . import eval as _ev
            result = _ev.apply_evaluated(interp, target, vals)
            tw, vw = mar.pair(result)
            mach.ac[AC_A] = _word(tw)
            mach.ac[AC_B] = _word(vw)
            return
        nm = rev.get(e)
        if nm is None:
            raise MDLError("MCALL to unknown interpreter address %o" % e)
        target = _resolve_mcall(interp, nm)
        if target is None:
            raise MDLError("MCALL %s: no bridge for this entry yet" % nm)
        vals = []
        for _ in range(count):
            vw = mach._pop(AC_TP)
            tw = mach._pop(AC_TP)
            vals.append(_unmarshal(mach, tw, vw))
        vals.reverse()
        try:
            subr = interp.gval(target)
        except Exception:
            raise MDLError("MCALL %s: no %s SUBR here" % (nm, target))
        from . import eval as _ev
        result = _ev.apply_evaluated(interp, subr, vals)
        tw, vw = mar.pair(result)
        mach.ac[AC_A] = _word(tw)
        mach.ac[AC_B] = _word(vw)
    m.uuo = uuo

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
        c22 = 0o5000 - 4                     # literal cells below the P base
        m.wr(c22, 0o000002000002)
        m.wr(c22 + 1, 0o000001000001)
        pj = (0o260 << 27) | (0o17 << 23)
        m.wr(_tt["TESTR"] + 0, (0o336 << 27) | AC_D)          # SKIPN D
        m.wr(_tt["TESTR"] + 1, (0o331 << 27) | AC_D)          # SKIPL D
        m.wr(_tt["TESTR"] + 2, (0o331 << 27) | AC_D)
        m.wr(_tt["TYPG"] + 0, pj | _LISTYP_SVC)               # PUSHJ LISTYP
        m.wr(_tt["TYPG"] + 1, (0o554 << 27) | (AC_A << 23) | (AC_D << 18))
        m.wr(_tt["TYPG"] + 2, pj | _UTYPE_SVC)                # PUSHJ UTYPE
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
        words = [(w.value if isinstance(w, T.Fix) else 0) & W36
                 for w in code.items]
        base = m._code_next
        # the ceiling is the marshal heap -- except where a LOC-registered
        # absolute word (SUBRFY flows) sits lower; the raw-compiler
        # configuration has none, so the old fixed 0o360000 guard was
        # giving away 8K words the deep compiles need
        limit = _DATA_BASE
        for a in getattr(m, "_interp", None) and \
                getattr(m._interp, "_loc_objs", {}) or ():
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
        if not _FULL_BOUNDARY and \
                all(_STORE_GEN.get(s, 0) == g for s, g in reach.items()):
            continue            # nothing this render depends on has mutated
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
    for cell, subr_name in (("TYPVEC", "ALLTYPES"), ("ROOT", "ROOT"),
                            ("ERROBL", "ERRORS"), ("INTOBL", "INTERRUPTS")):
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
                    m.wr(addr + 2, ((-1 << 18) & W36)
                         | (mar.pair(oblobj)[1] & W18))
                    del mar.pending_links[key]
                except Exception:
                    pass


def execute_rsubr(interp, rsubr, args, code=None, entry=0, m_base=None):
    """APPLY an RSUBR whose code slot is real machine code (#CODE) on the
    interpreter's persistent Machine: re-entrant -- a nested call (compiled
    -> MCALL -> interp -> compiled) pushes its frame on the SAME stacks,
    exactly as era MCALL does -- with register file, running-rsubr identity,
    and the bottom-frame marker saved and restored around each entry.
    The value comes back through FINIS in (A, B).  ``entry`` is the word
    offset to start at, non-zero for pure code shared by a whole package."""
    _no_emulator('execute_rsubr -- an RSUBR whose code slot is machine CODE')
    if code is None:
        code = rsubr.items[0]
    if interp.__dict__.get("_resumable"):
        # machine state is not describable by resumable-frame records: the
        # whole corridor is opaque (a SAVE under it falls back honestly)
        from .resume import opaque
        with opaque(interp):
            return _execute_rsubr_1(interp, rsubr, args, code, entry, m_base)
    return _execute_rsubr_1(interp, rsubr, args, code, entry, m_base)


def _execute_rsubr_1(interp, rsubr, args, code, entry, m_base):
    m = _machine_for(interp)
    mar = m._marshal
    syms = m._syms
    base = _load_block(m, code)

    # per-entry saved state: everything a suspended outer run needs back
    saved_ac = list(m.ac)
    saved = (m.pc, m._cur_rsubr, m._refbase[0],
             getattr(m, "_tb_bottom", None), m.budget)
    bind_mark = len(m._bindings)
    marks_mark = len(m._bind_marks)
    m._depth += 1
    try:
        if m._depth == 1:
            _boundary_refresh(interp, m, mar)
            # SUBRFYed code is location-ABSOLUTE: every LOC-registered word
            # object must live AT its address (UNRELATE resolved against it)
            for addr, obj in getattr(interp, "_loc_objs", {}).items():
                if isinstance(obj, T._Seq) and \
                        all(isinstance(x, T.Fix)
                            for x in getattr(obj, "items", [])):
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
                    tw, vw = (58 << 18), base            # TCODE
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
        m._push(AC_TP, (49 << 18))                  # the caller's TBS boundary
        _tp_args = (m.ac[AC_TP] & W18) + 1          # first argument word on TP
        for tw, vw in pairs:
            m._push(AC_TP, tw)
            m._push(AC_TP, vw)
        ab_tp = _word((-(2 * len(pairs)) << 18)) | _tp_args
        _tp_pre = m.ac[AC_TP]
        for _k in range(FRAMLN):
            m._push(AC_TP, 0)
        _tb = ((m.ac[AC_TP] & W18) + 1) & W18
        m.wr(_tb + FSAV, (4 << 18) | (base + entry))         # FSAV (TENTRY)
        m.wr(_tb + OTBSAV, 0)                                # OTBSAV: no caller
        m.wr(_tb + ABSAV, ab_tp)                             # ABSAV
        m.wr(_tb + SPSAV, 0)                                 # SPSAV
        m.wr(_tb + PSAV, m.ac[AC_P])                         # PSAV
        m.wr(_tb + TPSAV, _tp_pre)                           # TPSAV
        m.wr(_tb + PCSAV, _word((0o400000 << 18)) |
             (syms.get("FINIS", 0) & W18))                   # PCSAV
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
        from .env import AgainTransfer
        while True:
            try:
                reason = m.run()
                break
            except AgainTransfer as ag:
                # <AGAIN act> through a MACHINE activation (a compiled
                # PROG's MAKACT stand-in, time,,TB).  The entry whose
                # frames contain TB claims it; inner entries re-raise and
                # unwind normally (era AGAIN, eval.mcr111:3141).
                tgt = getattr(ag, "activation", None)
                if not (isinstance(tgt, T.Fix) and
                        getattr(tgt, "type_name", None) in
                        ("ACTIVATION", "FRAME")):
                    raise
                atb = tgt.value & W18
                if atb < (m._tb_bottom or 0):
                    raise                   # an outer entry's frame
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
        if reason != "FINIS":
            raise MDLError("PDP-10 execution ended abnormally: %s" % reason)
        result = _unmarshal(m, m.ac[AC_A], m.ac[AC_B])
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
        if m._depth == 1:
            while len(m._bindings) > bind_mark:  # never leak past the run
                try:
                    _e = m._bindings.pop()
                    if isinstance(_e, tuple):
                        st = getattr(m, "_spec_cells", {}).get(_e[1])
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
        (m.pc, m._cur_rsubr, m._refbase[0],
         m._tb_bottom, m.budget) = saved
        m._depth -= 1
        if m._depth == 0:
            m._wr_journal = None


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
                    orig.set(k + 1, _unmarshal(m, tw if tw is not None else cur_tw,
                                               vw if vw is not None else cur_vw))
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
                        continue                     # unchanged handle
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
    k = 1                                   # ws[0] is the dumped release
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
                code.set(loc, T.Fix(patched - (1 << 36)
                                    if patched & (1 << 35) else patched))
