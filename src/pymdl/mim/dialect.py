"""MIM's dialect of MDL, installed on one interpreter.

MIM (Machine-Independent MDL) is not release 55 or 105.  ``~/muddle/mim/mim.txt``
-- "MIM-Muddle differences", the era's own list -- names what changed, and
MIMC's sources are written in the changed language.  pymdl is a 55+105
interpreter and stays one: an interpreter that has not had ``install`` called
on it behaves exactly as before, and every difference below is reached through
state that only ``install`` sets.

Only the differences MIMC's own sources exercise are implemented, and each one
is cited to mim.txt or to the source that forced it:

  * an OFFSET is a structure; ``<1 off>`` is its index      mim.txt:128
  * ``<PUT-DECL atom d>`` is ``<PUTPROP atom DECL d>``      mim.txt:138
  * the PRIMTYPE of FIX and friends is FIX, not WORD        mim.txt:49
  * the PRIMTYPE of TUPLE is VECTOR                         mim.txt:58
  * LSH and the bitwise SUBRs answer a FIX, not a WORD      death.mud:142,150
  * ``OBJECT:DECL`` reads as an ADECL          mim.txt, "Changes in types"
  * ``"VALUE"`` is an argument-list marker                  death.mud:277

Four of those are not SUBR behaviour, so they are not done here.  Each is a
single opt-in branch in the code that owns the path, inert without the state:

  eval.py       the applied-FIX case (``interp._mim_read_slot``) and the
                ``"VALUE"`` marker (``interp._mim``)
  decl.py       the DECL checker's view of an object's PRIMTYPE
  type_ops.py   ``_typeprim_of`` and CHTYPE's storage-class compare
  spec_subrs.py ``builtin_primtype``, the TYPE table's one reader
  reader.py     ADECLs, and MIM's VECTOR read-table entry

ADECLs have to be READING rather than binding: the DECL can attach to any
object (death.mud writes ``<2 <1 .CODE>:FORM>``), and the short name must be
interned through the OBLIST path in force at the time or ``CODE:LIST`` binds
an atom in IDEATH while the body's ``.CODE`` reads the default one.  That also
settles why this can never be global: in 55/105 ``:`` is an ordinary
constituent, and our own vendored PDP-10 compiler has 1396 atoms that depend
on it (``MOVE:ARG``, ``BRANCH:TAG``, and cdrive.mud binds ``(TAG:COUNT 0)``).
The two readings cannot both be right, so the interpreter says which is.

The rest of mim.txt -- MSUBRs replacing RSUBRs, locatives replaced by
GBIND/LBIND, STACK objects, MULTI-RETURN, EXIT, ^A for ^S -- belongs to running
M-code rather than to compiling it, and is the MIM machine's business
(``machine.py``).  CASE is not here either, though mim.txt calls it built-in:
MIMC carries its own ``<DEFMAC CASE ...>`` in macros.mud, so the macro serves.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError

#: mim.txt:128 -- "OFFSETs now have three slots, rather than two.  The first
#: two are the same: the index, and the type of object the offset may be
#: applied to; the third is the type of object allowed in the slot referenced."
#: pymdl's OFFSET (55/105) is its own PRIMTYPE and answers <INDEX> and
#: <GET-DECL>; MIM's is PRIMTYPE VECTOR (the 68k kernel sets
#: ``t.offs = pt.vec + shft*26``), so NTH and LENGTH reach the slots.  MIMC
#: uses only slot 1, eight times, all in COMPDEC:
#:     <SETG KIDS <OFFSET 5 NODE>>  ...  <SETG CLAUSES <OFFSET <1 ,KIDS> NODE>>
#: MIMC never SUPPLIES a third slot (all 62 of its OFFSETs take two
#: arguments), but it does need the ACCESSOR to exist: NOTANA registers every
#: one of its analyzers -- ==?, N==?, TYPE?, =?, N=?, NOT, VALID-TYPE?,
#: TYPE-C, INDEX, PUT-DECL, GET-DECL -- behind one guard,
#:     <COND (<AND <GASSIGNED? NOT-ANA> <GASSIGNED? ELEMENT-DECL>> ...)>
#: and without ELEMENT-DECL the whole block is skipped, so MIMC compiles
#: <==? .X 0> into a call back into EVAL instead of a test.
_OFFSET_SLOTS = 2
_ELEMENT_DECL_SLOT = 3


def _offset_slots(off):
    """The slots this OFFSET has: two, or three when one was supplied."""
    n = _OFFSET_SLOTS
    if getattr(off, "_mim_element_decl", None) is not None:
        n = _ELEMENT_DECL_SLOT
    return n


def _offset_slot(off, n):
    if n == 1:
        return T.Fix(off.index)
    if n == 2:
        return off.decl if off.decl is not None else T.Atom("ANY")
    if n == _ELEMENT_DECL_SLOT:
        e = getattr(off, "_mim_element_decl", None)
        return e if e is not None else T.False_()
    raise MDLError("OUT-OF-BOUNDS", off)


def _mim_offset(prev):
    """<OFFSET n type [element-type]> -- mim.txt:128's third argument, which
    "need not be supplied"."""

    def offset(interp, args):
        extra = args[2] if len(args) > 2 else None
        off = prev(interp, args[:2] if extra is not None else args)
        if extra is not None:
            off._mim_element_decl = extra
        return off

    return offset


# ---------------------------------------------------------------- MSUBRs
#
# mim.txt: "MSUBR replaces RSUBR/SUBR/FSUBR" -- in MIM there are no SUBRs at
# all, every callable is an MSUBR, and mim.txt gives the shape:
#
#     #MSUBR [name-of-IMSUBR:ATOM name-of-routine:ATOM decl:LIST offset:FIX]
#
# MIMC asks two things of one.  It CHTYPEs a node's SUBR to MSUBR and reads
# slot 2 -- symana.mud:452 and codgen.mud:1304, both
#     (NM <2 <CHTYPE <NODE-SUBR .NOD> MSUBR>>)
# and then only ever compares NM with a name (<==? .NM SET>, <==? .NM
# UNASSIGN>); and it asks <TYPE? ,.ATM MSUBR> to mean "is this a compiled
# routine" -- MANIFESTQ refusing to fold one as a constant (symana.mud:861),
# GVAL-ANA taking its return type from the SUBR database (symana.mud:937),
# mapgen.mud:974, and pass1.mud:773 taking <2 .AP> for the node's name.
#
# So a pymdl SUBR, seen through MIM's eyes, IS an MSUBR whose slot 2 is its
# name.  Slots 1, 3 and 4 -- the IMSUBR it came from, its DECL, its offset in
# a code vector -- have no meaning for a routine that is Python rather than
# M-code, and nothing MIMC does on this path reads them, so they are #FALSE
# rather than invented.  (Its DECL is not lost: SUBRTY's own database has it,
# keyed by the SUBR object, and that is where SUBR-TYPE reads it from.)
_MSUBR_NAME_SLOT = 2
_MSUBR_LEN = 4


def _as_msubr(obj):
    """The MSUBR view of a pymdl SUBR/FSUBR, or None if it is not one."""
    if not isinstance(obj, (T.Subr, T.Fsubr)):
        return None
    slots = [T.False_(), T.Atom(obj.name)] + [T.False_()] * (_MSUBR_LEN - 2)
    v = T.Vector(slots)
    v.type_name = "MSUBR"
    return v


def _mim_chtype(prev):
    def chtype(interp, args):
        if len(args) > 1 and isinstance(args[1], T.Atom) and args[1].name == "MSUBR":
            v = _as_msubr(args[0])
            if v is not None:
                return v
        return prev(interp, args)

    return chtype


def _mim_type(prev):
    """<TYPE subr> is MSUBR.  This is the one that pays: PASS1 compiles a call
    by asking the TYPE of the thing called --
        <GETPROP <TYPE .APPLY> PAPPLY-TYPE>                  pass1.mud:660
    -- and the only registration for a callable is
        <COND (<GASSIGNED? RSUBR-FCN> <PUTPROP MSUBR PAPPLY-TYPE ,RSUBR-FCN>)>
    so with SUBR as the answer every call to a builtin fell through to PAPDEF,
    "Form not being compiled", and from there to SPECIALIZE, which makes each
    variable the form touches SPECIAL and drags in GETS/BBIND/FIXBIND binding
    machinery MIT's output does not have."""

    def type_(interp, args):
        if args and isinstance(args[0], (T.Subr, T.Fsubr)):
            return T.Atom("MSUBR")
        return prev(interp, args)

    return type_


