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
        REGISTRY[name] = T.Subr(name, fn)
        return fn
    return deco


def fsubr(name):
    def deco(fn):
        REGISTRY[name] = T.Fsubr(name, fn)
        return fn
    return deco


def register_all(interp) -> None:
    # importing the modules populates REGISTRY via the decorators
    from . import (arith, pred, struc, control, io, type_ops, core,  # noqa: F401
                   assoc, oblist, prelude, system, builtins2, spec_subrs)
    for name, obj in REGISTRY.items():
        interp.gvals[(name, None)] = obj      # builtins live in the default oblist
