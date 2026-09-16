"""The M-code machine, over pymdl's objects.

MIM is a high-level P-code: its instructions REST structures, take NTHs,
CHTYPE, test TYPEs.  pymdl already has every one of those as an MDL SUBR with
the era's semantics, so this machine does not re-implement structure access
-- <NTHL s n> applies pymdl's NTH, <RESTUS s n> its REST, <EMPL? s> its
EMPTY?, <CHTYPE x code> its CHTYPE.  What is the machine's own is the part
MDL does not have: the STACK and its FRAMEs, locals, labels and branches,
the DISPATCH tables, the 32-bit word (ADD wraps, ROT rotates, AND/OR/XOR are
bitwise on the word), MUM's type codes, and the RECORD view of an ATOM and
its global binding that MIMC open-codes as <NTHR atom 1>.

An MSUBR -- one compiled FUNCTION -- is installed as its ATOM's GVAL.  M-code
reaches a callee through <FRAME 'f> ... <CALL 'f n>, which resolves the GVAL:
another MSUBR runs here, a pymdl SUBR or FUNCTION is applied by pymdl.  So a
compiled MIMC module calls the interpreter's NTH, PRIMTYPE and ERROR without
anyone arranging it, which is exactly how MUM meant to sit on the machine.

Anything the machine does not implement raises MimError naming the opcode,
the function and the instruction.  An invented answer would be worse than a
stop that says what is missing.
"""

from __future__ import annotations

from .. import types as T
from ..eval import apply_evaluated
from .loader import Function, Module

MASK32 = 0xFFFFFFFF


def s32(x):
    """A Python int as the 32-bit two's-complement word MIM keeps FIXes in."""
    x &= MASK32
    return x - (1 << 32) if x & 0x80000000 else x


def rot32(x, n):
    x &= MASK32
    n %= 32
    return s32(((x << n) | (x >> (32 - n))) & MASK32)


def lsh32(x, n):
    x &= MASK32
    return s32((x << n) & MASK32) if n >= 0 else s32(x >> -n)


class MimError(Exception):
    """A fault in the MACHINE, not an MDL error: an instruction it does not
    implement, a record slot it does not know, a stack out of shape."""


class _Return(Exception):
    def __init__(self, value):
        self.value = value


# --------------------------------------------------------------------- type codes
#
# MIM's <TYPE x> is a FIX whose low three bits are the PRIMTYPE code -- hash.mud's
# own MANIFEST names them: PFIX 0, PLIST 1, PRECORD 2, PBYTES 4, PSTRING 5,
# PUVECTOR 6, PVECTOR 7 -- and whose bits above 6 identify the TYPE; MUM's
# <NEWTYPE? x> is <G? <LSH <TYPE x> -6> ,OLD-TYPES>.  So a code here is
# (index << 6) | primcode, built-in types indexed first, NEWTYPEs after
# OLD-TYPES as they are met.

PRIMCODE = {
    T.WORD: 0,
    # MIM's OWN NAME for that primtype.  mim.txt:49 -- "the PRIMTYPE of FIXes,
    # FLOATs, and friends is now FIX" -- so an interpreter running MIM's
    # dialect answers FIX where a 55 answers WORD, and without this entry the
    # same TYPE got a different code depending on whether mim/dialect.py had
    # been installed (FIX was 64 on a plain interpreter and 66 on a MIM one,
    # PRECORD being the fallback).  One code per type, either way.
    "FIX": 0,
    T.LIST_PT: 1,
    T.ATOM_PT: 2,
    T.BYTES_PT: 4,
    T.STRING_PT: 5,
    T.UVECTOR_PT: 6,
    T.VECTOR_PT: 7,
}
PRECORD = 2

