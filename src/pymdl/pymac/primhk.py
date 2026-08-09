"""PACKAGE "PRIMHK" -- PRIM-CODE and CONVERT-SAT, this machine's PRIMHK.

COMPIL;PRIMHK is *assembler* source (7005401/compil/primhk.1: <TITLE PRIM-CODE>,
<INTERNAL-ENTRY IPTYPE-C 1>), which is why the compiler tree has no primhk.mud
and pcomp.load.13 FLOADs PS:<COMPIL>PRIMHK.NBIN instead.  Both of its routines
read the interpreter's own type vector through TVP:

    IPTYPE-C:   MOVE A,(TP) / ASH A,1 / ADD A,TYPVEC(TVP)1
                LDB B,[<(*1100*) (A)>] / MOVSI A,<TYPE-CODE FIX>
    ICONV:      MOVE A,TYPVEC 1(TVP) / walk entries comparing the low byte,
                skipping TEMPLATE, FALSE if it runs off the end

pymdl keeps its type registry outside machine memory, so these are that file
compiled for this machine -- the peer of the era's NBIN, not a substitute for
it.  PRIM-CODE's callers are CASE (<DEFINE PTYPE-C (ATM) <PRIM-CODE <TYPE-C
.ATM>>>) and CACS (<+ <CHTYPE <PRIM-CODE <TYPE-C .TYP>> FIX> 8>); the compiler
reaches them compiling LENGTH/REST over a structure.  Nothing in the corpus
calls CONVERT-SAT, but it ships in the same file.

ENTRIES is deliberately empty.  PRIM-CODE and CONVERT-SAT are COMPDEC's
<ENTRY>s, not this package's: the era's NBIN is FLOADed after COMPDEC and its
<SETG> lands on COMPDEC's entry ATOM.  Declaring them here would intern them
somewhere else first, and COMPDEC's <ENTRY> -- one form naming 320 ATOMs --
would refuse the name and lose every entry after it.
"""
PACKAGE = "PRIMHK"
ENTRIES = []
RENTRIES = []


def _type_of_code(interp, obj):
    """The TYPE name an internal type code stands for: a TYPE-C carries its own
    (spec_subrs._make_type_c records it), a bare WORD is looked up in the code
    registry."""
    name = getattr(obj, "_type_c_name", None)
    if name is not None:
        return name
    code = getattr(obj, "value", None)
    reg = interp.__dict__.setdefault("_type_codes", {})
    return next((k for k, v in reg.items()
                 if v == code and not k.startswith("PRIM:")), None)


def prim_code(interp, args):
    """<PRIM-CODE type-code> -> the storage-allocation code of that TYPE."""
    from ..env import MDLError
    from ..subrs.spec_subrs import _primtype_of, _type_code
    from .. import types as T
    name = _type_of_code(interp, args[0])
    if name is None:
        raise MDLError("PRIM-CODE: not a TYPE code", args[0])
    return T.Fix(_type_code(interp, "PRIM:" + _primtype_of(interp, name))
                 ).chtype("PRIMTYPE-C")


def convert_sat(interp, args):
    """<CONVERT-SAT sat> -> the TYPE ATOM with that storage-allocation code,
    or FALSE.  TEMPLATE is skipped, as ICONV skips it."""
    from ..subrs.spec_subrs import _BUILTIN_PRIMTYPE, _primtype_of, _type_code
    from .. import types as T
    want = getattr(args[0], "value", None)
    for nm in _BUILTIN_PRIMTYPE:
        if nm == "TEMPLATE":
            continue
        if _type_code(interp, "PRIM:" + _primtype_of(interp, nm)) == want:
            return T.Atom(nm)
    return T.False_()


def register(interp):
    from pymdl.pymaclib import define_entry
    define_entry(interp, "PRIM-CODE", prim_code)
    define_entry(interp, "CONVERT-SAT", convert_sat)
