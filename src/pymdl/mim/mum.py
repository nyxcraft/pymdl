"""The parts of MUM's runtime that MIMC reaches, supplied by pymdl.

MUM ("MDL Under MDL") is MIM's interpreter, written in MDL and compiled to
M-code.  It RAN -- ``~/muddle/mim/mim/mdl.save`` is an image of it, stamped
"MIM Copyright (c) 1983, MIT", and MIT's own batch logs show MIMC compiling
under it in 1984 -- but its core did not survive as source.  The sixteen
modules the ``int-plans`` build (apply arith atom channels decl frame fs
fsubrs loc pck print read struc type typini user-io) exist as neither .mud nor
.mima anywhere in the archive; what is left of them is 68000 object code
inside the MIMS saves.  See ``~/mdl106.changes`` sections 44-46.

So where MIMC calls into MUM, something has to answer, and this is it -- the
pymac peer doctrine applied one level up: a Python (or pymdl-built) stand-in
for a routine whose era form was compiled code.  Each one is built from
evidence in MIMC's own sources, and says which.

Only what MIMC needs is here.  This is NOT an attempt at MUM.
"""

from __future__ import annotations

from .. import types as T
from .machine import BUILTIN_TYPES, PRIMCODE, TypeCodes

#: ``M$$TYPE-INFO`` is MUM's table of every TYPE, indexed by the TYPE's index
#: -- the part of its code above the primtype bits.  CHKDCL reads it:
#:
#:     <DEFINE GC-PRIMTYPE (ARG "AUX" ENTRY (TYP <LSH .ARG -6>))
#:             #DECL ((VALUE) ATOM (ENTRY) <PRIMTYPE VECTOR> (TYP) FIX)
#:             <M$$PTYPE <SET ENTRY <NTH ,M$$TYPE-INFO!-INTERNAL <+ 1 .TYP>>>>>
#:
#: and MIMC-GRDUMP declares its shape and names two of its slots:
#:
#:     (M$$TYPE-INFO!-INTERNAL) <VECTOR [REST <OR TYPE-ENTRY FALSE>]>
#:     <MSETG M$$NTYPE 1>  <MSETG M$$PTYPE 2>
#:     <MSETG M$$TYOFF 6>  <MSETG M$$PRINT 5>
#:     <MSETG M$$TYPE-INFO-SIZE 1024>
#:
#: -- and uses them as ATOMs naming TYPEs, which settles what they hold:
#:
#:     (<==? <M$$NTYPE .INFO> <M$$PTYPE .INFO>>   ... a type that is its own
#:     <MIMC-PRIN1 <CHTYPE .DATA <M$$PTYPE .INFO>> .IOTUP>   ... CHTYPE target
#:
#: Slots 3 and 4 are not named anywhere in MIMC and are left #FALSE rather
#: than invented; slot 5 (PRINT) would hold MUM's printer for the type, which
#: pymdl's own printer does instead.
_NTYPE, _PTYPE, _PRINT, _TYOFF = 1, 2, 5, 6
_ENTRY_LEN = 6

#: the era's own size, so an index MIMC computes lands inside the table
TYPE_INFO_SIZE = 1024

#: MUM's primtype names, keyed by the code MIM gives them -- PRIMCODE inverted,
#: which keeps the two in step instead of writing the list twice.  Two names
#: map onto 0 there (the 55's WORD and MIM's own FIX) and MIM's is the answer
#: MUM gives, so that one is pinned.  Code 2 is the "record" primtype, whose
#: NAME is ATOM: mim.txt:54, "OBLISTs are now primtype ATOM rather than
#: UVECTOR" -- there is no primtype called RECORD to answer with, and naming
#: one made <TYPE-C <PRIMTYPE .OBJ>> a BAD-TYPE-NAME for five of hash.mud's
#: eight functions.
_PRIMTYPE_NAME = {code: name for name, code in PRIMCODE.items()}
_PRIMTYPE_NAME[0] = "FIX"


