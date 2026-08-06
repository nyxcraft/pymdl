"""In-process PDP-10 emulator: RSUBR machine code executes against pymdl's
heap (docs/IDEA-inprocess-pdp10-rsubrs.md).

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

from . import types as T
from .env import MDLError

W36 = (1 << 36) - 1
W18 = (1 << 18) - 1

# MDL runtime accumulators (octal), from the OP package's definitions
AC_A, AC_B, AC_C = 0o01, 0o02, 0o03
AC_AB, AC_TB, AC_TP = 0o11, 0o12, 0o13
AC_M, AC_FRM, AC_P = 0o15, 0o16, 0o17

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
        self.budget = budget
        self.steps = 0

    # -- memory (addresses 0-15 are the ACs, as on the machine) -------------
    def rd(self, a):
        a &= W18
        if a < 16:
            return self.ac[a]
        return self.core.get(a, 0)

    def wr(self, a, w):
        a &= W18
        if a < 16:
            self.ac[a] = w & W36
        else:
            self.core[a] = w & W36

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

_CODE_BASE = 0o010000
_P_BASE = 0o005000
_TP_BASE = 0o006000
_DATA_BASE = 0o020000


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

    def alloc(self, n):
        a = self.free
        self.free += n
        return a

    def pair(self, obj):
        """The (type-word, value-word) pair for an MDL object."""
        if isinstance(obj, T.String):
            s = obj.value
            addr = self.alloc((len(s) + 4) // 5 or 1)
            for k, ch in enumerate(s):
                a = addr + k // 5
                self.m.wr(a, self.m.rd(a) | ((ord(ch) & 0x7F) << _SH[k % 5]))
            # 440700,,addr: "before the first byte of word addr" -- the first
            # ILDB steps P to 29 and reads char 0 from addr itself (mdlsave's
            # decode convention, run in reverse)
            bp = (0o44 << 30) | (0o07 << 24) | (addr & W18)
            return (TCHSTR << 18) | len(s), bp
        if isinstance(obj, T.Fix) and obj.type_name in ("FIX", "WORD"):
            code = TFIX if obj.type_name == "FIX" else TWORD
            return code << 18, _word(obj.value)
        if isinstance(obj, T.Float):
            return TFLOAT << 18, T.float_to_word(obj.value)
        raise MDLError("PDP-10 bridge: cannot marshal a %s yet"
                       % getattr(obj, "type_name", type(obj).__name__), obj)


def _unmarshal(m, typeword, value):
    code = (typeword >> 18) & 0o17777
    if code == TFIX:
        return T.Fix(_sgn(value))
    if code == TWORD:
        return T.Fix(_sgn(value)).chtype("WORD")
    if code == TFLOAT:
        return T.Float(T.word_to_float(value))
    if code == TFALSE:
        return T.False_()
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
    raise MDLError("PDP-10 bridge: cannot unmarshal type code %d yet" % code)


def execute_rsubr(interp, rsubr, args, code=None):
    """APPLY an RSUBR whose code slot is real machine code (#CODE): lay the
    code and arguments out in an emulated address space and run it under the
    MDL calling convention.  The value comes back through FINIS in (A, B)."""
    if code is None:
        code = rsubr.items[0]
    words = [(w.value if isinstance(w, T.Fix) else 0) & W36 for w in code.items]

    m = Machine()
    for k, w in enumerate(words):
        m.wr(_CODE_BASE + k, w)

    # interpreter space: every release symbol is a potential service address
    syms = _symbol_addresses(interp)

    def finis(mach):
        raise Halt("FINIS")

    def mpopj(mach):
        top = mach._pop(AC_P)
        mach.jump(_word(mach.ac[AC_M] - top) & W18)

    services = {}
    if "FINIS" in syms:
        services[syms["FINIS"]] = finis
    if "MPOPJ" in syms:
        services[syms["MPOPJ"]] = mpopj
    m.services = services

    # marshal arguments: an argument block, AB an AOBJN pointer over it
    mar = _Marshal(m)
    pairs = [mar.pair(a) for a in args]
    ab = mar.alloc(max(1, 2 * len(pairs)))
    for k, (tw, vw) in enumerate(pairs):
        m.wr(ab + 2 * k, tw)
        m.wr(ab + 2 * k + 1, vw)

    m.ac[AC_M] = _CODE_BASE
    m.ac[AC_AB] = _word((-(2 * len(pairs)) << 18)) | ab
    m.ac[AC_P] = _word((-0o200 << 18)) | (_P_BASE - 1)
    m.ac[AC_TP] = _word((-0o400 << 18)) | (_TP_BASE - 1)

    m.pc = _CODE_BASE
    reason = m.run()
    if reason != "FINIS":
        raise MDLError("PDP-10 execution ended abnormally: %s" % reason)
    return _unmarshal(m, m.ac[AC_A], m.ac[AC_B])
