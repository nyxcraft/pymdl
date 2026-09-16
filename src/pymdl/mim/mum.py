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


#: MIM calls a routine by name with CALL.  PEEP writes <CALL TYPE .A> where a
#: 55 would write <TYPE .A>, and mimlib's backquote.mud reaches into the
#: kernel the same way, <CALL NTHR READ-TABLE ,M$$LVAL>; the M-code
#: instruction of the same name is what MIMC emits for an ordinary call
#: (codgen's own output: <CALL '^ZGETPROP 2 = TEMP32>).  So CALL applies its
#: first argument -- an ATOM naming a routine, or an applicable already -- to
#: the rest.  An ATOM in MDL evaluates to itself, which is why the name
#: arrives unevaluated-looking and has to be resolved here.
#:
#: NOTE mimc.mload instead does <SETG CALL `CALL>, making ,CALL the opcode
#: ATOM; under that setting PEEP's own <CALL TYPE .A> cannot run at all, so
#: the load file belongs to an environment where something else supplied the
#: routine.  This is the reading that lets the compiler work.
def _s_call(interp, args):
    from ..env import MDLError
    from ..eval import apply_evaluated

    if not args:
        raise MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom("CALL"))
    fn = args[0]
    if isinstance(fn, T.Atom) and not T.is_applicable(fn):
        fn = interp.gval(fn.name, fn.oblist)
    return apply_evaluated(interp, fn, list(args[1:]))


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
