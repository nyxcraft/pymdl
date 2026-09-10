"""ATOSQ -- a SUBR's address to its SQUOZE name word; this machine's code for it.

compil/atosq.ucr005 is the era's assembly: a shell that DPUSHes the argument
and PUSHJs the INTERPRETER's own ATOSQ routine (mudsqu), which finds the
SUBR's address in the symbol table and answers the symbol's name word, or
fails (the #FALSE).  The compiler calls it for every fixup that names an
interpreter SUBR.  pymdl keeps the same table (SUBR_LABELS in subrs/squoze.py,
from the era's MFUNCTION lines), and HACK-NAME, SUBR-LABEL and SQUOZE are
natives over it, so the peer is their composition -- what compil/atosq.mud,
the bootstrap for the source build, spells in MDL.  Registered by
era_compiler as the apply-boundary override for the RSUBR named ATOSQ, so
that with the emulator off (PYMDL_NO_PDP10) the assembled era code is never
entered.  ATOM and STRING arguments squoze directly, as the interpreter's
routine does through SQUOZE's own entry."""

from .. import types as T
from ..subrs.core import s_spname
from ..subrs.squoze import s_hack_name, s_squoze, s_subr_label


def atosq(interp, args):
    x = args[0]
    try:
        if isinstance(x, T.Atom):
            return s_squoze(interp, [s_spname(interp, [x]), T.Fix(0), T.Atom("T")])
        if isinstance(x, T.String):
            return s_squoze(interp, [x, T.Fix(0), T.Atom("T")])
        if isinstance(x, (T.Subr, T.Fsubr)):
            name = s_hack_name(interp, [x])
            if isinstance(name, T.Atom):
                label = s_subr_label(interp, [name])
                if isinstance(label, T.Atom):
                    return s_squoze(interp, [s_spname(interp, [label]), T.Fix(0), T.Atom("T")])
    except Exception:
        pass
    return T.False_()
