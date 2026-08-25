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
# source instead (see zork/versions.py).  TELL is assembly in every version, so
# it is supplied by a pymac (src/zork/<version>/py/pymac/) rather than from source.
_PRELUDE_SHIMS = {"NEWSTRUC", "FLAGWORD", "PSETG", "MSETG", "TELL"}


def register_all(interp, core_only: bool = False) -> None:
    # importing the modules populates REGISTRY via the decorators
    from . import (
        arith,
        assoc,
        builtins2,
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
        spec_subrs,
        struc,
        system,
        template,
        type_ops,
    )

    for name, obj in REGISTRY.items():
        if core_only and name in _PRELUDE_SHIMS:
            continue  # comes from MDL source / a pymac
        interp.gvals[(name, None)] = obj  # builtins live in the default oblist