def _mim_type_p(prev):
    def type_p(interp, args):
        if isinstance(args[0], (T.Subr, T.Fsubr)):
            for want in args[1:]:
                if isinstance(want, T.Atom) and want.name == "MSUBR":
                    return want
        return prev(interp, args)

    return type_p


#: MIM's HANDLER is the INT package's and names its interrupt CLASS with a
#: STRING -- <DEFINE HANDLER (CNAM APP "OPTIONAL" (LEV 0) (ARG <>))>,
#: int.mud:150 -- where 55/105 takes the IHEADER that <EVENT> hands back
#: (appendix 2).  The two are the same operation with the lookup inlined, so
#: a STRING here is turned into that IHEADER and passed on.
#:
#: MIMC needs it to COMPILE, not just to load: PASS1 wraps every macro
#: expansion in one --
#:     <DEFINE PMACRO (OBJ AP "AUX" ERR TEM)
#:        <ON <SET ERR <HANDLER "ERROR" ,MACROERR 100>>>
#:        ... <EXPAND .OBJ> ... <OFF .ERR>
#: -- so the moment a module uses a MACRO (ROT32 is one), compiling it needs
#: HANDLER to answer.  The handler catches an error DURING expansion and turns
#: it into a COMPILE-ERROR; an expansion that does not error never calls it.
#: NOT ARMED, and the difference is deliberate.  Building the HANDLER on
#: pymdl's own <EVENT "ERROR" ...> and installing it makes EVERY MDL error
#: inside the compiler call MACROERR, including the ones MIMC raises and
#: handles itself, and the first one arrives before PMACRO's <SETG ERR .ERR>
#: has run (measured: "GVAL of unassigned atom: ERR").  So the object answers
#: the protocol -- <ON> and <OFF> take it, PMACRO gets its ERR -- without
#: arming an interrupt.  The consequence, stated rather than hidden: a macro
#: whose expansion ERRORS propagates the error here where MIMC would have
#: turned it into <COMPILE-ERROR "ERROR during macro expansion" ...>.  For a
#: compiler being measured against MIT's output that is the better failure.
def _mim_handler(prev):
    def handler(interp, args):
        if args and isinstance(args[0], T.String):
            v = T.Vector([args[0], args[1] if len(args) > 1 else T.False_()])
            v.type_name = "HANDLER"
            return v
        return prev(interp, args)

    return handler