def _type_entry(interp, name, index, code):
    """One TYPE-ENTRY: a VECTOR of `_ENTRY_LEN`, CHTYPEd to TYPE-ENTRY (which
    root-stuff.mud interns and MIMC-GRDUMP DECLs)."""
    slots = [T.False_() for _ in range(_ENTRY_LEN)]
    slots[_NTYPE - 1] = T.Atom(name)
    slots[_PTYPE - 1] = T.Atom(_PRIMTYPE_NAME.get(code & 63, T.ATOM_PT))
    slots[_TYOFF - 1] = T.Fix(index)
    v = T.Vector(slots)
    v.type_name = "TYPE-ENTRY"
    return v


#: MIM calls a routine by name: PEEP writes <CALL TYPE .A> where a 55 writes
#: <TYPE .A>, and mimlib's backquote.mud reaches the kernel with <CALL NTHR
#: READ-TABLE ,M$$LVAL>.  So CALL applies its first argument -- an ATOM naming
#: a routine, or an applicable already -- to the rest.
#:
#: This does NOT clash with <CALL ...> being the M-code call instruction that
#: MIMC both emits and compiles (IFSYS-MIMC brackets its arms with a pair of
#: them).  Compiling one dispatches on the head ATOM, not on its value --
#:     <PROG APPLICATION ((APPLY <1 .OBJ>)) <APPLY <OR <GETPROP .APPLY
#:           PAPPLY-OBJECT> ...>>                        pass1.mud:655
#: matching <PUTPROP `CALL PAPPLY-OBJECT ,P-CALL> (pass1.mud:1695) -- so what
#: ,CALL holds is free, and PEEP is the only thing that reads it.
#: (mimc.mload sets it to the ATOM instead, <SETG CALL `CALL>; under that
#: setting PEEP's own rule cannot run, so this reading is the one that lets
#: the whole compiler work.)
def _s_call(interp, args):
    from ..env import MDLError
    from ..eval import apply_evaluated

    if not args:
        raise MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom("CALL"))
    fn = args[0]
    if isinstance(fn, T.Atom) and not T.is_applicable(fn):
        fn = interp.gval(fn.name, fn.oblist)
    return apply_evaluated(interp, fn, list(args[1:]))


#: <IFSYS ("UNIX" forms...) ("TOPS20" forms...)> -- MIM's system conditional.
#: MIMC needs it to EXIST before it will compile one: PASS1 registers its own
#: handler only if the name has a value --
#:     <COND (<AND <GASSIGNED? IFSYS> <GASSIGNED? PIFSYS>>
#:            <PUTPROP ,IFSYS PAPPLY-OBJECT ,PIFSYS>)>   pass1.mud:1765
#: -- and root-stuff.mud interns the ATOM without assigning it.  Unregistered,
#: <IFSYS ...> compiles into a runtime CALL with its arms CONSed up as data,
#: where MIT's own .mima brackets them: <IFSYS "UNIX"> ... <ENDIF "UNIX">.
#: ROT32 expands into one, so every module that rotates depends on this.
#:
#: The arm-matching rule is PIFSYS's own (pass1.mud:1752): a name matches
#: itself, "UNIX" also matches a VAX or MAC target, and "VAX"/"MAC" match a
#: UNIX one.
_SYS_ALIASES = {
    "UNIX": ("UNIX", "VAX", "MAC"),
    "VAX": ("VAX", "UNIX"),
    "MAC": ("MAC", "UNIX"),
    "TOPS20": ("TOPS20",),
}


def _f_ifsys(interp, forms):
    from ..eval import evaluate

    here = getattr(interp, "_mim_system", "UNIX")
    last = T.False_()
    for arm in forms:
        items = getattr(arm, "items", None)
        if not items:
            continue
        name = items[0]
        name = name.value if isinstance(name, T.String) else getattr(name, "name", None)
        if name in _SYS_ALIASES.get(here, (here,)) or name == here:
            for f in items[1:]:
                last = evaluate(interp, f)
    return last


