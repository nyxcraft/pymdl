"""Registry of built-in SUBR/FSUBRs.

Each builtin module decorates its functions with ``@subr("NAME")`` /
``@fsubr("NAME")``; ``register_all(interp)`` installs them as GVALs.

Calling conventions:
    SUBR  fn(interp, args)       -- args already evaluated (a Python list)
    FSUBR fn(interp, forms)      -- forms are the raw, unevaluated arguments
"""

from __future__ import annotations

from .. import types as T

REGISTRY: dict[str, T.Object] = {}


def subr(name):
    def deco(fn):
        # argcheck.wrap is a no-op for every SUBR its measured table does not
        # name, so an unlisted SUBR keeps a call path with nothing added
        from .argcheck import wrap

        REGISTRY[name] = T.Subr(name, wrap(name, fn))
        return fn

    return deco


def fsubr(name):
    def deco(fn):
        from .argcheck import wrap

        # an FSUBR's arguments are unevaluated FORMs: count them, do not test
        # their TYPE
        REGISTRY[name] = T.Fsubr(name, wrap(name, fn, shapes=False))
        return fn

    return deco


# The "prim" environment: high-level MDL in the real sources (prim.mud/defs.mud)
# that we ALSO provide as Python for the hybrid 1977 load.  The multi-version
# loader sets core_only=True to skip these and load them from authentic MDL
# source instead (see zork/versions.py).
#
# TELL is NOT here any more.  It is assembly in every Zork version and no
# corpus MDL calls it -- it is the GAME's routine, so the game's pymac defines
# it.  The engine used to, which made an MDL interpreter carry a Zork output
# routine; getting Zork to run is a separate project now (~/zork-mdl), and the
# game is a frozen test CORPUS here rather than something this repo maintains.
_PRELUDE_SHIMS = {"NEWSTRUC", "FLAGWORD", "PSETG", "MSETG"}

# Era-shim SUBRs that are NOT MDL interpreter surface: the DSKDATE family is
# TAA's assembled routine (the era got it from TAA;TELLB NBIN / LIBMUD), kept
# here for pymdl-side consumers (nlup's LIB-STAT, the game's version command)
# but withheld from a CORE-ONLY interpreter -- the era-assembly environment.
# An assigned GVAL outranks a file's own forward-referenced label in ASSEM's
# resolution, so these shadowed tell.37's <INTERNAL-ENTRY IDSKDATE 0> and
# July 1977's TELL could not assemble (zork-player, 2026-08-29).  On the era
# these names were simply unassigned until TELLB loaded, which is the state
# core_only now reproduces.
_ERA_SHIMS = {"DSKDATE", "IDSKDATE", "TDSKDATE"}


def register_all(interp, core_only: bool = False) -> None:
    # importing the modules populates REGISTRY via the decorators
    from . import (
        arith,
        assoc,
        builtins2,
        channels,
        control,
        core,
        ddtsubs,
        embed,
        errctl,
        interrupts,
        io,
        ipc,
        nlibdb,
        oblist,
        pred,
        prelude,
        process,
        rsubrs,
        spec_subrs,
        squoze,
        storage,
        struc,
        system,
        template,
        transcend,
        type_ops,
    )

    for name, obj in REGISTRY.items():
        if core_only and (name in _PRELUDE_SHIMS or name in _ERA_SHIMS):
            continue  # comes from MDL source / a pymac / the era's own NBIN
        interp.gvals[(name, None)] = obj  # builtins live in the default oblist