def _mim_on_off(prev):
    """<ON h> / <OFF h> on an unarmed MIM HANDLER: hand it straight back."""

    def on_off(interp, args):
        if args and isinstance(args[0], T._Seq) and args[0].type_name == "HANDLER":
            return args[0]
        return prev(interp, args)

    return on_off


#: mim.txt, "Changes in types": "UVECTORs must be of UTYPE FIX.  In
#: consequence, UTYPE and CHUTYPE no longer exist."  In 55/105 an <IUVECTOR n>
#: with no initial value is filled with LOSE -- uninitialised -- and the first
#: <PUT uv i 0> into one is then TYPES-DIFFER-IN-UNIFORM-VECTOR, since primit's
#: USTUF reads the UTYPE out of the dope word and refuses a FIX.  MIMC builds
#: its DEATH bitmaps that way, so five of hash.mud's eight functions stopped
#: there.  Under MIM the UTYPE is FIX whether or not a fill was given.
def _mim_iuvector(prev):
    def iuvector(interp, args):
        if len(args) == 1:
            return prev(interp, [args[0], T.Fix(0)])
        return prev(interp, args)

    return iuvector


def _s_element_decl(interp, args):
    """<ELEMENT-DECL offset> -- the type allowed in the slot the OFFSET
    reaches (mim.txt:128), #FALSE when the OFFSET was made without one."""
    if not args or not isinstance(args[0], T.Offset):
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("ELEMENT-DECL"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("ELEMENT-DECL")]
        raise e
    return _offset_slot(args[0], _ELEMENT_DECL_SLOT)


def _mim_nth(prev):
    def nth(interp, args):
        if args and isinstance(args[0], T.Offset):
            n = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 1
            return _offset_slot(args[0], n)
        return prev(interp, args)

    return nth


def _mim_length(prev):
    def length(interp, args):
        if args and isinstance(args[0], T.Offset):
            return T.Fix(_offset_slots(args[0]))
        if args and isinstance(args[0], (T.Subr, T.Fsubr)):
            return T.Fix(_MSUBR_LEN)  # a SUBR seen as the MSUBR it is in MIM
        return prev(interp, args)

    return length


