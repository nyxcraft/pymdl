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
    return next((k for k, v in reg.items() if v == code), None)


def prim_code(interp, args):
    """<PRIM-CODE type-code> -> the storage-allocation code of that TYPE.

    The SAT, which is NOT the type code: LIST is type 11 but SAT 2, and every
    TYPE sharing its PRIMTYPE reports the same 2.  Both routines here read
    spec_subrs' era-measured tables, the peer of the type vector byte IPTYPE-C
    loads.  The number has to be small: CACS packs <+ .SAT 8> into a 6-bit
    field of ,DATABITS, so a wide one truncates and corrupts the live-AC
    descriptor CALL-INTERRUPT deposits."""
    from .. import types as T
    from ..env import MDLError
    from ..subrs.spec_subrs import _sat_of

    name = _type_of_code(interp, args[0])
    if name is None:
        raise MDLError("PRIM-CODE: not a TYPE code", args[0])
    sat = _sat_of(interp, name)
    if sat is None:
        raise MDLError("PRIM-CODE: type has no storage-allocation type", args[0])
    return T.Fix(sat).chtype("PRIMTYPE-C")


def convert_sat(interp, args):
    """<CONVERT-SAT sat> -> the TYPE ATOM with that storage-allocation code,
    or FALSE.  ICONV walks the type vector and takes the first TYPE with the
    SAT, so the answer is not simply the PRIMTYPE -- SAT 1 is LOSE, not WORD --
    and TEMPLATE is skipped, which leaves its SAT 34 answering FALSE."""
    from .. import types as T
    from ..subrs.spec_subrs import _SAT_TYPE

    nm = _SAT_TYPE.get(getattr(args[0], "value", None))
    return T.Atom(nm) if nm is not None else T.False_()


def register(interp):
    from pymdl.pymaclib import define_entry

    define_entry(interp, "PRIM-CODE", prim_code)
    define_entry(interp, "CONVERT-SAT", convert_sat)