#: MDL's TYPEs (appendix 3) plus MIM's own (mim.txt), in a fixed order so the
#: codes are stable from one run to the next
BUILTIN_TYPES = (
    "FIX FLOAT WORD CHARACTER ATOM LIST FORM SEGMENT FALSE VECTOR UVECTOR STRING "
    "BYTES TEMPLATE TUPLE OBLIST SUBR FSUBR FUNCTION MACRO RSUBR RSUBR-ENTRY MSUBR "
    "IMSUBR MCODE FRAME ACTIVATION ENVIRONMENT PROCESS LOCD LOCL LOCA LOCV LOCU LOCS "
    "LOCB LOCT LOCR LOCAS ASOC DECL ADECL OFFSET UNBOUND LOSE GVAL LVAL GBIND LBIND "
    "TYPE-C TYPE-W TYPE-CODE CHANNEL CLOSURE LINK DISMISS HANDLER IHEADER ILLEGAL "
    "INTERNAL PCODE QUICK-ENTRY QUICK-RSUBR SPLICE STORAGE TAG READ-TABLE"
).split()

#: PRIMTYPEs for the types pymdl's registry does not have (MIM's own)
_MIM_PRIMTYPE = {
    # mim.txt:58 -- "TUPLEs are now PRIMTYPE VECTOR, rather than TUPLE"; the
    # 55's answer, TUPLE, is not a MIM primtype at all and fell to PRECORD
    "TUPLE": T.VECTOR_PT,
    "MSUBR": T.VECTOR_PT,
    "IMSUBR": T.VECTOR_PT,
    "MCODE": T.UVECTOR_PT,
    "GVAL": T.ATOM_PT,
    "LVAL": T.ATOM_PT,
    "GBIND": T.ATOM_PT,
    "LBIND": T.ATOM_PT,
    "UNBOUND": T.WORD,
    "TYPE-CODE": T.WORD,
    "ADECL": T.VECTOR_PT,
}


class TypeCodes:
    def __init__(self, interp):
        self.interp = interp
        self.by_name = {}
        self.by_code = {}
        for i, name in enumerate(BUILTIN_TYPES, start=1):
            self._assign(name, i)
        self.old_types = len(BUILTIN_TYPES)
        self._next = self.old_types + 1

    def _primcode(self, name):
        from ..subrs.type_ops import _typeprim_of

        # _MIM_PRIMTYPE FIRST: this is a MIM machine, so where MIM and the 55
        # disagree about a TYPE's PRIMTYPE, MIM wins whether or not the
        # interpreter running it has had mim/dialect.py installed.  (TUPLE is
        # the case that matters: the 55 says TUPLE, which is not a MIM
        # primtype at all, and the code came out PRECORD by fallback.)
        pt = _MIM_PRIMTYPE.get(name)
        if pt is None:
            pt = _typeprim_of(self.interp, name)
        if pt is None:
            pt = T.ATOM_PT
        return PRIMCODE.get(pt, PRECORD)

    def _assign(self, name, index):
        code = (index << 6) | self._primcode(name)
        self.by_name[name] = code
        self.by_code[code] = name
        return code

    def code(self, name):
        c = self.by_name.get(name)
        if c is None:  # a NEWTYPE met for the first time
            c = self._assign(name, self._next)
            self._next += 1
        return c

    def name(self, code):
        n = self.by_code.get(code)
        if n is None:
            raise MimError(f"no TYPE has code {code}")
        return n


# ---------------------------------------------------------------------- objects


class MSubr(T.Object):
    """A compiled FUNCTION, installed as its ATOM's GVAL."""

    type_name = "MSUBR"
    primtype = T.VECTOR_PT

    def __init__(self, function: Function, machine: "Machine"):
        self.function = function
        self.machine = machine

    def __repr__(self):
        return f"#MSUBR {self.function.name}"


class GBind(T.Object):
    """The RECORD view of an ATOM's global binding, as <NTHR atom 1> hands it
    out: slot 1 the value (or #UNBOUND), slot 3 the DECL."""

    type_name = "GBIND"
    primtype = T.ATOM_PT

    def __init__(self, interp, atom: T.Atom):
        self.interp = interp
        self.atom = atom


class _FrameMark:
    __slots__ = ("callee",)

    def __init__(self, callee):
        self.callee = callee


class _Ctx:
    __slots__ = ("fn", "locals", "pending", "nargs", "base")

    def __init__(self, fn, args, base):
        self.fn = fn
        self.locals = {}
        self.nargs = len(args)
        self.base = base
        self.pending = list(fn.params)
        for p, a in zip(fn.params, args):
            self.locals[p] = a
            self.pending.remove(p)