#: <STACK structure-builder> -- MIM builds VECTORs, UVECTORs, STRINGs and
#: BYTES on the stack (mim.txt:145).  Its own description of the difference is
#: the whole specification pymdl needs: "These objects are on the stack, and
#: vanish when the function that built them returns.  Aside from that, they
#: are first-class objects."  pymdl has no MDL stack to allocate on and a
#: garbage collector that makes the lifetime moot, so the structure itself is
#: the peer -- the pymac doctrine, one level up.  MIMC writes <STACK <VECTOR
#: !.TO>> while compiling, so HASH cannot be compiled without it.
def _s_stack(interp, args):
    from ..env import MDLError

    if not args:
        raise MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom("STACK"))
    return args[0]


# ------------------------------------------------------- MIM's channel types
#
# MIM's channels are USER-EXTENSIBLE, and MIMC uses that rather than any
# built-in internal channel.  NPRINT declares a type and supplies its
# operations, then opens one to measure and truncate what it prints:
#
#     <NEW-CHANNEL-TYPE INTCHAN DEFAULT
#                       OPEN INTCHAN-OPEN  CLOSE INTCHAN-CLOSE
#                       WRITE-BYTE INTCHAN-WRITE-BYTE
#                       WRITE-BUFFER INTCHAN-WRITE-BUFFER>
#     ...
#     (OUTCHAN <CHANNEL-OPEN INTCHAN "" <COND (.FLAT <>) (.OUTC)> 0 .MAX>)
#
# The handlers are named by ATOM and looked up when called, not when declared
# -- INTCHAN-OPEN is DEFINEd forty lines after the declaration that names it.
# The calling convention is visible in their own argument lists: OPEN gets
# (TYPE OPER NAME rest...) and every other operation gets (CHANNEL OPER
# args...), with the OPEN handler returning the channel's DATA, which
# <CHANNEL-DATA> hands back.
_CHANTYPES = "_mim_chantypes"


def _chantypes(interp):
    return interp.__dict__.setdefault(_CHANTYPES, {})


def _handler(interp, ops, op):
    """The applicable for operation *op*, resolved now rather than at
    declaration: MIMC names handlers that do not exist yet."""
    name = ops.get(op)
    if name is None:
        return None
    if isinstance(name, T.Atom):
        try:
            return interp.gval(name.name, name.oblist)
        except Exception:
            return None
    return name


def _s_new_channel_type(interp, args):
    """<NEW-CHANNEL-TYPE name base OP handler OP handler ...>."""
    if not args:
        return T.False_()
    ops = {}
    rest = list(args[2:]) if len(args) > 2 else []
    for i in range(0, len(rest) - 1, 2):
        key = rest[i]
        ops[getattr(key, "name", None) or str(key)] = rest[i + 1]
    _chantypes(interp)[getattr(args[0], "name", str(args[0]))] = ops
    return args[0]


def _s_channel_open(interp, args):
    """<CHANNEL-OPEN TYPE name rest...> -- the type's OPEN handler builds the
    DATA, and the CHANNEL carries it."""
    from ..eval import apply_evaluated
    from ..subrs.channels import _channel

    if not args:
        return T.False_()
    tname = getattr(args[0], "name", str(args[0]))
    ops = _chantypes(interp).get(tname)
    if ops is None:
        return T.False_()
    op = T.Atom("OPEN")
    fn = _handler(interp, ops, "OPEN")
    data = apply_evaluated(interp, fn, [args[0], op] + list(args[1:])) if fn else T.False_()
    ch = _channel()
    ch._mim_chantype = tname
    ch._mim_data = data
    interp._channels.append(ch)
    return ch


def _s_channel_data(interp, args):
    d = getattr(args[0], "_mim_data", None) if args else None
    return d if d is not None else T.False_()


def _s_channel_op(interp, args):
    """<CHANNEL-OP channel OP args...>."""
    from ..eval import apply_evaluated

    if len(args) < 2:
        return T.False_()
    ch, op = args[0], args[1]
    tname = getattr(ch, "_mim_chantype", None)
    if tname is None:  # an ordinary pymdl CHANNEL: the ops we can answer
        return _plain_channel_op(interp, ch, getattr(op, "name", ""), list(args[2:]))
    ops = _chantypes(interp).get(tname) or {}
    fn = _handler(interp, ops, getattr(op, "name", ""))
    if fn is None:
        return T.False_()
    return apply_evaluated(interp, fn, [ch, op] + list(args[2:]))