#: mim.txt:138 -- "Decls may still be associated with atoms, but the syntax is
#: different.  Before, one used <PUTPROP atom DECL 'decl>.  Now, one uses
#: <PUT-DECL atom 'decl>.  <GET-DECL atom> returns the decl, if it's there."
#: So for an ATOM the two SUBRs ARE the association, not the global value's
#: DECL that 55 reaches through the same names -- in MIM a value decl is
#: reached through the binding, <GET-DECL <GBIND .ATM>> (mimc/hash.mud:30).
#: COMPDEC writes both spellings side by side, which settles it:
#:     <COND (,MIM <PUT-DECL SYMBOL '<OR SYMTAB TEMP COMMON>>)
#:           (ELSE <PUTPROP SYMBOL DECL '<OR SYMTAB TEMP COMMON>>)>
#: Note SYMBOL and REP-STATE are not TYPEs -- they are DECL abbreviations --
#: so this is the association for any ATOM, with no test of what it names.
_DECL = T.Atom("DECL")


def _mim_put_decl(prev):
    def put_decl(interp, args):
        if args and isinstance(args[0], T.Atom):
            from ..subrs.assoc import s_putprop

            return s_putprop(interp, [args[0], _DECL, args[1]])
        return prev(interp, args)

    return put_decl


def _mim_get_decl(prev):
    def get_decl(interp, args):
        if args and isinstance(args[0], T.Atom):
            from ..subrs.assoc import s_getprop

            return s_getprop(interp, [args[0], _DECL])
        return prev(interp, args)

    return get_decl


#: The shift and bitwise SUBRs answer a WORD in 55/105 (ch21: they produce a
#: PDP-10 machine word, not an integer) and a FIX in MIM, which has no 36-bit
#: word to produce -- mim.txt:49 again, "the PRIMTYPE of FIXes ... is now FIX".
#: MIMC's DEATH settles it twice on one page: it DECLARES the result a FIX,
#:     <DEFMAC /32 ('X) <FORM LSH .X -5>>
#:     ... (WD:FIX <+ </32 .NUM> 1>) ...
#: and it compares another with ==?, which in MDL is false across TYPEs:
#:     <COND (<==? <ANDB <NTH .L .WD> <LSH 1 .BIT>> 0> ...)>
#: Under the 55's typing CONSTRUCT-TEMPS dies at <- .UVSIZE 1>, UVSIZE being
#: the WORD that <LSH> handed back.
def _mim_word_to_fix(prev):
    def f(interp, args):
        r = prev(interp, args)
        if isinstance(r, T.Fix) and r.type_name == "WORD":
            return T.Fix(r.value)
        return r

    return f


#: SUBR name -> the wrapper that gives it MIM behaviour, falling through to
#: the 55/105 one for every argument MIM does not treat differently.
_WRAPPERS = {
    "NTH": _mim_nth,
    "LENGTH": _mim_length,
    "PUT-DECL": _mim_put_decl,
    "GET-DECL": _mim_get_decl,
    "LSH": _mim_word_to_fix,
    "ROT": _mim_word_to_fix,
    "ANDB": _mim_word_to_fix,
    "ORB": _mim_word_to_fix,
    "XORB": _mim_word_to_fix,
    "EQVB": _mim_word_to_fix,
    "OFFSET": _mim_offset,
    "CHTYPE": _mim_chtype,
    "HANDLER": _mim_handler,
    "IUVECTOR": _mim_iuvector,
    "ON": _mim_on_off,
    "OFF": _mim_on_off,
    "TYPE?": _mim_type_p,
    "TYPE": _mim_type,
}

#: SUBRs MIM has that 55/105 does not
_ADDED = {"ELEMENT-DECL": _s_element_decl}


