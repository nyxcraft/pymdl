"""ch19 compiled subroutines: RSUBR, RSUBR-ENTRY, RSUBR-LINK, ENTRY-LOC,
RGLOC, PCODE and FREEZE.

The TYPE constructors and accessors for compiled code -- an RSUBR is a VECTOR
[code name decl] and an RSUBR-ENTRY shares its parent's code block at an
offset, which is why ENTRY-LOC exists.  PCODE names a purified block in a SAV
database; RGLOC is the "relative GLOC" a purified RSUBR uses to reach a global.

Split out of spec_subrs.py, which had ch18 arithmetic, ch19 RSUBRs, ch12
locatives, TYPE constructors and DECL-CHECK in one file.  Planned with
tools/split_closure.py, which named both edges back up front rather than
leaving them to be discovered by an F821: `_atom` (a five-line argument check
seven other SUBRs share) and `s_gloc` (RGLOC is GLOC plus a retype, and GLOC
belongs with the locatives that stayed).
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr
from .spec_subrs import s_gloc


@subr("RSUBR-LINK")
def s_rsubr_link(interp, args):
    # the compiled-RSUBR auto-link flag, initially T (appendix-5).  Nothing to
    # link in pymdl, so it just tracks and returns its state.
    prev = getattr(interp, "_rsubr_link", T.Atom("T"))
    if args:
        interp._rsubr_link = args[0]
    return prev


@subr("RSUBR")
def s_rsubr(interp, args):
    """<RSUBR [code name decl ref...]> -> the VECTOR CHTYPEd to RSUBR (ch19.6).

    Only CODE and the name are guaranteed slots.  ch19.2 describes the full
    three-element head, but the era assembler emits [code name] for a routine
    carrying no DECL and MDL 54 FLOADs it: the 1977 TAA;TELLB NBIN holds
    RSUBR lengths 2 (GET-NAME), 3 (DSKDATE, GXUNAME) and 8 (TELL) --
    mdl54-under-apsim via the zork-mdl session, 2026-08-29."""
    v = args[0]
    if not isinstance(v, T._Seq) or v.length() < 2:
        raise MDLError("RSUBR needs a VECTOR [code name ...]", v)
    return v.chtype("RSUBR")


@subr("RSUBR-ENTRY")
def s_rsubr_entry(interp, args):
    """<RSUBR-ENTRY [rsubr-or-atom name decl] offset> -> an RSUBR-ENTRY (ch19.7)."""
    v = args[0]
    if not isinstance(v, T._Seq) or not v.items:
        raise MDLError("RSUBR-ENTRY needs a VECTOR", v)
    e = v.chtype("RSUBR-ENTRY")
    e._entry_offset = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    return e


@subr("ENTRY-LOC")
def s_entry_loc(interp, args):
    """<ENTRY-LOC rsubr-entry> -> the entry's offset into its RSUBR (ch19.7)."""
    return T.Fix(getattr(args[0], "_entry_offset", 0))


@subr("RGLOC")
def s_rgloc(interp, args):
    """<RGLOC atom [make?]> -- "relative GLOC", used by purified RSUBRs (ch19.4).
    Returns TYPE LOCR as the manual specifies; with no pure code the locative
    behaves exactly like GLOC's LOCD (same slot, IN/SETLOC work)."""
    loc = s_gloc(interp, args)
    if isinstance(loc, T.Locative):
        loc.type_name = "LOCR"
    return loc


@subr("PCODE")
def s_pcode(interp, args):
    """<PCODE name:string offset:fix> -> a pure-code pointer (TYPE PCODE, PRIMTYPE
    WORD), the first slot of a purified RSUBR (ch19.4): the name is the SAV
    'file' holding the package's code (ch4.2.4) and the offset is this RSUBR's
    entry within it.  APPLYing such an RSUBR fetches the block from the SAV
    database and executes it -- see pdp10.execute_pcode.  Nothing is page-mapped;
    the block is read on demand and cached."""
    name = args[0].value if args and isinstance(args[0], T.String) else ""
    off = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    w = T.Fix(off & ((1 << 18) - 1)).chtype("PCODE")
    w._pcode_name = name
    w._pcode_offset = off
    return w


@subr("FREEZE")
def s_freeze(interp, args):
    """<FREEZE vu> (ch22.2.1) -- COPY the argument (PRIMTYPE VECTOR/UVECTOR/
    STRING/BYTES/TUPLE) into non-moving space and return the copy, CHTYPEd to
    its PRIMTYPE (a TUPLE becomes a VECTOR).  Nothing relocates here, so the
    observable part is the fresh copy (not ==? to the argument) and the retype."""
    if not args:
        return T.False_()
    obj = args[0]
    pt = getattr(obj, "primtype", None)
    if pt not in ("VECTOR", "UVECTOR", "STRING", "BYTES"):
        raise MDLError("FREEZE needs a PRIMTYPE VECTOR/UVECTOR/STRING/BYTES/TUPLE", obj)
    from .type_ops import _shallow_copy

    return _shallow_copy(obj).chtype(pt)