def _plain_channel_op(interp, ch, op, rest):
    """The handful of operations MIMC asks of a channel that is pymdl's own."""
    from ..subrs.io import s_princ

    if op in ("WRITE-BYTE", "WRITE-BUFFER") and rest:
        s_princ(interp, [rest[0], ch])
        return rest[0]
    return T.False_()


def mim_channel_write(interp, ch, text):
    """io._emit1's hook: send *text* to a MIM channel's WRITE-BUFFER handler.
    Returns True when it took it."""
    from ..eval import apply_evaluated

    tname = getattr(ch, "_mim_chantype", None)
    if tname is None:
        return False
    ops = _chantypes(interp).get(tname) or {}
    fn = _handler(interp, ops, "WRITE-BUFFER") or _handler(interp, ops, "WRITE-BYTE")
    if fn is None:
        return True  # a channel of a type that cannot write: the text is gone
    op = T.Atom("WRITE-BUFFER" if ops.get("WRITE-BUFFER") is not None else "WRITE-BYTE")
    if op.name == "WRITE-BUFFER":
        apply_evaluated(interp, fn, [ch, op, T.String(text)])
    else:
        for c in text:
            apply_evaluated(interp, fn, [ch, op, T.Character(c)])
    return True


#: MUM's channel geometry accessors, read with one argument and set with two:
#: NODE-PRINT does <M-HLEN .OUTCHAN <- <M-HLEN .OUTC> 2>> to give its internal
#: channel a width two columns inside the real one.  The MIM save's own
#: inventory lists them together (M-HLEN M-HPOS M-VLEN M-VPOS ...), and they
#: are the era's names for the geometry pymdl already keeps in a CHANNEL's
#: elements: 13 is the line length, 14 the current column, 15 the page length,
#: 16 the line number (11.2.8).
_GEOMETRY = {"M-HLEN": 13, "M-HPOS": 14, "M-VLEN": 15, "M-VPOS": 16}


def _geometry_subr(slot):
    def f(interp, args):
        if not args:
            return T.Fix(0)
        ch = args[0]
        if len(args) > 1:
            try:
                ch.set(slot, args[1])
            except Exception:
                pass
            return args[1]
        try:
            return ch.nth(slot)
        except Exception:
            return T.Fix(0)

    return f


#: <GBIND atom> and <LBIND atom> -- MIM's replacement for locatives (mim.txt:
#: "locatives gone").  A binding is a record: the M-code corpus reads <NTHR
#: gbind 1> for the value and <NTHR gbind 3> for the DECL, and <NTHR atom 1>
#: for an atom's GBIND or FALSE.
#:
#: MIMC needs them ASSIGNED before it needs them to work, and that is the
#: sharper point.  NOTANA registers eleven analyzers in ONE form, and the list
#: ends
#:     <PUTPROP ,LBIND ANALYSIS ,ATOM-PART-ANA>
#:     <PUTPROP ,GBIND ANALYSIS ,ATOM-PART-ANA>
#:     <PUTPROP ,S=? ANALYSIS ,S=?-ANA> ...
#: so an unassigned ,LBIND raises partway through and the registrations after
#: it never happen -- silently, because the module is pulled in by <USE>.
#: Without them MIMC compiles <GBIND .ATM> as a CALL where MIT open-codes an
#: NTHR.
_BINDING_SLOTS = 3


def _binding(interp, atom, local):
    """The GBIND or LBIND record for *atom*, or #FALSE when it has no such
    binding.  Three slots: the value, the ATOM, and its DECL."""
    name, oblist = atom.name, atom.oblist
    if local:
        stack = interp.lvals.get(name)
        if not stack:
            return T.False_()
        value = stack[-1]
    else:
        if not interp.gassigned(name, oblist):
            return T.False_()
        value = interp.gval(name, oblist)
    decl = interp.gdecls.get((name, oblist))
    v = T.Vector([value, atom, decl if decl is not None else T.False_()])
    v.type_name = "LBIND" if local else "GBIND"
    return v