# ------------------------------------------------------------- the primtypes
#
# mim.txt:49 -- "The PRIMTYPE of FIXes, FLOATs, and friends is now FIX.  There
# is still a type WORD."  COMPDEC tests for exactly this to tell the two
# environments apart:
#     <COND (<N==? <TYPEPRIM FIX> FIX> <FLOAD "PS:<COMPIL>POPWR2.FBIN">)>
# On the PDP-10 the test is true and POPWR2 arrives as a compiled pure-code
# pointer; under MIM it is false and cargen.mud:1070's MDL DEFINE serves.
#
# mim.txt:58 -- "TUPLEs are now PRIMTYPE VECTOR, rather than TUPLE."  CHKDCL
# depends on it: <DEFINE TYPE-MERGE ("TUPLE" TYPS) #DECL ((TYPS) <PRIMTYPE
# VECTOR> ...)> declares its own TUPLE that way, so under the 55's primtypes
# (where a TUPLE is its own) the DECL checker rejects MIMC's own call.
#
# The MIM machine agrees about both: its primtype codes are PFIX PLIST PRECORD
# PBYTES PSTRING PUVECTOR PVECTOR (machine.py PRIMCODE) -- no WORD, no TUPLE.
#
# NOT DONE, for want of anything that needs it: mim.txt:54, "OBLISTs are now
# primtype ATOM rather than UVECTOR".  pymdl builds and reads OBLISTs itself,
# so re-primtyping one has a blast radius MIMC gives no reason to accept.
_MIM_PRIMTYPES = dict.fromkeys(
    (
        "BITS",
        "CHARACTER",
        "FIX",
        "FLOAT",
        "FSUBR",
        "ILLEGAL",
        "LOSE",
        "PCODE",
        "PRIMTYPE-C",
        "PYCODE",
        "SUBR",
        "TIME",
        "TYPE-C",
        "TYPE-W",
        "UNBOUND",
        "WORD",
    ),
    "FIX",
)
_MIM_PRIMTYPES["TUPLE"] = "VECTOR"


def _read_slot(struct, idx):
    """eval.py's hook for ``<1 obj>`` where *obj* is not structured in 55/105.
    Returns the slot, or None to let the 55's error stand."""
    if isinstance(struct, T.Offset) and 1 <= idx <= _offset_slots(struct):
        return _offset_slot(struct, idx)
    if isinstance(struct, (T.Subr, T.Fsubr)):
        # a SUBR IS an MSUBR in MIM, so it is indexable, and PASS1 indexes one
        # without CHTYPEing first:
        #     <COND (<TYPE? .AP MSUBR> <2 .AP>) (ELSE <1 .OBJ>)>   pass1.mud:773
        # Without this, TYPE? answering MSUBR -- which it must, see _as_msubr
        # -- would be a promise the next line could not collect on.
        v = _as_msubr(struct)
        if v is not None and 1 <= idx <= len(v.items):
            return v.items[idx - 1]
    return None


#: MIM's own TYPEs.  The 68k kernel lists all 49 of them (t.unb .. t.kentry,
#: ~/mdl106.changes 45) and machine.py already carries that list with the
#: PRIMTYPEs to go with it, so the two cannot drift.  MIMC needs them to be
#: TYPEs and not merely names: hash.mud asks <TYPE? .OBJ GVAL>, and MIMC's
#: VALID-TYPE? answers "Argument to TYPE? not a type" for anything the
#: interpreter does not know, which kills the compile.
def _register_mim_types(interp):
    from ..subrs.type_ops import _typeprim_of
    from .machine import _MIM_PRIMTYPE, BUILTIN_TYPES

    for name in BUILTIN_TYPES:
        if _typeprim_of(interp, name) is not None:
            continue  # pymdl has it already
        interp.newtypes.setdefault(name, _MIM_PRIMTYPE.get(name, T.ATOM_PT))
    # ADECL is the reader's, and MSUBR is how a SUBR presents itself
    interp.newtypes.setdefault("ADECL", T.VECTOR_PT)
    interp.newtypes.setdefault("MSUBR", T.VECTOR_PT)


def install(interp):
    """Make *interp* speak MIM.  Idempotent; returns the interpreter."""
    if getattr(interp, "_mim", False):
        return interp
    for name, wrap in _WRAPPERS.items():
        cur = interp.gvals.get((name, None))
        if cur is None:  # a core-only interpreter may not have it
            continue
        interp.gvals[(name, None)] = T.Subr(name, wrap(cur.fn))
    for name, fn in _ADDED.items():
        interp.gvals[(name, None)] = T.Subr(name, fn)
    # ADECL, the TYPE the reader builds for `OBJECT:DECL`, and the rule that
    # makes one evaluate to its object rather than to a copy of itself
    # ADECL, the TYPE the reader builds for `OBJECT:DECL`.  Its evaluation
    # rule -- an ADECL evaluates to its object -- is the language's, so it
    # lives in eval.py behind interp._mim rather than in _evaltypes, which is
    # skipped while a library FUNCTION runs (and MIMC's PASS1 is one).
    _register_mim_types(interp)
    interp._mim_read_slot = _read_slot  # the applied-FIX path, eval.py
    interp._mim_primtypes = _MIM_PRIMTYPES  # subrs/spec_subrs.builtin_primtype
    interp._mim = True
    return interp