# ---------------------------------------------------------------------- machine


class Machine:
    def __init__(self, interp, system="UNIX"):
        self.interp = interp
        self.system = system
        self.stack = []
        self.types = TypeCodes(interp)
        self.unbound = T.Fix(0).chtype("UNBOUND")
        self.modules = []
        # MUM's own globals the compiled code reads
        interp.setg("OLD-TYPES", T.Fix(self.types.old_types))
        self._subr_cache = {}

    # -- loading ------------------------------------------------------------

    def load(self, module: Module, override=False):
        """Install every function of ``module`` as its ATOM's GVAL."""
        for fn in module.functions.values():
            a = fn.atom
            if not override and self.interp.gassigned(a.name, a.oblist):
                cur = self.interp.gval(a.name, a.oblist)
                if not isinstance(cur, MSubr):
                    raise MimError(
                        f"{a.name} already has a GVAL of TYPE {cur.type_name}; "
                        "load(..., override=True) to replace it"
                    )
            self.interp.setg(a.name, MSubr(fn, self), a.oblist)
        self.modules.append(module)
        return module

    # -- calling ------------------------------------------------------------

    def function(self, name):
        """The loaded Function called ``name``, whatever OBLIST its ATOM is on --
        a PACKAGE's functions live on its own OBLIST, not the default one."""
        for mod in reversed(self.modules):
            fn = mod.functions.get(name)
            if fn is not None:
                return fn
        raise MimError(f"no loaded function is named {name}")

    def call(self, name, *args):
        """Run the loaded function ``name`` (or the MSUBR an ATOM names) on ``args``."""
        if isinstance(name, T.Atom):
            f = self.interp.gval(name.name, name.oblist)
            if not isinstance(f, MSubr):
                raise MimError(f"{name.name} is a {f.type_name}, not an MSUBR")
            return self.run(f.function, list(args))
        return self.run(self.function(name), list(args))

    def run(self, fn: Function, args):
        if len(args) > len(fn.params):
            raise MimError(f"{fn.name}: {len(args)} arguments for {len(fn.params)} parameters")
        ctx = _Ctx(fn, args, len(self.stack))
        code, labels = fn.code, fn.labels
        pc = 0
        try:
            while True:
                if pc >= len(code):
                    raise MimError(f"{fn.name}: ran off the end of the code")
                ins = code[pc]
                pc += 1
                handler = self._ops.get(ins.op)
                if handler is None:
                    raise MimError(f"{fn.name}: {ins!r}: <{ins.op}> is not implemented")
                target = handler(self, ctx, ins)
                if target is not None:
                    try:
                        pc = labels[target]
                    except KeyError:
                        raise MimError(f"{fn.name}: no label {target}") from None
        except _Return as r:
            if len(self.stack) != ctx.base:
                raise MimError(
                    f"{fn.name}: returned with {len(self.stack) - ctx.base} extra STACK items"
                )
            return r.value

    # -- operands -----------------------------------------------------------

    def val(self, ctx, x):
        if isinstance(x, T.Atom):
            try:
                return ctx.locals[x.name]
            except KeyError:
                raise MimError(f"{ctx.fn.name}: {x.name} is not a local here") from None
        if isinstance(x, T.Form):
            items = x.items
            head = items[0].name if items and isinstance(items[0], T.Atom) else None
            if head == "QUOTE":
                return items[1]
            if head == "TYPE-CODE":
                return T.Fix(self.types.code(items[1].name))
            raise MimError(f"{ctx.fn.name}: operand {x} is a FORM this machine cannot read")
        return x

    def atom_of(self, ctx, x):
        """An operand that names an ATOM: 'A literally, or a local holding one."""
        if isinstance(x, T.Form) and x.items and x.items[0].name == "QUOTE":
            return x.items[1]
        v = self.val(ctx, x)
        if not isinstance(v, T.Atom):
            raise MimError(f"{ctx.fn.name}: expected an ATOM, got {v.type_name}")
        return v

    def store(self, ctx, ins, v):
        d = ins.dest
        if d is None:
            return
        if d == "STACK":
            self.stack.append(v)
        elif d in ctx.locals or d in ctx.fn.temps or d in ctx.fn.params:
            ctx.locals[d] = v
        else:
            raise MimError(f"{ctx.fn.name}: {ins!r}: {d} is not a declared local")

    def branch(self, ins, truth):
        if ins.branch is None:
            raise MimError(f"{ins!r}: predicate without a branch")
        sense, label = ins.branch
        return label if bool(truth) == sense else None

    def subr(self, name):
        s = self._subr_cache.get(name)
        if s is None:
            s = self._subr_cache[name] = self.interp.gval(name)
        return s

    def apply(self, name, *args):
        return apply_evaluated(self.interp, self.subr(name), list(args))

    @staticmethod
    def as_int(v):
        if isinstance(v, T.Fix):
            return v.value
        if isinstance(v, T.Character):
            return ord(v.ch) if hasattr(v, "ch") else ord(v.value)
        raise MimError(f"a {v.type_name} is not a word")

    # -- instruction handlers -------------------------------------------------

    def op_noop(self, ctx, ins):
        return None

    def op_temp(self, ctx, ins):
        if ctx.pending:
            raise MimError(
                f"{ctx.fn.name}: parameters {ctx.pending} were never supplied "
                f"({ctx.nargs} arguments given)"
            )
        for name, init in ctx.fn.temps.items():
            ctx.locals[name] = self.val(ctx, init) if init is not None else self.unbound
        return None

    def op_opt_dispatch(self, ctx, ins):
        # <OPT-DISPATCH nreq default L0 L1 ...>: Lk is where to go when k of the
        # "OPTIONAL" parameters were supplied; the code there PUSHes the missing
        # ones' defaults, which bind to the parameters in order (see op_push)
        nreq = self.as_int(ins.args[0])
        labels = [a.name for a in ins.args[2:]]
        k = ctx.nargs - nreq
        if not 0 <= k < len(labels):
            raise MimError(f"{ctx.fn.name}: {ctx.nargs} arguments, OPT-DISPATCH has no case")
        return labels[k]

    def op_push(self, ctx, ins):
        v = self.val(ctx, ins.args[0])
        if ctx.pending:  # still binding parameters: a PUSHed default IS the parameter
            ctx.locals[ctx.pending.pop(0)] = v
        else:
            self.stack.append(v)
        return None

    def op_set(self, ctx, ins):
        # <SET local value>: the destination is the FIRST operand, not `= dest`
        name = ins.args[0].name
        if name not in ctx.locals and name not in ctx.fn.temps and name not in ctx.fn.params:
            raise MimError(f"{ctx.fn.name}: {ins!r}: {name} is not a declared local")
        v = self.val(ctx, ins.args[1])
        ctx.locals[name] = v
        self.store(ctx, ins, v)  # `= dest` too, when MIMC writes one
        return None

    def op_gval(self, ctx, ins):
        a = self.atom_of(ctx, ins.args[0])
        self.store(ctx, ins, self.interp.gval(a.name, a.oblist))
        return None

    def op_setg(self, ctx, ins):
        a = self.atom_of(ctx, ins.args[0])
        v = self.val(ctx, ins.args[1])
        self.interp.setg(a.name, v, a.oblist)
        self.store(ctx, ins, v)
        return None

    def op_type(self, ctx, ins):
        v = self.val(ctx, ins.args[0])
        self.store(ctx, ins, T.Fix(self.types.code(v.type_name)))
        return None

    def op_chtype(self, ctx, ins):
        v = self.val(ctx, ins.args[0])
        name = self.types.name(self.as_int(self.val(ctx, ins.args[1])))
        self.store(ctx, ins, self.apply("CHTYPE", v, T.Atom(name)))
        return None

    def op_typep(self, ctx, ins):
        v = self.val(ctx, ins.args[0])
        name = self.types.name(self.as_int(self.val(ctx, ins.args[1])))
        return self.branch(ins, v.type_name == name)

    def _pred(subr):
        def op(self, ctx, ins):
            r = self.apply(subr, *(self.val(ctx, a) for a in ins.args))
            return self.branch(ins, not T.is_false(r))

        return op

    op_vequalp = _pred("==?")
    op_equalp = _pred("=?")
    op_grtrp = _pred("G?")
    op_lessp = _pred("L?")

    def op_emptyp(self, ctx, ins):
        r = self.apply("EMPTY?", self.val(ctx, ins.args[0]))
        return self.branch(ins, not T.is_false(r))

    def _via(subr, fixed=None):
        def op(self, ctx, ins):
            args = [self.val(ctx, a) for a in ins.args]
            if fixed is not None:
                args = args + [T.Fix(fixed)]
            self.store(ctx, ins, self.apply(subr, *args))
            return None

        return op

    op_nth = _via("NTH")
    op_nth1 = _via("NTH", 1)
    op_rest = _via("REST")
    op_rest1 = _via("REST", 1)
    op_length = _via("LENGTH")

    def op_nthr(self, ctx, ins):
        """<NTHR record n>: the open-coded slot of an ATOM or a GBIND."""
        rec = self.val(ctx, ins.args[0])
        n = self.as_int(self.val(ctx, ins.args[1]))
        if isinstance(rec, T.Atom):
            if n == 1:
                v = (
                    GBind(self.interp, rec)
                    if self.interp.gbound(rec.name, rec.oblist)
                    else T.EMPTY_FALSE
                )
            elif n == 3:
                v = self.apply("SPNAME", rec)
            elif n == 4:
                v = self._oblist_of(rec)
            else:
                raise MimError(f"{ctx.fn.name}: {ins!r}: slot {n} of an ATOM is not known")
        elif isinstance(rec, GBind):
            a = rec.atom
            if n == 1:
                v = (
                    self.interp.gval(a.name, a.oblist)
                    if self.interp.gassigned(a.name, a.oblist)
                    else self.unbound
                )
            elif n == 3:
                v = self._gdecl_of(a)
            else:
                raise MimError(f"{ctx.fn.name}: {ins!r}: slot {n} of a GBIND is not known")
        else:
            raise MimError(f"{ctx.fn.name}: {ins!r}: NTHR of a {rec.type_name}")
        self.store(ctx, ins, v)
        bf = ins.hint("BRANCH-FALSE")
        if bf is not None and T.is_false(v):
            return bf[1].name
        return None

    def _oblist_of(self, atom):
        """MIM's OBLISTs are PRIMTYPE ATOM (mim.txt): the record slot holds the
        OBLIST as the ATOM that names it, or #FALSE for an atom on none."""
        ob = self.apply("OBLIST?", atom)
        if T.is_false(ob):
            return ob
        name = getattr(ob, "name", None)
        if isinstance(name, T.Atom):
            return name
        if isinstance(name, str):
            return T.Atom(name)
        raise MimError(f"OBLIST? answered a {ob.type_name} this machine cannot name")

    def _gdecl_of(self, atom):
        key = (atom.name, atom.oblist)
        if key in self.interp.__dict__.get("_manifest", ()):
            return T.Atom("MANIFEST")
        d = self.interp.gdecls.get(key)
        return d if d is not None else T.EMPTY_FALSE

    def _arith(fn):
        def op(self, ctx, ins):
            a, b = (self.as_int(self.val(ctx, x)) for x in ins.args)
            self.store(ctx, ins, T.Fix(s32(fn(a, b))))
            return None

        return op

    op_add = _arith(lambda a, b: a + b)
    op_sub = _arith(lambda a, b: a - b)
    op_mul = _arith(lambda a, b: a * b)
    op_and = _arith(lambda a, b: a & b)
    op_or = _arith(lambda a, b: a | b)
    op_xor = _arith(lambda a, b: a ^ b)
    op_lsh = _arith(lambda a, b: lsh32(a, b))
    op_rot = _arith(lambda a, b: rot32(a, b))

    def op_div(self, ctx, ins):
        a, b = (self.as_int(self.val(ctx, x)) for x in ins.args)
        if b == 0:
            raise MimError(f"{ctx.fn.name}: DIV by zero")
        q = abs(a) // abs(b)
        self.store(ctx, ins, T.Fix(s32(-q if (a < 0) != (b < 0) else q)))
        return None

    def op_mod(self, ctx, ins):
        a, b = (self.as_int(self.val(ctx, x)) for x in ins.args)
        if b == 0:
            raise MimError(f"{ctx.fn.name}: MOD by zero")
        r = abs(a) % abs(b)
        self.store(ctx, ins, T.Fix(s32(-r if a < 0 else r)))
        return None

    def op_jump(self, ctx, ins):
        return ins.branch[1]

    def op_dispatch(self, ctx, ins):
        # <DISPATCH v base L0 L1 ...>: to L[v - base]; out of range falls through
        v = self.as_int(self.val(ctx, ins.args[0]))
        base = self.as_int(self.val(ctx, ins.args[1]))
        labels = ins.args[2:]
        k = v - base
        if 0 <= k < len(labels):
            return labels[k].name
        return None

    def op_frame(self, ctx, ins):
        self.stack.append(_FrameMark(ins.args[0]))
        return None

    def op_call(self, ctx, ins):
        n = self.as_int(self.val(ctx, ins.args[1]))
        if len(self.stack) < n + 1:
            raise MimError(f"{ctx.fn.name}: {ins!r}: STACK has {len(self.stack)} items")
        args = self.stack[len(self.stack) - n :]
        del self.stack[len(self.stack) - n :]
        mark = self.stack.pop()
        if not isinstance(mark, _FrameMark):
            raise MimError(f"{ctx.fn.name}: {ins!r}: no FRAME under the arguments")
        callee = ins.args[0]
        if isinstance(callee, T.Form):  # 'NAME -- the ATOM's GVAL
            a = callee.items[1]
            f = self.interp.gval(a.name, a.oblist)
        else:
            f = self.val(ctx, callee)
        if isinstance(f, MSubr):
            r = self.run(f.function, args)
        else:
            r = apply_evaluated(self.interp, f, args)
        self.store(ctx, ins, r)
        return None

    def op_return(self, ctx, ins):
        v = self.val(ctx, ins.args[0]) if ins.args else T.EMPTY_FALSE
        raise _Return(v)

    def op_end(self, ctx, ins):
        raise MimError(f"{ctx.fn.name}: reached <END> without a RETURN")

    _ops = {
        "INTGO": op_noop,
        "LOOP": op_noop,
        "DEAD": op_noop,
        "TEMP": op_temp,
        "OPT-DISPATCH": op_opt_dispatch,
        "PUSH": op_push,
        "SET": op_set,
        "GVAL": op_gval,
        "SETG": op_setg,
        "TYPE": op_type,
        "CHTYPE": op_chtype,
        "TYPE?": op_typep,
        "VEQUAL?": op_vequalp,
        "EQUAL?": op_equalp,
        "GRTR?": op_grtrp,
        "LESS?": op_lessp,
        "EMPTY?": op_emptyp,
        "EMPL?": op_emptyp,
        "EMPUV?": op_emptyp,
        "EMPUS?": op_emptyp,
        "EMPUU?": op_emptyp,
        "EMPUB?": op_emptyp,
        "NTHL": op_nth,
        "NTHUV": op_nth,
        "NTHUS": op_nth,
        "NTHUU": op_nth,
        "NTHUB": op_nth,
        "NTH1": op_nth1,
        "RESTL": op_rest,
        "RESTUV": op_rest,
        "RESTUS": op_rest,
        "RESTUU": op_rest,
        "RESTUB": op_rest,
        "REST1": op_rest1,
        "LENL": op_length,
        "LENUV": op_length,
        "LENUS": op_length,
        "LENUU": op_length,
        "LENUB": op_length,
        "NTHR": op_nthr,
        "ADD": op_add,
        "SUB": op_sub,
        "MUL": op_mul,
        "DIV": op_div,
        "MOD": op_mod,
        "AND": op_and,
        "OR": op_or,
        "XOR": op_xor,
        "LSH": op_lsh,
        "ROT": op_rot,
        "JUMP": op_jump,
        "DISPATCH": op_dispatch,
        "FRAME": op_frame,
        "CALL": op_call,
        "RETURN": op_return,
        "END": op_end,
    }