def _binding_subr(local):
    def f(interp, args):
        from ..env import MDLError

        if not args or not isinstance(args[0], T.Atom):
            raise MDLError("NON-ATOMIC-ARGUMENT", T.Atom("LBIND" if local else "GBIND"))
        return _binding(interp, args[0], local)

    return f


def type_codes(interp):
    """The TypeCodes this interpreter uses -- one per interpreter, shared by
    the dialect's TYPE-C and by any Machine built on it, so a code means the
    same thing to the compiler and to the machine that runs its output."""
    tc = interp.__dict__.get("_mim_typecodes")
    if tc is None:
        tc = TypeCodes(interp)
        interp._mim_typecodes = tc
    return tc


def install(interp):
    """Give *interp* the MUM runtime MIMC needs.  Returns the interpreter."""
    tc = type_codes(interp)
    # TYPE-ENTRY is a VECTOR-primtype TYPE in MIM; root-stuff.mud interns the
    # name but nothing declares it, and MIMC CHTYPEs to it
    interp.newtypes.setdefault("TYPE-ENTRY", T.VECTOR_PT)
    # Seed the interpreter's TYPE-code cache with MIM's encoding, so <TYPE-C x>
    # answers (index << 6) | primcode and CHKDCL's <LSH .ARG -6> is the index.
    # The cache is the one _type_code keeps, so this is the same mechanism a
    # 55 interpreter uses -- with MIM's numbers in it.
    reg = interp.__dict__.setdefault("_type_codes", {})
    for name in BUILTIN_TYPES:
        reg[name] = tc.code(name)
    # ... and the table itself, in MUM's own oblist
    table = [T.False_() for _ in range(TYPE_INFO_SIZE)]
    for index, name in enumerate(BUILTIN_TYPES, start=1):
        if index < TYPE_INFO_SIZE:
            table[index] = _type_entry(interp, name, index, tc.code(name))
    interp.setg("M$$TYPE-INFO", T.Vector(table), "INTERNAL")
    interp.setg("OLD-TYPES", T.Fix(tc.old_types))
    # The slot numbers themselves are MUM's too.  MIMC-GRDUMP re-declares the
    # ones it uses (<MSETG M$$NTYPE 1> and friends), but CHKDCL reads
    # M$$PTYPE with no package behind it, so they have to be here as well --
    # and MSETG's guard passes a redeclaration to the SAME value.
    interp.setg("CALL", T.Subr("CALL", _s_call))
    interp.setg("IFSYS", T.Fsubr("IFSYS", _f_ifsys))
    interp.setg("STACK", T.Subr("STACK", _s_stack))
    interp.setg("GBIND", T.Subr("GBIND", _binding_subr(False)))
    interp.setg("LBIND", T.Subr("LBIND", _binding_subr(True)))
    interp.setg("NEW-CHANNEL-TYPE", T.Subr("NEW-CHANNEL-TYPE", _s_new_channel_type))
    interp.setg("CHANNEL-OPEN", T.Subr("CHANNEL-OPEN", _s_channel_open))
    interp.setg("CHANNEL-DATA", T.Subr("CHANNEL-DATA", _s_channel_data))
    interp.setg("CHANNEL-OP", T.Subr("CHANNEL-OP", _s_channel_op))
    for gname, slot in _GEOMETRY.items():
        interp.setg(gname, T.Subr(gname, _geometry_subr(slot)))
    interp.__dict__.setdefault("_mim_system", "UNIX")
    for name, value in (
        ("M$$NTYPE", _NTYPE),
        ("M$$PTYPE", _PTYPE),
        ("M$$PRINT", _PRINT),
        ("M$$TYOFF", _TYOFF),
        ("M$$TYPE-INFO-SIZE", TYPE_INFO_SIZE),
    ):
        interp.setg(name, T.Fix(value))
    return interp


__all__ = ["install", "type_codes", "TYPE_INFO_SIZE", "PRIMCODE"]
